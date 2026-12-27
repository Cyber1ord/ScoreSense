class_name LeaveSheet extends Sheet
## He wants to part with a man: put him up for sale, or end the contract.
var p: Footballer
var sure := false


func about(who: Footballer) -> LeaveSheet:
	p = who
	return self


func build() -> void:
	centre(480, 214)
	title = p.name
	var x := box.position.x + 18
	var y := box.end.y - 48
	var a := add(Tap.new("Take him off the list" if p.sale else "Put him up for sale", "club").at(x, y, 138, 34)) as Tap
	var b := add(Tap.new("End his contract").at(x + 146, y, 118, 34)) as Tap
	var d := add(Tap.new("Keep him").at(x + 372, y, 74, 34)) as Tap
	var e := add(Tap.new("Send on loan").at(x + 270, y, 96, 34)) as Tap
	e.tapped.connect(func():
		var game := g
		close()
		LoanSheet.lend(game, p))
	a.tapped.connect(func():
		p.sale = not p.sale
		if p.sale:
			p.mood = maxf(5, p.mood - 6)
			g.say("%s is for sale" % p.last())
		close())
	b.tapped.connect(func():
		if not sure:
			sure = true
			b.say("Yes, let him go")
			b.kind = "full"
			b.queue_redraw()
			queue_redraw()
			return
		var cost := g.c.fire(p)
		g.say("%s has left. It cost %s" % [p.last(), Money.text(cost)])
		close())
	d.tapped.connect(close)


func draw_inside() -> void:
	var c := g.c
	var x := box.position.x + 18
	var y := box.position.y
	Look.put(self, "%s, %d, contract until %d" % [Footballer.PLACE[p.pos], p.age(c.w.day), Day.year(p.until)], x, y + 48, 12.5, Look.HAZE)
	Look.put(self, "Worth", x, y + 76, 12.5)
	Look.put(self, Money.text(Market.worth(p, c.w.day)), x + 130, y + 76, 14, Look.CHALK, Look.head())
	Look.put(self, "Wage a week", x, y + 98, 12.5)
	Look.put(self, Money.text(p.wage, false), x + 130, y + 98, 14, Look.CHALK, Look.head())
	var o := World.window(c.w.day)
	var t := "Clubs ask for men who are for sale more often, and pay a little less." if o else "Other clubs can buy again from %s." % Day.date(World.opens(c.w.day))
	if sure:
		t = "He gets %s and leaves today. Nobody pays a fee." % Money.text(Market.tidy(p.wage * clampf((p.until - c.w.day) / 7.0, 4, 60) * .5))
	Look.lines(self, t, x, y + 128, box.size.x - 36, 12.5, Look.LAMP if sure else Look.HAZE)
