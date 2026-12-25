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


func _ready() -> void:
	for r: Rows in [rows, right]:
		add(r)
	rows.high = 21
	rows.draw_row = _club
	right.tail = 100
	rows.picked.connect(func(i):
		if table[i] == g.c.club:
			g.go("squad")
		else:
			g.sheet(StudySheet.new().about(table[i])))
	right.picked.connect(func(i):
		if mode == 1:
			g.sheet(PlayerSheet.new().about(men[i][0])))
	add(which)
	which.tapped.connect(func(): g.sheet(ChoiceSheet.new().about("Which league?", g.c.w.leagues.map(func(l): return Tables.label(l)), league, func(k): league = k; _to_me(); fresh(), 4)))
	for k in 2:
		var t := add(Tap.new(["Matches", "Scorers"][k])) as Tap
		t.tapped.connect(func(): mode = k; _to_me(); fresh())
		modes.append(t)


class Tables:
	static func label(l: League) -> String:
		return l.land if l.level == 1 else "%s %d" % [l.land, l.level]


func open(_what = null) -> void:
	league = g.c.club.league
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
	var h := high()
	rows.at(68, 66, 420, h - 66)
	rows.fill(table.size(), true)
	rows.chosen = table.find(c.club)
	if rows.chosen * rows.high > rows.size.y - 30:
		rows.show_row(mini(table.size() - 1, rows.chosen + 3))
	which.say(Tables.label(l))
	which.at(506, 47, which.wide(), 29)
	var x := which.position.x + which.size.x + 6
	for k in 2:
		modes[k].kind = "full" if mode == k else "line"
		modes[k].at(x, 47, modes[k].wide(), 29)
		modes[k].queue_redraw()
		x += modes[k].wide() + 6
	right.at(500, 86, wide() - 500 - 8, h - 86)
	if mode == 0:
		games = l.games.slice(maxi(0, l.next - 60), l.next + 90)
		right.high = 23
		right.draw_row = _game
		if right.pos < 0:                                                    # the next matches in the middle
			var first := mini(l.next, 60)
			right.count = games.size()
			right.pos = clampf(first * 23 - 69, 0, right.most())
		right.fill(games.size(), true)
	else:
		men = []
		for k in l.clubs:
			for p in c.w.clubs[k].men:
				if p.goals + p.helps > 0:
					men.append([p, k])
		men.sort_custom(func(a, b): return a[0].goals * 100 + a[0].helps > b[0].goals * 100 + b[0].helps)
		men = men.slice(0, 40)
		right.high = 25
		right.draw_row = _scorer
		right.pos = maxf(0, right.pos)
		right.fill(men.size(), true)
	super()


func _x() -> Array:
	return [88, 108, 258, 286, 314, 342, 390, 426, 472]


func _draw() -> void:
	var x := _x()
	var l := g.c.w.leagues[league]
	Look.put(self, l.name, x[1], 53, 14, Look.CHALK, Look.head(), 0, 130)
	for k in range(2, 9):
		Look.put(self, ["Played", "W", "D", "L", "Goals", "+/−", "Points"][k - 2], x[k], 53, 11.5, Look.HAZE, null, 2)
	draw_line(Vector2(68, 65), Vector2(488, 65), Look.THIN, 1)
	draw_line(Vector2(494, 38), Vector2(494, high()), Look.LINE, 1.5)
	if mode == 0 and games.is_empty():
		Look.put(self, "The season is over", 508, 100, 12.5, Look.HAZE)


func _club(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := table[i]
	var l := g.c.w.leagues[league]
	var x := _x()
	var o := -rows.position.x
	var y := r.get_center().y
	var f := Look.bold() if c == g.c.club else Look.text_font()
	if l.up > 0 and i < l.up or l.level == 1 and i == 0:
		on.draw_rect(Rect2(1, r.position.y + 2, 3, r.size.y - 4), Look.FIT)
	elif l.down > 0 and i >= table.size() - l.down:
		on.draw_rect(Rect2(1, r.position.y + 2, 3, r.size.y - 4), Look.FLARE)
	Look.put(on, str(i + 1), o + x[0], y, 12.5, Look.CHALK, f, 1)
	Look.put(on, c.name if Look.width(c.name, 12.5, f) < 116 else c.short, o + x[1], y, 12.5, Look.CHALK, f, 0, 116)
	for k in 7:
		var s := str(c.row[k]) if k < 4 else "%d:%d" % [c.row[4], c.row[5]] if k == 4 else ("%+d" % (c.row[4] - c.row[5])).replace("-", "−") if k == 5 else str(c.row[6])
		Look.put(on, s, o + x[k + 2], y, 12.5, Look.CHALK if k == 6 else Look.HAZE, f if k == 6 else null, 2)


func _game(on: CanvasItem, i: int, r: Rect2) -> void:
	var m: PackedInt32Array = games[i]
	var w := g.c.w
	var y := r.get_center().y
	var mid := r.size.x * .5 + 26
	if i == 0 or games[i - 1][0] != m[0] or r.position.y <= 0:
		Look.put(on, Day.brief(m[0]).substr(4), 8, y, 11, Look.HAZE)
	for k in 2:
		var c := w.clubs[m[1 + k]]
		Look.put(on, c.short, mid + (-22 if k == 0 else 22), y, 12.5, Look.CHALK, Look.bold() if c == g.c.club else null, 2 if k == 0 else 0, 106)
	Look.put(on, "%d – %d" % [m[3], m[4]] if m[3] >= 0 else "v", mid, y, 12.5, Look.CHALK if m[3] >= 0 else Look.HAZE, Look.semi(), 1)


func _scorer(on: CanvasItem, i: int, r: Rect2) -> void:
	var p: Footballer = men[i][0]
	var y := r.get_center().y
	Look.put(on, str(i + 1), 16, y, 12.5, Look.HAZE, null, 1)
	Look.put(on, p.name, 34, y, 12.5, Look.CHALK, Look.bold() if p.club == g.c.club.i else Look.semi(), 0, 128)
	Look.put(on, g.c.w.clubs[men[i][1]].short, 168, y, 12.5, Look.HAZE, null, 0, 84)
	Look.put(on, str(p.goals), r.size.x - 70, y, 14, Look.CHALK, Look.head(), 2)
	Look.put(on, "%d assist%s" % [p.helps, "" if p.helps == 1 else "s"], r.size.x - 8, y, 11, Look.HAZE, null, 2)
