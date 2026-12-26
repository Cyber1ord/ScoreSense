extends Page
## The star scout's folder: a leather cover, one sheet of paper for each player, and a stamp for those he wants.
const PAPER := Color("#ece8dc")
const INK_ := Color("#2a2723")
const RED := Color("#b3231c")
var at := -1                                                                 # -1 the cover, then one sheet after the other, then all together
var t := 1.0                                                                 # how far the last sheet has slid away
var stamp := 0.0
var _turn := Transform2D.IDENTITY                                           # how the paper lies that is being drawn
var yes := Tap.new("Approve", "go", 14)
var no := Tap.new("Put aside", "blue", 14)


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	add(yes)
	add(no)
	yes.tapped.connect(func(): _next(true))
	no.tapped.connect(func(): _next(false))


func open(_what = null) -> void:
	at = -1 if not g.c.star.seen else men().size()
	t = 1.0


func men() -> Array:
	return g.c.star.found


func veil() -> Array:
	return [1, 1, 1]


func arc() -> Array:
	return ["Go on", "to the transfers"] if at >= men().size() else ["", ""]


func arc_tapped() -> void:
	g.go("transfers")


func _next(good: bool) -> void:
	if at < 0 or at >= men().size():
		return
	var p: Footballer = men()[at]
	if good and not g.c.star.yes.has(p.id):
		g.c.star.yes.append(p.id)
	stamp = .55 if good else .0
	t = 0.0
	at += 1
	if at >= men().size():
		g.c.star.seen = true
		g.save_game()
	fresh()
	g.fresh_arc()


func fresh() -> void:
	var h := high()
	var on := at >= 0 and at < men().size()
	yes.visible = on
	no.visible = on
	yes.at(wide() * .5 + 150, h * .5 - 6, 150, 42)
	no.at(wide() * .5 + 150, h * .5 + 48, 150, 38)
	queue_redraw()
	super()


func _process(dt: float) -> void:
	if t < 1 and is_visible_in_tree():
		if stamp > 0:
			stamp -= dt
		else:
			t = minf(1, t + dt * 2.6)
		queue_redraw()


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
		accept_event()
		if at < 0:
			at = 0
			fresh()
		elif at >= men().size():
			for k in men().size():
				if small(k).has_point(e.position):
					g.sheet(PlayerSheet.new().about(men()[k]))


func small(k: int) -> Rect2:
	@warning_ignore("integer_division")
	var n := ceili(men().size() / 2.0)
	var w := minf(190, (wide() - 60 - (n - 1) * 10) / n)
	@warning_ignore("integer_division")
	return Rect2((wide() - n * w - (n - 1) * 10) * .5 + (k % n) * (w + 10), 82 + (k / n) * 122, w, 114)


func _desk() -> void:
	var r := Rect2(-60, 0, wide() + 120, high())
	Look.fade(self, r, Color("#5c3218"), Color("#2a1509"))
	for k in 26:                                                             # the grain of the wood
		var y := k * high() / 26.0 + sin(k * 2.4) * 5
		var pts := PackedVector2Array()
		for j in 25:
			var x := -60 + j * (wide() + 120) / 24.0
			pts.append(Vector2(x, y + sin(x * .008 + k) * 3 + sin(x * .021 + k * 1.7) * 1.2))
		draw_polyline(pts, Color(.09, .035, .01, .16 + .10 * sin(k * 5.1)), 1.4 + 1.2 * absf(sin(k * 3.3)), true)
	Look.glow(self, Rect2(wide() * .5 - 330, -70, 660, high() + 120), Color(1, .74, .42, .30))
	Look.fade(self, Rect2(-60, high() - 110, wide() + 120, 111), Color(0, 0, 0, 0), Color(0, 0, 0, .55))


func _leather(r: Rect2) -> void:
	Look.box(self, Rect2(r.position + Vector2(5, 7), r.size), Color(0, 0, 0, .35), 9)
	Look.fade(self, r, Color("#4a2d1c"), Color("#2c180d"), 9)
	Look.glow(self, r.grow(-20), Color(1, .8, .6, .10))
	var d := r.grow(-8)                                                      # the seam
	for s in 4:
		var a: Vector2 = [d.position, Vector2(d.end.x, d.position.y), d.end, Vector2(d.position.x, d.end.y)][s]
		var b: Vector2 = [Vector2(d.end.x, d.position.y), d.end, Vector2(d.position.x, d.end.y), d.position][s]
		var n := int(a.distance_to(b) / 7)
		for k in range(1, n):
			draw_line(a.lerp(b, k / float(n)), a.lerp(b, (k + .55) / n), Color("#a9835c", .8), 1.1, true)


## words that turn with the paper
func _say(text: String, x: float, y: float, size_: float, ink: Color, font: Font = null, align := 0, room := 0.0) -> void:
	font = font if font else Look.semi()
	var n := roundi(size_ * 4)                                               # drawn large and made small: sharp on every phone
	var w := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, n).x / 4
	var k := minf(1, room / w) if room > 0 and w > 0 else 1.0
	w *= k
	x -= w * .5 if align == 1 else w if align == 2 else 0.0
	var t_ := _turn
	draw_set_transform_matrix(t_ * Transform2D(0, Vector2(k, k) * .25, 0, Vector2(x, y + (font.get_ascent(n) - font.get_descent(n)) * .125 * k)))
	draw_string(font, Vector2.ZERO, text, HORIZONTAL_ALIGNMENT_LEFT, -1, n, ink)
	draw_set_transform_matrix(t_)


func _stamp(o: Vector2, word: String, size_ := 21.0, ink := RED, turn := -.22) -> void:
	_turn = Transform2D(turn, o)
	draw_set_transform_matrix(_turn)
	var w := Look.width(word, size_, Look.heavy())
	Look.ring(self, Rect2(-w * .5 - 10, -size_ * .78, w + 20, size_ * 1.56), Color(ink, .82), 4, 2.4)
	_say(word, 0, 0, size_, Color(ink, .82), Look.heavy(), 1)
	_turn = Transform2D.IDENTITY
	draw_set_transform(Vector2.ZERO, 0)


func _paper(p: Footballer, o: Vector2, turn: float, stamped: bool) -> void:
	_turn = Transform2D(turn, o)
	draw_set_transform_matrix(_turn)
	var z := Vector2(236, 318)
	var r := Rect2(-z * .5, z)
	Look.box(self, Rect2(r.position + Vector2(3, 5), z), Color(0, 0, 0, .28), 2)
	Look.fade(self, r, PAPER, PAPER.darkened(.07), 2)
	var c := g.c
	var club: Club = c.w.clubs[p.club]
	var y := r.position.y
	Look.shirt(self, club, Vector2(0, y + 27), 30)
	_say(club.name, 0, y + 54, 14, INK_, Look.head(), 1, 214)
	Look.stars(self, 0, y + 73, Look.man_stars(p.rating), 13, 1)
	draw_circle(Vector2(0, y + 121), 36, Color("#8ba3bd"), true, -1, true)
	Look.face(self, Rect2(-34, y + 86, 68, 68), p, Color(0, 0, 0, 0), 34)
	_say(p.name, 0, y + 170, 15.5, INK_, Look.head(), 1, 216)
	var t_ := c.could_reach(p)
	var rows := [["Age", str(p.age(c.w.day))], ["Position", Footballer.PLACE[p.pos]], ["Rating", "%d, could reach %d" % [roundi(p.rating), t_.x]], ["Price", Money.text(Market.ask(p, c.w))]]
	for k in 4:
		var b := y + 192 + k * 19
		_say(rows[k][0], r.position.x + 15, b, 10, Color(INK_, .6), Look.semi())
		_say(rows[k][1], r.end.x - 15, b, 12.4, INK_, Look.bold(), 2)
		draw_line(Vector2(r.position.x + 14, b + 9), Vector2(r.end.x - 14, b + 9), Color(INK_, .16), 1)
	Look.flag(self, Look.nation(c.w, p), r.position.x + 50, y + 192, 15)
	var some := Array(p.knacks())
	for k in mini(2, some.size()):
		var b := Rect2(r.position.x + 14, y + 267 + k * 23, z.x - 28, 20)
		Look.box(self, b, Color("#24425c") if some[k] < Footballer.ALWAYS else Color("#8a5a08"), 3)
		_say(Footballer.KNACKS[some[k]][0], b.position.x + 8, b.get_center().y, 11, Color.WHITE, Look.bold())
		_say("level %d" % p.level(some[k]), b.end.x - 8, b.get_center().y, 10, Color(1, 1, 1, .8), Look.semi(), 2)
	_turn = Transform2D.IDENTITY
	draw_set_transform(Vector2.ZERO, 0)
	if stamped:
		_stamp(o + Vector2(-44, 58), "APPROVED", 23)


func _draw() -> void:
	_desk()
	var h := high()
	var m := men()
	var o := Vector2(wide() * .5 - 60, h * .5 + 22)
	if m.is_empty():
		_leather(Rect2(o.x - 120, 70, 240, 290))
		_stamp(o, "EMPTY", 24, Color("#e2c9a4"))
		return
	if at < 0:
		for k in 3:
			draw_set_transform(Vector2(o.x + 60 + k * 2, 60 + k * 2), .012 * (k - 1))
			Look.box(self, Rect2(-112, 0, 226, 280), PAPER.darkened(.10 - k * .04), 2)
		draw_set_transform(Vector2.ZERO, 0)
		_leather(Rect2(o.x + 60 - 122, 82, 250, 320))
		_stamp(Vector2(o.x + 62, 200), "CONFIDENTIAL", 25, Color("#120a05"), -.2)
		Look.put(self, "The star scout has seen %d players" % m.size(), o.x + 62, 290, 13, Color("#e2c9a4"), Look.semi(), 1)
		Look.put(self, "Touch to open", o.x + 62, 312, 12, Color("#e2c9a4", .75), null, 1)
		return
	if at < m.size() or t < 1:
		var left := m.size() - at
		for k in range(mini(3, left - 1), 0, -1):                            # the sheets below
			draw_set_transform(o + Vector2(k * 3, k * 2), .02 * (1 if k % 2 else -1))
			Look.box(self, Rect2(-118, -159, 236, 318), PAPER.darkened(.05 * k), 2)
		draw_set_transform(Vector2.ZERO, 0)
		if at < m.size():
			_paper(m[at], o, 0, false)
		if t < 1 and at > 0:                                                 # the one he has just decided about
			var e := t * t
			_paper(m[at - 1], o + Vector2(-e * 620, e * 60), -e * .4, g.c.star.yes.has(m[at - 1].id))
		if at < m.size():
			Look.put(self, "%d of %d" % [at + 1, m.size()], wide() * .5 + 225, h * .5 - 26, 13, Color("#f0dcc0"), Look.semi(), 1)
		return
	Look.put(self, "The star scout's folder", wide() * .5, 62, 16, Color("#f3e6d2"), Look.head(), 1)
	for k in m.size():
		var r := small(k)
		var p: Footballer = m[k]
		var good: bool = g.c.star.yes.has(p.id)
		Look.box(self, Rect2(r.position + Vector2(2, 4), r.size), Color(0, 0, 0, .3), 3)
		Look.box(self, r, PAPER if good else PAPER.darkened(.22), 3)
		Look.face(self, Rect2(r.position + Vector2(8, 8), Vector2(52, 52)), p, Color("#8ba3bd"), 4)
		Look.put(self, p.last(), r.position.x + 68, r.position.y + 17, 13, INK_, Look.head(), 0, r.size.x - 74)
		Look.put(self, "%s %d, %d years" % [Footballer.POS[p.pos], roundi(p.rating), p.age(g.c.w.day)], r.position.x + 68, r.position.y + 35, 10.6, Color(INK_, .75), Look.semi(), 0, r.size.x - 74)
		Look.put(self, Money.text(Market.ask(p, g.c.w)), r.position.x + 68, r.position.y + 52, 12, INK_, Look.bold())
		var some := Array(p.knacks())
		Look.put(self, ", ".join(some.slice(0, 2).map(func(x): return Footballer.KNACKS[x][0])), r.position.x + 9, r.position.y + 75, 10.4, Color("#8a5a08"), Look.bold(), 0, r.size.x - 16)
		if good:
			_stamp(Vector2(r.end.x - 46, r.end.y - 18), "APPROVED", 12, RED, -.1)
		else:
			Look.put(self, "Put aside", r.position.x + 9, r.end.y - 16, 10.4, Color(INK_, .55), Look.semi())
	Look.put(self, "Touch a player to see everything about him", 24, h - 22, 11.4, Color("#f0dcc0", .85))
