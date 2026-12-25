class_name Slide extends Control
## A slider: value from 0 to 1
signal moved(v: float)
var value := .5
var step := 0.0
var ink := Look.CHALK
var held := false
var reach := 4.0                                                             # how far above and below a finger still counts


func _init(v := .5) -> void:
	value = v
	mouse_filter = Control.MOUSE_FILTER_STOP


func at(x: float, y: float, w: float, h := 28.0) -> Slide:                   # y = the middle of the line
	position = Vector2(x, y - h * .5)
	size = Vector2(w, h)
	return self


func put_value(v: float) -> void:
	value = clampf(v, 0, 1)
	queue_redraw()


func _draw() -> void:
	var y := size.y * .5
	Look.pill(self, Rect2(0, y - 2.5, size.x, 5), Color(ink, .25))
	draw_circle(Vector2(8.5 + value * (size.x - 17), y), 9.5 if held else 8.5, ink, true, -1, true)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		held = e.pressed
		if e.pressed:
			_go(e.position.x)
		queue_redraw()
		accept_event()
	elif e is InputEventMouseMotion and held:
		_go(e.position.x)
		accept_event()


func _go(x: float) -> void:
	var v := clampf((x - 8.5) / (size.x - 17), 0, 1)
	if step > 0:
		v = roundf(v / step) * step
	if absf(v - value) > .0005:
		value = v
		queue_redraw()
		moved.emit(v)


func _has_point(p: Vector2) -> bool:
	return Rect2(-14, -reach, size.x + 28, size.y + reach * 2).has_point(p)
