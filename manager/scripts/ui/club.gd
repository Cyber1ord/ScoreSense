extends Page
## The town of the club in 3D: touch a house to build. And a second side: money, sponsor, what the board wants.
const WHAT := ["stadium", "training", "medical", "school", "scouts"]
const SIGN := ["club", "training", "plus", "squad", "scout"]
const TABS := ["Town", "Money and board"]
var tab := 0
var tabs: Array[Tap] = []
var town := Town.new()
var front := Control.new()
var pay := Tap.new("", "go", 13)
var leave := Tap.new("Whole town", "dark", 11.5)
var sure := false
var made := []                                                               # what the town was built from


func veil() -> Array:
	return [.97, .97, .97]


func go_box() -> Rect2:
	return Rect2()


func _ready() -> void:
	add(town)
	town.chosen.connect(_choose)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)
	for k in 2:
		var t := add(Tap.new(TABS[k], "line", 12.4)) as Tap
		t.tapped.connect(func():
			tab = k
			fresh())
		tabs.append(t)
	add(pay)
	pay.tapped.connect(_build)
	add(leave)
	leave.tapped.connect(func(): _choose(""))


func open(what = null) -> void:
	tab = 0
	sure = false
	town.chosen_ = what if what is String else ""


func _choose(what: String) -> void:
	if what != town.chosen_:
		Beep.play("tap")
	town.chosen_ = what
	sure = false
	fresh()


func _name(what: String) -> String:
	return g.c.club.ground if what == "stadium" else Career.HOUSES[what][0]


func _build() -> void:
	var c := g.c
	var what := town.chosen_
	if what == "":
		return
	var x: Dictionary = c.building(what)
	if not x.is_empty():
		g.say("Ready on %s" % Day.date(x.until))
		return
	var cost := c.build_cost(what)
	if cost[0] > c.club.cash:
		g.say("You need %s for that" % Money.text(cost[0]))
		return
	if not sure:
		sure = true
		fresh()
		return
	sure = false
	if c.build(what):
		g.say("The work begins. %s paid" % Money.text(cost[0]))
	g.fresh()


func _full(what: String) -> bool:
	return what != "stadium" and g.c.house[what] >= 10


func fresh() -> void:
	var c := g.c
	var x := 14.0
	for k in 2:
		tabs[k].at(x, 46, tabs[k].wide(), 28)
		tabs[k].kind = "full" if tab == k else "dark"
		tabs[k].queue_redraw()
		x += tabs[k].wide() + 6
	town.visible = tab == 0
	town.position = Vector2(-60, 38)
	town.size = Vector2(wide() + 120, high() - 38)
	var from := [c.club.i, c.club.seats, c.house.duplicate(), c.works.map(func(q): return q.what)]
	if from != made:
		made = from
		town.of(c)
		town.light(g.opt.get("hour", "").to_int() if g.opt.has("hour") else Time.get_time_dict_from_system().hour)
	var what := town.chosen_
	var open_ := tab == 0 and what != ""
	leave.visible = open_
	leave.at(tabs[1].position.x + tabs[1].size.x + 6, 46, leave.wide(), 28)
	pay.visible = open_ and not _full(what)
	if pay.visible:
		var work: Dictionary = c.building(what)
		var cost := c.build_cost(what)
		pay.kind = "line" if not work.is_empty() else "go"
		pay.off = work.is_empty() and cost[0] > c.club.cash
		pay.text = "Ready on %s" % Day.brief(work.until).substr(4) if not work.is_empty() else "Yes, pay %s" % Money.brief(cost[0]) if sure else "Build for %s" % Money.brief(cost[0])
		var b := _card()
		pay.at(b.position.x + 14, b.end.y - 50, b.size.x - 28, 38)
		pay.queue_redraw()
	front.size = size
	front.queue_redraw()
	super()


func _process(_dt: float) -> void:
	if tab == 0 and is_visible_in_tree():
		front.queue_redraw()                                                 # the signs go with the houses


func _draw() -> void:
	Look.ground(self, Rect2(-60, 38, wide() + 160, high()))


func _card() -> Rect2:
	return Rect2(wide() - 268, 84, 254, high() - 98)


func _front() -> void:
	if tab == 1:
		_books()
		return
	var c := g.c
	var some := WHAT.duplicate()
	for what: String in some:
		if town.chosen_ == what:
			continue
		var p := town.sign_at(what) + town.position
		var name_ := _name(what)
		var n := Look.width(name_, 11.6, Look.semi()) + 34 + Look.width(str(c.house.get(what, Money.dots(c.club.seats))), 12.6, Look.head())
		var work: bool = not c.building(what).is_empty()
		var r := Rect2(p.x - n * .5, p.y - 13, n, 25)
		if town.chosen_ != "" and (r.end.x > _card().position.x or r.position.x < 6):
			continue
		if r.position.y < 40 or r.position.x < 2 or r.end.x > wide() - 2:
			continue
		Look.box(front, r, Color(Look.NIGHT, .86), 5, Color(Look.LAMP, .9) if work else Color(1, 1, 1, .22), 1.1)
		front.draw_colored_polygon(PackedVector2Array([Vector2(p.x - 5, r.end.y), Vector2(p.x + 5, r.end.y), Vector2(p.x, r.end.y + 6)]), Color(Look.NIGHT, .86))
		var num := Money.dots(c.club.seats) if what == "stadium" else str(c.house[what])
		Look.put(front, name_, r.position.x + 10, r.get_center().y, 11.6, Look.CHALK, Look.semi())
		Look.put(front, num, r.end.x - 11, r.get_center().y, 12.6, Look.LAMP, Look.head(), 2)
	if town.chosen_ == "":
		var all := 0
		for k: String in c.house:
			all += c.house[k]
		var r := Rect2(14, high() - 40, 0, 27)
		var words := "Touch a house to build. Move your finger to look around"
		r.size.x = Look.width(words, 11.6) + 24
		Look.box(front, r, Color(Look.NIGHT, .72), 5)
		Look.put(front, words, r.position.x + 12, r.get_center().y, 11.6)
		return
	_about(town.chosen_)


func _about(what: String) -> void:
	var c := g.c
	var b := _card()
	Look.box(front, b, Color(Look.NIGHT, .90), 8, Color(1, 1, 1, .16), 1.1)
	var x := b.position.x + 14
	var y := b.position.y + 24
	front.draw_texture_rect(Look.icon(SIGN[WHAT.find(what)]), Rect2(x, y - 11, 22, 22), false, Look.LAMP)
	var n := 17.0
	while Look.width(_name(what), n, Look.head()) > b.size.x - 62:
		n -= .5
	Look.put(front, _name(what), x + 32, y, n, Look.CHALK, Look.head())
	y += 34
	var cost := c.build_cost(what)
	if what == "stadium":
		Look.put(front, "%s seats" % Money.dots(c.club.seats), x, y, 15, Look.CHALK, Look.semi())
		y += 24
		Look.lines(front, "About %s come to a home match." % Money.dots(int(minf(c.club.fans, c.club.seats))), x, y, b.size.x - 28, 12, Look.HAZE)
		y += 42
		Look.put(front, "The next stand", x, y, 12.2, Look.LAMP, Look.semi())
		y += 20
		Look.put(front, "%s more seats" % Money.dots(cost[2]), x, y, 13.6, Look.CHALK, Look.semi())
	else:
		var level: int = c.house[what]
		Look.put(front, "Level %d" % level, x, y, 15, Look.CHALK, Look.semi())
		Look.put(front, "of 10", b.end.x - 14, y, 12, Look.HAZE, null, 2)
		y += 15
		for j in 10:
			Look.box(front, Rect2(x + j * (b.size.x - 28) / 10.0, y, (b.size.x - 28) / 10.0 - 3, 6), Look.FIT if j < level else Color(Look.CHALK, .16), 1.5)
		y += 28
		Look.put(front, "Nothing better can be built" if level >= 10 else "With level %d" % (level + 1), x, y, 12.2, Look.LAMP, Look.semi())
		y += 20
		if level < 10:
			Look.lines(front, Career.HOUSES[what][1], x, y, b.size.x - 28, 13, Look.CHALK)
	if not _full(what):
		var work: Dictionary = c.building(what)
		Look.put(front, "The work goes on" if not work.is_empty() else "It takes %d weeks" % cost[1] if cost[0] <= c.club.cash else "The club has %s" % Money.text(c.club.cash), x, b.end.y - 66, 12, Look.HAZE)


func _books() -> void:
	var c := g.c
	var w := wide()
	var h := high()
	var half := (w - 42) * .56
	var a := Rect2(14, 84, half, h - 98)
	var d := Rect2(a.end.x + 14, 84, w - half - 42, h - 98)
	for r: Rect2 in [a, d]:
		Look.box(front, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 8)
	var x := a.position.x + 16
	Look.put(front, "Money this season", x, 104, 16.5, Look.CHALK, Look.head())
	Look.box(front, Rect2(a.end.x - 172, 99, 9, 9), Look.FIT, 2)
	Look.put(front, "In", a.end.x - 159, 103.5, 11, Look.HAZE)
	Look.box(front, Rect2(a.end.x - 139, 99, 9, 9), Look.FLARE, 2)
	Look.put(front, "Out", a.end.x - 126, 103.5, 11, Look.HAZE)
	Look.put(front, "Pale: expected", a.end.x - 14, 103.5, 11, Look.HAZE, null, 2)
	var b0 := c.season_books()
	var kinds := ["Tickets", "Television and prizes", "Sponsors", "Wages and bonuses", "Upkeep"]
	for k: String in ["Transfers", "Building"]:
		if b0.has(k):
			kinds.append(k)
	var rows := ceili(kinds.size() / 2.0)
	var y := a.end.y - rows * 21 - 6
	_money(Rect2(x, 120, a.size.x - 32, y - 128))
	for k in kinds.size():                                                   # two beside each other
		@warning_ignore("integer_division")
		var r := Rect2(x + k % 2 * (a.size.x - 16) * .5, y + k / 2 * 21, (a.size.x - 32) * .5 - 14, 18)
		var v: float = b0.get(kinds[k], 0.0)
		Look.put(front, kinds[k], r.position.x, r.get_center().y, 11.6, Look.HAZE)
		Look.put(front, Money.brief(v), r.end.x, r.get_center().y, 12.8, Look.CHALK if v >= 0 else Look.FLARE, Look.semi(), 2)
	x = d.position.x + 16
	y = 104
	Look.put(front, "The board wants", x, y, 16.5, Look.CHALK, Look.head())
	y += 25
	for q: Dictionary in c.aims:
		var s := c.aim_state(q)
		front.draw_circle(Vector2(x + 5, y), 4.4, Look.FIT if s[2] else Look.LAMP, true, -1, true)
		y = maxf(y + 22, Look.lines(front, q.text, x + 18, y, d.size.x - 46, 12.6) + 10)
	y += 14
	Look.put(front, "Shirt sponsor", x, y, 16.5, Look.CHALK, Look.head())
	y += 25
	Look.put(front, "Until June %d" % c.sponsor.until, x, y, 12.6, Look.CHALK, Look.semi())
	y += 20
	Look.lines(front, "%s a year, %s for every win" % [Money.text(c.sponsor.year), Money.text(c.sponsor.win, false)], x, y, d.size.x - 32, 12.2, Look.HAZE)
	if c.owes() > 0 or c.gets() > 0:
		y += 27
		Look.put(front, "Later, for transfers", x, y, 12.2, Look.HAZE)
		Look.parts(front, [["Pay " + Money.brief(c.owes()), Look.FLARE if c.owes() > 0 else Look.HAZE, Look.semi()], ["   Get " + Money.brief(c.gets()), Look.FIT if c.gets() > 0 else Look.HAZE, Look.semi()]], x, y + 18, 12.6)


func _money(r: Rect2) -> void:
	var c := g.c
	var l := c.league()
	var p := Day.parts(c.w.day)
	var from := l.start[0] - 1
	var year := p[0] if p[1] - 1 >= from else p[0] - 1
	if from >= 6 and p[1] == 7:                                              # the new season's books begin in July
		year = p[0]
	var m := []
	var most := 1.0
	for k in 12:
		var x := c.month(year * 12 + from + k)
		m.append(x)
		most = maxf(most, maxf(x[0], x[1]))
	var step := r.size.x / 12.0
	for k in 12:
		var x := r.position.x + k * step
		var bottom := r.end.y - 14
		var high_ := r.size.y - 14
		for j in 2:
			var h: float = maxf(1.5, m[k][j] / most * high_)
			Look.box(front, Rect2(x + j * (step * .4 + 1), bottom - h, step * .4, h), Color(Look.FIT if j == 0 else Look.FLARE, 1.0 if m[k][2] else .42), 1.5)
		Look.put(front, Day.MONTHS[(from + k) % 12].left(3), x + step * .43, r.end.y - 5, 9.5, Look.HAZE, null, 1)
