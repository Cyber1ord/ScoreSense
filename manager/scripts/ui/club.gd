extends Page
## Buildings, sponsor, money and what the board wants.
const WHAT := ["stadium", "training", "medical", "school", "scouts"]
var buttons: Array[Tap] = []
var cog := Tap.new("Settings", "bare", 11.5)
var sure := -1


func _ready() -> void:
	for k in 5:
		var t := add(Tap.new("")) as Tap
		t.tapped.connect(func(): _build(k))
		buttons.append(t)
	add(cog)
	cog.sign_ = "cog"
	cog.tapped.connect(func(): g.sheet(SettingsSheet.new()))


func open(_what = null) -> void:
	sure = -1


func _build(k: int) -> void:
	var c := g.c
	var x: Dictionary = c.building(WHAT[k])
	if not x.is_empty():
		g.say("Ready on %s" % Day.date(x.until))
		return
	var cost := c.build_cost(WHAT[k])
	if cost[0] > c.club.cash:
		g.say("You need %s for that" % Money.text(cost[0]))
		return
	if sure != k:
		sure = k
		fresh()
		return
	sure = -1
	if c.build(WHAT[k]):
		g.say("The work begins. %s paid" % Money.text(cost[0]))
	g.fresh()


func fresh() -> void:
	var c := g.c
	for k in 5:
		var x: Dictionary = c.building(WHAT[k])
		var cost := c.build_cost(WHAT[k])
		var t := buttons[k]
		t.kind = "full" if sure == k else "line"
		t.off = cost[0] > c.club.cash and x.is_empty()
		t.visible = k == 0 or c.house[WHAT[k]] < 10
		t.text = "Until %s" % Day.brief(x.until).substr(4) if not x.is_empty() else "Yes, pay" if sure == k else "Add %s seats" % Money.dots(cost[2]) if k == 0 else "Level %d" % (c.house[WHAT[k]] + 1)
		t.at(484 - t.wide(), 73 + k * 46 + 7.5, t.wide(), 31)
		t.queue_redraw()
	cog.at(484 - cog.wide() + 10, 43, cog.wide(), 28)
	super()


func _draw() -> void:
	var c := g.c
	var w := wide()
	Look.put(self, "Buildings", 78, 57, 16, Look.CHALK, Look.head())
	for k in 5:
		var y := 73 + k * 46.0
		if k:
			draw_line(Vector2(78, y), Vector2(486, y), Look.THIN, 1)
		var name_: String = "Stadium" if k == 0 else Career.HOUSES[WHAT[k]][0]
		Look.put(self, name_, 78, y + 15, 13.5, Look.CHALK, Look.semi())
		Look.put(self, "%s seats" % Money.dots(c.club.seats) if k == 0 else "Level %d" % c.house[WHAT[k]], 78, y + 32, 12.5, Look.HAZE)
		Look.put(self, "More ticket money" if k == 0 else Career.HOUSES[WHAT[k]][1], 196, y + 15, 12.5, Look.CHALK, Look.semi())
		var cost := c.build_cost(WHAT[k])
		Look.put(self, "%s, %d weeks" % [Money.text(cost[0]), cost[1]] if k == 0 or c.house[WHAT[k]] < 10 else "Nothing better can be built", 196, y + 32, 11.5, Look.HAZE)
	var y0 := 73 + 5 * 46.0
	draw_line(Vector2(78, y0), Vector2(486, y0), Look.THIN, 1)
	Look.put(self, "Shirt sponsor until June %d" % c.sponsor.until, 78, y0 + 19, 12.5, Look.CHALK, Look.semi())
	Look.put(self, "%s a year and %s for every win" % [Money.text(c.sponsor.year), Money.text(c.sponsor.win, false)], 78, y0 + 37, 12.5, Look.HAZE)
	draw_line(Vector2(508, 38), Vector2(508, high()), Look.LINE, 1.5)
	_money(Rect2(523, 66, w - 523 - 14, 96))
	var x := 523.0
	Look.put(self, "Money this season", x, 57, 16, Look.CHALK, Look.head())
	Look.box(self, Rect2(x, 177, 9, 9), Look.FIT, 2)
	Look.put(self, "In", x + 14, 181.5, 11.5, Look.HAZE)
	Look.box(self, Rect2(x + 38, 177, 9, 9), Look.FLARE, 2)
	Look.put(self, "Out", x + 52, 181.5, 11.5, Look.HAZE)
	Look.put(self, "Pale is my estimate", x + 86, 181.5, 11.5, Look.HAZE)
	var b := c.season_books()
	var kinds := ["Tickets", "Television and prizes", "Sponsors", "Wages and bonuses", "Upkeep"]
	for k: String in ["Transfers", "Building"]:
		if b.has(k):
			kinds.append(k)
	var step := 19.0 if kinds.size() < 7 else 17.5
	var y := 201.0
	for k in kinds.size():
		if k:
			draw_line(Vector2(x, y - step * .5), Vector2(x + 206, y - step * .5), Look.THIN, 1)
		Look.put(self, kinds[k], x, y, 12.5)
		var v: float = b.get(kinds[k], 0.0)
		Look.put(self, Money.text(v), x + 206, y, 12.5, Look.CHALK if v >= 0 else Look.FLARE, Look.semi(), 2)
		y += step
	y += 6
	Look.put(self, "The board wants", x, y, 16, Look.CHALK, Look.head())
	y += 18
	for a: Dictionary in c.aims:
		var s := c.aim_state(a)
		draw_circle(Vector2(x + 4, y), 3.2, Look.FIT if s[2] else Look.LAMP, true, -1, true)
		Look.put(self, a.text, x + 14, y, 12.5, Look.CHALK, null, 0, 188)
		y += 16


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
			Look.box(self, Rect2(x + j * (step * .4 + 1), bottom - h, step * .4, h), Color(Look.FIT if j == 0 else Look.FLARE, 1.0 if m[k][2] else .42), 1.5)
		Look.put(self, Day.MONTHS[(from + k) % 12].left(3), x + step * .43, r.end.y - 5, 9.5, Look.HAZE, null, 1)
