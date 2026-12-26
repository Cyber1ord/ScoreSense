class_name Crest
## Every club has a crest of its own: a shape, a pattern in its colours, a sign and its letters. They are invented; the real badges belong to the clubs.
const SIGNS := ["star", "sun", "compass", "crown", "tower", "peaks", "wave", "oak", "anchor", "key", "flame", "bolt", "leaf", "moon", "gem", "bell", "bridge", "ship", "wing", "hammer", "rose", "wheel", "arrows", "drop"]
const SHAPES := 8
const PATTERNS := 9
static var _outline := []                                                    # for every shape its line, from -.5 to .5
static var _parts := {}                                                      # shape and pattern: the pieces in the second colour
static var _spec := {}                                                       # club: [shape, pattern, sign, first colour, second, ink]


static func _make() -> void:
	var arc := func(x: float, y: float, r: float, from: float, to: float, n: int, sy := 1.0) -> Array:
		return range(n + 1).map(func(k): return Vector2(x, y) + Vector2.from_angle(deg_to_rad(lerpf(from, to, k / float(n)))) * Vector2(r, r * sy))
	var low := func(wide_: float, top: float, tip: float) -> Array:          # the lower half of a shield: two bows that meet in a point
		var a := []
		for k in 13:
			var t := k / 12.0
			a.append(Vector2(wide_ * (1 - t * t * .98), lerpf(top, tip, sin(t * PI * .5) * .35 + t * .65)))
		var b := a.duplicate()
		b.reverse()
		return a + b.slice(1).map(func(v): return Vector2(-v.x, v.y))
	_outline = [
		[Vector2(-.42, -.46), Vector2(.42, -.46)] + low.call(.42, -.02, .5),                             # a shield
		arc.call(0, 0, .48, -90, 270, 40),                                                               # round
		[Vector2(-.42, -.38), Vector2(-.2, -.42), Vector2(0, -.5), Vector2(.2, -.42), Vector2(.42, -.38)] + low.call(.42, .04, .5),   # a shield with a point above
		arc.call(0, 0, .5, -90, 270, 40).map(func(v): return Vector2(v.x * .82, v.y)),                   # an egg that stands
		arc.call(-.21, -.30, .21, 180, 360, 10) + arc.call(.21, -.30, .21, 180, 360, 10).slice(1) + low.call(.42, -.05, .5),   # two bows above
		range(6).map(func(k): return Vector2.from_angle(deg_to_rad(-90 + k * 60)) * .5),                 # six corners
		[Vector2(-.40, -.40), Vector2(-.30, -.48), Vector2(.30, -.48), Vector2(.40, -.40), Vector2(.40, .30), Vector2(0, .5), Vector2(-.40, .30)],   # straight sides
		[Vector2(0, -.5), Vector2(.46, 0), Vector2(0, .5), Vector2(-.46, 0)]]                            # on its corner
	for k in _outline.size():
		_outline[k] = PackedVector2Array(_outline[k])
		if Geometry2D.is_polygon_clockwise(_outline[k]):
			_outline[k].reverse()


static func _pieces(shape: int, pattern: int) -> Array:
	var key := shape * 100 + pattern
	if _parts.has(key):
		return _parts[key]
	var r := func(x0: float, y0: float, x1: float, y1: float) -> PackedVector2Array: return PackedVector2Array([Vector2(x0, y0), Vector2(x1, y0), Vector2(x1, y1), Vector2(x0, y1)])
	var some: Array = [
		[],
		[r.call(0, -.6, .6, .6)],                                                                        # halves
		[r.call(-.6, .10, .6, .6)],                                                                      # the lower part
		[r.call(-.30, -.6, -.14, .6), r.call(.14, -.6, .30, .6)],                                        # two stripes
		[PackedVector2Array([Vector2(-.6, .02), Vector2(.02, -.6), Vector2(.30, -.6), Vector2(-.6, .30)]), PackedVector2Array([Vector2(-.02, .6), Vector2(.6, -.02), Vector2(.6, .26), Vector2(.26, .6)])],   # two bands
		[r.call(-.6, -.6, 0, 0), r.call(0, 0, .6, .6)],                                                  # quarters
		[PackedVector2Array([Vector2(-.6, -.30), Vector2(0, .12), Vector2(.6, -.30), Vector2(.6, -.6), Vector2(-.6, -.6)])],   # a wedge from above
		[r.call(-.6, -.28, .6, -.14), r.call(-.6, .16, .6, .30)],                                        # two hoops
		[r.call(-.6, -.6, .6, -.24)]][pattern]                                                           # the head
	var out := []
	for q: PackedVector2Array in some:
		out.append_array(Geometry2D.intersect_polygons(_outline[shape], q))
	_parts[key] = out
	return out


static func spec(c: Club) -> Array:
	if _spec.has(c.id):
		return _spec[c.id]
	if _outline.is_empty():
		_make()
	var h := absi(hash("crest %d %s" % [c.id, c.code]))
	var a := Color(c.home_kit[0])
	var b := a
	for k: String in [c.home_kit[1], c.home_kit[4], c.home_kit[2], c.away_kit[0], "#ffffff", "#15202b"]:   # the second colour has to be seen beside the first
		if Look.far(Color(k), a) > .38:
			b = Color(k)
			break
	var shape := h % SHAPES
	@warning_ignore("integer_division")
	var pattern := (h / 8) % PATTERNS
	@warning_ignore("integer_division")
	var sign_ := (h / 97) % SIGNS.size()
	var gold := Color("#e9c35a")
	var ink := b if pattern == 0 else gold if Look.far(gold, a) > .30 and Look.far(gold, b) > .30 else Color.WHITE if a.get_luminance() < .6 and b.get_luminance() < .6 else Color("#121a22")
	_spec[c.id] = [shape, pattern, sign_, a, b, ink]
	return _spec[c.id]


static func paint(on: CanvasItem, c: Club, at: Vector2, size: float, al := 1.0) -> void:
	var s := spec(c)
	var x := Transform2D(0, Vector2(size, size), 0, at)
	var line: PackedVector2Array = x * (_outline[s[0]] as PackedVector2Array)
	var rim := Color.WHITE if s[3].get_luminance() < .62 else Color("#1a242e")
	on.draw_colored_polygon(line, Color(s[3], al))
	for q: PackedVector2Array in _pieces(s[0], s[1]):
		on.draw_colored_polygon(x * q, Color(s[4], al))
	var closed := line.duplicate()
	closed.append(line[0])
	if size >= 40:                                                           # large: a dark edge, a light rim, a field for the sign, and the letters
		on.draw_polyline(closed, Color(.03, .05, .07, al), size * .075, true)
		on.draw_polyline(closed, Color(rim, al), size * .036, true)
		var z := size * .44
		if s[1]:
			on.draw_circle(at - Vector2(0, size * .07), size * .265, Color(s[3], al), true, -1, true)
			on.draw_arc(at - Vector2(0, size * .07), size * .265, 0, TAU, 40, Color(rim, al), size * .022, true)
		var ink: Color = s[5] if not s[1] or Look.far(s[5], s[3]) > .3 else rim
		on.draw_texture_rect(Look.icon("crest_" + SIGNS[s[2]]), Rect2(at - Vector2(z, z) * .5 * .82 - Vector2(0, size * .07), Vector2(z, z) * .82), false, Color(ink, al))
		var r := Rect2(at.x - size * .27, at.y + size * .23, size * .54, size * .17)
		if s[0] == 7:
			r = Rect2(at.x - size * .20, at.y + size * .205, size * .40, size * .15)
		Look.box(on, r, Color(.04, .07, .10, .92 * al), size * .03)
		Look.put(on, c.code, at.x, r.get_center().y, size * .135, Color(1, 1, 1, al), Look.head(), 1)
		return
	on.draw_polyline(closed, Color(rim, .9 * al), maxf(1.0, size * .06), true)
	var z := size * .60
	if s[1] and size >= 15:                                                  # small: only the sign, on a field of its own
		on.draw_circle(at, size * .29, Color(s[3], al), true, -1, true)
	var ink: Color = s[4] if Look.far(s[4], s[3]) > .3 else rim
	on.draw_texture_rect(Look.icon("crest_" + SIGNS[s[2]]), Rect2(at - Vector2(z, z) * .40, Vector2(z, z) * .80), false, Color(ink, al))
