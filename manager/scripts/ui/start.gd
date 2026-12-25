extends Page
## The first page of all: which club? Its shirts, how good it is, what the board wants and what there is to spend.
const FIRST := ["England", "Spain", "Italy", "Germany", "France", "Nigeria"]
var w: World
var lands := []                                                              # [country, [its leagues]]
var land := 0
var step := 0                                                                # which league of the country
var who := 0
var order: Array[Club] = []
var facts := []                                                              # for every club: [stars, what the board wants, what there is to spend]
var chips := Reel.new()
var cards := Reel.new()
var steps: Array[Tap] = []
var back := Tap.new("", "bare")
var look_for := Tap.new("", "dark")
var team := false                                                            # the chosen card shows the men instead of the shirts


func _ready() -> void:
	add(cards)
	add(chips)
	add(back)
	add(look_for)
	back.sign_ = "back"
	back.pad = 6
	back.tapped.connect(func(): g.go("office"))
	look_for.sign_ = "search"
	look_for.pad = 7
	look_for.tapped.connect(func(): g.sheet(ClubSheet.new().about(self)))
	chips.clip_contents = true
	chips.gap = 6
	chips.draw_card = _chip
	chips.picked.connect(func(i): _land(i))
	cards.big = 24
	cards.tail = 118
	cards.draw_card = _card
	cards.picked.connect(func(i):
		if i == who:
			team = not team
			cards.queue_redraw()
		else:
			choose(i))


func veil() -> Array:
	return [0, 0, 0]


func open(_what = null) -> void:
	w = null
	fresh()
	await get_tree().process_frame
	await get_tree().process_frame
	w = World.fresh(randi() % 1000000)
	Studio.world = w
	Studio.forget()
	lands.clear()
	var at := {}
	for l in w.leagues:
		if not at.has(l.land):
			at[l.land] = lands.size()
			lands.append([l.land, []])
		lands[at[l.land]][1].append(l.i)
	var rank := func(x: Array) -> int: return FIRST.find(x[0]) if x[0] in FIRST else 50 + at[x[0]]
	lands.sort_custom(func(a, b): return rank.call(a) < rank.call(b))
	chips.widths = PackedFloat32Array(lands.map(func(x): return Look.width(x[0], 11.5, Look.semi()) + 41))
	chips.fill(lands.size())
	_land(0)


func _land(i: int) -> void:
	land = i
	step = 0
	chips.chosen = i
	chips.show_card(i)
	_order()
	choose(0)


func league() -> League:
	return w.leagues[lands[land][1][step]]


func _order() -> void:
	order.clear()
	for k in league().clubs:
		order.append(w.clubs[k])
	order.sort_custom(func(a, b): return a.level > b.level)
	facts.clear()
	for c in order:
		facts.append([Look.club_stars(c.level), Career.hope(w, c)[1], Career.purse(w, c)])
	cards.chosen = -1
	cards._was = -1
	cards.fill(order.size())


## a club from the search, wherever it plays
func show_club(c: Club) -> void:
	for k in lands.size():
		if lands[k][1].has(c.league):
			land = k
			step = lands[k][1].find(c.league)
	chips.chosen = land
	chips.show_card(land)
	_order()
	choose(order.find(c), true)


func choose(i: int, at_once := false) -> void:
	who = i
	team = false
	Skinned.wear(order[i])
	Ground.dress(order[i])
	cards.choose(i, not at_once and cards.chosen >= 0)
	cards.show_card(i, at_once)
	fresh()
	g.fresh_arc()


func fresh() -> void:
	var h := high()
	var wd := wide()
	var mine := g.c != null and not g.c.sacked
	back.visible = mine
	back.at(10, 13, 34, 32)
	look_for.at(wd - 24 - 32, 15, 32, 28)
	var x := (50.0 if mine else 24.0) + Look.width("Which club do you want?", 22, Look.head()) + 22
	chips.at(x, 15, wd - 24 - 40 - x, 28)
	cards.at(24, 60, wd - 24, 302)
	for q: Control in [chips, cards, look_for]:
		q.visible = w != null
	for t in steps:
		t.queue_free()
	steps.clear()
	if w and lands[land][1].size() > 1:
		x = 24
		for k in lands[land][1].size():
			var t := add(Tap.new(w.leagues[lands[land][1][k]].name, "full" if k == step else "bare", 11.5)) as Tap
			t.pad = 9
			t.at(x, h - 29, t.wide(), 22)
			x += t.wide() + 6
			t.tapped.connect(func():
				step = k
				_order()
				choose(0))
			steps.append(t)
	super()


func arc() -> Array:
	return ["Take the job", "at %s" % order[who].short] if w and not order.is_empty() else ["", ""]


func arc_tapped() -> void:
	var c := order[who].i
	var world := w
	w = null
	g.begin(world, c)
	g.save_game()
	g.go("office")
	g.say("Welcome to %s" % g.c.club.short)


func _draw() -> void:
	var h := high()
	var wd := wide()
	Look.fade(self, Rect2(-60, 0, wd + 120, h * .5), Color(Look.NIGHT, .74), Color(Look.NIGHT, .42))
	Look.fade(self, Rect2(-60, h * .5, wd + 120, h * .5), Color(Look.NIGHT, .42), Color(Look.NIGHT, .92))
	Look.put(self, "Which club do you want?", 50 if back.visible else 24, 29, 22, Look.CHALK, Look.head())
	if w == null:
		Look.put(self, "The world is being set up: 32 leagues, 589 clubs, 17,800 players", 24, 62, 12.5, Look.HAZE)
	elif steps.is_empty():
		Look.put(self, "%s, %d clubs" % [league().name, order.size()], 24, h - 18, 12, Look.HAZE)


func _chip(on: Reel, i: int, r: Rect2) -> void:
	var full := i == on.chosen
	Look.box(on, r, Look.CHALK if full else Color(.035, .067, .122, .62), 5, Look.CHALK if full else Color(Look.CHALK, .42), 1.2)
	Look.flag(on, lands[i][0], r.position.x + 10, r.get_center().y, 15)
	Look.put(on, lands[i][0], r.position.x + 31, r.get_center().y, 11.5, Look.INK if full else Look.CHALK, Look.semi())


func _card(on: Reel, i: int, r: Rect2) -> void:
	var t := on.grown(i)
	var c := order[i]
	var b := Rect2(r.position.x, 12 - 12 * t, r.size.x, 276 + 24 * t)
	Look.fade(on, b, Color("#2b4268f2"), Color("#101c31f5"), 8)
	var x := b.position.x + 13
	var end := b.end.y
	if i == who and team:
		_team(on, c, b)
	else:
		var kit := Studio.kit(c, true)
		var z := Vector2(.6727, 1) * (164 + 14 * t)
		Look.picture(on, kit, Rect2(Vector2(b.end.x - z.x - 6, b.position.y + 11), z))
		kit = Studio.kit(c)
		z = Vector2(.6727, 1) * (188 + 16 * t)
		Look.picture(on, kit, Rect2(Vector2(b.position.x + 7, b.position.y + 14), z))
	Look.ring(on, b.grow(t * .6), Color(Look.CHALK, lerpf(.26, 1, t)), 8, 1.2 if t < .5 else 2.6)
	var size_ := 18 + 3 * t
	while Look.width(c.name, size_, Look.head()) > b.size.x - 24 and size_ > 13:
		size_ -= 1
	Look.put(on, c.name, x, end - 74 - 2 * t, size_, Look.CHALK, Look.head())
	Look.stars(on, x, end - 54, facts[i][0], 11.5)
	Look.put(on, "They want: %s" % facts[i][1].left(1).to_lower() + facts[i][1].substr(1), x, end - 34, 11.2, Look.HAZE, null, 0, b.size.x - 22)
	Look.parts(on, [[Money.text(facts[i][2]), Look.CHALK, Look.bold()], [" to spend", Look.HAZE]], x, end - 17, 11.8)


## the best men and the ground
func _team(on: Reel, c: Club, b: Rect2) -> void:
	var men := c.men.duplicate()
	men.sort_custom(func(p, q): return p.rating > q.rating)
	var x := b.position.x + 13
	for k in mini(4, men.size()):
		var p: Footballer = men[k]
		var y := b.position.y + 13 + k * 40
		Look.face(on, Rect2(x, y, 35, 35), p)
		Look.put(on, p.last(), x + 43, y + 11, 12.5, Look.CHALK, Look.semi(), 0, b.size.x - 104)
		Look.put(on, Footballer.PLACE[p.pos], x + 43, y + 26, 11, Look.HAZE)
		Look.rate(on, Rect2(b.end.x - 13 - 26, y + 7, 26, 20), p.rating, p.pos, 14)
	Look.put(on, "%s, %s seats" % [c.ground, Money.dots(c.seats)], x, b.position.y + 184, 11.2, Look.HAZE, null, 0, b.size.x - 24)
