class_name Tile extends Control
## A picture with two lines at its foot that leads to another page.
signal tapped
var title := ""
var text := ""
var ink := Look.HAZE
var paint := Callable()                                                      # (tile, rect): draws the picture
var _over := Control.new()
var _down := false


func _init(t := "") -> void:
	title = t
	mouse_filter = Control.MOUSE_FILTER_STOP
	_over.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_over.draw.connect(_words)
	add_child(_over)
	resized.connect(func():
		_over.size = size
		pivot_offset = size * .5)


func at(x: float, y: float, w: float, h: float) -> Tile:
	position = Vector2(x, y)
	size = Vector2(w, h)
	return self


func say(s: String, color := Look.HAZE) -> void:
	text = s
	ink = color
	_over.queue_redraw()


## something that is drawn by itself, under the words
func put_in(c: Control) -> Control:
	add_child(c)
	move_child(c, 0)
	return c


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	Look.fade(self, r, Color("#2a4166"), Color("#13203a"), 7)
	if paint.is_valid():
		paint.call(self, r)


func _words() -> void:
	var h := size.y
	Look.fade(_over, Rect2(0, h - 66, size.x, 66), Color(.031, .059, .106, 0), Color(.031, .059, .106, .97), 7, false, 12)
	Look.ring(_over, Rect2(Vector2.ZERO, size), Look.CHALK if _down else Color(Look.CHALK, .30), 7, 1.5)
	Look.put(_over, title, 10, h - 30, 15.5, Look.CHALK, Look.head())
	Look.put(_over, text, 10, h - 14, 10.8, ink, Look.semi(), 0, size.x - 16)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		accept_event()
		if e.pressed:
			_down = true
		elif _down:
			_down = false
			if Rect2(Vector2(-8, -8), size + Vector2(16, 16)).has_point(e.position):
				tapped.emit()
		create_tween().tween_property(self, "scale", Vector2.ONE * (.97 if _down else 1.0), .08)
		_over.queue_redraw()
