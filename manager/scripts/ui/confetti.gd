class_name Confetti extends Control
## Paper that rains down in the colours of the winners.
var bits := []
var colours: Array[Color] = []
var t := 0.0
var until := 9.0


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false


func rain(some: Array, seconds := 9.0, many := 110) -> void:
	colours.assign(some)
	until = seconds
	t = 0
	bits.clear()
	visible = true
	var d := RandomNumberGenerator.new()
	for k in many:
		bits.append([d.randf(), -d.randf_range(0, 1.6), d.randf_range(.16, .30), d.randf() * TAU, d.randf_range(2, 6), d.randf_range(3.2, 6.4), k % maxi(1, some.size()), d.randf_range(-.05, .05)])


func _process(dt: float) -> void:
	if not is_visible_in_tree():
		return
	t += dt
	for b in bits:
		b[1] += b[2] * dt
		b[0] += (b[7] + .035 * sin(t * 1.6 + b[3])) * dt
		if b[1] > 1.05 and t < until:
			b[1] = -.05
	if t > until + 7:
		visible = false
	queue_redraw()


func _draw() -> void:
	for b in bits:
		if b[1] < -.05 or b[1] > 1.04:
			continue
		var a: float = b[3] + t * b[4]
		var c: Color = colours[b[6]]
		var flat := cos(a * 1.3)
		var w: float = b[5]
		draw_set_transform(Vector2(b[0] * size.x, b[1] * size.y), a * .6, Vector2(1, maxf(.12, absf(flat))))
		draw_rect(Rect2(-w * .5, -w * .8, w, w * 1.6), c if flat > 0 else c.darkened(.25))
	draw_set_transform(Vector2.ZERO)
