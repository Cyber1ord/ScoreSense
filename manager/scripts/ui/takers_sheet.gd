class_name TakersSheet extends Sheet
## Who takes the penalties, the free kicks at the goal and the corners.
const WHAT := [["Penalties", "Shooting and a cool head"], ["Free kicks at goal", "Shooting, passing, touch"], ["Corners", "Passing"]]
var plan: Plan
var kind := 0
var men: Array[Footballer] = []
var tabs: Array[Tap] = []
var list := Rows.new()
var best := Tap.new("The best man", "line")
var done := Callable()


func about(p: Plan, then := Callable()) -> TakersSheet:
	plan = p
	done = then
	return self


func build() -> void:
	title = "Set pieces"
	centre(500, 330)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	for k in 3:
		var t := add(Tap.new(WHAT[k][0], "line").at(box.position.x + 18 + k * 155, box.position.y + 44, 150, 33)) as Tap
		t.tapped.connect(func(): _show(k))
		tabs.append(t)
	add(list.at(box.position.x + 14, box.position.y + 108, box.size.x - 28, box.size.y - 156))
	list.high = 30
	list.draw_row = _row
	list.picked.connect(func(i):
		plan.takes[kind] = men[i]
		_show(kind))
	add(best.at(box.position.x + 18, box.end.y - 42, 0, 32))
	best.tapped.connect(func():
		plan.takes[kind] = null
		_show(kind))
	_show(0)


func close() -> void:
	super()
	if done.is_valid():
		done.call()


func _show(k: int) -> void:
	kind = k
	men.assign(plan.xi.filter(func(p): return p != null and p.pos != 0))
	men.sort_custom(func(a, b): return a.dead_ball(kind) > b.dead_ball(kind))
	for i in 3:
		tabs[i].kind = "full" if i == k else "line"
		tabs[i].queue_redraw()
	best.visible = plan.takes[kind] != null
	list.fill(men.size())
	queue_redraw()


func draw_inside() -> void:
	var x := box.position.x + 18
	var y := box.position.y + 93
	Look.put(self, WHAT[kind][1], x, y, 12, Look.HAZE)
	Look.put(self, "Skill", box.end.x - 24, y, 11.5, Look.HAZE, null, 2)
	var t := "Chosen by you. If he is not on the pitch, the best man takes it." if plan.takes[kind] else "The best man on the pitch takes it. Press a name to choose."
	Look.put(self, t, x + (best.size.x + 12 if best.visible else 0.0), box.end.y - 26, 12, Look.HAZE)


func _row(on: CanvasItem, i: int, r: Rect2) -> void:
	var p := men[i]
	var s := Skinned.disc(g.c.club, p)
	var y := r.get_center().y
	var he := plan.taker(kind) == p
	if he:
		Look.box(on, r.grow_individual(-1, -1, -1, -1), Color(Look.CHALK, .13), 4)
	Look.disc(on, Vector2(18, y), 11.5, p.num, p.energy, s[0], s[1])
	Look.put(on, p.name, 40, y, 12.5, Look.CHALK, Look.bold() if he else Look.semi(), 0, 200)
	Look.put(on, Footballer.POS[p.pos], 250, y, 12.5, Look.HAZE)
	if he:
		Look.put(on, "your choice" if plan.takes[kind] == p else "takes them", 292, y, 12, Look.LAMP)
	Look.put(on, str(roundi(p.dead_ball(kind))), r.size.x - 10, y, 14.5, Look.CHALK, Look.head(), 2)
