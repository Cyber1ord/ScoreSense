class_name LaterSheet extends Sheet
## Changes planned before the match: when, who comes on for whom, and at which score.
const WHEN := ["Whatever the score", "If behind", "If level", "If ahead"]
var plan: Plan
var rows: Array = []                                                         # [minute, on, off, when]


func about(p: Plan) -> LaterSheet:
	plan = p
	return self


func build() -> void:
	centre(640, 300)
	title = "Planned changes"
	add(Tap.new("Done", "go", 13).at(box.end.x - 92, box.position.y + 8, 80, 30)).tapped.connect(close)
	var auto_ := add(Tap.new("Auto sub: %s" % ("on" if g.c.coach.on else "off"), "full" if g.c.coach.on else "blue", 12.5).at(box.end.x - 232, box.position.y + 8, 130, 30)) as Tap
	auto_.tapped.connect(func(): instead(CoachSheet.new().about()))
	for k in 3:
		var y := box.position.y + 58 + k * 62
		var x := box.position.x + 16
		if k > plan.later.size():
			break
		if k == plan.later.size():
			add(Tap.new("Plan a change", "blue").at(x, y, 150, 40)).tapped.connect(_new)
			break
		var q: Array = plan.later[k]
		(add(Tap.new("%d'" % q[0], "blue").at(x, y, 56, 40)) as Tap).tapped.connect(func():
			q[0] = q[0] + 5 if q[0] < 85 else 46
			_again())
		(add(Tap.new(_name(q[1]), "blue", 12).at(x + 62, y, 158, 40)) as Tap).tapped.connect(func(): _choose(k, 1))
		(add(Tap.new(_name(q[2]), "blue", 12).at(x + 262, y, 158, 40)) as Tap).tapped.connect(func(): _choose(k, 2))
		(add(Tap.new(WHEN[q[3]], "line", 11).at(x + 426, y, 130, 40)) as Tap).tapped.connect(func():
			q[3] = (q[3] + 1) % 4
			_again())
		var no := add(Tap.new("", "bare").at(x + 562, y, 40, 40)) as Tap
		no.sign_ = "close"
		no.tapped.connect(func():
			plan.later.remove_at(k)
			_again())


func _again() -> void:
	instead(LaterSheet.new().about(plan))


func _name(id: int) -> String:
	for p in g.c.club.men:
		if p.id == id:
			return p.last()
	return "Nobody"


## the best man on the bench for the one who will be tired first
func _new() -> void:
	var on: Footballer = null
	var bench := plan.bench.filter(func(p): return p.pos != 0 and not plan.later.any(func(q): return q[1] == p.id))
	bench.sort_custom(func(a, b): return a.rating + 6 * a.force(Footballer.SUB) > b.rating + 6 * b.force(Footballer.SUB))
	if bench.is_empty():
		g.say("Nobody is left on the bench")
		return
	on = bench[0]
	var off: Footballer = null
	var most := -INF
	for i in range(1, 11):
		var p := plan.xi[i]
		if p and not plan.later.any(func(q): return q[2] == p.id):
			var w := on.at(plan.places()[i][0]) - p.rating * .3 - p.energy * .1
			if w > most:
				most = w
				off = p
	plan.later.append([60, on.id, off.id, 0])
	_again()


func _choose(k: int, what: int) -> void:
	var men := plan.bench.filter(func(p): return p.pos != 0) if what == 1 else plan.xi.filter(func(p): return p != null and p.pos != 0)
	g.sheet(ChoiceSheet.new().about("Who comes on?" if what == 1 else "Who goes off?", men.map(func(p): return "%s  %s %d" % [p.last(), Footballer.POS[p.pos], roundi(p.rating)]), -1, func(i):
		plan.later[k][what] = men[i].id
		_again(), 3))


func draw_inside() -> void:
	for k in mini(3, plan.later.size()):
		Look.put(self, "for", box.position.x + 16 + 241, box.position.y + 78 + k * 62, 12, Look.HAZE, null, 1)
	Look.put(self, "They are made by themselves when the minute has come. You can still change everything during the match.", box.position.x + 16, box.end.y - 22, 11, Look.HAZE)
