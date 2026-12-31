class_name TalkSheet extends Sheet
## A new contract for one of his own men.
var p: Footballer
var words := ""
var wage := Slide.new()
var years := Slide.new()
var bonus := Slide.new()
var top := 1.0


func about(who: Footballer) -> TalkSheet:
	p = who
	return self


func build() -> void:
	centre(420, 292)
	var c := g.c
	var want := Market.wish(p, c.club, c.w)
	top = want * 2.2
	title = p.name
	words = "%s, %d. He earns %s a week until %d." % [Footballer.PLACE[p.pos], p.age(c.w.day), Money.text(p.wage, false), Day.year(p.until)]
	if p.clause > 0:
		words += " A new contract ends his release clause of %s." % Money.text(p.clause)
	wage.value = clampf(want * 1.05 / top, 0, 1)
	years.value = .5 if p.years(c.w.day) < 30 else .25
	years.step = .25
	bonus.value = .3
	var x := box.position.x
	var y := box.position.y
	for k in 3:
		var s: Slide = [wage, years, bonus][k]
		add(s.at(x + 130, y + 112 + k * 30, 170))
		s.moved.connect(func(_v): queue_redraw())
	var yes := add(Tap.new("Offer this", "club").at(x + 18, box.end.y - 48, 130, 34)) as Tap
	var no := add(Tap.new("Not now").at(x + 158, box.end.y - 48, 90, 34)) as Tap
	yes.tapped.connect(_offer)
	no.tapped.connect(close)


func _wage() -> float: return Market.tidy(wage.value * top)
func _years() -> int: return 1 + roundi(years.value * 4)
func _bonus() -> float: return Market.tidy(bonus.value * _wage() * .4)


func _offer() -> void:
	var r := g.c.renew(p, _wage(), _years(), _bonus())
	if r.man:
		g.say("%s signs until %d" % [p.last(), Day.year(p.until)])
		close()
	else:
		words = r.says
		queue_redraw()


func draw_inside() -> void:
	var c := g.c
	var x := box.position.x + 18
	var y := box.position.y
	Look.lines(self, words, x, y + 52, box.size.x - 36, 12.5, Look.HAZE if not words.begins_with("“") else Look.LAMP)
	var says := [["Wage a week", Money.text(_wage(), false)], ["Years", str(_years())], ["Bonus for a win", Money.text(_bonus(), false)]]
	for k in 3:
		Look.put(self, says[k][0], x, y + 112 + k * 30, 12.5)
		Look.put(self, says[k][1], box.end.x - 18, y + 112 + k * 30, 14, Look.CHALK, Look.head(), 2)
	var h := Market.he_says(p, c.club, _wage(), _years(), _bonus(), c.w)
	Look.put(self, "Would he sign?", x, y + 206, 12.5)
	Look.put(self, "Yes" if h > .25 else "Perhaps" if h > -.15 else "No", x + 98, y + 206, 12.5, Look.FIT if h > .25 else Look.LAMP if h > -.15 else Look.FLARE, Look.semi())
	Look.put(self, "Wages now %s a week" % Money.text(c.club.wages()), box.end.x - 18, y + 206, 11.5, Look.HAZE, null, 2)
