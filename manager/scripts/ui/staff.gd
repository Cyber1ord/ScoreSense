extends Page
## The coaches: five places, and who looks for work.
var list := Rows.new()
var front := Control.new()
var place := 0
var tabs: Array[Tap] = []
var some := []                                                               # the numbers of those who look for work, for this place
static var _faces := {}


func _ready() -> void:
	add(front)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	for k in 5:
		var t := add(Tap.new("", "bare")) as Tap
		t.modulate.a = 0
		t.tapped.connect(func():
			place = k
			fresh())
		tabs.append(t)
	add(list)
	list.lines = false
	list.high = 58
	list.draw_row = _row
	list.picked.connect(func(i): _hire(some[i]))


func veil() -> Array:
	return [.97, .97, .97]


func go_box() -> Rect2:
	return Rect2()


func open(_what = null) -> void:
	place = 0


func card(k: int) -> Rect2:
	var w := (wide() - 28 - 4 * 8) / 5.0
	return Rect2(14 + k * (w + 8), 78, w, 150)


func fresh() -> void:
	some.clear()
	for k in g.c.coaches.seeking.size():
		if g.c.coaches.seeking[k][0] == place:
			some.append(k)
	for k in 5:
		tabs[k].position = card(k).position
		tabs[k].size = card(k).size
	front.size = size
	list.at(14, 262, wide() - 28, high() - 268)
	list.fill(some.size())
	front.queue_redraw()
	super()


func _hire(k: int) -> void:
	var q: Array = g.c.coaches.seeking[k]
	var had: Dictionary = g.c.coaches.men[q[0]]
	g.sheet(ChoiceSheet.new().about("Take %s?" % q[1].name, ["Yes", "No"], -1, func(j):
		if j == 0:
			var no := g.c.coaches.hire(g.c, k)
			Beep.play("no" if no else "level")
			g.say(no if no else "%s begins tomorrow%s" % [q[1].name, ", %s has left" % had.name if not had.is_empty() else ""])
			g.fresh(), 2))


## a face for a coach: he wears the club's shirt like everybody at training
func face(q: Dictionary) -> Footballer:
	if not _faces.has(q.id):
		var p := Footballer.new()
		p.id = q.id
		p.name = q.name
		p.nation = q.nation
		p.born = q.born
		p.pos = 5
		p.shape(60)
		_faces[q.id] = p
	_faces[q.id].club = g.c.club.i
	return _faces[q.id]


func _draw() -> void:
	Look.ground(self, Rect2(-60, 38, wide() + 160, high()))


func _front() -> void:
	var c := g.c
	Look.put(front, "Your coaches", 16, 59, 15, Look.CHALK, Look.head())
	Look.put(front, "%s a week for all of them" % Money.text(c.coaches.wages(), false), wide() - 16, 59, 11.6, Look.HAZE, null, 2)
	for k in 5:
		var r := card(k)
		var q: Dictionary = c.coaches.men[k]
		Look.fade(front, r, Look.hue(Color("#3d6586"), Color("#59616d")), Look.hue(Color("#1c3245"), Color("#2a2e35")), 7)
		Look.ring(front, r, Look.CHALK if k == place else Color(Look.CHALK, .25), 7, 2.2 if k == place else 1.1)
		Look.put(front, Coaches.PLACES[k][0], r.position.x + 10, r.position.y + 15, 14.5, Look.CHALK, Look.head())
		if q.is_empty():
			Look.put(front, "Nobody", r.get_center().x, r.position.y + 66, 14, Look.HAZE, Look.semi(), 1)
		else:
			Look.face(front, Rect2(r.get_center().x - 33, r.position.y + 27, 66, 66), face(q))
			Look.stars(front, r.position.x + 10, r.position.y + 105, q.stars, 11)
			Look.put(front, q.name, r.position.x + 10, r.position.y + 121, 11.4, Look.CHALK, Look.semi(), 0, r.size.x - 18)
		Look.put(front, "+%d%% learning" % roundi(c.coaches.stars(k) * Coaches.EACH * 100), r.position.x + 10, r.position.y + 138, 11, Look.FIT if c.coaches.stars(k) else Look.HAZE, Look.semi())
	Look.put(front, "%s: who looks for work" % Coaches.PLACES[place][0], 16, 247, 14, Look.CHALK, Look.head())
	Look.put(front, "New names on the first of every month", wide() - 16, 247, 11.2, Look.HAZE, null, 2)


func _row(on: Rows, i: int, q: Rect2) -> void:
	var c := g.c
	var x: Dictionary = c.coaches.seeking[some[i]][1]
	var r := Rect2(q.position, q.size - Vector2(9, 6))
	var y := r.get_center().y
	Look.box(on, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6)
	Look.face(on, Rect2(r.position.x + 4, r.position.y + 3, r.size.y - 6, r.size.y - 6), face(x), Color(Look.CHALK, .12), 5)
	Look.put(on, x.name, r.position.x + 62, y - 9, 13.6, Look.CHALK, Look.bold(), 0, 210)
	Look.stars(on, r.position.x + 62, y + 11, x.stars, 12)
	Look.put(on, "%s: +%d%%" % [Coaches.PLACES[place][1], roundi(x.stars * Coaches.EACH * 100)], r.position.x + 290, y - 9, 12, Look.CHALK, null, 0, 240)
	var had := c.coaches.stars(place)
	Look.put(on, "Now +%d%%" % roundi(had * Coaches.EACH * 100), r.position.x + 290, y + 10, 11.2, Look.HAZE)
	Look.put(on, "%s a week" % Money.text(x.wage, false), r.end.x - 116, y, 13.4, Look.CHALK, Look.head(), 2)
	var b := Rect2(r.end.x - 98, y - 15, 88, 30)
	Look.gloss(on, b, Look.GO if x.stars > had else Look.BLUE, false, 5)
	Look.put(on, "Take him", b.get_center().x, y - .5, 12.6, Look.go_ink() if x.stars > had else Look.CHALK, Look.semi(), 1)
