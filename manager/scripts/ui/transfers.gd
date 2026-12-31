extends Page
## Who could make the team better? Scouts go and look, or he leafs through all players himself.
const PLACES := [["All positions", []], ["Keepers", [0]], ["Defenders", [1, 2, 3]], ["Midfielders", [4, 5, 6]], ["Forwards", [7, 8, 9]],
	["Right backs", [1]], ["Centre backs", [2]], ["Left backs", [3]], ["Holding midfield", [4]], ["Midfield", [5]], ["Attacking midfield", [6]], ["Right wings", [7]], ["Left wings", [8]], ["Strikers", [9]]]
const AGES := [["Any age", 99], ["Up to 18", 18], ["Up to 21", 21], ["Up to 24", 24], ["Up to 27", 27], ["Up to 30", 30]]
const PRICES := [["Any price", 1e12], ["What I can pay", -1.0], ["No fee", 0.0], ["Up to €1m", 1e6], ["Up to €5m", 5e6], ["Up to €15m", 15e6], ["Up to €30m", 30e6], ["Up to €60m", 60e6], ["Up to €100m", 100e6]]
const ORDER := ["Best first", "Most promising first", "Youngest first", "Cheapest first", "Best in form first", "Most goals first"]
const LEFT := Rect2(76, 48, 198, 0)
const ENDS := [["Any", 0], ["Ends this season", 1], ["Ends within 2 years", 2]]
const SIDE := 162.0                                                          # the filters on the left
const CARD := 224.0                                                          # the man on the right
var tab := 1                                                                 # 0 the scouts, 1 all players, 2 men without a club, 3 his own list, 4 who went where
var nation := -1
var team := -1
var ladder := -1                                                             # a league
var ends := 0
var many := 0                                                                # how many there are altogether, if that is known
var filters: Array[Tap] = []
var mine := Tap.new("", "blue", 11.5)
var whole := Tap.new("More", "line", 11.5)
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
var look_for := Tap.new("Player, club, nation", "dark", 11.5)
var list := Rows.new()
var found := []                                                              # [man, price, could reach]
var gaps := []                                                               # nothing found yet: where a new man would help most
var who: Footballer
var day := -1


func _ready() -> void:
	for t: String in ["Scouts", "Market", "Free players", "My list", "Done deals"]:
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
	look_for.tapped.connect(func(): g.sheet(SearchSheet.new().about(self)))
	for k in 8:
		var t := add(Tap.new("", "line", 11)) as Tap
		t.pad = 8
		t.tapped.connect(func(): _filter(k))
		filters.append(t)
	add(mine)
	mine.pad = 9
	mine.tapped.connect(func():
		if who:
			g.say("He is on your list" if g.c.wish_for(who) else "He is off your list")
			if tab == 3:
				search()
			fresh())
	add(whole)
	whole.pad = 9
	whole.tapped.connect(func():
		if who:
			g.sheet(PlayerSheet.new().about(who)))
	add(list)
	list.lines = false
	list.high = 64
	list.draw_row = _row
	list.picked.connect(func(i):
		if not gaps.is_empty():
			scout().task.plays = gaps[i][0]
			search()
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
	if k != tab and k != 1:
		wider()
	tab = k
	who = null
	search()


## no filter at all
func wider() -> void:
	letters = ""
	nation = -1
	team = -1
	ladder = -1
	ends = 0


## what he has found in the big search: a nation, a club, a league, or the men with these letters
func only(kind: String, i: int) -> void:
	wider()
	tab = 1
	who = null
	match kind:
		"nation": nation = i
		"club": team = i
		"league": ladder = i
	place = 0
	age = 0
	price = 0
	least = 0
	willing = false                                                          # he wants to see them, whether they would come or not
	search()


func pick_man(p: Footballer, words: String) -> void:
	only("", -1)
	letters = words
	search()
	choose(p)


## one of the eight filters on the left
func _filter(k: int) -> void:
	if k < 3:
		if [nation, team, ladder][k] >= 0:                                   # it is set: a tap takes it off
			if k == 0: nation = -1
			elif k == 1: team = -1
			else: ladder = -1
			search()
		else:
			g.sheet(SearchSheet.new().about(self, ["nation", "club", "league"][k]))
		return
	if k == 7:
		g.sheet(ChoiceSheet.new().about("How long is his contract?", ENDS.map(func(x): return x[0]), ends, func(i): ends = i; search()))
		return
	_ask(k - 3)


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
	if tab == 2 and k == 2:
		g.say("They cost no fee, only wages")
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
	many = 0
	list.high = 64 if tab == 0 else 54
	if tab == 4:
		for q: Array in w.swaps:
			if q[1] in w.men and (q[4] >= 1e6 or q[3] == c.club.i or q[2] == c.club.i or w.leagues[w.clubs[q[3]].league].land == w.leagues[c.club.league].land):
				found.push_front([q[1], q[4], c.could_reach(q[1]), q])
	elif tab == 3:
		for p in c.wished:
			found.append([p, Market.ask(p, w) if p.club >= 0 else 0.0, c.could_reach(p)])
	elif tab == 0:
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
	if who == null or not found.any(func(x): return x[0] == who):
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
	var words := Look.bare(letters)
	var some := []
	for p in w.men:
		if p.club == c.club.i or p.club < -1 or tab == 2 and p.club != -1:
			continue
		if nation >= 0 and p.nation != nation or team >= 0 and p.club != team or ladder >= 0 and (p.club < 0 or w.clubs[p.club].league != ladder):
			continue
		if ends > 0 and p.club >= 0 and p.until - day > [0, 330, 730][ends]:
			continue
		if words != "":
			if not Look.found(p.name, words):
				continue
		else:
			if p.rating < least or (oldest < 99 and p.born < born) or (limit == 0.0 and p.club >= 0):
				continue
			if not places.is_empty() and not places.has(p.pos):
				continue
		some.append(p)
	some.sort_custom(func(a, b): return a.rating > b.rating)
	many = some.size() if limit > 1e11 and not willing or words != "" else 0
	for p: Footballer in some:
		var x := Market.ask(p, w) if p.club >= 0 else 0.0
		if words == "" and (x > limit or willing and Market.he_says(p, c.club, Market.wish(p, c.club, w) * 1.05, 3, 0, w) < -.15):
			continue
		found.append([p, x, c.could_reach(p)])
		if found.size() >= 400:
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
	var x := 214.0 if tab else w + 18 - 5 * 7.0 - folder.wide()
	if tab == 0:
		for t in tabs:
			x -= t.wide()
	for k in [1, 2, 3, 4, 0]:
		var t := tabs[k]
		t.pad = 13 if tab == 0 else 7
		t.text = "My list" if c.wished.is_empty() else "My list %d" % c.wished.size() if k == 3 else t.text
		if k != 3:
			t.text = ["Scouts", "Market", "Free players", "", "Done deals"][k]
		t.at(x, 48, t.wide(), 27)
		t.kind = "full" if k == tab else "line"
		t.queue_redraw()
		x += t.wide() + (7 if tab == 0 else 5)
	folder.pad = 13 if tab == 0 else 7
	folder.at(x, 48, folder.wide(), 27)
	folder.kind = "go" if not c.star.seen else "blue"
	folder.queue_redraw()
	var scouting := tab == 0
	for t: Tap in chips + pick + [send]:
		t.visible = scouting
	var finds := tab == 1 or tab == 2
	for t: Tap in filters + [would, look_for]:
		t.visible = finds
	sort.visible = finds
	mine.visible = not scouting and who != null
	whole.visible = mine.visible
	if scouting:
		_scouting()
		super()
		return
	var a := 46.0
	look_for.at(a + 8, 56, SIDE - 16, 30)
	look_for.queue_redraw()
	var says := [c.w.nations[nation] if nation >= 0 else "Any", c.w.clubs[team].short if team >= 0 else "Any", c.w.leagues[ladder].name if ladder >= 0 else "Any",
		PLACES[place][0] if place else "All", AGES[age][0].trim_suffix(" age") if age == 0 else AGES[age][0], "No fee" if tab == 2 else "Any" if price == 0 else PRICES[price][0], "Any" if least == 0 else "%d+" % least, ENDS[ends][0]]
	var step := minf(31, (h - 60 - 92 - 34) / 8.0)
	for k in 8:
		var t := filters[k]
		var on: bool = k < 3 and [nation, team, ladder][k] >= 0
		t.text = says[k] + ("  ×" if on else "")
		t.kind = "full" if on else "line"
		t.size_ = 11
		while t.wide() > SIDE - 66 and t.size_ > 8:
			t.size_ -= .5
		while t.wide() > SIDE - 62 and t.text.length() > 6:
			t.text = t.text.left(-4 if on else -2) + ("  ×" if on else "")
		t.at(a + SIDE - 8 - t.wide(), 96 + k * step, t.wide(), 24)
		t.queue_redraw()
	would.text = "Only who would come" if willing else "Everybody"
	would.kind = "full" if willing else "line"
	would.at(a + 8, h - 12 - 34, SIDE - 16, 27)
	would.queue_redraw()
	sort.text = ORDER[by]
	var right := w + 18 - CARD - 10
	sort.at(right - sort.wide(), 80, sort.wide(), 26)
	sort.queue_redraw()
	var y := 128.0 if team >= 0 and finds else 108.0
	var from := 214.0 if finds else 46.0
	list.at(from, y, right - from, h - y)
	var d := w + 18 - CARD
	if who:
		mine.text = "Off my list" if c.wished.has(who) else "+ My list"
		mine.at(d + 10, 312, mine.wide(), 25)
		mine.queue_redraw()
		whole.at(d + 10 + mine.wide() + 7, 312, whole.wide(), 25)
		whole.queue_redraw()
	super()


func _scouting() -> void:
	var h := high()
	var w := wide()
	var c := g.c
	var r := LEFT.position.x + LEFT.size.x - 12
	var t0: Dictionary = scout().task
	var says := [Footballer.PLACE[t0.plays], Career.LOOK_AGES[t0.age][0], Career.LOOK_PRICES[t0.price][0], t0.land if t0.land else "Everywhere"]
	var out: bool = scout().until > c.w.day
	for k in 4:
		var t := chips[k]
		t.text = says[k]
		t.off = out
		t.at(r - t.wide(), 113 + k * 33, t.wide(), 24)
		t.queue_redraw()
	for k in 3:
		pick[k].visible = c.scouts.size() > 1 and k < c.scouts.size()
		pick[k].kind = "full" if k == turn else "line"
		pick[k].at(r - (c.scouts.size() - k) * 27 + 3, 58, 24, 23)
		pick[k].queue_redraw()
	send.text = "On the road" if out else "Send him"
	send.off = out
	send.at(LEFT.position.x + 12, 306, LEFT.size.x - 24, 30)
	send.queue_redraw()
	list.at(288, 112, w - 288, h - 112)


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
	if tab:
		_market()
		return
	var l := LEFT
	l.size.y = h - 60
	Look.box(self, l, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .80), 6)
	var x := l.position.x + 12
	var r := l.end.x - 12
	Look.put(self, "Send a scout", x, 69, 17.5, Look.CHALK, Look.head())
	Look.put(self, "Tell him who you need", x, 90, 11, Look.HAZE)
	for k in 4:
		var y := 125.0 + k * 33
		draw_line(Vector2(x, y - 16.5), Vector2(r, y - 16.5), Look.LINE, 1)
		Look.put(self, ["Plays", "Age", "Price", "Where"][k], x, y, 12, Look.HAZE)
	draw_line(Vector2(x, 241), Vector2(r, 241), Look.LINE, 1)
	if true:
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
		Look.put(self, t, 291, 92, 17.5, Look.CHALK, Look.head(), 0, 330)
		if out:
			_road(s)
		elif found.is_empty():
			Look.put(self, "Choose one of these, then send your scout", wide() - 14, 93, 11.5, Look.HAZE, null, 2)


## filters on the left, the men in the middle, the one he has chosen on the right
func _market() -> void:
	var c := g.c
	var w := c.w
	var h := high()
	var steel := Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .80)
	var finds := tab == 1 or tab == 2
	var x := 46.0
	if finds:
		Look.box(self, Rect2(x, 48, SIDE, h - 60), steel, 6)
		var step := minf(31, (h - 60 - 92 - 34) / 8.0)
		for k in 8:
			var y := 108 + k * step
			draw_line(Vector2(x + 8, y - step * .5), Vector2(x + SIDE - 8, y - step * .5), Look.THIN, 1)
			Look.put(self, ["Nation", "Club", "League", "Position", "Age", "Price", "Rating", "Contract"][k], x + 9, y, 11, Look.HAZE)
		x = 214.0
	var right := wide() + 18 - CARD - 10
	var n := "%d" % many if many else "400 or more" if found.size() >= 400 else str(found.size())
	if team >= 0 and finds:                                                  # the squad of a club
		var t := w.clubs[team]
		var l: League = w.leagues[t.league]
		Look.box(self, Rect2(x, 80, right - x, 42), steel, 6)
		Look.shirt(self, t, Vector2(x + 22, 101), 28)
		Look.put(self, t.name, x + 44, 93, 15.5, Look.CHALK, Look.head(), 0, right - x - 60 - sort.wide())
		Look.flag(self, l.land, x + 44, 111, 14)
		var spot := l.place(w, t.i) if l.level < 9 else 0
		Look.put(self, "%s%s, %s players" % [l.name, ", %s" % Look.nth(spot) if spot > 0 else "", n], x + 64, 111, 11, Look.HAZE, null, 0, right - x - 70)
	else:
		var says: String = w.nations[nation] if nation >= 0 and finds else w.leagues[ladder].name if ladder >= 0 and finds else "\u201c%s\u201d" % letters if letters and finds else ["", "All players", "Free players", "My list", "Done deals"][tab]
		var a := x + 2
		if nation >= 0 and finds:
			Look.flag(self, w.nations[nation], a, 93, 20)
			a += 27
		var wd := Look.put(self, says, a, 93, 16.5, Look.CHALK, Look.head(), 0, 190)
		if tab == 4:
			Look.put(self, "The latest transfers, yours and in your country", a + wd + 9, 94, 11, Look.HAZE)
		else:
			Look.put(self, "%s %s" % [n, "player" if n == "1" else "players"], a + wd + 9, 94, 11, Look.HAZE)
	if found.is_empty():
		Look.lines(self, ["", "Nobody. Take a filter off, or look for everybody and not only for those who would come.", "Nobody. Take a filter off.", "Your list is empty. Choose a player in the market and tap \u201c+ My list\u201d.", "Nobody has changed clubs lately."][tab], x + 2, 126, right - x - 20, 12.5, Look.HAZE)
	if who:
		_card(Rect2(wide() + 18 - CARD, 48, CARD, h - 60), steel)


## everything he needs to decide
func _card(b: Rect2, steel: Color) -> void:
	var c := g.c
	var w := c.w
	var p := who
	Look.box(self, b, steel, 6)
	var x := b.position.x + 10
	var r := b.end.x - 10
	Look.face(self, Rect2(x, b.position.y + 9, 70, 70), p, Color(0.470, 0.550, 0.670, .30), 5)
	var a := x + 79
	Look.put(self, Look.called(p, r - a, 14, Look.head()), a, 66, 14, Look.CHALK, Look.head(), 0, r - a)
	Look.flag(self, Look.nation(w, p), a, 83, 15)
	Look.put(self, Look.nation(w, p), a + 20, 83, 11, Look.HAZE, null, 0, r - a - 20)
	if p.club >= 0:
		Look.shirt(self, w.clubs[p.club], Vector2(a + 7, 100), 14)
	Look.put(self, w.clubs[p.club].short if p.club >= 0 else "No club", a + 20, 100, 11, Look.CHALK, Look.semi(), 0, r - a - 20)
	Look.put(self, "%s, %d%s" % [Footballer.PLACE[p.pos], p.age(w.day), ", %d cm" % p.cm if p.cm else ""], a, 117, 10.4, Look.HAZE, null, 0, r - a)
	var order_ := [0, 1, 2, 3, 4, 5] if p.pos else [7, 0, 2, 5]
	var y := 141.0
	for k in order_.size():
		var i: int = order_[k]
		var ax := x + (k % 2) * 104
		Look.put(self, Footballer.SKILLS[i], ax, y, 10.6, Look.HAZE, null, 0, 58)
		Look.put(self, str(roundi(p.s[i])), ax + 96, y, 12, Look.CHALK, Look.head(), 2)
		Look.bar(self, Rect2(ax, y + 9, 96, 4), p.s[i] / 100.0, Look.FIT if p.s[i] >= 75 else Look.LAMP if p.s[i] >= 60 else Look.FLARE)
		if k % 2:
			y += 25
	y += 1
	var t := c.could_reach(p)
	var feel := Market.he_says(p, c.club, Market.wish(p, c.club, w) * 1.05, 3, 0, w)
	var fee := Market.ask(p, w) if p.club >= 0 else 0.0
	var mates := [["Rating", "%d, could reach %d" % [roundi(p.rating), t.y] if t.y > roundi(p.rating) else str(roundi(p.rating)), Look.CHALK],
		["This season", "%d %s, %d %s" % [p.apps + p.cups, "match" if p.apps + p.cups == 1 else "matches", p.goals + p.cup_goals, "goal" if p.goals + p.cup_goals == 1 else "goals"], Look.CHALK],
		["Contract until", "%d, %s a week" % [Day.year(p.until), Money.text(p.wage)] if p.club >= 0 else "none", Look.CHALK],
		["Would he come?", "He is yours" if p.club == c.club.i else "Yes, gladly" if feel > .5 else "Perhaps" if feel > -.15 else "Hardly", Look.FIT if feel > .5 else Look.LAMP if feel > -.15 else Look.FLARE],
		["Price", Money.text(fee) if p.club >= 0 else "no fee", Look.CHALK if fee <= c.club.cash else Look.FLARE]]
	for q: Array in mates:
		draw_line(Vector2(x, y - 9), Vector2(r, y - 9), Look.THIN, 1)
		Look.put(self, q[0], x, y, 10.8, Look.HAZE)
		Look.put(self, q[1], r, y, 11.4 if q[0] != "Price" else 14, q[2], Look.semi() if q[0] != "Price" else Look.head(), 2, 146)
		y += 19


## one man in the market
func _line(on: Rows, i: int, r: Rect2) -> void:
	var c := g.c
	var w := c.w
	var p: Footballer = found[i][0]
	var b := Rect2(2, r.position.y + 2, r.size.x - 4, 49)
	Look.box(on, b, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6)
	Look.rate(on, Rect2(b.position, Vector2(36, 49)), p.rating, p.pos, 1, 6, 9)
	var ink := Color("#221800") if p.pos == 0 else Color.WHITE
	Look.put(on, str(roundi(p.rating)), 20, b.position.y + 20, 18, ink, Look.head(), 1)
	Look.put(on, Footballer.POS[p.pos], 20, b.position.y + 37, 9.4, ink, Look.semi(), 1)
	Look.face(on, Rect2(42, b.position.y + 1, 48, 48), p, Color(0.470, 0.550, 0.670, .30), 0)
	var y1 := b.position.y + 17
	var y2 := b.position.y + 34
	var e := b.end.x
	Look.put(on, Look.called(p, 150, 12.6, Look.bold()), 98, y1, 12.6, Look.CHALK, Look.bold(), 0, 152)
	Look.flag(on, Look.nation(w, p), 98, y2, 15)
	if tab == 4:
		var q: Array = found[i][3]
		Look.put(on, "%s to %s" % [w.clubs[q[2]].short if q[2] >= 0 else "No club", w.clubs[q[3]].short], 118, y2, 11, Look.HAZE, null, 0, e - 230)
		Look.put(on, Day.date(q[0]), e - 12, y1, 10.4, Look.HAZE, null, 2)
		Look.put(on, Money.text(q[4]) if q[4] > 0 else "no fee", e - 12, y2, 14, Look.CHALK, Look.head(), 2)
	else:
		if p.club >= 0:
			Look.shirt(on, w.clubs[p.club], Vector2(126, y2), 13)
		Look.put(on, w.clubs[p.club].short if p.club >= 0 else "No club", 136, y2, 11, Look.HAZE, null, 0, e - 178 - 136)
		var cols := [[172, str(p.age(w.day)), "age"], [122, Money.text(p.wage) if p.club >= 0 else "–", "a week"], [74, str(Day.year(p.until)) if p.club >= 0 else "–", "contract"]]
		for q: Array in cols:
			Look.put(on, q[1], e - q[0], y1, 11.6, Look.CHALK, Look.semi(), 1)
			Look.put(on, q[2], e - q[0], y2, 9.6, Look.HAZE, null, 1)
		Look.put(on, Money.text(found[i][1]) if p.club >= 0 else "free", e - 9, y1 + 1, 13.4, Look.LAMP if found[i][1] <= c.club.cash else Look.FLARE, Look.head(), 2)
		Look.put(on, "price", e - 9, y2, 9.6, Look.HAZE, null, 2)
	if c.wished.has(p) and tab != 3:
		on.draw_texture_rect(Look.icon("star"), Rect2(78, b.position.y + 3, 11, 11), false, Look.LAMP)
	if p == who:
		Look.ring(on, b.grow(.6), Look.CHALK, 6, 2.2)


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
	if tab:
		_line(on, i, r)
		return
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
