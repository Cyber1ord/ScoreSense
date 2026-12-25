extends Page
## The first page of all: which club?
var w: World
var league := 0
var who := 0
var leagues := Rows.new()
var clubs := Rows.new()
var man := Figure.new()
var back := Tap.new("Back to my club", "bare", 11.5)
var order: Array[Club] = []
var aim := ""
var budget := 0.0


func _ready() -> void:
	add(man)
	for r: Rows in [leagues, clubs]:
		add(r)
	leagues.draw_row = _league
	clubs.draw_row = _club
	leagues.picked.connect(func(i):
		league = i
		clubs.pos = 0
		_order()
		choose(0))
	clubs.picked.connect(choose)
	add(back)
	back.tapped.connect(func(): g.go("office"))


func veil() -> Array:
	return [.93, .90, .86]


func open(_what = null) -> void:
	w = null
	fresh()
	await get_tree().process_frame
	await get_tree().process_frame
	w = World.fresh(randi() % 1000000)
	_order()
	var k := 0
	for i in order.size():
		if order[i].short == "Arsenal":
			k = i
	choose(k)


func _order() -> void:
	order.clear()
	for k in w.leagues[league].clubs:
		order.append(w.clubs[k])
	order.sort_custom(func(a, b): return a.level > b.level)


func choose(i: int) -> void:
	who = i
	var c := order[i]
	Skinned.wear(c)
	var l := w.leagues[c.league]
	budget = Market.tidy(Market.budget(c, l) * .55)
	var best: Footballer = null
	for p in c.men:
		if p.pos != 0 and (best == null or p.rating > best.rating):
			best = p
	man.wear(best, w, c.home_kit)
	man.turn = .9
	man.turn_to = -.12
	fresh()
	g.fresh_arc()


func fresh() -> void:
	var h := high()
	back.visible = g.c != null and not g.c.sacked
	back.at(wide() - back.wide() - 8, 8, back.wide(), 30)
	leagues.at(16, 62, 150, h - 62)
	clubs.at(178, 62, 236, h - 62)
	leagues.visible = w != null
	clubs.visible = w != null
	man.visible = w != null
	man.at(424, h - 336, 170, 336)
	man.frame = Vector2(.36, 1.98)
	if w:
		leagues.fill(w.leagues.size(), true)
		leagues.chosen = league
		clubs.fill(order.size(), true)
		clubs.chosen = who
	super()


func arc() -> Array:
	return ["Take over", order[who].short] if w and not order.is_empty() else ["", ""]


func arc_tapped() -> void:
	var c := order[who].i
	var world := w
	w = null
	g.begin(world, c)
	g.save_game()
	g.go("office")
	g.say("Welcome to %s" % g.c.club.short)


func _draw() -> void:
	Look.put(self, "Choose your club", 24, 32, 26, Look.CHALK, Look.head())
	if w == null:
		Look.put(self, "The world is being set up: 32 leagues, 589 clubs, 17,800 players", 24, 76, 12.5, Look.HAZE)
		return
	draw_line(Vector2(16, 61), Vector2(414, 61), Look.THIN, 1)
	var c := order[who]
	var l := w.leagues[c.league]
	var x := 600.0
	var wd := wide() - x - 12
	var z := 26.0
	while Look.width(c.name, z, Look.head()) > wd and z > 15:
		z -= 1
	Look.put(self, c.name, x, 66, z, Look.CHALK, Look.head(), 0, wd)
	Look.put(self, "%s, %s" % [l.name, l.land], x, 88, 12.5, Look.HAZE, null, 0, wd)
	var rows := [["Ground", c.ground], ["Seats", Money.dots(c.seats)], ["To spend", Money.text(budget)], ["Place now", str(l.place(w, c.i)) if c.row[0] > 0 else "The season is over" if l.over else "First match to come"]]
	for k in rows.size():
		var y := 116 + k * 23.0
		if k:
			draw_line(Vector2(x, y - 11.5), Vector2(x + wd, y - 11.5), Look.THIN, 1)
		Look.put(self, rows[k][0], x, y, 12.5, Look.HAZE)
		Look.put(self, rows[k][1], x + 70, y, 12.5, Look.CHALK, Look.semi(), 0, wd - 70)
	Look.put(self, "Best men", x, 216, 14, Look.CHALK, Look.head())
	var men := c.men.duplicate()
	men.sort_custom(func(a, b): return a.rating > b.rating)
	for k in mini(4, men.size()):
		var y := 238 + k * 21.0
		Look.put(self, Footballer.POS[men[k].pos], x, y, 11.5, Look.HAZE)
		Look.put(self, men[k].name, x + 28, y, 12.5, Look.CHALK, null, 0, 126 if k < 2 else 100)
		Look.put(self, str(roundi(men[k].rating)), x + 176 - (24 if k > 1 else 0), y, 14, Look.CHALK, Look.head(), 2)
	Look.lines(self, _hard(c, l), x, 338, 116, 11.5, Look.HAZE)


func _hard(c: Club, l: League) -> String:
	var at := order.find(c)
	if l.level == 1 and l.rich > .3 and at < 4:
		return "Rich and strong. The board wants titles."
	if at < 3:
		return "The best of the league. Expected to win."
	if at >= order.size() - 4:
		return "Hard: every point counts here."
	return "In the middle: room to grow." if l.level == 1 else "The way up is open."


func _league(on: CanvasItem, i: int, r: Rect2) -> void:
	var l := w.leagues[i]
	Look.put(on, l.land if l.level == 1 else "%s %d" % [l.land, l.level], 10, r.get_center().y, 12.5, Look.CHALK if i == league else Look.HAZE, Look.semi() if i == league else null, 0, 134)


func _club(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := order[i]
	var y := r.get_center().y
	on.draw_texture_rect(Look.icon("kit"), Rect2(6, y - 9, 18, 18), false, Color(c.home_kit[0]))
	on.draw_texture_rect(Look.icon("kit_edge"), Rect2(6, y - 9, 18, 18), false, Color(1, 1, 1, .8))
	Look.put(on, c.name, 32, y, 12.5, Look.CHALK, Look.semi() if i == who else null, 0, 160)
	Look.put(on, str(roundi(c.level)), r.size.x - 10, y, 14.5, Look.CHALK, Look.head(), 2)
