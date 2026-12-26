class_name Tile extends Control
## A picture with two lines at its foot that leads to another page.
signal tapped
signal dragged(x: float)
var title := ""
var text := ""
var ink := Look.HAZE
var paint := Callable()                                                      # (tile, rect): draws the picture
var _over := Control.new()
var _down := false
var _from := 0.0
var _moved := false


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
	Look.fade(self, r, Look.hue(Color("#446f93"), Color("#626b78")), Look.hue(Color("#1e3548"), Color("#2d3138")), 7)
	Look.sheen(self, r, .13)
	if paint.is_valid():
		paint.call(self, r)


## the name on top, a word about it at the foot
func _words() -> void:
	var h := size.y
	Look.fade(_over, Rect2(0, 0, size.x, 36), Look.hue(Color(0.125, 0.219, 0.296), Color(0.185, 0.203, 0.229), .97), Look.hue(Color(0.125, 0.219, 0.296), Color(0.185, 0.203, 0.229), 0), 7, false, 3)
	Look.fill(_over, Rect2(0, h - 23, size.x, 23), Look.hue(Color(0.074, 0.116, 0.160), Color(0.138, 0.151, 0.170), .88), 7, 12)
	Look.ring(_over, Rect2(Vector2.ZERO, size), Color.WHITE if _down else Look.hue(Color("#82a6c4"), Color("#8e95a0")), 7, 1.5)
	Look.put(_over, title, 10, 16, 15.5, Look.CHALK, Look.head())
	Look.put(_over, text, 10, h - 11.5, 10.2, Look.CHALK if ink == Look.HAZE else ink, Look.semi(), 0, size.x - 16)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseMotion and _down:
		if absf(e.global_position.x - _from) > 8:
			_moved = true
		if _moved:
			dragged.emit(e.relative.x)
		accept_event()
	elif e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		accept_event()
		if e.pressed:
			_down = true
			_moved = false
			_from = e.global_position.x
		elif _down:
			_down = false
			if not _moved and Rect2(Vector2(-8, -8), size + Vector2(16, 16)).has_point(e.position):
				tapped.emit()
		create_tween().tween_property(self, "scale", Vector2.ONE * (.97 if _down else 1.0), .08)
		_over.queue_redraw()
