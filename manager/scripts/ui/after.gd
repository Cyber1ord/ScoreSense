extends Page
## After the last whistle: the result, what it brings, how the men are.
var paper := Paper.new()
var stats := Tap.new("Numbers of the match")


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
		var high_ := 54.0 + rows.size() * 27 + 38 + 62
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
		y += 31
		var boxes := [["+%d" % s.packs, "energy pack" if s.packs == 1 else "energy packs"], ["%d → %d" % s.trust, "board"], [s.mood, "mood"]]
		for k in 3:
			var r := Rect2(20 + k * 86, y, 80, 43)
			Look.box(self, r, Color(Look.INK, .09), 4)
			Look.put(self, boxes[k][0], r.get_center().x, y + 15, 16, Look.INK, Look.head(), 1)
			Look.put(self, boxes[k][1], r.get_center().x, y + 32, 11, Look.INK, null, 1)


func _ready() -> void:
	paper.g = g
	add(paper)
	add(stats)
	stats.tapped.connect(func(): g.sheet(StatsSheet.new().about(g.c.slip.home, g.c.slip.away, g.c.slip.stats)))


func veil() -> Array:
	return [.90, .72, .93]


func fresh() -> void:
	var h := high()
	paper.position = Vector2(292, 26 + (h - 392) * .4)
	paper.rotation = deg_to_rad(-1.2)
	paper.queue_redraw()
	stats.at(24, h - 46, 0, 32)
	super()


func arc() -> Array:
	return ["Go on", Day.brief(g.c.w.day + 1)]


func arc_tapped() -> void:
	g.go("office")
	g.next_day()


func _draw() -> void:
	var s: Dictionary = g.c.slip
	if s.is_empty():
		return
	Look.put(self, "Full time, %s" % s.ground, 24, 26, 12.5, Look.HAZE, null, 0, 250)
	Look.put(self, "%d – %d" % s.score, 22, 70, 68, Look.CHALK, Look.heavy())
	var t := "%s v %s" % [s.home.short, s.away.short]
	Look.put(self, t, 24, 120, 20 if Look.width(t, 20, Look.head()) < 258 else 16, Look.CHALK, Look.head())
	var goals: Array = s.goals
	var step := 26.0 if goals.size() < 6 else 19.0
	var y := 154.0
	for k in mini(goals.size(), 7):
		var q: Array = goals[k]
		if k:
			draw_line(Vector2(24, y - step * .5), Vector2(262, y - step * .5), Look.THIN, 1)
		Look.put(self, "%d'" % q[0], 24, y, 12.5, Look.HAZE)
		var mine: bool = (s.home if q[3] == 0 else s.away) == g.c.club
		Look.put(self, q[1], 60, y, 12.5, Look.CHALK if mine else Look.HAZE, Look.semi(), 0, 92)
		if q.size() > 4 and q[4]:
			Look.put(self, "penalty" if q[4] == Contest.PENALTY else "free kick", 156, y, 12.5, Look.HAZE, null, 0, 112)
		elif q[2]:
			Look.put(self, "pass by %s" % q[2], 156, y, 12.5, Look.HAZE, null, 0, 112)
		y += step
	if goals.is_empty():
		Look.put(self, "No goals", 24, y, 12.5, Look.HAZE)
		y += step
	y += 14
	if s.best[0]:
		var p: Footballer = s.best[0]
		var x := 24 + Look.put(self, "Best man", 24, y, 12.5) + 24
		var c: Club = s.home if s.best[2] == 0 else s.away
		var d := Skinned.disc(c, p)
		Look.disc(self, Vector2(x, y), 15, p.num, p.energy, d[0], d[1])
		Look.put(self, "%s %.1f" % [p.last(), s.best[1]], x + 24, y, 12.5, Look.CHALK, Look.bold())
	var l := 600.0
	Look.put(self, "Your players", l, 27, 16, Look.CHALK, Look.head())
	Look.put(self, "Mark", 760, 47, 11.5, Look.HAZE, null, 2)
	Look.put(self, "Energy", 820, 47, 11.5, Look.HAZE, null, 2)
	var men: Array = s.men
	var n := 7 if high() < 440 else 9
	for k in mini(n, men.size()):
		var p: Footballer = men[k][0]
		var yy := 71 + k * 26.0
		if k:
			draw_line(Vector2(l, yy - 13), Vector2(824, yy - 13), Look.THIN, 1)
		var d := Skinned.disc(g.c.club, p)
		Look.disc(self, Vector2(l + 13, yy), 11.5, p.num, men[k][2], d[0], d[1])
		Look.put(self, p.last(), l + 34, yy, 12.5, Look.CHALK, null, 0, 92)
		Look.put(self, "%.1f" % men[k][1], 760, yy, 14.5, Look.CHALK, Look.head(), 2)
		Look.put(self, str(roundi(men[k][2])), 820, yy, 12.5, Look.level(men[k][2]), null, 2)
	if s.has("next"):
		Look.lines(self, s.next, l, 71 + n * 26 + 4, 128, 12, Look.HAZE)
