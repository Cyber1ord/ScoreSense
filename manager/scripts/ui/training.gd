extends Page
## The training: choose a day and what the team does in the morning and in the afternoon. Below it who learns most.
var days := Reel.new()
var cards := Reel.new()
var halves: Array[Tap] = []
var extra := Tap.new("", "line", 11.5)
var growth := Tap.new("Who gets better", "line", 11.5)
var helper := Tap.new("Let the assistant plan", "bare", 11.5)
var day := -1                                                                # the chosen one
var half := 0
var gains := []                                                              # [man, points]


func _ready() -> void:
	for t in 2:
		var h := add(Tap.new("", "line", 11.8)) as Tap
		h.pad = 11
		h.tapped.connect(func():
			half = t
			_show())
		halves.append(h)
	add(cards)
	cards.wide = 135
	cards.big = 42
	cards.gap = 9
	cards.clip_contents = true
	cards.draw_card = _card
	cards.picked.connect(_pick)
	add(days)
	days.wide = 45
	days.gap = 4
	days.draw_card = _day
	days.picked.connect(func(i):
		day = g.c.w.day + i
		half = 0
		_show())
	for t: Tap in [extra, growth, helper]:
		t.pad = 10
		add(t)
	extra.tapped.connect(func(): g.sheet(ExtraList.new()))
	growth.tapped.connect(func(): g.sheet(GrowthSheet.new()))
	helper.tapped.connect(func():
		for d: int in g.c.week.keys():
			if d >= g.c.w.day:
				g.c.week.erase(d)
		for d in 15:
			g.c.plan_day(g.c.w.day + d)
		g.say("The assistant has planned the next two weeks")
		_show())


func veil() -> Array:
	return [.97, .97, .97]


func open(_what = null) -> void:
	day = g.c.w.day
	half = 0


## the match of a day, or nothing
func game(d: int) -> PackedInt32Array:
	for m in g.c.games(true):
		if m[0] == d:
			return m
	return PackedInt32Array()


func session() -> String:
	var s := g.c.plan_day(day)
	return s[half] if half < s.size() else ""


func _pick(i: int) -> void:
	if session() == "Travel":
		g.say("The team is on the road")
		return
	var s: Array = g.c.plan_day(day).duplicate()
	s[half] = Career.SESSIONS[i]
	g.c.week[day] = s
	cards.choose(i)
	cards.show_card(i)
	_look()
	for k in 2:
		_name(k)
	days.queue_redraw()
	queue_redraw()
	g.fresh_arc()


func _name(k: int) -> void:
	var s := g.c.plan_day(day)
	halves[k].text = ("Morning" if k == 0 else "Afternoon") + (": %s" % s[k].to_lower() if k < s.size() else "")
	halves[k].kind = "full" if k == half else "line"
	halves[k].queue_redraw()


func _show() -> void:
	fresh()
	var k := Career.SESSIONS.find(session())
	cards.choose(k, false)
	if k >= 0:
		cards.show_card(k)
	g.fresh_arc()


## who learns most from the chosen session, or who needs the rest most
func _look() -> void:
	var c := g.c
	gains.clear()
	var s := session()
	if s == "":
		return
	var weeks := maxf(3, (Day.next(5, 31, c.w.day) - c.w.day) / 7.0)
	for p in c.club.men:
		if Career.WORK[s][2].is_empty():
			if p.hurt <= c.w.day:
				gains.append([p, 100 - p.energy])
		else:
			gains.append([p, c.lesson(p, s) * 2 * weeks])
	gains.sort_custom(func(a, b): return a[1] > b[1])
	gains = gains.slice(0, 4)


func fresh() -> void:
	var c := g.c
	if day < c.w.day or day > c.w.day + 6:
		day = c.w.day
		half = 0
	var h := high()
	var w := wide()
	var play := not game(day).is_empty()
	var x := 78 + Look.width(_title(), 17, Look.head()) + 14
	for k in 2:
		_name(k)
		halves[k].visible = not play
		halves[k].at(x, 47, halves[k].wide(), 26)
		x += halves[k].size.x + 7
	days.at(w - 14 - 7 * 49 + 4, 43, 7 * 49 - 4, 34)
	days.fill(7, true)
	days.chosen = day - c.w.day
	cards.at(65, 80, w - 65 + 60, 184)
	cards.head = 13
	cards.tail = 74
	cards.visible = not play
	cards.fill(Career.SESSIONS.size(), true)
	if cards.chosen < 0 and not play:
		cards.choose(Career.SESSIONS.find(session()), false)
	extra.text = "Extra work: %d of 4" % c.extra.size() if not c.extra.is_empty() else "Extra work for one man"
	x = 78
	for t: Tap in [extra, growth, helper]:
		t.at(x, h - 37, t.wide(), 26)
		x += t.wide() + 7
	_look()
	super()


func _title() -> String:
	return "Today" if day == g.c.w.day else Day.WEEK[Day.week(day)]


func arc() -> Array:
	if g.c == null or g.c.sacked or not g.c.match_today().is_empty():
		return g.day_button()
	var s: Array = g.c.plan_day(g.c.w.day)
	if s.is_empty() or s[0] in ["Rest", "Recovery"] and s[1] in ["Rest", "Travel", "Recovery"]:
		return g.day_button()                                                # nothing to train, or the match has been played
	return ["Train", "then it is %s" % Day.WEEK[Day.week(g.c.w.day + 1)]]


func arc_tapped() -> void:
	var c := g.c
	if c.sacked or not c.match_today().is_empty() or arc()[0] != "Train":
		g.day_tapped()
		return
	var was := {}
	for p in c.club.men:
		was[p] = p.s.duplicate()
	var before := c.eleven_energy()
	var s: Array = c.plan_day(c.w.day).duplicate()
	var on := c.w.day
	await g.next_day()
	if g.now == "training" and not c.sacked:
		day = c.w.day
		_show()
		var news := TrainedSheet.new().about(on, s, was, before)
		if news.jumps.is_empty():
			news.free()
			g.say("Everybody has learnt a little. Energy %d (%+d)" % [roundi(c.eleven_energy()), roundi(c.eleven_energy()) - roundi(before)])
		else:
			g.sheet(news)


func _day(on: Reel, i: int, r: Rect2) -> void:
	var c := g.c
	var d := c.w.day + i
	var p := Day.parts(d)
	var m := game(d)
	var full := i == on.chosen
	if not m.is_empty():
		Look.box(on, r, Skinned.main, 5, Look.CHALK if full else Color(0, 0, 0, 0), 2.0 if full else 0.0)
		Look.put(on, "%s %d" % [Day.WEEK[Day.week(d)].left(3), p[2]], r.get_center().x, r.position.y + 11, 10.4, Skinned.ink, Look.semi(), 1)
		Look.put(on, g.other(m).code, r.get_center().x, r.position.y + 24, 11.4, Skinned.ink, Look.head(), 1)
		return
	Look.box(on, r, Color(Look.CHALK, .10), 5, Look.CHALK if full else Color(0, 0, 0, 0), 2.0 if full else 0.0)
	Look.put(on, "%s %d" % [Day.WEEK[Day.week(d)].left(3), p[2]], r.get_center().x, r.position.y + 12, 10.4, Look.CHALK if full else Look.HAZE, Look.bold() if full else Look.semi(), 1)
	var s := c.plan_day(d)
	for k in 2:
		var col: Color = SessionCard.LOOKS[s[k]][0]
		Look.fill(on, Rect2(r.position.x + 6 + k * (r.size.x - 10) * .5, r.position.y + 21, (r.size.x - 16) * .5, 6), col.lightened(.22), 2)


func _card(on: Reel, i: int, r: Rect2) -> void:
	var s: String = Career.SESSIONS[i]
	var t := on.grown(i)
	r = r.grow_individual(0, -4, 0, -4)
	SessionCard.paint(on, r, s, g.c, t)
	Look.ring(on, r.grow(t * .8), Color(Look.CHALK, lerpf(.24, 1, t)), 7, 1.2 if t < .5 else 2.6)


func _draw() -> void:
	var c := g.c
	var h := high()
	var w := wide()
	Look.ground(self, Rect2(-60, 38, wide() + 160, high()))
	Look.put(self, _title(), 78, 60, 17, Look.CHALK, Look.head())
	var m := game(day)
	if not m.is_empty():
		_match(m, Rect2(78, 84, w - 92, 176))
	var y := 275.0
	var s := session()
	if s != "":
		var rest: bool = Career.WORK[s][2].is_empty()
		var note := ""
		if s == "Team shape":
			note = "The team knows %s: %d%%, after it %d%%" % [c.club.plan.label(), roundi(c.club.plan.known.get(c.club.plan.shape, 0.0)), minf(100, roundi(c.club.plan.known.get(c.club.plan.shape, 0.0) + 3.2))]
		elif s == "Set pieces":
			note = "Corners and free kicks: %d%%, after it %d%%" % [roundi(c.piece), roundi(minf(100, c.piece + 3))]
		else:
			note = "Energy of the eleven: %d" % roundi(c.eleven_energy())
			for q: Array in c.forecast(7):
				if q[2]:
					note += ", %s at kick-off %d" % ["today" if q[0] == c.w.day else Day.WEEK[Day.week(q[0])], roundi(q[1])]
					break
		Look.put(self, "Who needs it most" if rest else "Who learns most from it, by May", 78, y, 12.4, Look.CHALK, Look.bold())
		Look.put(self, note, 78 + 4 * 143 - 8, y, 11.4, Look.HAZE, null, 2)
		for k in gains.size():
			_man(gains[k], Rect2(78 + k * 143, y + 13, 135, 56), rest)


func _man(q: Array, r: Rect2, rest: bool) -> void:
	var p: Footballer = q[0]
	Look.box(self, r, Look.CARD, 5)
	Look.face(self, Rect2(r.position + Vector2(6, 6), Vector2(44, 44)), p)
	var x := r.position.x + 58
	Look.put(self, p.last(), x, r.position.y + 13, 11.4, Look.CHALK, Look.semi(), 0, r.end.x - x - 4)
	var w := Look.put(self, str(roundi(p.energy if rest else p.rating)), x, r.position.y + 31, 18, Look.level(p.energy) if rest else Look.CHALK, Look.head())
	Look.put(self, "energy" if rest else "+%.1f" % q[1] if q[1] >= .05 else "at his best", x + w + 6, r.position.y + 32, 11.8 if not rest and q[1] >= .05 else 10.8, Look.HAZE if rest or q[1] < .05 else Look.FIT, Look.bold() if not rest and q[1] >= .05 else null)
	Look.bar(self, Rect2(x, r.position.y + 45, 54, 3.6), p.energy / 100.0, Look.level(p.energy))


## the day of a match: both shirts
func _match(m: PackedInt32Array, r: Rect2) -> void:
	var c := g.c
	var a := c.w.clubs[m[1]]
	var b := c.w.clubs[m[2]]
	Look.fade(self, r, Look.hue(Color("#334553"), Color("#383b40")), Look.hue(Color("#171f27"), Color("#23262a")), 7)
	Look.ring(self, r, Look.EDGE, 7)
	var x := r.get_center().x
	var z := Vector2(.6727, 1) * (r.size.y - 14)
	Look.picture(self, Studio.kit(a), Rect2(Vector2(x - 190 - z.x * .5, r.position.y + 7), z))
	Look.picture(self, Studio.kit(b, Kits.away(a, b) != b.home_kit), Rect2(Vector2(x + 190 - z.x * .5, r.position.y + 7), z))
	Look.put(self, "%s, %s" % ["Today" if m[0] == c.w.day else Day.full(m[0]), League.hour(m)], x, r.position.y + 38, 12.4, Look.HAZE, null, 1)
	for k in 2:
		var s := ("v " if k else "") + (b.short if k else a.short)
		Look.put(self, s, x, r.position.y + 70 + k * 30, 27, Look.CHALK, Look.head(), 1, 230)
	Look.put(self, "No training today" if m[0] == c.w.day else "No training on that day", x, r.position.y + 140, 12, Look.HAZE, null, 1)
