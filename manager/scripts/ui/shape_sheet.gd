class_name ShapeSheet extends Sheet
## The formations side by side: how they stand, what they are good and bad at, and how well his team knows them.
var page: Page
var down := -1


func about(p: Page) -> ShapeSheet:
	page = p
	return self


func build() -> void:
	title = "Formation"
	centre(minf(780, size.x - 24), 366)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


func card(k: int) -> Rect2:
	var w := (box.size.x - 28 - 16) / 3.0
	@warning_ignore("integer_division")
	return Rect2(box.position.x + 14 + (k % 3) * (w + 8), box.position.y + 48 + (k / 3) * 156, w, 150)


func draw_inside() -> void:
	var p: Plan = page.plan()
	for k in Plan.NAMES.size():
		var s: String = Plan.NAMES[k]
		var r := card(k)
		var on := p.shape == s
		Look.box(self, r, Look.CHALK if on else Look.hue(Color(.096, .166, .222), Color(.140, .153, .172), .95 if down != k else .6), 6, Color(Look.CHALK, .22), 1.1)
		var ink := Look.INK if on else Look.CHALK
		var g_ := Rect2(r.position + Vector2(8, 8), Vector2(118, r.size.y - 16))
		Look.box(self, g_, Color("#3f8a3b"), 4)
		draw_line(Vector2(g_.position.x, g_.get_center().y), Vector2(g_.end.x, g_.get_center().y), Color(1, 1, 1, .4), 1)
		draw_arc(g_.get_center(), 15, 0, TAU, 32, Color(1, 1, 1, .4), 1, true)
		for q: Array in Plan.SHAPES[s]:                                      # seen from behind his own goal
			var at := Vector2(g_.position.x + g_.size.x * float(q[2]) / 100.0, g_.end.y - 6 - (g_.size.y - 14) * float(q[1]) / 100.0)
			draw_circle(at, 5.4, Color(0, 0, 0, .45), true, -1, true)
			draw_circle(at, 4.6, Look.tone(q[0]), true, -1, true)
		var x := g_.end.x + 10
		Look.put(self, s, x, r.position.y + 20, 18, ink, Look.head())
		for i in 3:
			var v: float = Plan.LEANS[s][i]
			var y := r.position.y + 45 + i * 19
			Look.put(self, ["Attack", "Midfield", "Defence"][i], x, y, 11, Color(ink, .8))
			var good := Look.FIT if not on else Color("#1f7a3a")
			var bad := Look.FLARE if not on else Color("#b3261e")
			Look.put(self, "better" if v > .25 else "weaker" if v < -.25 else "even", r.end.x - 10, y, 11, good if v > .25 else bad if v < -.25 else Color(ink, .7), Look.semi(), 2)
		var knows: float = clampf(p.known.get(s, 0.0), 0, 100)
		Look.put(self, "Known", x, r.end.y - 36, 11, Color(ink, .8))
		Look.put(self, "%d%%" % roundi(knows), r.end.x - 10, r.end.y - 36, 11.5, ink, Look.bold(), 2)
		Look.bar(self, Rect2(x, r.end.y - 24, r.end.x - 10 - x, 5), knows * .01, Look.level(knows) if not on else Color("#1f7a3a"))


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		var at := -1
		for k in Plan.NAMES.size():
			if card(k).has_point(e.position):
				at = k
		if e.pressed:
			down = at
		elif at >= 0 and at == down:
			accept_event()
			Beep.play("switch")
			page._shape(Plan.NAMES[at])
			down = -1
			queue_redraw()
			return
		queue_redraw()
		if at >= 0:
			accept_event()
			return
	super(e)
