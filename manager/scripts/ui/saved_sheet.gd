class_name SavedSheet extends Sheet
## Five places for whole plans: formation, sliders and calls. One press brings them back, also during a match.
var page: Page
var list := Rows.new()


func about(p: Page) -> SavedSheet:
	page = p
	return self


func build() -> void:
	title = "Saved strategies"
	centre(640, 344)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	add(list.at(box.position.x + 14, box.position.y + 62, box.size.x - 28, 5 * 54))
	list.high = 54
	list.lines = false
	list.draw_row = _row
	list.picked.connect(_press)
	list.fill(5)


func _press(i: int) -> void:
	var x := list.get_local_mouse_position().x
	var w := list.size.x
	var d: Dictionary = g.c.saved[i]
	if x > w - 74 and not d.is_empty():
		g.c.saved[i] = {}
	elif x > w - 156 or d.is_empty():
		var had := {}
		for q: Dictionary in g.c.saved:
			had[q.get("name", "")] = true
		var names := Career.PLAN_NAMES.filter(func(n): return not had.has(n) or n == d.get("name", ""))
		g.sheet(ChoiceSheet.new().about("Save what you have now as", names, -1, func(k):
			g.c.saved[i] = page.plan().kept(names[k])
			g.say("Saved: %s" % names[k])
			list.queue_redraw()))
	elif not d.is_empty():
		page.use(d)
		Beep.play("level")
		g.say("%s: %s" % [d.name, d.shape if d.shape != Plan.OWN else "your own formation"])
		close()
	list.queue_redraw()


func draw_inside() -> void:
	Look.put(self, "They keep the formation, the style and the calls, not the men", box.position.x + 18, box.position.y + 47, 11.6, Look.HAZE)


func _row(on: Rows, i: int, q: Rect2) -> void:
	var d: Dictionary = g.c.saved[i]
	var r := Rect2(q.position, q.size - Vector2(0, 6))
	var y := r.get_center().y
	Look.box(on, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6)
	Look.put(on, str(i + 1), r.position.x + 20, y, 20, Color(Look.CHALK, .5), Look.head(), 1)
	if d.is_empty():
		Look.put(on, "Empty", r.position.x + 42, y, 13.4, Look.HAZE, Look.semi())
	else:
		var p := Plan.new()
		p.back_to(d)
		Look.put(on, d.name, r.position.x + 42, y - 9, 14, Look.CHALK, Look.bold(), 0, 230)
		Look.put(on, "%s, %s" % [p.label(), p.words()], r.position.x + 42, y + 10, 11.2, Look.HAZE, null, 0, 316)
	var x := r.end.x - 238
	for k: Array in [["Use it", 78, Look.GO, not d.is_empty()], ["Save here", 78, Look.BLUE, true], ["Clear", 62, Look.BLUE, not d.is_empty()]]:
		if k[3]:
			var b := Rect2(x, y - 15, k[1], 30)
			Look.gloss(on, b, k[2], false, 5)
			Look.put(on, k[0], b.get_center().x, y - .5, 12, Look.go_ink() if k[0] == "Use it" else Look.CHALK, Look.semi(), 1)
		x += k[1] + 5
