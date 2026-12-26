class_name PairSheet extends Sheet
## Two men beside each other, skill by skill.
var a: Footballer
var b: Footballer


func about(p: Footballer, q: Footballer) -> PairSheet:
	a = p
	b = q
	return self


func build() -> void:
	centre(520, 340)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 6, 60, 32)).tapped.connect(close)


func draw_inside() -> void:
	var c := g.c
	var mid := box.get_center().x
	var y := box.position.y
	for k in 2:
		var p: Footballer = [a, b][k]
		var s := -1.0 if k == 0 else 1.0
		var x := mid + s * 172
		draw_circle(Vector2(x, y + 48), 31, Color.WHITE, true, -1, true)
		Look.face(self, Rect2(x - 29, y + 19, 58, 58), p, Color("#c5d3e6"), 28.8)
		Look.badge(self, Vector2(x - s * 52, y + 48), 20, p.rating, p.pos)
		Look.put(self, p.last(), x, y + 93, 16, Look.CHALK, Look.head(), 1, 190)
	var rows := [["Age", a.age(c.w.day), b.age(c.w.day), 0], ["Could reach", roundi(a.top), roundi(b.top), 1]]
	for k: int in [0, 1, 2, 3, 4, 5, 6, 8] if a.pos or b.pos else [7, 0, 2, 5, 8]:
		rows.append([Footballer.SKILLS[k], roundi(a.s[k]), roundi(b.s[k]), 1])
	for i in rows.size():
		var q: Array = rows[i]
		var at := y + 118 + i * 20.5
		Look.put(self, q[0], mid, at, 11.6, Look.HAZE, Look.semi(), 1)
		for k in 2:
			var s := -1.0 if k == 0 else 1.0
			var v: int = q[1 + k]
			var better: bool = q[3] and v > q[2 - k]
			Look.put(self, str(v), mid + s * 58, at, 14, Look.FIT if better else Look.CHALK, Look.head(), 1)
			if q[3]:
				var n := 130.0 * v / 100.0
				Look.pill(self, Rect2(mid + s * 78 - (130.0 if k == 0 else 0.0), at - 3, 130, 6), Color(1, 1, 1, .14))
				Look.pill(self, Rect2(mid + s * 78 - (n if k == 0 else 0.0), at - 3, n, 6), Look.FIT if better else Look.hue(Color("#8daec9"), Color("#939aa4")))
