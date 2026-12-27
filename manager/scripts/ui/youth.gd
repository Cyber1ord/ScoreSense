extends Page
## The youth team: the boys on the left, their league and the last matches on the right.
var list := Rows.new()
var front := Control.new()
var men: Array[Footballer] = []


func _ready() -> void:
	add(front)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(list)
	list.high = 43
	list.lines = false
	list.draw_row = _row
	list.picked.connect(func(i): g.sheet(BoySheet.new().about(men[i])))


func veil() -> Array:
	return [.97, .97, .97]


func fresh() -> void:
	var y := g.c.youth
	men.assign(y.men)
	men.sort_custom(func(a, b):
		var u := y.talents.has(a.id)
		var v := y.talents.has(b.id)
		return u if u != v else a.rating > b.rating)
	front.size = size
	list.at(14, 74, wide() * .56, high() - 80)
	list.fill(men.size(), true)
	front.queue_redraw()
	super()


func go_box() -> Rect2:
	return Rect2()


func _draw() -> void:
	Look.ground(self, Rect2(-60, 38, wide() + 160, high()))


func _row(on: Rows, i: int, q: Rect2) -> void:
	var c := g.c
	var p := men[i]
	var r := Rect2(q.position, q.size - Vector2(9, 5))
	var y := r.get_center().y
	var star: bool = c.youth.talents.has(p.id)
	Look.box(on, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6, Color(Look.LAMP, .8) if star else Color(0, 0, 0, 0), 1.3)
	Look.face(on, Rect2(r.position.x + 3, r.position.y + 1, r.size.y - 2, r.size.y - 2), p, Color(Look.tone(p.pos), .55), 5)
	Look.put(on, p.name, r.position.x + 46, y - 8, 12.6, Look.CHALK, Look.bold(), 0, 130)
	Look.put(on, "%s, %d%s" % [Footballer.POS[p.pos], p.age(c.w.day), ", special attention" if star else ""], r.position.x + 46, y + 9, 10.6, Look.LAMP if star else Look.HAZE, null, 0, 132)
	var x := r.end.x - 12
	for k: Array in [[str(p.goals), 34], [str(p.apps), 52], [str(roundi(p.top)), 58], [str(roundi(p.rating)), 48]]:
		Look.put(on, k[0], x - 8, y, 17 if k[1] >= 48 else 14, Look.FIT if k[1] == 58 and p.top >= c.club.level else Look.CHALK, Look.head(), 1)
		x -= k[1]


func _front() -> void:
	var c := g.c
	var e := list.position.x + list.size.x - 9 - 12
	Look.put(front, "%d boys" % men.size(), 16, 58, 15, Look.CHALK, Look.head())
	for k: Array in [["Goals", 34], ["Games", 52], ["Can reach", 58], ["Now", 48]]:
		Look.put(front, k[0], e - 8, 60, 10.4, Look.HAZE, Look.semi(), 1)
		e -= k[1]
	var x := list.position.x + list.size.x + 14
	var w := wide() - x - 14
	Look.put(front, "Youth league", x, 58, 15, Look.CHALK, Look.head())
	var t := c.youth.table()
	var at := t.find(c.club.i)
	var y := 82.0
	for k in t.size():
		var r: Array = c.youth.rows[t[k]]
		var mine := k == at
		if mine:
			Look.box(front, Rect2(x - 4, y - 8, w + 8, 16), Color(Skinned.main, .85), 3)
		var ink := Skinned.ink if mine else Look.CHALK
		Look.put(front, str(k + 1), x + 8, y, 10.8, ink, Look.semi(), 1)
		Crest.paint(front, c.w.clubs[t[k]], Vector2(x + 26, y), 14)
		Look.put(front, c.w.clubs[t[k]].name, x + 40, y, 11.2, ink, Look.semi(), 0, w - 130)
		Look.put(front, str(r[0]), x + w - 64, y, 11, ink if mine else Look.HAZE, null, 1)
		Look.put(front, "%+d" % (r[4] - r[5]), x + w - 34, y, 11, ink if mine else Look.HAZE, null, 1)
		Look.put(front, str(r[6]), x + w - 4, y, 12.2, ink, Look.head(), 2)
		y += 16.4
	y += 8
	Look.put(front, "Last matches", x, y, 13.4, Look.CHALK, Look.head())
	y += 18
	if c.youth.last.is_empty():
		Look.put(front, "They play on Saturdays, from September to April", x, y, 11, Look.HAZE)
	for q: Array in c.youth.last:
		if y > high() - 6:
			break
		Look.box(front, Rect2(x, y - 7, 30, 14), Look.FIT if q[2] > q[3] else Color(Look.CHALK, .3) if q[2] == q[3] else Look.FLARE, 3)
		Look.put(front, "%d–%d" % [q[2], q[3]], x + 15, y - .4, 10.6, Color("#0c1510") if q[2] > q[3] else Color.WHITE, Look.bold(), 1)
		Look.put(front, c.w.clubs[q[1]].short + ("   " + ", ".join(q[4]) if not q[4].is_empty() else ""), x + 38, y, 11, Look.CHALK, null, 0, w - 40)
		y += 17
