class_name MarkSheet extends Sheet
## Who sticks to whom: his defenders and midfielders on the left, the men of the opponent on the right. First one of his, then the one he shall follow.
var plan: Plan
var them: Array = []
var mine: Array = []
var pick := 0
var done := Callable()


func about(p: Plan, they: Array, then := Callable()) -> MarkSheet:
	plan = p
	them = they.filter(func(q): return q != null and q.pos != 0)
	them.sort_custom(func(a, b): return a.pos > b.pos if a.pos != b.pos else a.rating > b.rating)
	done = then
	return self


func build() -> void:
	title = "Man-marking"
	centre(724, 372)
	add(Tap.new("Done", "go", 13).at(box.end.x - 92, box.position.y + 8, 80, 30)).tapped.connect(close)
	for i in range(1, 11):
		if plan.xi[i] and Plan.JOBS[Plan.MARK][3].has(plan.places()[i][0]):
			mine.append(plan.xi[i])
	mine = mine.slice(0, 8)


func close() -> void:
	super()
	if done.is_valid():
		done.call()


func row(k: int) -> Rect2:
	return Rect2(box.position.x + 14, box.position.y + 66 + k * 37, 304, 34)


func man_box(k: int) -> Rect2:
	@warning_ignore("integer_division")
	return Rect2(box.position.x + 330 + (k % 2) * 192, box.position.y + 66 + (k / 2) * 55, 188, 50)


func nobody() -> Rect2:
	return Rect2(box.position.x + 330, box.end.y - 26, 380, 24)


func _whom(p: Footballer) -> Footballer:
	if plan.job(p) == Plan.MARK:
		for q: Footballer in them:
			if q.id == plan.jobs[p.id][1]:
				return q
	return null


func draw_inside() -> void:
	Look.put(self, "Your man", box.position.x + 16, box.position.y + 54, 11.4, Look.HAZE, Look.semi())
	Look.put(self, "marks", box.position.x + 308, box.position.y + 54, 11.4, Look.HAZE, Look.semi(), 2)
	for k in mine.size():
		var p: Footballer = mine[k]
		var r := row(k)
		var on := pick == k
		Look.box(self, r, Look.CHALK if on else Look.hue(Color(.096, .166, .222), Color(.140, .153, .172), .95), 6)
		var ink := Look.INK if on else Look.CHALK
		Look.face(self, Rect2(r.position + Vector2(3, 2), Vector2(30, 30)), p)
		Look.put(self, p.last(), r.position.x + 41, r.get_center().y, 12.4, ink, Look.semi(), 0, 118)
		var q := _whom(p)
		Look.put(self, q.last() if q else "nobody", r.end.x - 10, r.get_center().y, 12.4, (Look.LAMP if not on else ink) if q else Color(ink, .6), Look.bold() if q else null, 2, 120)
	if them.is_empty():
		Look.lines(self, "The line-up of the next opponent is not known yet.", box.position.x + 330, box.position.y + 80, 360, 12.5, Look.HAZE)
		return
	if mine.is_empty():
		return
	var he: Footballer = mine[pick]
	Look.put(self, "Whom shall %s mark? He takes away so much" % he.last(), box.position.x + 332, box.position.y + 54, 11.4, Look.HAZE, Look.semi(), 0, 378)
	for k in mini(10, them.size()):
		var q: Footballer = them[k]
		var r := man_box(k)
		var on := _whom(he) == q
		var other := mine.any(func(p): return p != he and _whom(p) == q)
		Look.box(self, r, Look.CHALK if on else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6, Look.LAMP, 1.4 if other and not on else 0.0)
		var ink := Look.INK if on else Look.CHALK
		Look.face(self, Rect2(r.position + Vector2(3, 2), Vector2(46, 46)), q, Color(0.470, 0.550, 0.670, .30), 4)
		Look.put(self, q.last(), r.position.x + 56, r.position.y + 16, 12, ink, Look.semi(), 0, 84)
		Look.put(self, "%s %d" % [Footballer.POS[q.pos], roundi(q.rating)], r.position.x + 56, r.position.y + 34, 10.8, Color(ink, .75), Look.semi())
		var grip := Contest.grip(he, q)
		var c := Look.FIT if grip > .6 else Look.LAMP if grip > .42 else Look.FLARE
		Look.put(self, "%d%%" % roundi(grip * 100), r.end.x - 9, r.position.y + 18, 15, c if not on else Look.INK, Look.head(), 2)
		Look.bar(self, Rect2(r.end.x - 45, r.position.y + 34, 36, 4), grip, c)
	Look.put(self, "Touch him again and nobody is marked. Marking costs your man energy.", nobody().position.x + 2, nobody().get_center().y - 2, 10.8, Look.HAZE)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
		for k in mine.size():
			if row(k).has_point(e.position):
				accept_event()
				Beep.play("tap")
				pick = k
				queue_redraw()
				return
		for k in mini(10, them.size()):
			if man_box(k).has_point(e.position) and not mine.is_empty():
				accept_event()
				Beep.play("switch")
				if _whom(mine[pick]) == them[k]:
					plan.give(mine[pick], Plan.PLACE)
				else:
					plan.give(mine[pick], Plan.MARK, them[k].id)
				queue_redraw()
				return
	super(e)
