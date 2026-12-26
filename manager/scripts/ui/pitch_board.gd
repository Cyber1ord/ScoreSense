class_name PitchBoard extends Control
## The pitch of the line-up, flat, from the left to the right. The men on it are drawn by the page as round badges.
const L := 105.0
const B := 68.0
const ZONES := {0: Rect2(0, 30, 12, 40), 1: Rect2(12, 77, 40, 23), 2: Rect2(12, 23, 23, 54), 3: Rect2(12, 0, 40, 23), 4: Rect2(35, 22, 17, 56), 5: Rect2(52, 24, 10, 52), 6: Rect2(62, 24, 13, 52), 7: Rect2(52, 68, 48, 32), 8: Rect2(52, 0, 48, 32), 9: Rect2(75, 32, 25, 36)}   # the part of the pitch of each position, in percent, as in Plan.zone
var marked := -1
var held := -1
var held_at := Vector3.ZERO
var hot := Rect2()                                                           # the part of the pitch where the man under the finger would play, in percent


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func at(x: float, y: float, w: float, h: float) -> void:
	position = Vector2(x, y)
	size = Vector2(w, h)
	queue_redraw()


func show_men(_xi: Array, _places: PackedVector2Array, _kits: Array, _w: World) -> void:
	queue_redraw()


## percent of the pitch to a point of the page, and back
func spot(v: Vector2) -> Vector2:
	return position + Vector2(5, 5) + (size - Vector2(10, 10)) * v * .01


func under(p: Vector2) -> Vector3:
	var v := (p - position - Vector2(5, 5)) / (size - Vector2(10, 10))
	return Vector3((v.x - .5) * L, 0, (v.y - .5) * B)


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	Look.fade(self, r, Color("#4f9a2f"), Color("#2f7420"), 5)
	for k in 10:
		if k % 2:
			draw_rect(Rect2(size.x * k / 10.0, 0, size.x / 10.0, size.y), Color(1, 1, 1, .045))
	if hot.size.x > 0:                                                       # orange: here he would play
		var h := Rect2(Vector2(5, 5) + (size - Vector2(10, 10)) * hot.position * .01, (size - Vector2(10, 10)) * hot.size * .01)
		draw_rect(h, Color(.96, .60, .10, .55))
		draw_rect(h, Color(1, .84, .40, .9), false, 1.6)
	var c := Color(1, 1, 1, .72)
	var q := r.grow(-5)
	var m := q.size.x / L
	var n := q.size.y / B
	draw_rect(q, c, false, 1.5)
	draw_line(Vector2(q.get_center().x, q.position.y), Vector2(q.get_center().x, q.end.y), c, 1.5, true)
	var o := func(x: float, y: float, rad: float, from: float, to: float) -> void:
		var pts := PackedVector2Array()
		for k in 33:
			var a := lerpf(from, to, k / 32.0)
			pts.append(q.position + Vector2((x + cos(a) * rad) * m, (y + sin(a) * rad) * n))
		draw_polyline(pts, c, 1.4, true)
	o.call(L * .5, B * .5, 9.15, 0, TAU)
	for s in 2:
		var x0 := q.position.x if s == 0 else q.end.x
		var d := 1.0 if s == 0 else -1.0
		for z: Array in [[16.5, 40.3], [5.5, 18.3]]:
			draw_polyline(PackedVector2Array([Vector2(x0, q.get_center().y - z[1] * .5 * n), Vector2(x0 + d * z[0] * m, q.get_center().y - z[1] * .5 * n), Vector2(x0 + d * z[0] * m, q.get_center().y + z[1] * .5 * n), Vector2(x0, q.get_center().y + z[1] * .5 * n)]), c, 1.4, true)
		o.call(11.0 if s == 0 else L - 11.0, B * .5, 9.15, -.925 if s == 0 else PI - .925, .925 if s == 0 else PI + .925)
	Look.ring(self, r, Color(1, 1, 1, .5), 5, 1.4)
