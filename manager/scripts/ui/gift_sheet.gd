class_name GiftSheet extends Sheet
## A title has been won: he chooses the special skill, then the man who gets it.
var n := 0
var list := Rows.new()
var pick := Rows.new()
var skill := 0
var men: Array[Footballer] = []


func about(which := 0) -> GiftSheet:
	n = which
	return self


func build() -> void:
	centre(640, size.y - 24)
	n = clampi(n, 0, maxi(0, g.c.gifts.size() - 1))
	if g.c.gifts.is_empty():
		title = "No prize is waiting"
	else:
		title = "Special skill, level %d" % g.c.gifts[n][1]
	add(Tap.new("Later", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	var y := box.position.y + 74
	var h := box.end.y - y - 12
	add(pick.at(box.position.x + 14, y, 250, h))
	pick.high = 40
	pick.draw_row = _skill
	pick.chosen = 0
	pick.picked.connect(func(k):
		skill = k
		pick.chosen = k
		pick.queue_redraw()
		_men())
	pick.fill(Footballer.KNACKS.size())
	add(list.at(box.position.x + 278, y, box.size.x - 292, h))
	list.high = 44
	list.draw_row = _man
	list.picked.connect(func(i): _give(men[i]))
	_men()


func _men() -> void:
	men.assign(g.c.club.men.filter(func(p): return Footballer.KNACKS[skill][2].has(p.pos) and p.level(skill) < Footballer.TOP))
	men.sort_custom(func(a, b): return a.rating > b.rating)
	list.pos = 0
	list.fill(men.size())
	queue_redraw()


func _give(p: Footballer) -> void:
	if g.c.gifts.is_empty():
		return
	if not p.has(skill) and p.knacks().size() >= Footballer.MOST:
		var some := Array(p.knacks()).filter(func(k): return p._own.has(k))
		if some.is_empty():
			g.say("%s has four skills he was born with" % p.last())
			return
		g.sheet(ChoiceSheet.new().about("Which one goes?", some.map(func(k): return Footballer.KNACKS[k][0]), -1, func(j): _done(p, some[j]), 2))
		return
	_done(p, -1)


func _done(p: Footballer, off: int) -> void:
	var no: String = g.c.give_skill(n, p, skill, off)
	if no:
		Beep.play("no")
		g.say(no)
		return
	Beep.play("level")
	g.say("%s: %s, level %d" % [p.last(), Footballer.KNACKS[skill][0].to_lower(), p.level(skill)])
	var game := g
	close()
	game.fresh()


func _skill(on: Rows, i: int, r: Rect2) -> void:
	var k: Array = Footballer.KNACKS[i]
	Look.put(on, k[0], r.position.x + 8, r.position.y + 13, 12.6, Look.CHALK, Look.semi(), 0, r.size.x - 16)
	Look.put(on, k[1], r.position.x + 8, r.position.y + 28, 10, Look.HAZE, null, 0, r.size.x - 16)


func _man(on: Rows, i: int, r: Rect2) -> void:
	var p := men[i]
	Look.face(on, Rect2(r.position.x + 4, r.position.y + 5, 34, 34), p)
	Look.put(on, p.name, r.position.x + 47, r.position.y + 14, 12.6, Look.CHALK, Look.semi(), 0, 150)
	var has_ := p.level(skill) if p.has(skill) else 0
	var gets: int = maxi(has_ + 2, g.c.gifts[n][1]) if has_ and not g.c.gifts.is_empty() else 0
	Look.put(on, "Level %d, rises to %d" % [has_, mini(Footballer.TOP, gets)] if has_ else "%d of %d skills" % [p.knacks().size(), Footballer.MOST], r.position.x + 47, r.position.y + 30, 10.4, Look.FIT if has_ else Look.HAZE)
	Look.put(on, Footballer.POS[p.pos], r.end.x - 58, r.get_center().y, 12, Look.HAZE, Look.semi(), 2)
	Look.put(on, str(roundi(p.rating)), r.end.x - 14, r.get_center().y, 17, Look.CHALK, Look.head(), 2)


func draw_inside() -> void:
	if g.c.gifts.is_empty():
		return
	Look.put(self, "Your prize for the %s. First the skill, then the man." % g.c.gifts[n][0], box.position.x + 18, box.position.y + 50, 12, Look.HAZE)
	if men.is_empty():
		Look.put(self, "Nobody of yours plays where this helps", box.position.x + 290, box.position.y + 96, 12, Look.HAZE)
