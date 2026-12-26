class_name OrderSheet extends Sheet
## What one man is asked to do in the match. Marking needs an opponent: they stand beside it.
var who: Footballer
var plan: Plan
var them: Array = []                                                         # the opponents he could follow
var done := Callable()
var jobs: Array = []


func about(p: Footballer, plan_: Plan, them_: Array, then := Callable()) -> OrderSheet:
	who = p
	plan = plan_
	them = them_.filter(func(q): return q != null and q.pos != 0)
	them.sort_custom(func(a, b): return a.pos > b.pos if a.pos != b.pos else a.rating > b.rating)
	done = then
	return self


func build() -> void:
	jobs = range(Plan.JOBS.size()).filter(func(k): return Plan.JOBS[k][3].has(_plays()))
	centre(724, 366)
	title = "Orders for %s" % who.last()
	add(Tap.new("Done", "go", 13).at(box.end.x - 92, box.position.y + 8, 80, 30)).tapped.connect(close)


func _plays() -> int:
	var i := plan.xi.find(who)
	return plan.places()[i][0] if i >= 0 else who.pos


func close() -> void:
	super()
	if done.is_valid():
		done.call()


func job_box(k: int) -> Rect2:
	return Rect2(box.position.x + 16, box.position.y + 50 + k * 50, 292, 45)


func man_box(k: int) -> Rect2:
	@warning_ignore("integer_division")
	return Rect2(box.position.x + 322 + (k % 2) * 194, box.position.y + 74 + (k / 2) * 55, 189, 50)


func draw_inside() -> void:
	var now_ := plan.job(who)
	for k in jobs.size():
		var j: Array = Plan.JOBS[jobs[k]]
		var r := job_box(k)
		var on: bool = jobs[k] == now_
		Look.box(self, r, Look.CHALK if on else Look.hue(Color("#111b25"), Color("#202327"), .92), 6, Look.hue(Color("#596c7b"), Color("#5b5f64")), 0.0 if on else 1.0)
		var ink := Look.INK if on else Look.CHALK
		draw_texture_rect(Look.icon(j[1]), Rect2(r.position + Vector2(11, 12.5), Vector2(20, 20)), false, ink)
		Look.put(self, j[0], r.position.x + 42, r.position.y + 15, 13, ink, Look.head())
		Look.put(self, j[2], r.position.x + 42, r.position.y + 32, 10.2, Color(ink, .75), Look.semi(), 0, r.size.x - 50)
	var x := box.position.x + 322
	var y := box.position.y + 58
	if not jobs.has(Plan.MARK):
		Look.lines(self, "Defenders and midfielders can also mark an opponent.", x, y + 10, 340, 12.5, Look.HAZE)
		return
	Look.put(self, "Whom shall he mark?", x, y, 13, Look.CHALK, Look.head())
	Look.put(self, "He takes away", box.end.x - 18, y, 10.6, Look.HAZE, null, 2)
	if them.is_empty():
		Look.lines(self, "The line-up of the next opponent is not known yet.", x, y + 28, 340, 12.5, Look.HAZE)
	for k in mini(10, them.size()):
		var q: Footballer = them[k]
		var r := man_box(k)
		var on: bool = now_ == Plan.MARK and plan.jobs[who.id][1] == q.id
		Look.box(self, r, Look.CHALK if on else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6)
		var ink := Look.INK if on else Look.CHALK
		Look.face(self, Rect2(r.position + Vector2(3, 2), Vector2(46, 46)), q, Color(0.470, 0.550, 0.670, .30), 4)
		Look.put(self, q.last(), r.position.x + 56, r.position.y + 16, 12, ink, Look.semi(), 0, 84)
		Look.put(self, "%s %d" % [Footballer.POS[q.pos], roundi(q.rating)], r.position.x + 56, r.position.y + 34, 10.8, Color(ink, .75), Look.semi())
		var grip := Contest.grip(who, q)
		Look.put(self, "%d%%" % roundi(grip * 100), r.end.x - 9, r.position.y + 18, 15, (Look.FIT if grip > .6 else Look.LAMP if grip > .42 else Look.FLARE) if not on else Look.INK, Look.head(), 2)
		Look.bar(self, Rect2(r.end.x - 45, r.position.y + 34, 36, 4), grip, Look.FIT if grip > .6 else Look.LAMP if grip > .42 else Look.FLARE)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
		for k in jobs.size():
			if job_box(k).has_point(e.position):
				accept_event()
				if jobs[k] == Plan.MARK:
					if them.is_empty():
						return
					var best: Footballer = them[0]                          # the most dangerous one, until he chooses another
					for q: Footballer in them:
						if q.rating + (4 if q.pos >= 5 else 0) > best.rating + (4 if best.pos >= 5 else 0):
							best = q
					plan.give(who, Plan.MARK, best.id)
				else:
					plan.give(who, jobs[k])
				queue_redraw()
				return
		if jobs.has(Plan.MARK):
			for k in mini(10, them.size()):
				if man_box(k).has_point(e.position):
					accept_event()
					plan.give(who, Plan.MARK, them[k].id)
					queue_redraw()
					return
	super(e)
