extends Page
## The leagues of his country as steps, and where his club stands.
var man := Figure.new()
var front := Control.new()
var steps: Array[League] = []
const FOOT := 68.0


func _ready() -> void:
	add(man)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)


func fresh() -> void:
	var c := g.c
	steps.assign(c.w.leagues.filter(func(l): return l.land == c.league().land and l.level < 9))
	steps.sort_custom(func(a, b): return a.level > b.level)
	front.size = size
	var best: Footballer = null
	for p in c.club.men:
		if p.pos and (best == null or p.rating > best.rating):
			best = p
	if man.who != best or man.get_meta("club", -1) != c.club.i:
		man.wear(best, c.w, c.club.home_kit)
		man.set_meta("club", c.club.i)
	man.turn_to = .1
	var r := _step(steps.find(c.league()))
	man.at(r.get_center().x - 72, r.position.y - 143, 144, 144)
	man.frame = Vector2(1.13, 1.985)
	front.queue_redraw()
	super()


func _step(k: int) -> Rect2:
	var n := steps.size()
	var w := minf(190, (wide() - 60 - (n - 1) * 12) / n)
	var x := (wide() - n * w - (n - 1) * 12) * .5 + k * (w + 12)
	if n < 3:                                                                # few steps stand on the right, the words on the left
		x = wide() - 40 - (n - k) * (w + 12)
	var tall := 44.0 + k * (96.0 / maxi(1, n - 1)) if n > 1 else 90.0
	return Rect2(x, high() - FOOT - tall, w, tall)


func arc() -> Array:
	return ["League table", ""]


func arc_tapped() -> void:
	g.go("tables")


func go_box() -> Rect2:
	return Rect2(wide() - 17 - 164, high() - 51, 164, 34)


func _draw() -> void:
	var w := wide()
	var h := high()
	Look.fade(self, Rect2(-60, 38, w + 120, h * .52), Color("#bfe4a5"), Color("#7cc05a"))
	Look.fade(self, Rect2(-60, 38 + h * .52, w + 120, h), Color("#38893a"), Color("#164d20"))
	for k in 6:
		var x := k * w / 5.0 - 30
		draw_colored_polygon(PackedVector2Array([Vector2(x + 20, 38 + h * .52), Vector2(x + 82, 38 + h * .52), Vector2(x + 70, h), Vector2(x - 30, h)]), Color(1, 1, 1, .06))
	var mine := steps.find(g.c.league())
	for k in steps.size():
		var r := _step(k)
		var a := Skinned.main if k == mine else Look.hue(Color("#4e7a9e"), Color("#6b7481"))
		Look.fade(self, r, a, a.darkened(.52) if k == mine else Look.hue(Color("#20384b"), Color("#2f343a")), 7, false, 3)
		Look.ring(self, Rect2(r.position, r.size + Vector2(0, 12)), Color.WHITE if k == mine else Look.hue(Color("#90b0c9"), Color("#949ba4")), 7, 1.5)


func _front() -> void:
	var c := g.c
	var w := wide()
	var h := high()
	var l := c.league()
	var t := l.table(c.w)
	var at := t.find(c.club)
	Look.put(front, l.name, 24, 70, 30, Color("#0d3d1c"), Look.head())
	var s := "%s, %s of %d. " % [c.club.name, Look.nth(at + 1), t.size()]
	var play := Cup.play_places(l)
	if play and at >= play[0]:
		var gap: int = t[play[1] - 1].row[6] - c.club.row[6]
		s += "In the play-off places" if at < play[1] else "Level with the play-offs" if gap == 0 else "%d point%s from the play-offs" % [gap, "" if gap == 1 else "s"]
	elif l.up > 0:
		var gap: int = t[l.up - 1].row[6] - c.club.row[6]
		s += "On the way up" if at < l.up else "Level with promotion" if gap == 0 else "%d point%s from promotion" % [gap, "" if gap == 1 else "s"]
	elif l.down > 0 and at >= t.size() - l.down:
		s += "In danger of going down"
	elif at == 0:
		s += "Top of the country"
	else:
		s += "%d points behind first" % (t[0].row[6] - c.club.row[6])
	Look.put(front, s, 25, 96, 12.4, Color("#14502a"), Look.semi())
	if steps.size() == 1:
		Look.lines(front, "There is one league in this country here, so nobody goes up or down.", 25, 118, w * .5, 11.6, Color("#14502a"))
	for k in steps.size():
		var r := _step(k)
		var q := steps[k]
		var ink := Skinned.ink if q == l else Color.WHITE
		Look.put(front, q.name, r.get_center().x, r.position.y + 17, 15, ink, Look.head(), 1, r.size.x - 10)
		var champion := ""
		if not q.years.is_empty():
			champion = "Champions %d: %s" % [q.years[-1][0], c.w.clubs[q.years[-1][1]].short]
		Look.put(front, "You are here" if q == l else champion if champion else "%d clubs" % q.clubs.size(), r.get_center().x, r.position.y + 34, 9.8, Color(ink, .9), Look.semi(), 1, r.size.x - 8)
		if q != l:
			front.draw_texture_rect(Look.icon("cup"), Rect2(r.get_center().x - 17, r.position.y - 42, 34, 34), false, Color("#ffd24d") if c.honours.any(func(x): return x[2] == q.name) else Color("#0d3d1c", .75))
	front.draw_rect(Rect2(-60, h - FOOT, w + 120, FOOT + 10), Look.hue(Color(0.040, 0.061, 0.084), Color(0.073, 0.079, 0.089), .96))
	front.draw_line(Vector2(-60, h - FOOT), Vector2(w + 60, h - FOOT), Look.hue(Color("#425b70"), Color("#4b5057")), 1.4)
	var past := c.seasons.slice(-2)
	for k in past.size():
		Look.put(front, "%d: %s, %s with %d points" % [past[k][0], past[k][1], Look.nth(past[k][2]), past[k][3]], 24, h - FOOT + 14 + k * 17, 11, Look.HAZE, Look.semi())
	var left := l.of(c.club.i).size()
	Look.put(front, "This season: %s, %d match%s left" % [l.name, left, "" if left == 1 else "es"], 24, h - FOOT + 14 + past.size() * 17, 11, Look.CHALK, Look.semi())
