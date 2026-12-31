extends Page
## One man in full: how good he is, his season, how he grows, his contract. Everything one can do with him is at the foot.
const TABS := ["Skills", "Character", "Season", "Growth", "Contract"]
const FOOT := 54.0
var man := Figure.new()
var who: Footballer
var own: Texture2D                                                           # his picture, when the manager has chosen one
var front := Control.new()
var tab := 0
var tabs: Array[Tap] = []
var foot: Array[Tap] = []
var knack: Array[Tap] = []


func _ready() -> void:
	add(man)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)
	for k in TABS.size():
		var t := add(Tap.new(TABS[k], "bare")) as Tap
		t.modulate.a = 0
		t.tapped.connect(func():
			tab = k
			fresh())
		tabs.append(t)
	for k in Footballer.MOST:
		var t := add(Tap.new("", "bare")) as Tap
		t.modulate.a = 0
		t.tapped.connect(func(): g.sheet(KnackSheet.new().about(who)))
		knack.append(t)
	for t: String in ["Previous", "Next", "Extra training", "Give energy", "Sell or lend", "Change look"]:
		var b := add(Tap.new(t, "blue", 12.8)) as Tap
		b.face = "Head"
		foot.append(b)
	foot[0].tapped.connect(func(): _turn(-1))
	foot[1].tapped.connect(func(): _turn(1))
	foot[2].tapped.connect(func(): g.sheet(ChoiceSheet.new().about("What should %s learn?" % who.last(), ["Special training", "Daily extra work", "New position", "Special skill"], -1, func(k):
		if k == 0:
			g.sheet(DrillSheet.new().about(who))
		elif k == 1:
			var at: int = g.c.extra.size()
			for j in g.c.extra.size():
				if g.c.extra[j][0] == who:
					at = j
			if at >= g.c.benches():
				g.say("%d men already do extra work. A better training ground makes room for more" % at)
				return
			var s := ExtraSheet.new().about(at)
			s.first = who
			g.sheet(s)
		elif k == 2:
			_places()
		else:
			g.sheet(KnackSheet.new().about(who)))))
	foot[3].tapped.connect(func(): g.sheet(CareSheet.new().about(who)))
	foot[4].tapped.connect(func(): g.sheet(LeaveSheet.new().about(who)))
	foot[5].tapped.connect(func(): g.sheet(FaceSheet.new().about(who)))


func head() -> String:
	return who.name if who else ""


func open(what = null) -> void:
	if what is Footballer and what.club == g.c.club.i:
		if what != who:
			tab = 0
		_show(what)
	elif who == null or who.club != g.c.club.i:
		_show(g.c.club.men[0])


func _show(p: Footballer) -> void:
	who = p
	man.wear(p, g.c.w, g.c.club.home_kit if p.pos else Kits.keeper(g.c.club.home_kit, g.c.club.away_kit, 0))
	own = Photo.of(p)
	man.visible = own == null
	man.turn = 1.1
	man.turn_to = .22
	man.smile = clampf((p.mood - 45) / 60.0, 0, .7)


func _turn(step: int) -> void:
	var l := g.page("squad")
	l.order()
	var men: Array = l.men if l.men.has(who) else g.c.club.men
	_show(men[posmod(men.find(who) + step, men.size())])
	l.who = who
	g.fresh()


func _places() -> void:
	if who.pos == 0:
		g.say("Keepers stay keepers")
		return
	var some := range(1, 10).filter(func(k): return k != who.pos and not who.also.has(k))
	some.sort_custom(func(x, y): return Career.lesson_days(who, x) < Career.lesson_days(who, y))
	g.sheet(ChoiceSheet.new().about("Which position? So many days", some.map(func(k): return "%s, %d" % [Footballer.POS[k], Career.lesson_days(who, k)]), -1, func(i):
		var s := g.c.learn_place(who, some[i])
		g.say(s if s else "%s starts to learn it: %s" % [who.last(), Footballer.PLACE[some[i]].to_lower()])
		fresh()))


func edge() -> float:
	return wide() * .364


func fresh() -> void:
	if who == null or who.club != g.c.club.i:                                # he has left
		if g.now == "player":
			g.go.call_deferred("squad")
		return
	var h := high()
	var w := wide()
	var e := edge()
	front.size = size
	own = Photo.of(who)
	man.visible = own == null
	man.at(e * .5 - 70, 44, 205, h - FOOT - 44)
	man.frame = Vector2(.86, 1.99)
	var tw := (w - 17 - e) / TABS.size()
	for k in TABS.size():
		tabs[k].at(e + k * tw, 44, tw, 27)
	for k in Footballer.MOST:
		knack[k].visible = tab == 1
		knack[k].at(e + 11 + k * (w - 28 - e) / 4, h - FOOT - 50, (w - 28 - e) / 4 - 6, 42)
	var x := 17.0
	for k in 5:
		if k == 2:
			x = e
		foot[k].at(x, h - 43, [92, 92, 106, 92, 100][k], 32)
		x += foot[k].size.x + 7
	foot[5].at(17, h - FOOT - 98, 104, 28)
	front.queue_redraw()
	super()


func arc() -> Array:
	return ["New contract", ""]


func arc_tapped() -> void:
	g.sheet(TalkSheet.new().about(who))


func go_box() -> Rect2:
	return Rect2(wide() - 17 - 144, high() - 43, 144, 32)


func _draw() -> void:
	if who == null:
		return
	var w := wide()
	var h := high()
	var e := edge()
	Look.fade(self, Rect2(-60, 38, w + 120, h), Look.hue(Color(0.114, 0.201, 0.272), Color(0.170, 0.186, 0.211), .76), Look.hue(Color(0.068, 0.107, 0.148), Color(0.127, 0.139, 0.157), .93))
	var a := Color(Skinned.main.darkened(.25), .92)
	var b := Color(Skinned.main.darkened(.72), .55)
	draw_polygon(PackedVector2Array([Vector2(-60, 38), Vector2(e - 6, 38), Vector2(e - 58, h - FOOT), Vector2(-60, h - FOOT)]), PackedColorArray([a, b, b, a]))
	Look.put(self, str(who.num), 4, 175, 200, Color(1, 1, 1, .09), Look.head())
	Look.glow(self, Rect2(e * .5 - 90, 70, 250, 270), Color(1, 1, 1, .13))


func _front() -> void:
	if who == null:
		return
	var c := g.c
	var w := wide()
	var h := high()
	var e := edge()
	if own:
		var z := minf(160, e - 132)
		var r := Rect2(118 + (e - 132 - z) * .5, 82, z, z)
		Look.picture(front, own, r, 7)
		Look.ring(front, r, Color(1, 1, 1, .75), 7, 1.6)
	Look.badge(front, Vector2(47, 80), 31, who.rating, who.pos)
	Look.stars(front, 15, 125, Look.man_stars(who.rating), 13)
	Look.form(front, Vector2(24, 146), who.form, 15)
	Look.put(front, ["In great form", "In good form", "Normal form", "Below his best", "Out of form"][0 if who.form > .75 else 1 if who.form > .25 else 2 if who.form > -.25 else 3 if who.form > -.75 else 4], 38, 146, 10.6, Look.CHALK, Look.semi(), 0, 74)
	var m: Array = load("res://scripts/ui/squad.gd").mood(who, c)
	var also: String = Footballer.PLACE[who.pos] if who.also.is_empty() else "%s, also %s" % [Footballer.POS[who.pos], ", ".join(Array(who.also).slice(0, 3).map(func(k): return Footballer.POS[k]))]
	Look.fill(front, Rect2(12, h - FOOT - 66, 142, 58), Look.hue(Color(0.074, 0.116, 0.160), Color(0.138, 0.151, 0.170), .88), 6)
	Look.flag(front, Look.nation(c.w, who), 21, h - FOOT - 53, 14)
	Look.put(front, "%d years, %s foot" % [who.age(c.w.day), "left" if Traits.left(who) else "right"], 41, h - FOOT - 53, 10.2, Look.CHALK, Look.semi(), 0, 110)
	Look.put(front, also, 21, h - FOOT - 37, 10.2, Look.CHALK, Look.semi(), 0, 128)
	Look.put(front, "%s, energy %d" % [m[0], roundi(who.energy)], 21, h - FOOT - 21, 10.2, Look.HAZE if m[1] == Look.HAZE else m[1], Look.semi(), 0, 128)
	# the right side
	var tw := (w - 17 - e) / TABS.size()
	for k in TABS.size():
		var r := Rect2(e + k * tw, 44, tw - 3, 27)
		Look.fade(front, r, Look.BLUE[0] if k == tab else Look.hue(Color("#29455b"), Color("#3a3f47")), Look.BLUE[1] if k == tab else Look.hue(Color("#21394d"), Color("#30353c")), 5, false, 3)
		Look.put(front, TABS[k], r.get_center().x, r.get_center().y, 12.6, Color.WHITE if k == tab else Color("#a9c2e2"), Look.head(), 1)
	var all := Rect2(e, 71, w - 17 - e, h - FOOT - 8 - 71)
	Look.fill(front, all, Look.hue(Color(0.096, 0.166, 0.222), Color(0.140, 0.153, 0.172), .93), 5, 12)
	front.draw_rect(Rect2(e, 71, all.size.x, 2), Look.BLUE[0])
	match tab:
		0: _skills(all)
		1: _character(all)
		2: _season(all)
		3: _growth(all)
		4: _contract(all)
	front.draw_rect(Rect2(-60, h - FOOT, w + 120, FOOT + 10), Look.hue(Color(0.040, 0.061, 0.084), Color(0.073, 0.079, 0.089), .95))
	front.draw_line(Vector2(-60, h - FOOT), Vector2(w + 60, h - FOOT), Look.hue(Color("#425b70"), Color("#4b5057")), 1.4)


func _skills(r: Rect2) -> void:
	var cw := (r.size.x - 18) / 3
	var g_ := Traits.groups(who)
	for j in 3:
		var x := r.position.x + 12 + j * cw
		var y := r.position.y + 17
		var some: Array = Traits.GROUPS[g_[j]].filter(func(k): return who.pos or k != Traits.PLACED)   # a keeper has a position of his own
		Look.put(front, Traits.FIELD[g_[j]], x, y, 12.4, Look.LAMP, Look.head())
		var sum := 0.0
		for i in some.size():
			var v := Traits.of(who, some[i])
			sum += v
			var yy := y + 20 + i * 20.4
			if i % 2 == 0:
				Look.fill(front, Rect2(x - 5, yy - 10, cw - 6, 20), Color(1, 1, 1, .045), 3)
			Look.put(front, Traits.NAMES[some[i]], x, yy, 10.8, Color("#d3deec"), Look.semi())
			front.draw_rect(Rect2(x + cw - 84, yy - 1.5, 42, 4), Color(1, 1, 1, .15))
			front.draw_rect(Rect2(x + cw - 84, yy - 1.5, 42 * v / 100, 4), Look.FIT if v >= 80 else Look.LAMP if v >= 65 else Color("#ef7b54"))
			Look.put(front, str(roundi(v)), x + cw - 16, yy, 13, Look.CHALK, Look.head(), 2)
		Look.put(front, str(roundi(sum / some.size())), x + cw - 16, y, 12.4, Look.LAMP, Look.head(), 2)


func _character(r: Rect2) -> void:
	var v := Traits.man(who)
	Look.put(front, Traits.kind(who), r.position.x + 12, r.position.y + 14, 11.8, Look.LAMP, Look.head())
	var any := false
	for i in v.size():
		var y := r.position.y + 33 + i * 17.6
		if i % 2 == 0:
			Look.fill(front, Rect2(r.position.x + 7, y - 8.6, r.size.x - 14, 17.2), Color(1, 1, 1, .045), 3)
		Look.put(front, Traits.CHARACTER[i], r.position.x + 12, y, 10.8, Color("#d3deec"), Look.semi())
		var hue := Look.FIT if v[i] >= 4 else Look.LAMP if v[i] == 3 else Color("#ef7b54")
		for n in 5:
			Look.fill(front, Rect2(r.position.x + 112 + n * 17, y - 3, 14, 6), hue if n < v[i] else Color(1, 1, 1, .15), 2)
		Look.put(front, Traits.MEANS[i][v[i] - 1], r.position.x + 212, y, 10.6, Look.HAZE, Look.semi())
		var real := Traits.known(who, i) > 0
		any = any or real
		if real:
			Look.put(front, "from his record", r.end.x - 13, y, 9.4, Look.FIT, Look.semi(), 2)
	Look.put(front, "The rest is made by the game" if any else "Made by the game", r.end.x - 13, r.position.y + 14, 9.4, Look.HAZE, Look.semi(), 2)
	# what is special about him
	var y := knack[0].position.y
	front.draw_line(Vector2(r.position.x, y - 27), Vector2(r.end.x, y - 27), Color(1, 1, 1, .12), 1)
	Look.put(front, "Special skills", r.position.x + 11, y - 13, 11.4, Look.LAMP, Look.head())
	var has_ := who.knacks()
	for k in Footballer.MOST:
		var b := Rect2(knack[k].position, knack[k].size)
		Look.box(front, b, Look.hue(Color("#111b25"), Color("#202327")), 5, Look.LAMP if k < has_.size() else Look.hue(Color("#596c7b"), Color("#5b5f64")), 1.0)
		var q: Array = Footballer.KNACKS[has_[k]] if k < has_.size() else ["Free place", "%d points" % Career.KNACK_COST]
		Look.put(front, q[0], b.position.x + 9, b.position.y + 14, 11.8, Look.CHALK if k < has_.size() else Look.HAZE, Look.head())
		if k < has_.size():
			for step_ in Footballer.TOP:
				Look.fill(front, Rect2(b.position.x + 9 + step_ * 8, b.position.y + 27, 6, 6), Look.LAMP if step_ < who.level(has_[k]) else Color(Look.CHALK, .16), 1.5)
		else:
			Look.put(front, q[1], b.position.x + 9, b.position.y + 30, 9.2, Look.HAZE, Look.semi(), 0, b.size.x - 14)


func _big(x: float, y: float, value: String, what: String) -> void:
	Look.put(front, value, x, y, 28, Look.CHALK, Look.head(), 1)
	Look.put(front, what, x, y + 22, 10.4, Look.HAZE, Look.semi(), 1)


func _season(r: Rect2) -> void:
	var some := [[str(who.apps), "Matches"], [str(who.goals), "Goals"], [str(who.cup_goals), "Cup goals"], [str(who.helps), "Assists"], ["%.1f" % who.mark() if who.played else "–", "Mark"], [str(who.yellows), "Yellow cards"]]
	for k in 5:
		_big(r.position.x + r.size.x * (k + .5) / 5, r.position.y + 34, some[k][0], some[k][1])
	var top := r.position.y + 78
	Look.put(front, "By competition", r.position.x + 14, top, 11.4, Look.LAMP, Look.head())
	for k in 3:
		Look.put(front, ["Matches", "Goals", "Assists"][k], r.position.x + 14 + r.size.x * [.60, .75, .92][k], top, 10.2, Look.HAZE, null, 2)
	var league := g.c.w.leagues[g.c.w.clubs[who.club].league].name if who.club >= 0 else "League"
	var now := who.record(league)
	if now.is_empty():
		now = [[league, 0, 0, 0]]
	now = now.slice(0, 5)
	for k in now.size():
		for i in 4:
			Look.put(front, str(now[k][i]), r.position.x + 14 + r.size.x * [0.0, .60, .75, .92][i], top + 19 + k * 17, 11.6, Look.CHALK, Look.semi() if i in [0, 2] else null, 0 if i == 0 else 2, r.size.x * .5 if i == 0 else 0.0)
	top += 19 + now.size() * 17 + 10
	Look.put(front, "Seasons before", r.position.x + 14, top, 11.4, Look.LAMP, Look.head())
	if who.old.is_empty():
		Look.put(front, "This is the first one on record", r.position.x + 14, top + 20, 11.4, Look.HAZE)
	var past := who.old.slice(-clampi(int((r.end.y - top - 14) / 18), 1, 6))
	past.reverse()
	for k in past.size():
		var q: Array = past[k]
		var y := top + 20 + k * 18
		for i in 5:
			Look.put(front, [str(q[0]), str(q[1]), "%d matches" % q[2], "%d goals" % q[3], "rating %d" % q[4]][i], r.position.x + 14 + r.size.x * [0, .13, .44, .64, .82][i], y, 11.4, Look.CHALK if i == 1 else Look.HAZE, Look.semi() if i == 1 else null)


func _growth(r: Rect2) -> void:
	var c := g.c
	var top := c.could_reach(who)
	var some := [[str(roundi(who.rating)), "Now"], [str(top.x) if top.x == top.y else "%d to %d" % [top.x, top.y], "Could reach, says the scout"], ["%+.1f" % c.gain(who) if who.top > who.rating + .3 else "0", "In a year like this"]]
	for k in 3:
		_big(r.position.x + r.size.x * (k + .5) / 3, r.position.y + 32, some[k][0], some[k][1])
	Look.put(front, "Rating by age", r.position.x + 14, r.position.y + 78, 11.4, Look.LAMP, Look.head())
	_curve(Rect2(r.position.x + 14, r.position.y + 84, r.size.x - 28, r.size.y - 122))
	var y := r.end.y - 17
	if c.lessons.has(who.id):
		var x: Array = c.lessons[who.id]
		Look.put(front, "Learns to play %s: %d of %d days" % [Footballer.PLACE[x[0]].to_lower(), x[1], Career.lesson_days(who, x[0])], r.position.x + 14, y, 11.2, Look.FIT, Look.semi())
	else:
		var e := c.extra.filter(func(q): return q[0] == who)
		Look.put(front, "Extra work on his %s" % Footballer.SKILLS[e[0][1]].to_lower() if not e.is_empty() else "No extra work at the moment", r.position.x + 14, y, 11.2, Look.HAZE, Look.semi())


func _contract(r: Rect2) -> void:
	var c := g.c
	var left := who.until - c.w.day
	var some := [["Contract until", "%s %d" % [Day.date(who.until), Day.year(who.until)], Look.CHALK if left >= 200 else Look.LAMP], ["Wage a week", Money.text(who.wage, false), Look.CHALK], ["For every win", Money.text(who.bonus, false), Look.CHALK], ["He is worth", Money.text(Market.worth(who, c.w.day)), Look.CHALK],
		["He would ask for", Money.text(Market.wish(who, c.club, c.w), false) + " a week", Look.CHALK], ["Mood", load("res://scripts/ui/squad.gd").mood(who, c)[0], Look.CHALK if who.mood >= 48 else Look.LAMP], ["Release clause", Money.text(who.clause) if who.clause > 0 else "None", Look.LAMP if who.clause > 0 else Look.CHALK]]
	for k in some.size():
		var y := r.position.y + 24 + k * 29.5
		Look.put(front, some[k][0], r.position.x + 18, y, 12, Look.HAZE, Look.semi())
		Look.put(front, some[k][1], r.end.x - 18, y, 16, some[k][2], Look.head(), 2)
		if k:
			front.draw_line(Vector2(r.position.x + 14, y - 14.7), Vector2(r.end.x - 14, y - 14.7), Color(1, 1, 1, .10), 1)


## how he became what he is, and what is to be expected
func _curve(r: Rect2) -> void:
	var c := g.c
	var now := who.years(c.w.day)
	var a := PackedVector2Array()
	var b := PackedVector2Array()
	var v := who.rating
	var from := 17.0
	var to := 37.0
	var x := func(t: float) -> float: return r.position.x + (clampf(t, from, to) - from) / (to - from) * r.size.x
	# back in time: what he would have been
	var past := []
	var t := now
	while t > from:
		past.push_front([t, v])
		t -= .5
		v -= (World.rise(t, maxf(1.5, who.top + 1 - v)) * .5) if t < 28 else -World.fall(t, who.pos == 0) * .5
	past.push_front([maxf(t, from), v])
	v = who.rating
	var next := [[now, v]]
	t = now
	while t < to:
		v += c.gain(who) * 0 + World.rise(t, maxf(0, who.top - v)) * .5 * .95 - World.fall(t, who.pos == 0) * .5
		t += .5
		next.append([t, v])
	var low := 999.0
	var top := 0.0
	for q: Array in past + next:
		low = minf(low, q[1])
		top = maxf(top, q[1])
	low = maxf(low, top - 26)
	var y := func(z: float) -> float: return r.position.y + r.size.y - 12 - (clampf(z, low, 99) - low) / maxf(4, top - low) * (r.size.y - 18)
	front.draw_line(Vector2(r.position.x, r.end.y - 11), Vector2(r.end.x, r.end.y - 11), Color(Look.CHALK, .3), 1)
	for q: Array in past:
		a.append(Vector2(x.call(q[0]), y.call(q[1])))
	for q: Array in next:
		b.append(Vector2(x.call(q[0]), y.call(q[1])))
	if a.size() > 1:
		front.draw_polyline(a, Look.CHALK, 2.2, true)
	for k in range(0, b.size() - 1, 2):
		front.draw_line(b[k], b[k + 1], Color(Look.CHALK, .75), 1.8, true)
	front.draw_circle(b[0], 4.5, Color.WHITE, true, -1, true)
	front.draw_circle(b[0], 3.2, Skinned.main, true, -1, true)
	for s: float in [17, clampf(floorf(now), 19, 35), 37]:
		Look.put(front, str(int(s)), x.call(s), r.end.y - 4, 9.5, Look.HAZE, null, 0 if s == 17 else 2 if s == 37 else 1)
