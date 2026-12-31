class_name OfferSheet extends Sheet
## Another club wants one of his men.
var b: Dictionary
var words := ""
var fee := Slide.new()
var base := 1.0


func about(x: Dictionary) -> OfferSheet:
	b = x
	return self


func build() -> void:
	centre(430, 264)
	var p: Footballer = b.man
	base = maxf(b.fee, Market.ask(p, g.c.w))
	title = "%s want %s" % [g.c.w.clubs[b.club].short, p.last()]
	fee.value = clampf(b.fee * 1.12 / (base * 1.6), 0, 1)
	add(fee.at(box.position.x + 130, box.position.y + 176, 200))
	fee.moved.connect(func(_v): queue_redraw())
	var x := box.position.x + 18
	var y := box.end.y - 48
	var yes := add(Tap.new("Sell him", "club").at(x, y, 96, 34)) as Tap
	var ask := add(Tap.new("Ask for more").at(x + 106, y, 112, 34)) as Tap
	var no := add(Tap.new("Say no").at(x + 228, y, 78, 34)) as Tap
	if b.get("door", false):                                                 # nobody asks him: the player decides
		title = "%s pay his clause" % g.c.w.clubs[b.club].short
		fee.visible = false
		ask.visible = false
		no.visible = false
		yes.visible = false
		var talk := add(Tap.new("New contract", "club").at(x, y, 124, 34)) as Tap
		var wait_ := add(Tap.new("Let him decide").at(x + 134, y, 124, 34)) as Tap
		talk.tapped.connect(func():
			close()
			g.sheet(TalkSheet.new().about(p)))
		wait_.tapped.connect(close)
	yes.tapped.connect(func():
		g.say(g.c.accept(b))
		close())
	ask.tapped.connect(func():
		words = g.c.ask_more(b, _fee())
		if not g.c.bids.has(b):
			g.say(words)
			close()
		queue_redraw())
	no.tapped.connect(func():
		g.c.bids.erase(b)
		g.c.desk = g.c.desk.filter(func(m): return not (m.kind == "offer" and m.man == b.man))
		close())


func _fee() -> float:
	return Market.tidy(fee.value * base * 1.6)


func draw_inside() -> void:
	var p: Footballer = b.man
	var c := g.c
	var x := box.position.x + 18
	var y := box.position.y
	Look.put(self, "%s, %d, rating %d. Answer by %s." % [Footballer.PLACE[p.pos], p.age(c.w.day), roundi(p.rating), Day.WEEK[Day.week(b.until)]], x, y + 48, 12.5, Look.HAZE)
	Look.put(self, "They offer", x, y + 78, 12.5)
	Look.put(self, Money.text(b.fee), x + 112, y + 78, 21, Look.FIT if b.fee >= Market.worth(p, c.w.day) else Look.LAMP, Look.head())
	Look.put(self, "Worth", x, y + 104, 12.5)
	Look.put(self, Money.text(Market.worth(p, c.w.day)), x + 112, y + 104, 14, Look.CHALK, Look.head())
	var door: bool = b.get("door", false)
	if door:
		Look.lines(self, "%s has a release clause of %s. They need no yes from you. A new contract takes the clause away and keeps him." % [p.last(), Money.text(b.fee)], x, y + 136, box.size.x - 36, 12.5, Look.LAMP)
		return
	var t: Array = Deal.parts(b.fee, c.w.day, b)
	var how := []
	if t[1] > 0:
		how.append("%s now, %s in July %s" % [Money.text(t[0]), Money.text(t[1]), " and ".join(t[2].map(func(d): return str(Day.year(d))))])
	if b.get("share", 0.0) > 0:
		how.append("%d%% of a resale for you" % roundi(b.share * 100))
	if p.owed:
		how.append("%d%% goes to %s" % [roundi(p.owed[1] * 100), c.w.clubs[p.owed[0]].short])
	if how:
		Look.put(self, ". ".join(how), x, y + 128, 11.8, Look.CHALK, Look.semi(), 0, box.size.x - 36)
	if words:
		Look.put(self, words, x, y + 151, 12.5, Look.LAMP, Look.semi(), 0, box.size.x - 36)
	Look.put(self, "Ask for", x, y + 176, 12.5)
	Look.put(self, Money.text(_fee()), box.end.x - 18, y + 176, 14, Look.CHALK, Look.head(), 2)
