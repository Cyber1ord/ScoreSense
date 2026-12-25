class_name StatsSheet extends Sheet
## The numbers of a match side by side.
const WHAT := ["Goals", "Shots", "On goal", "Ball", "Corners", "Offsides", "Fouls", "Yellow cards", "Red cards"]
var a: Club
var b: Club
var n := []


func about(home: Club, away: Club, numbers: Array) -> StatsSheet:
	a = home
	b = away
	n = numbers
	return self


func build() -> void:
	centre(480, 300)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


func draw_inside() -> void:
	var mid := box.get_center().x
	var y := box.position.y
	Look.put(self, a.short, mid - 64, y + 26, 16, Look.CHALK, Look.head(), 2, 150)
	Look.put(self, b.short, mid + 64, y + 26, 16, Look.CHALK, Look.head(), 0, 104)
	for k in WHAT.size():
		var yy := y + 58 + k * 25.5
		var p := float(n[0][k])
		var q := float(n[1][k])
		var tail := "%" if k == 3 else ""
		Look.put(self, WHAT[k], mid, yy, 12, Look.HAZE, null, 1)
		Look.put(self, str(int(p)) + tail, mid - 64, yy, 14.5, Look.CHALK, Look.head(), 2)
		Look.put(self, str(int(q)) + tail, mid + 64, yy, 14.5, Look.CHALK, Look.head())
		var most := maxf(1, p + q)
		var full := 88.0
		Look.pill(self, Rect2(mid - 108 - full, yy - 2.5, full, 5), Color(Look.CHALK, .14))
		Look.pill(self, Rect2(mid + 108, yy - 2.5, full, 5), Color(Look.CHALK, .14))
		if p > 0:
			Look.pill(self, Rect2(mid - 108 - maxf(5, full * p / most), yy - 2.5, maxf(5, full * p / most), 5), Look.CHALK if p >= q else Look.HAZE)
		if q > 0:
			Look.pill(self, Rect2(mid + 108, yy - 2.5, maxf(5, full * q / most), 5), Look.CHALK if q >= p else Look.HAZE)
