class_name BoySheet extends Sheet
## One of the boys: what he can do, special attention, a contract.
var p: Footballer
var man := Figure.new()
var sure := false


func about(who: Footballer) -> BoySheet:
	p = who
	return self


func build() -> void:
	centre(620, 330)
	title = p.name
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	man.wear(p, g.c.w, g.c.club.home_kit if p.pos else Kits.keeper(g.c.club.home_kit, g.c.club.away_kit, 0))
	man.turn = 1.0
	man.turn_to = .2
	man.at(box.position.x + 6, box.position.y + 44, 170, box.size.y - 50)
	man.frame = Vector2(.62, 1.98)
	add(man)
	var y := g.c.youth
	var x := box.position.x + 190
	var yy := box.end.y - 46
	var up := add(Tap.new("Into the first team", "go").at(x, yy, 142, 34)) as Tap
	up.tapped.connect(func():
		var no := y.promote(g.c, p)
		if no:
			g.say(no)
			return
		var game := g
		game.say("%s has a contract until %d" % [p.last(), Day.year(p.until)])
		close()
		game.go("squad", p))
	var on: bool = y.talents.has(p.id)
	var t := add(Tap.new("No special attention" if on else "Special attention").at(x + 150, yy, 142, 34)) as Tap
	t.tapped.connect(func():
		if on:
			y.watch(p, -1)
			close()
			return
		if y.talents.size() >= Youth.TALENTS:
			g.say("Three boys get special attention already")
			return
		g.sheet(ChoiceSheet.new().about("What should %s work on?" % p.last(), Youth.WAYS, -1, func(k):
			y.watch(p, k)
			close())))
	var no := add(Tap.new("Let him go").at(x + 300, yy, 104, 34)) as Tap
	no.tapped.connect(func():
		if not sure:
			sure = true
			no.kind = "full"
			no.say("Yes, he leaves")
			no.queue_redraw()
			return
		y.let_go(p)
		close())


func draw_inside() -> void:
	var c := g.c
	var x := box.position.x + 192
	var y := box.position.y + 52
	Look.flag(self, Look.nation(c.w, p), x, y, 16)
	Look.put(self, "%s, %d years, %d cm" % [Footballer.PLACE[p.pos], p.age(c.w.day), p.cm], x + 23, y, 12.2, Look.HAZE)
	for k: Array in [[str(roundi(p.rating)), "Now"], [str(roundi(p.top)), "Could reach"], ["+%.1f" % c.youth.gain(c, p), "In a year"], [str(p.apps), "Games"], [str(p.goals), "Goals"]]:
		var i: int = ["Now", "Could reach", "In a year", "Games", "Goals"].find(k[1])
		Look.put(self, k[0], x + 34 + i * 82, y + 32, 24, Look.FIT if i == 1 and p.top >= c.club.level else Look.CHALK, Look.head(), 1)
		Look.put(self, k[1], x + 34 + i * 82, y + 52, 10.4, Look.HAZE, null, 1)
	var order := [0, 1, 2, 3, 4, 5, 6, 8] if p.pos else [7, 0, 2, 5]
	for k in order.size():
		var v := p.s[order[k]]
		@warning_ignore("integer_division")
		var o := Vector2(x + (k % 2) * 208, y + 82 + (k / 2) * 23)
		Look.put(self, Footballer.SKILLS[order[k]], o.x, o.y, 11.6, Look.HAZE)
		Look.bar(self, Rect2(o.x + 72, o.y - 2.8, 88, 5.6), v / 100.0, Look.FIT if v >= 80 else Look.CHALK)
		Look.put(self, str(roundi(v)), o.x + 190, o.y, 13.4, Look.CHALK, Look.head(), 2)
	Look.put(self, "“%s”" % _says(), x, y + 190, 12, Look.LAMP, Look.semi(), 0, box.end.x - x - 18)


func _says() -> String:
	var c := g.c
	var d := p.rating - c.club.level
	if d > -5:
		return "He can play for the first team today."
	if d > -11:
		return "On the bench he would learn. A loan would help him more."
	if p.top > c.club.level + 3:
		return "One day he will be better than those you have now."
	if p.top > c.club.level - 5:
		return "He can become a good man for the squad."
	return "It will hardly be enough for this club."
