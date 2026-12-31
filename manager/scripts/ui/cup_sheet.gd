class_name CupSheet extends Sheet
## One round of a cup: the table of Europe, all pairings with their results, or the draw, ball by ball.
var cup: Cup
var at := 0
var show := false                                                            # the draw: they come one after the other
var came := 0.0
var list := Rows.new()
var games: Array = []
var chips: Array[Tap] = []
var shooters := false                                                       # the list of who has scored in this cup


func about(c: Cup, r: int, draw_ := false) -> CupSheet:
	cup = c
	at = clampi(r, 0, c.rounds.size() - 1)
	show = draw_ and not c.rounds[at].table
	return self


func build() -> void:
	centre(minf(640, size.x - 40), minf(size.y - 20, 360))
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	add(list)
	list.lines = false
	list.draw_row = _row
	_round(at)


func _round(k: int) -> void:
	at = k
	var r := cup.rounds[at]
	title = "%s%s" % [cup.name, ": the draw for the %s" % r.name.to_lower() if show else ""]
	for t in chips:
		t.queue_free()
	chips.clear()
	var x := box.position.x + 16
	if not show:
		for i in cup.rounds.size():
			if cup.rounds[i].drawn:
				var t := add(Tap.new("Groups" if cup.rounds[i].has("groups") else "Table" if cup.rounds[i].table else cup.rounds[i].name, "full" if i == at and not shooters else "line", 11).at(x, box.position.y + 44, 10, 26)) as Tap
				t.pad = 9
				t.at(x, box.position.y + 44, t.wide(), 26)
				x += t.wide() + 6
				t.tapped.connect(func(): shooters = false; _round(i))
				chips.append(t)
		var s := add(Tap.new("Scorers", "full" if shooters else "line", 11).at(x, box.position.y + 44, 10, 26)) as Tap
		s.pad = 9
		s.at(x, box.position.y + 44, s.wide(), 26)
		s.tapped.connect(func(): shooters = true; _round(at))
		chips.append(s)
	list.at(box.position.x + 14, box.position.y + 78, box.size.x - 28, box.size.y - 90)
	if show:
		list.at(box.position.x + 14, box.position.y + 48, box.size.x - 28, box.size.y - 60)
	if shooters:
		games = CupSheet.boot(g.c.w, cup)
		list.columns = 1
		list.high = 25
		list.fill(games.size())
	elif r.has("groups"):                                                    # his own group first
		games = range(r.groups.size())
		var mine := cup.group_of(g.c.club.i)
		if mine > 0:
			games.erase(mine)
			games.push_front(mine)
		list.columns = 2
		list.high = 125
		list.fill(games.size())
	elif r.table:
		games = cup.order(g.c.w)
		list.columns = 1
		list.high = 23
		list.fill(games.size())
		list.show_row(mini(games.size() - 1, games.find(g.c.club.i) + 4))
	else:
		games = r.games.filter(func(m): return m[Cup.LEG] != 2)
		if show:                                                             # his own comes at the end of the first few, for the tension
			var mine := games.filter(func(m): return m[1] == g.c.club.i or m[2] == g.c.club.i)
			for m in mine:
				games.erase(m)
				games.insert(mini(games.size(), 5), m)
		else:
			games.sort_custom(func(a, b): return _me(a) and not _me(b) or _me(a) == _me(b) and a[0] < b[0])
		list.columns = 1 if games.size() < 8 else 2
		list.high = 30 if games.size() > 8 else 38
		list.fill(games.size())
	queue_redraw()


## who has scored in this cup, the best first: [player, goals, assists, matches]
static func boot(w: World, c: Cup) -> Array:
	var out := []
	for i: int in c.clubs:
		for p: Footballer in w.clubs[i].men:
			var x: Array = p.per.get(c.name, [0, 0, 0])
			if x[1] + x[2] > 0:
				out.append([p, x[1], x[2], x[0]])
	out.sort_custom(func(a, b): return a[1] * 100 + a[2] > b[1] * 100 + b[2])
	return out.slice(0, 40)


func _me(m: PackedInt32Array) -> bool:
	return m[1] == g.c.club.i or m[2] == g.c.club.i


func _process(dt: float) -> void:
	if show and came < games.size() * .45 + 1:
		came += dt
		list.queue_redraw()


func _row(on: CanvasItem, i: int, r: Rect2) -> void:
	var w := g.c.w
	var y := r.get_center().y
	if shooters:
		var q: Array = games[i]
		var his := w.clubs[q[0].club]
		var own := his == g.c.club
		Look.box(on, Rect2(r.position + Vector2(0, 1), r.size - Vector2(4, 2)), Skinned.main if own else Look.hue(Color(0.189, 0.305, 0.400), Color(0.255, 0.277, 0.310), .75), 4)
		var pen := Skinned.ink if own else Look.CHALK
		Look.put(on, str(i + 1), 20, y, 12, pen, Look.head(), 1)
		Look.shirt(on, his, Vector2(46, y), 16)
		Look.put(on, q[0].name, 62, y, 12, pen, Look.semi(), 0, 190)
		Look.put(on, his.short, 262, y, 11, pen if own else Look.HAZE, null, 0, 120)
		for k in 3:
			Look.put(on, "%d %s%s" % [q[[3, 2, 1][k]], ["match", "assist", "goal"][k], "" if q[[3, 2, 1][k]] == 1 else ["es", "s", "s"][k]], r.size.x - [168, 88, 16][k], y, 11 if k < 2 else 12.5, pen if k == 2 or own else Look.HAZE, Look.semi(), 2)
		return
	if cup.rounds[at].has("groups"):
		_group(on, games[i], r)
		return
	if cup.rounds[at].table:
		var c := w.clubs[games[i]]
		var v: PackedInt32Array = cup.rows()[games[i]]
		var mine := c == g.c.club
		var b := Rect2(r.position + Vector2(0, 1), r.size - Vector2(4, 2))
		Look.box(on, b, Skinned.main if mine else Look.hue(Color(0.189, 0.305, 0.400), Color(0.255, 0.277, 0.310), .75) if i < 24 else Look.hue(Color(0.113, 0.183, 0.240), Color(0.153, 0.166, 0.186), .75), 4)
		var ink := Skinned.ink if mine else Look.CHALK
		on.draw_rect(Rect2(b.position, Vector2(4, b.size.y)), Look.FIT if i < 8 else Look.LAMP if i < 24 else Look.FLARE)
		Look.put(on, str(i + 1), 24, y, 12.5, ink, Look.head(), 1)
		Look.shirt(on, c, Vector2(50, y), 16)
		Look.put(on, c.name, 66, y, 12, ink, Look.semi(), 0, 210)
		for k in 4:
			Look.put(on, [str(v[0]), "%d-%d-%d" % [v[1], v[2], v[3]], "%d:%d" % [v[4], v[5]], str(v[6])][k], r.size.x - [210, 142, 74, 18][k], y, 12 if k < 3 else 13.5, ink if k == 3 or mine else Look.HAZE, Look.semi() if k < 3 else Look.head(), 2)
		return
	var m: PackedInt32Array = games[i]
	var t := clampf((came - i * .45) / .3, 0, 1) if show else 1.0
	if t <= 0:
		return
	var mine := _me(m)
	var b := Rect2(r.position + Vector2(2, 2 + (1 - t) * 10), r.size - Vector2(6, 4))
	Look.box(on, b, Color(Skinned.main, t) if mine else Look.hue(Color(0.189, 0.305, 0.400), Color(0.255, 0.277, 0.310), .78 * t), 5)
	var ink := Color(Skinned.ink if mine else Look.CHALK, t)
	var mid := b.get_center()
	var z := 12.2 if list.columns == 1 else 11.2
	var win := cup.through(_last(m))
	for k in 2:
		var c := w.clubs[m[1 + k]]
		var side := -1.0 if k == 0 else 1.0
		Look.shirt(on, c, Vector2(mid.x + side * (b.size.x * .5 - 14), mid.y), 16)
		Look.put(on, c.short, mid.x + side * 34, mid.y, z, ink if win < 0 or win == c.i else Color(ink, .55 * t), Look.bold() if win == c.i else Look.semi(), 2 if k == 0 else 0, b.size.x * .5 - 62)
	var two := _last(m)
	if m[3] < 0:
		Look.put(on, Day.date(m[0]), mid.x, mid.y, 10.6, Color(ink, .85 * t), null, 1)
	elif two != m:                                                           # both matches: the sum
		var h := m[3] + maxi(0, two[4])
		var a := m[4] + maxi(0, two[3])
		Look.put(on, "%d–%d" % [h, a], mid.x, mid.y - (4 if list.columns == 1 else 0), 14, ink, Look.head(), 1)
	else:
		Look.put(on, "%d–%d%s" % [m[3], m[4], ["", " aet", " p"][m[Cup.HOW]]], mid.x, mid.y, 13.5, ink, Look.head(), 1)


## four clubs: played, the goals and the points; the green ones go through
func _group(on: CanvasItem, k: int, r: Rect2) -> void:
	var w := g.c.w
	var b := Rect2(r.position + Vector2(2, 3), r.size - Vector2(8, 8))
	Look.box(on, b, Look.hue(Color(0.113, 0.183, 0.240), Color(0.153, 0.166, 0.186), .85), 6)
	Look.put(on, "Group %s" % char(65 + k), b.position.x + 10, b.position.y + 13, 13, Look.CHALK, Look.head())
	for x: Array in [["Played", 98], ["Goals", 58], ["Points", 18]]:
		Look.put(on, x[0], b.end.x - x[1], b.position.y + 13, 9.6, Look.HAZE, null, 1)
	var t := cup.group(w, k)
	for j in t.size():
		var c := w.clubs[t[j]]
		var v: PackedInt32Array = cup.rows()[t[j]]
		var mine := c == g.c.club
		var q := Rect2(b.position.x + 4, b.position.y + 25 + j * 22.6, b.size.x - 8, 20.6)
		Look.box(on, q, Skinned.main if mine else Look.hue(Color(0.189, 0.305, 0.400), Color(0.255, 0.277, 0.310), .75), 4)
		on.draw_rect(Rect2(q.position, Vector2(3.5, q.size.y)), Look.FIT if j < 2 else Look.LAMP if j == 2 and cup.rank == 11 else Look.FLARE)
		var ink := Skinned.ink if mine else Look.CHALK
		var m := q.get_center().y
		Look.shirt(on, c, Vector2(q.position.x + 18, m), 14)
		Look.put(on, c.short, q.position.x + 31, m, 11.8, ink, Look.semi(), 0, q.size.x - 150)
		Look.put(on, str(v[0]), b.end.x - 98, m, 11.4, ink if mine else Look.HAZE, Look.semi(), 1)
		Look.put(on, "%d:%d" % [v[4], v[5]], b.end.x - 58, m, 11.4, ink if mine else Look.HAZE, Look.semi(), 1)
		Look.put(on, str(v[6]), b.end.x - 18, m, 13, ink, Look.head(), 1)


## of two matches the second one, otherwise the match itself
func _last(m: PackedInt32Array) -> PackedInt32Array:
	if m[Cup.LEG] == 1:
		for x: PackedInt32Array in cup.rounds[at].games:
			if x[Cup.LEG] == 2 and x[1] == m[2] and x[2] == m[1]:
				return x
	return m


func draw_inside() -> void:
	if shooters:
		if games.is_empty():
			Look.put(self, "Nobody has scored in this cup yet", box.position.x + 20, box.position.y + 96, 12.5, Look.HAZE)
		return
	if cup.rounds[at].has("groups"):
		var words := [["1–2", Look.FIT, Look.bold()], [" go through" if cup.rank != 12 else " go on, the second through a play-off", Look.HAZE]]
		if cup.rank == 11:
			words.append_array([["   3", Look.LAMP, Look.bold()], [" to the Sudamericana", Look.HAZE]])
		Look.parts(self, words, box.end.x - 90, box.position.y + 25, 10.8, 2)
	elif cup.rounds[at].table:
		Look.parts(self, [["1–8", Look.FIT, Look.bold()], [" last 16   ", Look.HAZE], ["9–24", Look.LAMP, Look.bold()], [" play-off", Look.HAZE]], box.end.x - 90, box.position.y + 57, 10.8, 2)
