class_name Calls extends Control
## Five buttons, one for each thing he can call. A press opens the choices above it; one of each stays chosen, and all five work together.
signal chosen(k: int, way: int)
var plan: Plan
var down := -1
var fan := Fan.new()


## the choices of one button, as a small tower above it
class Fan extends Control:
	var c: Calls
	var k := -1
	var left := 0.0
	var down := -1
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		visible = false
		z_index = 5
	func open(n: int) -> void:
		k = n
		left = 6.0
		visible = true
		place()
	func place() -> void:                                                    # over the whole screen, so that a press beside it closes it
		position = -c.global_position
		size = c.get_viewport_rect().size
		queue_redraw()
	func spot(j: int) -> Rect2:
		var n: int = Plan.CALLS[k][1].size()
		var w := 134.0
		return Rect2(clampf(c.global_position.x + c.box_(k).get_center().x - w * .5, 8, size.x - w - 8), c.global_position.y - 8 - (n - j) * 37.0, w, 34)
	func _process(dt: float) -> void:
		if visible:
			left -= dt
			if left <= 0:
				visible = false
	func _draw() -> void:
		if k < 0:
			return
		var ways: Array = Plan.CALLS[k][1]
		var top := spot(0)
		var all := Rect2(top.position - Vector2(5, 27), Vector2(top.size.x + 10, ways.size() * 37 + 30))
		Look.box(self, all, Look.hue(Color(0.054, 0.075, 0.098), Color(0.087, 0.094, 0.104), .94), 8, Color(Look.CHALK, .28), 1.2)
		Look.put(self, Plan.CALLS[k][0], all.position.x + 13, all.position.y + 15, 11.6, Look.HAZE, Look.semi())
		for j in ways.size():
			var r := spot(j)
			var on := c.plan.calls[k] == j
			Look.box(self, r, Look.CHALK if on else Look.hue(Color(0.217, 0.287, 0.344), Color(0.234, 0.247, 0.267)) if down == j else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .95), 6)
			var ink := Look.INK if on else Look.CHALK
			draw_texture_rect(Look.icon(ways[j][1]), Rect2(r.position.x + 9, r.get_center().y - 9, 18, 18), false, ink)
			Look.put(self, ways[j][0], r.position.x + 36, r.get_center().y, 12.4, ink, Look.semi())
	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			accept_event()
			var at := -1
			for j in Plan.CALLS[k][1].size():
				if spot(j).grow(1.5).has_point(e.position):
					at = j
			if e.pressed:
				down = at
				if at < 0:
					visible = false
			elif down >= 0:
				if at == down:
					c.chosen.emit(k, at)
					visible = false
				down = -1
			queue_redraw()


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	fan.c = self
	add_child(fan)


func box_(k: int) -> Rect2:
	var w := (size.x + 6) / 5.0
	return Rect2(k * w, 0, w - 6, size.y)


func shut() -> void:
	fan.visible = false


func _draw() -> void:
	if plan == null:
		return
	for k in 5:
		var r := box_(k)
		var way: int = plan.calls[k]
		var full := way > 0
		var word: String = Plan.CALLS[k][1][way][0] if full else ["Passes", "Attack side", "On the ball", "Without it", "Shooting"][k]
		Look.box(self, r, Look.CHALK if full else Look.hue(Color(0.148, 0.203, 0.248), Color(0.166, 0.177, 0.192), .95) if down == k else Look.hue(Color(0.090, 0.121, 0.154), Color(0.139, 0.149, 0.163), .88), 6, Look.CHALK if full else Color(Look.CHALK, .30), 1.2)
		var ink := Look.INK if full else Look.CHALK
		draw_texture_rect(Look.icon(Plan.CALLS[k][1][way][1]), Rect2(r.get_center().x - 10, r.position.y + 5, 20, 20), false, ink)
		Look.put(self, word, r.get_center().x, r.end.y - 10.5, minf(9.6, 9.6 * (r.size.x - 7) / Look.width(word, 9.6, Look.semi())), ink, Look.semi(), 1)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		accept_event()
		var k := clampi(int(e.position.x / (size.x + 6) * 5), 0, 4)
		if e.pressed:
			down = k
		else:
			if down == k and Rect2(Vector2.ZERO, size).grow(8).has_point(e.position):
				fan.open(k)
			down = -1
		queue_redraw()
