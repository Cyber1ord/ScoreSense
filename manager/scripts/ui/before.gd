extends Page
## Both teams beside each other: what they are worth, how they stand, what the model thinks. On the day of the match it begins here.
var a := Figure.new()
var b := Figure.new()
var front := Control.new()
var chips: Array[Tap] = []
var back := Tap.new("", "bare")
var laws := Tap.new("Rules", "line", 11.5)                                   # above, on the right: the row below is full on the day of the match
var m := PackedInt32Array()
var sides: Array[Club] = []
var kits := []
var numbers := []                                                            # for each side: attack, midfield, defence, teamwork, energy
var odds := PackedFloat32Array([0, 0, 0])
var today := false
var _t := 0.0
const WORDS := ["Attack", "Midfield", "Defence", "Teamwork", "Energy"]


func _ready() -> void:
	add(a)
	add(b)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)
	for t: String in ["Change the team", "Study them", "Talk to the team", "Energy", "Only the result", "First eleven"]:
		chips.append(add(Tap.new(t)) as Tap)
	chips[0].tapped.connect(func(): g.go("tactics"))
	chips[1].tapped.connect(func(): g.sheet(StudySheet.new()))
	chips[2].tapped.connect(func(): g.sheet(WordsSheet.new()))
	chips[3].sign_ = "pack"
	chips[3].tapped.connect(func(): g.sheet(CareSheet.new()))
	chips[4].tapped.connect(func(): g.quick_result())
	chips[5].tapped.connect(func():
		g.c.switch_eleven(1 - g.c.eleven)
		Beep.play("switch")
		_t = 0
		fresh())
	add(laws)
	laws.pad = 6
	laws.tapped.connect(func(): g.sheet(RulesSheet.new().about(m)))
	add(back)
	back.sign_ = "back"
	back.pad = 6
	back.tapped.connect(func(): g.go("office"))


func veil() -> Array:
	return [0, 0, 0]


func soft() -> bool:
	return true


func open(_what = null) -> void:
	_t = 0


func fresh() -> void:
	var c := g.c
	m = c.next_match()
	if m.is_empty():
		return
	today = m[0] <= c.w.day
	sides = [c.w.clubs[m[1]], c.w.clubs[m[2]]]
	if today:
		c.meet(sides[1] if sides[0] == c.club else sides[0])
	odds = c.odds(m)
	kits = [sides[0].home_kit, Kits.away(sides[0], sides[1])]
	numbers.clear()
	for s: Club in sides:
		if s.plan.xi.size() != 11:
			s.look(c.w.day)
		var n := s.plan.numbers()
		var e := 0.0
		var k := 0
		for p in s.plan.xi:
			if p:
				e += p.energy
				k += 1
		numbers.append([n[0], n[1], n[2], s.plan.unity(), e / maxi(1, k)])
	a.wear(_star(sides[0]), c.w, kits[0])
	b.wear(_star(sides[1]), c.w, kits[1])
	var h := high()
	var w := wide()
	front.size = size
	a.at(4, 58, 206, h - 58)
	b.at(w - 210, 58, 206, h - 58)
	for f: Figure in [a, b]:
		f.frame = Vector2(1.985 - (h - 58) / 194.0, 1.985)
	a.turn_to = .36
	b.turn_to = -.36
	var some: Array = [chips[5], chips[0], chips[1], chips[2], chips[3], chips[4]] if today else [chips[5], chips[0], chips[1]]
	chips[5].text = Career.TWO[c.eleven]
	chips[5].kind = "go" if c.eleven else "blue"
	chips[5].sign_ = "squad"
	chips[5].queue_redraw()
	var sum := -7.0
	for t: Tap in chips:
		t.visible = some.has(t)
		t.pad = 8
		if t.visible:
			sum += t.wide() + 7
	var x := maxf(10, (w - 176 - sum) * .5)
	for t: Tap in some:
		t.at(x, h - 42, t.wide(), 28)
		x += t.wide() + 7
	chips[2].kind = "full" if c.spoke >= 0 and c.spoke_on == c.w.day else "line"
	chips[2].queue_redraw()
	back.at(10, 9, 34, 32)
	laws.at(w - 70, 11, 58, 28)
	front.queue_redraw()
	super()


func _star(c: Club) -> Footballer:
	var best: Footballer = null
	for p in c.men:
		if p.pos != 0 and p.hurt <= g.c.w.day and (best == null or p.rating > best.rating):
			best = p
	return best


func arc() -> Array:
	if m.is_empty() or not today:
		return g.day_button()
	return ["Kick off", League.hour(m)]


func arc_tapped() -> void:
	if today:
		g.save_game()
		g.go("match")
	else:
		g.next_day()
		g.go("office")


func _process(dt: float) -> void:
	if _t < 1 and is_visible_in_tree():                                      # the bars grow when he comes in
		_t = minf(1, _t + dt * 1.6)
		front.queue_redraw()


func _draw() -> void:
	var h := high()
	var w := wide()
	draw_rect(Rect2(-60, 0, w + 120, h), Color(Look.NIGHT, .46))
	Look.breath(self, Rect2(w * .5 - 380, -60, 760, h + 120), .72)


func _front() -> void:
	if m.is_empty():
		return
	var c := g.c
	var h := high()
	var w := wide()
	var mid := w * .5
	Look.fade(front, Rect2(-60, h - 92, w + 120, 93), Color(Look.NIGHT, 0), Color(Look.NIGHT, .90))
	var l := c.league()
	var land: String = c.w.leagues[sides[0].league].land
	var late := League.hour(m) >= "17:00"
	var kind := c.weather(m)
	var hate := Rivals.called(sides[0], sides[1])
	Look.put(front, ("%s. " % hate if hate else "") + "%s, %s. %s, %d°" % [c.title(m), c.ground(m), Weather.word(kind, late), Weather.degrees(land, m[0], m[1], late)], mid, 20, 12, Look.HAZE, null, 1)
	if m.size() > 5 and m[Cup.LEG] == 1:
		_leg("First leg", "The second one is %s" % ("at home" if m[2] == c.club.i else "away"), mid)
	if Weather.DOES[kind] and not (m.size() > 5 and m[Cup.LEG] > 0):
		Look.put(front, Weather.DOES[kind], mid, 86, 11.2, Look.LAMP, Look.semi(), 1)
	if m.size() > 5 and m[Cup.LEG] == 2:
		var f := c.cup_of(m).first(m)
		var lead: int = (f[4] - f[3]) * (1 if m[1] == c.club.i else -1)       # what he takes with him from the first leg
		_leg("Second leg", "First leg %d–%d. %s" % [f[4], f[3], "Level" if lead == 0 else "You lead by %d" % lead if lead > 0 else "You need %d goal%s to draw level" % [-lead, "" if lead == -1 else "s"]], mid)
	for k in 2:
		var s := sides[k]
		var z := 27.0
		while Look.width(s.name, z, Look.head()) > 112 and z > 11:
			z -= 1
		var x := mid - 229 if k == 0 else mid + 229
		Crest.paint(front, s, Vector2(x + (28 if k == 0 else -28), 55), 52)
		x += 62 if k == 0 else -62
		Look.put(front, s.name, x, 46, z, Look.CHALK, Look.head(), 0 if k == 0 else 2)
		Look.stars(front, x, 68, Look.club_stars(s.level), 11.5, 0 if k == 0 else 2)
		if s != c.club:
			Look.put(front, "Manager: %s" % c.boss(s), x, 85, 10.6, Look.HAZE, null, 0 if k == 0 else 2)
	for k in 2:                                                              # what each eleven is worth in one number
		var worth := Plan.one(sides[k].plan.numbers())
		var bx := Rect2(mid - 45 if k == 0 else mid + 9, 38, 36, 24)
		Look.box(front, bx, Look.hue(Color("#06090c"), Color("#0a0b0d")), 4, Look.hue(Color("#3c5162"), Color("#42464c")), 1.0)
		Look.put(front, str(roundi(worth)), bx.get_center().x, 50, 16.5, Look.CHALK, Look.head(), 1)
	Look.put(front, "v", mid, 49, 13, Look.HAZE, Look.heavy(), 1)
	# the five numbers
	var grow := 1.0 - pow(1.0 - _t, 3)
	var ink := []
	for k in 2:
		var col := Color(kits[k][0])
		if col.get_luminance() < .10 or Look.far(col, Look.NIGHT) < .42:
			col = Color(kits[k][4]) if Look.far(Color(kits[k][4]), Look.NIGHT) > .42 else Look.HAZE
		ink.append(col)
	for i in 5:
		var y := 104.0 + i * 21.3
		Look.put(front, WORDS[i], mid, y, 12, Look.CHALK, Look.semi(), 1)
		var better := roundi(numbers[0][i]) - roundi(numbers[1][i])
		for k in 2:
			var v: float = numbers[k][i]
			var side := -1.0 if k == 0 else 1.0
			var x0 := mid + side * 42
			var len := 127.0
			var share := clampf((v - 45) / 52.0, .04, 1) * grow
			Look.box(front, Rect2(x0 if k else x0 - len, y - 3.5, len, 7), Color(0.933, 0.945, 0.918, .15), 2)
			var r := Rect2(x0 if k else x0 - len * share, y - 3.5, len * share, 7)
			Look.fill(front, r, ink[k], 2)
			Look.put(front, str(roundi(v * grow)), mid + side * 199, y, 16.5, Look.CHALK if better == 0 or (better > 0) == (k == 0) else Look.HAZE, Look.head(), 0 if k == 0 else 2)
	# how they stand
	for k in 2:
		var x := mid - 199.0 if k == 0 else mid + 51
		var p := sides[k].plan
		Look.put(front, p.label(), x, 218, 12.2, Look.CHALK, Look.bold())
		Look.put(front, p.style() if sides[k] == c.club else Manner.name_(sides[k], c.w), x + 148, 218, 11.6, Look.HAZE, null, 2)
		_pitch(Rect2(x, 228, 148, 95), p, k == 1, ink[k], Kits.keeper(kits[0], kits[1], k))
	Look.put(front, "My model", mid, 252, 11, Look.HAZE, null, 1)
	Look.put(front, "%d%%" % roundi(odds[0] * 100 * grow), mid, 275, 27, Look.CHALK, Look.head(), 1)
	Look.put(front, "you win", mid, 295, 11, Look.CHALK, null, 1)
	Look.put(front, "%d%% draw" % roundi(odds[1] * 100), mid, 309, 11, Look.HAZE, null, 1)


## which of two matches it is
func _leg(what: String, text: String, mid: float) -> void:
	var a := Look.width(what, 12, Look.bold()) + 16
	var b := Look.width(text, 11.4, Look.semi())
	var x := mid - (a + 9 + b) * .5
	Look.box(front, Rect2(x, 73, a, 17), Look.LAMP, 4)
	Look.put(front, what, x + a * .5, 82, 12, Look.INK, Look.bold(), 1)
	Look.put(front, text, x + a + 9, 82, 11.4, Look.LAMP, Look.semi())


## a small pitch with the eleven as dots; the away side comes from the right
func _pitch(r: Rect2, p: Plan, turned: bool, shirt: Color, goal: Array) -> void:
	Look.box(front, r, Color("#2f7d38"), 4)
	for k in range(0, 9, 2):
		front.draw_rect(Rect2(r.position.x + r.size.x / 9 * k + (2 if k == 0 else 0), r.position.y + (1 if k in [0, 8] else 0), r.size.x / 9 - (2 if k in [0, 8] else 0), r.size.y - (2 if k in [0, 8] else 0)), Color("#347f3b"))
	var c := Color(Look.CHALK, .62)
	var q := r.grow(-3)
	front.draw_rect(q, c, false, 1, true)
	front.draw_line(Vector2(q.get_center().x, q.position.y), Vector2(q.get_center().x, q.end.y), c, 1, true)
	front.draw_arc(q.get_center(), 12, 0, TAU, 40, c, 1, true)
	for side in 2:
		var bx := q.position.x if side == 0 else q.end.x - 21
		front.draw_rect(Rect2(bx, q.get_center().y - 23, 21, 46), c, false, 1, true)
	for i in 11:
		var s: Array = p.places()[i]
		var u: float = s[1] * .0094 + .015
		var v: float = s[2] * .01
		if turned:
			u = 1 - u
			v = 1 - v
		var at := q.position + Vector2(u, v) * q.size
		front.draw_circle(at, 5.6, Look.CHALK, true, -1, true)
		front.draw_circle(at, 4.3, shirt if i else Color(goal[0]), true, -1, true)


func _gui_input(e: InputEvent) -> void:                                      # a press on a small pitch shows the men on it
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed and not m.is_empty():
		var mid := wide() * .5
		for k in 2:
			if Rect2(mid - 199.0 if k == 0 else mid + 51, 210, 148, 113).has_point(e.position):
				accept_event()
				if sides[k] == g.c.club:
					g.go("tactics")
				else:
					g.sheet(StudySheet.new())
