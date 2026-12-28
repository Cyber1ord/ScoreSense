extends Page
## Tables, matches and scorers of every league.
var league := -1
var mode := 0
var by := 0
var rows := Rows.new()
var right := Rows.new()
var which := Tap.new("")
var modes: Array[Tap] = []
var table: Array[Club] = []
var games := []
var men := []
var abroad := {}                                                             # who would play abroad if the season ended today: Cup.earned
const PLACES := {1: ["Champions League", "#3f8fe0"], 2: ["Europa League", "#f08a2c"], 3: ["Conference", "#35b56a"], 11: ["Libertadores", "#3f8fe0"], 110: ["Its qualifiers", "#7cc4e8"], 12: ["Sudamericana", "#f08a2c"],
	13: ["Champions League", "#3f8fe0"], 14: ["Confederation Cup", "#f08a2c"]}


func _ready() -> void:
	for r: Rows in [rows, right]:
		add(r)
		r.lines = false
	rows.high = 22
	rows.draw_row = _club
	right.tail = 100
	rows.picked.connect(func(i):
		if table[i] == g.c.club:
			g.go("squad")
		else:
			g.sheet(StudySheet.new().about(table[i])))
	right.picked.connect(func(i):
		if mode == 1 or mode == 2:
			g.sheet(PlayerSheet.new().about(men[i][0])))
	add(which)
	which.tapped.connect(func(): g.sheet(ChoiceSheet.new().about("Which league?", g.c.w.leagues.filter(func(l): return l.level < 9).map(func(l): return Tables.label(l)), league, func(k): league = k; _to_me(); fresh(), 4)))
	for k in 4:
		var t := add(Tap.new(["Matches", "Boot", "Glove", "Awards"][k])) as Tap
		t.pad = 8
		t.tapped.connect(func(): mode = k; _to_me(); fresh())
		modes.append(t)


class Tables:
	static func label(l: League) -> String:
		return l.land if l.level == 1 else "%s %d" % [l.land, l.level]


func veil() -> Array:
	return [.97, .97, .97]


func open(what = null) -> void:
	league = g.c.club.league
	if what is int:
		mode = what
	_to_me()


func _to_me() -> void:
	rows.pos = 0
	right.pos = -1


func fresh() -> void:
	var c := g.c
	if league < 0:
		league = c.club.league
	var l := c.w.leagues[league]
	table = l.table(c.w)
	abroad = Cup.earned(c.w, l.land) if l.level == 1 else {}
	var h := high()
	rows.at(68, 66, 420, h - 66 - 26)
	rows.fill(table.size(), true)
	rows.chosen = table.find(c.club)
	if rows.chosen * rows.high > rows.size.y - 30:
		rows.show_row(mini(table.size() - 1, rows.chosen + 3))
	which.say(Tables.label(l))
	which.at(506, 47, which.wide(), 29)
	var x := which.position.x + which.size.x + 6
	for k in 4:
		modes[k].kind = "full" if mode == k else "line"
		modes[k].at(x, 47, modes[k].wide(), 29)
		modes[k].queue_redraw()
		x += modes[k].wide() + 4
	right.at(500, 86, wide() - 500 - 8, h - 86)
	right.tail = 64
	if mode == 0:
		games = l.games.slice(maxi(0, l.next - 60), l.next + 90)
		right.high = 26
		right.draw_row = _game
		if right.pos < 0:                                                    # the next matches in the middle
			var first := mini(l.next, 60)
			right.count = games.size()
			right.pos = clampf(first * 26 - 78, 0, right.most())
		right.fill(games.size(), true)
	elif mode == 2:
		men = Awards.gloves(c.w, l)
		right.high = 46
		right.draw_row = _keeper
		right.pos = maxf(0, right.pos)
		right.fill(men.size(), true)
	elif mode == 3:
		men = c.awards.won.duplicate()
		men.reverse()
		right.high = 46
		right.draw_row = _prize
		right.pos = maxf(0, right.pos)
		right.fill(men.size(), true)
	else:
		men = []
		for k in l.clubs:
			for p in c.w.clubs[k].men:
				if p.goals + p.helps > 0:
					men.append([p, k])
		men.sort_custom(func(a, b): return a[0].goals * 100 + a[0].helps > b[0].goals * 100 + b[0].helps)
		men = men.slice(0, 40)
		right.high = 46
		right.draw_row = _scorer
		right.pos = maxf(0, right.pos)
		right.fill(men.size(), true)
	super()


func _x() -> Array:
	return [88, 124, 262, 290, 318, 346, 392, 428, 474]


func _draw() -> void:
	Look.ground(self, Rect2(-60, 38, wide() + 160, high()))
	var x := _x()
	var l := g.c.w.leagues[league]
	Look.put(self, l.name, 78, 53, 16, Look.CHALK, Look.head(), 0, 150)
	for k in range(2, 9):
		Look.put(self, ["Played", "W", "D", "L", "Goals", "+/−", "Points"][k - 2], x[k], 54, 10.8, Look.HAZE, null, 2)
	x[0] = 78                                                                # what the colours mean, under the table
	var y := high() - 13
	for k: Array in zones(g.c.w, l):
		Look.box(self, Rect2(x[0], y - 5, 10, 10), k[0], 3)
		x[0] += 16 + Look.put(self, k[1], x[0] + 15, y, 11.2, Look.CHALK) + 18
	if mode == 0 and games.is_empty():
		Look.put(self, "The season is over", 508, 100, 12.5, Look.HAZE)
	if mode == 3 and men.is_empty():
		Look.lines(self, "On the first day of every month the player and the manager of the month are chosen. At the end of the season come the Golden Boot, the Golden Glove and the others.", 508, 104, wide() - 530, 12.5, Look.HAZE)


## what is at stake in this league: [colour, in words]
static func zones(w: World, l: League) -> Array:
	var out := []
	var other := func(step: int) -> String:
		for k in w.leagues:
			if k.land == l.land and k.level == l.level + step:
				return k.name
		return ""
	var goes := {"": [1, 2, 3], Cup.SOUTH: [11, 110, 12], Cup.AFRICA: [13, 14]}
	var land_ := Cup.part(l.land)
	if l.level == 1 and (land_ or Cup.PLACES.has(l.land)):
		for k: int in goes[land_]:
			if land_ or Cup.PLACES[l.land][k - 1] > 0:
				out.append([Color(PLACES[k][1]), PLACES[k][0]])
	elif l.level == 1:
		out.append([Look.FIT, "Champions"])
	elif Cup.play_places(l):
		out.append([Look.FIT, "First %d go up" % (l.up - 1) if l.up > 2 else "The first goes up"])
		out.append([Look.LAMP, "%d to %d play for one more place" % [l.up, l.up + 3]])
	elif l.up > 0:
		out.append([Look.FIT, "First %d go up to the %s" % [l.up, other.call(-1)] if l.up > 1 else "The first goes up to the %s" % other.call(-1)])
	if l.down > 0:
		out.append([Look.FLARE, "Go down" if out.size() > 2 else "Last %d go down%s" % [l.down, " to " + other.call(1) if other.call(1) else ""]])
	return out


func _club(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := table[i]
	var l := g.c.w.leagues[league]
	var x := _x()
	var o := -rows.position.x
	var y := r.get_center().y
	var mine := c == g.c.club
	var f := Look.bold() if mine else Look.semi()
	var b := Rect2(4, r.position.y + 1, r.size.x - 10, r.size.y - 2)
	Look.box(on, b, Skinned.main if mine else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .72 if i % 2 == 0 else .42), 4)
	var ink := Skinned.ink if mine else Look.CHALK
	var pale := Color(ink, .82) if mine else Look.HAZE
	var zone := Color.TRANSPARENT                                             # who goes up is green, who goes down red: the whole line, and his place in a box
	var play := Cup.play_places(l)
	if play and i >= play[0] and i < play[1]:
		zone = Look.LAMP
	elif l.up > 0 and i < l.up or l.level == 1 and i == 0:
		zone = Look.FIT
	elif l.down > 0 and i >= table.size() - l.down:
		zone = Look.FLARE
	if abroad.has(c.i):
		var to: Array = abroad[c.i]
		zone = Color(PLACES[110 if to[0] == 11 and not to[2] else to[0]][1])
	elif not abroad.is_empty() and i == 0:
		zone = Color.TRANSPARENT
	if zone.a > 0:
		if not mine:
			Look.box(on, b, Color(zone, .16), 4)
		Look.box(on, Rect2(o + x[0] - 12, y - 10, 24, 20), zone, 4)
	Look.put(on, str(i + 1), o + x[0], y, 13, Look.INK if zone.a > 0 else ink, Look.head(), 1)
	Look.shirt(on, c, Vector2(o + 110, y), 17)
	Look.put(on, c.name if Look.width(c.name, 12.2, f) < 108 else c.short, o + x[1], y, 12.2, ink, f, 0, 110)
	for k in 7:
		var s := str(c.row[k]) if k < 4 else "%d:%d" % [c.row[4], c.row[5]] if k == 4 else ("%+d" % (c.row[4] - c.row[5])).replace("-", "−") if k == 5 else str(c.row[6])
		Look.put(on, s, o + x[k + 2], y, 14 if k == 6 else 12, ink if k == 6 else pale, Look.head() if k == 6 else null, 2)


func _game(on: CanvasItem, i: int, r: Rect2) -> void:
	var m: PackedInt32Array = games[i]
	var w := g.c.w
	var y := r.get_center().y
	var mid := r.size.x * .5 + 22
	var mine: bool = m[1] == g.c.club.i or m[2] == g.c.club.i
	Look.box(on, Rect2(2, r.position.y + 1.5, r.size.x - 8, r.size.y - 3), Color(Skinned.main, .85) if mine else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .62), 4)
	var ink := Skinned.ink if mine else Look.CHALK
	if i == 0 or games[i - 1][0] != m[0] or r.position.y <= 0:
		Look.put(on, Day.brief(m[0]).substr(4), 10, y, 11, Color(ink, .85) if mine else Look.HAZE)
	for k in 2:
		var c := w.clubs[m[1 + k]]
		var s := -1.0 if k == 0 else 1.0
		Look.shirt(on, c, Vector2(mid + s * 34, y), 17, k == 1 and Kits.away(w.clubs[m[1]], c) != c.home_kit)
		Look.put(on, c.short, mid + s * 48, y, 12.2, ink, Look.bold() if c == g.c.club else Look.semi(), 2 if k == 0 else 0, 88)
	if m[3] >= 0:
		Look.box(on, Rect2(mid - 21, y - 9, 42, 18), Look.CHALK, 3)
		Look.put(on, "%d – %d" % [m[3], m[4]], mid, y, 12.6, Look.INK, Look.head(), 1)
	else:
		Look.put(on, League.hour(m), mid, y, 11, Color(ink, .85) if mine else Look.HAZE, Look.semi(), 1)


func _scorer(on: CanvasItem, i: int, r: Rect2) -> void:
	var p: Footballer = men[i][0]
	var y := r.get_center().y
	var mine: bool = p.club == g.c.club.i
	Look.box(on, Rect2(2, r.position.y + 2, r.size.x - 8, r.size.y - 4), Color(Skinned.main, .85) if mine else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .72), 5)
	var ink := Skinned.ink if mine else Look.CHALK
	Look.put(on, str(i + 1), 18, y, 14, ink, Look.head(), 1)
	Look.face(on, Rect2(32, r.position.y + 2, 42, 42), p, Color(0.470, 0.550, 0.670, .25), 0)
	Look.put(on, Look.called(p, 128, 12.6, Look.bold()), 82, y - 8, 12.6, ink, Look.bold(), 0, 130)
	Look.flag(on, Look.nation(g.c.w, p), 82, y + 9, 14)
	Look.put(on, g.c.w.clubs[men[i][1]].short, 101, y + 9, 11, Color(ink, .85) if mine else Look.HAZE, null, 0, 110)
	Look.put(on, str(p.goals), r.size.x - 84, y - 5, 19, ink, Look.head(), 1)
	Look.put(on, "goal" if p.goals == 1 else "goals", r.size.x - 84, y + 12, 9.8, Color(ink, .85) if mine else Look.HAZE, null, 1)
	Look.put(on, str(p.helps), r.size.x - 36, y - 5, 16, ink, Look.head(), 1)
	Look.put(on, "assist" if p.helps == 1 else "assists", r.size.x - 36, y + 12, 9.8, Color(ink, .85) if mine else Look.HAZE, null, 1)


## a keeper in the race for the Golden Glove
func _keeper(on: CanvasItem, i: int, r: Rect2) -> void:
	var p: Footballer = men[i][0]
	var y := r.get_center().y
	var mine: bool = p.club == g.c.club.i
	Look.box(on, Rect2(2, r.position.y + 2, r.size.x - 8, r.size.y - 4), Color(Skinned.main, .85) if mine else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .72), 5)
	var ink := Skinned.ink if mine else Look.CHALK
	Look.put(on, str(i + 1), 18, y, 14, ink, Look.head(), 1)
	Look.face(on, Rect2(32, r.position.y + 2, 42, 42), p, Color(0.470, 0.550, 0.670, .25), 0)
	Look.put(on, Look.called(p, 128, 12.6, Look.bold()), 82, y - 8, 12.6, ink, Look.bold(), 0, 130)
	Look.flag(on, Look.nation(g.c.w, p), 82, y + 9, 14)
	Look.put(on, g.c.w.clubs[p.club].short, 101, y + 9, 11, Color(ink, .85) if mine else Look.HAZE, null, 0, 110)
	Look.put(on, str(men[i][1]), r.size.x - 90, y - 5, 19, ink, Look.head(), 1)
	Look.put(on, "clean sheets", r.size.x - 90, y + 12, 9.4, Color(ink, .85) if mine else Look.HAZE, null, 1)
	Look.put(on, str(men[i][2]), r.size.x - 32, y - 5, 16, ink, Look.head(), 1)
	Look.put(on, "against", r.size.x - 32, y + 12, 9.4, Color(ink, .85) if mine else Look.HAZE, null, 1)


## a prize that has been given
func _prize(on: CanvasItem, i: int, r: Rect2) -> void:
	var q: Dictionary = men[i]
	var y := r.get_center().y
	Look.box(on, Rect2(2, r.position.y + 2, r.size.x - 8, r.size.y - 4), Color(Skinned.main, .85) if q.mine else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .72), 5)
	var ink := Skinned.ink if q.mine else Look.CHALK
	on.draw_texture_rect(Look.icon({"boot": "shoot", "glove": "hold", "month": "star", "boss": "tactics"}.get(q.kind, "cup")), Rect2(13, y - 11, 22, 22), false, Look.LAMP if not q.mine else Skinned.ink)
	Look.put(on, Awards.NAMES[q.kind], 46, y - 9, 11, Color(ink, .85) if q.mine else Look.LAMP, Look.semi(), 0, 160)
	Look.put(on, Day.date(q.day), r.size.x - 14, y - 9, 10.6, Color(ink, .8) if q.mine else Look.HAZE, null, 2)
	var x := 46.0 + Look.put(on, q.name, 46, y + 8, 13.2, ink, Look.bold(), 0, 110)
	Look.put(on, "%s%s" % [q.club + ", " if q.id >= 0 else "", q.text], x + 7, y + 8.5, 10.8, Color(ink, .85) if q.mine else Look.HAZE, null, 0, r.size.x - x - 18)
