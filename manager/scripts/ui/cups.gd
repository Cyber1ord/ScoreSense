extends Page
## All he can win this season: a trophy for each, how his club stands in it, and the road to the final.
var what: Array = []                                                         # the league first, then the cups
var pots: Array[Trophy] = []
var under := Control.new()
var front := Control.new()
var who := 0
const TOP := 74.0
const TALL := 178.0


func _ready() -> void:
	for c: Control in [under, front]:
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	under.draw.connect(_under)
	front.draw.connect(_front)
	add(under)
	add(front)
	mouse_filter = Control.MOUSE_FILTER_STOP


func open(x = null) -> void:
	_list()
	who = 0
	for k in what.size():
		if x is int and what[k] is Cup and what[k].i == x:
			who = k
	if x == null:                                                            # the one he plays in next
		var m := g.c.next_match()
		for k in what.size():
			if m.size() > 5 and what[k] is Cup and what[k].i == m[Cup.WHICH]:
				who = k
			elif x == null and who == 0 and k == 1:
				who = 1
	while pots.size() < what.size():
		var t := Trophy.new()
		pots.append(t)
		add(t)
		move_child(t, 1)
	for k in pots.size():
		pots[k].visible = k < what.size()
		if k < what.size():
			var c = what[k]
			pots[k].of("league" if c is League else "europe" if c.rank == 8 or c.rank in Cup.ABROAD else "cup", c is League and c.level > 1 or c is Cup and c.rank in [0, 3, 6, 7, 12, 14])


func _list() -> void:
	var c := g.c
	what = [c.league()]
	what.append_array(c.my_cups().filter(func(q): return q.clubs.has(c.club.i) or q.rank in [0, 5]).filter(func(q): return q.rank not in [7, 8] or not q.over).slice(0, 5))


func _card(k: int) -> Rect2:
	var n := what.size()
	var w := minf(196, (wide() - 34 - (n - 1) * 10) / n)
	return Rect2(17 + k * (w + 10), TOP, w, TALL)


func fresh() -> void:
	if what.is_empty() or not what.has(g.c.league()):
		open()
	under.size = size
	front.size = size
	for k in what.size():
		var r := _card(k)
		pots[k].still = k != who
		pots[k].at(r.position.x + 6, r.position.y + 6, r.size.x - 12, r.size.y - 72)
	under.queue_redraw()
	front.queue_redraw()
	super()


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
		for k in what.size():
			if _card(k).has_point(e.position):
				accept_event()
				if who == k:
					arc_tapped()
				who = k
				fresh()
				g.fresh_arc()


func arc() -> Array:
	if who >= what.size() or what[who] is League:
		return ["League table", ""]
	var c: Cup = what[who]
	return ["The groups" if c.round_().has("groups") else "The table", "%d clubs" % (c.round_().many * 4 if c.round_().has("groups") else c.clubs.size())] if c.round_().table and c.round_().drawn else ["All matches", c.round_().name]


func arc_tapped() -> void:
	if what[who] is League:
		g.go("tables")
	else:
		g.sheet(CupSheet.new().about(what[who], what[who].now))


## how he stands there: [in green, white or grey, the words, the next match]
func _state(q) -> Array:
	var c := g.c
	var me := c.club.i
	if q is League:
		var t: Array[Club] = q.table(c.w)
		var at := t.find(c.club)
		var gap := t[at].row[6] - t[1 if at == 0 else 0].row[6]
		var o: Array = q.of(me)
		return [Look.FIT if at == 0 else Look.CHALK, "%s, %s" % [Look.nth(at + 1), "level at the top" if gap == 0 else "%d point%s %s" % [absi(gap), "" if absi(gap) == 1 else "s", "ahead" if at == 0 else "behind"]], _next(o[0]) if o else "The season is over"]
	var m: PackedInt32Array = q.next_of(me)
	var alive: bool = q.alive.has(me) or q.winner == me
	return [Look.FIT if q.winner == me else Look.CHALK if alive else Look.HAZE, q.state(c.w, me), _next(m) if not m.is_empty() else "" if not alive or q.over else "The draw: %s" % Day.date(q.round_().draw) if q.round_().draw > c.w.day else "Waiting for the others"]


func _next(m: PackedInt32Array) -> String:
	var c := g.c
	return "%s, %s, %s" % [c.w.clubs[m[2] if m[1] == c.club.i else m[1]].short, "neutral ground" if c.neutral(m) else "at home" if m[1] == c.club.i else "away", Day.date(m[0])]


func _under() -> void:
	for k in what.size():
		var r := _card(k)
		Look.fade(under, r, Look.hue(Color("#486e8d"), Color("#606873")) if k == who else Look.hue(Color("#325069"), Color("#434951")), Look.hue(Color("#1d3244"), Color("#2b2f35")), 8)
		Look.glow(under, Rect2(r.position + Vector2(4, 0), Vector2(r.size.x - 8, r.size.y - 50)), Color(.65, .82, 1, .30))


func _front() -> void:
	var c := g.c
	var w := wide()
	var n := what.size()
	var won := c.honours.filter(func(x): return x[0] == Day.year(c.w.day)).size()
	var x := 17 + Look.put(front, "%s %s to win this season" % [Look.count(n), "title" if n == 1 else "titles"], 17, 57, 21, Look.CHALK, Look.head())
	Look.put(front, "%s won this year" % Look.count(won) if won else "%d won in your career" % c.honours.size() if c.honours else "None won so far", x + 14, 58, 12, Look.LAMP if won else Look.HAZE)
	for k in n:
		var r := _card(k)
		Look.fill(front, Rect2(r.position.x, r.end.y - 64, r.size.x, 64), Look.hue(Color(0.074, 0.116, 0.160), Color(0.138, 0.151, 0.170), .88), 8, 12)
		var s := _state(what[k])
		Look.put(front, what[k].name, r.position.x + 12, r.end.y - 50, 15.5, Look.CHALK, Look.head(), 0, r.size.x - 18)
		Look.put(front, s[1], r.position.x + 12, r.end.y - 31, 12, s[0], Look.semi(), 0, r.size.x - 18)
		Look.put(front, s[2], r.position.x + 12, r.end.y - 14, 10.8, Look.HAZE, null, 0, r.size.x - 18)
		Look.ring(front, r.grow(.5) if k == who else r, Look.CHALK if k == who else Look.hue(Color("#82a6c4"), Color("#8e95a0"), .7), 8, 2.6 if k == who else 1.2)
	var y := TOP + TALL + 24
	if what[who] is League:
		var l: League = what[who]
		Look.put(front, "The way to the title", 17, y, 14.5, Look.CHALK, Look.head())
		var t := l.table(c.w)
		var from := clampi(t.find(c.club) - 1, 0, maxi(0, t.size() - 3))
		for k in 3:
			var q := t[from + k]
			var mine := q == c.club
			Look.box(front, Rect2(17, y + 14 + k * 25, 430, 22), Skinned.main if mine else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .85), 4)
			var ink := Skinned.ink if mine else Look.CHALK
			Look.put(front, str(from + k + 1), 33, y + 25 + k * 25, 13, ink, Look.head(), 1)
			Look.put(front, q.name, 52, y + 25 + k * 25, 12.4, ink, Look.semi())
			Look.put(front, "%d points" % q.row[6], 436, y + 25 + k * 25, 13, ink, Look.head(), 2)
		return
	var q: Cup = what[who]
	Look.put(front, "The road to the final", 17, y, 14.5, Look.CHALK, Look.head())
	Look.put(front, "The final: %s to the winner%s" % [Money.text(q.prize(2, c.league())), {0: ", and the Europa League", 1: "", 2: ", and the Champions League", 3: ", and the Europa League", 5: ", and the Conference League", 6: ", and promotion", 7: "", 8: "", 12: ", and the Libertadores"}[q.rank] if q.land == "" or q.rank == 12 or Cup.PLACES.has(q.land) or q.rank == 6 else ""], w - 190, y, 11.4, Look.HAZE, null, 2)
	var rounds := q.rounds.slice(maxi(0, mini(q.now, q.rounds.size() - 6)))
	var step := (w - 210 - 60) / maxf(1, rounds.size() - 1)
	if rounds.size() < 4:
		step = minf(step, 170)
	front.draw_line(Vector2(27, y + 33), Vector2(27 + step * (rounds.size() - 1), y + 33), Color(Look.CHALK, .30), 2.4)
	for k in rounds.size():
		var r: Dictionary = rounds[k]
		var i := q.rounds.find(r)
		var o := Vector2(27 + k * step, y + 33)
		var done := i < q.now or q.over
		var mine := q.games_of(c.club.i).filter(func(m): return m[Cup.ROUND] == i)
		var last := i == q.rounds.size() - 1
		front.draw_circle(o, 9, Look.CHALK, true, -1, true)
		front.draw_circle(o, 6.8, Color("#ffcf4d") if last else Skinned.main if i == q.now else Look.FIT.darkened(.15) if done and q.alive.has(c.club.i) or done and i < q.now and mine and _through(q, mine) else Look.hue(Color("#325069"), Color("#434951")), true, -1, true)
		Look.put(front, "Groups" if r.has("groups") else "Table" if r.table else r.name, o.x - 10, y + 57, 11.8, Look.CHALK, Look.semi(), 0, step - 8 if k < rounds.size() - 1 else 90.0)
		var s := Day.date(r.day)
		if not r.table and mine and mine[-1][3] >= 0:
			var m: PackedInt32Array = mine[-1]
			var h: bool = m[1] == c.club.i
			s = "%d–%d v %s" % [m[3] if h else m[4], m[4] if h else m[3], c.w.clubs[m[2] if h else m[1]].short]
		elif mine and mine.any(func(m): return m[3] < 0):
			s = Day.date(mine.filter(func(m): return m[3] < 0)[0][0])
		Look.put(front, s, o.x - 10, y + 73, 10.6, Look.HAZE, null, 0, step - 8 if k < rounds.size() - 1 else 110.0)


func _through(q: Cup, mine: Array) -> bool:
	return q.rounds[mine[-1][Cup.ROUND]].table or q.through(mine[-1]) == g.c.club.i


func _draw() -> void:
	Look.fade(self, Rect2(-60, 38, wide() + 120, high()), Look.hue(Color(0.114, 0.201, 0.272), Color(0.170, 0.186, 0.211), .72), Look.hue(Color(0.068, 0.107, 0.148), Color(0.127, 0.139, 0.157), .92))
