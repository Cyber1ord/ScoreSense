class_name PressSheet extends Sheet
## The papers ask, he answers. Three ways, each with what it does; then what they write about it.
var said := ""
var back := Tap.new("", "bare")


func build() -> void:
	centre(620, 262)
	title = "Press conference"
	add(Tap.new("Not now", "bare").at(box.end.x - 92, box.position.y + 8, 78, 32)).tapped.connect(close)


func spot(k: int) -> Rect2:
	return Rect2(box.position.x + 16 + k * 199, box.position.y + 98, 190, 148)


func _way(x: float, up: String, down: String) -> Array:
	return [up if x > 0 else down, Look.level(90) if (x > 0) != (up == "stronger") else Look.level(20)]   # a stronger opponent is bad news


func draw_inside() -> void:
	if said:
		Look.lines(self, said, box.position.x + 18, box.position.y + 96, box.size.x - 40, 17, Look.CHALK, Look.semi())
		return
	if not g.c.press.has("now"):
		return
	var q: Array = g.c.press.now
	Look.lines(self, "“%s”" % q[1], box.position.x + 18, box.position.y + 60, box.size.x - 40, 14.5, Look.CHALK, Look.semi())
	for k in 3:
		var a: Array = Press.ALL[q[0]][2][k]
		var r := spot(k)
		Look.fade(self, r, Look.hue(Color("#334553"), Color("#383b40")), Look.hue(Color("#1e2a34"), Color("#232528")), 7)
		Look.ring(self, r, Look.EDGE, 7, 1.2)
		Look.lines(self, a[0], r.position.x + 13, r.position.y + 23, r.size.x - 24, 14.5, Look.CHALK, Look.head(), 1.15)
		var y := r.end.y - 14
		for x: Array in [["Your men", a[1]], ["The board", a[2]], ["Your next opponent", a[4] * 100]]:
			if x[1]:
				var w := _way(x[1], "stronger" if x[0].begins_with("Your next") else "happier", "weaker" if x[0].begins_with("Your next") else "less happy")
				Look.put(self, x[0], r.position.x + 13, y, 11, Look.HAZE)
				Look.put(self, w[0], r.end.x - 12, y, 11, w[1], Look.semi(), 2)
				y -= 17


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed and said == "":
		for k in 3:
			if spot(k).has_point(e.position):
				accept_event()
				Beep.play("switch")
				said = Press.answer(g.c, k)
				g.c.desk = g.c.desk.filter(func(m): return m.kind != "press")
				queue_redraw()
				return
	super(e)
