extends Page
## The first thing he sees: his stadium, three of his men, the name of the game. A touch anywhere goes on.
var men: Array[Figure] = []
var front := Control.new()
var _t := 0.0


func _ready() -> void:
	for k in 3:
		men.append(add(Figure.new()) as Figure)
	front.mouse_filter = Control.MOUSE_FILTER_STOP
	front.draw.connect(_front)
	front.gui_input.connect(func(e: InputEvent):
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and not e.pressed:
			g.go("office" if g.c else "start"))
	add(front)


func veil() -> Array:
	return [0, 0, 0]


func arc() -> Array:
	return ["", ""]


func open(_what = null) -> void:
	_t = 0


func fresh() -> void:
	front.size = size
	var h := high()
	var w := wide()
	if g.c:
		var kit := g.c.club.home_kit
		var best: Array = g.c.club.plan.xi.filter(func(p): return p and p.pos > 0)
		best.sort_custom(func(a, b): return a.rating > b.rating)
		# the best one stands in front, the two others look over his shoulders
		var mid := w * .73
		var place := [[mid, 1.0, .06], [mid - 128, .87, -.22], [mid + 128, .87, .34]]
		for k in 3:
			men[k].visible = k < best.size()
			if k < best.size():
				var z: float = place[k][1]
				men[k].frame = Vector2(.62, 1.98)
				men[k].at(place[k][0] - 150 * z, h - 386 * z, 300 * z, 386 * z)
				men[k].wear(best[k], g.c.w, kit)
				men[k].turn = place[k][2]
				men[k].turn_to = place[k][2]
		move_child(men[0], 2)
	queue_redraw()
	front.queue_redraw()


func _process(dt: float) -> void:
	if visible:
		_t += dt
		front.queue_redraw()


func _draw() -> void:
	var h := high()
	var w := wide()
	Look.fade(self, Rect2(-60, 0, w + 120, h), Look.hue(Color(.03, .08, .13, .35), Color(.03, .035, .045, .40)), Look.hue(Color(.015, .035, .055, .82), Color(.02, .022, .028, .86)))
	# a slanting band in the club's colour behind the men
	var c := Skinned.main
	var x := w * .73
	draw_polygon(PackedVector2Array([Vector2(x - 70, 0), Vector2(x + 196, 0), Vector2(x + 96, h), Vector2(x - 170, h)]), PackedColorArray([Color(c, .85), Color(c, .85), Color(c.darkened(.55), .80), Color(c.darkened(.55), .80)]))
	draw_polygon(PackedVector2Array([Vector2(x + 206, 0), Vector2(x + 220, 0), Vector2(x + 120, h), Vector2(x + 106, h)]), PackedColorArray([Color(Look.CHALK, .8), Color(Look.CHALK, .8), Color(Look.CHALK, .25), Color(Look.CHALK, .25)]))


func _front() -> void:
	var h := high()
	var w := wide()
	Look.fade(front, Rect2(-60, h - 96, w + 120, 97), Color(.01, .015, .025, 0), Color(.01, .015, .025, .85))
	var a := clampf(_t * 2.2, 0, 1)
	var slip := (1 - ease(a, .3)) * -26
	Look.put(front, "ProofPick", 44 + slip, 128, 56, Color(Look.CHALK, a), Look.heavy())
	Look.put(front, "Manager", 44 + slip, 180, 56, Color(Look.hue(Color("#7cc79a"), Color("#f0b429")), a), Look.heavy())
	if g.c:
		var rows := g.c.league().table(g.c.w)
		Look.put(front, g.c.club.name, 46, 232, 19, Color(Look.CHALK, a), Look.head())
		Look.put(front, "%s, %s of %d" % [g.c.league().name, Look.nth(rows.find(g.c.club) + 1), rows.size()], 46, 253, 12.5, Color(Look.CHALK, .82 * a), Look.semi())
	Look.put(front, "Touch to continue" if g.c else "Touch to begin", 46, h - 40, 14, Color(Look.CHALK, a * (.82 + .18 * cos(_t * 2.6))), Look.semi())
