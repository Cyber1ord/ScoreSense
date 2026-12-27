extends Page
## Who could make the team better? Scouts go and look, or he leafs through all players himself.
const PLACES := [["All positions", []], ["Keepers", [0]], ["Defenders", [1, 2, 3]], ["Midfielders", [4, 5, 6]], ["Forwards", [7, 8, 9]],
	["Right backs", [1]], ["Centre backs", [2]], ["Left backs", [3]], ["Holding midfield", [4]], ["Midfield", [5]], ["Attacking midfield", [6]], ["Right wings", [7]], ["Left wings", [8]], ["Strikers", [9]]]
const AGES := [["Any age", 99], ["Up to 18", 18], ["Up to 21", 21], ["Up to 24", 24], ["Up to 27", 27], ["Up to 30", 30]]
const PRICES := [["Any price", 1e12], ["What I can pay", -1.0], ["No fee", 0.0], ["Up to €1m", 1e6], ["Up to €5m", 5e6], ["Up to €15m", 15e6], ["Up to €30m", 30e6], ["Up to €60m", 60e6], ["Up to €100m", 100e6]]
const ORDER := ["Best first", "Most promising first", "Youngest first", "Cheapest first", "Best in form first", "Most goals first"]
const LEFT := Rect2(76, 48, 198, 0)
var tab := 0                                                                 # 0 the scouts, 1 all players, 2 men without a club
var turn := 0                                                                # which scout
var place := 0
var age := 0
var price := 1
var least := 0
var letters := ""
var by := 0
var willing := true                                                          # only men who would come
var tabs: Array[Tap] = []
var folder := Tap.new("Star scout", "blue", 11.5)                             # he looks for men with special skills
var chips: Array[Tap] = []                                                   # the four answers in the panel
var pick: Array[Tap] = []                                                    # scout 1, 2, 3
var send := Tap.new("Send him", "go")
var would := Tap.new("", "line", 11)
var sort := Tap.new("", "bare", 11.5)
var look_for := Tap.new("", "dark")
var list := Rows.new()
var found := []                                                              # [man, price, could reach]
var gaps := []                                                               # nothing found yet: where a new man would help most
var who: Footballer
var day := -1


func _ready() -> void:
	for t: String in ["Scouts", "All players", "Free players"]:
		var k := tabs.size()
		var x := add(Tap.new(t, "line", 11.8)) as Tap
		x.tapped.connect(func(): show_tab(k))
		tabs.append(x)
	add(folder)
	folder.pad = 10
	folder.tapped.connect(_star)
	for k in 4:
		var t := add(Tap.new("", "line", 11)) as Tap
		t.pad = 9
		t.tapped.connect(func(): _ask(k))
		chips.append(t)
	for k in 3:
		var t := add(Tap.new(str(k + 1), "line", 11)) as Tap
		t.pad = 7
		t.tapped.connect(func():
			turn = k
			who = null
			search())
		pick.append(t)
	add(send)
	send.tapped.connect(_send)
	add(would)
	would.tapped.connect(func(): willing = not willing; search())
	add(sort)
	sort.tapped.connect(func(): g.sheet(ChoiceSheet.new().about("In which order?", ORDER, by, func(k): by = k; search(), 2)))
	add(look_for)
	look_for.sign_ = "search"
	look_for.tapped.connect(func(): g.sheet(FindSheet.new().about(self)))
	add(list)
	list.lines = false
	list.high = 64
	list.draw_row = _row
	list.picked.connect(func(i):
		if not gaps.is_empty():
			scout().task.plays = gaps[i][0]
			search()
		elif found[i][0] == who:
			bid()
		else:
			choose(found[i][0]))


func _star() -> void:
	var s: Dictionary = g.c.star
	if s.until > g.c.w.day:
		g.say("The star scout is back tomorrow")
	elif not s.found.is_empty() and not s.seen:
		g.go("folder")
	else:
		var ways := ["Send him for %d points" % Career.STAR_COST]
		if not s.found.is_empty():
			ways.append("The last folder")
		g.sheet(ChoiceSheet.new().about("The star scout finds up to eight men with special skills whom you could buy. One day.", ways, -1, func(k):
			if k == 1:
				g.go("folder")
				return
			var no: String = g.c.send_star()
			g.say(no if no else "He is on his way. The folder is here tomorrow")
			g.fresh()))


func veil() -> Array:
	return [.97, .97, .97]


func show_tab(k: int) -> void:
	tab = k
	letters = ""
	who = null
	search()


func scout() -> Dictionary:
	turn = clampi(turn, 0, g.c.scouts.size() - 1)
	return g.c.scouts[turn]


func _levels() -> Array:
	var l := int(g.c.club.level / 5.0) * 5
	return [0, l - 15, l - 10, l - 5, l, l + 5, l + 10].filter(func(x): return x < 95)


func open(what = null) -> void:
	if what is String and what in ["free", "all"]:
		var to: String = what
		what = null
		who = null
		day = g.c.w.day
		show_tab(2 if to == "free" else 1)
		return
	if day < 0:
		least = int(g.c.club.level / 5.0) * 5 - 5
	if what is Footballer:
		if what.club != g.c.club.i:
			who = what
			var mine := g.c.scouts.filter(func(s): return s.found.has(what))
			tab = 1 if mine.is_empty() else 0
			if not mine.is_empty():
				turn = g.c.scouts.find(mine[0])
	elif g.c.scouts.any(func(s): return not s.seen):
		tab = 0
		turn = g.c.scouts.find(g.c.scouts.filter(func(s): return not s.seen)[0])
	search()


## one of the four answers: who is wanted
func _ask(k: int) -> void:
	if tab == 0:
		var t: Dictionary = scout().task
		if scout().until > g.c.w.day:
			g.say("%s is on the road" % scout().name)
			return
		match k:
			0: g.sheet(ChoiceSheet.new().about("Who is missing?", Footballer.PLACE, t.plays, func(i): t.plays = i; fresh()))
			1: g.sheet(ChoiceSheet.new().about("How old?", Career.LOOK_AGES.map(func(x): return x[0]), t.age, func(i): t.age = i; fresh()))
			2: g.sheet(ChoiceSheet.new().about("How much?", Career.LOOK_PRICES.map(func(x): return x[0]), t.price, func(i): t.price = i; fresh()))
			3:
				var lands := _lands()
				g.sheet(ChoiceSheet.new().about("Where shall he look?", lands.map(func(x): return x if x else "Everywhere"), lands.find(t.land), func(i): t.land = lands[i]; fresh(), 4))
		return
	if tab == 2 and k >= 2:
		g.say("They cost no fee, only wages" if k == 2 else "Everybody without a club is shown")
		return
	match k:
		0: g.sheet(ChoiceSheet.new().about("Which position?", PLACES.map(func(x): return x[0]), place, func(i): place = i; search(), 4))
		1: g.sheet(ChoiceSheet.new().about("How old?", AGES.map(func(x): return x[0]), age, func(i): age = i; search()))
		2: g.sheet(ChoiceSheet.new().about("How much?", PRICES.map(func(x): return x[0]), price, func(i): price = i; search()))
		3: g.sheet(ChoiceSheet.new().about("How good?", _levels().map(func(x): return "Any rating" if x == 0 else "Rating %d+" % x), maxi(0, _levels().find(least)), func(i): least = _levels()[i]; search()))


func _lands() -> Array:
	var out := [""]
	for l in g.c.w.leagues:
		if l.level < 9 and not out.has(l.land):
			out.append(l.land)
	return out


func _send() -> void:
	var s := scout()
	if g.c.send_scout(turn):
		g.say("%s packs his bag" % s.name)
		who = null
		search()
		g.fresh()
	elif s.until > g.c.w.day:
		g.say("%s is on the road" % s.name)
	else:
		g.say("There is no money for it")


func search() -> void:
	day = g.c.w.day
	var c := g.c
	var w := c.w
	found.clear()
	gaps.clear()
	if tab == 0:
		var s := scout()
		s.seen = true
		for p: Footballer in s.found:
			if p.club != c.club.i:
				found.append([p, Market.ask(p, w) if p.club >= 0 else 0.0, c.could_reach(p)])
		if found.is_empty() and s.until <= day:
			gaps = c.gaps()
			gaps = gaps.slice(0, clampi(gaps.filter(func(x): return x[3] > .5).size(), 3, 4))
	else:
		_all()
	list.tail = 40
	list.fill(maxi(found.size(), gaps.size()))
	if who == null or not found.any(func(x): return x[0] == who) and tab == 0:
		who = found[0][0] if not found.is_empty() else null
	list.chosen = -1
	for k in found.size():
		if found[k][0] == who:
			list.chosen = k
	for k in gaps.size():
		if gaps[k][0] == scout().task.plays:
			list.chosen = k
	if list.chosen > 0:
		list.show_row(list.chosen)
	fresh()
	g.fresh_arc()


func _all() -> void:
	var c := g.c
	var w := c.w
	var places: Array = PLACES[place][1]
	var limit: float = PRICES[price][1]
	if limit < 0:
		limit = c.club.cash
	var oldest: int = AGES[age][1]
	var born := day - (oldest + 1) * 365.25
	var words := letters.to_lower()
	var some := []
	for p in w.men:
		if p.club == c.club.i or p.club < -1 or tab == 2 and p.club != -1:
			continue
		if words != "":
			if not Look.plain(p.name).contains(words):
				continue
		else:
			if tab == 1 and p.rating < least or (oldest < 99 and p.born < born) or (limit == 0.0 and p.club >= 0):
				continue
			if not places.is_empty() and not places.has(p.pos):
				continue
		some.append(p)
	some.sort_custom(func(a, b): return a.rating > b.rating)
	for p: Footballer in some:
		var x := Market.ask(p, w) if p.club >= 0 else 0.0
		if words == "" and (x > limit or willing and Market.he_says(p, c.club, Market.wish(p, c.club, w) * 1.05, 3, 0, w) < -.15):
			continue
		found.append([p, x, c.could_reach(p)])
		if found.size() >= 300:
			break
	match by:
		1: found.sort_custom(func(a, b): return a[2].x + a[2].y > b[2].x + b[2].y)
		2: found.sort_custom(func(a, b): return a[0].born > b[0].born)
		3: found.sort_custom(func(a, b): return a[1] < b[1])
		4: found.sort_custom(func(a, b): return a[0].form > b[0].form)
		5: found.sort_custom(func(a, b): return a[0].goals > b[0].goals)


func choose(p: Footballer) -> void:
	who = p
	list.chosen = -1
	for k in found.size():
		if found[k][0] == p:
			list.chosen = k
	list.queue_redraw()
	g.fresh_arc()


func bid() -> void:
	if who:
		g.go("bid", who)


func fresh() -> void:
	if day != g.c.w.day:
		search()
		return
	var h := high()
	var w := wide()
	var c := g.c
	var x := w - 14
	for k in [2, 1, 0]:
		var t := tabs[k]
		x -= t.wide()
		t.at(x, 48, t.wide(), 27)
		t.kind = "full" if k == tab else "line"
		t.queue_redraw()
		x -= 7
	folder.at(x - folder.wide(), 48, folder.wide(), 27)
	folder.kind = "go" if not c.star.seen else "blue"
	folder.queue_redraw()
	var r := LEFT.position.x + LEFT.size.x - 12
	var says: Array
	if tab == 0:
		var t: Dictionary = scout().task
		says = [Footballer.PLACE[t.plays], Career.LOOK_AGES[t.age][0], Career.LOOK_PRICES[t.price][0], t.land if t.land else "Everywhere"]
	else:
		says = [PLACES[place][0], AGES[age][0], "No fee" if tab == 2 else PRICES[price][0], "Any rating" if least == 0 or tab == 2 else "Rating %d+" % least]
	var out: bool = tab == 0 and scout().until > c.w.day
	for k in 4:
		var t := chips[k]
		t.text = says[k]
		t.off = out
		t.at(r - t.wide(), 113 + k * 33, t.wide(), 24)
		t.queue_redraw()
	for k in 3:
		pick[k].visible = tab == 0 and c.scouts.size() > 1 and k < c.scouts.size()
		pick[k].kind = "full" if k == turn else "line"
		pick[k].at(r - (c.scouts.size() - k) * 27 + 3, 58, 24, 23)
		pick[k].queue_redraw()
	send.visible = tab == 0
	send.text = "On the road" if out else "Send him"
	send.off = out
	send.at(LEFT.position.x + 12, 306, LEFT.size.x - 24, 30)
	send.queue_redraw()
	would.visible = tab >= 1
	would.text = "Only who would come" if willing else "Everybody"
	would.kind = "full" if willing else "line"
	would.at(LEFT.position.x + 12, 256, LEFT.size.x - 24, 28)
	look_for.visible = tab >= 1
	look_for.text = "Search: %s" % letters if letters else "Search for a name"
	look_for.size_ = 11.5
	look_for.at(LEFT.position.x + 12, 292, LEFT.size.x - 24, 30)
	look_for.queue_redraw()
	sort.visible = tab >= 1
	sort.text = ORDER[by]
	sort.at(284, 48, sort.wide(), 27)
	var y := 82.0 if gaps.is_empty() else 100.0
	list.at(288, y, w - 288, h - y)
	super()


func arc() -> Array:
	return ["Bid", "for %s" % who.last()] if who else g.day_button()


func arc_tapped() -> void:
	if who:
		bid()
	else:
		g.day_tapped()


func _draw() -> void:
	var c := g.c
	var h := high()
	Look.ground(self, Rect2(-60, 38, wide() + 160, high()))
	var l := LEFT
	l.size.y = h - 60
	Look.box(self, l, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .80), 6)
	var x := l.position.x + 12
	var r := l.end.x - 12
	Look.put(self, ["Send a scout", "All players", "Free players"][tab], x, 69, 17.5, Look.CHALK, Look.head())
	Look.put(self, "Tell him who you need" if tab == 0 else ("%s without a club" if tab == 2 else "%s found") % ("300 or more" if found.size() >= 300 else str(found.size())), x, 90, 11, Look.HAZE)
	for k in 4:
		var y := 125.0 + k * 33
		draw_line(Vector2(x, y - 16.5), Vector2(r, y - 16.5), Look.LINE, 1)
		Look.put(self, ["Plays", "Age", "Price", "Where" if tab == 0 else "Rating"][k], x, y, 12, Look.HAZE)
	draw_line(Vector2(x, 241), Vector2(r, 241), Look.LINE, 1)
	if tab == 0:
		var s := scout()
		draw_circle(Vector2(x + 21, 273), 21, Look.hue(Color("#405260"), Color("#42454a")), true, -1, true)
		draw_texture_rect(Look.icon("scout"), Rect2(x + 8.5, 260.5, 25, 25), false, Look.CHALK)
		Look.put(self, s.name, x + 52, 265, 12.6, Look.CHALK, Look.bold(), 0, r - x - 52)
		if s.until > c.w.day:
			Look.put(self, "Back on %s" % Day.WEEK[Day.week(s.until)], x + 52, 281, 11, Look.LAMP)
		else:
			Look.put(self, "Back in %d days, %s" % [c.scout_days(s.task.land), Money.text(c.scout_cost(s.task.land), false)], x + 52, 281, 11, Look.HAZE, null, 0, r - x - 50)
		var out: bool = s.until > c.w.day
		var t := "He is looking around%s" % (" in %s" % s.task.land if s.task.land else "") if out else "What he found: %s" % Career.many(s.task.plays, found.size()) if not found.is_empty() else "Gaps in your team"
		Look.put(self, t, 291, 62, 17.5, Look.CHALK, Look.head(), 0, folder.position.x - 300)
		if out:
			_road(s)
		elif found.is_empty():
			Look.put(self, "Choose one of these, then send your scout", 291, 86, 12, Look.HAZE)
	elif found.is_empty():
		Look.put(self, "Nobody. Choose something wider.", 291, 100, 12.5, Look.HAZE)


## the days until the scout is back
func _road(s: Dictionary) -> void:
	var c := g.c
	var n: int = s.until - c.w.day + 1
	var w := minf(76, (wide() - 14 - 291 - (n - 1) * 8.0) / n)
	for k in n:
		var b := Rect2(291 + k * (w + 8), 90, w, 74)
		var last := k == n - 1
		Look.box(self, b, Look.CHALK if last else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6)
		var ink := Look.INK if last else Look.CHALK
		Look.put(self, Day.WEEK[Day.week(c.w.day + k)].left(3), b.get_center().x, b.position.y + 15, 11.5, Color(ink, .7), null, 1)
		if last:
			draw_texture_rect(Look.icon("scout"), Rect2(b.get_center().x - 12, b.position.y + 25, 24, 24), false, ink)
		else:
			Look.put(self, Day.date(c.w.day + k).get_slice(" ", 0), b.get_center().x, b.position.y + 37, 21, ink, Look.head(), 1)
		Look.put(self, "Back" if last else "Today" if k == 0 else "", b.get_center().x, b.position.y + 61, 11, ink if last else Look.HAZE, Look.semi() if last else null, 1)
	Look.lines(self, "He writes to your desk as soon as he is back. Until then you can go on with your work.", 291, 190, 320, 12.5, Look.HAZE)


## one of my own men, and what the best clubs have in his place
func _gap(on: Rows, i: int, b: Rect2) -> void:
	var c := g.c
	var q: Array = gaps[i]
	var p: Footballer = q[1]
	var mine := p.at(q[0])
	Look.rate(on, Rect2(b.position, Vector2(44, 58)), mine, q[0], 1, 6, 9)
	var ink := Color("#221800") if q[0] == 0 else Color.WHITE
	Look.put(on, str(roundi(mine)), b.position.x + 22, b.position.y + 24, 22, ink, Look.head(), 1)
	Look.put(on, Footballer.POS[q[0]], b.position.x + 22, b.position.y + 43, 10, ink, Look.semi(), 1)
	Look.face(on, Rect2(b.position.x + 54, b.position.y + 1, 57, 57), p, Color(0.470, 0.550, 0.670, .30), 0)
	var x := b.position.x + 121
	Look.put(on, Footballer.PLACE[q[0]], x, b.position.y + 21, 13, Look.CHALK, Look.bold())
	Look.put(on, "%s, %d" % [p.last(), p.age(c.w.day)], x, b.position.y + 40, 11.2, Look.HAZE, null, 0, 140)
	var tight := b.size.x < 470
	Look.put(on, "Best clubs" if tight else "The best four clubs have", b.end.x - 14, b.position.y + 20, 10.6, Look.HAZE, null, 2)
	Look.put(on, str(roundi(q[2])), b.end.x - 14, b.position.y + 39, 17, Look.CHALK, Look.head(), 2)
	if list.chosen == i:
		Look.ring(on, b.grow(.8), Look.CHALK, 6, 2.2)


## one man on a card. Beside the big button the cards are shorter
func _row(on: Rows, i: int, r: Rect2) -> void:
	var c := g.c
	var foot := on.position.y + r.end.y - 6
	var up := high() - foot
	var right := r.size.x - 14
	if up < 122:
		right = minf(right, r.size.x - sqrt(maxf(0, 122 * 122 - maxf(up, 0) * maxf(up, 0))) - 8)
	var b := Rect2(3, r.position.y + 2, right - 3, 58)
	Look.box(on, b, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6)
	if not gaps.is_empty():
		_gap(on, i, b)
		return
	var p: Footballer = found[i][0]
	Look.rate(on, Rect2(b.position, Vector2(44, 58)), p.rating, p.pos, 1, 6, 9)
	var ink := Color("#221800") if p.pos == 0 else Color.WHITE
	Look.put(on, str(roundi(p.rating)), b.position.x + 22, b.position.y + 24, 22, ink, Look.head(), 1)
	Look.put(on, Footballer.POS[p.pos], b.position.x + 22, b.position.y + 43, 10, ink, Look.semi(), 1)
	Look.face(on, Rect2(b.position.x + 54, b.position.y + 1, 57, 57), p, Color(0.470, 0.550, 0.670, .30), 0)
	var x := b.position.x + 121
	var tight := b.size.x < 470
	Look.put(on, Look.called(p, 140, 13, Look.bold()), x, b.position.y + 21, 13, Look.CHALK, Look.bold(), 0, 146)
	Look.flag(on, Look.nation(c.w, p), x, b.position.y + 40, 16)
	Look.put(on, "%d, %s" % [p.age(c.w.day), c.w.clubs[p.club].short if p.club >= 0 else "no club"], x + 22, b.position.y + 40, 11.2, Look.HAZE, null, 0, 122)
	var t: Vector2i = found[i][2]
	var reach := str(t.x) if t.y - t.x < 2 else "%d–%d" % [t.x, t.y]
	var y1 := b.position.y + 20
	var y2 := b.position.y + 38
	if tight:
		Look.put(on, "Could reach", b.end.x - 12, y1, 10.6, Look.HAZE, null, 2)
		Look.put(on, reach, b.end.x - 12, y2, 13, Look.CHALK, Look.bold(), 2)
	else:
		x = b.position.x + 270
		Look.put(on, "Could reach", x, y1, 10.6, Look.HAZE)
		var w := Look.put(on, reach, x, y2, 12.6, Look.CHALK, Look.bold())
		Look.stars(on, x + w + 7, y2, Look.man_stars((t.x + t.y) * .5), 9)
		x = b.position.x + 389
		Look.put(on, "Form", x, y1, 10.6, Look.HAZE, null, 1)
		Look.form(on, Vector2(x, y2), p.form, 12)
		Look.put(on, "Price", b.end.x - 14, y1, 10.6, Look.HAZE, null, 2)
		Look.put(on, Money.text(found[i][1]) if p.club >= 0 else "free", b.end.x - 14, y2, 17, Look.CHALK if found[i][1] <= c.club.cash else Look.FLARE, Look.head(), 2)
	if p == who:
		Look.ring(on, b.grow(.8), Look.CHALK, 6, 2.2)
