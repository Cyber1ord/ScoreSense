class_name Flat extends Control
## The match from straight above: discs with numbers instead of men. For a quick look, a quick match, or an old phone.
var p: Page                                                                  # the match page
var _way: PackedVector2Array = []                                            # where the ball has been
var _then := 0.0
var _pass := []                                                              # [from, to, how long ago]
var _had := -1


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func grass() -> Rect2:
	var top := 48.0
	var r := Rect2(0, top, minf(size.x - 60, (size.y - top - 66) * 2.15), size.y - top - 66)
	r.position.x = (size.x - r.size.x) * .5
	return r


func at(x: float, z: float) -> Vector2:
	var r := grass()
	return Vector2(r.position.x + (x + 52.5) / 105.0 * r.size.x, r.position.y + (z + 34) / 68.0 * r.size.y)


func _process(dt: float) -> void:
	if not is_visible_in_tree() or p.view == null or p.view.men.size() < 22:
		return
	_then += dt
	if _then > .035:
		_then = 0
		var b: Vector3 = p.view.st.get("ball", Vector3.ZERO)
		if not _way.is_empty() and at(b.x, b.z).distance_to(_way[-1]) > 90:
			_way.clear()
		_way.append(at(b.x, b.z))
		if _way.size() > 13:
			_way.remove_at(0)
	var man := int(p.view.st.get("owner", -1))
	if man >= 0 and man < 22:
		if _had >= 0 and man != _had and (man < 11) == (_had < 11):
			_pass.append([_had, man, 0.0])
		_had = man
	for q in _pass:
		q[2] += dt
	_pass = _pass.filter(func(q): return q[2] < 1.6)
	queue_redraw()


func _draw() -> void:
	if p.view == null or p.view.men.size() < 22:
		return
	draw_rect(Rect2(-60, 0, size.x + 120, size.y), Color("#0b1626"))
	var r := grass()
	Look.fill(self, r.grow(7), Color("#2a6b2f"), 6)
	for k in 10:
		if k % 2 == 0:
			draw_rect(Rect2(r.position.x + r.size.x * k / 10.0, r.position.y, r.size.x / 10.0, r.size.y), Color(1, 1, 1, .045))
	var c := Color(Look.CHALK, .62)
	draw_rect(r, c, false, 1.3)
	draw_line(at(0, -34), at(0, 34), c, 1.3, true)
	var round_ := PackedVector2Array()
	for k in 41:
		round_.append(at(cos(k * TAU / 40) * 9.15, sin(k * TAU / 40) * 9.15))
	draw_polyline(round_, c, 1.3, true)
	for s: float in [-1.0, 1.0]:
		draw_polyline(PackedVector2Array([at(s * 52.5, -20.15), at(s * 36, -20.15), at(s * 36, 20.15), at(s * 52.5, 20.15)]), c, 1.3, true)
		draw_polyline(PackedVector2Array([at(s * 52.5, -9.15), at(s * 47, -9.15), at(s * 47, 9.15), at(s * 52.5, 9.15)]), c, 1.3, true)
		draw_line(at(s * 52.5, -3.66), at(s * 52.5, 3.66), Look.CHALK, 3.5)
		var bow := PackedVector2Array()
		for k in 15:
			var g := lerpf(-.925, .925, k / 14.0)
			bow.append(at(s * (41.5 - cos(g) * 9.15), sin(g) * 9.15))
		draw_polyline(bow, c, 1.3, true)
	for q in _pass:                                                          # the last passes, as lines that fade
		var a: Man = p.view.men[q[0]]
		var b: Man = p.view.men[q[1]]
		draw_line(at(a.position.x, a.position.z), at(b.position.x, b.position.z), Color(p.dots[0 if q[0] < 11 else 1], .55 * (1 - q[2] / 1.6)), 2.2, true)
	var man := int(p.view.st.get("owner", -1))
	var foe := -1
	var near := 8.0
	if man >= 0 and man < 22:
		for i in range(11 if man < 11 else 0, 22 if man < 11 else 11):
			var d: float = p.view.men[i].position.distance_to(p.view.men[man].position)
			if d < near:
				near = d
				foe = i
	for i in 22:
		var m: Man = p.view.men[i]
		var who: Footballer = p.live.shown[i]
		if who == null or not m.visible or absf(m.position.x) > 54:
			continue
		var side := 0 if i < 11 else 1
		var o := at(m.position.x, m.position.z)
		var col: Color = p.dots[side]
		if who.pos == 0:
			col = Color(p.clubs[side].goal[0])
		draw_circle(o + Vector2(0, 1.5), 9.6, Color(0, 0, 0, .35), true, -1, true)
		draw_circle(o, 9.6, Look.CHALK if i == man else Color(col.darkened(.35), 1), true, -1, true)
		draw_circle(o, 8.1, col, true, -1, true)
		Look.put(self, str(who.num), o.x, o.y + .3, 9.6, Look.ink_on(col), Look.head(), 1)
		if i == man or i == foe:
			Look.put(self, who.last(), o.x, o.y + 17, 10.4 if i == man else 9.6, Look.CHALK if i == man else Color(Look.CHALK, .75), Look.bold() if i == man else Look.semi(), 1)
	for k in _way.size() - 1:
		draw_line(_way[k], _way[k + 1], Color(1, 1, 1, .06 + .5 * k / _way.size()), 1 + 2.4 * k / _way.size(), true)
	var b: Vector3 = p.view.st.get("ball", Vector3.ZERO)
	var o := at(b.x, b.z) - Vector2(0, b.y * 1.6)
	draw_circle(at(b.x, b.z), 3.2, Color(0, 0, 0, .4), true, -1, true)
	draw_circle(o, 3.8 + minf(b.y, 6) * .25, Color.WHITE, true, -1, true)
	if p.talk and p.talk.words and Talk.on:
		var w := Look.width(p.talk.words, 13, Look.semi()) + 26
		var box := Rect2(size.x * .5 - w * .5, r.end.y - 30, w, 23)
		Look.box(self, box, Color(.035, .067, .122, .80), 5)
		Look.put(self, p.talk.words, size.x * .5, box.get_center().y - .5, 13, Look.CHALK, Look.semi(), 1)
