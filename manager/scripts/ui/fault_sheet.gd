class_name FaultSheet extends Sheet
## After the game has closed by itself: what is known about it, for a picture to send.
var words := ""


func about(s: String) -> FaultSheet:
	words = s
	return self


func build() -> void:
	var l := words.split("\n")
	centre(minf(size.x - 40, 700), minf(size.y - 16, 84 + l.size() * 15))
	title = "The game closed by itself. Please send a picture of this"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


func draw_inside() -> void:
	var y := box.position.y + 56
	for s in words.split("\n"):
		if y > box.end.y - 10:
			return
		Look.put(self, s, box.position.x + 18, y, 10.6, Look.CHALK, Look.semi(), 0, box.size.x - 36)
		y += 15
