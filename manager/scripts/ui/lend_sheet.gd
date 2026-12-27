class_name LendSheet extends Sheet
## Which club gets him until the summer?
var p: Footballer
var some := []
var list := Rows.new()


func about(who: Footballer, offers: Array) -> LendSheet:
	p = who
	some = offers
	return self


func build() -> void:
	centre(540, 78 + some.size() * 52 + 14)
	title = "%s on loan until %s" % [p.last(), Day.date(Loans.end(g.c))]
	add(Tap.new("Not now", "bare").at(box.end.x - 84, box.position.y + 8, 70, 32)).tapped.connect(close)
	add(list.at(box.position.x + 14, box.position.y + 70, box.size.x - 28, some.size() * 52))
	list.high = 52
	list.lines = false
	list.draw_row = _row
	list.fill(some.size())
	list.picked.connect(func(i):
		g.c.loans.send(g.c, p, some[i])
		Beep.play("level")
		g.say("%s goes to %s" % [p.last(), g.c.w.clubs[some[i][0]].short])
		var game := g
		close()
		if game.now == "player":
			game.go("squad"))


func draw_inside() -> void:
	Look.put(self, "Where he plays every week he learns most", box.position.x + 18, box.position.y + 50, 12, Look.HAZE)


func _row(on: Rows, i: int, q: Rect2) -> void:
	var c := g.c.w.clubs[some[i][0]]
	var l := g.c.w.leagues[c.league]
	var r := Rect2(q.position, q.size - Vector2(0, 6))
	var y := r.get_center().y
	Look.box(on, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92), 6)
	Crest.paint(on, c, Vector2(r.position.x + 24, y), 34)
	Look.put(on, c.name, r.position.x + 50, y - 9, 13.4, Look.CHALK, Look.bold(), 0, 180)
	Look.put(on, l.name, r.position.x + 50, y + 9, 10.8, Look.HAZE, null, 0, 180)
	var plays: float = some[i][1]
	Look.put(on, "Plays nearly always" if plays > .8 else "Plays often" if plays > .55 else "Plays now and then", r.position.x + 250, y - 9, 12, Look.FIT if plays > .8 else Look.CHALK if plays > .55 else Look.LAMP, Look.semi())
	Look.put(on, "They pay %d%% of his wage" % roundi(some[i][2] * 100), r.position.x + 250, y + 9, 10.8, Look.HAZE)
	var b := Rect2(r.end.x - 82, y - 15, 72, 30)
	Look.gloss(on, b, Look.GO, false, 5)
	Look.put(on, "Go", b.get_center().x, y - .5, 13, Look.go_ink(), Look.semi(), 1)
