class_name Tap extends Control
## Something to press. kind: line (an outline), full (chalk), dark (on a picture), ink and inkline (on paper), bare (letters only), club (the club's colour)
signal tapped
var text := ""
var kind := "line"
var size_ := 12.5
var face := "Semi"
var sign_ := ""                                                              # an icon before the letters
var off := false
var pad := 13.0
var _down := false


func _init(t := "", k := "line", s := 12.5) -> void:
	text = t
	kind = k
	size_ = s
	mouse_filter = Control.MOUSE_FILTER_STOP
	size = Vector2(wide(), 32)


func wide() -> float:
	return Look.width(text, size_, Look.font(face)) + pad * 2 + (18 if sign_ else 0) - (2 if sign_ and text == "" else 0)


func say(t: String) -> void:
	if t != text:
		text = t
		queue_redraw()


func at(x: float, y: float, w := 0.0, h := 32.0) -> Tap:
	position = Vector2(x, y)
	size = Vector2(w if w > 0 else wide(), h)
	return self


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	var ink := Look.CHALK
	match kind:
		"line", "blue": Look.gloss(self, r, Look.BLUE, _down)
		"go", "club":
			Look.gloss(self, r, Look.GO, _down)
			ink = Look.go_ink()
		"full":
			Look.box(self, r, Look.CHALK.darkened(.15) if _down else Look.CHALK, 5)
			ink = Look.NIGHT
		"dark": Look.box(self, r, Look.hue(Color(0.043, 0.059, 0.075), Color(0.068, 0.073, 0.080), .95 if _down else .8), 5)
		"ink":
			Look.box(self, r, Look.INK.lightened(.15) if _down else Look.INK, 5)
			ink = Color.WHITE
		"inkline":
			Look.box(self, r, Look.hue(Color(0.099, 0.144, 0.182), Color(0.119, 0.128, 0.141), .12 if _down else 0.0), 5, Look.hue(Color(0.099, 0.144, 0.182), Color(0.119, 0.128, 0.141), .4), 1.2)
			ink = Look.INK
		"bare": ink = Look.CHALK if not _down else Look.HAZE
	if off:
		ink.a = .38
	var x := size.x * .5
	if sign_:
		var w := Look.width(text, size_, Look.font(face)) + (18 if text else 14)
		draw_texture_rect(Look.icon(sign_), Rect2(x - w * .5 - 1, size.y * .5 - 8, 16, 16), false, ink)
		x += 9
	Look.put(self, text, x, size.y * .5, size_, ink, Look.font(face), 1, size.x - 6)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		if e.pressed:
			_down = not off
			accept_event()
		elif _down:
			_down = false
			accept_event()
			if Rect2(Vector2(-12, -12), size + Vector2(24, 24)).has_point(e.position):
				Beep.play("yes" if kind in ["go", "club"] else "back" if text == "Close" or sign_ == "back" else "tap")
				tapped.emit()
		queue_redraw()


func _has_point(p: Vector2) -> bool:                                         # a finger is broad: at least 40 high
	var more := maxf(0, (40 - size.y) * .5)
	return Rect2(Vector2(-2, -more), size + Vector2(4, more * 2)).has_point(p)
