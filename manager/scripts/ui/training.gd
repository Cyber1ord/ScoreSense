extends Page
## The week: what the team trains, how fresh it will be on match day, who gets better and who gets older.
const KIND := {"r": [Color(.384, .784, .388, .24), Color("#bfe8bf")], "l": [Color(.933, .945, .918, .16), Color("#eef1ea")],
	"m": [Color(1, .808, .329, .28), Color("#ffe3a0")], "h": [Color(1, .435, .306, .34), Color("#ffc9bb")]}
const X := 76.0
const WIDE := 65.4
const GAP := 5.0
var better := Rows.new()
var older := Rows.new()
var up: Array[Footballer] = []
var down: Array[Footballer] = []
var _down := Vector2(-1, -1)


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	for r: Rows in [better, older]:
		add(r)
		r.lines = false
	better.high = 42
	older.high = 34
	better.draw_row = _up
	older.draw_row = _old
	better.picked.connect(func(i): g.go("squad", up[i]))
	older.picked.connect(func(i): g.go("squad", down[i]))


func fresh() -> void:
	var c := g.c
	var day := c.w.day
	up.assign(c.club.men)
	up = up.filter(func(p): return c.gain(p) > .3)
	var use := func(p: Footballer) -> float: return c.gain(p) + (p.rating - c.club.level) * .1 # who matters: he learns fast and is near the first team
	up.sort_custom(func(a, b): return use.call(a) > use.call(b))
	up = up.slice(0, 3 if high() < 440 else 4)
	down.assign(c.club.men)
	down = down.filter(func(p): return World.fall(p.years(day), p.pos == 0) > .2)
	down.sort_custom(func(a, b): return World.fall(a.years(day), a.pos == 0) > World.fall(b.years(day), b.pos == 0))
	down = down.slice(0, 2)
	better.at(594, 70, wide() - 594 - 8, up.size() * 42)
	better.fill(up.size())
	older.at(594, 70 + up.size() * 42 + 30, 176, down.size() * 34)
	older.fill(down.size())
	super()


func first() -> int:
	return g.c.w.day - 2


func cell(i: int, k: int) -> Rect2:
	return Rect2(X + i * (WIDE + GAP), 70 + k * 46, WIDE, 41)


## the match of a day, or nothing
func game(d: int) -> PackedInt32Array:
	for m in g.c.league().of(g.c.club.i, true):
		if m[0] == d:
			return m
	return PackedInt32Array()


func _gui_input(e: InputEvent) -> void:
	if not (e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT):
		return
	accept_event()
	if e.pressed:
		_down = e.position
		return
	if _down.distance_to(e.position) > 14:
		return
	for i in 7:
		var d := first() + i
		for k in 2:
			if cell(i, k).grow(2).has_point(e.position):
				if d < g.c.w.day:
					g.say("That day is over")
				elif not game(d).is_empty():
					g.go("tactics")
				elif g.c.plan_day(d)[k] == "Travel":
					g.say("The team is on the road")
				else:
					g.sheet(SessionSheet.new().about(d, k))
				return
	var y := _extra_y()
	for k in 4:
		if Rect2(150 + k * 106, y - 18, 104, 36).has_point(e.position):
			g.sheet(ExtraSheet.new().about(k))
			return


func _extra_y() -> float:
	return minf(high() - 28, 362)


func _draw() -> void:
	var c := g.c
	var today := c.w.day
	draw_line(Vector2(586, 38), Vector2(586, high()), Look.LINE, 1.5)
	for i in 7:
		var d := first() + i
		var p := Day.parts(d)
		var mid := X + i * (WIDE + GAP) + WIDE * .5
		Look.put(self, "%s %d" % [Day.WEEK[Day.week(d)].left(3), p[2]], mid, 56, 12.5, Look.CHALK if d == today else Look.HAZE, Look.bold() if d == today else Look.slim(), 1)
		var m := game(d)
		var a := .5 if d < today else 1.0
		if not m.is_empty():
			var o := g.other(m)
			Look.box(self, Rect2(X + i * (WIDE + GAP), 70, WIDE, 87), Color(Skinned.main, a), 4)
			var ink := Color(Skinned.ink, a)
			var s: String = o.short
			Look.put(self, s, mid, 106, 12.5 if Look.width(s, 12.5, Look.semi()) < 60 else 10.5, ink, Look.semi(), 1, WIDE - 4)
			var mine := m[1] == c.club.i
			Look.put(self, ("at home" if mine else "away") if m[3] < 0 else "%d – %d" % [m[3], m[4]], mid, 122, 12, ink, Look.slim() if m[3] < 0 else Look.bold(), 1)
			continue
		var s := c.plan_day(d)
		for k in 2:
			var r := cell(i, k)
			var x: String = s[k]
			var col: Array = KIND[Career.WORK[x][1]]
			Look.box(self, r, col[0] * Color(1, 1, 1, a), 4)
			Look.put(self, x, mid, r.get_center().y, 12, Color(col[1], a), Look.semi(), 1, WIDE - 6)
	_energy()
	var y := _extra_y()
	Look.put(self, "Extra work", X, y, 12.5, Look.CHALK, Look.semi())
	for k in 4:
		var x := 150.0 + k * 106
		if k < c.extra.size():
			var p: Footballer = c.extra[k][0]
			var s := Skinned.disc(c.club, p)
			Look.disc(self, Vector2(x + 13, y), 13, p.num, p.energy, s[0], s[1])
			Look.put(self, Footballer.SKILLS[c.extra[k][1]], x + 32, y, 12.5, Look.CHALK, null, 0, 74)
		else:
			draw_arc(Vector2(x + 13, y), 11.5, 0, TAU, 40, Color(Look.CHALK, .4), 1.3, true)
			draw_line(Vector2(x + 8, y), Vector2(x + 18, y), Look.HAZE, 1.5)
			draw_line(Vector2(x + 13, y - 5), Vector2(x + 13, y + 5), Look.HAZE, 1.5)
			Look.put(self, "Add", x + 32, y, 12.5, Look.HAZE)
	Look.put(self, "Getting better", 600, 57, 16, Look.CHALK, Look.head())
	if up.is_empty():
		Look.put(self, "Nobody is young enough", 600, 84, 12.5, Look.HAZE)
	if not down.is_empty():
		Look.put(self, "Getting older", 600, older.position.y - 13, 16, Look.CHALK, Look.head())


## the energy of the first eleven: what was, and what will be if the week stays as it is
func _energy() -> void:
	var c := g.c
	var today := c.w.day
	var top := 200.0
	var high_ := _extra_y() - 24 - top
	var low := 40.0
	var y := func(e: float) -> float: return top + (100 - clampf(e, low, 100)) / (100 - low) * high_
	var x := func(d: int) -> float: return X + (d - first()) * (WIDE + GAP) + WIDE * .5
	Look.put(self, "Energy of the first eleven", X, 177, 12.5, Look.CHALK, Look.semi())
	for v: int in [100, 75, 50]:
		draw_line(Vector2(X + 24, y.call(v)), Vector2(X + 488, y.call(v)), Color(Look.CHALK, .16), 1)
		Look.put(self, str(v), X, y.call(v), 11, Look.HAZE)
	var past := []
	for q: Array in c.energies:
		if q[0] >= first() and q[0] < today:
			past.append([Vector2(x.call(q[0]), y.call(q[1])), q[1], false])
	var now := c.eleven_energy()
	past.append([Vector2(x.call(today), y.call(now)), now, false])
	var next := [past[-1]]
	var said := false
	for q: Array in c.forecast(5):
		if q[0] - first() > 6:
			break
		var after := q.size() > 3
		var at := Vector2(x.call(q[0]) + (0.0 if not q[2] else 14.0 if after else -14.0), y.call(q[1]))
		if q[0] == today and not after:
			continue
		next.append([at, q[1], after])
		if q[2] and not said and not after:
			said = true
			var e2 := maxf(20, float(q[1]) - c.club.plan.burns() * .97)
			Look.parts(self, [["%s at kick-off " % ("Today" if q[0] == today else Day.WEEK[Day.week(q[0])]), Look.HAZE], [str(roundi(q[1])), Look.level(q[1]), Look.semi()],
				[", after the match ", Look.HAZE], [str(roundi(e2)), Look.level(e2), Look.semi()]], X + 488, 177, 12.5, 2)
	if past.size() > 1:
		draw_polyline(PackedVector2Array(past.map(func(q): return q[0])), Look.CHALK, 2.6, true)
	for k in range(1, next.size()):
		var a: Vector2 = next[k - 1][0]
		var b: Vector2 = next[k][0]
		var n := maxi(1, int(a.distance_to(b) / 5))
		for j in range(0, n, 2):
			draw_line(a.lerp(b, float(j) / n), a.lerp(b, minf(1, float(j + 1) / n)), Look.CHALK, 2.2, true)
	var all := past + next.slice(1)
	for k in all.size():
		var q: Array = all[k]
		var here: bool = k == past.size() - 1
		draw_circle(q[0], 7 if here else 5.5, Look.NIGHT, true, -1, true)
		draw_circle(q[0], 5.4 if here else 3.8, Look.level(q[1]), true, -1, true)
		var under: bool = q[2] or (k > 0 and k < all.size() - 1 and all[k - 1][1] > q[1] and all[k + 1][1] > q[1])
		Look.put(self, str(roundi(q[1])), q[0].x, q[0].y + (14 if under else -13), 12.5, Look.CHALK, Look.bold(), 1)


func _up(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := g.c
	var p := up[i]
	var s := Skinned.disc(c.club, p)
	var y := r.position.y
	Look.disc(on, Vector2(20, y + 18), 13, p.num, p.energy, s[0], s[1])
	Look.put(on, "%s, %d" % [p.last(), p.age(c.w.day)], 42, y + 9, 12.5, Look.CHALK, Look.semi(), 0, r.size.x - 80)
	Look.put(on, str(roundi(p.rating)), r.size.x - 6, y + 9, 12.5, Look.CHALK, null, 2)
	var may := Day.next(5, 31, c.w.day)
	var soon := p.rating + c.gain(p) * (may - c.w.day) / 365.25
	Look.bar(on, Rect2(42, y + 18, r.size.x - 48, 6), clampf(1.0 - (p.top - p.rating) / 20.0, .05, 1), Look.FIT)
	Look.put(on, "%d by May, could reach %d" % [roundi(soon), roundi(p.top)], 42, y + 32, 11, Look.HAZE)


func _old(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := g.c
	var p := down[i]
	var s := Skinned.disc(c.club, p)
	var y := r.position.y
	Look.disc(on, Vector2(20, y + 17), 13, p.num, p.energy, s[0], s[1])
	Look.put(on, "%s, %d" % [p.last(), p.age(c.w.day)], 42, y + 10, 12.5, Look.CHALK, Look.semi(), 0, r.size.x - 44)
	Look.put(on, "Loses about %.1f a year" % World.fall(p.years(c.w.day), p.pos == 0), 42, y + 25, 11, Look.HAZE)
