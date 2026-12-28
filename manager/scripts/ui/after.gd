extends Page
## After the last whistle, in three looks: the result, how the men played, what it brings.
var step_ := 0
var paper := Paper.new()
var best := Figure.new()
var front := Control.new()
var back := Tap.new("", "bare")
var whose: Array[Tap] = []                                                   # whose marks: his own men's or the others'
var theirs := false
var seen := -1
var came := 0.0                                                              # seconds since this look began: things come in one after the other


class Paper extends Control:
	var g: Game
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		size = Vector2(290, 330)
	func _draw() -> void:
		var s: Dictionary = g.c.slip
		if s.is_empty():
			return
		var rows: Array = s.rows
		var high_ := 54.0 + rows.size() * 27 + 38
		var edge := PackedVector2Array([Vector2(290, 0), Vector2(290, high_), Vector2(0, high_)])
		var y := high_ - 12                                                  # torn off a block: round holes down the left side
		while y > 4:
			for k in 9:
				var a := PI / 2 - PI * k / 8.0
				edge.append(Vector2(cos(a) * 7, y + sin(a) * 7))
			y -= 24
		edge.append(Vector2(0, 0))
		var under := PackedVector2Array()
		for p in edge:
			under.append(p + Vector2(3, 6))
		draw_colored_polygon(under, Color(0, 0, 0, .28))
		draw_colored_polygon(edge, Look.PAPER)
		draw_polyline(edge, Look.PAPER, 1.2, true)
		Look.put(self, {3: "What the win brings", 1: "What the draw brings", 0: "What the match cost" if s.sum < 0 else "What is left"}[s.points], 20, 27, 21, Look.INK, Look.head())
		y = 60
		for k in rows.size():
			if k:
				draw_line(Vector2(20, y - 13.5), Vector2(272, y - 13.5), Color(Look.INK, .16), 1)
			Look.put(self, rows[k][0], 20, y, 12.5, Look.INK, null, 0, 172)
			Look.put(self, ("+ " if rows[k][1] >= 0 else "− ") + Money.text(absf(rows[k][1]), false), 272, y, 12.5, Look.INK, Look.semi(), 2)
			y += 27
		draw_line(Vector2(20, y - 12), Vector2(272, y - 12), Look.INK, 2)
		Look.put(self, "Into the club" if s.sum >= 0 else "Out of the club", 20, y + 7, 12.5, Look.INK, Look.bold())
		Look.put(self, Money.text(absf(s.sum), false), 272, y + 7, 20, Look.INK, Look.head(), 2)


func _ready() -> void:
	paper.g = g
	add(best)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)
	add(paper)
	add(back)
	for k in 2:
		var t := add(Tap.new("", "line", 11.8)) as Tap
		t.pad = 11
		t.tapped.connect(func():
			theirs = k == 1
			came = 0
			fresh())
		whose.append(t)
	back.sign_ = "back"
	back.tapped.connect(func():
		step_ = maxi(0, step_ - 1)
		came = 0
		g.fresh())


func soft() -> bool:
	return true


func veil() -> Array:
	return [.40, .34, .40] if step_ == 0 else [.84, .84, .84]


func open(_what = null) -> void:
	step_ = 0
	came = 0
	seen = -1
	theirs = false


func _mine() -> int:
	return 0 if g.c.slip.get("home") == g.c.club else 1


func fresh() -> void:
	var h := high()
	var w := wide()
	var s: Dictionary = g.c.slip
	front.size = size
	paper.visible = step_ == 2
	paper.position = Vector2(34, 58 + (h - 392) * .4)
	paper.rotation = deg_to_rad(-1.2)
	paper.queue_redraw()
	best.visible = step_ == 0 and not s.is_empty() and s.best[0] != null
	if best.visible and seen != g.c.w.day:
		seen = g.c.w.day
		var p: Footballer = s.best[0]
		var c: Club = s.home if s.best[2] == 0 else s.away
		var kit: Array = c.home_kit if s.best[2] == 0 else Kits.away(s.home, s.away)
		best.wear(p, g.c.w, kit if p.pos else Kits.keeper(c.home_kit, c.away_kit, s.best[2]))
		var glad: bool = (s.score[0] - s.score[1]) * (1 if s.best[2] == 0 else -1) > 0
		best.clip = "joy" if glad else "stand"
		best.smile = .95 if glad else .1
		best.turn = -.9
		best.turn_to = -.22
	best.at(w - 318, 14, 250, h - 14)
	best.frame = Vector2(2.12 - (h - 14) / 200.0 * 1.06, 2.12)
	var x := w - 14
	for k in [1, 0]:
		var t := whose[k]
		t.visible = step_ == 1 and not s.is_empty() and s.has("theirs")
		if t.visible:
			var c: Club = [s.home, s.away][_mine() if k == 0 else 1 - _mine()]
			t.text = c.short
			t.kind = "full" if theirs == (k == 1) else "line"
			x -= t.wide()
			t.at(x, 13, t.wide(), 28)
			t.queue_redraw()
			x -= 6
	back.visible = step_ > 0
	back.at(16, 12, 40, 30)
	front.queue_redraw()
	super()


func _process(dt: float) -> void:
	if is_visible_in_tree() and came < 2:
		came += dt
		front.queue_redraw()


func arc() -> Array:
	return [["Go on", "Your players"], ["Go on", "What it brings"], ["Go on", Day.brief(g.c.w.day + 1)]][step_]


func arc_tapped() -> void:
	if step_ < 2:
		step_ += 1
		came = 0
		g.fresh()
		return
	step_ = 0
	g.go("office")
	g.next_day()


func _front() -> void:
	var s: Dictionary = g.c.slip
	if s.is_empty():
		return
	[_result, _players, _brings][step_].call(s)
	for k in 3:                                                              # where he is in the three looks
		var x := size.x * .5 - 23 + k * 14 + (10 if k > step_ else 0)
		Look.pill(front, Rect2(x, high() - 14, 18 if k == step_ else 8, 5), Look.CHALK if k == step_ else Color(Look.CHALK, .35))


## comes in after so many seconds: 0 to 1
func _in(after: float) -> float:
	var t := clampf((came - after) / .35, 0, 1)
	return 1 - pow(1 - t, 3)


func _result(s: Dictionary) -> void:
	var w := size.x
	var h := high()
	var mid := (w - 282) * .5
	Look.fade(front, Rect2(-60, h - 150, w + 120, 151), Color(Look.NIGHT, 0), Color(Look.NIGHT, .9))
	var d: int = (s.score[0] - s.score[1]) * (1 if _mine() == 0 else -1)
	Look.put(front, "Full time, %s%s" % [s.ground, ", %s people" % Money.dots(s.crowd) if s.has("crowd") else ""], mid, 27, 12.4, Look.CHALK, Look.semi(), 1)
	var low := Result.board(front, s, mid, 46, 524, _in(.1))
	if s.get("through", 0) != 0:
		Look.put(front, s.get("word", "You win the cup!"), mid, 162, 21, Look.FIT if s.through > 0 else Look.FLARE, Look.head(), 1)
	else:
		Look.put(front, "You have won" if d > 0 else "A draw" if d == 0 else "You have lost", mid, 162, 21, Look.FIT if d > 0 else Look.CHALK if d == 0 else Look.FLARE, Look.head(), 1)
	var why: Array = s.get("why", [])                                        # what has decided it
	for k in mini(2, why.size()):
		Look.put(front, why[k][1], mid, 184 + k * 17, 12.4, Color(Look.FIT if why[k][0] > 0 else Look.LAMP, _in(.7 + k * .25)), Look.semi(), 1, 520)
	Result.numbers(front, s, mid, maxf(maxf(200 + 17 * mini(2, why.size()), low + 14), h - 169), came - .45)
	# the best man of the match
	if s.best[0]:
		var p: Footballer = s.best[0]
		var x := w - 292.0
		var t := _in(.5)
		var yy := h - 84.0
		Look.put(front, "Man of the match%s" % ("" if s.get("stars_of", 1) < 2 else ", %s time" % Look.nth(s.stars_of)), x, yy, 12, Color(Look.HAZE, t), Look.semi())
		var z := 23.0
		while Look.width(p.last(), z, Look.head()) > 128 and z > 13:
			z -= .5
		Look.put(front, p.last(), x, yy + 22, z, Color(Look.CHALK, t), Look.head())
		Look.box(front, Rect2(x, yy + 38, 48, 25), Color(Look.FIT, t), 4)
		Look.put(front, "%.1f" % s.best[1], x + 24, yy + 51, 17, Color(Look.INK, t), Look.head(), 1)
		Look.put(front, (s.home if s.best[2] == 0 else s.away).short, x + 58, yy + 51, 11.6, Color(Look.HAZE, t))


func _players(s: Dictionary) -> void:
	var men: Array = s.theirs if theirs and s.has("theirs") else s.men
	var at_ := 60 + Look.put(front, "Their players" if theirs else "Your players", 60, 27, 19, Look.CHALK, Look.head())
	var sum := 0.0
	for q: Array in men:
		sum += q[1]
	Look.put(front, "All together %.1f" % (sum / maxi(1, men.size())), at_ + 12, 28, 12, Look.HAZE)
	var w := size.x - 28
	var many := 8 if men.size() <= 14 else 9
	var wide_ := w / many
	var tall := (high() - 72) / 2.0
	var goals := {}
	for q: Array in s.goals:
		if q[3] == (1 - _mine() if theirs else _mine()):
			goals[q[1]] = goals.get(q[1], 0) + 1
	for k in mini(men.size(), many * 2 - 2):
		var p: Footballer = men[k][0]
		@warning_ignore("integer_division")
		var r := Rect2(14 + (k % many) * wide_ + 3, 48 + (k / many) * tall, wide_ - 6, tall - 7)
		var t := _in(.03 * k)
		r.position.y += (1 - t) * 16
		var mark: float = men[k][1]
		var tone := Look.tone(p.pos)
		Look.fade(front, r, Color(tone.darkened(.40), t), Color(tone.darkened(.78), t), 7)
		var pic := Studio.face(p)
		if pic:
			var z := minf(r.size.x - 8, tall - (74 if men[k].size() < 4 else 90))
			Look.picture(front, pic, Rect2(r.get_center().x - z * .5, r.position.y + 25, z, z), 0, Rect2(0, 0, 1, 1), Color(1, 1, 1, t))
		var good := Look.FIT if mark >= 7.5 else Look.CHALK if mark >= 5.5 else Look.FLARE
		Look.put(front, "%.1f" % mark, r.position.x + 8, r.position.y + 16, 22, Color(good, t), Look.head())
		Look.put(front, Footballer.POS[p.pos], r.end.x - 7, r.position.y + 14, 10.2, Color(1, 1, 1, .85 * t), Look.bold(), 2)
		var gain: float = men[k][3] if men[k].size() > 3 else -1.0
		var low := Rect2(r.position.x, r.end.y - (38 if gain < 0 else 57), r.size.x, 38 if gain < 0 else 57)
		Look.fill(front, low, Look.hue(Color(0.054, 0.075, 0.098), Color(0.087, 0.094, 0.104), .90 * t), 7, 12)
		Look.put(front, p.last(), low.position.x + 7, low.position.y + 12, 11.6, Color(Look.CHALK, t), Look.bold(), 0, r.size.x - 12)
		if gain >= 0:                                                        # what he has learnt: the way to the next full point of rating
			var g_ := _in(.55 + .03 * k)
			var was_ := p.rating - gain
			was_ += .5                                                       # 84 stands for everything from 83.5 to 84.5, as on every other page
			var full := floorf(was_)
			var up: bool = floorf(p.rating + .5) > full and g_ > .5
			var b := Rect2(low.position.x + 27, low.position.y + 27, r.size.x - 66, 5)
			Look.put(front, str(int(full) + (1 if up else 0)), low.position.x + 7, b.get_center().y, 14, Color(Look.LAMP if up else Look.CHALK, t), Look.head())
			Look.pill(front, b, Color(Look.CHALK, .16 * t))
			var now_ := was_ + gain * g_ - full
			if up:
				now_ -= 1.0
			if now_ > .03:
				Look.pill(front, Rect2(b.position, Vector2(maxf(5, b.size.x * minf(1, now_)), 5)), Color(Look.FIT, t))
			var old := (was_ - full) * b.size.x
			if old > 5 and not up:
				Look.pill(front, Rect2(b.position, Vector2(old, 5)), Color(Look.CHALK, .85 * t))
			Look.put(front, "+%d%%" % maxi(1, roundi(gain * 100)), low.end.x - 6, b.get_center().y, 11, Color(Look.FIT, t), Look.bold(), 2)
		Look.bar(front, Rect2(low.position.x + 7, low.end.y - 12, r.size.x - 36, 5), men[k][2] / 100.0 * t, Look.level(men[k][2]))
		Look.put(front, str(roundi(men[k][2])), low.end.x - 6, low.end.y - 9.5, 10, Color(Look.HAZE, t), Look.semi(), 2)
		for j in goals.get(p.last(), 0):                                     # a ball for every goal
			var at := Vector2(r.position.x + 13 + j * 13, low.position.y - 8)
			front.draw_circle(at, 5.2, Color(Look.CHALK, t), true, -1, true)
			front.draw_circle(at, 2.0, Color(Look.INK, t), true, -1, true)


func _brings(s: Dictionary) -> void:
	var c := g.c
	var x := 372.0
	var w := size.x - x - 24
	Look.put(front, s.get("title", "After the match"), 60, 27, 19, Look.CHALK, Look.head())
	var third := (w - 16) / 3
	var boxes := [["+%d" % s.get("stars", 0), "points%s" % ("" if s.packs == 0 else ", %d energy pack%s" % [s.packs, "" if s.packs == 1 else "s"]), Look.LAMP], ["%d" % s.trust[1], "board, was %d" % s.trust[0], Look.FIT if s.trust[1] > s.trust[0] else Look.CHALK if s.trust[1] == s.trust[0] else Look.FLARE],
		[s.mood, "mood of the men", {"Up": Look.FIT, "Down": Look.FLARE}.get(s.mood, Look.CHALK)]]
	for k in 3:
		var t := _in(.1 + k * .1)
		var r := Rect2(x + k * (third + 8), 50, third, 66)
		Look.box(front, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92 * t), 7)
		Look.put(front, boxes[k][0], r.get_center().x, r.position.y + 27, 27, Color(boxes[k][2], t), Look.head(), 1)
		Look.put(front, boxes[k][1], r.get_center().x, r.end.y - 13, 11, Color(Look.HAZE, t), null, 1)
	# where the club stands now
	var l := c.league()
	var table := l.table(c.w)
	var me := table.find(c.club)
	var n := clampi(int((high() - 166) / 25), 5, 7)
	var from := clampi(me - n / 2, 0, maxi(0, table.size() - n))
	Look.put(front, l.name, x, 137, 14.5, Look.CHALK, Look.head())
	Look.put(front, "Points", x + w - 116, 137, 10.8, Look.HAZE, null, 2)
	for k in n:
		var q := table[from + k]
		var t := _in(.35 + k * .05)
		var r := Rect2(x, 150 + k * 25, w - 104, 22)
		var mine: bool = q == c.club
		Look.box(front, r, Color(Skinned.main, t) if mine else Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .75 * t), 4)
		var ink := Skinned.ink if mine else Look.CHALK
		Look.put(front, str(from + k + 1), r.position.x + 16, r.get_center().y, 13, Color(ink, t), Look.head(), 1)
		Look.put(front, q.name, r.position.x + 34, r.get_center().y, 12.4, Color(ink, t), Look.bold() if mine else Look.semi(), 0, 170)
		Look.put(front, str(q.row[6]), x + w - 116, r.get_center().y, 14, Color(ink, t), Look.head(), 2)
	if s.has("next"):
		Look.lines(front, s.next, 40, high() - 46, 260, 12, Look.HAZE)
