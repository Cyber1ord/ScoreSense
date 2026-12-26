extends Page
## Buildings, sponsor, money and what the board wants.
const WHAT := ["stadium", "training", "medical", "school", "scouts"]
var buttons: Array[Tap] = []
var cog := Tap.new("Settings", "dark", 11.5)
var stand := Ground.new()
var front := Control.new()
const SIGN := ["", "training", "plus", "squad", "scout"]
var sure := -1


func veil() -> Array:
	return [.97, .97, .97]


## where the card of a building lies
func _box(k: int) -> Rect2:
	var h := high()
	if k == 0:
		return Rect2(76, 48, 412, 104)
	@warning_ignore("integer_division")
	return Rect2(76 + (k - 1) % 2 * 208, 160 + (k - 1) / 2 * ((h - 168) * .5), 204, (h - 168) * .5 - 8)


func _ready() -> void:
	stand.radius = 8
	stand.at_ = Vector2(.42, .40)
	stand.near = 1.25
	add(stand)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)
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
		t.size_ = 11.4
		t.pad = 9
		t.text = "Ready on %s" % Day.brief(x.until).substr(4) if not x.is_empty() else "Yes, pay %s" % Money.brief(cost[0]) if sure == k else "Add %s seats, %s" % [Money.dots(cost[2]), Money.brief(cost[0])] if k == 0 else "Level %d, %s" % [c.house[WHAT[k]] + 1, Money.brief(cost[0])]
		var b := _box(k)
		t.at(b.end.x - t.wide() - 9, b.end.y - 36, t.wide(), 27)
		t.queue_redraw()
	stand.position = _box(0).position
	stand.size = _box(0).size
	cog.at(_box(0).end.x - cog.wide() - 8, _box(0).position.y + 8, cog.wide(), 26)
	front.size = size
	front.queue_redraw()
	super()


func _draw() -> void:
	Look.ground(self, Rect2(-60, 38, wide() + 160, high()))
	for k in range(1, 5):
		Look.box(self, _box(k), Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 7)


func _front() -> void:
	var c := g.c
	var w := wide()
	# the stadium, with a picture of it
	var b := _box(0)
	Look.fade(front, Rect2(b.position.x, b.position.y + 20, b.size.x, b.size.y - 20), Color(Look.NIGHT, 0), Color(Look.NIGHT, .92), 7, false, 12)
	Look.put(front, c.club.ground, b.position.x + 12, b.end.y - 34, 19, Look.CHALK, Look.head(), 0, 220)
	Look.put(front, "%s seats" % Money.dots(c.club.seats), b.position.x + 12, b.end.y - 14, 12.2, Look.CHALK)
	# the houses around it
	for k in range(1, 5):
		b = _box(k)
		var level: int = c.house[WHAT[k]]
		front.draw_texture_rect(Look.icon(SIGN[k]), Rect2(b.position.x + 10, b.position.y + 9, 20, 20), false, Look.CHALK)
		Look.put(front, Career.HOUSES[WHAT[k]][0], b.position.x + 38, b.position.y + 19, 13.6, Look.CHALK, Look.bold())
		Look.put(front, str(level), b.end.x - 11, b.position.y + 19, 18, Look.CHALK, Look.head(), 2)
		for j in 10:                                                         # ten steps
			Look.box(front, Rect2(b.position.x + 11 + j * (b.size.x - 22) / 10.0, b.position.y + 35, (b.size.x - 22) / 10.0 - 3, 5), Look.FIT if j < level else Color(Look.CHALK, .16), 1.5)
		Look.lines(front, Career.HOUSES[WHAT[k]][1], b.position.x + 11, b.position.y + 54, b.size.x - 20, 11, Look.HAZE, null, 1.2)
		if level >= 10:
			Look.put(front, "Nothing better can be built", b.position.x + 11, b.end.y - 14, 10.8, Look.HAZE)
	var x := 508.0
	_money(Rect2(x, 70, w - x - 14, 84))
	Look.put(front, "Money this season", x, 58, 16.5, Look.CHALK, Look.head())
	Look.box(front, Rect2(w - 176, 53, 9, 9), Look.FIT, 2)
	Look.put(front, "In", w - 163, 57.5, 11, Look.HAZE)
	Look.box(front, Rect2(w - 143, 53, 9, 9), Look.FLARE, 2)
	Look.put(front, "Out", w - 130, 57.5, 11, Look.HAZE)
	Look.put(front, "Pale: expected", w - 14, 57.5, 11, Look.HAZE, null, 2)
	var b0 := c.season_books()
	var kinds := ["Tickets", "Television and prizes", "Sponsors", "Wages and bonuses", "Upkeep"]
	for k: String in ["Transfers", "Building"]:
		if b0.has(k):
			kinds.append(k)
	var y := 170.0
	for k in kinds.size():                                                   # two beside each other
		@warning_ignore("integer_division")
		var r := Rect2(x + k % 2 * 172, y + k / 2 * 21, 156, 18)
		var v: float = b0.get(kinds[k], 0.0)
		Look.put(front, "TV and prizes" if k == 1 else kinds[k], r.position.x, r.get_center().y, 11.2, Look.HAZE, null, 0, 104)
		Look.put(front, Money.brief(v), r.end.x, r.get_center().y, 12.4, Look.CHALK if v >= 0 else Look.FLARE, Look.semi(), 2)
	y += ceili(kinds.size() / 2.0) * 21 + 14
	Look.put(front, "The board wants", x, y, 16.5, Look.CHALK, Look.head())
	y += 21
	for a: Dictionary in c.aims:
		var s := c.aim_state(a)
		front.draw_circle(Vector2(x + 5, y), 4.4, Look.FIT if s[2] else Look.LAMP, true, -1, true)
		Look.put(front, a.text, x + 17, y, 12.2, Look.CHALK, null, 0, 200)
		y += 18
	y += 8
	Look.put(front, "Shirt sponsor until June %d" % c.sponsor.until, x, y, 12.2, Look.CHALK, Look.semi(), 0, 210)
	Look.lines(front, "%s a year, %s for every win" % [Money.text(c.sponsor.year), Money.text(c.sponsor.win, false)], x, y + 16, 205, 11, Look.HAZE)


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
