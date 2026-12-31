class_name PointsSheet extends Sheet
## Where his points came from and where they went: the last sixteen, the newest first.
const ROWS := 8


func build() -> void:
	centre(700, 330)
	title = "Your points: %d" % g.c.stars
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


func draw_inside() -> void:
	var c := g.c
	var some: Array = c.spent.slice(0, ROWS * 2)
	if some.is_empty():
		Look.put(self, "Nothing has been written down yet. From now on every point is.", box.position.x + 18, box.position.y + 70, 12.6, Look.HAZE)
		return
	var w := (box.size.x - 52) * .5
	for k in some.size():
		var x := box.position.x + 18 + (k / ROWS) * (w + 16)
		var y := box.position.y + 64 + (k % ROWS) * 28
		var q: Array = some[k]
		Look.put(self, Day.brief(q[0]).substr(4), x, y, 11, Look.HAZE)
		Look.put(self, q[1], x + 50, y, 12.4, Look.CHALK, Look.semi(), 0, w - 104)
		Look.put(self, "%+d" % q[2], x + w, y, 13, Look.level(90) if q[2] > 0 else Look.level(20), Look.semi(), 2)
		draw_rect(Rect2(x, y + 14, w, 1), Color(1, 1, 1, .08))
	var got := 0
	var gone := 0
	for q: Array in c.spent:
		if c.w.day - int(q[0]) < 30:
			got += maxi(0, q[2])
			gone -= mini(0, q[2])
	Look.put(self, "In the last 30 days: %d earned, %d spent" % [got, gone], box.position.x + 18, box.end.y - 22, 12, Look.HAZE)
