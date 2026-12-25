extends Page
## All men of the club, and one of them in full.
var list := Rows.new()
var man := Figure.new()
var who: Footballer
var men: Array[Footballer] = []
var renew := Tap.new("Renew")
var sell := Tap.new("Sell")
var pack := Tap.new("", "line")
var by := 0                                                                  # what the list is ordered by
const BY := ["Player", "Age", "Plays", "Rating", "Energy", "Mood", "Until", "Worth"]


func _ready() -> void:
	add(man)
	add(list)
	list.draw_row = _row
	list.picked.connect(func(i): choose(men[i]))
	for t: Tap in [renew, sell, pack]:
		add(t)
	pack.sign_ = "pack"
	renew.tapped.connect(func(): g.sheet(TalkSheet.new().about(who)))
	sell.tapped.connect(func(): g.sheet(LeaveSheet.new().about(who)))
	pack.tapped.connect(func():
		if g.c.use_pack(who):
			g.say("%s has %d energy now" % [who.last(), roundi(who.energy)])
		else:
			g.say("No pack left. Wins bring new ones" if g.c.packs <= 0 else "He does not need it")
		g.fresh())


func open(what = null) -> void:
	if what is String:                                                       # "Until": those whose contract ends first
		by = BY.find(what)
		who = null
		what = null
	order()
	choose(what if what is Footballer and what.club == g.c.club.i else who if who and who.club == g.c.club.i else men[0])
	if what:
		list.show_row(men.find(who))


func order() -> void:
	men.assign(g.c.club.men)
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
	list.at(72, 64, 516 - 8, h - 64)
	list.fill(men.size(), true)
	list.chosen = men.find(who)
	man.at(566, h - 348, 152, 348)
	man.frame = Vector2(.33, 1.99)
	renew.at(w - 150, h - 44, 66)
	sell.at(w - 78, h - 44, 66)
	pack.say("%d" % g.c.packs)
	pack.at(w - 206, h - 44, 50)
	pack.off = g.c.packs <= 0
	super()


## nothing hides the two buttons here: the day goes on from the other pages
func arc() -> Array:
	return ["", ""]


func _draw() -> void:
	var h := high()
	var w := wide()
	draw_rect(Rect2(588, 38, w - 588 + 60, h), Color(Look.STAND, .55))
	draw_line(Vector2(588, 38), Vector2(588, h), Look.LINE, 1.5)
	var x := _x()
	for k in BY.size():
		Look.put(self, BY[k], x[k], 51, 11.5, Look.CHALK if k == by else Look.HAZE, null, [0, 2, 0, 2, 2, 0, 0, 2][k])
	draw_line(Vector2(72, 64), Vector2(580, 64), Look.THIN, 1)
	if who == null:
		return
	var c := g.c
	var l := w - 150.0
	var r := w - 12.0
	Look.put(self, who.name, l, 58, 21 if Look.width(who.name, 21, Look.head()) < r - l else 16, Look.CHALK, Look.head(), 0, r - l + 26)
	var line := "%s, %d, %s" % [Footballer.PLACE[who.pos], who.age(c.w.day), Look.nation(c.w, who)]
	Look.put(self, line, l, 77, minf(11.5, 11.5 * (r - l) / Look.width(line, 11.5)), Look.HAZE)
	var y := 97.0
	var order_ := [0, 1, 2, 3, 4, 5, 6, 8] if who.pos else [7, 0, 2, 5, 8]
	for k: int in order_:
		var v := who.s[k]
		Look.put(self, Footballer.SKILLS[k], l, y, 12.5)
		Look.bar(self, Rect2(l + 64, y - 3, 46, 6), v / 100.0)
		Look.put(self, str(roundi(v)), r, y, 13.5, Look.CHALK, Look.head(), 2)
		y += 18.5
	Look.put(self, "Rating by age", l, y + 6, 12.5, Look.CHALK, Look.semi())
	_curve(Rect2(l, y + 16, r - l, clampf(h - y - 86, 34, 60)))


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
	draw_line(Vector2(r.position.x, r.end.y - 11), Vector2(r.end.x, r.end.y - 11), Color(Look.CHALK, .3), 1)
	for q: Array in past:
		a.append(Vector2(x.call(q[0]), y.call(q[1])))
	for q: Array in next:
		b.append(Vector2(x.call(q[0]), y.call(q[1])))
	if a.size() > 1:
		draw_polyline(a, Look.CHALK, 2.2, true)
	for k in range(0, b.size() - 1, 2):
		draw_line(b[k], b[k + 1], Color(Look.CHALK, .75), 1.8, true)
	draw_circle(b[0], 4.5, Color.WHITE, true, -1, true)
	draw_circle(b[0], 3.2, Skinned.main, true, -1, true)
	for s: float in [17, clampf(floorf(now), 19, 35), 37]:
		Look.put(self, str(int(s)), x.call(s), r.end.y - 4, 9.5, Look.HAZE, null, 0 if s == 17 else 2 if s == 37 else 1)


func _x() -> Array:
	return [115, 283, 296, 366, 414, 426, 482, 577]


func _row(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := g.c
	var p := men[i]
	var x := _x()
	var y := r.position.y + r.size.y * .5
	var o := -list.position.x
	var s := Skinned.disc(c.club, p)
	Look.disc(on, Vector2(o + 92, y), 12, p.num, p.energy, s[0], s[1])
	var plays := c.club.plan.xi.has(p)
	Look.put(on, p.name, o + x[0], y, 12.5, Look.CHALK if plays or p.hurt <= c.w.day else Look.HAZE, Look.semi(), 0, 146)
	Look.put(on, str(p.age(c.w.day)), o + x[1], y, 12.5, Look.CHALK, null, 2)
	Look.put(on, Footballer.POS[p.pos], o + x[2], y, 12.5, Look.CHALK if plays else Look.HAZE)
	Look.put(on, str(roundi(p.rating)), o + x[3], y, 14.5, Look.CHALK, Look.head(), 2)
	Look.put(on, str(roundi(p.energy)), o + x[4], y, 12.5, Look.level(p.energy) if p.energy < 75 else Look.CHALK, null, 2)
	var m := mood(p, c)
	Look.put(on, m[0], o + x[5], y, 12.5, m[1], null, 0, 52)
	Look.put(on, str(Day.year(p.until)), o + x[6], y, 12.5, Look.FLARE if p.until - c.w.day < 200 else Look.HAZE)
	Look.put(on, Look.money(Market.worth(p, c.w.day)), o + x[7], y, 12.5, Look.CHALK, null, 2)


static func mood(p: Footballer, c: Career) -> Array:
	if p.hurt > c.w.day:
		return ["Hurt %dd" % (p.hurt - c.w.day), Look.FLARE]
	if p.banned > 0:
		return ["Banned", Look.FLARE]
	if p.sale:
		return ["For sale", Look.LAMP]
	return ["Happy", Look.HAZE] if p.mood >= 62 else ["Fine", Look.HAZE] if p.mood >= 48 else ["Unsure", Look.LAMP] if p.mood >= 36 else ["Unhappy", Look.FLARE]


func _gui_input(_e: InputEvent) -> void:
	pass


func _input(e: InputEvent) -> void:                                          # the heads of the columns order the list
	if not is_visible_in_tree() or not (e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT) or g.sheets.get_child_count() > 0:
		return
	var p: Vector2 = get_global_transform_with_canvas().affine_inverse() * (e.position as Vector2)
	if p.y > 40 and p.y < 64 and p.x > 100 and p.x < 584:
		var x := [115, 262, 296, 328, 376, 426, 478, 540, 600]
		for k in 8:
			if p.x >= x[k] - 8 and p.x < x[k + 1] - 8 and k != 2:
				by = k
				list.pos = 0
				get_viewport().set_input_as_handled()
				fresh()
				return
