class_name Result
## How a result is drawn: both shirts and the score, who has scored, the numbers of both teams. At half time, at the end and in the cups.
const WHAT := [[3, "Ball"], [1, "Shots"], [2, "On goal"], [4, "Corners"], [6, "Fouls"]]


## s: home, away, score, goals [minute, who, pass, side, how], stats. e: from 0 to 1 while it comes. Gives the height below the names of the scorers
static func board(c: CanvasItem, s: Dictionary, mid: float, top: float, wide: float, e := 1.0) -> float:
	var r := Rect2(mid - wide * .5, top, wide, 92)
	Look.box(c, r, Look.hue(Color(0.054, 0.075, 0.098), Color(0.087, 0.094, 0.104), .82), 8)
	var clubs: Array = [s.home, s.away]
	for k in 2:
		var q: Club = clubs[k]
		var pic := Studio.kit(q, k == 1 and Kits.away(s.home, s.away) != q.home_kit)
		if pic:
			Look.picture(c, pic, Rect2(r.position.x + 8 if k == 0 else r.end.x - 96, r.position.y - 6, 88, 98))
		Crest.paint(c, q, Vector2(r.position.x + 115 if k == 0 else r.end.x - 115, r.get_center().y), 46)
		var z := 19.0
		while Look.width(q.short, z, Look.head()) > wide * .5 - 216 and z > 12:
			z -= .5
		Look.put(c, q.short, r.position.x + 146 if k == 0 else r.end.x - 146, r.get_center().y, z, Look.CHALK, Look.head(), 0 if k == 0 else 2)
	Look.put(c, "%d – %d" % s.score, mid, r.get_center().y + 1, 58 + 20 * (1 - e), Color(Look.CHALK, e), Look.heavy(), 1)
	var how := "%d–%d on penalties" % [s.pens[0], s.pens[1]] if s.get("how", 0) == 2 else "After extra time" if s.get("how", 0) == 1 else ""
	if s.get("legs", false):
		how = "Second leg, %d–%d on aggregate%s" % [s.score[0] + s.lead[0], s.score[1] + s.lead[1], ", " + how.to_lower() if how else ""]
	elif s.get("leg_one", false):
		how = "First leg"
	if how:
		Look.put(c, how, mid, r.end.y - 9, 11, Color(Look.LAMP, e), Look.semi(), 1)
	var low := r.end.y + 26
	for side in 2:
		var by := {}
		for q: Array in s.goals:
			if q[3] == side:
				by.get_or_add(q[1], []).append("%d'%s" % [q[0], " pen" if q.size() > 4 and q[4] == Contest.PENALTY else ""])
		var y := r.end.y + 26
		for who: String in by:
			Look.put(c, "%s  %s" % [who, ", ".join(by[who])], r.position.x + 14 if side == 0 else r.end.x - 14, y, 12.4, Color(Look.CHALK, e), Look.semi(), 0 if side == 0 else 2, wide * .36)
			y += 19
		low = maxf(low, y)
	return low


## the numbers side by side; came: seconds since they began to grow
static func numbers(c: CanvasItem, s: Dictionary, mid: float, top: float, came := 9.0, full := 168.0, step := 25.0) -> void:
	var col := [Color(s.home.home_kit[0]), Color((Kits.away(s.home, s.away) as Array)[0])]
	for k in 2:
		if col[k].get_luminance() < .10:
			col[k] = col[k].lightened(.35)
	var y := top
	for k in WHAT.size():
		var a := float(s.stats[0][WHAT[k][0]])
		var b := float(s.stats[1][WHAT[k][0]])
		var t := clampf((came - k * .07) / .35, 0, 1)
		t = 1 - pow(1 - t, 3)
		var most := maxf(1, a + b)
		Look.put(c, WHAT[k][1], mid, y, 11.8, Color(Look.HAZE, t), null, 1)
		for j in 2:
			var v := a if j == 0 else b
			var side := -1.0 if j == 0 else 1.0
			Look.put(c, "%d%s" % [int(v), "%" if k == 0 else ""], mid + side * 44, y, 14.5, Color(Look.CHALK, t), Look.head(), 2 if j == 0 else 0)
			var x := mid + side * 80
			Look.pill(c, Rect2(x - full if j == 0 else x, y - 3, full, 6), Color(Look.CHALK, .14))
			var l := maxf(6, full * v / most * t) if v > 0 else 0.0
			if l > 0:
				Look.pill(c, Rect2(x - l if j == 0 else x, y - 3, l, 6), col[j])
		y += step


## the band at the lower edge while the men walk off: both names and the score
static func band(c: CanvasItem, size: Vector2, s: Dictionary, above: String, below: String, al := 1.0, room := 0.0) -> void:
	var a: Club = s.home
	var b: Club = s.away
	var z := 24.0
	while Look.width(a.name, z, Look.head()) + Look.width(b.name, z, Look.head()) > 400 and z > 14:
		z -= .5
	var gap := 24.0 if not s.has("score") else 46.0
	var side := maxf(Look.width(a.name, z, Look.head()), Look.width(b.name, z, Look.head())) + 42 + gap
	var r := Rect2(size.x * .5 - side - 20, size.y - 82, side * 2 + 40, 50)
	if r.end.x > size.x - room:                                              # the big button stands in the corner
		r.position.x = size.x - room - r.size.x
	var mid := r.get_center().x
	Look.fade(c, Rect2(-60, size.y - 130, size.x + 120, 131), Look.hue(Color(0.054, 0.074, 0.096), Color(0.086, 0.092, 0.102), 0), Look.hue(Color(0.054, 0.074, 0.096), Color(0.086, 0.092, 0.102), .86 * al))
	Look.box(c, r, Look.hue(Color(0.082, 0.112, 0.144), Color(0.130, 0.139, 0.153), .94 * al), 6)
	var clubs := [a, b]
	for k in 2:
		var pic := Studio.kit(clubs[k], k == 1 and Kits.away(a, b) != b.home_kit)
		if pic:
			Look.picture(c, pic, Rect2(r.position.x + 6 if k == 0 else r.end.x - 58, r.position.y - 8, 52, 58), 0, Rect2(0, 0, 1, 1), Color(1, 1, 1, al))
	Look.put(c, a.name, mid - gap, r.get_center().y, z, Color(Look.CHALK, al), Look.head(), 2)
	Look.put(c, b.name, mid + gap, r.get_center().y, z, Color(Look.CHALK, al), Look.head())
	if s.has("score"):
		Look.box(c, Rect2(mid - 36, r.position.y + 7, 72, 36), Color(Look.CHALK, al), 4)
		Look.put(c, "%d – %d" % s.score, mid, r.get_center().y, 25, Color(Look.INK, al), Look.head(), 1)
	else:
		Look.put(c, "v", mid, r.get_center().y, 13, Color(Look.HAZE, al), Look.semi(), 1)
	Look.put(c, above, mid, r.position.y - 14, 12.4, Color(Look.CHALK, al), Look.semi(), 1)
	Look.put(c, below, mid, r.end.y + 14, 11.6, Color(Look.HAZE, al), null, 1)
