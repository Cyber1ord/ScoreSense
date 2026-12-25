extends Page
## All men of the club, and one of them in full.
var list := Rows.new()
var man := Figure.new()
var who: Footballer
var men: Array[Footballer] = []
var renew := Tap.new("Renew")
var sell := Tap.new("Sell")
var pack := Tap.new("", "line")
const EDGE := 556.0                                                          # where the cards end and the man stands
var by := 0                                                                  # what the list is ordered by
const BY := ["Player", "Age", "Plays", "Rating", "Energy", "Mood", "Until", "Worth"]


const ORDER := ["Line-up first", "Best first", "Youngest first", "Most tired first", "Contract ends first", "Most valuable first", "Unhappiest first"]
const SORT := [0, 3, 1, 4, 6, 7, 5]                                          # the same, as numbers in BY
const LINES := [["All", []], ["Keepers", [0]], ["Defence", [1, 2, 3]], ["Midfield", [4, 5, 6]], ["Attack", [7, 8, 9]]]
var line_ := 0
var chips: Array[Tap] = []
var sort := Tap.new("", "line", 11.2)
var front := Control.new()


func _ready() -> void:
	add(man)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)
	add(list)
	list.lines = false
	list.columns = 5
	list.high = 110
	list.draw_row = _card
	list.picked.connect(func(i):
		if i < men.size():
			choose(men[i]))
	for x in LINES:
		var k := chips.size()
		var t := add(Tap.new(x[0], "line", 11.2)) as Tap
		t.pad = 9
		t.tapped.connect(func():
			line_ = k
			list.pos = 0
			fresh())
		chips.append(t)
	add(sort)
	sort.pad = 9
	sort.tapped.connect(func(): g.sheet(ChoiceSheet.new().about("In which order?", ORDER, SORT.find(by), func(k):
		by = SORT[k]
		list.pos = 0
		fresh(), 2)))
	for t: Tap in [renew, sell, pack]:
		add(t)
	pack.sign_ = "pack"
	for t: Tap in [renew, sell, pack]:
		t.size_ = 12
	renew.tapped.connect(func(): g.sheet(TalkSheet.new().about(who)))
	sell.tapped.connect(func(): g.sheet(LeaveSheet.new().about(who)))
	pack.tapped.connect(func():
		if g.c.use_pack(who):
			g.say("%s has %d energy now" % [who.last(), roundi(who.energy)])
		else:
			g.say("No pack left. Wins bring new ones" if g.c.packs <= 0 else "He does not need it")
		g.fresh())


func veil() -> Array:
	return [.97, .97, .97]


func open(what = null) -> void:
	if what is String:                                                       # "Until": those whose contract ends first
		by = BY.find(what)
		line_ = 0
		who = null
		what = null
	if what is Footballer:
		line_ = 0
	order()
	choose(what if what is Footballer and what.club == g.c.club.i else who if who and men.has(who) else men[0])
	if what:
		list.show_row(men.find(who))


func order() -> void:
	var some: Array = LINES[line_][1]
	men.assign(g.c.club.men.filter(func(p): return some.is_empty() or some.has(p.pos)))
	var w := g.c.w
	men.sort_custom(func(a: Footballer, b: Footballer) -> bool:
		match by:
			1: return a.born > b.born
			3: return a.rating > b.rating
			4: return a.energy < b.energy
			5: return a.mood < b.mood
			6: return a.until < b.until
			7: return Market.worth(a, w.day) > Market.worth(b, w.day)
		var x := g.c.club.plan.xi.has(a)
		var y := g.c.club.plan.xi.has(b)
		if by == 0 and x != y:
			return x
		return a.pos < b.pos if a.pos != b.pos else a.rating > b.rating)


func choose(p: Footballer) -> void:
	if who != p or man.who != p:
		who = p
		man.wear(p, g.c.w, g.c.club.home_kit if p.pos else Kits.keeper(g.c.club.home_kit, g.c.club.away_kit, 0))
		man.turn = PI - .35                                                  # first his number, then his face
		man.turn_to = PI - .35
		man.smile = clampf((p.mood - 45) / 60.0, 0, .7)
		get_tree().create_timer(.75).timeout.connect(func(): man.turn_to = -.18)
	list.chosen = men.find(who)
	fresh()


func fresh() -> void:
	order()
	if not men.has(who):
		if men.is_empty():
			return
		choose(men[0])
		return
	var h := high()
	var w := wide()
	front.size = size
	var x := 78.0
	for k in chips.size():
		var t := chips[k]
		t.kind = "full" if k == line_ else "line"
		t.at(x, 46, t.wide(), 26)
		t.queue_redraw()
		x += t.wide() + 6
	sort.text = ORDER[maxi(0, SORT.find(by))]
	sort.at(EDGE - 6 - sort.wide(), 46, sort.wide(), 26)
	list.at(76, 80, EDGE - 76, h - 80)
	list.fill(men.size(), true)
	list.chosen = men.find(who)
	man.at(EDGE - 2, 44, 166, h - 44)
	man.frame = Vector2(1.985 - (h - 44) / 200.0 * 1.06, 1.985)
	pack.say("%d" % g.c.packs)
	pack.at(w - 168, h - 44, 46)
	renew.at(w - 116, h - 44, 56)
	sell.at(w - 54, h - 44, 44)
	pack.off = g.c.packs <= 0
	front.queue_redraw()
	super()


## nothing hides the two buttons here: the day goes on from the other pages
func arc() -> Array:
	return ["", ""]


func _draw() -> void:
	var h := high()
	Look.fade(self, Rect2(64, 38, wide(), h), Color("#1a2d4c"), Color("#0e1a2e"))
	Look.glow(self, Rect2(EDGE - 40, 20, 260, h * 1.05), Color(.20, .32, .50, .62))


func _front() -> void:
	if who == null:
		return
	var c := g.c
	var h := high()
	var w := wide()
	var l := w - 156.0
	var r := w - 14.0
	Look.fade(front, Rect2(EDGE, h - 118, 176, 119), Color(Look.NIGHT, 0), Color(Look.NIGHT, .96))
	# who he is
	var z := 20.0
	while Look.width(who.last(), z, Look.head()) > 122 and z > 12:
		z -= .5
	Look.put(front, who.last(), EDGE + 12, h - 74, z, Look.CHALK, Look.head())
	Look.flag(front, Look.nation(c.w, who), EDGE + 12, h - 53, 16)
	Look.put(front, "%d, %s" % [who.age(c.w.day), Footballer.PLACE[who.pos].to_lower()], EDGE + 33, h - 53, 11.4, Look.CHALK, null, 0, 132)
	Look.put(front, "Contract until %d" % Day.year(who.until), EDGE + 12, h - 34, 11, Look.HAZE if who.until - c.w.day >= 200 else Look.LAMP, null, 0, 112)
	Look.put(front, "Worth %s" % Money.text(Market.worth(who, c.w.day)), EDGE + 12, h - 17, 11, Look.HAZE, null, 0, 112)
	# how good he is
	Look.rate(front, Rect2(l, 50, 44, 38), who.rating, who.pos, 24, 5)
	Look.put(front, "Could reach", l + 54, 58, 10.6, Look.HAZE)
	var wd := Look.put(front, str(roundi(who.top)), l + 54, 77, 16, Look.CHALK, Look.head())
	Look.stars(front, l + 61 + wd, 77, Look.man_stars(who.top), 9.5)
	Look.form(front, Vector2(r - 5, 57), who.form, 12)
	var y := 105.0
	var order_ := [0, 1, 2, 3, 4, 5, 6, 8] if who.pos else [7, 0, 2, 5, 8]
	for k: int in order_:
		var v := who.s[k]
		Look.put(front, Footballer.SKILLS[k], l, y, 11.8, Look.HAZE)
		Look.bar(front, Rect2(l + 64, y - 2.7, 50, 5.4), v / 100.0, Look.FIT if v >= 85 else Look.CHALK)
		Look.put(front, str(roundi(v)), r, y, 13.4, Look.CHALK, Look.head(), 2)
		y += 17.2
	Look.put(front, "Energy", l, y, 11.8, Look.HAZE)
	Look.bar(front, Rect2(l + 64, y - 2.7, 50, 5.4), who.energy / 100.0, Look.level(who.energy))
	Look.put(front, str(roundi(who.energy)), r, y, 13.4, Look.CHALK, Look.head(), 2)
	y += 17.2
	var m := mood(who, c)
	Look.put(front, "Mood", l, y, 11.8, Look.HAZE)
	Look.put(front, m[0], r, y, 11.8, Look.CHALK if m[1] == Look.HAZE else m[1], Look.semi(), 2)
	y += 18
	if h - 64 - y > 40:
		Look.put(front, "Rating by age", l, y + 2, 11.4, Look.HAZE)
		_curve(Rect2(l, y + 8, r - l, minf(62, h - 66 - y)))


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


## one man on a card: his face on the colour of his position
func _card(on: CanvasItem, i: int, q: Rect2) -> void:
	var c := g.c
	var p := men[i]
	var r := Rect2(q.position + Vector2(2, 2), q.size - Vector2(7, 7))
	var tone := Look.tone(p.pos)
	var out := p.hurt > c.w.day or p.banned > 0
	var in_ := c.club.plan.xi.has(p)
	Look.fade(on, r, Color(tone.darkened(.30), 1) if not out else Color("#3b4252"), Color(tone.darkened(.74), 1) if not out else Color("#1c2230"), 7)
	var pic := Studio.face(p)
	if pic:
		Look.picture(on, pic, Rect2(r.position.x + r.size.x * .5 - 26, r.position.y + 6, r.size.x * .5 + 24, r.size.x * .5 + 24), 0, Rect2(0, 0, 1, 1), Color(1, 1, 1, .55 if out else 1.0))
	Look.put(on, str(roundi(p.rating)), r.position.x + 7, r.position.y + 15, 21, Color.WHITE, Look.head())
	Look.put(on, Footballer.POS[p.pos], r.position.x + 7, r.position.y + 32, 10, Color(1, 1, 1, .92), Look.bold())
	Look.form(on, Vector2(r.position.x + 13, r.position.y + 48), p.form, 10)
	var low := Rect2(r.position.x, r.end.y - 30, r.size.x, 30)
	Look.fill(on, low, Color(.035, .067, .122, .90), 7, 12)
	Look.put(on, p.last(), low.position.x + 7, low.position.y + 11, 11.6, Look.CHALK, Look.bold(), 0, r.size.x - 12)
	Look.bar(on, Rect2(low.position.x + 7, low.end.y - 9, r.size.x - 34, 4.5), p.energy / 100.0, Look.level(p.energy))
	Look.put(on, str(roundi(p.energy)), low.end.x - 6, low.end.y - 7, 9.8, Look.HAZE, Look.semi(), 2)
	var m := mood(p, c)
	if m[1] != Look.HAZE:                                                    # hurt, banned, for sale, unhappy
		var w := Look.width(m[0], 9.4, Look.bold()) + 10
		Look.box(on, Rect2(r.end.x - w - 4, r.position.y + 4, w, 15), m[1], 3)
		Look.put(on, m[0], r.end.x - 4 - w * .5, r.position.y + 11.5, 9.4, Look.INK, Look.bold(), 1)
	elif p.until - c.w.day < 200:
		Look.box(on, Rect2(r.end.x - 38, r.position.y + 4, 34, 15), Look.LAMP, 3)
		Look.put(on, str(Day.year(p.until)), r.end.x - 21, r.position.y + 11.5, 9.4, Look.INK, Look.bold(), 1)
	if in_ and by == 0:                                                      # he plays from the start
		Look.box(on, Rect2(r.position.x + 7, low.position.y - 6, 13, 3), Look.CHALK, 1.5)
	if p == who:
		Look.ring(on, r.grow(.6), Look.CHALK, 7, 2.4)


static func mood(p: Footballer, c: Career) -> Array:
	if p.hurt > c.w.day:
		return ["Hurt %dd" % (p.hurt - c.w.day), Look.FLARE]
	if p.banned > 0:
		return ["Banned", Look.FLARE]
	if p.sale:
		return ["For sale", Look.LAMP]
	return ["Happy", Look.HAZE] if p.mood >= 62 else ["Fine", Look.HAZE] if p.mood >= 48 else ["Unsure", Look.LAMP] if p.mood >= 36 else ["Unhappy", Look.FLARE]
