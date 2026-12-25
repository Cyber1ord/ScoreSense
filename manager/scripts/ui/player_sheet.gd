class_name PlayerSheet extends Sheet
## A player of any club in full.
var p: Footballer
var man := Figure.new()


func about(who: Footballer) -> PlayerSheet:
	p = who
	return self


func build() -> void:
	centre(520, 340)
	var c: Club = g.c.w.clubs[p.club] if p.club >= 0 else null
	add(man.at(box.position.x + 6, box.position.y + 20, 176, box.size.y - 20))
	man.frame = Vector2(.42, 1.98)
	var kit: Array = c.home_kit if c else ["#5b6b80", "#5b6b80", "#33435c", "#33435c", "#5b6b80", "#5b6b80", "#ffffff", "#ffffff", "", 0, 2]
	if p.pos == 0 and c:
		kit = Kits.keeper(c.home_kit, c.away_kit, 0)
	man.wear(p, g.c.w, kit)
	man.turn = .6
	man.turn_to = .12
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


func draw_inside() -> void:
	var c := g.c
	var x := box.position.x + 196
	var r := box.end.x - 20
	var y := box.position.y
	Look.put(self, p.name, x, y + 26, 21, Look.CHALK, Look.head(), 0, r - x - 60)
	Look.put(self, "%s, %d, %s%s" % [Footballer.PLACE[p.pos], p.age(c.w.day), Look.nation(c.w, p), ", %d cm" % p.cm if p.cm else ""], x, y + 47, 12, Look.HAZE)
	Look.put(self, "%s, contract until %d" % [c.w.clubs[p.club].name, Day.year(p.until)] if p.club >= 0 else "No club", x, y + 64, 12, Look.HAZE)
	Look.put(self, str(roundi(p.rating)), x + 34, y + 96, 34, Look.CHALK, Look.head(), 1)
	Look.put(self, "Rating", x + 34, y + 120, 11, Look.HAZE, null, 1)
	var t := c.could_reach(p)
	Look.put(self, str(t.x) if t.y - t.x < 2 else "%d–%d" % [t.x, t.y], x + 118, y + 96, 26, Look.CHALK, Look.head(), 1)
	Look.put(self, "Could reach", x + 118, y + 120, 11, Look.HAZE, null, 1)
	Look.put(self, Money.text(Market.worth(p, c.w.day)), x + 218, y + 96, 26, Look.CHALK, Look.head(), 1)
	Look.put(self, "Worth", x + 218, y + 120, 11, Look.HAZE, null, 1)
	var order_ := [0, 1, 2, 3, 4, 5, 6, 8] if p.pos else [7, 0, 2, 5, 8]
	for k in order_.size():
		var i: int = order_[k]
		@warning_ignore("integer_division")
		var a := x + (k / 4) * 152
		var b := y + 146 + (k % 4) * 21
		Look.put(self, Footballer.SKILLS[i], a, b, 12.5)
		Look.bar(self, Rect2(a + 66, b - 3, 44, 6), p.s[i] / 100.0)
		Look.put(self, str(roundi(p.s[i])), a + 134, b, 13.5, Look.CHALK, Look.head(), 2)
	Look.put(self, "This season", x, y + 244, 12.5, Look.CHALK, Look.semi())
	Look.put(self, "%d %s, %d %s, %d %s%s" % [p.apps, "match" if p.apps == 1 else "matches", p.goals, "goal" if p.goals == 1 else "goals", p.helps, "assist" if p.helps == 1 else "assists", ", mark %.1f" % p.mark() if p.played else ""], x, y + 262, 12.5, Look.HAZE)
	var past := p.old.slice(-2)
	for k in past.size():
		var q: Array = past[k]
		Look.put(self, "%d: %s, %d matches, %d goals" % [q[0], q[1], q[2], q[3]], x, y + 282 + k * 17, 12, Look.HAZE)
