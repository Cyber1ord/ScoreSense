class_name RulesSheet extends Sheet
## The rules of the next match, before he plays it.
var m := PackedInt32Array()
var rows := []


func about(m_: PackedInt32Array) -> RulesSheet:
	m = m_
	return self


func build() -> void:
	centre(640, 352)
	rows = Rulebook.of(g.c, m)
	title = "Rules: %s" % g.c.title(m)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


func draw_inside() -> void:
	var y := box.position.y + 62
	for r: Array in rows:
		Look.put(self, r[0], box.position.x + 18, y, 12.6, Look.CHALK, Look.semi())
		var high := Look.lines(self, r[1], box.position.x + 138, y, box.size.x - 160, 12, Look.CHALK)
		y += maxf(high, 15) + 13
		if r != rows[-1]:
			draw_rect(Rect2(box.position.x + 18, y - 14, box.size.x - 36, 1), Color(1, 1, 1, .10))
