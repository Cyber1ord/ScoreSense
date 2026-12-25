extends Page
## Other clubs' players: find one, talk to his club, talk to him.
const PLACES := [["All positions", []], ["Keepers", [0]], ["Defenders", [1, 2, 3]], ["Midfielders", [4, 5, 6]], ["Forwards", [7, 8, 9]],
	["Right backs", [1]], ["Centre backs", [2]], ["Left backs", [3]], ["Holding midfield", [4]], ["Midfield", [5]], ["Attacking midfield", [6]], ["Right wings", [7]], ["Left wings", [8]], ["Strikers", [9]]]
const AGES := [["Any age", 99], ["Up to 18", 18], ["Up to 21", 21], ["Up to 24", 24], ["Up to 27", 27], ["Up to 30", 30]]
const PRICES := [["Any price", 1e12], ["What I can pay", -1.0], ["No fee", 0.0], ["Up to €1m", 1e6], ["Up to €5m", 5e6], ["Up to €15m", 15e6], ["Up to €30m", 30e6], ["Up to €60m", 60e6], ["Up to €100m", 100e6]]
const ORDER := ["Player", "Club", "Age", "Goals", "Rating", "Could reach", "Price"]
var place := 0
var age := 0
var price := 1
var least := 0
var letters := ""
var by := 4
var willing := true                                                          # only men who would come
var chips: Array[Tap] = []
var look_for := Tap.new("", "full")
var list := Rows.new()
var found := []                                                              # [man, price, could reach]
var who: Footballer
var says := ""
var fee := Slide.new(.6)
var wage := Slide.new(.5)
var years := Slide.new(.75)
var bonus := Slide.new(.3)
var see := Tap.new("See him", "bare", 11.5)
var top_fee := 1.0
var top_wage := 1.0
var day := -1


func _ready() -> void:
	for k in 5:
		var t := add(Tap.new("", "line", 11.5)) as Tap
		t.pad = 7
		chips.append(t)
	chips[0].tapped.connect(func(): g.sheet(ChoiceSheet.new().about("Which position?", PLACES.map(func(x): return x[0]), place, func(k): place = k; search(), 4)))
	chips[1].tapped.connect(func(): g.sheet(ChoiceSheet.new().about("How old?", AGES.map(func(x): return x[0]), age, func(k): age = k; search())))
	chips[2].tapped.connect(func(): g.sheet(ChoiceSheet.new().about("How much?", PRICES.map(func(x): return x[0]), price, func(k): price = k; search())))
	chips[3].tapped.connect(func(): g.sheet(ChoiceSheet.new().about("How good?", _levels().map(func(x): return "Any rating" if x == 0 else "Rating %d+" % x), maxi(0, _levels().find(least)), func(k): least = _levels()[k]; search())))
	chips[4].tapped.connect(func(): willing = not willing; search())
	add(look_for)
	look_for.sign_ = "search"
	look_for.tapped.connect(func(): g.sheet(FindSheet.new().about(self)))
	add(list)
	list.draw_row = _row
	list.picked.connect(func(i): choose(found[i][0]))
	for s: Slide in [fee, wage, years, bonus]:
		add(s)
		s.reach = 1
		s.moved.connect(func(_v):
			queue_redraw()
			g.fresh_arc())
	years.step = .25
	add(see)
	see.tapped.connect(func(): g.sheet(PlayerSheet.new().about(who)))


func _levels() -> Array:
	var l := int(g.c.club.level / 5.0) * 5
	return [0, l - 15, l - 10, l - 5, l, l + 5, l + 10].filter(func(x): return x < 95)


func open(what = null) -> void:
	if day < 0:
		least = int(g.c.club.level / 5.0) * 5 - 5
	if what is Footballer:
		choose(what)
	search()


func search() -> void:
	day = g.c.w.day
	var c := g.c
	var w := c.w
	var places: Array = PLACES[place][1]
	var limit: float = PRICES[price][1]
	if limit < 0:
		limit = c.club.cash
	var oldest: int = AGES[age][1]
	var born := day - (oldest + 1) * 365.25
	var words := letters.to_lower()
	found.clear()
	var some := []
	for p in w.men:
		if p.club == c.club.i or p.club < -1:
			continue
		if words != "":
			if not Look.plain(p.name).contains(words):
				continue
		else:
			if p.rating < least or (oldest < 99 and p.born < born) or (limit == 0.0 and p.club >= 0):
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
		if found.size() >= 400:
			break
	_sort()
	list.fill(found.size())
	if who == null or who.club == c.club.i:
		choose(found[0][0] if not found.is_empty() else null)
	else:
		_mark()
	fresh()


func _sort() -> void:
	match by:
		0: found.sort_custom(func(a, b): return a[0].last() < b[0].last())
		1: found.sort_custom(func(a, b): return a[0].club < b[0].club)
		2: found.sort_custom(func(a, b): return a[0].born > b[0].born)
		3: found.sort_custom(func(a, b): return a[0].goals > b[0].goals)
		4: found.sort_custom(func(a, b): return a[0].rating > b[0].rating)
		5: found.sort_custom(func(a, b): return a[2].x + a[2].y > b[2].x + b[2].y)
		6: found.sort_custom(func(a, b): return a[1] > b[1])


func _mark() -> void:
	list.chosen = -1
	for k in found.size():
		if found[k][0] == who:
			list.chosen = k
	list.queue_redraw()


func choose(p: Footballer) -> void:
	who = p
	says = ""
	if p:
		var c := g.c
		var ask := Market.ask(p, c.w) if p.club >= 0 else 0.0
		top_fee = maxf(1, ask * 1.6)
		fee.put_value(ask / top_fee)
		var wish := Market.wish(p, c.club, c.w)
		top_wage = wish * 2.0
		wage.put_value(.525)
		years.put_value(.75 if p.years(c.w.day) < 29 else .25)
		bonus.put_value(.3)
	_mark()
	fresh()
	g.fresh_arc()


func _fee() -> float: return Market.tidy(fee.value * top_fee) if who.club >= 0 else 0.0
func _wage() -> float: return Market.tidy(wage.value * top_wage)
func _years() -> int: return 1 + roundi(years.value * 4)
func _bonus() -> float: return Market.tidy(bonus.value * _wage() * .25)


func fresh() -> void:
	if day != g.c.w.day:
		search()
		return
	var h := high()
	var w := wide()
	chips[0].text = PLACES[place][0]
	chips[1].text = AGES[age][0]
	chips[2].text = PRICES[price][0]
	chips[3].text = "Any rating" if least == 0 else "Rating %d+" % least
	chips[4].text = "Would come"
	chips[4].kind = "full" if willing else "line"
	var x := 76.0
	for t in chips:
		t.visible = letters == ""
		t.at(x, 47, t.wide(), 29)
		t.queue_redraw()
		x += t.wide() + 5
	look_for.text = letters
	look_for.pad = 13 if letters else 7
	var lw := look_for.wide() if letters else 32.0
	look_for.at(528 - lw if letters == "" else 76.0, 47, lw, 29)
	look_for.queue_redraw()
	list.at(70, 107, 464, h - 107)
	var r := w - 78
	var on := who != null
	var free := on and who.club < 0
	for k in 4:
		var s: Slide = [fee, wage, years, bonus][k]
		s.at(652, 160 + k * 26.5, r - 652, 26)
		s.visible = on and not (free and k == 0)
	see.at(w - 66, 44, 60, 28)
	see.visible = on
	super()


func arc() -> Array:
	if who == null:
		return ["", ""]
	if who.club >= 0 and World.window(g.c.w.day) == 0:
		return ["Make offer", "from %s" % Day.date(World.opens(g.c.w.day))]
	return ["Make offer", Money.text(_fee()) if who.club >= 0 else Money.text(_wage()) + " a week"]


func arc_tapped() -> void:
	var r := g.c.bid(who, _fee(), _wage(), _years(), _bonus())
	says = r.says
	if r.man:
		g.say("%s is yours" % who.last())
		var p := who
		who = null
		search()
		g.go("squad", p)
		return
	if r.has("price"):
		fee.put_value(clampf(r.price / top_fee, 0, 1))
	g.fresh()


func _x() -> Array:
	return [76, 226, 330, 371, 413, 481, 528]


func _draw() -> void:
	var c := g.c
	var h := high()
	var w := wide()
	draw_rect(Rect2(544, 38, w - 544 + 60, h), Color(Look.STAND, .55))
	draw_line(Vector2(544, 38), Vector2(544, h), Look.LINE, 1.5)
	var x := _x()
	for k in 7:
		Look.put(self, ORDER[k], x[k], 94, 11.5, Look.CHALK if k == by else Look.HAZE, null, 0 if k < 2 else 2)
	draw_line(Vector2(70, 107), Vector2(534, 107), Look.THIN, 1)
	if letters:
		Look.put(self, "%d found" % found.size(), look_for.position.x + look_for.size.x + 12, 62, 12.5, Look.HAZE)
	if found.is_empty():
		Look.put(self, "Nobody. Choose something wider.", 76, 130, 12.5, Look.HAZE)
	if who == null:
		return
	var l := 558.0
	var r := w - 14
	var from: Club = c.w.clubs[who.club] if who.club >= 0 else null
	var z := 21.0
	while Look.width(who.name, z, Look.head()) > r - l - 58 and z > 14:
		z -= .5
	Look.put(self, who.name, l, 58, z, Look.CHALK, Look.head())
	var t := "%s, %d, %s" % [Footballer.PLACE[who.pos], who.age(c.w.day), Look.nation(c.w, who)]
	Look.put(self, t + (", contract until %d" % Day.year(who.until) if from else ", no club"), l, 78, 11.5, Look.HAZE, null, 0, r - l)
	Look.box(self, Rect2(l, 90, r - l, 52), Color(Look.CHALK, .1), 5)
	if says:
		var talk := says.begins_with("“")
		Look.lines(self, ("%s say " % from.short if from and says.contains("€") and talk and not says.contains("a week") else "") + says, l + 10, 106 if Look.width(says, 12.5, Look.semi()) > 250 else 116, r - l - 20, 12.5, Look.CHALK, Look.semi() if talk else null)
	else:
		var a := Market.ask(who, c.w) if from else 0.0
		var good := roundi(who.rating - c.club.level)
		var s := "Your scout: “He would be one of your best.”" if good >= 3 else "Your scout: “He could start for you.”" if good >= -2 else "Your scout: “Good for the bench.”" if good >= -7 else "Your scout: “He is not good enough yet.”" if who.age(c.w.day) < 22 else "Your scout: “He is not good enough.”"
		Look.put(self, s, l + 10, 106, 12.5, Look.CHALK, Look.semi())
		Look.put(self, "%s ask for about %s" % [from.short, Money.text(a)] if from else "He is free: you only pay his wage", l + 10, 126, 12.5, Look.HAZE)
	var rows := [["Fee", Money.text(_fee())], ["Wage a week", Money.text(_wage(), false)], ["Years", str(_years())], ["Bonus for a win", Money.text(_bonus(), false)]]
	for k in 4:
		if k == 0 and from == null:
			continue
		var y := 160 + k * 26.5
		Look.put(self, rows[k][0], l, y, 12.5)
		Look.put(self, rows[k][1], r, y, 14, Look.CHALK, Look.head(), 2)
	var y := 272.0
	if from:
		var s := Market.club_says(who, _fee(), c.w)
		Look.parts(self, [["%s accept: " % from.short, Look.CHALK], ["%d%%" % roundi(s * 100), Look.FIT if s > .66 else Look.LAMP if s > .33 else Look.FLARE, Look.semi()]], l, y, 12.5)
		y += 20
	var q := Market.he_says(who, c.club, _wage(), _years(), _bonus(), c.w)
	Look.parts(self, [["He wants to come: ", Look.CHALK], ["Yes" if q > .25 else "Perhaps" if q > -.15 else "No", Look.FIT if q > .25 else Look.LAMP if q > -.15 else Look.FLARE, Look.semi()]], l, y, 12.5)
	y += 20
	if from:
		var left := c.club.cash - _fee()
		Look.put(self, "Left to spend: %s" % Money.text(left), l, y, 12.5, Look.HAZE if left >= 0 else Look.FLARE)
		y += 20
	var o := World.window(c.w.day)
	Look.put(self, "Window closes %s" % Day.date(o) if o else "Window opens %s" % Day.date(World.opens(c.w.day)), l, y, 12.5, Look.HAZE)


func _row(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := g.c
	var p: Footballer = found[i][0]
	var x := _x()
	var o := -list.position.x
	var y := r.get_center().y
	Look.put(on, p.name, o + x[0], y, 12.5, Look.CHALK, Look.semi(), 0, 146)
	Look.put(on, c.w.clubs[p.club].short if p.club >= 0 else "No club", o + x[1], y, 12.5, Look.HAZE, null, 0, 82)
	Look.put(on, str(p.age(c.w.day)), o + x[2], y, 12.5, Look.CHALK, null, 2)
	Look.put(on, str(p.goals), o + x[3], y, 12.5, Look.CHALK, null, 2)
	Look.put(on, str(roundi(p.rating)), o + x[4], y, 14.5, Look.CHALK, Look.head(), 2)
	var t: Vector2i = found[i][2]
	Look.put(on, str(t.x) if t.y - t.x < 2 else "%d–%d" % [t.x, t.y], o + x[5], y, 12.5, Look.HAZE, null, 2)
	Look.put(on, Money.brief(found[i][1]) if p.club >= 0 else "free", o + x[6], y, 12.5, Look.CHALK, null, 2)


func _input(e: InputEvent) -> void:                                          # the heads of the columns order the list
	if not is_visible_in_tree() or not (e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT) or g.sheets.get_child_count() > 0:
		return
	var p: Vector2 = get_global_transform_with_canvas().affine_inverse() * (e.position as Vector2)
	if p.y > 80 and p.y < 106 and p.x > 70 and p.x < 536:
		var x := [70, 222, 306, 336, 376, 417, 487, 540]
		for k in 7:
			if p.x >= x[k] and p.x < x[k + 1]:
				by = k
				_sort()
				list.pos = 0
				_mark()
				get_viewport().set_input_as_handled()
				queue_redraw()
				return
