class_name World extends RefCounted
## All clubs, players, leagues and days.
var day := 0
var clubs: Array[Club] = []
var men: Array[Footballer] = []
var shares := []                                                             # men sold on today of whose price he gets a part: [man, sum]
var free: Array[Footballer] = []
var leagues: Array[League] = []                                              # level 9: no league, only clubs that are guests in a cup
var cups: Array[Cup] = []
var catching_up := false                                                     # an old career learns what has happened in the cups meanwhile
var nations := PackedStringArray()
var names := {}                                                              # nation: [first names, last names]
var dice := RandomNumberGenerator.new()
var me := -1                                                                 # the club of the person who plays; -1 = nobody plays
var by_place: Array = []                                                     # for each position the men who play there
var moved := {}                                                              # men who changed clubs in this window
var swaps := []                                                              # the last hundred men who changed clubs: [day, man, from (-1 none), to, fee]
var news := []                                                               # [day, text] of the big transfers and champions
var ids := -1000000
var first_day := 0
signal contract_over(p: Footballer)
static var SCHOOL := 0.3                                                       # how good a club's own boys may become: found by letting the years pass (tests/years.gd)


static func fresh(seed_: int, file := "res://data/world.json") -> World:
	var w := World.new()
	w.dice.seed = seed_
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(file))
	w.day = Day.of(int(d.made.substr(0, 4)), int(d.made.substr(5, 2)), int(d.made.substr(8, 2)))
	w.first_day = w.day
	w.nations = PackedStringArray(d.nations)
	for k: String in d.names:
		w.names[int(k)] = d.names[k]
	for x: Array in d.leagues:
		var l := League.new()
		l.i = w.leagues.size()
		l.code = x[0]
		l.name = x[1]
		l.land = x[2]
		l.level = int(x[3])
		l.start = PackedInt32Array([int(x[4].left(2)), int(x[4].right(2))])
		l.end = PackedInt32Array([int(x[5].left(2)), int(x[5].right(2))])
		l.up = int(x[6])
		l.down = int(x[7])
		l.rich = x[8]
		w.leagues.append(l)
	for x: Array in d.clubs:
		var c := Club.new()
		c.i = w.clubs.size()
		c.id = int(x[0])
		c.name = x[1]
		c.short = x[2]
		c.code = x[3]
		c.league = int(x[4])
		c.fame = x[5]
		c.level = x[5]
		c.seats = int(x[6])
		c.ground = x[7]
		c.home_kit = x[8]
		c.away_kit = x[9]
		c.row = PackedInt32Array(x[10])
		w.leagues[c.league].clubs.append(c.i)
		w.clubs.append(c)
	for x: Array in d.players:
		w._comes(x)
	for x: Array in d.fixtures:
		w.leagues[int(x[0])].games.append(PackedInt32Array([int(x[1]), int(x[2]), int(x[3]), -1, -1]))
	w.sort_places()
	for c in w.clubs:
		w.settle_club(c, true)
		w.number(c)
	for l in w.leagues:
		l.sort()
		l.apart()
		if l.level == 9:
			l.over = true
		elif l.games.is_empty() and l.code in ["sui.1", "nga.1"]:             # no list there: the rest of the season with a table from nought
			for c in l.clubs:
				w.clubs[c].clear_row()
			l.make(w.day + 8, Day.next(l.end[0], l.end[1], w.day), 1 if l.clubs.size() > 14 else 2, w.dice)
		elif l.games.is_empty():
			l.over = true
	Cup.real(w, d.get("cups", []))
	return w


## one line of the data becomes a man, at his club or without one
func _comes(x: Array) -> Footballer:
	var p := Footballer.new()
	p.club = int(x[0])
	p.id = int(x[1])
	p.name = x[2]
	p.born = int(x[3])
	p.nation = int(x[4])
	p.pos = int(x[5])
	p.also = PackedInt32Array(x[6])
	p.top = x[8]
	p.num = int(x[9])
	p.cm = int(x[10])
	p.apps = int(x[11])
	p.goals = int(x[12])
	p.helps = int(x[13])
	if x.size() > 14:
		p.looks = x[14]
	p.played = p.apps
	p.marks = p.apps * (6.55 + dice.randfn(0, .15))
	p.shape(x[7])
	p.energy = dice.randf_range(72, 97)
	p.mood = clampf(dice.randfn(68, 9), 35, 95)
	p.form = clampf(dice.randfn(.08, .55), -1.3, 1.3)
	men.append(p)
	if p.club < 0:                                                            # a man without a club
		free.append(p)
		return p
	var year := Day.year(day)
	var c := clubs[p.club]
	var a := p.age(day)
	var more := dice.randi_range(0, 4) if a < 30 else dice.randi_range(0, 2)
	if p.rating > c.level and more == 0 and dice.randf() < .7:
		more = 2
	p.until = Day.of(year + 1 + more, 6, 30)
	p.wage = int(Market.tidy(Market.fair(p.rating, leagues[c.league].rich) * clampf(dice.randfn(1, .14), .6, 1.5)))
	p.bonus = int(Market.tidy(p.wage * .06))
	c.men.append(p)
	return p


## a career from before: the men who were missing in its data come to their clubs, or are free to be signed
func join_late() -> void:
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/world.json"))
	var late := {}
	for i in d.get("late", []):
		late[int(i)] = true
	for p in men:
		late.erase(p.id)
	for n in range(nations.size(), d.nations.size()):
		nations.append(d.nations[n])
	var at := {}
	for c in clubs:
		at[c.id] = c.i
	for x: Array in d.players:
		if not late.has(int(x[1])):
			continue
		if x[0] >= 0:
			var c: int = at.get(int(d.clubs[int(x[0])][0]), -9)
			if c < 0 or c == me and clubs[c].men.size() >= 40:
				continue
			x[0] = c
		var p := _comes(x)
		p.apps = 0
		p.goals = 0
		p.helps = 0
		p.played = 0
		p.marks = 0
		p.num = 0
	for c in clubs:
		number(c)


## a career that began before there were cups: the guests and the new leagues come into the world, and the rounds up to today are played without him
func join_cups() -> void:
	var f := World.fresh(1)
	for k in leagues.size():
		leagues[k].up = f.leagues[k].up
		leagues[k].down = f.leagues[k].down
	for k in range(leagues.size(), f.leagues.size()):
		leagues.append(f.leagues[k])
	if f.nations.size() > nations.size():
		nations = f.nations
	names.merge(f.names)
	var from := clubs.size()
	for k in range(from, f.clubs.size()):
		clubs.append(f.clubs[k])
	for p in f.men:
		if p.club >= from:
			men.append(p)
	sort_places()
	var today := day
	for k in range(f.day, today):                                            # their leagues have gone on as well
		day = k
		for l in leagues:
			if l.i < f.leagues.size() and l.clubs.size() and l.clubs[0] >= from:
				while l.next < l.games.size() and l.games[l.next][0] <= day:
					if l.games[l.next][3] < 0:
						quick(l, l.games[l.next])
					l.next += 1
	day = today
	if today >= Day.of(2027, 6, 20):                                         # that season is over: the cups begin with the next one
		return
	cups = f.cups
	var mine := me
	me = -1
	catching_up = true
	for d in range(f.day, today):
		day = d
		for c in cups:
			c.tick(self)
	catching_up = false
	me = mine
	day = today
	var book := diary()
	for c in cups:
		for r in c.rounds:
			for g: PackedInt32Array in r.games:
				if g[3] < 0:
					g[0] = maxi(g[0], today + 2)
					clear_way(book, g, 2)
	for l in leagues:
		l.sort()


## a career that began before there were cups in Africa and South America: the clubs from there come into the world, and what has been played so far is played without him
func join_continents() -> void:
	var f := World.fresh(1)
	nations = f.nations
	names.merge(f.names, true)
	for k in range(leagues.size(), f.leagues.size()):
		leagues.append(f.leagues[k])
	var from := clubs.size()
	for k in range(from, f.clubs.size()):
		clubs.append(f.clubs[k])
	for p in f.men:
		if p.club >= from:
			men.append(p)
	sort_places()
	var today := day
	var mine := me
	var some: Array[Cup] = []
	var start := f.day
	if today < Day.of(2027, 6, 20):
		some.assign(f.cups.filter(func(c): return c.rank in [13, 14]))
	me = -1
	catching_up = true
	if today >= Day.of(2027, 1, 1) and today < Day.of(2027, 11, 1):
		day = Day.of(2027, 1, 1)
		some.append_array(Cup._abroad(self, true, Cup.south(self), 2027, {}))
	for c in some:
		c.i = cups.size()
		cups.append(c)
		for r in c.rounds:
			for g: PackedInt32Array in r.games:
				g[Cup.WHICH] = c.i
	for d in range(start, today):
		day = d
		for c in some:
			c.tick(self)
	catching_up = false
	me = mine
	day = today
	var book := diary()
	for c in some:
		for r in c.rounds:
			for g: PackedInt32Array in r.games:
				if g[3] < 0:
					g[0] = maxi(g[0], today + 2)
					clear_way(book, g, 2)
	for l in leagues:
		l.sort()


func sort_places() -> void:
	by_place = []
	for k in 10:
		by_place.append([])
	for p in men:
		by_place[p.pos].append(p)


## fans, money and the first best eleven of a club
func settle_club(c: Club, first := false) -> void:
	var l := leagues[c.league]
	c.plan.shape = ["4-3-3", "4-2-3-1", "4-2-3-1", "4-3-3", "4-4-2", "3-5-2", "4-2-3-1", "3-4-3", "5-3-2"][absi(hash(c.id)) % 9]
	c.plan.known = {c.plan.shape: 78.0 + absi(hash(c.id + 5)) % 17}
	c.plan.v = PackedFloat32Array([.5, .5, .5, .5, .5])
	var style := RandomNumberGenerator.new()
	style.seed = hash(c.id) + 7
	for k in 5:
		c.plan.v[k] = clampf(.5 + style.randfn(0, [.10, .12, .15, .15, .10][k]) + ((c.fame - mean(l)) * .008 if k in [0, 1, 4] else 0.0), .25, .8)
	c.look(day)
	if first:
		c.fans = c.seats * clampf(.84 + (c.fame - mean(l)) * .018, .4, 1.25)
		c.cash = Market.budget(c, l) * dice.randf_range(.35, .9)


func mean(l: League) -> float:
	var x := 0.0
	for c in l.clubs:
		x += clubs[c].fame
	return x / maxi(1, l.clubs.size())


## every man has a number of his own
func number(c: Club) -> void:
	var used := {}
	for p in c.men:
		if p.num > 0 and not used.has(p.num):
			used[p.num] = true
		else:
			p.num = 0
	for p in c.men:
		if p.num == 0:
			for n: int in [[1, 13, 12], [2, 22], [4, 5, 6, 15], [3, 21], [6, 16, 14], [8, 18, 17], [10, 20], [7, 19], [11, 17], [9, 19, 18]][p.pos] + range(23, 60):
				if not used.has(n):
					p.num = n
					used[n] = true
					break


# ---------------------------------------------------------------- one day
## plays everything of today that is still open, then lets the night pass
func tick() -> void:
	for p: Footballer in strangers.keys():                                   # at the other clubs too a new man needs his time
		if p.settled >= 1 or p.club < 0:
			strangers.erase(p)
		elif p.club != me:
			p.settled = minf(1, p.settled + .011 * float(Traits.SETTLES[Traits.man(p)[Traits.ADAPT] - 1]))
	for l in leagues:
		while l.next < l.games.size() and l.games[l.next][0] <= day:
			var g := l.games[l.next]
			if g[3] < 0:
				if me >= 0 and l.i == clubs[me].league:
					full(l, g)
				else:
					quick(l, g)
			l.next += 1
		if not l.over and l.next >= l.games.size():
			finish(l)
	for c in cups:
		c.tick(self)
	if me >= 0:
		for c in leagues[clubs[me].league].clubs:
			if c != me:
				rest(clubs[c])
	for k in range(day % 14, men.size(), 14):
		grow(men[k], 14.0 / 365.25)
	var w := window(day)
	if w > 0:
		Market.deals(self, .030 if Day.parts(day)[1] in [7, 8] else .016)
	elif not moved.is_empty():
		moved.clear()
	day += 1
	var p := Day.parts(day)
	if p[2] == 1 and me >= 0:                                                # every month others are looking for a club
		for k in mini(12, free.size()):
			var q := free[dice.randi_range(0, free.size() - 1)]
			if q.club == -1 and dice.randf() < .7:
				q.club = -2
		fill_free()
	elif me >= 0 and free.size() < 60:                                       # in the window the other clubs take many of them
		fill_free(100)
	if p[1] == 7 and p[2] == 1:
		turn(false)
	elif p[1] == 1 and p[2] == 1:
		turn(true)


## is the transfer window open? 0 = no, otherwise the day it closes
static func window(d: int) -> int:
	var p := Day.parts(d)
	if p[1] == 1 or p[1] == 2 and p[2] == 1:
		return Day.of(p[0], 2, 1)
	if p[1] in [7, 8] or p[1] == 9 and p[2] == 1:
		return Day.of(p[0], 9, 1)
	return 0


## the first day of the next window
static func opens(d: int) -> int:
	var p := Day.parts(d)
	return Day.of(p[0], 7, 1) if p[1] < 7 else Day.of(p[0] + 1, 1, 1)


## the night for a club of the computer
func rest(c: Club) -> void:
	for p in c.men:
		p.energy = minf(98, p.energy + (3.1 + (100 - p.energy) * .182) * Career.years_back(p.years(day)))


static func poisson(l: float, d: RandomNumberGenerator) -> int:
	var k := 0
	var x := exp(-l)
	var p := d.randf()
	while p > x and k < 12:
		p *= d.randf()
		k += 1
	return k


## a match of the other leagues: two throws of the dice and who scored
func quick(l: League, g: PackedInt32Array) -> void:
	var h := clubs[g[1]]
	var a := clubs[g[2]]
	for c: Club in [h, a]:
		if day >= c.due:
			c.look(day)
		elif c.plan.repair(c.men, day):
			c.power = c.plan.numbers()
	var r := expect(h, a)
	g[3] = World.poisson(r[0], dice)
	g[4] = World.poisson(r[1], dice)
	h.played(g[3], g[4])
	a.played(g[4], g[3])
	for k in 2:
		var c := h if k == 0 else a
		var win := g[3 + k] - g[4 - k]
		var m := 6.42 + clampf(win, -2, 2) * .2
		for p in c.plan.xi:
			if p:
				p.apps += 1
				p.played += 1
				p.marks += m
				if p.banned > 0:
					p.banned -= 1
		for j in g[3 + k]:
			var who := scorer(c)
			if who:
				who.goals += 1
				who.marks += 1.0
			if dice.randf() < .74:
				var help := scorer(c, Contest.GIVES, 2)
				if help and help != who:
					help.helps += 1
					help.marks += .6
		if dice.randf() < .11:
			var p := c.plan.xi[dice.randi_range(0, 10)]
			if p:
				Harm.happens(p, day, dice)
				c.due = day


static func expect(h: Club, a: Club, neutral := false) -> PackedFloat32Array:
	var x := h.power
	var y := a.power
	var u := .62 * (x[0] - (.72 * y[2] + .28 * y[3])) + .38 * (x[1] - y[1])
	var v := .62 * (y[0] - (.72 * x[2] + .28 * x[3])) + .38 * (y[1] - x[1])
	var one := (Contest.HOME + Contest.AWAY) * .5
	return PackedFloat32Array([clampf((one if neutral else Contest.HOME) * exp(Contest.STEP * u), .08, 7), clampf((one if neutral else Contest.AWAY) * exp(Contest.STEP * v), .08, 7)])


# ---------------------------------------------------------------- cups
## a cup match of today that nobody has played yet
func cup_match(c: Cup, g: PackedInt32Array) -> void:
	var h := clubs[g[1]]
	var a := clubs[g[2]]
	if h.i == me or a.i == me:                                               # his own team, and he was not there
		for k: Club in [h, a]:
			if k.i != me:
				prepare(k, h if k == a else a)
			else:
				k.plan.repair(k.men, day)
		var m := Contest.of(h, a, day, dice)
		m.terms(c, g)
		m.finish()
		done(g, m)
		return
	for k: Club in [h, a]:
		if me >= 0 and k.league == clubs[me].league:                         # the clubs of his league get tired like his own
			k.plan.pick(k.men, day)
			k.power = k.plan.numbers()
			k.due = 0
			for p in k.plan.xi:
				if p:
					p.energy = maxf(20, p.energy - k.plan.burns() * .9)
		elif day >= k.due:
			k.look(day)
		elif k.plan.repair(k.men, day):
			k.power = k.plan.numbers()
	var r := World.expect(h, a, c.rounds[g[Cup.ROUND]].neutral)
	g[3] = World.poisson(r[0], dice)
	g[4] = World.poisson(r[1], dice)
	if c.decides(g) and c.through(g) < 0:
		if c.longer(g):
			g[3] += World.poisson(r[0] * .34, dice)
			g[4] += World.poisson(r[1] * .34, dice)
			g[Cup.HOW] = Cup.EXTRA
		if c.through(g) < 0:
			var s := Contest.lots(.75 + (h.power[3] - a.power[3]) * .002, .75 + (a.power[3] - h.power[3]) * .002, dice)
			g[Cup.HOW] = Cup.SPOT
			g[Cup.PH] = s[0]
			g[Cup.PA] = s[1]
	for k in 2:
		var x := h if k == 0 else a
		for p in x.plan.xi:
			if p:
				p.cups += 1
				p.in_cup(c.name, 0)
				if p.banned > 0:
					p.banned -= 1
		for j in g[3 + k]:
			var who := scorer(x)
			if who:
				who.cup_goals += 1
				who.in_cup(c.name, 1)
			if dice.randf() < .74:
				var help := scorer(x, Contest.GIVES, 2)
				if help and help != who:
					help.in_cup(c.name, 2)
		if dice.randf() < .11:
			var p := x.plan.xi[dice.randi_range(0, 10)]
			if p:
				Harm.happens(p, day, dice)
				x.due = day


## who plays on which day, from now on: {club: {day: matches}}
func diary() -> Dictionary:
	var out := {}
	for l in leagues:
		for k in range(l.next, l.games.size()):
			if l.games[k][3] < 0:
				_note(out, l.games[k])
	for c in cups:
		for r in c.rounds:
			for g: PackedInt32Array in r.games:
				if g[3] < 0:
					_note(out, g)
	return out


static func _note(book: Dictionary, g: PackedInt32Array) -> void:
	for k in [1, 2]:
		if not book.has(g[k]):
			book[g[k]] = {}
		if not book[g[k]].has(g[0]):
			book[g[k]][g[0]] = []
		book[g[k]][g[0]].append(g)


static func _unnote(book: Dictionary, g: PackedInt32Array) -> void:
	for k in [1, 2]:
		var list: Array = book.get(g[k], {}).get(g[0], [])
		for j in range(list.size() - 1, -1, -1):
			if is_same(list[j], g):
				list.remove_at(j)


## days between this day and the nearest match of a club, up to 4. but = the match that is looking for a day itself
static func gap(book: Dictionary, club: int, d: int, but: PackedInt32Array, cups_only := false) -> int:
	var mine: Dictionary = book.get(club, {})
	for k in 4:
		for x: int in ([d] if k == 0 else [d - k, d + k]):
			for m: PackedInt32Array in mine.get(x, []):
				if not is_same(m, but) and (not cups_only or m.size() > 5):
					return k
	return 4


## the day for a cup match: near the day the cup wants, but not beside another cup match of one of the two
func room(book: Dictionary, g: PackedInt32Array, want: int) -> int:
	for least in [3, 2]:
		for x in [0, 1, -1, 2, -2, 6, 7, 8, -6, -7, -8, 13, 14, 15]:
			var d: int = want + x
			if d > day + 1 and World.gap(book, g[1], d, g, true) >= least and World.gap(book, g[2], d, g, true) >= least:
				return d
	return want


## a cup match has its day: league matches that are too near go to another day
func clear_way(book: Dictionary, g: PackedInt32Array, least := 3) -> void:
	for k in [1, 2]:
		for d in range(g[0] - least + 1, g[0] + least):
			var mine: Dictionary = book.get(g[k], {})
			for m: PackedInt32Array in mine.get(d, []).duplicate():
				if m.size() > 5 or is_same(m, g):
					continue
				var to := _other_day(book, m)
				if to != d:
					World._unnote(book, m)
					m[0] = to
					World._note(book, m)


## another day for a league match: a day earlier or later on the same weekend, or else a free evening in the weeks after
func _other_day(book: Dictionary, m: PackedInt32Array) -> int:
	var now := m[0]
	var fits := func(d: int, least: int) -> bool: return d > day + 1 and World.gap(book, m[1], d, m) >= least and World.gap(book, m[2], d, m) >= least
	if fits.call(now, 3):
		return now
	for x in [-1, 1, -2, 2]:
		if Day.week(now + x) in [0, 4, 5, 6] and fits.call(now + x, 3):
			return now + x
	var p := Day.parts(now)
	var end_ := Day.of(p[0] + (1 if p[1] >= 7 else 0), 5, 27) if leagues[clubs[m[1]].league].start[0] >= 7 else Day.of(p[0], 11, 28)
	for least in [3, 2]:
		for d in range(now + 2, end_ + 1):
			if (Day.week(d) in [1, 2] or least == 2 or Day.week(d) in [5, 6]) and fits.call(d, least):
				return d
		if fits.call(now, 2):                                                # two days between are enough if there is nothing better
			return now
	for d in range(now - 3, day + 1, -1):                                    # or earlier
		if fits.call(d, 2):
			return d
	return now


func scorer(c: Club, weights: Array = Contest.TAKES, skill := 1) -> Footballer:
	var sum := 0.0
	var w := PackedFloat32Array()
	w.resize(11)
	var slots: Array = c.plan.places()
	for i in 11:
		var p := c.plan.xi[i]
		if p:
			w[i] = weights[slots[i][0]] * exp((p.s[skill] - 70) * .032)
			sum += w[i]
	var x := dice.randf() * sum
	for i in 11:
		x -= w[i]
		if x <= 0 and w[i] > 0:
			return c.plan.xi[i]
	return null


## a match of his own league, minute by minute
func full(_l: League, g: PackedInt32Array) -> Contest:
	var h := clubs[g[1]]
	var a := clubs[g[2]]
	for c: Club in [h, a]:
		if c.i != me:
			prepare(c, h if c == a else a)
		else:
			c.plan.repair(c.men, day)
	var m := Contest.of(h, a, day, dice)
	m.finish()
	done(g, m)
	return m


## the computer's manager picks his team for today
func prepare(c: Club, other: Club) -> void:
	if c.plan.shape == Plan.OWN:                                             # a match that was never finished had left him in another formation
		var names_ := c.plan.known.keys().filter(func(k): return k != Plan.OWN)
		c.plan.shape = names_[0] if names_.size() else "4-3-3"
	c.plan.pick(c.men, day)
	c.power = c.plan.numbers()
	c.level = Plan.one(c.plan.numbers(c.plan.xi, false))
	c.due = day + 9
	var way: Array = Manner.ALL[Manner.of(c, self)]
	var gap := c.level - other.level
	var fear := clampf((-gap - 5) / 9.0, 0, .75) if dice.randf() < .7 else 0.0  # against a much better team most of them stay behind the ball
	for i in 5:
		c.plan.v[i] = clampf(lerpf(way[3][i], Manner.ALL[Manner.WALL][3][i], fear) + gap * [.010, .0, .0, .0, .008][i] + dice.randfn(0, .035), .2, .8)
	# what he calls: now and then something that suits his men, or the size of the task
	var k := PackedInt32Array(way[4] if fear < .4 else Plan.NOTHING)
	var out := [0.0, 0.0, 0.0]                                               # the left, the middle, the right
	var n := [0, 0, 0]
	for j in range(1, 11):
		var p := c.plan.xi[j]
		var at: Array = c.plan.places()[j]
		if p and at[1] > 25:
			var side := 0 if at[2] < 25 else 2 if at[2] > 75 else 1
			out[side] += p.rating
			n[side] += 1
	for side in 3:
		out[side] = out[side] / n[side] if n[side] else 0.0
	if k[1] == 0 and dice.randf() < .5:
		k[1] = 2 if out[1] > maxf(out[0], out[2]) + 1 else 4 if absf(out[0] - out[2]) < 1.5 else 1 if out[0] > out[2] else 3
	if gap < -5 and dice.randf() < .6:
		k[2] = 2
		k[3] = 2 if gap < -8 else 0
		k[0] = 2 if dice.randf() < .4 else 0
	elif gap > 5 and dice.randf() < .5:
		k[2] = 1 if dice.randf() < .5 else 0
		k[3] = 1 if dice.randf() < .4 else 0
	c.plan.calls = k
	c.plan.base = [Array(c.plan.calls), Array(c.plan.v)]
	# and what he asks of single men: now and then somebody follows the best man of a better team, a winger tracks back
	c.plan.jobs = {}
	c.plan.later = []
	if gap < -2 and other.plan.xi.size() == 11 and dice.randf() < .35:
		var star: Footballer = null
		for q in other.plan.xi:
			if q and q.pos >= 5 and (star == null or q.rating > star.rating):
				star = q
		for j in range(1, 11):
			if star and c.plan.places()[j][0] == 4 and c.plan.xi[j]:
				c.plan.give(c.plan.xi[j], Plan.MARK, star.id)
				break
	if gap < -5:
		for j in range(1, 11):
			if c.plan.places()[j][0] in [7, 8] and c.plan.xi[j] and dice.randf() < .5:
				c.plan.give(c.plan.xi[j], Plan.TRACK)


## writes a finished match down
func done(g: PackedInt32Array, m: Contest) -> void:
	g[3] = m.sides[0].goals
	g[4] = m.sides[1].goals
	var cup := g.size() > 5
	if cup:
		g[Cup.HOW] = m.how
		g[Cup.PH] = m.spots[0]
		g[Cup.PA] = m.spots[1]
	for k in 2:
		var c := m.sides[k].club
		if not cup:
			c.played(g[3 + k], g[4 - k])
		for p in c.men:                                                      # a ban is served by not playing
			if p.banned > 0 and not m.sides[k].marks.has(p):
				p.banned -= 1
	m.close(cup)


# ---------------------------------------------------------------- years
const LEARNS := [.13, .14, .16, .18, .21, .24, .27, .29, .31, .34, .38, .45, .5]  # from 15 to 27: how much of the way to his best he goes in a year
const FADES := [.0, .30, .65, 1.05, 1.5, 2.0, 2.6, 3.2, 3.9, 4.8]            # from 29 on: points lost in a year
const FADE_BY := [2.0, .7, .4, 1.1, .8, .9, .7, 1.0, 2.0]                    # which skills go first: pace and stamina


static func rise(a: float, gap: float) -> float:
	return gap * float(LEARNS[clampi(int(a) - 15, 0, 12)])


static func fall(a: float, keeper: bool) -> float:
	var x := a - (33.0 if keeper else 29.0)
	if x < 0:
		return 0.0
	var k := mini(int(x), FADES.size() - 2)
	return lerpf(FADES[k], FADES[k + 1], minf(1, x - k))


## time passes for one man of the computer's clubs. t in years
func grow(p: Footballer, t: float) -> void:
	if p.club == me and me >= 0 or p.club == Youth.HERE:
		return                                                               # his own men train: Career
	var a := p.years(day)
	var x := 0.0
	if p.top > p.rating + .05 and a < 31:
		var share := .5
		if p.club >= 0:
			share = clampf(float(p.apps) / maxi(6, clubs[p.club].row[0]), 0, 1)
		x = rise(a, p.top - p.rating) * (.72 + .45 * share) * t * float(Traits.LEARNS[Traits.man(p)[Traits.PROFESSIONAL] - 1])
	var f := fall(a, p.pos == 0) * t
	if x == 0 and f == 0:
		return
	for i in 9:
		p.s[i] = clampf(p.s[i] + x - f * FADE_BY[i], 8, 98)
	if a > 28:
		p.top = maxf(p.rating, p.top - 1.2 * t)
	p.settle()


var strangers := {}                                                          # men who are new at their club


## the end of a league's season
func finish(l: League) -> void:
	l.over = true
	var t := l.table(self)
	if t.is_empty() or t[0].row[0] == 0:
		return
	var y := Day.year(day)
	l.years.append([y, t[0].i])
	t[0].titles.append(y)
	news.append([day, "%s are champions of %s" % [t[0].name, l.name if l.land in ["England", "Spain", "Germany", "Italy", "France"] else l.land]])
	Cup.play_off(self, l)
	var n := t.size()
	for k in n:                                                              # money for the place, and a name
		t[k].cash += Market.budget(t[k], l) * .25 * (1.0 - k / float(n))


## a new year. spring: for the leagues that play from spring to autumn; otherwise for all the others and for Europe
func turn(spring: bool) -> void:
	var some := leagues.filter(func(l: League): return (l.start[0] < 7) == spring)
	for l: League in some:
		if not l.over:
			finish(l)
	var abroad := Cup.south(self) if spring else Cup.europe(self)                         # while the tables still stand
	# up and down
	for l: League in some:
		if l.down > 0:
			for k: League in some:
				if k.land == l.land and k.level == l.level + 1 and k.up > 0:
					var a := l.table(self).slice(-l.down)
					var b := Cup.promoted(self, k, l.down)
					for c: Club in a:
						c.league = k.i
						c.fans *= .92
					for c: Club in b:
						c.league = l.i
						c.fans *= 1.1
	for l: League in some:
		l.clubs = PackedInt32Array()
	for c in clubs:
		if some.has(leagues[c.league]):
			leagues[c.league].clubs.append(c.i)
	var y := Day.year(day)
	for l: League in some:
		for k: int in l.clubs:
			var c: Club = clubs[k]
			for p in c.men:
				if p.apps > 0:
					p.old.append([y, c.short, p.apps, p.goals, roundi(p.rating), p.record(l.name)])
					if p.old.size() > 8:
						p.old.pop_front()
				p.apps = 0
				p.goals = 0
				p.helps = 0
				p.cups = 0
				p.cup_goals = 0
				p.per = {}
				p.marks = 0
				p.played = 0
				p.yellows = 0
				p.banned = 0
			contracts(c)
			school(c)
			c.look(day)
			c.fame = lerpf(c.fame, c.level, .22)
			c.fans = clampf(c.fans * (1.0 + clampf(c.level - mean(l), -8, 8) * .004), 800, 140000)
			if c.i != me:
				c.cash = minf(c.cash * .6 + Market.budget(c, l) * dice.randf_range(.8, 1.2), Market.budget(c, l) * 3.0)
			c.clear_row()
	men = men.filter(func(p: Footballer): return p.club >= -1 or p.club == Youth.HERE)
	free = free.filter(func(p: Footballer): return p.club == -1)
	sort_places()
	for l: League in some:
		if l.level == 9:
			continue
		var first := Day.next(l.start[0], l.start[1], day)
		var last := Day.next(l.end[0], l.end[1], first)
		var n := l.clubs.size()
		l.make(first, last, 3 if n <= 12 else 1 if n >= 28 else 2, dice)
	Cup.season(self, spring, abroad)


## contracts that are over: the computer's clubs keep who is good enough; old men stop
func contracts(c: Club) -> void:
	var l := leagues[c.league]
	var out: Array[Footballer] = []
	for p in c.men:
		var a := p.years(day)
		var stop := a > 34 and dice.randf() < (a - 33.5) * .22 or a > 41
		if p.pos == 0:
			stop = a > 37 and dice.randf() < (a - 36.5) * .22 or a > 43
		if stop:
			out.append(p)
			p.club = -2                                                      # gone
			moved.erase(p)
			if c.i == me:
				contract_over.emit(p)
		elif p.until <= day:
			if c.i == me:
				out.append(p)
				p.club = -1
				free.append(p)
				contract_over.emit(p)
			elif p.rating > c.level - 9 or p.top > c.level and a < 24:
				p.until = Day.of(Day.year(day) + (dice.randi_range(2, 4) if a < 30 else dice.randi_range(1, 2)), 6, 30)
				p.wage = int(Market.tidy(maxf(Market.fair(p.rating, l.rich), p.wage * .8) * dice.randf_range(.95, 1.1)))
			else:
				out.append(p)
				p.club = -1
				free.append(p)
	for p in out:
		c.men.erase(p)
	for p: Footballer in free:                                               # nobody wanted him for a year, or he is too old
		if p.club == -1 and (p.years(day) > 34 or dice.randf() < .012):
			p.club = -2


## boys from the club's own school
func school(c: Club, quality := -1.0) -> void:
	var n := clampi(30 - c.men.size(), 2, 7) if c.i != me else 3
	for k in n:
		boy(c, quality)
	number(c)


func boy(c: Club, quality := -1.0) -> Footballer:
	var p := Footballer.new()
	ids -= 1
	p.id = ids
	p.nation = nation_of(c)
	p.name = invent(p.nation)
	p.born = day - int(dice.randf_range(16.0, 18.6) * 365.25)
	var have := PackedInt32Array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
	for m in c.men:
		have[m.pos] += 1
	var most := -INF
	for q in 10:
		var x := float(Market.NEED[q]) - have[q] + dice.randf() * 2.2
		if x > most:
			most = x
			p.pos = q
	p.cm = roundi(dice.randfn([190, 180, 188, 179, 183, 181, 178, 177, 177, 184][p.pos], 5))
	var q_ := quality if quality >= 0 else .5
	var best := clampf(62.0 + (c.fame - 62.0) * .80 + SCHOOL + (q_ - .5) * 5 + dice.randfn(0, 4.8) + (dice.randf() * 10 if dice.randf() < .10 else 0.0), 45, 95)
	p.top = best
	p.club = c.i
	p.shape(clampf(best - dice.randf_range(13, 22) - (2 if p.pos == 0 else 0), 38, 78))
	p.until = Day.of(Day.year(day) + 3, 6, 30)
	p.wage = int(Market.tidy(Market.fair(p.rating, leagues[c.league].rich) * .5))
	p.bonus = 0
	c.men.append(p)
	men.append(p)
	return p


## men without a club: there are always some on the market. They have invented names, because nobody knows who is free today
func fill_free(want := 140) -> void:
	var some := leagues.filter(func(l): return l.level < 9 and not l.clubs.is_empty())
	free = free.filter(func(p): return p.club == -1)
	var keepers := free.filter(func(p): return p.pos == 0).size()
	while free.size() < want:
		var l: League = some[dice.randi_range(0, some.size() - 1)]
		var c := clubs[l.clubs[dice.randi_range(0, l.clubs.size() - 1)]]
		var p := Footballer.new()
		ids -= 1
		p.id = ids
		p.nation = nation_of(c)
		p.name = invent(p.nation)
		var a := dice.randf_range(18.5, 36.5)
		p.born = day - int(a * 365.25)
		p.pos = [0, 1, 2, 2, 3, 4, 5, 5, 6, 7, 8, 9, 9][dice.randi_range(0, 12)]
		if keepers < 6 and want - free.size() <= 6 - keepers:                # a few keepers are always among them
			p.pos = 0
		keepers += int(p.pos == 0)
		p.cm = roundi(dice.randfn([190, 180, 188, 179, 183, 181, 178, 177, 177, 184][p.pos], 5))
		var now := clampf(c.fame - dice.randf_range(2, 11) + (3.0 if a > 31 else 0.0), 45, 74)
		p.top = clampf(now + maxf(0, 26 - a) * dice.randf_range(.3, 1.2), now, 80)
		p.club = -1
		p.shape(now)
		p.energy = dice.randf_range(74, 95)
		p.until = day
		p.wage = int(Market.tidy(Market.fair(p.rating, l.rich)))
		free.append(p)
		men.append(p)
	sort_places()


func nation_of(c: Club) -> int:
	var land := leagues[c.league].land
	var own := nations.find(land)
	if dice.randf() < .74 and names.has(own):
		return own
	for k in 6:
		var p := c.men[dice.randi_range(0, c.men.size() - 1)] if not c.men.is_empty() else null
		if p and names.has(p.nation):
			return p.nation
	return own if names.has(own) else names.keys()[0]


func invent(nation: int) -> String:
	var n: Array = names.get(nation, names.values()[0])
	return "%s %s" % [n[0][dice.randi_range(0, n[0].size() - 1)], n[1][dice.randi_range(0, n[1].size() - 1)]]


## a man changes clubs
func move(p: Footballer, to: Club, fee: float, wage: float, years: int, bonus := -1.0) -> void:
	var from: Club = clubs[p.club] if p.club >= 0 else null
	if fee > 0:                                                              # his own deals settle this themselves
		var part := Deal.settle(p, fee)
		if part and part[0] == me:
			shares.append([p, part[1]])
	if from:
		from.men.erase(p)
		from.cash += fee * .85
		from.due = 0
	else:
		free.erase(p)
	to.cash -= fee
	to.men.append(p)
	to.due = 0
	p.club = to.i
	p.num = 0
	p.wage = int(wage)
	p.bonus = int(bonus if bonus >= 0 else Market.tidy(wage * .06))
	p.until = Day.of(Day.year(day) + years + (0 if Day.parts(day)[1] < 7 else 0), 6, 30)
	if p.until - day < 150:
		p.until = Day.of(Day.year(day) + years + 1, 6, 30)
	p.sale = false
	p.mood = clampf(p.mood + 8, 40, 92)
	p.settled = .2
	strangers[p] = true
	moved[p] = true
	swaps.append([day, p, from.i if from else -1, to.i, fee])
	if swaps.size() > 100:
		swaps.pop_front()
	number(to)
	if fee >= 25e6:
		news.append([day, "%s goes from %s to %s for €%dm" % [p.name, from.short if from else "nowhere", to.short, roundi(fee / 1e6)]])


func release(p: Footballer) -> void:
	if p.club >= 0:
		clubs[p.club].men.erase(p)
		clubs[p.club].due = 0
	p.club = -1
	p.sale = false
	p.clause = 0.0
	p.owed = []
	free.append(p)
