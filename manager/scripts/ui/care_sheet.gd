class_name CareSheet extends Sheet
## Energy, the doctor and form: for the whole team or for one man. Paid with points or with the club's money.
static var money := false
var list := Rows.new()
var men: Array[Footballer] = []
var pay: Array[Tap] = []
var all := Tap.new("", "club")
var more := Tap.new("", "line")
var first: Footballer
const L := 214.0                                                             # where the list begins


func about(p: Footballer) -> CareSheet:
	first = p
	return self


func build() -> void:
	title = "Condition of the players"
	centre(816, 366)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	for k in 2:
		var t := add(Tap.new("", "line", 12)) as Tap
		t.pad = 11
		t.tapped.connect(func():
			money = k == 1
			_fresh())
		pay.append(t)
	pay[0].sign_ = "points"
	add(Tap.new("Points book", "bare", 11.5).at(box.position.x + 262, box.position.y + 8, 128, 32)).tapped.connect(func(): instead(PointsSheet.new()))
	add(all)
	all.tapped.connect(func(): _do("team", null, "Everybody has %d more energy" % int(Career.CARE.team[2])))
	add(list)
	list.lines = false
	list.high = 42
	list.at(box.position.x + L + 12, box.position.y + 64, box.size.x - L - 24, box.size.y - 76)
	list.draw_row = _row
	list.picked.connect(_press)
	_fresh()
	if first:
		list.show_row(maxi(0, men.find(first)))


func _fresh() -> void:
	var c := g.c
	men.assign(c.club.men)
	men.sort_custom(func(a: Footballer, b: Footballer) -> bool:
		var x := 0 if a.hurt > c.w.day else 1
		var y := 0 if b.hurt > c.w.day else 1
		if a == first or b == first:
			return a == first
		if x != y:
			return x > y
		var u := c.club.plan.xi.has(a)
		var v := c.club.plan.xi.has(b)
		return a.energy - (12 if u else 0) < b.energy - (12 if v else 0))
	pay[0].text = "%d points" % c.stars
	pay[1].text = Money.text(c.club.cash)
	var x := box.end.x - 86
	for k in [1, 0]:
		var t := pay[k]
		t.kind = "full" if money == (k == 1) else "line"
		x -= t.wide()
		t.at(x, box.position.y + 10, t.wide(), 28)
		t.queue_redraw()
		x -= 6
	all.text = _price("team")
	all.at(box.position.x + 18, box.position.y + 176, L - 34, 36)
	all.queue_redraw()
	list.fill(men.size(), true)
	list.queue_redraw()
	queue_redraw()


func _price(kind: String) -> String:
	var n := g.c.care_cost(kind, money)
	return Money.text(n) if money else "%d points" % n


func _do(kind: String, p: Footballer, word: String) -> void:
	var why := g.c.care(kind, p, money)
	g.say(why if why else word)
	if why == "" and p:
		g.c.desk = g.c.desk.filter(func(m): return not (m.kind == "tired" and m.man == p))
	_fresh()
	g.fresh()


## two places to press in every row: energy (or the doctor), and form
func _press(i: int) -> void:
	var p := men[i]
	var x := list.get_local_mouse_position().x
	var w := list.size.x - 8
	if x > w - 128 and x <= w - 66:
		_do("mood", p, "%s is happier" % p.last())
	elif x > w - 66:
		_do("form", p, "%s feels better" % p.last())
	elif x > w - 220 and x <= w - 128:
		if p.hurt > g.c.w.day:
			g.sheet(KitSheet.new().about(p))
			close()
		else:
			_do("man", p, "%s has %d energy now" % [p.last(), mini(100, roundi(p.energy + Career.PACK))])


func draw_inside() -> void:
	var c := g.c
	var x := box.position.x + 18
	var y := box.position.y
	var r := Rect2(x, y + 52, L - 34, 116)
	Look.fade(self, r, Look.hue(Color("#334553"), Color("#383b40")), Look.hue(Color("#1e2a34"), Color("#232528")), 7)
	Look.put(self, "The whole team", r.position.x + 13, r.position.y + 19, 14.5, Look.CHALK, Look.head())
	Look.put(self, "+%d energy" % int(Career.CARE.team[2]), r.position.x + 13, r.position.y + 45, 21, Look.LAMP, Look.head())
	var now := 0.0
	var then := 0.0
	var n := 0
	for p in c.club.plan.xi:
		if p:
			n += 1
			now += p.energy
			then += minf(100, p.energy + Career.CARE.team[2])
	now /= maxi(1, n)
	then /= maxi(1, n)
	Look.put(self, "Your eleven: %d, then %d" % [roundi(now), roundi(then)], r.position.x + 13, r.position.y + 71, 11.8, Look.CHALK)
	var b := Rect2(r.position.x + 13, r.position.y + 88, r.size.x - 26, 7)
	Look.pill(self, b, Color(Look.CHALK, .16))
	Look.pill(self, Rect2(b.position, Vector2(b.size.x * then / 100.0, 7)), Color(Look.LAMP, .75))
	Look.pill(self, Rect2(b.position, Vector2(b.size.x * now / 100.0, 7)), Look.level(now))
	Look.lines(self, "Again within a week costs more.", x, y + 228, L - 34, 11, Look.HAZE)
	var e := box.end.x - 20
	Look.put(self, "Energy", x + L + 160, y + 54, 11, Look.HAZE)
	Look.put(self, "Motivation", e - 96, y + 54, 11, Look.HAZE, null, 1)
	Look.put(self, "Energy, kits", e - 170, y + 54, 11, Look.HAZE, null, 1)
	Look.put(self, "Form", e - 33, y + 54, 11, Look.HAZE, null, 1)
	Look.put(self, "Your packs", x, y + 262, 14.5, Look.CHALK, Look.head())
	draw_texture_rect(Look.icon("pack"), Rect2(x, y + 276, 20, 20), false, Look.LAMP)
	Look.put(self, str(c.packs), x + 26, y + 286, 20, Look.CHALK, Look.head())
	Look.lines(self, "One gives one man %d. They are used before you pay." % int(Career.PACK), x, y + 312, L - 34, 11, Look.HAZE)


func _row(on: CanvasItem, i: int, q: Rect2) -> void:
	var c := g.c
	var p := men[i]
	var r := Rect2(q.position + Vector2(0, 2), q.size - Vector2(8, 4))
	var y := r.get_center().y
	var hurt := p.hurt > c.w.day
	Look.box(on, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .85), 6)
	Look.face(on, Rect2(r.position.x + 3, r.position.y + 1, r.size.y - 2, r.size.y - 2), p, Color(Look.tone(p.pos), .55), 5)
	Look.put(on, Look.called(p, 104, 12.4, Look.bold()), r.position.x + 47, y - 8, 12.4, Look.CHALK, Look.bold(), 0, 106)
	Look.put(on, "%s, %s" % [Footballer.POS[p.pos], "in the eleven" if c.club.plan.xi.has(p) else "on the bench" if c.club.plan.bench.has(p) else "not picked"], r.position.x + 47, y + 9, 10.6, Look.HAZE, null, 0, 108)
	var x := r.position.x + 162
	if hurt:
		Look.put(on, "Hurt, %d days" % (p.hurt - c.w.day), x, y, 11.8, Look.FLARE, Look.semi(), 0, 110)
	else:
		Look.bar(on, Rect2(x, y - 3.5, 74, 7), p.energy / 100.0, Look.level(p.energy))
		Look.put(on, str(roundi(p.energy)), x + 100, y, 14.5, Look.level(p.energy), Look.head(), 2)
	# energy or the doctor
	var o := Rect2(r.end.x - 122, r.position.y + 4, 54, r.size.y - 8)        # his mood
	Look.box(on, o, Color(Look.CHALK, .10), 5, Color(Look.CHALK, .38), 1.2)
	Look.put(on, str(roundi(p.mood)), o.get_center().x, o.get_center().y - 7, 13, Look.FIT if p.mood > 70 else Look.CHALK if p.mood > 45 else Look.FLARE, Look.head(), 1)
	Look.put(on, _price("mood").replace(" points", " pts"), o.get_center().x, o.get_center().y + 8, 9.8, Look.HAZE, null, 1)
	var a := Rect2(r.end.x - 216, r.position.y + 4, 88, r.size.y - 8)
	var kind := "man"
	var free := c.packs > 0
	Look.box(on, a, Color(Look.CHALK, .10), 5, Color(Look.CHALK, .38), 1.2)
	on.draw_texture_rect(Look.icon("heal" if hurt else "pack"), Rect2(a.position.x + 6, a.get_center().y - 7, 14, 14), false, Look.FLARE if hurt else Look.LAMP)
	Look.put(on, "Treat him" if hurt else "+%d" % int(Career.PACK), a.position.x + 24, a.get_center().y - 7, 11.4, Look.CHALK, Look.bold(), 0, 62)
	Look.put(on, "%d kit%s here" % [c.kits[0] + c.kits[1] + c.kits[2], "" if c.kits[0] + c.kits[1] + c.kits[2] == 1 else "s"] if hurt else "1 pack" if free else _price(kind), a.position.x + 24, a.get_center().y + 7, 9.8, Look.HAZE, null, 0, 62)
	# form
	var f := Rect2(r.end.x - 60, r.position.y + 4, 54, r.size.y - 8)
	Look.box(on, f, Color(Look.CHALK, .10), 5, Color(Look.CHALK, .38), 1.2)
	Look.form(on, Vector2(f.get_center().x, f.get_center().y - 7), p.form, 10)
	Look.put(on, _price("form").replace(" points", " pts"), f.get_center().x, f.get_center().y + 8, 9.8, Look.HAZE, null, 1)
