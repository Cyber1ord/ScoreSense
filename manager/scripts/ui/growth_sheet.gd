class_name GrowthSheet extends Sheet
## Who gets better and who gets older.
var up: Array[Footballer] = []
var down: Array[Footballer] = []
var better := Rows.new()
var older := Rows.new()


func build() -> void:
	centre(640, minf(size.y - 24, 356))
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	var c := g.c
	var day := c.w.day
	up.assign(c.club.men.filter(func(p): return c.gain(p) > .25))
	up.sort_custom(func(a, b): return c.gain(a) > c.gain(b))
	down.assign(c.club.men.filter(func(p): return World.fall(p.years(day), p.pos == 0) > .1))
	down.sort_custom(func(a, b): return World.fall(a.years(day), a.pos == 0) > World.fall(b.years(day), b.pos == 0))
	for q: Array in [[better, up, 14, 350, _up], [older, down, 380, 246, _old]]:
		add(q[0].at(box.position.x + q[2], box.position.y + 52, q[3], box.size.y - 62))
		q[0].high = 46
		q[0].draw_row = q[4]
		q[0].fill(q[1].size())
		q[0].picked.connect(func(i):
			var p: Footballer = q[1][i]
			var game := g
			close()
			game.go("squad", p))


func draw_inside() -> void:
	Look.put(self, "Getting better", box.position.x + 18, box.position.y + 27, 17, Look.CHALK, Look.head())
	Look.put(self, "Getting older", box.position.x + 384, box.position.y + 27, 17, Look.CHALK, Look.head())
	if up.is_empty():
		Look.put(self, "Nobody is young enough", box.position.x + 18, box.position.y + 70, 12.5, Look.HAZE)
	if down.is_empty():
		Look.put(self, "Nobody", box.position.x + 384, box.position.y + 70, 12.5, Look.HAZE)


func _up(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := g.c
	var p := up[i]
	var y := r.position.y
	Look.face(on, Rect2(3, y + 4, 38, 38), p)
	Look.put(on, "%s, %d" % [p.last(), p.age(c.w.day)], 50, y + 14, 12.6, Look.CHALK, Look.semi(), 0, 170)
	var may := Day.next(5, 31, c.w.day)
	var soon := p.rating + c.gain(p) * (may - c.w.day) / 365.25
	Look.put(on, "%d by May, could reach %d" % [roundi(soon), roundi(p.top)], 50, y + 31, 11.2, Look.HAZE)
	var x := r.size.x - 112
	Look.bar(on, Rect2(x, y + 20, 70, 5), clampf(1.0 - (p.top - p.rating) / 20.0, .05, 1), Look.FIT)
	Look.rate(on, Rect2(r.size.x - 34, y + 13, 26, 20), p.rating, p.pos, 14)


func _old(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := g.c
	var p := down[i]
	var y := r.position.y
	Look.face(on, Rect2(3, y + 4, 38, 38), p)
	Look.put(on, "%s, %d" % [p.last(), p.age(c.w.day)], 50, y + 14, 12.6, Look.CHALK, Look.semi(), 0, 140)
	Look.put(on, "Loses about %.1f a year" % World.fall(p.years(c.w.day), p.pos == 0), 50, y + 31, 11.2, Look.HAZE)
	Look.rate(on, Rect2(r.size.x - 34, y + 13, 26, 20), p.rating, p.pos, 14)
