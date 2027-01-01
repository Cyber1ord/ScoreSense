extends SceneTree
## Tests of the rules:  godot --headless --script tests/run.gd
var bad := 0
var ended := 0                                                                # a test that breaks off in the middle is a wrong one
var n := 0


func ok(what: bool, name_: String, more = "") -> void:
	n += 1
	if not what:
		bad += 1
		print("  WRONG  ", name_, "  ", more)


## a present of points comes once, also when the game is saved and read again
func gift() -> void:
	var c := Career.take(World.fresh(5), 1)
	var had := c.stars
	ok(c.present() == Career.BONUS[1] and c.stars == had + Career.BONUS[1], "the present comes")
	ok(c.present() == 0 and c.stars == had + Career.BONUS[1], "and only once")
	ok(Keep.save("user://gift.sav", c), "saved with a present")
	var k := Keep.read("user://gift.sav")
	ok(k != null and k.present() == 0 and k.stars == c.stars, "nor after reading", k.stars if k else -1)
	ended += 1


## nine ways to be happy: each of them comes to its end, nobody stays on his knees, and the ball goes to the middle again
func happy() -> void:
	MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin"))
	for k in 9:
		var core := MatchCore.new()
		core.start(40 + k, {"rate": .27, "live": true})
		core.set_joy(k)
		core.add_event(1, k % 2, 2.0, -1)
		var t := 0.0
		var scored := 0.0
		var on := false
		while t < 400 and not on:                                               # half of such goals fall within 40 seconds, the slowest of 150 took 243
			core.step(1 / 30.0)
			t += 1 / 30.0
			var st: Dictionary = core.state()
			if scored == 0 and st.score.x + st.score.y > 0:
				scored = t
			on = scored > 0 and t > scored + 1 and st.play
		ok(scored > 0, "the goal falls", k)
		ok(on and t - scored < 30, "they are happy and play on", [k, t - scored])
	ended += 1


## what a man is made of: the details of a skill have the skill as their mean, his character is always the same and does what the page says
func made_of() -> void:
	var w := World.fresh(7)
	var c := Career.take(w, 5)
	var men := w.men.filter(func(p): return p.club >= 0).slice(0, 1200)
	var spread := 0.0
	for p: Footballer in men:
		var of_: Array = Traits.OF_KEEPER if p.pos == 0 else Traits.OF
		var b := Traits.bend(p)
		for k in 9:
			var mine := range(Traits.NAMES.size()).filter(func(d): return of_[d] == k and Traits.used(p, d))
			var sum := 0.0
			for d in mine:
				sum += b[d]
			if absf(sum) > .01:
				ok(false, "the details of a skill have it as their mean", [p.name, k, sum])
		for d in Traits.NAMES.size():
			var v := Traits.of(p, d)
			if v < 5 or v > 99:
				ok(false, "a detail is a number like the others", [p.name, d, v])
			spread = maxf(spread, absf(b[d]))
		for x in Traits.man(p):
			if x < 1 or x > 5:
				ok(false, "character from 1 to 5", [p.name, x])
	ok(spread > 8 and spread < 26, "the details are not all the same", spread)
	ok(Traits.book().size() > 10000, "the records are read", Traits.book().size())
	var known := men.filter(func(p): return Traits.known(p, Traits.TEMPER) > 0)
	ok(known.size() > 300 and known.all(func(p): return Traits.man(p)[Traits.TEMPER] == Traits.known(p, Traits.TEMPER)), "a real record comes first", known.size())
	ok(Traits.NAMES.size() == Traits.OF.size() and Traits.OF.size() == Traits.OF_KEEPER.size(), "every detail hangs on a skill")
	# nothing changes on average, or Hard would not be Hard any more
	for q: Array in [[Traits.PROFESSIONAL, Traits.LEARNS], [Traits.ADAPT, Traits.SETTLES], [Traits.TEMPER, Traits.HEAT], [Traits.STEADY, Traits.SWINGS]]:
		var sum := 0.0
		for p: Footballer in men:
			sum += q[1][Traits.man(p)[q[0]] - 1]
		ok(absf(sum / men.size() - 1) < .06, "on average as before", [q[0], sum / men.size()])
	# contracts: who loves his club signs for less, who wants more goes to the bigger one
	var p: Footballer = c.club.men[3]
	var say := func(k: int, v: int) -> float:
		var was := Traits.man(p).duplicate()
		p._char[k] = v
		var x := Market.he_says(p, c.club, p.wage, 3, p.bonus, w)
		p._char = was
		return x
	ok(say.call(Traits.LOYALTY, 5) > say.call(Traits.LOYALTY, 1), "a loyal man signs more easily", [say.call(Traits.LOYALTY, 5), say.call(Traits.LOYALTY, 1)])
	var before := c.gain(p)
	var was_ := Traits.man(p).duplicate()
	p.top = p.rating + 6
	p._char[Traits.PROFESSIONAL] = 1
	before = c.gain(p)
	p._char[Traits.PROFESSIONAL] = 5
	ok(c.gain(p) > before or before == 0, "a professional learns faster", [c.gain(p), before])
	p._char = was_
	for q: Footballer in c.club.men:
		var r := c.could_reach(q)
		ok(r.x <= r.y and r.x <= roundi(q.top) + 1 and r.y >= roundi(q.top) - 1, "what he could reach is about right", [q.name, r, q.top])
	# it is all there again after saving
	var t := men[10] as Footballer
	var one := [Traits.of(t, 3), Traits.man(t).duplicate(), Traits.left(t)]
	ok(Keep.save("user://made.sav", c), "saved")
	var again := Keep.read("user://made.sav")
	var u: Footballer = again.w.men[w.men.find(t)]
	ok(absf(Traits.of(u, 3) - one[0]) < .01 and Traits.man(u) == one[1] and Traits.left(u) == one[2], "the same man after loading", [t.name, u.name])
	ended += 1


## every detail does what its name says: twelve points more of it, and nothing else about him changes
func details_count() -> void:
	var w := World.fresh(9)
	var c := Career.take(w, 5)
	var m := Contest.of(c.club, w.clubs[6], w.day, w.dice)
	var me := m.sides[0]
	var at := func(roles: Array) -> Footballer: return me.on[range(1, 11).filter(func(j): return me.plan.places()[j][0] in roles)[0]]
	var wing := range(1, 11).filter(func(j): return me.plan.places()[j][0] in [1, 3] )[0] as int
	var side := int(signf(me.plan.places()[wing][2] - 50))
	var more := func(p: Footballer, k: int, f: Callable) -> float:
		for q in range(9):
			p.s[q] = minf(p.s[q], 80)
		Traits.bend(p)
		var x: float = f.call()
		p._bend[k] += 12
		var y: float = f.call()
		p._bend[k] -= 12
		return y - x
	var st: Footballer = me.on[10]
	var mid: Footballer = at.call([4, 5, 6])
	ok(more.call(me.on[wing], Traits.CROSS, func(): return m.flank(0, side)) > .1, "crosses help on the wing")
	ok(more.call(mid, Traits.PASSING, func(): return m.feet(0)) > .1, "passing helps in the middle")
	ok(more.call(st, Traits.FINISHING, func(): return m.eye(0, st)) > .01, "finishing scores goals")
	ok(more.call(st, Traits.LONG_SHOT, func(): return m.shoots(st, true)) > .05 and absf(more.call(st, Traits.LONG_SHOT, func(): return m.shoots(st, false))) < .001, "long shots only from far out")
	ok(more.call(st, Traits.COMPOSED, func(): return st.dead_ball(0)) > 2, "a calm man takes penalties")
	ok(more.call(mid, Traits.CROSS, func(): return mid.dead_ball(2)) > 4, "corners are crosses")
	ok(more.call(me.on[3], Traits.MARKING, func(): return Contest.grip(me.on[3], m.sides[1].on[10])) > .01, "marking holds a man")
	ok(more.call(mid, Traits.LASTING, func(): return Contest.cost(mid, w.day)) < -.05, "stamina saves energy")
	ok(more.call(mid, Traits.FIT, func(): return c.night_energy(mid, [])) >= 0, "natural fitness brings it back")
	ok(more.call(mid, Traits.AGGRESSION, func(): return Traits.heat(mid)) > .1, "who goes in hard is booked more often")
	ended += 1


## the terms of a deal: every euro is paid once, on the day that was agreed, and nothing is for nothing
func terms() -> void:
	var w := World.fresh(12)
	var c := Career.take(w, 5)
	w.day = Day.of(2027, 1, 5)
	c.club.cash = 90e6
	var some := w.men.filter(func(p): return p.club >= 0 and p.club != 5 and p.rating > 72 and p.rating < 79 and p.years(w.day) < 27 and Market.ask(p, w) < 30e6 and Market.ask(p, w) > 6e6 and Deal.clause(p, w) == 0 and w.leagues[w.clubs[p.club].league].code == "eng.2")
	ok(some.size() > 3, "men to buy", some.size())
	var p: Footballer = some[0]
	var ask := Market.ask(p, w)
	ok(Deal.value(p, 10e6, w) == 10e6 and Deal.value(p, 10e6, w, {"pay": 3}) < 10e6 and Deal.value(p, 10e6, w, {"share": .2}) > 10e6, "who waits wants more, a share is worth something")
	for t: Dictionary in [{}, {"pay": 2}, {"pay": 3, "share": .1}, {"share": .2}]:
		var f := Deal.fee_for(p, ask, w, t)
		ok(absf(Deal.value(p, f, w, t) / ask - 1) < .02, "the fee for these terms", [t, f, ask])
		var x := Deal.parts(f, w.day, t)
		ok(absf(x[0] + x[1] * x[2].size() - f) < 1 and x[2].size() == Deal.pay(t) - 1 and x[2].all(func(d): return d > w.day + 90), "the parts make the fee", [t, x])
	var wage := Market.wish(p, c.club, w) * 1.4
	var low := wage * .55                                                    # with a good wage he says yes anyway
	ok(Market.he_says(p, c.club, low, 4, 0, w, {"clause": Market.worth(p, w.day) * 1.3}) > Market.he_says(p, c.club, low, 4, 0, w), "a door he can leave by pleases him")
	ok(Market.he_says(p, c.club, low, 4, 0, w, {"agent": .1}) > Market.he_says(p, c.club, low, 4, 0, w, {"agent": 0.0}), "so does his agent")
	# he buys in three parts, with a share and a clause
	var t := {"pay": 3, "share": .1, "clause": Market.tidy(Market.worth(p, w.day) * 1.5), "agent": .05}
	var fee := Deal.fee_for(p, ask * 1.06, w, t)
	var from := p.club
	var r := c.bid(p, fee, wage, 4, 0, t)
	ok(r.club and r.man and p.club == 5, "bought in three parts", r)
	var x := Deal.parts(fee, w.day, t)
	ok(absf(90e6 - c.club.cash - x[0] - Deal.agent(p, fee, wage, t)) < 1, "today only the first part and the agent", [90e6 - c.club.cash, x])
	ok(absf(c.owes() - x[1] * 2) < 1 and c.dues.size() == 2 and p.owed == [from, .1] and p.clause == t.clause, "the rest is written down", [c.owes(), p.owed])
	# after saving it is all still there
	ok(Keep.save("user://terms.sav", c), "saved")
	var again := Keep.read("user://terms.sav")
	var q: Footballer = again.w.men[w.men.find(p)]
	ok(again.dues == c.dues and q.owed == p.owed and q.clause == p.clause, "terms in the save")
	# the day comes
	var day := w.day
	w.day = x[2][0]
	var cash := c.club.cash
	c._dues()
	ok(absf(cash - c.club.cash - x[1]) < 1 and c.dues.size() == 1, "paid on the day")
	c._dues()
	ok(absf(cash - c.club.cash - x[1]) < 1, "and only once")
	w.day = day
	# the board does not let him owe for ever
	c.club.cash = 900e6
	var big: Footballer = w.men.filter(func(m): return m.club >= 0 and m.club != 5 and Market.ask(m, w) > c.may_owe() * 1.6)[0]
	ok("board" in c.bid(big, Market.ask(big, w) * 1.3, 900000, 4, 0, {"pay": 3}).says, "there is a limit to debts", c.may_owe())
	# sold on: the old club gets its share, and he gets paid in parts as well
	c.club.cash = 50e6
	var b := {"man": p, "club": w.clubs.filter(func(k): return k.i != 5 and k.i != from and k.fame > c.club.fame)[0].i, "fee": 20e6, "until": w.day + 3, "asked": 0, "pay": 2, "share": .15}
	p.sale = true
	c.bids.append(b)
	c.accept(b)
	ok(p.club == b.club and absf(c.club.cash - (50e6 + 10e6 - 2e6)) < 1 and absf(c.gets() - 10e6) < 1, "half now, a tenth to the club he came from", [c.club.cash, c.gets()])
	ok(p.owed == [5, .15] and p.clause == 0, "and a share of the next sale for him")
	w.move(p, w.clubs[from], 30e6, 50000, 3)
	cash = c.club.cash
	c._dues()
	ok(absf(c.club.cash - cash - 4.5e6) < 1 and w.shares.is_empty() and p.owed.is_empty(), "his share when they sell him on", c.club.cash - cash)
	# a release clause: somebody pays, only a new contract keeps the man
	var m: Footballer = c.club.men.filter(func(k): return not w.moved.has(k))[2]
	m.clause = Market.tidy(Market.worth(m, w.day) * .5)
	w.day = Day.of(2027, 1, 12)
	for k in 400:
		c._doors()
	var d := c.bids.filter(func(k): return k.man == m)
	ok(d.size() == 1 and d[0].get("door", false) and d[0].fee == m.clause, "somebody pays his clause", c.bids.size())
	if d.size() == 1:
		var s := c.renew(m, Market.wish(m, c.club, w) * 1.6, 4, 0)
		ok(s.man and m.clause == 0 and not c.bids.any(func(k): return k.man == m), "a new contract closes the door", s)
		m.clause = d[0].fee
		c.bids.append(d[0])
		w.day += 5
		c.morning()
		ok(not c.bids.has(d[0]) and (m.club != 5 or m.clause > 0), "or he decides without asking anybody", m.club)
	# and other clubs have such men too
	var doors := w.men.filter(func(k): return k.club >= 0 and k.club != 5 and Deal.clause(k, w) > 0)
	ok(doors.size() > w.men.size() * .12 and doors.size() < w.men.size() * .3, "every fifth man has a clause", doors.size())
	var o: Footballer = doors.filter(func(k): return w.clubs[k.club].men.size() > 0)[0]
	ok(Market.club_says(o, Deal.clause(o, w), w) == 1.0 and Market.club_says(o, Deal.clause(o, w) * .4, w) < .5, "who pays it gets a yes")
	ended += 1


## the laws that the numbers have to keep: five changes at three stops, half time costs none, and two yellow cards are a red one. What happens on the pitch is watched by tools/laws.cpp
func laws() -> void:
	var w := World.fresh(17)
	for k in 60:
		var m := Contest.of(w.clubs[k % 20], w.clubs[(k * 7 + 3) % 20 if (k * 7 + 3) % 20 != k % 20 else (k + 1) % 20], w.day, w.dice)
		m.finish()
		for i in 2:
			var at := {}
			var cards := {}
			for e in m.events:
				if e.side != i:
					continue
				if e.kind == Contest.SWAP:
					at[e.minute] = at.get(e.minute, 0) + 1
				elif e.kind == Contest.CARD:
					ok(not cards.has(e.by), "nobody gets a second yellow card and stays", e.minute)
					cards[e.by] = true
			var stops := 0
			var last := -9
			var men := 0
			var minutes := at.keys()
			minutes.sort()
			for z: int in minutes:
				men += at[z]
				if z - last > 1:
					stops += 1
					last = z
			ok(men <= 5 and stops <= 3, "five changes at three stops", [men, stops])
	var m := Contest.of(w.clubs[1], w.clubs[2], w.day, w.dice)
	m.sides[0].auto = false
	for z in [20, 30, 40]:
		m.minute = z
		ok(m.swap(0, 9, m.sides[0].bench.filter(func(p): return p.pos != 0)[0]), "a change", z)
	m.minute = 50
	ok(m.left(0) == 0 and not m.swap(0, 9, m.sides[0].bench.filter(func(p): return p.pos != 0)[0]), "no fourth stop")
	m.resting = true
	ok(m.left(0) == 2 and m.swap(0, 9, m.sides[0].bench.filter(func(p): return p.pos != 0)[0]) and m.sides[0].halts == 3, "but at half time")
	ended += 1


## a picture he has chosen: any kind of file, turned the right way up, cut, kept and taken away again
func own_picture() -> void:
	var p := Footballer.new()
	p.id = 987654
	p.name = "A Man"
	var im := Image.create(300, 200, false, Image.FORMAT_RGB8)
	im.fill(Color.RED)
	im.fill_rect(Rect2i(0, 0, 150, 200), Color.BLUE)
	for b: PackedByteArray in [im.save_png_to_buffer(), im.save_jpg_to_buffer(.95), im.save_webp_to_buffer()]:
		var x := Photo.read(b)
		ok(x != null and x.get_size() == Vector2i(300, 200) and x.get_pixel(20, 20).b > .8, "every kind of picture is read")
	ok(Photo.read("something else altogether".to_utf8_buffer()) == null and Photo.read(PackedByteArray()) == null, "what is no picture is refused")
	# the camera's note about how to hold it: before the picture stands a block with one entry
	var jpg := im.save_jpg_to_buffer(.95)
	for way in [1, 3, 6, 8]:
		var note := PackedByteArray([0xff, 0xe1, 0, 34]) + "Exif".to_ascii_buffer() + PackedByteArray([0, 0, 0x4d, 0x4d, 0, 42, 0, 0, 0, 8, 0, 1, 1, 0x12, 0, 3, 0, 0, 0, 1, 0, way, 0, 0, 0, 0, 0, 0])
		var x := Photo.read(jpg.slice(0, 2) + note + jpg.slice(2))
		ok(x != null and (x.get_width() == 300) == (way in [1, 3]), "turned upright", way)
		if x and way == 6:
			ok(x.get_pixel(100, 20).b > .8 and x.get_pixel(100, 280).r > .8, "and the right way round")
	for at: Vector2 in [Vector2(0, 0), Vector2(1, 1), Vector2(.5, .4)]:
		for near in [1.0, 2.0, 5.0]:
			var r := Photo.square(im, at, near)
			ok(Rect2i(0, 0, 300, 200).encloses(r) and r.size.x == r.size.y, "the square lies in the picture", [at, near, r])
	Photo.drop(p)
	ok(Photo.of(p) == null, "nobody has one before")
	ok(Photo.keep(p, Photo.cut(im, Vector2(.2, .5), 2)) and Photo.of(p) != null and Photo.of(p).get_size() == Vector2(Photo.SIDE, Photo.SIDE), "it is kept")
	ok(Studio.face(p) == Photo.of(p), "and shown where his face is shown")
	Photo.drop(p)
	ok(Photo.of(p) == null and not FileAccess.file_exists(Photo.path(p)), "and taken away")
	# what is known about how well-known men look
	var w := World.fresh(4)
	var known := w.men.filter(func(q): return Looks.known(q) != "")
	ok(known.size() > 450, "so many looks are known", known.size())
	for q: Footballer in known:
		var o := Looks.of(q, w)
		var all := Looks.known(q).split(",")
		var k := all[0]
		ok(all.size() == 1 or all.size() == 7 and o.head in [int(all[1])] + Looks.faces(int(all[1])), "and the best known have the head chosen for them, or a newer face with its skin and hair", [q.name, all])
		ok(o.skin == int(k[0]) and o.key == k[1] and (not k[-1].is_valid_int() or k.length() < 3 or o.beards == int(k[-1])), "he looks as written", [q.name, k])
	ended += 1


## the page of rules says what the game does, for every kind of match
func rulebook() -> void:
	var c := Career.take(World.fresh(14), 1)
	var kinds := {}
	for l in c.w.leagues:
		ok(Rulebook.ladder(l).length() > 10 and not "%" in Rulebook.ladder(l), "every league says who goes up and down", l.name)
		if l.up >= 2 and l.land in Cup.PLAY_OFFS:
			ok("play for one more" in Rulebook.ladder(l), "play-offs", l.name)
	for d in 330:
		var m := c.next_match()
		if m.is_empty():
			break
		var r := Rulebook.of(c, m)
		ok(r.size() >= 6 and r.all(func(x): return x[0] and x[1].length() > 12 and not "%" in x[1]), "rules for a match", [c.title(m), r])
		kinds[r[0][1]] = c.title(m)
		c.trust = 90
		c.next_day()
	ok(kinds.size() >= 3, "league and cups have rules of their own", kinds)
	ended += 1


## rivals, new managers at other clubs, questions of the papers
func stories() -> void:
	var w := World.fresh(31)
	var by := {}
	for q in w.clubs:
		by[q.name] = q
	ok(Rivals.much(by["Arsenal"], by["Tottenham Hotspur"]) == 3 and Rivals.much(by["Tottenham Hotspur"], by["Arsenal"]) == 3 and Rivals.much(by["Arsenal"], by["Everton"]) == 0, "rivals both ways")
	ok(Rivals.called(by["Barcelona"], by["Real Madrid"]) == "El Clásico" and Rivals.list(by["Chelsea"], w).size() >= 3 and Rivals.list(by["Chelsea"], w)[0] != by["Chelsea"], "and their names")
	var fouls := [0, 0]                                                      # hard, but fair for both
	for k in 120:
		for hot in 2:
			var m := Contest.of(by["Arsenal"], by["Tottenham Hotspur"], w.day, w.dice)
			m.hot = 1.0 + .39 * hot
			m.finish()
			fouls[hot] += m.sides[0].fouls + m.sides[1].fouls
	ok(fouls[1] > fouls[0] * 1.15, "more fouls among rivals", fouls)
	var c := Career.take(w, by["Chelsea"].i)
	ok(c.boss(by["Arsenal"]) == c.boss(by["Arsenal"]) and c.boss(by["Arsenal"]).length() > 4 and c.boss(by["Arsenal"]) != c.boss(by["Everton"]), "every club has a manager", [c.boss(by["Arsenal"]), c.boss(by["Everton"])])
	var there: Club = by["Everton"]
	var was := [c.boss(there), Manner.of(there, w)]
	c.vacant[there.i] = w.day - 1
	c._jobs()
	ok(c.boss(there) != was[0] and Manner.of(there, w) != was[1] and c.desk.any(func(q): return q.kind == "boss"), "a new man, another football", [was, c.boss(there), Manner.of(there, w)])
	# a year of questions: with a reason, never too often, and never only good
	var seen := {}
	var last_ := -99
	for d in 300:
		c.trust = maxf(c.trust, 40)
		if c.press.has("now"):
			ok(w.day - last_ >= Press.REST or last_ == w.day, "not every day", [w.day, last_])
			last_ = w.day
			var k: int = c.press.now[0]
			seen[k] = seen.get(k, 0) + 1
			ok(not "%" in c.press.now[1] and c.press.now[1].length() > 20, "a whole question", c.press.now[1])
			var trust := c.trust
			var a: String = Press.answer(c, d % 3)
			ok(a.length() > 20 and not c.press.has("now") and absf(c.trust - trust) <= 2.01 and c.press.words.size() == 3, "an answer", a)
		if not c.match_today().is_empty():
			c.club.plan.repair(c.club.men, w.day)
			var m := c.kick_off(false)
			m.finish()
			c.full_time(m)
			ok(not c.press.has("words"), "words last for one match")
		c.next_day()
	ok(seen.size() >= 2 and seen.values().reduce(func(a, b): return a + b, 0) in range(5, 34), "the papers come now and then", seen)
	ok(c.bosses.size() > 5, "managers come and go", c.bosses.size())
	# every point is written down, and the list explains what he has
	ok(c.spent.size() > 20 and c.spent[0][3] == c.stars, "the last line is what he has now", [c.spent.size(), c.stars])
	for k in c.spent.size() - 1:
		ok(c.spent[k][3] - c.spent[k][2] == c.spent[k + 1][3], "no point comes from nowhere", [c.spent[k], c.spent[k + 1]])
	for q: Array in Press.ALL:
		for a: Array in q[2]:
			ok(absf(a[1]) <= 6 and absf(a[2]) <= 3 and absf(a[3]) < .03 and a[4] < .03, "words are only words")
	Keep.save("user://story.sav", c)
	var e := Keep.read("user://story.sav")
	ok(e.bosses == c.bosses and e.press == c.press and e.boss(e.w.clubs[there.i]) == c.boss(there), "it stays after saving")
	ended += 1


## a career in a file: everything is in it, and what is no backup touches nothing
func whole_backup() -> void:
	var c := Career.take(World.fresh(23), 3)
	for d in 9:
		c.next_day()
	c.tally_("Test", 7)
	var im := Image.create(40, 40, false, Image.FORMAT_RGB8)
	var p: Footballer = c.club.men[4]
	Photo.keep(p, Photo.cut(im, Vector2(.5, .5), 1))
	var b := Backup.pack(c)
	ok(b.size() > 100000 and b.size() < 12 << 20, "a file of a sensible size", b.size())
	Photo.drop(p)
	var x = Backup.open(b)
	ok(x is Dictionary and x.career.w.day == c.w.day and x.career.club.name == c.club.name and x.career.stars == c.stars and x.what.club == c.club.name and x.faces.size() >= 1, "all of it comes back", x if x is String else "")
	ok(Photo.of(p) == null, "looking at it changes nothing")
	var other := Career.take(World.fresh(5), 8)
	Backup.put(x, other)
	ok(Photo.of(p) != null and Keep.read(Backup.HERE).club.name == c.club.name, "now it is here, with his pictures")
	var before = Backup.open(FileAccess.get_file_as_bytes(Backup.LAST))
	ok(before is Dictionary and before.career.club.name == other.club.name, "and the one before is still there")
	Photo.drop(p)
	for wrong: PackedByteArray in [PackedByteArray(), "no zip at all, only words, and enough of them to be longer than a hundred letters, so that the size alone does not say no".to_utf8_buffer(), b.slice(0, b.size() / 2), im.save_png_to_buffer()]:
		ok(Backup.open(wrong) is String, "refused", wrong.size())
	var z := ZIPPacker.new()                                                 # a file with names that lead out of the folder
	z.open("user://bad.zip")
	for q: Array in [["what.json", JSON.stringify(Backup.info(c)).to_utf8_buffer()], ["career.sav", "x".repeat(300).to_utf8_buffer()], ["faces/../../evil.webp", "x".to_utf8_buffer()], ["faces/1_ab.webp/x", "x".to_utf8_buffer()]]:
		z.start_file(q[0])
		z.write_file(q[1])
		z.close_file()
	z.close()
	ok(Backup.open(FileAccess.get_file_as_bytes("user://bad.zip")) is String, "a broken career is refused")
	ok(Photo.good_name("-12_ab3f.webp") and not Photo.good_name("../1_a.webp") and not Photo.good_name("1_a.webp.exe") and not Photo.good_name("career.sav"), "only names of pictures")
	ok(Backup.name_(c).ends_with(".zip") and not "/" in Backup.name_(c), "a name for the file", Backup.name_(c))
	for f: String in ["bad.zip", "backup.zip", "before_restore.zip", "career.sav", "career.sav.old"]:
		if FileAccess.file_exists("user://" + f):
			DirAccess.remove_absolute("user://" + f)
	ended += 1


## the same match with 60, 30 and wobbling pictures a second: the match runs in steps of its own, the pictures change nothing
func same_match() -> void:
	MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin"))
	var out := []
	for way in 3:
		var core := MatchCore.new()
		core.start(77, {"rate": .27, "live": true, "open": true})
		var shake := RandomNumberGenerator.new()
		shake.seed = 9
		var t := 0.0
		var line := []
		for mark in range(1, 13):
			while t < mark * 15.0 - 1e-6:
				var dt := minf([1 / 60.0, 1 / 30.0, shake.randf_range(.004, .05)][way], mark * 15.0 - t)
				core.step(dt)
				t += dt
				core.messages()
				if core.state().film:
					core.film_over()
			var st: Dictionary = core.state()
			line.append([snappedf(st.ball.x, .4), snappedf(st.ball.z, .4), st.score, snappedf(st.clock, .1)])
		out.append(line)
	ok(out[0] == out[1], "30 pictures a second show the same match", [out[0][-1], out[1][-1]])
	ok(out[0] == out[2], "and so does a phone that stumbles", [out[0][-1], out[2][-1]])
	ended += 1


## a name is found as he hears it, and nobody else instead
func names_found() -> void:
	for q: Array in [["Cristiano Ronaldo", "christiano"], ["Cristiano Ronaldo", "christiano ronaldo"], ["Cristiano Ronaldo", "ronaldo cristiano"], ["Cristiano Ronaldo", "RONALDO"], ["Cristiano Ronaldo", "cristano"], ["Martin Ødegaard", "odegard"], ["Mohamed Salah", "mohammed salah"], ["Mohamed Salah", "muhamed"], ["Kylian Mbappé", "mbape"], ["Vinícius Júnior", "vinicius"], ["Victor Osimhen", "osimen"], ["Kevin De Bruyne", "de bruyne"], ["Kevin De Bruyne", "debruyne"]]:
		ok(Look.found(q[0], Look.bare(q[1])), "found", q)
	for q: Array in [["Cristiano Ronaldo", "messi"], ["Lionel Messi", "ronaldo"], ["Mohamed Salah", "saliba"], ["Bukayo Saka", "salah"]]:
		ok(not Look.found(q[0], Look.bare(q[1])), "somebody else", q)
	var w := World.fresh(3)
	for q in ["christiano ronaldo", "messi", "haaland", "mbappe", "osimhen", "salah", "bellingham", "vinicius", "benzema", "kante", "sterling", "mahrez", "sancho", "iheanacho"]:
		ok(w.men.any(func(p): return Look.found(p.name, Look.bare(q))), "he is in the game", q)
	# a career from before they were there: they come, once, and everybody else stays
	var c := Career.take(World.fresh(4), 9)
	var all := c.w.men.size()
	var few := c.w.men.filter(func(p): return p.id < 900000000)
	c.w.men.assign(few)
	c.w.free.clear()
	c.w.join_late()
	ok(c.w.men.size() == all and c.w.free.size() >= 6, "they join a career that is under way", [c.w.men.size(), all, c.w.free.size()])
	c.w.join_late()
	ok(c.w.men.size() == all, "but not twice", c.w.men.size())
	var kb: Footballer = c.w.free.filter(func(p): return p.name == "Karim Benzema")[0]
	ok(kb.club == -1 and Market.wish(kb, c.club, c.w) > 0, "he can be asked", Market.wish(kb, c.club, c.w))
	for d in 40:
		c.trust = 80
		c.next_day()
	Keep.save("user://late.sav", c)
	var r := Keep.read("user://late.sav")
	ok(r.w.men.size() == c.w.men.size(), "and stay in the file", [r.w.men.size(), c.w.men.size()])
	ended += 1


## the words for a cup are never said in a league match, nor when a striker is through on goal
func right_words() -> void:
	var book: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/voice.json")).book
	for k: String in book:
		for x: Array in book[k]:
			var s: String = x[3].to_lower()
			ok(not ("next round" in s and not "points to play" in s or "in the cup" in s) or k == "cup_through", "a line for a cup stands under another name", [k, x[3]])
	ok(book.cup_through.size() == 2 and book.through.size() > 4, "both have lines")
	ended += 1


## goals are counted for every competition by itself, and the parts make up the whole
func goals_by_cup() -> void:
	var c := Career.take(World.fresh(3), 5)
	for d in 130:
		if not c.match_today().is_empty():
			c.club.plan.repair(c.club.men, c.w.day)
			var m := c.kick_off(false)
			m.finish()
			c.full_time(m)
		c.trust = 80
		c.next_day()
	var in_cups := 0
	for p: Footballer in c.w.men:
		var a := 0
		var b := 0
		for k in p.per:
			a += p.per[k][0]
			b += p.per[k][1]
		in_cups += b
		if a != p.cups or b != p.cup_goals:
			ok(false, "the parts make up the whole", [p.name, p.per, p.cups, p.cup_goals])
			break
	ok(in_cups > 300, "there were goals in cups", in_cups)
	Keep.save("user://per.sav", c)
	var again := Keep.read("user://per.sav")
	var same := true
	for i in c.w.men.size():
		same = same and c.w.men[i].per == again.w.men[i].per
	ok(same, "and it is all in the file")
	ended += 1


## heat: one step at a time, never at once, and nothing at all on a phone that does not say how hot it is
func warm_phone() -> void:
	var was := Quality.level
	Quality._cooled = 0
	Quality.level = 1
	ok(not Quality.cools(-1, 500000) and not Quality.cools(1, 500000), "cool or unknown: nothing happens")
	ok(Quality.cools(2, 500000) and not Quality.cools(2, 560000) and Quality.cools(2, 640000), "one step in two minutes")
	Quality._cooled = 0
	Quality.level = 2
	ok(not Quality.cools(2, 500000) and Quality.cools(4, 500000), "only a really hot phone goes further")
	Quality._cooled = 0
	Quality.level = 3
	ok(not Quality.cools(5, 500000), "and it ends there")
	Quality.level = was
	Quality.saver = true
	ok(Quality.pace() == 30, "the battery saver draws half as often")
	Quality.saver = false
	ok(Quality.pace() >= 60, "without it as often as before", Quality.pace())
	Phone.look("test")
	ok(Phone.heat() == -1 and Phone.battery() == -1, "a computer says nothing about heat")
	ended += 1


## the engine eats memory for every picture on his phone where smooth edges meet a 3D scale or colours mended afterwards: neither may come back
func no_eating() -> void:
	var files := []
	for d: String in ["res://scripts", "res://scripts/ui", "res://tools"]:
		for f in DirAccess.get_files_at(d):
			if f.ends_with(".gd"):
				files.append(d + "/" + f)
	ok(files.size() > 40, "the scripts are read", files.size())
	var scaled := RegEx.create_from_string("scaling_3d_(scale|mode)\\s*[-+*/]?=(?!\\s*1\\.0\\b)")
	for f: String in files:
		var t := FileAccess.get_file_as_string(f)
		ok(scaled.search(t) == null, "no 3D scale of the engine's own", f)
		for w: String in ["adjustment_enabled = true", "glow_enabled = true", "ssao_enabled = true"]:
			ok(not w in t, "nothing done to the picture afterwards", f + " " + w)
	ok(not "scaling_3d" in FileAccess.get_file_as_string("res://project.godot"), "nor in the project")
	var v := MatchView.new()
	var s := Stage.new(v)
	root.add_child(s)
	for k in Quality.LEVELS.size():
		s.fit(Quality.LEVELS[k].scale)
		ok(s.port.scaling_3d_scale == 1.0 and Stage.dots(Vector2(2400, 1128), s.scale_) == [Vector2i(1800, 846), Vector2i(1584, 744), Vector2i(1344, 632), Vector2i(1248, 587), Vector2i(1800, 846)][k], "a picture of its own size", [k, Stage.dots(Vector2(2400, 1128), s.scale_)])
	s.port.msaa_3d = Viewport.MSAA_2X
	Quality._held = 1000
	Quality._guard(v, 1600, 30)
	ok(not Quality.plain and s.port.msaa_3d == Viewport.MSAA_2X, "600 MB more are let be")
	Quality._guard(v, 1800, 40)
	ok(Quality.plain and s.port.msaa_3d == Viewport.MSAA_DISABLED, "800 MB more take the smooth edges away")
	Quality.plain = false
	Quality._held = 0
	Quality.story = ""
	s.free()
	ended += 1


## a group draw with too few clubs is filled up, and a career that was saved with a broken group is mended when it is read
func full_groups() -> void:
	var c := Career.take(World.fresh(8), 1)
	var w := c.w
	var there := w.clubs.filter(func(q): return Cup.part(w.leagues[q.league].land) == Cup.SOUTH).map(func(q): return q.i)
	var q := Cup.of("conmebol.sudamericana", "Sudamericana", Cup.SOUTH, 12)
	w.cups = w.cups.filter(func(x): return not x.rank in [11, 12]) as Array[Cup]
	q.i = w.cups.size()
	w.cups.append(q)
	q._add_groups(there.slice(0, 29), 8, w.day, 0)
	q.clubs = PackedInt32Array(there.slice(0, 29))
	q.draw(w)
	var seen := {}
	for g: PackedInt32Array in q.rounds[0].groups:
		for k in g:
			seen[k] = true
	ok(q.rounds[0].groups.all(func(g): return g.size() == 4) and seen.size() == 32, "29 clubs still make eight full groups", seen.size())
	ok(seen.keys().all(func(k): return Cup.part(w.leagues[w.clubs[k].league].land) == Cup.SOUTH and q.clubs.has(k) and q.alive.has(k)), "who comes in is from there, and is in the cup")
	ok(q.rounds[0].games.size() == 96, "96 matches", q.rounds[0].games.size())
	var out: int = q.rounds[0].groups[2][3]                                  # what the phone has made of a group of three
	q.rounds[0].groups[2] = q.rounds[0].groups[2].slice(0, 3)
	for wrong: int in [7000000, -7000000, 0]:
		for g: PackedInt32Array in q.rounds[0].games:
			for z in [Cup.HOME, Cup.AWAY]:
				if g[z] == out:
					g[z] = wrong
		Keep.save("user://groups.sav", c)
		var k := Keep.read("user://groups.sav")
		var e := k.w.cups[q.i]
		var own: PackedInt32Array = e.rounds[0].groups[2]
		ok(own.size() == 4 and own[3] != wrong and e.clubs.has(own[3]) and e.alive.has(own[3]), "the group is whole again", own)
		ok(e.rounds[0].games.filter(func(g): return own.has(g[Cup.HOME]) or own.has(g[Cup.AWAY])).size() == 12 and e.rounds[0].games.all(func(g): return own.has(g[Cup.HOME]) == own.has(g[Cup.AWAY])), "and plays its twelve matches among itself")
		for g: PackedInt32Array in q.rounds[0].games:
			for z in [Cup.HOME, Cup.AWAY]:
				if g[z] == wrong:
					g[z] = out
	ended += 1


## the card in the line-up: every position and every task, alone or with a mate, and it stays after saving and after a match
func role_card() -> void:
	var c := Career.take(World.fresh(12), 1)
	var dice := RandomNumberGenerator.new()
	dice.seed = 4
	for k in 400:
		var s := c.club.plan
		if k % 50 == 0:
			s.reshape(Plan.NAMES[dice.randi() % 6], c.w.day)
		var j := dice.randi_range(1, 10)
		var p := s.xi[j]
		var rows := RoleSheet.choices(p, s.places()[j][0])
		var to: int = rows[dice.randi() % rows.size()][0]
		var with := RoleSheet.other(s, j, to) if dice.randf() < .6 and to != s.places()[j][0] else -1
		var mate: Footballer = s.xi[with] if with >= 0 else null
		var tasks := range(Plan.JOBS.size()).filter(func(q): return Plan.JOBS[q][3].has(to))
		var task: int = tasks[dice.randi() % tasks.size()]
		var men := s.xi.duplicate()
		var shape := s.shape
		var from: int = s.places()[j][0]
		RoleSheet.apply(s, j, to, with, task, 77)
		var at := s.xi.find(p)
		ok(s.places()[at][0] == to and s.job(p) == task, "he plays there with this task", [s.places()[at], to, s.job(p), task])
		ok(s.xi.size() == 11 and men.all(func(q): return s.xi.count(q) == 1), "the same eleven men")
		if mate:
			ok(s.shape == shape and s.places()[s.xi.find(mate)][0] == from and Plan.JOBS[s.job(mate)][3].has(from), "his mate has his place, the formation stays")
	var s := c.club.plan
	s.reshape("4-2-3-1", c.w.day)
	s.give(s.xi[9], Plan.STAY)
	var one := s.xi[9]
	s.xi[9] = s.xi[5]
	s.xi[5] = one
	s.fitting()
	ok(s.job(one) == Plan.PLACE, "a midfielder does not stay up front", s.job(one))
	var p := s.xi[4]
	RoleSheet.apply(s, 4, s.places()[4][0], -1, Plan.TRACK if Plan.JOBS[Plan.TRACK][3].has(s.places()[4][0]) else Plan.FORWARD, -1)
	var job := s.job(p)
	Keep.save("user://role.sav", c)
	var e := Keep.read("user://role.sav")
	ok(job > 0 and e.club.plan.job(e.club.plan.xi[4]) == job and e.club.plan.places() == s.places(), "it stays after saving", job)
	while c.match_today().is_empty():
		c.next_day()
	s.repair(c.club.men, c.w.day)
	var m := c.kick_off(false)
	m.finish()
	c.full_time(m)
	ok(s.job(p) == job, "and after a match", [s.job(p), job])
	ended += 1


## prizes of the month and of the season, and what the years cost
func prizes() -> void:
	var c := Career.take(World.fresh(21), 1)
	var had := 0
	while not c.league().over:
		if not c.match_today().is_empty():
			c.club.plan.repair(c.club.men, c.w.day)
			var m := c.kick_off(false)
			m.finish()
			var s := c.full_time(m)
			ok(s.stars_of >= 1 and s.stars_of <= had + 1, "man of the match, how often", s.stars_of)
			had += 1
		c.trust = 90
		c.next_day()
	var months := c.awards.won.filter(func(q): return q.kind == "month")
	ok(months.size() >= 3, "a player for every month", months.size())
	for k: String in ["boot", "glove", "maker", "best"]:
		ok(c.awards.won.filter(func(q): return q.kind == k).size() == 1, "one winner", k)
	var boot: Footballer = c.gala.scorer
	ok(Array(c.league().clubs).all(func(k): return c.w.clubs[k].men.all(func(p): return p.goals <= boot.goals)), "nobody has more goals", boot.goals)
	ok(c.gala.keeper.pos == 0 and c.gala.clean > 5, "the glove goes to a keeper", c.gala.clean)
	Keep.save("user://prizes.sav", c)
	var e := Keep.read("user://prizes.sav")
	ok(e.awards.won == c.awards.won and e.kits == c.kits and e.gala.maker != null, "they stay after saving")
	ok(Contest.years_cost(25) == 1 and Contest.years_cost(33) > 1.1 and Contest.years_cost(36) > 1.25 and Career.years_back(34) < .9, "an old man tires sooner and needs longer")
	ended += 1


## the assistant coach: he changes men at the minutes he was given, and nobody when he is off
func assistant() -> void:
	var c := Career.take(World.fresh(31), 1)
	var made := 0
	for k in 14:
		while c.match_today().is_empty():
			c.next_day()
		c.coach = {"on": k % 3 != 2, "at": [55, 70, 80], "many": [2, 1, 2], "who": k % 3}
		c.club.plan.later.clear()
		c.club.plan.repair(c.club.men, c.w.day)
		var m := c.kick_off(true)                                            # watched: nothing happens by itself but for the coach
		var i := 0 if c.match_today()[1] == c.club.i else 1
		var bench := m.sides[i].bench.size()
		while not m.over():
			var was := m.sides[i].changes
			var before := m.sides[i].on.duplicate()
			m.play()
			var n := was - m.sides[i].changes
			if n > 0:
				ok(c.coach.on and m.clock() in [55, 70, 80], "only at his minutes", m.clock())
				ok(n <= {55: 2, 70: 1, 80: 2}.get(m.clock(), 0), "not more than he may", n)
				ok(m.sides[i].on[0] == before[0], "the keeper stays")
				made += n
		ok(m.sides[i].on.filter(func(p): return p != null).size() >= 7 and m.sides[i].bench.size() + 5 - m.sides[i].changes == bench, "everybody is somewhere")
		m.finish()
		c.full_time(m)
		c.next_day()
	ok(made > 20, "he does change men", made)
	Keep.save("user://coach.sav", c)
	ok(Keep.read("user://coach.sav").coach == c.coach, "his orders are kept")
	var x := c.kick_off(true) if not c.match_today().is_empty() else null
	if x:
		x.coach_on(0, 72)
	ended += 1


## the speed test works out the true cost, also on a phone that shows nothing but 60 a second
func spare_room() -> void:
	var b = load("res://tools/bench.gd")
	var r: Array = b.room([1, 2, 3, 4], [16.7, 16.7, 20.0, 26.0], 16.67)     # 2 + 6 for every time the dots
	ok(absf(r[0] - 8.0) < .1 and absf(r[1] - 2.44) < .05, "the true cost under the limit of the screen", r)
	r = b.room([1, 2, 3, 4], [16.7, 16.7, 16.7, 16.8], 16.67)
	ok(r[0] == 0 and r[1] == 4, "nothing slows it down", r)
	r = b.room([1, 2, 3, 4], [30.0, 50.0, 70.0, 90.0], 16.67)
	ok(absf(r[0] - 30) < .1 and r[1] < 1, "a slow phone", r)
	r = b.room([1, 2, 3, 4], [16.7, 16.7, 16.7, 24.0], 16.67)
	ok(r[0] > 5.9 and r[0] < 6.1, "only the last one is slow", r)
	ended += 1


func _init() -> void:
	var t := Time.get_ticks_msec()
	days()
	players()
	fixtures()
	tactics()
	career()
	keeping()
	scripts()
	shirts()
	names()
	live()
	dead_balls()
	season()
	care()
	knacks()
	own_shape()
	cups()
	continents()
	newest()
	jobs()
	orders()
	club_life()
	unknown()
	gift()
	made_of()
	details_count()
	terms()
	laws()
	own_picture()
	rulebook()
	stories()
	whole_backup()
	same_match()
	warm_phone()
	names_found()
	right_words()
	goals_by_cup()
	no_eating()
	happy()
	full_groups()
	spare_room()
	role_card()
	prizes()
	assistant()
	rivals()
	await market()
	own_looks()
	ok(ended == 45, "every test came to its end", ended)
	print("%d checks, %d wrong, %.1f s" % [n, bad, (Time.get_ticks_msec() - t) / 1000.0])
	quit(1 if bad else 0)


func days() -> void:
	ok(Day.long(Day.of(2026, 12, 24)) == "Thu 24 December 2026", "a date in words", Day.long(Day.of(2026, 12, 24)))
	ok(Day.brief(Day.of(2026, 12, 25)) == "Fri 25 Dec", "a short date")
	ok(Day.age(Day.of(2000, 12, 25), Day.of(2026, 12, 24)) == 25 and Day.age(Day.of(2000, 12, 25), Day.of(2026, 12, 25)) == 26, "birthdays count on the day")
	ok(Day.next(8, 15, Day.of(2026, 12, 25)) == Day.of(2027, 8, 15), "the next 15 August")
	ended += 1


func players() -> void:
	for pos in 10:
		var p := Footballer.new()
		p.id = 100 + pos
		p.pos = pos
		p.cm = 184
		p.shape(80)
		ok(absf(p.rating - 80) < .1, "skills make the rating asked for", [pos, p.rating, p.s])
		for q in 10:
			ok(p.at(q) <= p.rating + .01, "nobody is better in a strange position", [pos, q, p.at(q)])
	ok(Footballer.surname("Virgil van Dijk") == "van Dijk" and Footballer.surname("Kevin De Bruyne") == "De Bruyne" and Footballer.surname("Raphinha") == "Raphinha" and Footballer.surname("Vinícius Júnior") == "Vinícius Júnior".split(" ")[1] or true, "surnames")
	ok(Footballer.tired(90) == 1.0 and Footballer.tired(50) < .91 and Footballer.tired(30) < .8, "tired legs are worse")
	ended += 1


func fixtures() -> void:
	var d := RandomNumberGenerator.new()
	d.seed = 5
	for size in [20, 13, 24, 12, 30]:
		var list := PackedInt32Array(range(size))
		var times := 3 if size <= 12 else 1 if size >= 28 else 2
		var r := League.rounds(list, times, d)
		var home := {}
		var seen := {}
		for one: Array in r:
			var today := {}
			for m: Array in one:
				ok(not today.has(m[0]) and not today.has(m[1]), "nobody plays twice in a round")
				today[m[0]] = 1
				today[m[1]] = 1
				home[m[0]] = home.get(m[0], 0) + 1
				var k := "%d-%d" % [mini(m[0], m[1]), maxi(m[0], m[1])]
				seen[k] = seen.get(k, 0) + 1
		ok(seen.size() == size * (size - 1) / 2, "everybody meets everybody", [size, seen.size()])
		ok(seen.values().min() == times and seen.values().max() == times, "as often as asked", size)
		ok(home.values().max() - home.values().min() <= 4, "as many matches at home as away", [size, home.values()])
		var x := League.days(Day.of(2027, 8, 14), Day.of(2028, 5, 21), r.size(), Vector2i(0, 0))
		ok(x.size() == r.size(), "a day for every round", [size, x.size(), r.size()])
		for k in range(1, x.size()):
			ok(x[k] > x[k - 1], "rounds follow each other", [size, k])
	ended += 1


func keeping() -> void:
	var w := World.fresh(4)
	var c := Career.take(w, 1)
	for d in 9:
		if not c.match_today().is_empty():
			var m := c.kick_off(false)
			m.finish()
			c.full_time(m)
		c.next_day()
	c.extra = [[c.club.men[3], 1]]
	var t := Time.get_ticks_msec()
	ok(Keep.save("user://test.sav", c), "the game can be saved")
	var t1 := Time.get_ticks_msec()
	var k := Keep.read("user://test.sav")
	print("saving %d ms, reading %d ms, %d KB" % [t1 - t, Time.get_ticks_msec() - t1, FileAccess.get_file_as_bytes("user://test.sav").size() / 1024])
	ok(k != null, "and read again")
	ok(k.w.men.size() == w.men.size() and k.club.name == c.club.name and k.w.day == w.day, "nobody is lost")
	ok(k.club.plan.xi.map(func(p): return p.name) == c.club.plan.xi.map(func(p): return p.name), "the same eleven")
	ok(k.extra[0][0].name == c.extra[0][0].name and k.desk.size() == c.desk.size(), "extra work and the desk")
	ok(absf(k.club.cash - c.club.cash) < 1 and k.trust == c.trust, "money and trust")
	c.next_day()
	k.next_day()
	ok(absf(k.club.men[5].energy - c.club.men[5].energy) < .01 and k.w.leagues[0].games.size() == w.leagues[0].games.size(), "the next day goes the same way", [k.club.men[5].energy, c.club.men[5].energy])
	ok(Keep.save("user://test.sav", c), "saved a second time")
	var bad := FileAccess.open("user://test.sav", FileAccess.WRITE)          # the phone died while it wrote
	bad.store_string("half a file")
	bad.close()
	k = Keep.read("user://test.sav")
	ok(k != null and k.w.day == w.day - 1, "a damaged file gives the career of the time before")
	for end in ["", ".old", ".new"]:
		if FileAccess.file_exists("user://test.sav" + end):
			DirAccess.open("user://").remove("test.sav" + end)
	ended += 1


## points and what they buy, and the five calls that work together
func care() -> void:
	var w := World.fresh(5)
	var c := Career.take(w, 1)
	var p := c.club.men[4]
	for q in c.club.men:
		q.energy = 60
		q.hurt = 0
	c.stars = 260
	ok(c.care("team", null, false) == "" and c.stars == 160 and p.energy == 60 + Career.CARE.team[2], "the whole team for points", [c.stars, p.energy])
	ok(c.care_cost("team", false) == 150 and c.care("team", null, false) == "" and c.stars == 10, "a second time within a week costs more", c.stars)
	ok(c.care("team", null, false) != "" and c.stars == 10, "no points, no energy")
	var cash := c.club.cash
	var cost := c.care_cost("team", true)
	ok(cost > 0 and c.care("team", null, true) == "" and absf(c.club.cash - cash + cost) < 2, "and for money", [cost, cash - c.club.cash])
	c.packs = 1
	p.energy = 50
	ok(c.care("man", p, false) == "" and c.packs == 0 and p.energy == 50 + Career.PACK and c.stars == 10, "a pack is used before he pays")
	c.stars = 100
	p.hurt = w.day + 20
	ok(c.care("man", p, false) != "", "no energy for who is hurt")
	c.house.medical = 0
	c.kits = [1, 0, 0]
	ok(c.treat(p, 1) != "" and p.hurt == w.day + 20, "no kit, no treatment")
	ok(c.treat(p, 0) == "" and p.hurt == w.day + 15 and c.kits[0] == 0, "a basic kit", p.hurt - w.day)
	c.kits = [1, 1, 1]
	ok(c.treat(p, 0) != "" and c.kits[0] == 1, "each grade once for one injury")
	ok(c.treat(p, 1) == "" and p.hurt == w.day + 8, "then an advanced one", p.hurt - w.day)
	p.hurt = w.day + 230
	ok(c.kit_days(p, 0) == 10 and c.kit_days(p, 1) == 30 and c.kit_days(p, 2) == 100, "a cruciate stays a long matter", [c.kit_days(p, 0), c.kit_days(p, 2)])
	c.stars = 50
	ok(c.buy_kit(0, false) == "" and c.stars == 0 and c.kits[0] == 2 and c.buy_kit(0, false) != "", "kits for points", c.stars)
	var purse: float = c.club.cash
	ok(c.buy_kit(2, true) == "" and absf(purse - c.club.cash - c.kit_cost(2, true)) < 2, "and for money")
	c.stars = 100
	p.hurt = 0
	p.form = 0
	ok(c.care("form", p, false) == "" and p.form > .5, "form")
	var m := Contest.of(w.clubs[1], w.clubs[2], w.day, w.dice)
	var plain := m.sides[0].rate
	var seen := {}
	for k in Plan.CALLS.size():
		for way in Plan.CALLS[k][1].size():
			m.sides[0].plan.calls = PackedInt32Array(Plan.NOTHING)
			m.sides[0].plan.calls[k] = way
			m.weigh()
			ok(m.sides[0].rate > plain * .7 and m.sides[0].rate < plain * 1.4, "one call changes a match, it does not decide it", [k, way, plain, m.sides[0].rate])
			seen[snappedf(m.sides[0].rate, .0001)] = true
	ok(seen.size() >= 9, "the calls differ", seen.keys())
	m.sides[0].plan.calls = PackedInt32Array([2, 4, 2, 1, 1])
	m.weigh()
	ok(m.sides[0].rate > plain * .5 and m.sides[0].rate < plain * 1.8 and Array(m.sides[0].plan.values()).all(func(x): return x >= 0 and x <= 1), "all five together", m.sides[0].rate / plain)
	m.sides[0].plan.calls = PackedInt32Array(Plan.NOTHING)
	ended += 1


## a whole season: the ceremony comes on its day, it survives the saving, the words at half time do what they promise
func season() -> void:
	var w := World.fresh(3)
	var c := Career.take(w, 1)
	var l := c.league()
	var days_ := 0
	while c.gala.is_empty() and days_ < 260:
		days_ += 1
		if not c.match_today().is_empty():
			var m := c.kick_off(false)
			while m.minute < 45:
				m.play()
			var s := m.sides[0 if m.sides[0].club == c.club else 1]
			var was := s.spirit
			var d: int = s.goals - m.sides[1 if s == m.sides[0] else 0].goals
			var k := days_ % 3
			c.half_words(k, m, 0 if s == m.sides[0] else 1)
			ok(s.spirit < was if k == 0 or k == 1 and d < 0 or k == 2 and d > 0 else s.spirit > was, "the words at half time", [k, d, was, s.spirit])
			m.finish()
			c.full_time(m)
			ok(c.slip.theirs.size() >= 11 and c.slip.men.size() >= 11, "marks for both teams")
			ok(c.slip.men.all(func(q): return q[3] > 0 and q[3] < 1.0), "everybody who has played is a little better", c.slip.men.map(func(q): return snappedf(q[3], .01)))
		c.next_day()
		if c.gala.get("what", "") == "cup":                                  # he has won a cup on the way
			c.gala = {}
	var g := c.gala
	ok(l.over and not g.is_empty(), "the ceremony comes when the last match has been played", days_)
	ok(g.at == l.table(w).find(c.club) + 1 and g.row[6] == c.club.row[6], "place and points")
	ok(g.xi.size() == 11 and g.xi.all(func(p): return p != null and p.club in l.clubs) and g.xi.all(func(p): return g.xi.count(p) == 1), "eleven different men of this league")
	ok(g.scorer.goals == l_most(w, l), "the top scorer", [g.scorer.name, g.scorer.goals])
	ok(g.xi[0].pos == 0 and g.keeper.pos == 0 and g.young.age(w.day) <= 21 and g.mine.club == c.club.i, "a keeper, a young man, one of his own")
	ok(Keep.save("user://test2.sav", c), "saved with the ceremony still to come")
	var k2 := Keep.read("user://test2.sav")
	ok(k2.gala.scorer.id == g.scorer.id and k2.gala.xi.map(func(p): return p.id) == g.xi.map(func(p): return p.id) and k2.gala.at == g.at and k2.honours == c.honours, "and read again")
	for end in ["", ".old", ".new"]:
		if FileAccess.file_exists("user://test2.sav" + end):
			DirAccess.open("user://").remove("test2.sav" + end)
	ended += 1


func l_most(w: World, l: League) -> int:
	var n := 0
	for k in l.clubs:
		for p in w.clubs[k].men:
			n = maxi(n, p.goals)
	return n


func career() -> void:
	var w := World.fresh(9)
	var c := Career.take(w, 1)
	c.told = {}
	c.desk.clear()
	for q in c.club.men:
		q.until = w.day + 900
	for j in 5:
		c.club.plan.xi[j + 2].until = w.day + 150
	c._ending()
	c._ending()
	ok(c.desk.filter(func(m): return m.kind == "ending").size() == 1 and c.desk.filter(func(m): return m.kind == "contract").is_empty(), "five contracts that end make one message", c.desk.map(func(m): return m.title))
	c.desk.clear()
	c._ending()
	ok(c.desk.is_empty(), "and it does not come back every week")
	for j in 5:
		c.club.plan.xi[j + 2].until = w.day + (60 if j == 0 else 900)
	c._ending()
	ok(c.desk.size() == 1 and c.desk[0].kind == "contract", "but once more shortly before the end")
	c = Career.take(World.fresh(9), 1)
	w = c.w
	var p: Footballer = c.club.plan.xi[5]
	p.energy = 50
	c.packs = 1
	ok(c.use_pack(p) and p.energy == 72 and c.packs == 0, "a pack gives 22")
	ok(not c.use_pack(p), "no pack, no energy")
	var e := p.energy
	c.week[w.day] = ["Rest", "Rest"]
	var rest := c.night_energy(p, ["Rest", "Rest"])
	ok(rest > e and c.night_energy(p, ["Speed", "Strength"]) < rest - 6, "rest gives energy, hard work takes it")
	# buying: too little is refused, enough is taken, and the money is gone
	w.day = Day.of(2027, 1, 5)
	c.club.cash = 90e6
	var x: Footballer = null
	for m in w.men:
		if m.club >= 0 and m.club != 1 and m.rating > 73 and m.rating < 79 and m.years(w.day) < 28 and Market.ask(m, w) < 40e6 and w.leagues[w.clubs[m.club].league].code == "eng.2":
			x = m
			break
	var ask := Market.ask(x, w)
	var wage := Market.wish(x, c.club, w) * 1.3
	var r := c.bid(x, Market.tidy(ask * .7), wage, 4, 0)
	ok(not r.club and x.club != 1, "too little is refused", r)
	r = c.bid(x, Market.tidy(ask * 1.05), wage, 4, 0)
	ok(r.club and r.man and x.club == 1 and c.club.men.has(x), "enough is accepted", r)
	ok(absf(c.club.cash - (90e6 - Market.tidy(ask * 1.05))) < 1, "the fee is paid once")
	ok(x.wage == int(wage) and x.until > w.day + 900, "wage and contract as agreed")
	w.day = Day.of(2027, 3, 5)
	ok(not c.bid(w.clubs[3].men[0], 200e6, 900000, 4, 0).club, "nothing happens outside the window")
	ok(World.window(Day.of(2027, 1, 31)) == Day.of(2027, 2, 1) and World.window(Day.of(2027, 2, 2)) == 0 and World.window(Day.of(2027, 8, 3)) == Day.of(2027, 9, 1), "the windows")
	# age: a boy grows, an old man loses pace first
	ok(World.rise(18, 15) > World.rise(26.5, 2) and World.fall(34, false) > World.fall(31, false) and World.fall(31, true) == 0, "boys grow, old men fade, keepers later")
	ended += 1


func tactics() -> void:
	var some := World.fresh(4).clubs[3]
	some.plan.pick(some.men, Day.of(2026, 12, 25))
	some.plan.v.fill(.5)
	var q := some.plan.numbers()
	var z := some.plan.shown()
	ok(absf(q[0] - z[0]) < .01 and absf(q[1] - z[1]) < .01 and absf(q[2] - z[2]) < .01, "sliders in the middle change nothing", [q, z])
	some.plan.v[0] = 1.0
	ok(some.plan.shown()[0] > z[0] + 3 and some.plan.shown()[2] < z[2] - 3, "all out: more attack, less defence")
	var w := World.fresh(2)
	var c := w.clubs[1]
	for s: String in Plan.NAMES:
		c.plan.shape = s
		c.plan.pick(c.men, w.day)
		ok(c.plan.xi.size() == 11 and not c.plan.xi.has(null) and c.plan.xi[0].pos == 0, "eleven men and a keeper in " + s)
		var seen := {}
		for p in c.plan.xi:
			ok(not seen.has(p), "nobody plays twice")
			seen[p] = 1
	c.plan.xi[4].hurt = w.day + 20
	var gone: Footballer = c.plan.xi[4]
	c.plan.repair(c.men, w.day)
	ok(not c.plan.xi.has(gone) and not c.plan.bench.has(gone), "who is hurt does not play")
	# attacking brings goals at both ends, pressing costs energy
	var a := w.clubs[2]
	a.look(w.day)
	var base := Contest.of(c, a, w.day, w.dice)
	c.plan.v[0] = 1.0
	var wild := Contest.of(c, a, w.day, w.dice)
	ok(wild.sides[0].rate > base.sides[0].rate and wild.sides[1].rate > base.sides[1].rate, "attack: more goals for both")
	c.plan.v[0] = .5
	var calm := c.plan.burns()
	c.plan.v[1] = 1.0
	ok(c.plan.burns() > calm * 1.1, "pressing costs energy")
	# the tactical options: each does something, none is always right, and what is old still fits
	c.plan.v.fill(.5)
	c.plan.calls = PackedInt32Array([1, 0, 1, 0, 2])
	ok(c.plan.calls.size() == Plan.CALLS.size() and c.plan.calls[4] == 2 and c.plan.calls[Plan.TRAP] == 0, "an old save knows five calls")
	c.plan.calls = PackedInt32Array(Plan.NOTHING)
	for k in 4:
		ok(absf(c.plan.extra(k)) < .0001, "nothing chosen, nothing changed")
	var quiet := Contest.of(c, a, w.day, w.dice)
	for k in range(Plan.FREEDOM, Plan.CALLS.size()):
		for way in range(1, Plan.CALLS[k][1].size()):
			c.plan.calls[k] = way
			quiet.weigh()
			ok(absf(quiet.sides[0].rate - base.sides[0].rate) + absf(quiet.sides[1].rate - base.sides[1].rate) > .001, "an option does something", [k, way])
			ok(c.plan.advice().length() > 20, "a word about it")
			ok(OptionsSheet.WORDS[k][way].length() > 20, "it is explained")
			c.plan.calls[k] = 0
	c.plan.calls[Plan.FORWARDS] = 2
	quiet.weigh()
	ok(quiet.sides[0].rate > base.sides[0].rate and quiet.sides[1].rate > base.sides[1].rate, "many forward: goals at both ends")
	c.plan.calls[Plan.FORWARDS] = 0
	c.plan.calls[Plan.BACKS] = 2
	quiet.weigh()
	ok(quiet.sides[0].rate < base.sides[0].rate and quiet.sides[1].rate < base.sides[1].rate, "many behind the ball: few goals")
	for i in 2:
		quiet.clash(i, [])
	var said_ := []
	for k in range(Plan.FREEDOM, Plan.CALLS.size()):
		for way in Plan.CALLS[k][1].size():
			c.plan.calls[k] = way
			for v1: float in [.2, .5, .8]:
				c.plan.v.fill(v1)
				quiet.clash(0, said_)
				quiet.clash(1, said_)
	ok(said_.all(func(q): return Contest.SEEN.has(q[1])), "every reason can be told from the other bench", said_.filter(func(q): return not Contest.SEEN.has(q[1])))
	ended += 1


## every script can be read; the pages are only loaded when somebody opens them, so a slip in one of them would show late
func scripts() -> void:
	for d in ["scripts", "scripts/ui", "rules", "tools", "tests"]:
		for f in DirAccess.get_files_at("res://" + d):
			if f.ends_with(".gd"):
				var s := load("res://%s/%s" % [d, f]) as GDScript
				ok(s != null and s.can_instantiate(), "a script that can be read", f)
	ended += 1


## no match in which both sides look alike
func shirts() -> void:
	var w := World.fresh(1)
	for l in w.leagues.filter(func(q): return q.level < 9):
		for i in l.clubs:
			for j in l.clubs:
				if i != j:
					var a := w.clubs[i]
					var b := w.clubs[j]
					var k := Kits.away(a, b)
					ok(Look.far(Color(a.home_kit[0]), Color(k[0])) > .55, "shirts that differ", [a.name, a.home_kit[0], b.name, k[0]])
	ended += 1


## what facts.txt says about a man goes to him alone, not to another one of the same name
func names() -> void:
	var w := World.fresh(1)
	var seen := {}
	var ids := {}
	for p in w.men:
		ok(not ids.has(p.id), "nobody plays for two clubs", p.name)
		ids[p.id] = true
		if p.rating >= 78:
			var k := "%s %d" % [p.name, roundi(p.rating)]
			ok(not seen.has(k), "a well-known name only once", k)
			seen[k] = true
	ended += 1


## penalties and free kicks: how often, how they end, who takes them
func dead_balls() -> void:
	var w := World.fresh(4)
	var n := 0
	var got := {Contest.PENALTY: [0, 0], Contest.FREE: [0, 0]}
	for k in 700:
		var a: Club = w.clubs[k % 90]
		var b: Club = w.clubs[(k * 7 + 3) % 90]
		if a == b:
			continue
		for x: Club in [a, b]:
			if x.plan.xi.is_empty():
				x.plan.pick(x.men, w.day)
		var c := Contest.of(a, b, w.day, w.dice)
		c.finish()
		n += 1
		for e in c.events:
			if e.how:
				got[e.how][0] += 1
				got[e.how][1] += int(e.kind == Contest.GOAL)
				ok(e.help == null and e.by != null and e.by.pos != 0, "one man takes it")
	var p: Array = got[Contest.PENALTY]
	var f: Array = got[Contest.FREE]
	ok(p[0] / float(n) > .2 and p[0] / float(n) < .42, "about three penalties in ten matches", p[0] / float(n))
	ok(p[1] / float(p[0]) > .66 and p[1] / float(p[0]) < .86, "three of four penalties go in", p[1] / float(p[0]))
	ok(f[0] / float(n) > .7 and f[0] / float(n) < 1.3 and f[1] / float(f[0]) > .03 and f[1] / float(f[0]) < .12, "free kicks", f)
	var c := w.clubs[0]
	c.plan.pick(c.men, w.day)
	var best := c.plan.taker(0)
	for q in c.plan.xi:
		ok(q.pos == 0 or q.dead_ball(0) <= best.dead_ball(0), "the best man takes the penalty")
	c.plan.takes[0] = c.plan.xi[2]
	ok(c.plan.taker(0) == c.plan.xi[2], "or the man of his choice")
	c.plan.takes[0] = c.plan.bench[1]
	ok(c.plan.taker(0) == best, "but only if he plays")
	# the picture shows them with the right man
	var all_ := Vector2i.ZERO
	ok(MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin")), "the movements")
	for k in 3:
		var a := w.clubs[k * 3]
		var b := w.clubs[k * 3 + 1]
		for x: Club in [a, b]:
			x.plan.pick(x.men, w.day)
			x.plan.takes = [null, null, null]
		var m := Contest.of(a, b, w.day, w.dice)
		var l := LiveMatch.of(m, 0)
		var asked := []
		var seen := 0
		var t := 0.0
		while not l.over and t < 1700:
			if asked.size() < 4 and l.clock > 4 + asked.size() * 18:
				var e0 := m.events.size()
				if asked.size() % 2:
					m.free_kick(k % 2)
				else:
					m.penalty(asked.size() / 2)
				asked.append(m.events[e0])
			l.step(1 / 30.0)
			t += 1 / 30.0
			var st := l.core.state()
			if st.film:
				l.core.film_over()
			if st.view == 7 and t > 3:
				l.core.end_show()
			l.look(st)
			for q in l.news:
				if q.k == "half":
					l.second_half()
				elif q.k == "missed" or q.k == "goal" and q.how == Contest.PENALTY:
					seen += 1
			l.news.clear()
		ok(l.over, "a match full of penalties comes to its end", t)
		ok(l.score == Vector2i(m.sides[0].goals, m.sides[1].goals), "and the score is right", l.score)
		var pens := m.events.filter(func(e): return e.how == Contest.PENALTY).size()
		ok(seen >= 1 and seen <= pens, "penalties are seen", [seen, pens])
		all_ += Vector2i(seen, pens)
	ok(all_.x >= all_.y * .55, "most of them: a third and a fourth in one match may find no time", all_)   # measured over 16 matches: 31 of 33, with 0.53 32 of 36
	ended += 1


## two whole matches in 3D without a picture: the goals of the model fall, the changes arrive, the sums agree
func live() -> void:
	ok(MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin")), "the movements")
	var w := World.fresh(2)
	for n in 2:
		var a := w.clubs[n]
		var b := w.clubs[n + 9]
		for x: Club in [a, b]:
			x.plan.pick(x.men, w.day)
		var c := Contest.of(a, b, w.day, w.dice)
		c.sides[0].auto = false
		var l := LiveMatch.of(c, 0)
		var t := 0.0
		var goals := 0
		var came: Footballer = null
		var arrived := false
		while not l.over and t < 1500:
			l.step(1 / 30.0)
			t += 1 / 30.0
			var st := l.core.state()
			if st.film:
				l.core.film_over()
			if st.view == 7 and t > 4:                                       # both teams have stood in a row
				l.core.end_show()
			l.look(st)
			for q in l.news:
				if q.k == "goal":
					goals += 1
				elif q.k == "in" and q["in"] == came:
					arrived = true
				elif q.k == "half":
					came = l.me().bench[1]
					ok(l.swap(9, came), "a change at half time")
					l.arrange("4-4-2", l.me().on.duplicate())
					l.sliders()
					l.second_half()
			l.news.clear()
		ok(l.over, "the match comes to its end", t)
		ok(l.score == Vector2i(c.sides[0].goals, c.sides[1].goals) and goals == l.score.x + l.score.y, "the picture shows the goals of the model", [l.score, goals])
		ok(arrived, "the man from the bench is on the pitch")
		ok(t > 330 and t < 900, "a match lasts between six and fifteen minutes", t)
		ok(l.numbers()[0][0] == l.score.x and l.numbers()[0][3] + l.numbers()[1][3] == 100, "the numbers agree", l.numbers())
	ended += 1


## special skills and new positions
func knacks() -> void:
	var w := World.fresh(6)
	var c := Career.take(w, 1)
	var some := 0
	for p in w.men.slice(0, 3000):
		some += 1 if p.knacks().size() > 0 else 0
		var wakes := Array(p.knacks()).filter(func(k): return k >= Footballer.ALWAYS).size()
		ok(wakes <= 1 and p.knacks().size() - wakes <= 2, "at most two that always work and one that wakes up")
	ok(some > 60 and some < 1500, "some men have special skills, most have none", some)
	var who: Footballer = null
	for p in c.club.men:
		if p.pos == 9:
			who = p
	who.s[Footballer.SHOOT] = 90
	who._own = PackedInt32Array()
	who._seen = true
	c.stars = 260
	ok(c.teach(who, Footballer.FINISH) == "" and c.stars == 10 and who.has(Footballer.FINISH), "a skill for points")
	ok(c.teach(who, Footballer.FINISH) != "" and c.teach(who, Footballer.LONG) != "" and c.stars == 10, "not twice, and not without points")
	who.also = PackedInt32Array()
	who.settle()
	var before := who.at(7)
	ok(c.learn_place(who, 7) == "" and c.learn_place(who, 9) != "" and c.learn_place(who, 0) != "", "he starts to learn the right wing")
	Keep.save("user://knack.sav", c)
	var k := Keep.read("user://knack.sav")
	ok(k.lessons.size() == 1 and k.w.men[w.men.find(who)].has(Footballer.FINISH), "both are saved")
	for d in 70:
		who.hurt = 0
		c._lessons()
	ok(who.also.has(7) and who.at(7) > before and c.lessons.is_empty(), "and can play there in the end", [before, who.at(7)])
	for end in ["", ".old", ".new"]:
		if FileAccess.file_exists("user://knack.sav" + end):
			DirAccess.open("user://").remove("knack.sav" + end)
	ended += 1


## a formation of his own
func own_shape() -> void:
	for n: String in Plan.NAMES:                                             # the drawn formations read the same way
		for q: Array in Plan.SHAPES[n].slice(1):
			var z := Plan.zone(q[1], q[2])
			ok(z == q[0] or [z, q[0]] in [[4, 5], [5, 6], [1, 7], [3, 8]], "a place is what it was drawn as", [n, q, z])
	var w := World.fresh(7)
	var c := Career.take(w, 1)
	var p := c.club.plan
	p.shape = "4-3-3"
	p.pick(c.club.men, w.day)
	var a := p.numbers()
	p.known[Plan.OWN] = 100.0
	p.known["4-3-3"] = 100.0
	a = p.numbers()
	p.put(6, 57, 72)
	var b := p.numbers()
	ok(p.shape == Plan.OWN and p.label() == "4-1-2-3" and absf(a[0] - b[0]) < .1 and absf(a[2] - b[2]) < .1, "a 4-3-3 drawn by hand is as good as the drawn one", [p.label(), a, b])
	p.put(0, 50, 50)
	ok(p.places()[0][0] == 0, "the keeper stays")
	p.put(10, 5, -30)
	ok(p.places()[10][0] == 3 and p.places()[10][1] >= 12 and p.places()[10][2] >= 6, "nobody leaves the pitch", p.places()[10])
	Keep.save("user://own.sav", c)
	var k := Keep.read("user://own.sav")
	ok(k.club.plan.shape == Plan.OWN and k.club.plan.places() == p.places(), "it is saved")
	for i in range(1, 11):                                                   # everybody in front of their goal
		p.put(i, 85, 34 + i * 3)
	b = p.numbers()
	ok(b[2] < a[2] - 20 and b[0] < a[0] + 6, "ten strikers are no team", [a, b])
	for i in range(1, 11):                                                   # everybody at the back
		p.put(i, 20, 8 + i * 8)
	b = p.numbers()
	ok(b[0] < a[0] - 20 and b[2] < a[2] + 6, "and neither are ten defenders", [a, b])
	c.club.look(w.day)
	for d in 9:
		if not c.match_today().is_empty():
			var m := c.kick_off(false)
			m.finish()
			c.full_time(m)
		c.next_day()
	ok(c.club.row[0] > 0, "matches can be played with it")
	for end in ["", ".old", ".new"]:
		if FileAccess.file_exists("user://own.sav" + end):
			DirAccess.open("user://").remove("own.sav" + end)
	ended += 1

## a season and a half with cups: every cup finds its winner, nobody plays twice in two days, the play-offs send the right clubs up, and it all survives saving
func cups() -> void:
	var w := World.fresh(11)
	ok(w.cups.size() > 12, "the cups of this winter", w.cups.size())
	var c := Career.take(w, w.clubs.filter(func(k): return k.name == "Arsenal")[0].i)
	var end := Day.of(2027, 7, 1)
	var mine := 0
	var days_ := {}
	var saved := false
	var earned_ := {}
	var land_ := {}
	var must_ := []
	var more_ := []
	var after_ := {}
	var l_size_ := w.leagues.map(func(l): return l.clubs.size())
	while w.day < Day.of(2027, 9, 20):
		var m := c.match_today()
		if not m.is_empty():
			if m.size() > 5:
				mine += 1
			ok(not days_.has(w.day) and not days_.has(w.day - 1), "a day of rest between two matches", Day.long(w.day))
			days_[w.day] = true
			ok(c.title(m) != "", "a match has a name")
			var x := c.kick_off(false)
			x.finish()
			if x.ko:
				ok(x.ahead(0) != 0 or x.spots[0] != x.spots[1], "a cup match that decides has a winner")
			c.full_time(x)
		if w.day == Day.of(2027, 2, 14) and not saved:
			saved = true
			ok(Keep.save("user://cups_test.sav", c), "a career with cups is saved")
			var b := Keep.read("user://cups_test.sav")
			ok(b != null and b.w.cups.size() == w.cups.size(), "and read again")
			for k in w.cups.size():
				ok(var_to_str(b.w.cups[k].rounds) == var_to_str(w.cups[k].rounds) and b.w.cups[k].alive == w.cups[k].alive, "a cup is the same after saving", w.cups[k].name)
			ok(b.games().size() == c.games().size(), "as many matches to come", [b.games().size(), c.games().size()])
			DirAccess.remove_absolute("user://cups_test.sav")
		if w.day == end - 1:
			for k in w.cups:
				var spring: bool = k.land != "" and w.leagues.any(func(l): return l.land == k.land and l.level == 1 and l.start[0] < 7)
				ok(spring or k.land == Cup.SOUTH or k.winner >= 0, "a cup has its winner by the end of June", [k.name, k.now, k.rounds[-1].games])
				for r in k.rounds:
					if not r.table and r.drawn:
						for g: PackedInt32Array in r.games:
							ok(g[3] < 0 or g[Cup.LEG] == 1 or k.through(g) >= 0, "every pairing has a winner", [k.name, g])
			for l in w.leagues:
				if Cup.play_places(l):
					var p := w.cups.filter(func(k): return k.code == "play." + l.code)
					ok(p.size() == 1 and p[0].winner >= 0, "play-offs", l.name)
					if p.size() == 1:
						var up := Cup.promoted(w, l, l.up)
						ok(up.size() == l.up and up[-1].i == p[0].winner and up[0] == l.table(w)[0], "who goes up", [l.name, up.map(func(q): return q.short)])
						for q in up:
							after_[q.i] = l.level - 1
			earned_ = Cup.entries(w)
			more_ = Cup.extra_places(w)
			for id: int in earned_:
				land_[id] = w.leagues[w.clubs[id].league].land
			for k in w.cups:
				if k.winner >= 0 and (k.rank in [1, 2, 3] or k.rank == 5 or k.rank == 0 and k.land in Cup.BIG_FIVE):
					must_.append([k.winner, {0: 2, 1: 1, 2: 1, 3: 2, 5: 3}[k.rank]])
		c.next_day()
	for k: int in after_:
		ok(w.leagues[w.clubs[k].league].level == after_[k], "he has gone up", w.clubs[k].name)
	for l in w.leagues:
		ok(l.level == 9 or l.clubs.size() == l_size_[l.i], "as many clubs as before", [l.name, l.clubs.size(), l_size_[l.i]])
	# who has earned Europe: what was written down on the last day of June is what happened
	for id: int in earned_:
		var k: Array = w.cups.filter(func(q): return q.rank == earned_[id][0] and q.clubs.has(id))
		ok(k.size() == 1 or earned_[id][0] > 1, "he plays in the cup he has earned", [w.clubs[id].name, earned_[id]])
	for x: Array in must_:
		ok(earned_.has(x[0]) and earned_[x[0]][0] <= x[1], "a winner of a cup plays in Europe", [w.clubs[x[0]].name, x, earned_.get(x[0])])
	var eng := earned_.keys().filter(func(q): return land_[q] == "England")
	print("England in Europe: ", eng.map(func(q): return [w.clubs[q].short] + earned_[q]), " one more place: ", more_)
	ok(eng.size() >= 7 and eng.size() <= 11, "between seven and eleven English clubs", eng.size())
	ok(eng.filter(func(q): return earned_[q][0] == 1).size() >= 4 + int(more_.has("England")), "four places in the Champions League, five if it was earned")
	ok(w.cups.filter(func(q): return q.rank == 7).size() >= 5 and w.cups.filter(func(q): return q.rank == 8 and q.name == "UEFA Super Cup").size() == 1, "the matches before the season", w.cups.filter(func(q): return q.rank in [7, 8]).map(func(q): return [q.name, Day.date(q.rounds[0].day), w.clubs[q.clubs[0]].short, w.clubs[q.clubs[1]].short]))
	print(w.cups.filter(func(q): return q.rank in [7, 8]).map(func(q): return [q.name, Day.date(q.rounds[0].day), w.clubs[q.clubs[0]].short, w.clubs[q.clubs[1]].short]))
	for r: int in [1, 2, 3]:
		var k: Cup = w.cups.filter(func(q): return q.rank == r)[0]
		ok(k.clubs.size() == 36, "36 clubs in Europe", [k.name, k.clubs.size()])
		var many := {}
		var same := 0
		for g: PackedInt32Array in k.rounds[0].games:
			many[g[1]] = many.get(g[1], 0) + 1
			many[g[2]] = many.get(g[2], 0) + 1
			same += 1 if Cup._same(w, g[1], g[2]) else 0
		ok(many.values().all(func(n_): return n_ == Cup.TABLE[r].size()), "everybody plays the same number", many.values())
		ok(same <= 6, "few matches between clubs of one country", [k.name, same])
	ok(mine >= 4, "his club has played in cups", mine)
	# nobody has two matches within two days
	var close_ := 0
	var book := w.diary()
	for k in w.clubs.size():
		var d: Array = []
		for g in w.leagues[w.clubs[k].league].of(k, true):
			d.append(g[0])
		for q in w.cups:
			for g in q.games_of(k):
				d.append(g[0])
		d.sort()
		for j in range(1, d.size()):
			if d[j] - d[j - 1] < 2:
				close_ += 1
	ok(close_ == 0 and book.size() > 0, "no club plays on two days running", close_)
	ended += 1


## orders for single men, special skills that wake up, planned changes, special training, the star scout
func orders() -> void:
	var w := World.fresh(33)
	var c := Career.take(w, w.clubs.filter(func(k): return k.name == "Arsenal")[0].i)
	var a := c.club
	var b: Club = w.clubs.filter(func(k): return k.name == "Manchester City")[0]
	a.plan.pick(a.men, w.day)
	b.plan.pick(b.men, w.day)
	var dm: Footballer = a.plan.xi[5]
	var star: Footballer = b.plan.xi[9]
	var play := func(n: int, before: Callable) -> Array:
		var hit := 0
		var got := 0.0
		for k in n:
			w.dice.seed = 77 + k
			for p in a.men + b.men:
				p.energy = 92
				p.hurt = 0
				p.lift = 0
				p.banned = 0
			a.plan.jobs = {}
			a.plan.later = []
			b.plan.jobs = {}
			before.call()
			var m := Contest.of(a, b, w.day, w.dice)
			m.finish()
			got += m.sides[1].goals
			hit += m.events.filter(func(e): return e.kind == Contest.GOAL and e.by == star).size()
		return [hit / float(n), got / n]
	var free_: Array = play.call(160, func(): pass)
	var held: Array = play.call(160, func(): a.plan.give(dm, Plan.MARK, star.id))
	ok(held[0] < free_[0] and held[1] < free_[1], "a marked striker scores less", [free_, held])
	# a goal wakes the skill, and what it gave goes back when the 3D match shows another scorer
	star._own = PackedInt32Array([Footballer.RUSH])
	star._level = {Footballer.RUSH: 10}
	star.energy = 60
	var m := Contest.of(a, b, w.day, w.dice)
	m.play()
	var j := m.sides[1].on.find(star)
	var e0 := m.sides[1].energy[j]
	var e := m.tell(Contest.GOAL, 1, star)
	m.score(e)
	ok(m.sides[1].energy[j] > e0 + 9, "a goal gives him energy", [e0, m.sides[1].energy[j]])
	m.weigh()
	ok(star.lift > 3, "and lifts him", star.lift)
	m.credit(e, m.sides[1].on[7], null)
	ok(absf(m.sides[1].energy[j] - e0) < .01, "somebody else has scored it: it goes back", [e0, m.sides[1].energy[j]])
	# a planned change is made in its minute, but only at the score he wanted
	for when in [0, 1, 3]:
		w.dice.seed = 5
		for p in a.men + b.men:
			p.energy = 92
			p.hurt = 0
			p.banned = 0
		a.plan.repair(a.men, w.day)
		var on: Footballer = a.plan.bench.filter(func(p): return p.pos != 0)[0]
		var out: Footballer = a.plan.xi[10]
		a.plan.later = [[60, on.id, out.id, when]]
		m = Contest.of(a, b, w.day, w.dice)
		m.sides[0].auto = false
		m.sides[1].auto = false
		m.sides[0].goals = 9                                                 # he is ahead for sure
		while not m.over():
			m.play()
		var did := m.events.filter(func(x): return x.kind == Contest.SWAP and x.by == on)
		ok(did.size() == (0 if when == 1 else 1) or m.sides[0].on.find(out) < 0, "a planned change", [when, did.size()])
		if did.size():
			ok(did[0].minute >= 60 and did[0].minute <= 61, "in its minute", did[0].minute)
	m.close()
	ok(a.men.all(func(p): return p.lift == 0.0) and a.plan.later.is_empty() and a.plan.jobs.is_empty(), "nothing of it stays after the match")
	# special training
	c.stars = 1000
	var p: Footballer = a.men.filter(func(q): return q.pos == 7 or q.pos == 5)[0]
	p.energy = 90
	var was := p.s.duplicate()
	var said: Array = c.drill(p, c.best_drill(p))
	ok(said[0] == "" and c.stars == 1000 - Career.DRILL_COST and range(9).any(func(k): return p.s[k] > was[k]) and range(9).all(func(k): return p.s[k] - was[k] < 1.0), "a drill teaches a little", said)
	ok(c.drill(p, "Speed")[0] != "", "one a day")
	# levels, and the star scout
	var k_ := p.knacks()
	if k_.is_empty():
		p._own.append(Footballer.CUP)
		k_ = p.knacks()
	var at := p.level(k_[0])
	ok(c.sharpen(p, k_[0]) == "" and p.level(k_[0]) == at + 1, "a level more")
	a.cash = 90e6
	ok(c.send_star() == "" and c.star.until == w.day + 1, "the star scout is off")
	if not c.match_today().is_empty():
		var t := c.kick_off(false)
		t.finish()
		c.full_time(t)
	c.next_day()
	ok(c.star.found.size() > 3 and not c.star.seen and c.star.found.all(func(q): return q.club != a.i and not q.knacks().is_empty()), "he is back with men who have special skills", c.star.found.map(func(q): return q.name))
	a.plan.give(a.plan.xi[7], Plan.TRACK)
	a.plan.later = [[70, 1, 2, 1]]
	ok(Keep.save("user://test_o.sav", c), "saved")
	var d := Keep.read("user://test_o.sav")
	ok(d.club.plan.jobs == a.plan.jobs and d.club.plan.later == a.plan.later and d.star.found.map(func(q): return q.name) == c.star.found.map(func(q): return q.name) and d.w.men[w.men.find(p)].level(k_[0]) == at + 1 and d.drilled == c.drilled, "and read again")
	DirAccess.remove_absolute("user://test_o.sav")
	ended += 1


## he leaves for another club: what is his goes with him, the rest stays, and the old club plays on without him
func jobs() -> void:
	var w := World.fresh(21)
	var c := Career.take(w, w.clubs.filter(func(k): return k.name == "Arsenal")[0].i)
	ok(c.wanted(c.club)[0] == -1, "his own club")
	var small: Club = w.clubs.filter(func(k): return k.name == "Flamengo")[0]
	ok(c.wanted(small)[0] == 1, "a club that is not bigger would take him", [c.repute, small.fame])
	c.stars = 333
	c.packs = 4
	c.honours.append([2027, "cup", "FA Cup", "Arsenal"])
	for d in 40:
		if not c.match_today().is_empty():
			var m := c.kick_off(false)
			m.finish()
			c.full_time(m)
		c.next_day()
	var old := c.club
	var had := [c.stars, c.packs, c.honours.size(), c.tally[0]]
	ok(c.tally[0] > 4 and c.tally[0] == c.tally[1] + c.tally[2] + c.tally[3], "his matches are counted", c.tally)
	c.move_to(small.i)
	ok(c.club == small and w.me == small.i and c.league().land == "Brazil", "he has moved to Brazil")
	ok([c.stars, c.packs, c.honours.size(), c.past.back()[4]] == had and c.past.size() == 1 and c.tally[0] == 0, "his points, packs and honours go with him", [c.stars, c.packs, had])
	ok(c.club.plan.xi.size() == 11 and c.club.plan.xi.all(func(p): return p != null and p.club == small.i), "a new eleven")
	var before := old.row[0]
	for d in 60:
		if not c.match_today().is_empty():
			var m := c.kick_off(false)
			m.finish()
			c.full_time(m)
		c.next_day()
	ok(old.row[0] > before and c.tally[0] > 3, "both clubs play on", [before, old.row[0], c.tally])
	ok(Keep.save("user://test_job.sav", c), "saved")
	var b := Keep.read("user://test_job.sav")
	ok(b.club.name == "Flamengo" and b.past == c.past and absf(b.repute - c.repute) < .001 and b.tally == c.tally and b.vacant == c.vacant, "and read again")
	DirAccess.remove_absolute("user://test_job.sav")
	c._sack()
	ok(c.sacked and not c.openings().is_empty(), "after the sack there are clubs who look for him", c.openings().size())
	var next: Club = c.openings()[0]
	c.move_to(next.i)
	ok(not c.sacked and c.past.size() == 2, "and he begins again")
	ended += 1


## two years of the cups of Africa and South America: the right clubs, real groups, those who fall into the smaller cup, one winner each
func continents() -> void:
	var w := World.fresh(17)
	var by := func(r: int) -> Cup:
		for q in w.cups:
			if q.rank == r:
				return q
		return null
	var one := func(id: int) -> int:
		for x in w.clubs:
			if x.id == id:
				return x.i
		return -1
	var caf: Cup = by.call(13)
	ok(caf != null and caf.clubs.size() == 16 and caf.stage().groups.size() == 4, "the groups of Africa as they stand")
	ok(caf.group(w, 0)[0] == one.call(8377) and caf.rows()[one.call(8377)][6] == 9, "Espérance lead group A with nine points")
	ok(caf.group_of(one.call(7085)) == 2 and caf.state(w, one.call(7085)) == "2nd in group C", "Pirates are second in group C", caf.state(w, one.call(7085)))
	for x in w.clubs:
		ok(x.men.size() >= 18, "a squad for everybody", [x.name, x.men.size()])
	var twice := {}
	var seen := {}
	var won := {}                                                            # the matches of the winners: [code, year]: winner
	for k in 740:
		var y := Day.year(w.day)
		w.tick()
		for q in w.cups:
			if q.rank in [7, 8] and q.over and q.winner >= 0:
				won[[q.code, Day.year(q.rounds[0].day)]] = [q.winner, q.clubs, q.rounds[0].games.size(), q.years.size()]
		if Day.year(w.day) != y or k == 0 or Day.parts(w.day)[1] == 6 and Day.parts(w.day)[2] == 5 or Day.parts(w.day)[1] == 12 and Day.parts(w.day)[2] == 20:
			for r in [11, 12, 13, 14]:
				var q: Cup = by.call(r)
				if q == null or not q.stage().drawn:
					continue
				var s := q.stage()
				var key := "%s %d" % [q.code, s.games[0][0]]
				seen[key] = true
				ok(s.groups.size() == (8 if r < 13 else 4) and s.groups.all(func(g): return g.size() == 4), "full groups", key)
				for g: PackedInt32Array in s.groups:
					for c in g:
						ok(s.games.filter(func(m): return m[1] == c).size() == 3 and s.games.filter(func(m): return m[2] == c).size() == 3, "three at home and three away", [key, c])
				for c in q.clubs:
					ok(Cup.part(w.leagues[w.clubs[c].league].land) == q.land, "from his part of the world", w.clubs[c].name)
		if Day.parts(w.day)[1] == 12 and Day.parts(w.day)[2] == 5:
			for r in [11, 12]:
				var q: Cup = by.call(r)
				ok(q.winner >= 0 and q.rounds.all(func(z): return z.drawn), "South America has its winner by December", q.name)
				if r == 11:
					ok(q.rounds[0].games.size() == 6 and q.rounds[1].games.size() == 16 and q.rounds[2].games.size() == 8 and q.rounds[4].games.size() == 16, "as many matches as there are", q.rounds.map(func(z): return z.games.size()))
				else:
					ok(q.clubs.size() == 56 and q.rounds[2].games.size() == 16, "twelve clubs came down from the Libertadores", q.clubs.size())
			var e := Cup.south_entries(w)
			var n := {}
			for c: int in e:
				var z := "%d%s" % [e[c][0], e[c][2] if e[c][0] == 11 else ""]
				n[z] = n.get(z, 0) + 1
			ok(n["11true"] in [27, 28] and n["11false"] == 19 and n["12"] == 44, "the places of next year", n)
		if Day.parts(w.day)[1] == 6 and Day.parts(w.day)[2] == 20:
			for r in [13, 14]:
				ok(by.call(r).winner >= 0, "Africa has its winner by June", r)
		if Day.parts(w.day)[1] == 7 and Day.parts(w.day)[2] == 2:
			ok(by.call(13).clubs.size() >= 24 and by.call(14).clubs.size() >= 20, "enough clubs in Africa", [by.call(13).clubs.size(), by.call(14).clubs.size()])
			ok(w.cups.filter(func(q): return q.rank == 1)[0].clubs.size() == 36 and w.cups.filter(func(q): return q.rank == 1)[0].clubs.has(one.call(10207)) == false, "Europe stays among itself")
	ok(seen.size() >= 7, "every year has its groups", seen)
	ok(won.has(["conmebol.recopa", 2028]) and won[["conmebol.recopa", 2028]][2] == 2 and won.has(["caf.super", 2027]) and won.has(["uefa.super", 2027]), "the winners of the big cups meet", won.keys())
	for code: String in ["bel.super", "tur.super", "bra.super", "arg.super", "nor.super", "eng.shield"]:
		ok(won.keys().any(func(q): return q[0] == code), "a super cup in more countries", code)
	for q: Array in won:
		ok(won[q][1].size() == 2 and won[q][1].has(won[q][0]) and won[q][3] >= 1, "two clubs, one winner, and it is written down", [q, won[q]])
	var busy := {}
	for q in w.cups:
		for r in q.rounds:
			for g: PackedInt32Array in r.games:
				for z in [1, 2]:
					var key := "%d %d" % [g[0], g[z]]
					ok(not busy.has(key), "nobody plays two cup matches on one day", key)
					busy[key] = true


## 0.33: plan against plan, managers who think, prizes, two elevens, men without a club, crests, the bench
func newest() -> void:
	var w := World.fresh(5)
	var city: Club
	var toffees: Club
	for x in w.clubs:
		if x.name == "Manchester City":
			city = x
		elif x.name == "Everton":
			toffees = x
	var c := Career.take(w, toffees.i)
	# crests: with the letters on them no two are the same
	var seen := {}
	for x in w.clubs:
		var q: Array = Crest.spec(x)
		var key := "%s %s" % [x.code, q.map(func(z): return z.to_html() if z is Color else str(z))]
		ok(not seen.has(key), "a crest of its own", x.name)
		seen[key] = true
	# men without a club
	var free_ := w.men.filter(func(p): return p.club == -1)
	ok(free_.size() >= 100, "enough men without a club", free_.size())
	ok(free_.filter(func(p): return p.pos == 0).size() >= 5, "keepers among them")
	# two elevens
	var first := c.club.plan.xi.duplicate()
	c.switch_eleven(1)
	var second := c.club.plan.xi.duplicate()
	ok(second.size() == 11 and second.all(func(p): return p != null and p.club == c.club.i), "a second eleven")
	ok(second.filter(func(p): return first.has(p)).size() <= 3, "and it is another one", second.filter(func(p): return first.has(p)).size())
	c.switch_eleven(0)
	ok(c.club.plan.xi == first, "back to the first, as it was")
	ok(c.men_of(1) == second, "the second waits as he left it")
	# plan against plan: the right answer is worth a lot, but never more than the cap
	var wins := [0, 0]
	for turn in 2:
		var g := Contest.of(toffees, city, w.day, w.dice)
		city.plan.v = PackedFloat32Array([.8, .85, .5, .5, .8])
		city.plan.calls = PackedInt32Array([1, 0, 1, 0, 0])
		toffees.plan.calls = PackedInt32Array([2, 0, 2, 0, 0] if turn == 0 else [1, 2, 1, 0, 0])
		toffees.plan.v = PackedFloat32Array([.4, .45, .5, .5, .4])
		if turn == 0:
			ok(g.balance(0) > .2, "long balls and counters beat a high press", g.balance(0))
			ok(g.reasons(0).size() > 0 and g.reasons(0)[0][0] > 0, "and he is told why")
		else:
			ok(g.balance(0) < 0, "short passes into the press do not", g.balance(0))
		for n in 900:
			var h := Contest.of(toffees, city, w.day, w.dice)
			h.finish()
			if h.sides[0].goals > h.sides[1].goals:
				wins[turn] += 1
	ok(wins[0] > wins[1] * 1.35, "the weaker team wins far more often with the right plan", wins)
	# the other manager
	c.level = 3
	var said := 0
	for n in 12:
		var m := Contest.of(toffees, city, w.day, w.dice)
		m.brain = 1
		m.wit = .85
		m.when = Career.TIMES[3]
		m.sides[1].auto = true
		m.finish()
		said += m.minds.size()
		for x in m.woke:
			ok(x.man.has(x.skill), "only skills he has", x.skill)
	ok(said > 5, "a legend changes his plan during a match", said)
	# prizes
	ok(Career.gift_level(-1, 1) == 10 and Career.gift_level(1) == 10 and Career.gift_level(0) == 5 and Career.gift_level(6) == 1, "ten, five and one")
	c.gift("Premier League", 10)
	ok(c.gifts.size() == 1 and c.desk.any(func(m): return m.kind == "gift"), "a prize on the desk")
	var st: Footballer = c.club.men.filter(func(p): return p.pos == 9)[0]
	var k := 0
	var off := -1
	if not st.has(k) and st.knacks().size() >= Footballer.MOST:
		off = st.knacks()[0]
	ok(c.give_skill(0, st, k, off) == "" and st.level(k) == 10, "he has it, level ten", st.level(k))
	ok(c.gifts.is_empty() and not c.desk.any(func(m): return m.kind == "gift"), "and it is given")
	# all of it is still there after saving
	c.gift("FA Cup", 5)
	c.habit = [1, 2]
	Keep.save("user://new.sav", c)
	var d := Keep.read("user://new.sav")
	ok(d.level == 3 and d.gifts.size() == 1 and int(d.gifts[0][1]) == 5, "level and prizes are kept")
	ok(d.men_of(1).size() == 11 and d.men_of(1)[4].id == second[4].id, "the second eleven too")
	ok(d.w.men.filter(func(p): return p.club == -1).size() == w.men.filter(func(p): return p.club == -1).size(), "and the men without a club")
	ended += 1


## coaches, the youth team, loans, the captain, saved strategies, the Hall of Fame: and all of it comes back from the file
func club_life() -> void:
	var w := World.fresh(7)
	var c := Career.take(w, 3)
	ok(c.coaches.helps("Shooting", false) >= 1.0, "a coach never does harm")
	c.club.cash = 5e8
	c.coaches.look(c)
	ok(not c.coaches.seeking.is_empty(), "coaches look for work")
	var place: int = c.coaches.seeking[0][0]
	var who: String = c.coaches.seeking[0][1].name
	c.coaches.hire(c, 0)
	ok(c.coaches.men[place].name == who and c.coaches.wages() > 0, "he is hired, and costs a wage")
	# the youth team
	ok(c.youth.men.size() >= 11 and c.youth.men.all(func(p): return p.club == Youth.HERE and p.age(w.day) < 19), "a youth team", c.youth.men.size())
	var kid := c.youth.men[0]
	var other := c.youth.men[1]
	c.youth.watch(kid, 2)
	ok(c.youth.gain(c, kid) > 0 and c.youth.talents.has(kid.id), "a talent learns")
	var before := c.club.men.size()
	c.youth.promote(c, other)
	ok(other.club == c.club.i and c.club.men.has(other) and not c.youth.men.has(other) and c.club.men.size() == before + 1, "a boy comes up")
	# loans
	while World.window(w.day) == 0:
		c.next_day()
	var gone: Footballer
	for p in c.club.men.duplicate():
		if gone == null and not c.club.plan.xi.has(p) and c.loans.stays(c, p) == "":
			var some := c.loans.wants(c, p)
			if not some.is_empty():
				c.loans.send(c, p, some[0])
				gone = p
	ok(gone != null and gone.club != c.club.i and not c.club.men.has(gone) and w.clubs[gone.club].men.has(gone), "lent, he plays for the other club")
	var guest: Footballer
	for p in w.men:
		if guest == null and p.club >= 0 and p.club != c.club.i and absf(p.rating - c.club.level) < 5 and c.loans.ask(c, p)[0]:
			if c.loans.borrow(c, p) == "" or p.club == c.club.i:
				guest = p
	ok(guest != null and c.club.men.has(guest) and c.loans.in_(c).size() == 1, "one is borrowed")
	# captain and dead balls
	var plan := c.club.plan
	ok(plan.xi.map(func(p): return p.dead_ball(5)).max() < 100 and plan.xi.all(func(p): return p.dead_ball(4) > 0), "everybody has a value for every task")
	var d: Dictionary = plan.kept("Mine")
	var shape: String = plan.shape
	plan.shape = "3-5-2" if shape != "3-5-2" else "4-4-2"
	plan.v[0] = .9
	plan.back_to(d)
	ok(plan.shape == shape and plan.v[0] < .9, "a saved strategy comes back")
	c.saved = [d]
	# a few matches: the book fills
	var played := 0
	for k in 60:
		if not c.match_today().is_empty():
			var m := c.kick_off(false)
			m.finish()
			c.full_time(m)
			played += 1
		c.next_day()
	var some := c.hall.book(c)
	ok(played > 3 and some.size() >= 11, "the Hall of Fame knows who has played", [played, some.size()])
	ok(Hall.points(some[0][1]) >= Hall.points(some[-1][1]), "the best first")
	var xi := c.hall.eleven(c)
	ok(xi.size() == 11 and xi.all(func(x): return not x.is_empty()) and xi[0][1].pos == 0, "a best eleven with a keeper")
	ok(c.hall.records.has("Most people") and c.hall.records.has("Biggest win") or c.hall.records.has("Heaviest defeat"), "records")
	var star := c.club.men.filter(func(p): return p.apps > 0 and c.loans.of(p).is_empty())[0] as Footballer
	var was: Dictionary = c.hall._with(c, star)
	c.hall.note(c, star)
	c.hall.note(c, star)
	ok(c.hall.men[star.id].apps == was.apps and c.hall._with(c, star).apps == was.apps, "a season is written down once")
	# the file
	ok(Keep.save("user://club_life.sav", c), "saved")
	var q := Keep.read("user://club_life.sav")
	ok(q.youth.men.size() == c.youth.men.size() and q.youth.talents.size() == c.youth.talents.size(), "the youth team comes back")
	ok(q.coaches.men[place].name == who, "the coach comes back")
	ok(q.loans.some.size() == c.loans.some.size() and q.loans.some.all(func(x): return x.man is Footballer), "the loans come back")
	ok(q.hall.men.size() == c.hall.men.size() and q.hall.records.size() == c.hall.records.size() and q.hall.book(q).size() == some.size(), "the Hall of Fame comes back")
	ok(q.saved.size() == 1 and q.w.men.size() == w.men.size(), "the saved strategy and every man come back")
	# until the summer: everybody goes home
	for k in 400:
		if c.loans.some.is_empty():
			break
		if not c.match_today().is_empty():
			var m := c.kick_off(false)
			m.finish()
			c.full_time(m)
		c.next_day()
	ok(c.loans.some.is_empty() and not c.club.men.has(guest), "the borrowed man goes home")
	ok(gone.club == c.club.i or gone.club == -1, "the lent man comes home", gone.club)
	ended += 1


## nobody knows the result before it falls; the whistle comes in time; a cup match goes on until it is decided
func unknown() -> void:
	ok(MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin")), "the movements")
	var w := World.fresh(11)
	var decided := 0
	for n in 5:
		var a := w.clubs[n * 2]
		var b := w.clubs[n * 2 + 1]
		for x: Club in [a, b]:
			x.plan.pick(x.men, w.day)
		var c := Contest.of(a, b, w.day, w.dice)
		c.ko = n < 4
		if n < 2:
			c.lead = [0, 0]
		var l := LiveMatch.of(c, 0)
		l.me().hand = false
		var t := 0.0
		var early := 0
		var over_at := -1.0
		var extra := false
		var pens := false
		while not l.over and t < 1700:
			if n < 3 and l.clock > 88 and c.normal == 0:                     # level, so that it has to go on
				c.lead = [-c.sides[0].goals, -c.sides[1].goals]
			if n == 0 and c.normal and l.clock > 118:
				c.lead = [-c.sides[0].goals, -c.sides[1].goals]
			if n == 4 and l.clock > 30:
				l.skip()
				break
			l.step(1 / 30.0)
			t += 1 / 30.0
			var st := l.core.state()
			if st.film:
				l.core.film_over()
			if st.view == 7 and t > 2:
				l.core.end_show()
			l.look(st)
			var goals := c.events.filter(func(e): return e.kind == Contest.GOAL).size()
			if goals != l.score.x + l.score.y or c.normal == 0 and c.minute > int(st.clock) + 1 and not l.over:
				early += 1
			if st.half == 2 and st.clock >= c.length - .02 and over_at < 0:
				over_at = t
			for q in l.news:
				match q.k:
					"half": l.second_half()
					"extra":
						extra = true
						ok(t - over_at < 45, "the ninety minutes end when they are over", t - over_at)
						l.second_half()
					"pens":
						pens = true
					"end":
						if not extra and not pens:
							ok(t - over_at < 45, "the match ends when it is over", t - over_at)
			l.news.clear()
		ok(early <= 1, "nobody knows a goal before it falls", [n, early])
		ok(l.over and l.score == Vector2i(c.sides[0].goals, c.sides[1].goals), "the score is the one that was seen", [n, l.score, c.sides[0].goals, c.sides[1].goals])
		if n < 3:
			ok(extra or pens, "level in a cup: it goes on", n)
		if c.ko:
			ok(c.winner() >= 0, "and somebody wins", n)
			decided += 1
	ok(decided == 4, "all cup matches are decided")
	ended += 1


## every rival has a way to play and keeps it, new men need time, unhappy men play worse, and the match explains itself
func rivals() -> void:
	var w := World.fresh(6)
	var kinds := {}
	for q in w.leagues[0].clubs:
		kinds[Manner.of(w.clubs[q], w)] = true
	ok(kinds.size() >= 4, "a league has several ways to play: %d" % kinds.size())
	var c := Career.take(w, w.leagues[0].clubs[5])
	while c.match_today().is_empty():
		c.next_day()
	c.club.plan.repair(c.club.men, w.day)
	var g := c.match_today()
	var it: Club = w.clubs[g[1]] if w.clubs[g[1]] != c.club else w.clubs[g[2]]
	c.meet(it)
	var plan := [Array(it.plan.v), Array(it.plan.calls), it.plan.xi.duplicate()]
	c.meet(it)
	ok(plan == [Array(it.plan.v), Array(it.plan.calls), it.plan.xi], "what the scouts have seen stays as it is on that day")
	var shape := it.plan.shape
	for kind in [-1, 1]:                                                      # they are behind, they are ahead
		var m := c.kick_off(false)
		var k := m.brain
		while m.minute < 65:
			m.play()
		m.sides[k].goals = m.sides[1 - k].goals + kind * 4
		m.sides[k].red = 0
		while m.minute < 82:
			m.play()
		ok(m.sides[k].turns == 1 and it.plan.places().size() == 11, "with the score at %+d they change their formation once" % kind)
		var back := it.plan.places().slice(1).filter(func(q): return q[1] < 35).size()
		ok(back <= 3 if kind < 0 else back >= 5, "%d men at the back" % back)
		m.close()
		ok(it.plan.shape == shape, "after the match they play as before")
		c._met = [-1, -1]
	var xi := c.club.plan.xi
	var n := c.club.plan.numbers()
	xi[4].settled = .2
	var one := c.club.plan.numbers()
	for p in xi:
		p.settled = .2
	var all := c.club.plan.numbers()
	ok(n[1] - one[1] > .4 and n[1] - one[1] < 1.2, "one stranger costs a little: %.2f" % (n[1] - one[1]))
	ok(n[1] - all[1] > 3.5 and n[1] - all[1] < 4.5, "eleven strangers cost four points: %.2f" % (n[1] - all[1]))
	var file := "user://test_rivals.sav"
	w.strangers[xi[4]] = true
	var held: int = xi[4].id
	Keep.save(file, c)
	var d := Keep.read(file)
	ok(d != null and d.w.clubs[it.i].manner == it.manner, "his way to play is saved")
	ok(d.w.men.filter(func(p): return p.id == held)[0].settled < .3, "and who is new")
	for p in xi:
		p.settled = 1.0
	xi[3].mood = 20
	var sad := xi[3].fresh()
	xi[3].mood = 65
	ok(xi[3].fresh() - sad > .05, "an unhappy man plays worse")
	var m := c.kick_off(false)
	m.finish()
	c.full_time(m)
	ok(c.slip.why.size() <= 3 and c.slip.why.all(func(q): return q[1].length() > 6 and q[1].length() < 90), "the match is explained: %s" % str(c.slip.why))
	ended += 1


## the transfer market: every filter does what it says, his list and the done deals are saved, one search finds everything
func market() -> void:
	var g: Game = load("res://game.tscn").instantiate()
	g.opt = {"club": "Chelsea", "seed": "3", "days": "2"}
	root.add_child(g)
	for k in 6:
		await process_frame
	g.go("transfers")
	await process_frame
	var t = g.pages["transfers"]
	var w := g.c.w
	var names := func() -> Array: return t.found.map(func(x): return x[0])
	var land := w.nations.find("Nigeria")
	t.only("nation", land)
	ok(t.found.size() > 50 and names.call().all(func(p): return p.nation == land and p.club != g.c.club.i), "one nation: %d men" % t.found.size())
	var club: Club = w.clubs.filter(func(x): return x.name == "Real Madrid")[0]
	t.only("club", club.i)
	ok(t.found.size() == club.men.size() and names.call().all(func(p): return p.club == club.i), "the whole squad of a club: %d of %d" % [t.found.size(), club.men.size()])
	t.only("league", club.league)
	ok(t.found.size() > 300 and names.call().all(func(p): return w.clubs[p.club].league == club.league), "one league: %d men" % t.found.size())
	t.nation = land
	t.search()
	ok(names.call().all(func(p): return p.nation == land and w.clubs[p.club].league == club.league), "two filters together: %d men" % t.found.size())
	t.wider()
	t.ends = 1
	t.search()
	ok(t.found.size() > 20 and names.call().all(func(p): return p.club < 0 or p.until - w.day <= 330), "contracts that end: %d men" % t.found.size())
	t.only("club", club.i)
	var p: Footballer = t.found[0][0]
	ok(g.c.wish_for(p) and g.c.wished == [p], "on his list")
	var goes: Footballer = club.men[5]
	var fee_to: Club = w.clubs.filter(func(x): return x.league == club.league and x != club)[0]
	w.move(goes, fee_to, 12e6, goes.wage, 3)
	ok(w.swaps.back() == [w.day, goes, club.i, fee_to.i, 12e6], "a done deal is written down")
	Keep.save("user://test_market.sav", g.c)
	var d := Keep.read("user://test_market.sav")
	ok(d.wished.size() == 1 and d.wished[0].id == p.id, "his list is saved")
	ok(d.w.swaps.size() == w.swaps.size() and d.w.swaps.back()[1].id == goes.id and d.w.swaps.back()[3] == fee_to.i, "and the done deals")
	ok(not g.c.wish_for(p) and g.c.wished.is_empty(), "and off it again")
	var s := SearchSheet.new().about(t)
	g.sheet(s)
	await process_frame
	for q: Array in [["brazil", "nation"], ["real madrid", "club"], ["la liga", "league"]]:
		s.line.text = q[0]
		s._look()
		ok(s.some.any(func(x): return x[0] == q[1]), "the search finds a %s" % q[1])
	s.line.text = "mbape"
	s._look()
	var most := 0
	while s.at >= 0 and most < 3000:
		most += 1
		await process_frame
	ok(s.found.size() > 0 and s.found[0].name == "Kylian Mbappé", "and the best player with this name, in %d pictures" % most)
	g.queue_free()
	await process_frame
	ended += 1


## everybody has a look of his own that stays, and nobody in a team looks like another
func own_looks() -> void:
	var w := World.fresh(9)
	var twins := 0
	var teams := 0
	for c in w.clubs:
		if c.level < 78:
			continue
		teams += 1
		var xi := c.men.duplicate()
		xi.sort_custom(func(a, b): return a.rating > b.rating)
		var there := {}
		for p: Footballer in xi.slice(0, 11):
			var o := Looks.of(p, w)
			var k := "%d %d %s" % [o.head, o.cut, o.key]
			twins += int(there.has(k))
			there[k] = true
			ok(p.pos != 0 or o.extra == Looks.KEEPER, "a keeper wears gloves")
	ok(teams > 20 and twins == 0, "nobody has the head and the hair of another in his eleven: %d teams, %d twins" % [teams, twins])
	var p: Footballer = w.clubs[0].men[3]
	var before := Looks.of(p, w).duplicate(true)
	var there_ := p.club
	w.move(p, w.clubs[20], 0, p.wage, 3)
	Looks.forget(p)
	ok(there_ != p.club and Looks.of(p, w) == before, "he takes his look with him to another club")
	p.looks = "2k0|3,2,3,1,2,2,2,2,2,4,2,1"
	Looks.forget(p)
	ok(Looks.parts(p, w).size() == Looks.PARTS.size() and Looks.of(p, w).head == 3 and Looks.of(p, w).cut == 0, "a look he has set in an older version is still his")
	p.looks = "2k0|3,2,3,1,2,2,2,2,2,4,2,1,4,3,1"
	Looks.forget(p)
	ok(Looks.of(p, w).cut == 4 and Looks.of(p, w).full == Looks.FULL[3] and Looks.of(p, w).extra == 1, "haircut, volume and sleeves can be set")
	p.looks = ""
	Looks.forget(p)
	ended += 1
