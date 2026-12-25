class_name Reel extends Control
## Cards or chips beside each other that follow the finger to the left and to the right. It only draws what can be seen.
signal picked(i: int)
var count := 0
var wide := 214.0                                                            # of one card
var widths := PackedFloat32Array()                                           # or every one has a width of its own
var gap := 12.0
var big := 0.0                                                               # so much wider is the chosen one
var chosen := -1
var draw_card := Callable()                                                  # (reel, i, rect)
var pos := 0.0:
	set(v):
		pos = v
		queue_redraw()
var head := 0.0                                                              # empty space before the first one
var tail := 0.0                                                              # and after the last one
var _v := 0.0
var _from := 0.0
var _at := Vector2.ZERO
var _down := false
var _moved := false
var _was := -1
var _t := 1.0                                                                # the new one grows, the old one shrinks


func _init() -> void:
	clip_contents = false
	mouse_filter = Control.MOUSE_FILTER_STOP


func at(x: float, y: float, w: float, h: float) -> Reel:
	position = Vector2(x, y)
	size = Vector2(w, h)
	return self


func fill(n: int, keep := false) -> void:
	count = n
	if not keep:
		pos = 0
		_v = 0
	pos = clampf(pos, 0, most())
	queue_redraw()


func choose(i: int, slowly := true) -> void:
	if i == chosen:
		return
	_was = chosen
	chosen = i
	_t = 0.0 if slowly and is_visible_in_tree() else 1.0
	queue_redraw()


## 0 = like the others, 1 = chosen
func grown(i: int) -> float:
	var t := _t * _t * (3 - 2 * _t)
	return t if i == chosen else 1 - t if i == _was else 0.0


func width_of(i: int) -> float:
	return (widths[i] if i < widths.size() else wide) + big * grown(i)


func left_of(i: int) -> float:
	var x := head
	if widths.is_empty():
		x += i * (wide + gap)
		if big > 0:
			x += big * ((grown(chosen) if chosen >= 0 and chosen < i else 0.0) + (grown(_was) if _was >= 0 and _was < i and _was != chosen else 0.0))
		return x
	for k in i:
		x += width_of(k) + gap
	return x


func most() -> float:
	return maxf(0, left_of(count) - gap + tail - size.x) if count > 0 else 0.0


func find(p: Vector2) -> int:
	for i in count:
		var x := left_of(i) - pos
		if p.x >= x - gap * .5 and p.x < x + width_of(i) + gap * .5:
			return i
	return -1


## moves so that a card can be seen in full
func show_card(i: int, at_once := false) -> void:
	var a := left_of(i)
	var b := a + width_of(i) + (0.0 if widths.is_empty() else 24.0)
	var to := pos
	if a < pos + 4 + head:
		to = a - head - (0.0 if widths.is_empty() else 24.0)
	elif b > pos + size.x - tail:
		to = b - size.x + tail
	to = clampf(to, 0, most())
	if at_once:
		pos = to
		queue_redraw()
	elif absf(to - pos) > 1:
		create_tween().tween_property(self, "pos", to, .25).set_trans(Tween.TRANS_SINE)


func _draw() -> void:
	var x := 0.0
	var side := left_edge()
	for i in count:
		var w := width_of(i)
		x = left_of(i) - pos
		if x + w > -side and x < size.x + side:
			draw_card.call(self, i, Rect2(x, 0, w, size.y))


## how far beside its box something can still be seen
func left_edge() -> float:
	return 60.0 if not clip_contents else 0.0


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
					var i := find(e.position)
					if i >= 0:
						picked.emit(i)
				queue_redraw()
			accept_event()
		elif e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_DOWN, MOUSE_BUTTON_WHEEL_UP]:
			pos = clampf(pos + (90 if e.button_index == MOUSE_BUTTON_WHEEL_DOWN else -90), 0, most())
			queue_redraw()
	elif e is InputEventMouseMotion and _down:
		var d: float = _at.x - e.position.x
		if absf(d) > 7:
			_moved = true
		if _moved:
			pos = clampf(_from + d, -40, most() + 40)
			_v = lerpf(_v, -e.velocity.x, .4)
			queue_redraw()
		accept_event()


func _process(dt: float) -> void:
	if _t < 1:
		_t = minf(1, _t + dt * 5.5)
		queue_redraw()
	if _down:
		return
	if absf(_v) > 4:
		pos += _v * dt
		_v *= exp(-dt * 2.8)
		queue_redraw()
	if pos < 0 or pos > most():
		var to := clampf(pos, 0, most())
		pos = lerpf(pos, to, 1 - exp(-dt * 14))
		_v *= .8
		if absf(pos - to) < .3:
			pos = to
			_v = 0
		queue_redraw()
