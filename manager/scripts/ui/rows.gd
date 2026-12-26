class_name Rows extends Control
## A long list that follows the finger. It only draws what can be seen.
signal picked(i: int)
var count := 0
var high := 27.0
var chosen := -1
var draw_row := Callable()                                                   # (list, i, rect)
var pos := 0.0
var _v := 0.0
var _from := 0.0
var _at := Vector2.ZERO
var _down := false
var _moved := false
var lines := true
var columns := 1                                                             # more than one: cards beside each other
var tail := 0.0                                                              # empty space after the last row, where the big button covers the list


func _init() -> void:
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_STOP


func at(x: float, y: float, w: float, h: float) -> Rows:
	position = Vector2(x, y)
	size = Vector2(w, h)
	return self


func fill(n: int, keep := false) -> void:
	count = n
	if not keep:
		pos = 0
	pos = clampf(pos, 0, most())
	_v = 0
	queue_redraw()


func rows() -> int:
	return ceili(count / float(columns))


func most() -> float:
	return maxf(0, rows() * high + tail - size.y)


func show_row(i: int) -> void:
	@warning_ignore("integer_division")
	i = i / columns
	if i * high < pos:
		pos = i * high
	elif (i + 1) * high > pos + size.y:
		pos = (i + 1) * high - size.y
	queue_redraw()


func _draw() -> void:
	var first := maxi(0, int(pos / high))
	if columns > 1:
		var w := (size.x - 5) / columns
		for i in range(first * columns, mini(count, (first + int(size.y / high) + 2) * columns)):
			@warning_ignore("integer_division")
			draw_row.call(self, i, Rect2((i % columns) * w, (i / columns) * high - pos, w, high))
	for i in range(first, mini(count, first + int(size.y / high) + 2)) if columns == 1 else []:
		var r := Rect2(0, i * high - pos, size.x, high)
		if i == chosen and lines:
			draw_rect(r, Color(0.933, 0.945, 0.918, 0.12))
		if lines and i > 0:
			draw_line(Vector2(0, r.position.y), Vector2(size.x, r.position.y), Look.THIN, 1.0)
		draw_row.call(self, i, r)
	if most() > 0:
		var h := size.y * size.y / (rows() * high + tail)
		Look.pill(self, Rect2(size.x - 3, pos / most() * (size.y - h), 2.5, h), Color(0.933, 0.945, 0.918, .3 if _down or absf(_v) > 5 else .13))


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_LEFT:
			if e.pressed:
				_down = true
				_moved = absf(_v) > 60
				_v = 0
				_from = pos
				_at = e.position
			elif _down:
				_down = false
				if not _moved:
					var i := int((e.position.y + pos) / high) * columns + clampi(int(e.position.x / (size.x - 5) * columns), 0, columns - 1)
					if i >= 0 and i < count:
						Beep.play("tap")
						picked.emit(i)
				queue_redraw()
			accept_event()
		elif e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_DOWN, MOUSE_BUTTON_WHEEL_UP]:
			pos = clampf(pos + (high * 2 if e.button_index == MOUSE_BUTTON_WHEEL_DOWN else -high * 2), 0, most())
			queue_redraw()
	elif e is InputEventMouseMotion and _down:
		var d: float = _at.y - e.position.y
		if absf(d) > 7:
			_moved = true
		if _moved:
			pos = clampf(_from + d, -24, most() + 24)
			_v = lerpf(_v, -e.velocity.y, .4)
			queue_redraw()
		accept_event()


func _process(dt: float) -> void:
	if _down:
		return
	if absf(_v) > 4:
		pos += _v * dt
		_v *= exp(-dt * 3.2)
		queue_redraw()
	if pos < 0 or pos > most():
		var to := clampf(pos, 0, most())
		pos = lerpf(pos, to, 1 - exp(-dt * 14))
		_v *= .8
		if absf(pos - to) < .3:
			pos = to
			_v = 0
		queue_redraw()
