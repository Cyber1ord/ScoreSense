class_name LoanSheet extends Sheet
## Everybody who is on loan: his men at other clubs, and others' men with him.
var list := Rows.new()
var some := []


func build() -> void:
	some = g.c.loans.out_(g.c) + g.c.loans.in_(g.c)
	centre(640, 330)
	title = "Loans"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	add(list.at(box.position.x + 14, box.position.y + 66, box.size.x - 28, box.size.y - 122))
	list.high = 46
	list.lines = false
	list.draw_row = _row
	list.fill(some.size())
	list.picked.connect(func(i):
		var p: Footballer = some[i].man
		if p.club == g.c.club.i:
			var game := g
			close()
			game.go("squad", p))
	add(Tap.new("Lend one of yours").at(box.position.x + 16, box.end.y - 46, 150, 34)).tapped.connect(func():
		var c := g.c
		var men := c.club.men.filter(func(p): return c.loans.stays(c, p) == "" and not c.club.plan.xi.has(p))
		if men.is_empty():
			g.say("The window is closed until %s" % Day.date(World.opens(c.w.day)) if World.window(c.w.day) == 0 else "Nobody can go now")
			return
		men.sort_custom(func(a, b): return a.top - a.rating > b.top - b.rating)
		men = men.slice(0, 18)
		g.sheet(ChoiceSheet.new().about("Who should play somewhere else?", men.map(func(p): return "%s %d" % [p.last(), roundi(p.rating)]), -1, func(k):
			var game := g
			close()
			LoanSheet.lend(game, men[k]))))
	add(Tap.new("Find somebody to borrow").at(box.position.x + 174, box.end.y - 46, 188, 34)).tapped.connect(func():
		var game := g
		close()
		game.go("transfers", "all")
		game.say("Choose a player, then “Borrow him”"))


## the clubs that would take him
static func lend(g: Game, p: Footballer) -> void:
	var c := g.c
	var no := c.loans.stays(c, p)
	if no:
		g.say(no)
		return
	var some_ := c.loans.wants(c, p)
	if some_.is_empty():
		g.say("No club asks for him now. Try again in two weeks")
		return
	g.sheet(LendSheet.new().about(p, some_))


func draw_inside() -> void:
	var c := g.c
	var o := World.window(c.w.day)
	Look.put(self, "%d of %d away, %d of %d with you. %s" % [c.loans.out_(c).size(), Loans.OUT, c.loans.in_(c).size(), Loans.IN, "The window closes on %s" % Day.date(o) if o else "The window opens on %s" % Day.date(World.opens(c.w.day))],
		box.position.x + 18, box.position.y + 48, 11.8, Look.HAZE)
	if some.is_empty():
		Look.lines(self, "Nobody is on loan. A young man who does not play here gets better where he plays every week.", box.position.x + 18, box.position.y + 96, box.size.x - 40, 13, Look.CHALK)


func _row(on: Rows, i: int, q: Rect2) -> void:
	var c := g.c
	var l: Dictionary = some[i]
	var p: Footballer = l.man
	var mine: bool = l.from == c.club.i
	var other := c.w.clubs[l.to if mine else l.from]
	var r := Rect2(q.position, q.size - Vector2(8, 5))
	var y := r.get_center().y
	Look.box(on, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6)
	Look.face(on, Rect2(r.position.x + 3, r.position.y + 1, r.size.y - 2, r.size.y - 2), p, Color(Look.tone(p.pos), .55), 5)
	Look.put(on, p.name, r.position.x + 48, y - 8, 12.6, Look.CHALK, Look.bold(), 0, 160)
	Look.put(on, "%s, until %s" % [Footballer.POS[p.pos], Day.date(l.until)], r.position.x + 48, y + 9, 10.8, Look.HAZE)
	Crest.paint(on, other, Vector2(r.position.x + 236, y), 28)
	Look.put(on, ("at %s" if mine else "from %s") % other.short, r.position.x + 258, y - 8, 12, Look.CHALK, Look.semi(), 0, 130)
	Look.put(on, "%d matches, %d goals" % [maxi(0, p.apps - l.apps), maxi(0, p.goals - l.goals)], r.position.x + 258, y + 9, 10.8, Look.HAZE)
	Look.put(on, str(roundi(p.rating)), r.end.x - 74, y, 18, Look.CHALK, Look.head(), 2)
	var d: float = p.rating - l.rating
	Look.put(on, "%+.1f" % d, r.end.x - 14, y, 13, Look.FIT if d > .04 else Look.HAZE, Look.head(), 2)
