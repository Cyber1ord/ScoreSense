extends Page
## Home: the next match on a green poster, the league, the way up and the days beside it, and pictures that lead to everything else.
var a := Figure.new()                                                        # a man of the home side
var b := Figure.new()                                                        # and one of the away side
var front := Control.new()
var both := Tap.new("Look at both teams", "blue", 11)
var cells: Array[Tap] = []
var tiles: Array[Tile] = []
var edge: Array[Tap] = []
var belt := Control.new()                                                    # the tiles, they follow the finger
var little := TableTop.new()
var stand := Ground.new()
var news := Tap.new("", "bare")
var odds := PackedFloat32Array([0, 0, 0])
var m := PackedInt32Array()
var shown := ""
var new_: Array[Dictionary] = []                                             # messages nobody has read
var star: Footballer
var pos := 0.0
const BIG := 7
const ORDER := [0, 6, 10, 3, 4, 2, 1, 5, 11, 12, 8, 7, 9]                                      # the tiles from left to right
var gold := Trophy.new()
const SIDE := 205.0
const TOP := 48.0
const TALL := 157.0


func _ready() -> void:
	add(a)
	add(b)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)
	for k in 3:
		var t := add(Tap.new("", "bare")) as Tap
		t.modulate.a = 0                                                     # what is drawn there is the button
		t.tapped.connect(func(): g.go(["tables", "ladder", "training"][k]))
		cells.append(t)
	for k in 2:                                                              # small tilted cards at the edges: the mail and the cups
		var t := add(Tap.new("", "bare")) as Tap
		t.modulate.a = 0
		t.tapped.connect(func(): g.sheet(DeskSheet.new()) if k == 0 else g.go("cups"))
		edge.append(t)
	belt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add(belt)
	for t: String in ["Line-up", "Players", "Training", "Transfers", "My club", "Condition", "Cups", "Other clubs", "Free players", "Hall of Fame", "Youth team", "Coaches", "Loans"]:
		var tile := Tile.new(t)
		belt.add_child(tile)
		tile.dragged.connect(func(x): _slide(pos - x))
		tiles.append(tile)
	for k in 5:
		tiles[k].tapped.connect(func(): g.go(["tactics", "squad", "training", "transfers", "club"][k]))
	tiles[5].tapped.connect(func(): g.sheet(CareSheet.new()))
	tiles[6].tapped.connect(func(): g.go("cups"))
	tiles[7].tapped.connect(func(): g.go("start", "jobs"))
	tiles[8].tapped.connect(func(): g.go("transfers", "free"))
	tiles[9].tapped.connect(func(): g.go("hall"))
	tiles[10].tapped.connect(func(): g.go("youth"))
	tiles[10].paint = _boys
	tiles[11].tapped.connect(func(): g.go("staff"))
	tiles[12].tapped.connect(func(): g.sheet(LoanSheet.new()))
	for q: Array in [[11, "training"], [12, "transfers"], [5, "pack"], [7, "club"], [8, "squad"], [9, "cup"]]:
		tiles[q[0]].half = q[1]
	tiles[6].paint = _cups
	little.alive = false
	little.eye = Vector3(-1.2, 7.6, 9.6)
	little.aim = Vector3(-1.2, .6, .4)
	little.fov = 41
	little.shape = Vector2(140, 142)
	little.self_modulate.a = 0                                               # the tile draws the picture, with round corners
	tiles[0].put_in(little)
	tiles[0].paint = func(t: Tile, r: Rect2): Look.picture(t, little.texture, r, 7)
	tiles[1].paint = _men
	tiles[2].paint = _training
	tiles[3].paint = _scouts
	stand.radius = 7
	stand.at_ = Vector2(.30, .40)
	stand.near = 1.5
	tiles[4].put_in(stand)
	gold.still = true
	tiles[6].put_in(gold)
	gold.of("cup", true)
	add(both)
	both.pad = 10
	both.tapped.connect(func(): g.go("before"))
	news.modulate.a = 0
	add(news)
	news.tapped.connect(func(): DeskSheet.open_(g, new_[0]) if new_.size() == 1 else g.sheet(DeskSheet.new()))


func veil() -> Array:
	return [.18, .18, .18]


func soft() -> bool:
	return true


func _slide(x: float) -> void:
	pos = clampf(x, 0, maxf(0, (BIG + (tiles.size() - BIG + 1) / 2) * _step() + 24 - wide()))
	for k in tiles.size():                                                   # the large ones, then columns of half height
		@warning_ignore("integer_division")
		tiles[ORDER[k]].position.x = 17 + (k if k < BIG else BIG + (k - BIG) / 2) * _step() - pos


func _step() -> float:
	return clampf((wide() - 17) / 5.55, 146, 170)


func poster() -> Rect2:
	return Rect2(50, TOP, wide() - 100 - SIDE, TALL)


## the green button is part of the poster
func go_box() -> Rect2:
	var r := poster()
	return Rect2(r.get_center().x - 82, r.end.y - 52, 164, 42)


func fresh() -> void:
	var c := g.c
	m = c.next_match()
	odds = c.odds(m)
	var h := high()
	var r := poster()
	front.size = size
	both.visible = not m.is_empty() and m[0] > c.w.day
	both.modulate.a = 0                                                      # the crests are the button
	both.at(r.get_center().x - 125, r.position.y + 20, 250, 76)
	var key := "%s %s" % [c.club.i, m.slice(0, 3)]
	star = _star(c.club)
	if key != shown:
		shown = key
		if m.is_empty():
			a.wear(star, c.w, c.club.home_kit)
			b.visible = false
		else:
			var one := c.w.clubs[m[1]]
			var two := c.w.clubs[m[2]]
			a.wear(_star(one), c.w, one.home_kit)
			b.wear(_star(two), c.w, Kits.away(one, two))
			b.visible = true
	a.at(r.position.x + 8, r.end.y - 151, 150, 150)
	b.at(r.end.x - 158, r.end.y - 151, 150, 150)
	for f: Figure in [a, b]:
		f.frame = Vector2(1.10, 1.985)
	a.turn_to = .34
	b.turn_to = -.34
	for k in 3:
		cells[k].at(r.end.x, TOP + k * TALL / 3, SIDE, TALL / 3)
	edge[0].at(0, TOP + 8, 48, 66)
	edge[1].at(wide() - 48, TOP + 8, 48, 66)
	var top := TOP + TALL + 11
	var tall := h - 33 - top - 8
	for t in tiles:
		var k := ORDER.find(tiles.find(t))
		if k < BIG:
			t.at(t.position.x, top, _step() - 10, tall)
		else:
			t.at(t.position.x, top + (((k - BIG) % 2) * (tall + 8) * .5), _step() - 10, (tall - 8) * .5)
	_slide(pos)
	little.at(0, 0, _step() - 10, tall)
	stand.size = Vector2(_step() - 10, tall)
	gold.at(0, 20, _step() - 10, tall - 42)
	new_.assign(c.desk.filter(func(q): return not q.seen))
	news.at(0, h - 33, wide() - 190, 33)
	_say_tiles()
	front.queue_redraw()
	super()


## what is going on, in four words each
func _say_tiles() -> void:
	var c := g.c
	var day := c.w.day
	var xi := c.club.plan.xi
	var tired := xi.filter(func(p): return p and p.energy < 68)
	var gone := c.club.men.filter(func(p): return not p.can_play(day) and p.rating > c.club.level - 6)
	if not tired.is_empty():
		tiles[0].say("%s is tired" % tired[0].last() if tired.size() == 1 else "%s men are tired" % Look.count(tired.size()), Look.LAMP)
	elif not gone.is_empty():
		tiles[0].say("%s is out" % gone[0].last() if gone.size() == 1 else "%s men are out" % Look.count(gone.size()), Look.LAMP)
	else:
		tiles[0].say("Energy %d, all fit" % roundi(c.eleven_energy()), Look.FIT)
	var places := PackedVector2Array(c.club.plan.places().map(func(q): return Vector2(q[1], q[2])))
	if little.texture == null:
		get_tree().create_timer(.1).timeout.connect(tiles[0].queue_redraw)
	little.show_men(xi, places, [c.club.home_kit, Kits.keeper(c.club.home_kit, c.club.away_kit, 0)], c.w)
	var s: Array = c.plan_day(day)
	tiles[2].say("Match day" if s.is_empty() else "Today: %s" % s[0].to_lower())
	var home := c.scouts.filter(func(s): return not s.seen)
	var out := c.scouts.filter(func(s): return s.until > day)
	if not home.is_empty():
		tiles[3].say("%s found" % Career.many(home[0].task.plays, home[0].found.size()), Look.FIT)
	elif not out.is_empty():
		tiles[3].say("%s is back in %d day%s" % ["Scout", out[0].until - day, "" if out[0].until - day == 1 else "s"])
	else:
		tiles[3].say("Send a scout")
	if not c.works.is_empty():
		var q: Dictionary = c.works[0]
		tiles[4].say("%s ready in %d day%s" % ["Stand" if q.what == "stadium" else Career.HOUSES[q.what][0], q.until - day, "" if q.until - day == 1 else "s"])
	else:
		tiles[4].say("The board is happy" if c.trust > 66 else "The board waits" if c.trust > 40 else "The board is worried", Look.HAZE if c.trust > 40 else Look.LAMP)
	var ends := c.club.men.filter(func(p): return p.until - day < 200)
	tiles[1].say("%d men%s" % [c.club.men.size(), ", %d contract%s end" % [ends.size(), "s" if ends.size() != 1 else ""] if not ends.is_empty() else ""])
	tiles[8].say("%d without a club" % c.w.men.filter(func(p): return p.club == -1).size())
	var best := c.youth.men.duplicate()
	best.sort_custom(func(p, q): return p.top > q.top)
	tiles[10].say("%d boys, place %d" % [best.size(), c.youth.table().find(c.club.i) + 1])
	tiles[11].say("%d of 5 places taken" % c.coaches.men.filter(func(q): return not q.is_empty()).size())
	tiles[12].say("%d away, %d with you" % [c.loans.out_(c).size(), c.loans.in_(c).size()])
	tiles[9].say("%d title%s" % [c.honours.size(), "" if c.honours.size() == 1 else "s"])
	tiles[5].say("%d pack%s, %d points" % [c.packs, "" if c.packs == 1 else "s", c.stars])
	var in_ := c.my_cups().filter(func(q): return q.alive.has(c.club.i) and not q.over)
	tiles[6].say(("Still in the %s" % in_[0].name if in_.size() == 1 else "Still in %s cups" % Look.count(in_.size()).to_lower()) if in_ else "No cup left this season")
	var ask := c.invited.values().filter(func(d): return d >= day).size()
	tiles[7].say("%s club%s you" % [Look.count(ask), " wants" if ask == 1 else "s want"] if ask else "Take a new job", Look.FIT if ask else Look.HAZE)


## the man on the poster: the best field player who can play
func _star(c: Club) -> Footballer:
	var best: Footballer = null
	for p in c.men:
		if p.pos != 0 and p.hurt <= g.c.w.day and (best == null or p.rating > best.rating):
			best = p
	return best


func _training(t: Tile, r: Rect2) -> void:
	Look.fade(t, r, Look.hue(Color("#286647"), Color("#343941")), Look.hue(Color("#113222"), Color("#1a1c20")), 7)
	Look.breath(t, Rect2(r.size.x * .18, r.size.y * .72, r.size.x * .7, 34), .55)
	var s: Array = g.c.plan_day(g.c.w.day)
	var what: String = s[0] if not s.is_empty() else "Attack"
	var man := SessionCard.model(g.c, what)
	if man:
		var pic := Studio.act(man, SessionCard.LOOKS[what][2])
		var h := r.size.y * 1.13
		Look.picture(t, pic, Rect2(r.size.x * .54 - h * .4, -r.size.y * .10, h * .8, h))


func _scouts(t: Tile, r: Rect2) -> void:
	var men := _found()
	for k in mini(2, men.size()):
		var z := minf(r.size.x * .42, 62)
		var turn := [-.12, .10][k] as float
		t.draw_set_transform(Vector2(r.size.x * [.30, .69][k], r.size.y * .53 - k * 3), turn)
		Look.box(t, Rect2(-z * .5 - 3, -z * .5 - 3, z + 6, z + 6), Look.CHALK, 2)
		Look.face(t, Rect2(-z * .5, -z * .5, z, z), men[k], Color("#b9c6d6"), 1)
		t.draw_set_transform(Vector2.ZERO)


var _looked := [-1, []]


## whom the scouts have found, or two men he could buy
func _found() -> Array:
	var c := g.c
	for s in c.scouts:
		if s.found.size() > 1:
			return s.found.filter(func(p): return p.club != c.club.i)
	if _looked[0] != c.w.day:
		var some := []
		for p in c.w.men:
			if p.club >= 0 and p.club != c.club.i and p.years(c.w.day) < 25 and p.top > c.club.level + 1 and absf(p.rating - c.club.level) < 6:
				some.append(p)
		some.sort_custom(func(p, q): return p.top > q.top)
		_looked = [c.w.day, some.slice(0, 2)]
	return _looked[1]


## three of his men, shoulder to shoulder
func _men(t: Tile, r: Rect2) -> void:
	Look.glow(t, Rect2(-20, 10, r.size.x + 40, r.size.y), Color(.45, .72, 1, .35))
	var some := g.c.club.plan.xi.filter(func(p): return p != null)
	some.sort_custom(func(p, q): return p.rating > q.rating)
	for k: int in [1, 2, 0]:
		if k < some.size():
			var z := r.size.x * (.66 if k == 0 else .54)
			var x: float = r.size.x * [.5, .275, .725][k] - z * .5
			Look.picture(t, Studio.face(some[k]), Rect2(x, r.size.y - 23 - z, z, z), 0)


func _boys(t: Tile, r: Rect2) -> void:
	Look.fade(t, r, Look.hue(Color("#2d7d74"), Color("#4c5560")), Look.hue(Color("#123a3b"), Color("#1e2126")), 7)
	var some := g.c.youth.men.duplicate()
	some.sort_custom(func(p, q): return p.top > q.top)
	for k in mini(2, some.size()):
		var z := r.size.x * .56
		Look.picture(t, Studio.face(some[k]), Rect2(r.size.x * [.30, .70][k] - z * .5, r.size.y - 23 - z, z, z), 0)


func _cups(t: Tile, r: Rect2) -> void:
	Look.glow(t, Rect2(-20, 0, r.size.x + 40, r.size.y), Color(1, .86, .45, .30))


## the shirts of three clubs that would take him
func _shirts(t: Tile, r: Rect2) -> void:
	var c := g.c
	var some: Array = c.openings().slice(0, 3)
	for q in c.w.clubs:
		if some.size() >= 3:
			break
		if q != c.club and c.w.leagues[q.league].level == 1 and absf(q.fame - c.repute) < 2 and not some.has(q) and q.league != c.club.league:
			some.append(q)
	for k: int in [1, 2, 0]:
		if k < some.size():
			var z := r.size.x * (.50 if k == 0 else .40)
			Look.picture(t, Studio.kit(some[k]), Rect2(r.size.x * [.5, .22, .78][k] - z * .34, r.size.y * .52 - z * .5, z * .673, z))


func _energy(t: Tile, r: Rect2) -> void:
	var e := g.c.eleven_energy()
	var mid := Vector2(r.size.x * .5, r.size.y * .53)
	t.draw_arc(mid, 31, 0, TAU, 60, Color(0, 0, 0, .35), 8, true)
	t.draw_arc(mid, 31, -PI * .5, -PI * .5 + TAU * e / 100, 60, Look.level(e), 8, true)
	Look.put(t, str(roundi(e)), mid.x, mid.y + 1, 25, Look.CHALK, Look.head(), 1)


func _front() -> void:
	var c := g.c
	var h := high()
	var w := wide()
	for k in 2:
		front.draw_set_transform(Vector2(24 if k == 0 else w - 24, TOP + 40), -.14 if k == 0 else .12)
		var b := Rect2(-20, -17, 40, 34)
		Look.box(front, Rect2(b.position + Vector2(1.5, 3), b.size), Color(0, 0, 0, .35), 4)
		if k == 0:
			Look.box(front, b, Color("#eef1f3"), 4)
			front.draw_polyline(PackedVector2Array([b.position + Vector2(3, 4), Vector2(0, 4), Vector2(b.end.x - 3, b.position.y + 4)]), Color("#9aa7b3"), 1.6, true)
			front.draw_circle(Vector2(0, 4), 3.6, Color("#c43a33"), true, -1, true)
		else:
			Look.fade(front, b, Color("#4f9a3d"), Color("#255f22"), 4)
			front.draw_texture_rect(Look.icon("cup"), Rect2(-12, -12, 24, 24), false, Look.CHALK)
		front.draw_set_transform(Vector2.ZERO)
	if not new_.is_empty():
		front.draw_circle(Vector2(42, TOP + 27), 8.4, Look.FLARE, true, -1, true)
		Look.put(front, str(new_.size()), 42, TOP + 27, 10.4, Color.WHITE, Look.bold(), 1)
	var r := poster()
	var x := r.get_center().x
	if m.is_empty():
		Look.put(front, "The season is over", x, r.position.y + 42, 26, Look.CHALK, Look.head(), 1)
		Look.put(front, "New matches come on %s" % Day.date(Day.next(c.league().start[0] - (1 if c.league().start[0] > 1 else 0), 1, c.w.day)), x, r.position.y + 68, 12, Look.CHALK, Look.semi(), 1)
	else:
		var home := c.w.clubs[m[1]]
		var away := c.w.clubs[m[2]]
		var days := m[0] - c.w.day
		Look.put(front, c.title(m), x, r.position.y + 15, 10.8, Color("#cdeec7"), Look.semi(), 1)
		for k in 2:
			var one: Club = [home, away][k]
			var side := -1.0 if k == 0 else 1.0
			Crest.paint(front, one, Vector2(x + side * 88, r.position.y + 49), 56)
			if one.plan.xi.size() != 11:
				one.look(c.w.day)
			var bx := Rect2(x + side * 26 - 19, r.position.y + 46, 38, 24)
			Look.box(front, bx, Color(0, 0, 0, .55), 4)
			Look.put(front, str(roundi(Plan.one(one.plan.numbers()))), bx.get_center().x, bx.get_center().y, 17, Look.CHALK, Look.head(), 1)
			Look.put(front, one.name if Look.width(one.name, 12.4, Look.bold()) < 118 else one.short, x + side * 88, r.position.y + 85, 12.4, Look.CHALK, Look.bold(), 1, 122)
		Look.put(front, "v", x, r.position.y + 34, 15, Look.CHALK, Look.heavy(), 1)
		var when := "Today" if days == 0 else "Tomorrow" if days == 1 else Day.brief(m[0])
		Look.put(front, "%s, %s" % [when, League.hour(m)], x, r.position.y + 81, 10.6, Color("#cdeec7"), Look.semi(), 1, 100)
		Look.put(front, "%d%% to win" % roundi(odds[0] * 100), x, r.position.y + 94, 10.6, Color("#cdeec7"), Look.semi(), 1)
	# the league, the way up, the days
	var l := c.league()
	var t := l.table(c.w)
	var at := t.find(c.club)
	var gap := t[at].row[6] - t[1 if at == 0 else 0].row[6]
	var soon := 0
	for q in c.games():
		soon += 1 if q[0] - c.w.day <= 14 else 0
	var say_ := [["League table", "%s, %s" % [Look.nth(at + 1), "level at the top" if gap == 0 else "%d point%s %s" % [absi(gap), "" if absi(gap) == 1 else "s", "ahead" if at == 0 else "behind first"]], "tables"],
		["The way up", l.name, "lift"], ["Training days", "%d match%s in two weeks" % [soon, "" if soon == 1 else "es"], "training"]]
	for k in 3:
		var y := TOP + (k + .5) * TALL / 3
		Look.put(front, say_[k][0], r.end.x + 13, y - 8, 14.5, Look.CHALK, Look.head())
		Look.put(front, say_[k][1], r.end.x + 13, y + 10, 10.4, Color("#d6f3d0"), Look.semi(), 0, SIDE - 56)
		front.draw_texture_rect(Look.icon(say_[k][2]), Rect2(r.end.x + SIDE - 35, y - 11, 22, 22), false, Look.CHALK)
	# the desk
	var y := h - 16.5
	front.draw_rect(Rect2(-60, h - 33, w + 120, 40), Look.hue(Color(0.040, 0.061, 0.084), Color(0.073, 0.079, 0.089), .95))
	front.draw_line(Vector2(-60, h - 33), Vector2(w + 60, h - 33), Look.hue(Color("#425b70"), Color("#4b5057")), 1.4)
	front.draw_texture_rect(Look.icon("mail"), Rect2(15, y - 9, 18, 18), false, Look.CHALK)
	var from := 44.0
	if not new_.is_empty():
		Look.pill(front, Rect2(42, y - 8, 22, 16), Look.LAMP)
		Look.put(front, str(new_.size()), 53, y, 10.4, Look.INK, Look.bold(), 1)
		from = 73
		var wd := Look.put(front, new_[0].title, from, y, 11.8, Look.CHALK, Look.semi(), 0, w - 330)
		Look.put(front, new_[0].text, from + wd + 9, y, 11, Look.HAZE, null, 0, maxf(20, w - 200 - from - wd))
	else:
		Look.put(front, "Nothing new on your desk", from, y, 11.8, Look.HAZE)
	Look.put(front, "The board is happy" if c.trust > 66 else "The board waits" if c.trust > 40 else "The board is worried", w - 86, y, 11, Look.HAZE if c.trust > 40 else Look.LAMP, Look.semi(), 2)
	Look.bar(front, Rect2(w - 76, y - 3, 60, 6), c.trust / 100.0, Look.FIT if c.trust >= 45 else Look.LAMP if c.trust >= 25 else Look.FLARE)


func _draw() -> void:
	var w := wide()
	Look.fade(self, Rect2(-60, 38, w + 120, high()), Look.hue(Color(.05, .13, .20, .30), Color(.03, .035, .045, .38)), Look.hue(Color(.02, .05, .08, .80), Color(.02, .024, .03, .86)))
	var r := poster()
	Look.fade(self, r, Look.hue(Color("#106038"), Color("#31363d")), Look.hue(Color("#03311a"), Color("#191b1f")), 7, false, 9)
	Look.sheen(self, r, .09)
	for k in 7:                                                              # mown in bands
		var x := r.position.x + 40 + k * r.size.x / 6.6
		if x + 34 < r.end.x:
			draw_colored_polygon(PackedVector2Array([Vector2(x, r.position.y), Vector2(x + 34, r.position.y), Vector2(x + 10, r.end.y), Vector2(x - 24, r.end.y)]), Color(1, 1, 1, .045))
	for k in 3:
		Look.fade(self, Rect2(r.end.x, TOP + k * TALL / 3, SIDE, TALL / 3), Look.hue(Color("#14663d"), Color("#343941")), Look.hue(Color("#083f23"), Color("#202328")), 7 if k != 1 else 0.0, false, 2 if k == 0 else 4 if k == 2 else 15)
		if k:
			draw_line(Vector2(r.end.x, TOP + k * TALL / 3), Vector2(r.end.x + SIDE, TOP + k * TALL / 3), Look.hue(Color("#032816"), Color("#14171a")), 1.6)
	draw_line(Vector2(r.end.x, TOP), Vector2(r.end.x, TOP + TALL), Look.hue(Color("#032816"), Color("#14171a")), 1.6)
	Look.ring(self, Rect2(r.position, Vector2(r.size.x + SIDE, TALL)), Look.hue(Color("#529172"), Color("#4a515c")), 7, 1.5)
