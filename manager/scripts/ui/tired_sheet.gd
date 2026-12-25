class_name TiredSheet extends Sheet
## A man is tired before a match: rest him or give him energy.
var p: Footballer


func about(who: Footballer) -> TiredSheet:
	p = who
	return self


func build() -> void:
	centre(390, 178)
	title = "%s is tired" % p.last()
	var x := box.position.x + 18
	var y := box.end.y - 48
	var a := add(Tap.new("Give him energy", "club").at(x, y, 124, 34)) as Tap
	a.tapped.connect(func():
		var why := g.c.care("man", p, false)
		if why:                                                              # neither packs nor points: there he can also pay with money
			var to := g
			close()
			to.sheet(CareSheet.new().about(p))
			to.say(why)
			return
		g.say("%s has %d energy now" % [p.last(), roundi(p.energy)])
		g.c.desk = g.c.desk.filter(func(m): return not (m.kind == "tired" and m.man == p))
		close())
	var b := add(Tap.new("Rest him").at(x + 132, y, 92, 34)) as Tap
	b.tapped.connect(func():
		var i := g.c.club.plan.xi.find(p)
		if i >= 0:
			var place: int = g.c.club.plan.places()[i][0]
			var best: Footballer = null
			for q in g.c.club.men:
				if q != p and not g.c.club.plan.xi.has(q) and q.can_play(g.c.w.day) and (q.pos == 0) == (place == 0) and (best == null or Plan.want(q, place, g.c.w.day, 1.0) > Plan.want(best, place, g.c.w.day, 1.0)):
					best = q
			if best:
				g.c.club.plan.xi[i] = best
				g.c.club.plan.bench.erase(best)
				g.c.club.plan.repair(g.c.club.men, g.c.w.day)
				g.say("%s plays instead" % best.last())
		g.c.desk = g.c.desk.filter(func(m): return not (m.kind == "tired" and m.man == p))
		close())
	add(Tap.new("He plays").at(x + 232, y, 86, 34)).tapped.connect(close)


func draw_inside() -> void:
	var x := box.position.x + 18
	var y := box.position.y
	var s := Skinned.disc(g.c.club, p)
	Look.disc(self, Vector2(box.end.x - 44, y + 44), 24, p.num, p.energy, s[0], s[1])
	Look.put(self, "His energy is %d. Under 75 he plays worse." % roundi(p.energy), x, y + 54, 12.5, Look.HAZE, null, 0, box.size.x - 96)
	Look.put(self, "%d more for %s." % [int(Career.PACK), "one of your %d packs" % g.c.packs if g.c.packs > 1 else "your last pack" if g.c.packs else "%d points, you have %d" % [g.c.care_cost("man", false), g.c.stars]], x, y + 76, 12.5, Look.HAZE, null, 0, box.size.x - 96)
	var m := g.c.next_match()
	if not m.is_empty():
		Look.put(self, "Next match: %s" % Day.full(m[0]), x, y + 98, 12.5)
