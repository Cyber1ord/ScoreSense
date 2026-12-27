extends Page
## The Hall of Fame: the best players he has had, their best eleven, seasons and titles, records.
const TABS := ["Best players", "Best eleven", "Seasons and titles", "Records"]
var tab := 0
var tabs: Array[Tap] = []
var list := Rows.new()
var top := PitchBoard.new()
var front := Control.new()
var cup := Trophy.new()
var some := []
var xi := []


func _ready() -> void:
	add(top)
	add(front)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	cup.still = true
	add(cup)
	for k in 4:
		var t := add(Tap.new(TABS[k], "line", 12.4)) as Tap
		t.tapped.connect(func():
			tab = k
			fresh())
		tabs.append(t)
	add(list)
	list.lines = false
	list.high = 42
	list.draw_row = _row


func veil() -> Array:
	return [.97, .97, .97]


func go_box() -> Rect2:
	return Rect2()


func fresh() -> void:
	var c := g.c
	var x := 14.0
	for k in 4:
		tabs[k].at(x, 46, tabs[k].wide(), 28)
		tabs[k].kind = "full" if tab == k else "line"
		tabs[k].queue_redraw()
		x += tabs[k].wide() + 6
	some = c.hall.book(c)
	if tab == 1:
		xi = c.hall.eleven(c)
	front.size = size
	list.visible = tab == 0
	list.at(236, 104, wide() - 250, high() - 110)
	list.fill(some.size(), true)
	top.visible = tab == 1
	var tall := high() - 90
	top.at(wide() * .5 - tall * .78, 82, tall * 1.56, tall)
	cup.visible = tab == 2 and not c.honours.is_empty()
	if cup.visible:
		cup.of("league" if c.honours[-1][1] == "league" else "europe" if c.honours[-1][1] == "europe" else "cup", true)
		cup.position = Vector2(20, 96)
		cup.size = Vector2(170, high() - 130)
	front.queue_redraw()
	super()


func _draw() -> void:
	Look.ground(self, Rect2(-60, 38, wide() + 160, high()))


func _man(id: int) -> Footballer:
	for p in g.c.club.men:
		if p.id == id:
			return p
	for p in g.c.w.men:
		if p.id == id:
			return p
	return null


## his face, or his number of matches if he has long gone
func _face(on: CanvasItem, id: int, d: Dictionary, r: Rect2) -> void:
	var p := _man(id)
	if p:
		Look.face(on, r, p, Color(Look.tone(d.pos), .55), 5)
	else:
		Look.box(on, r, Color(Look.tone(d.pos), .55), 5)
		Look.put(on, d.name.left(1), r.get_center().x, r.get_center().y, r.size.y * .55, Look.CHALK, Look.head(), 1)


func _row(on: Rows, i: int, q: Rect2) -> void:
	var d: Dictionary = some[i][1]
	var r := Rect2(q.position, q.size - Vector2(9, 5))
	var y := r.get_center().y
	Look.box(on, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6, Color(Look.LAMP, .8) if i < 3 else Color(0, 0, 0, 0), 1.2)
	Look.put(on, str(i + 1), r.position.x + 16, y, 15, Look.LAMP if i < 3 else Look.HAZE, Look.head(), 1)
	_face(on, some[i][0], d, Rect2(r.position.x + 32, r.position.y + 1, r.size.y - 2, r.size.y - 2))
	Look.put(on, d.name, r.position.x + 76, y - 8, 12.6, Look.CHALK, Look.bold(), 0, 150)
	Look.put(on, "%s, %s" % [Footballer.POS[d.pos], str(d.from) if d.from == d.to else "%d to %d" % [d.from, d.to]], r.position.x + 76, y + 9, 10.6, Look.HAZE)
	var x := r.end.x - 26
	for v: String in [str(roundi(Hall.points(d))), "%.1f" % (d.marks / maxi(1, d.played)), str(roundi(d.best)), str(d.helps), str(d.goals), str(d.apps)]:
		Look.put(on, v, x, y, 15, Look.LAMP if x > r.end.x - 30 else Look.CHALK, Look.head(), 1)
		x -= 54


func _front() -> void:
	var c := g.c
	var w := wide()
	var h := high()
	match tab:
		0:
			var x := list.position.x + list.size.x - 9 - 26
			for k: String in ["Points", "Mark", "Rating", "Assists", "Goals", "Games"]:
				Look.put(front, k, x, 92, 10.6, Look.HAZE, Look.semi(), 1)
				x -= 54
			if some.is_empty():
				Look.put(front, "Here you will find everybody who has played for you", 24, 120, 14)
				return
			var d: Dictionary = some[0][1]                                    # the greatest of them all
			var r := Rect2(14, 84, 208, h - 92)
			Look.fade(front, r, Color("#d9a531"), Color("#4b3307"), 8)
			Look.sheen(front, r, .16)
			Look.ring(front, r, Color("#ffe39a"), 8, 1.6)
			Look.put(front, "Your greatest player", r.get_center().x, r.position.y + 18, 12.6, Color("#241700"), Look.bold(), 1)
			var z := minf(150, r.size.y - 120)
			_face(front, some[0][0], d, Rect2(r.get_center().x - z * .5, r.position.y + 34, z, z))
			var n: float = 22.0
			while Look.width(d.name, n, Look.head()) > r.size.x - 20:
				n -= .5
			Look.put(front, d.name, r.get_center().x, r.end.y - 66, n, Color.WHITE, Look.head(), 1)
			Look.put(front, "%d games, %d goals" % [d.apps, d.goals], r.get_center().x, r.end.y - 42, 12.6, Color("#ffeec2"), Look.semi(), 1)
			Look.put(front, "Best rating %d" % roundi(d.best), r.get_center().x, r.end.y - 22, 12.6, Color("#ffeec2"), Look.semi(), 1)
		1:
			for k in 11:
				if xi.size() < 11 or xi[k].is_empty():
					continue
				var q: Array = Plan.SHAPES["4-3-3"][k]
				var o := top.spot(Vector2(q[1], q[2]))
				var d: Dictionary = xi[k][1]
				_face(front, xi[k][0], d, Rect2(o.x - 17, o.y - 24, 34, 34))
				var name_: String = d.name.get_slice(" ", d.name.get_slice_count(" ") - 1)
				for s: Vector2 in [Vector2(.8, .9), Vector2(-.8, .5), Vector2(0, 1.3)]:
					Look.put(front, name_, o.x + s.x, o.y + 18 + s.y, 10.8, Color(0, 0, 0, .7), Look.semi(), 1, 92)
				Look.put(front, name_, o.x, o.y + 18, 10.8, Look.CHALK, Look.semi(), 1, 92)
				Look.put(front, "%d games" % d.apps, o.x, o.y + 31, 9.2, Look.LAMP, Look.semi(), 1)
		2: _years(h, w)
		3: _records(w)


func _years(h: float, w: float) -> void:
	var c := g.c
	var x := 214.0
	Look.put(front, "Titles", x, 98, 15, Look.CHALK, Look.head())
	if c.honours.is_empty():
		Look.lines(front, "The first title is still to come. Every cup and every league you win stands here for ever.", 24, 98 + 30, w * .5 - 40, 13, Look.HAZE)
	var some_ := c.honours.duplicate()
	some_.reverse()
	var y := 122.0
	for q: Array in some_:
		if y > h - 12 or c.honours.is_empty():
			break
		front.draw_texture_rect(Look.icon("cup"), Rect2(x, y - 8, 16, 16), false, Look.LAMP)
		Look.put(front, str(q[2]), x + 24, y, 12.6, Look.CHALK, Look.semi(), 0, 170)
		Look.put(front, "%d, %s" % [q[0], q[3]], x + 270, y, 11.4, Look.HAZE, null, 2)
		y += 20
	x = maxf(520, w * .62)
	Look.put(front, "Seasons", x, 98, 15, Look.CHALK, Look.head())
	y = 122
	if c.seasons.is_empty():
		Look.put(front, "Your first season is not over yet", x, y, 12.4, Look.HAZE)
	for k in range(c.seasons.size() - 1, -1, -1):
		var q: Array = c.seasons[k]
		if y > h - 12:
			break
		Look.put(front, str(q[0]), x, y, 12.2, Look.HAZE, Look.semi())
		Look.put(front, q[1], x + 42, y, 12.2, Look.CHALK, Look.semi(), 0, 130)
		Look.put(front, Look.nth(q[2]), w - 74, y, 13.6, Look.LAMP if q[2] == 1 else Look.CHALK, Look.head(), 2)
		Look.put(front, "%d points" % q[3], w - 14, y, 11.4, Look.HAZE, null, 2)
		y += 20


func _records(w: float) -> void:
	var c := g.c
	var some_ := []
	for k: String in ["Biggest win", "Heaviest defeat", "Wins in a row", "Most people", "Goals in one match"]:
		var q: Array = c.hall.records.get(k, [])
		some_.append([k, q[1] if q else "Not yet", str(q[2]) if q else ""])
	for k: Array in [["Most games", "apps"], ["Most goals", "goals"], ["Most assists", "helps"]]:
		var best := []
		for q: Array in some:
			if best.is_empty() or q[1][k[1]] > best[1][k[1]]:
				best = q
		some_.append([k[0], "%s, %d" % [best[1].name, best[1][k[1]]] if best and best[1][k[1]] > 0 else "Not yet", ""])
	var t := c.tally
	some_.append(["Your matches at this club", "%d played, %d won, %d drawn, %d lost" % [t[0], t[1], t[2], t[3]], ""])
	some_.append(["Titles in your career", str(c.honours.size()), ""])
	for k in some_.size():
		@warning_ignore("integer_division")
		var r := Rect2(14 + (k % 2) * ((w - 20) * .5), 86 + (k / 2) * 58, (w - 36) * .5, 50)
		Look.box(front, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 7)
		Look.put(front, some_[k][0], r.position.x + 14, r.position.y + 16, 11.4, Look.LAMP, Look.semi())
		Look.put(front, some_[k][1], r.position.x + 14, r.position.y + 34, 15, Look.CHALK, Look.head(), 0, r.size.x - 70)
		Look.put(front, some_[k][2], r.end.x - 12, r.position.y + 34, 11.4, Look.HAZE, null, 2)
