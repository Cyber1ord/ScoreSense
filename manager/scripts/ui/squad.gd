extends Page
## All men of the club, one below the other. A second press on a man, or the green button, opens his own page.
const BY := ["Player", "Age", "Plays", "Rating", "Energy", "Mood", "Until", "Worth"]
const ORDER := ["Line-up first", "Best first", "Youngest first", "Most tired first", "Contract ends first", "Most valuable first", "Unhappiest first"]
const SORT := [0, 3, 1, 4, 6, 7, 5]                                          # the same, as numbers in BY
const LINES := [["All men", []], ["Keepers", [0]], ["Defence", [1, 2, 3]], ["Midfield", [4, 5, 6]], ["Attack", [7, 8, 9]], ["First eleven", []], ["Second eleven", []]]
const FOOT := 54.0
var list := Rows.new()
var who: Footballer
var other: Footballer                                                        # the one he is compared with
var pairing := false
var men: Array[Footballer] = []
var by := 0
var line_ := 0
var sort := Tap.new("", "blue", 12.5)
var some := Tap.new("", "blue", 12.5)
var pair := Tap.new("Compare two", "blue", 12.5)


func _ready() -> void:
	add(list)
	list.lines = false
	list.high = 45
	list.draw_row = _row
	list.picked.connect(func(i):
		if i >= men.size():
			return
		if pairing and men[i] != who:
			pairing = false
			g.toast.left = 0
			g.toast.queue_redraw()
			g.sheet(PairSheet.new().about(who, men[i]))
			fresh()
		elif men[i] == who:
			g.go("player", who)
		else:
			who = men[i]
			fresh())
	for t: Tap in [sort, some, pair]:
		t.face = "Head"
		add(t)
	sort.tapped.connect(func(): g.sheet(ChoiceSheet.new().about("In which order?", ORDER, SORT.find(by), func(k):
		by = SORT[k]
		list.pos = 0
		fresh(), 2)))
	some.tapped.connect(func(): g.sheet(ChoiceSheet.new().about("Which men?", LINES.map(func(x): return x[0]), line_, func(k):
		line_ = k
		list.pos = 0
		fresh())))
	pair.tapped.connect(func():
		pairing = not pairing
		if pairing:
			g.say("Now press the man you want beside %s" % who.last())
		fresh())


func open(what = null) -> void:
	pairing = false
	if what is Footballer:                                                   # straight to his own page
		who = what
		g.go.call_deferred("player", what)
	elif what is String:                                                     # "Until": those whose contract ends first
		by = BY.find(what)
		line_ = 0
		who = null
	order()
	if not men.has(who):
		who = men[0] if not men.is_empty() else null
	list.at(17, 66, wide() - 34, high() - FOOT - 66)
	list.fill(men.size(), true)
	list.show_row(maxi(0, men.find(who)))


func order() -> void:
	var only: Array = LINES[line_][1]
	var team: Array = g.c.men_of(line_ - 5) if line_ >= 5 else []
	if line_ == 6 and team.is_empty():
		g.say("Choose the second eleven on the line-up page")
	men.assign(g.c.club.men.filter(func(p): return (only.is_empty() or only.has(p.pos)) and (team.is_empty() or team.has(p))))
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


func fresh() -> void:
	order()
	if not men.has(who):
		who = men[0] if not men.is_empty() else null
	var h := high()
	list.at(17, 66, wide() - 34, h - FOOT - 66)
	list.fill(men.size(), true)
	list.chosen = men.find(who)
	sort.text = ORDER[maxi(0, SORT.find(by))]
	some.text = LINES[line_][0]
	pair.kind = "full" if pairing else "blue"
	var x := 17.0
	for t: Tap in [sort, some, pair]:
		t.at(x, h - 43, maxf(112, t.wide()), 32)
		t.queue_redraw()
		x += t.size.x + 8
	super()


func arc() -> Array:
	return ["Open %s" % who.last() if who else "", ""]


func arc_tapped() -> void:
	g.go("player", who)


func go_box() -> Rect2:
	return Rect2(wide() - 17 - 172, high() - 43, 172, 32)


## the columns, as parts of the width
func _x(k: int) -> float:
	return (wide() - 34) * [.348, .405, .540, .775, .885][k]


func _draw() -> void:
	var w := wide()
	var h := high()
	Look.fade(self, Rect2(-60, 38, w + 120, h), Look.hue(Color(0.114, 0.201, 0.272), Color(0.170, 0.186, 0.211), .80), Look.hue(Color(0.068, 0.107, 0.148), Color(0.127, 0.139, 0.157), .95))
	Look.fill(self, Rect2(17, 44, w - 34, 21), Look.hue(Color(0.040, 0.061, 0.084), Color(0.073, 0.079, 0.089), .92), 5, 3)
	Look.put(self, "%d of 36 men" % g.c.club.men.size(), 27, 54.5, 10, Look.HAZE, Look.semi())
	for k in 5:
		Look.put(self, ["Form", "Energy", "Special skills", "Contract", "Worth"][k], 17 + _x(k), 54.5, 10, Look.HAZE, Look.semi(), 1 if k == 0 else 0)
	draw_rect(Rect2(-60, h - FOOT, w + 120, FOOT + 10), Look.hue(Color(0.040, 0.061, 0.084), Color(0.073, 0.079, 0.089), .95))
	draw_line(Vector2(-60, h - FOOT), Vector2(w + 60, h - FOOT), Look.hue(Color("#425b70"), Color("#4b5057")), 1.4)


func _row(on: CanvasItem, i: int, q: Rect2) -> void:
	var c := g.c
	var p := men[i]
	var out := not p.can_play(c.w.day)
	var r := Rect2(q.position, q.size - Vector2(0, 1.6))
	var y := r.get_center().y
	Look.fade(on, r, Look.hue(Color("#4a7395"), Color("#656d79")) if not out else Look.hue(Color("#3b464f"), Color("#383a3d")), Look.hue(Color("#243f54"), Color("#353a41")) if not out else Look.hue(Color("#1e262e"), Color("#1f2123")))
	on.draw_line(r.position, Vector2(r.end.x, r.position.y), Look.hue(Color("#7ea2bf"), Color("#8a919b"), .8), 1)
	Look.badge(on, Vector2(24, y), 19.5, p.rating, p.pos)
	on.draw_circle(Vector2(69, y), 20, Color.WHITE, true, -1, true)
	Look.face(on, Rect2(50.5, y - 18.5, 37, 37), p, Color("#c5d3e6"), 18.4)
	Look.put(on, p.last(), 99, y - 8, 14.8, Look.CHALK, Look.head(), 0, _x(0) - 122)
	var wd := Look.put(on, "%d years" % p.age(c.w.day), 99, y + 11, 10.2, Color("#d3e0f0"), Look.semi())
	Look.stars(on, 106 + wd, y + 11, Look.man_stars(p.rating), 10)
	if c.club.plan.xi.has(p):                                                # he plays from the start
		Look.box(on, Rect2(0, r.position.y, 3.5, r.size.y), Look.CHALK, 0)
	Look.form(on, Vector2(_x(0), y), p.form, 15)
	Look.bar(on, Rect2(_x(1), y - 3, 62, 6), p.energy / 100.0, Look.level(p.energy))
	Look.put(on, str(roundi(p.energy)), _x(1) + 70, y, 11.4, Look.CHALK, Look.semi())
	var x := _x(2)
	var m := mood(p, c)
	var signs := []
	if m[1] != Look.HAZE:                                                    # hurt, banned, for sale, unhappy
		signs.append([m[0], m[1], Look.INK])
	for k in p.knacks():
		signs.append([Footballer.KNACKS[k][0], Look.hue(Color("#111b25"), Color("#202327")), Look.CHALK])
	for s: Array in signs:
		var n := Look.width(s[0], 9.8, Look.semi()) + 13
		if x + n > _x(3) - 6:
			break
		Look.box(on, Rect2(x, y - 9.5, n, 19), s[1], 4, Look.LAMP if s[2] == Look.CHALK else s[1], 1.0)
		Look.put(on, s[0], x + n * .5, y, 9.8, s[2], Look.semi(), 1)
		x += n + 5
	Look.put(on, str(Day.year(p.until)), _x(3), y, 11.8, Look.CHALK if p.until - c.w.day >= 200 else Look.LAMP, Look.semi())
	Look.put(on, Money.text(Market.worth(p, c.w.day)), _x(4), y, 13.6, Look.CHALK, Look.head())
	if p == who:
		Look.ring(on, r.grow(-1), Color.WHITE, 2, 2)


static func mood(p: Footballer, c: Career) -> Array:
	if p.hurt > c.w.day:
		return ["Hurt %dd" % (p.hurt - c.w.day), Look.FLARE]
	if p.banned > 0:
		return ["Banned", Look.FLARE]
	if p.sale:
		return ["For sale", Look.LAMP]
	return ["Happy", Look.HAZE] if p.mood >= 62 else ["Fine", Look.HAZE] if p.mood >= 48 else ["Unsure", Look.LAMP] if p.mood >= 36 else ["Unhappy", Look.FLARE]
