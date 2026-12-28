class_name Strategies extends Control
## The little menu with everything he can change about how his team plays: on the line-up page above its button, in a match when it is stopped.
signal chosen(what: int)
const NAMES := ["Tactical options", "Set players", "Formation", "Man-marking"]
var title := "Strategies"
var taps: Array[Tap] = []
var go := Tap.new("Play on", "go", 13)


func _init(match_ := false) -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false
	var h := 32.0
	for k in 4:
		var t := Tap.new(NAMES[k], "blue", 13)
		t.at(9, 30 + k * (h + 6), 180, h)
		t.tapped.connect(func(): chosen.emit(k))
		add_child(t)
		taps.append(t)
	size = Vector2(198, 30 + 4 * (h + 6) + 3)
	if match_:
		go.at(9, 30 + 4 * (h + 6), 180, h)
		go.tapped.connect(func(): chosen.emit(4))
		add_child(go)
		size.y += h + 6


func _draw() -> void:
	Look.box(self, Rect2(1, 4, size.x, size.y), Color(0, 0, 0, .35), 8)
	Look.fade(self, Rect2(Vector2.ZERO, size), Look.hue(Color("#22394d"), Color("#33373f")), Look.hue(Color("#142333"), Color("#1f2227")), 7)
	Look.ring(self, Rect2(Vector2.ZERO, size), Look.hue(Color("#7398b5"), Color("#828994")), 7, 1.2)
	Look.put(self, title, size.x * .5, 16, 11.8, Look.HAZE, Look.semi(), 1, size.x - 16)
