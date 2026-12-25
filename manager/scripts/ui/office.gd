extends Page
## Home: the next match, what the team, the scouts and the club are doing, the table and the desk.
var a := Figure.new()                                                        # a man of the home side
var b := Figure.new()                                                        # and one of the away side
var front := Control.new()
var both := Tap.new("Look at both teams", "full")
var tiles: Array[Tile] = []
var little := TableTop.new()
var stand := Ground.new()
var desk := Rows.new()
var all := Tap.new("", "bare", 11.5)
var tables := Tap.new("", "bare")
var odds := PackedFloat32Array([0, 0, 0])
var m := PackedInt32Array()
var shown := ""
var new_: Array[Dictionary] = []                                             # messages nobody has read
var star: Footballer


func _ready() -> void:
	add(a)
	add(b)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)
	for t: String in ["Line-up", "Training", "Scouts", "Club"]:
		tiles.append(add(Tile.new(t)) as Tile)
	tiles[0].tapped.connect(func(): g.go("tactics"))
	tiles[1].tapped.connect(func(): g.go("training"))
	tiles[2].tapped.connect(func(): g.go("transfers"))
	tiles[3].tapped.connect(func(): g.go("club"))
	little.alive = false
	little.eye = Vector3(-1.2, 7.6, 9.6)
	little.aim = Vector3(-1.2, .6, .4)
	little.fov = 41
	little.shape = Vector2(124, 112)
	little.self_modulate.a = 0                                               # the tile draws the picture, with round corners
	tiles[0].put_in(little)
	tiles[0].paint = func(t: Tile, r: Rect2): Look.picture(t, little.texture, r, 7)
	tiles[1].paint = _training
	tiles[2].paint = _scouts
	stand.radius = 7
	stand.at_ = Vector2(.30, .40)
	stand.near = 1.5
	tiles[3].put_in(stand)
	add(both)
	both.tapped.connect(func(): g.go("before"))
	add(desk)
	desk.high = 34
	desk.draw_row = _message
	desk.picked.connect(func(i): DeskSheet.open_(g, new_[i]))
	add(all)
	all.tapped.connect(func(): g.sheet(DeskSheet.new()))
	tables.modulate.a = 0                                                    # the table itself is the button
	add(tables)
	tables.tapped.connect(func(): g.go("tables"))


func veil() -> Array:
	return [0, 0, 0]


## where the column on the right begins
func edge() -> float:
	return wide() - 232


func middle() -> float:
	return (64 + edge() - 14) * .5


func fresh() -> void:
	var c := g.c
	var day := c.w.day
	m = c.next_match()
	odds = c.odds(m)
	var h := high()
	var x := middle()
	var top := h - 124.0                                                     # of the four pictures
	front.size = size
	both.at(x - both.wide() * .5, 197, both.wide(), 29)
	both.visible = not m.is_empty()
	var key := "%s %s" % [c.club.i, m.slice(0, 3)]
	star = _star(c.club)
	if key != shown:
		shown = key
		if m.is_empty():
			a.wear(star, c.w, c.club.home_kit)
			b.visible = false
		else:
			var one := c.w.clubs[m[1]]
			var two := c.w.clubs[m[2]]
			a.wear(_star(one), c.w, one.home_kit)
			b.wear(_star(two), c.w, Kits.away(one, two))
			b.visible = true
	a.at(x - 176 - 89, top - 228, 178, 236)
	b.at(x + 176 - 89, top - 228, 178, 236)
	for f: Figure in [a, b]:
		f.frame = Vector2(.62, 1.985)
	a.turn_to = .34
	b.turn_to = -.34
	var w := (edge() - 24 - 76) / 4.0
	for k in 4:
		tiles[k].at(76 + k * w, top, w - 8, 112)
	little.at(0, 0, w - 8, 112)
	stand.size = Vector2(w - 8, 112)
	_say_tiles()
	new_.assign(c.desk.filter(func(q): return not q.seen))
	var n := mini(2, new_.size())
	desk.at(edge() - 4, 172, 232, n * 34)
	desk.fill(n)
	all.say("All %d" % c.desk.size() if new_.size() > 2 or not new_.is_empty() and c.desk.size() > new_.size() else "%d message%s" % [c.desk.size(), "" if c.desk.size() == 1 else "s"])
	all.at(wide() - 14 - all.wide() + all.pad, 145, all.wide(), 28)
	all.visible = not c.desk.is_empty()
	tables.at(edge(), 46, 218, 98)
	front.queue_redraw()
	super()


## what is going on, in four words each
func _say_tiles() -> void:
	var c := g.c
	var day := c.w.day
	var xi := c.club.plan.xi
	var tired := xi.filter(func(p): return p and p.energy < 68)
	var gone := c.club.men.filter(func(p): return not p.can_play(day) and p.rating > c.club.level - 6)
	if not tired.is_empty():
		tiles[0].say("%s is tired" % tired[0].last() if tired.size() == 1 else "%s men are tired" % Look.count(tired.size()), Look.LAMP)
	elif not gone.is_empty():
		tiles[0].say("%s is out" % gone[0].last() if gone.size() == 1 else "%s men are out" % Look.count(gone.size()), Look.LAMP)
	else:
		tiles[0].say("Energy %d, all fit" % roundi(c.eleven_energy()), Look.FIT)
	var places := PackedVector2Array(c.club.plan.places().map(func(q): return Vector2(q[1], q[2])))
	if little.texture == null:
		get_tree().create_timer(.1).timeout.connect(tiles[0].queue_redraw)
	little.show_men(xi, places, [c.club.home_kit, Kits.keeper(c.club.home_kit, c.club.away_kit, 0)], c.w)
	var s: Array = c.plan_day(day)
	tiles[1].say("Match day" if s.is_empty() else "Today: %s" % s[0].to_lower())
	var home := c.scouts.filter(func(s): return not s.seen)
	var out := c.scouts.filter(func(s): return s.until > day)
	if not home.is_empty():
		tiles[2].say("%s found" % Career.many(home[0].task.plays, home[0].found.size()), Look.FIT)
	elif not out.is_empty():
		tiles[2].say("%s is back in %d day%s" % ["Scout", out[0].until - day, "" if out[0].until - day == 1 else "s"])
	else:
		tiles[2].say("Send a scout")
	if not c.works.is_empty():
		var q: Dictionary = c.works[0]
		tiles[3].say("%s ready in %d day%s" % ["Stand" if q.what == "stadium" else Career.HOUSES[q.what][0], q.until - day, "" if q.until - day == 1 else "s"])
	else:
		tiles[3].say("The board is happy" if c.trust > 66 else "The board waits" if c.trust > 40 else "The board is worried", Look.HAZE if c.trust > 40 else Look.LAMP)


## the man on the poster: the best field player who can play
func _star(c: Club) -> Footballer:
	var best: Footballer = null
	for p in c.men:
		if p.pos != 0 and p.hurt <= g.c.w.day and (best == null or p.rating > best.rating):
			best = p
	return best


func _training(t: Tile, r: Rect2) -> void:
	Look.fade(t, r, Color("#5a9b47"), Color("#1f4c25"), 7)
	Look.breath(t, Rect2(r.size.x * .18, r.size.y * .72, r.size.x * .7, 34), .55)
	var s: Array = g.c.plan_day(g.c.w.day)
	var what: String = s[0] if not s.is_empty() else "Attack"
	var man := SessionCard.model(g.c, what)
	if man:
		var pic := Studio.act(man, SessionCard.LOOKS[what][2])
		var h := r.size.y * 1.13
		Look.picture(t, pic, Rect2(r.size.x * .54 - h * .4, -r.size.y * .17, h * .8, h))


func _scouts(t: Tile, r: Rect2) -> void:
	var men := _found()
	for k in mini(2, men.size()):
		var z := minf(r.size.x * .40, 50)
		var turn := [-.12, .10][k] as float
		t.draw_set_transform(Vector2(r.size.x * [.30, .69][k], 36 - k * 2), turn)
		Look.box(t, Rect2(-z * .5 - 3, -z * .5 - 3, z + 6, z + 6), Look.CHALK, 2)
		Look.face(t, Rect2(-z * .5, -z * .5, z, z), men[k], Color("#b9c6d6"), 1)
		t.draw_set_transform(Vector2.ZERO)


var _looked := [-1, []]


## whom the scouts have found, or two men he could buy
func _found() -> Array:
	var c := g.c
	for s in c.scouts:
		if s.found.size() > 1:
			return s.found.filter(func(p): return p.club != c.club.i)
	if _looked[0] != c.w.day:
		var some := []
		for p in c.w.men:
			if p.club >= 0 and p.club != c.club.i and p.years(c.w.day) < 25 and p.top > c.club.level + 1 and absf(p.rating - c.club.level) < 6:
				some.append(p)
		some.sort_custom(func(p, q): return p.top > q.top)
		_looked = [c.w.day, some.slice(0, 2)]
	return _looked[1]


func _draw() -> void:
	var h := high()
	var w := wide()
	var e := edge()
	Look.fade(self, Rect2(-60, 0, 190, h), Color(Look.NIGHT, .45), Color(Look.NIGHT, 0), 0, true)
	Look.fade(self, Rect2(e - 150, 0, 130, h), Color(Look.NIGHT, 0), Color(Look.NIGHT, .95), 0, true)
	draw_rect(Rect2(e - 20, 0, w - e + 80, h), Color(Look.NIGHT, .95))


func _front() -> void:
	var c := g.c
	var h := high()
	var e := edge()
	var x := middle()
	var top := h - 124.0
	Look.fade(front, Rect2(-60, top - 52, e + 60, 60), Color(Look.NIGHT, 0), Color(Look.NIGHT, .96))
	front.draw_rect(Rect2(-60, top + 8, e + 60, h), Color(Look.NIGHT, .96))
	if m.is_empty():
		Look.breath(front, Rect2(x - 190, 40, 380, 170), .7)
		Look.put(front, "No match in the list", x, 72, 12.5, Look.CHALK, null, 1)
		Look.put(front, "The season is over", x, 100, 30, Look.CHALK, Look.head(), 1)
		Look.put(front, "New matches come on %s" % Day.date(Day.next(c.league().start[0] - (1 if c.league().start[0] > 1 else 0), 1, c.w.day)), x, 128, 12.5, Look.CHALK, null, 1)
	else:
		var home := c.w.clubs[m[1]]
		var away := c.w.clubs[m[2]]
		var mine := m[1] == c.club.i
		var days := m[0] - c.w.day
		Look.breath(front, Rect2(x - 185, 26, 370, 212), .74)
		Look.put(front, "%s, %s" % ["Today" if days == 0 else "Tomorrow" if days == 1 else Day.full(m[0]), League.hour(m)], x, 65, 12.5, Look.CHALK, Look.semi(), 1)
		for k in 2:
			var club: Club = away if k else home
			var s := ("v " if k else "") + club.name
			if Look.width(s, 25, Look.head()) > 226:
				s = ("v " if k else "") + club.short
			var z := 33.0
			while Look.width(s, z, Look.head()) > 226 and z > 18:
				z -= 1
			Look.put(front, s, x, 94 + 34 * k, z, Look.CHALK, Look.head(), 1)
		var r := Rect2(x - 106, 156, 212, 7)
		var p := [odds[0], odds[1], odds[2]] if mine else [odds[2], odds[1], odds[0]]
		var at := r.position.x
		for k in 3:
			var col: Color = [Color(home.home_kit[0]), Color("#a9b8cb"), Color(Kits.away(home, away)[0])][k]
			if k != 1 and Look.far(col, Color("#a9b8cb")) < .45:
				col = Color(home.home_kit[4]) if k == 0 else Color(away.home_kit[4])
			Look.fill(front, Rect2(at, r.position.y, r.size.x * p[k], r.size.y), col, 2.5, 9 if k == 0 else 6 if k == 2 else 0)
			at += r.size.x * p[k]
		Look.put(front, "My model gives you %d%% to win" % roundi(odds[0] * 100), x, 178, 12.2, Look.CHALK, Look.semi(), 1)
	_column()


## the table, and the desk or the next matches
func _column() -> void:
	var c := g.c
	var x := edge()
	var r := wide() - 14
	var l := c.league()
	Look.put(front, l.name if l.land in ["England", "Spain", "Germany", "Italy", "France"] else "%s, %s" % [l.land, l.name], x, 56, 15.5, Look.CHALK, Look.head(), 0, r - x)
	var t := l.table(c.w)
	var me := t.find(c.club)
	var from := clampi(me - 1, 0, maxi(0, t.size() - 4)) if me > 2 else 0
	for k in 4:
		if from + k >= t.size():
			break
		var q := t[from + k]
		var y := 77.0 + k * 20
		var f := Look.bold() if q == c.club else Look.text_font()
		if q == c.club:
			Look.box(front, Rect2(x - 7, y - 9.6, r - x + 14, 19.2), Color(Skinned.main, .34), 4)
		Look.put(front, str(from + k + 1), x + 6, y, 12.2, Look.CHALK, f, 1)
		Look.put(front, q.short, x + 24, y, 12.2, Look.CHALK, f, 0, 110)
		Look.put(front, str(q.row[0]), r - 34, y, 12.2, Look.HAZE, null, 2)
		Look.put(front, str(q.row[6]), r, y, 12.2, Look.CHALK, Look.bold(), 2)
	if not new_.is_empty():
		Look.put(front, "On your desk", x, 159, 15.5, Look.CHALK, Look.head())
		return
	Look.put(front, "Next", x, 159, 15.5, Look.CHALK, Look.head())
	var next := l.of(c.club.i)
	for k in mini(3, next.size()):
		var g_ := next[k]
		var y := 181.0 + k * 21
		var p := Day.parts(g_[0])
		Look.put(front, "%d %s" % [p[2], Day.MONTHS[p[1] - 1].left(3)], x, y, 12.2, Look.HAZE)
		Look.put(front, g.other(g_).short, x + 54, y, 12.2, Look.CHALK, Look.semi(), 0, 104)
		Look.put(front, "home" if g_[1] == c.club.i else "away", r, y, 12.2, Look.HAZE, null, 2)
	if next.is_empty():
		Look.put(front, "Nothing until the summer", x, 181, 12.2, Look.HAZE)


func _message(on: CanvasItem, i: int, r: Rect2) -> void:
	DeskSheet.draw_message(on, new_[i], r, g.c, true)
