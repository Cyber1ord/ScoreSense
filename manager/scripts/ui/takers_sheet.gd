class_name TakersSheet extends Sheet
## Set pieces as a table: every man in a row, every task in a column. A press on a number gives him the task.
const WHAT := [["Penalty", 0], ["Free kick\nclose", 1], ["Free kick\nfar", 4], ["Corner\nleft", 2], ["Corner\nright", 3], ["Captain", 5]]
var plan: Plan
var men: Array[Footballer] = []
var top := []                                                                # the best value of each column among the eleven
var list := Rows.new()
var done := Callable()
const X := 226.0                                                             # where the numbers begin


func about(p: Plan, then := Callable()) -> TakersSheet:
	plan = p
	done = then
	return self


func build() -> void:
	title = "Set pieces and captain"
	centre(760, size.y - 22)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	add(Tap.new("Best for everything").at(box.end.x - 232, box.position.y + 9, 148, 29)).tapped.connect(func():
		for k in Plan.TAKES:
			plan.takes[k] = null
		_fresh())
	men.assign(plan.xi.filter(func(p): return p != null) + plan.bench)
	for w: Array in WHAT:
		var best := 0.0
		for p: Footballer in plan.xi:
			if p and (p.pos or w[1] == 5):
				best = maxf(best, p.dead_ball(w[1]))
		top.append(best)
	add(list.at(box.position.x + 12, box.position.y + 84, box.size.x - 24, box.size.y - 92))
	list.high = 31
	list.draw_row = _row
	list.picked.connect(_press)
	_fresh()


func _wide() -> float:
	return (list.size.x - X - 8) / WHAT.size()


func _press(i: int) -> void:
	var k := int((list.get_local_mouse_position().x - X) / _wide())
	if k < 0 or k >= WHAT.size() or list.get_local_mouse_position().x < X:
		return
	var p := men[i]
	var kind: int = WHAT[k][1]
	if p.pos == 0 and kind != 5:
		g.say("A keeper stays in his goal")
		return
	plan.takes[kind] = null if plan.takes[kind] == p else p
	Beep.play("switch")
	_fresh()


func close() -> void:
	super()
	if done.is_valid():
		done.call()


func _fresh() -> void:
	list.fill(men.size(), true)
	queue_redraw()


func draw_inside() -> void:
	Look.put(self, "Green: the best. Yellow: has the task", box.position.x + 18, box.position.y + 62, 11, Look.HAZE, null, 0, 200)
	for k in WHAT.size():
		var x := list.position.x + X + (k + .5) * _wide()
		var words: PackedStringArray = WHAT[k][0].split("\n")
		for j in words.size():
			Look.put(self, words[j], x, box.position.y + (62 if words.size() == 1 else 55 + j * 14), 11.6, Look.CHALK, Look.semi(), 1)


func _row(on: Rows, i: int, r: Rect2) -> void:
	var p := men[i]
	var y := r.get_center().y
	var plays := plan.xi.has(p)
	if i == plan.xi.filter(func(q): return q != null).size():
		on.draw_rect(Rect2(0, r.position.y - 1, r.size.x, 2), Color(Look.CHALK, .5))
	Look.face(on, Rect2(4, r.position.y + 2, 27, 27), p, Color(Look.tone(p.pos), .55), 4)
	Look.put(on, p.last(), 38, y, 12.4, Look.CHALK if plays else Look.HAZE, Look.semi(), 0, 128)
	Look.put(on, Footballer.POS[p.pos] if plays else "bench", X - 14, y, 10.8, Look.HAZE, null, 2)
	for k in WHAT.size():
		var kind: int = WHAT[k][1]
		var b := Rect2(X + k * _wide() + 4, r.position.y + 3, _wide() - 8, r.size.y - 6)
		if p.pos == 0 and kind != 5:
			Look.put(on, "–", b.get_center().x, y, 12, Color(Look.HAZE, .5), null, 1)
			continue
		var v := p.dead_ball(kind)
		var his := plan.taker(kind) == p
		var chosen: bool = plan.takes[kind] == p
		if his or chosen:
			Look.box(on, b, Look.LAMP if his else Color(Look.LAMP, .25), 4)
		else:
			Look.box(on, b, Color(Look.CHALK, .07), 4)
		Look.put(on, str(roundi(v)), b.get_center().x - (7 if chosen else 0), y, 14, Color("#221800") if his else Look.FIT if plays and v >= top[k] - 1.0 else Look.CHALK if plays else Look.HAZE, Look.head(), 1)
		if chosen:                                                           # chosen by him, not by the assistant
			on.draw_circle(Vector2(b.get_center().x + 13, y), 3.4, Color("#221800") if his else Look.LAMP, true, -1, true)
