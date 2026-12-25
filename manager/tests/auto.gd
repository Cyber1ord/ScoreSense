extends SceneTree
## A simple manager plays a career by himself: does the money, the board and the energy make sense?
## godot --headless --script tests/auto.gd -- club seed years
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var name_ := a[0] if a.size() > 0 else "Arsenal"
	var w := World.fresh(int(a[1]) if a.size() > 1 else 3)
	var years := int(a[2]) if a.size() > 2 else 2
	var c := -1
	for k in w.clubs:
		if k.name == name_ or k.short == name_:
			c = k.i
	var me := Career.take(w, c)
	print(name_, " starts: ", Money.text(me.club.cash), ", wages a week ", Money.text(me.club.wages()), ", ", me.club.plan.shape, ", eleven ", ", ".join(me.club.plan.xi.map(func(p): return "%s %d" % [p.last(), roundi(p.rating)])))
	print("   aims: ", ", ".join(me.aims.map(func(x): return x.text)), "; houses ", me.house, "; sponsor ", me.sponsor)
	var t := Time.get_ticks_msec()
	var low := 100.0
	var worst := 0
	var said := {}
	var last := 0
	var ko := []
	for d in years * 365:
		var g := me.match_today()
		if not g.is_empty():
			ko.append(me.eleven_energy())
			me.club.plan.pick(me.club.men, w.day)                            # his only idea: the best eleven of today
			var o := me.odds(g)
			var m := me.kick_off(false)
			m.finish()
			var s := me.full_time(m)
			low = minf(low, me.eleven_energy())
			if last < 3:
				last += 1
				print("   ", Day.long(w.day), ": ", s.home.short, " ", s.score[0], " - ", s.score[1], " ", s.away.short, ", chance ", roundi(o[0] * 100), "%, slip ", s.rows.map(func(r): return "%s %s" % [r[0], Money.text(r[1], false)]), " = ", Money.text(s.sum, false), ", board ", s.trust, ", mood ", s.mood, ", best ", s.best[0].last(), " %.1f" % s.best[1], " | ", s.get("next", ""))
		for m in me.desk:
			if m.day == w.day:
				said[m.kind] = said.get(m.kind, 0) + 1
				if m.kind == "contract" and m.man:
					me.renew(m.man, Market.tidy(Market.wish(m.man, me.club, w) * 1.12), 4 if m.man.years(w.day) < 28 else 2, Market.tidy(m.man.wage * .06))
		for b in me.bids.duplicate():
			if b.fee > Market.ask(b.man, w) * .98 and not me.club.plan.xi.has(b.man):
				me.accept(b)
			else:
				me.bids.erase(b)
		if World.window(w.day) > 0 and me.club.men.size() < 30 and w.day % 3 == 0 and me.club.cash > 1e5:
			_shop(me)
		var u := Time.get_ticks_usec()
		me.next_day()
		worst = maxi(worst, Time.get_ticks_usec() - u)
		var p := Day.parts(w.day)
		if p[2] == 1 and p[1] in [1, 4, 7, 10]:
			var b := me.season_books()
			print(Day.brief(w.day), " ", p[0], ": ", Money.text(me.club.cash), " trust ", roundi(me.trust), " packs ", me.packs, " place ", me.league().place(w, c), " in ", me.league().code, " played ", me.club.row[0], " points ", me.club.row[6], " men ", me.club.men.size(), " level %.1f" % me.club.level, " mood ", roundi(me.club.men.reduce(func(x, y): return x + y.mood, 0.0) / me.club.men.size()), " | ", ", ".join(b.keys().map(func(k): return "%s %s" % [k, Money.text(b[k])])))
			if p[1] == 7:
				print("   seasons ", me.seasons, " energy at kick-off ", roundi(ko.reduce(func(x, y): return x + y, 0.0) / maxi(1, ko.size())), " aims ", me.aims.map(func(x): return x.text))
				ko.clear()
		if me.sacked:
			print("SACKED on ", Day.long(w.day))
			break
	print("said ", said, ", lowest energy after a match ", roundi(low), ", longest day ", worst / 1000, " ms, ", Time.get_ticks_msec() - t, " ms in all")
	quit()


func _shop(me: Career) -> void:
	var w := me.w
	var weak := 0
	var least := INF
	for i in 11:
		var place: int = me.club.plan.places()[i][0]
		var x: float = me.club.plan.xi[i].at(place) if me.club.plan.xi[i] else 0.0
		if x < least:
			least = x
			weak = place
	var best: Footballer = null
	var good := least + .8
	for k in 400:
		var p: Footballer = w.by_place[weak][w.dice.randi_range(0, w.by_place[weak].size() - 1)]
		if p.club == me.club.i or p.club < -1 or w.moved.has(p) or p.years(w.day) > 31:
			continue
		var fee := Market.ask(p, w) if p.club >= 0 else 0.0
		if fee < me.club.cash * .6 and p.rating > good and Market.he_says(p, me.club, Market.wish(p, me.club, w) * 1.1, 4, 0, w) > 0:
			good = p.rating
			best = p
	if best:
		me.bid(best, Market.ask(best, w) * 1.03 if best.club >= 0 else 0.0, Market.tidy(Market.wish(best, me.club, w) * 1.12), 4, 0)
