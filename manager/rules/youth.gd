class_name Youth extends RefCounted
## The youth team: boys from 15 to 19 with a league of their own. He decides who gets most attention and who comes up. They carry club = HERE until then.
const HERE := -3
const ROOM := 18
const TALENTS := 3                                                           # so many get special attention
const WAYS := ["Everything", "Speed", "Shooting", "Passing", "Dribbling", "Defending", "Strength"]
const WAY_AT := [-1, 0, 1, 2, 3, 4, 5]
var men: Array[Footballer] = []
var talents := {}                                                            # man's id: which way
var rows := {}                                                               # the league: club: [played, won, drawn, lost, for, against, points]
var last := []                                                               # the last matches: [day, club, ours, theirs, [names of the scorers]]
var asked := false                                                           # the boys who get too old have been brought up


static func fresh_ones(c: Career) -> Youth:
	var y := Youth.new()
	for k in 13:
		y.boy(c, c.w.dice.randf_range(15.4, 18.6))
	y.table_new(c)
	var from := c.w.day - 7 * 26
	while from < c.w.day:                                                    # what has been played this season before he came
		if y.plays_on(from) and Day.next(7, 1, from) == Day.next(7, 1, c.w.day):
			y.round_(c, from, true)
		from += 1
	return y


func boy(c: Career, age: float) -> Footballer:
	var q: float = (c.house.school - 3) * .22 + .5
	var p := c.w.boy(c.club, clampf(q, 0, 2.2))
	c.club.men.erase(p)
	var most := -INF                                                         # the place where the youth team has least
	for k in 10:
		var x: float = [2.0, 1.4, 3.0, 1.4, 1.5, 2.4, 1.5, 1.5, 1.5, 2.2][k] - men.filter(func(q): return q.pos == k).size() + c.w.dice.randf()
		if x > most:
			most = x
			p.pos = k
	p.cm = roundi(c.w.dice.randfn([189, 178, 187, 178, 182, 180, 177, 176, 176, 183][p.pos], 5))
	p.club = HERE
	p.num = 0
	p.born = c.w.day - int(age * 365.25)
	p.shape(clampf(p.top - (30.0 - (age - 15.0) * 3.4) * c.w.dice.randf_range(.8, 1.15), 34, p.top))
	p.wage = 0
	p.energy = 95
	men.append(p)
	return p


# ---------------------------------------------------------------- their league
func table_new(c: Career) -> void:
	rows.clear()
	last.clear()
	var some := Array(c.league().clubs).filter(func(k): return k != c.club.i)
	some.sort_custom(func(a, b): return absf(c.w.clubs[a].fame - c.club.fame) < absf(c.w.clubs[b].fame - c.club.fame))
	for k: int in some.slice(0, 11) + [c.club.i]:
		rows[k] = [0, 0, 0, 0, 0, 0, 0]


static func plays_on(d: int) -> bool:
	var m := Day.parts(d)[1]
	return Day.week(d) == 5 and (m >= 9 or m <= 4)


## how good the boys of a club are: ours as they are, the others from the name of the club
func strength(c: Career, k: int) -> float:
	if k != c.club.i:
		return 41.0 + (c.w.clubs[k].fame - 62) * .74 + (hash([k, Day.year(c.w.day + 184)]) % 100) * .06
	var best := men.map(func(p): return p.rating)
	best.sort()
	best.reverse()
	best = best.slice(0, 11)
	return best.reduce(func(a, b): return a + b, 0.0) / maxi(1, best.size())


func round_(c: Career, day: int, quiet := false) -> void:
	var some := rows.keys()
	var d := c.w.dice
	for k in range(some.size() - 1, 0, -1):
		var j := d.randi_range(0, k)
		var x = some[k]
		some[k] = some[j]
		some[j] = x
	for k in range(0, some.size() - 1, 2):
		var gap := (strength(c, some[k]) - strength(c, some[k + 1])) * .055
		var a := World.poisson(clampf(1.55 * exp(gap), .15, 6), d)
		var b := World.poisson(clampf(1.35 * exp(-gap), .15, 6), d)
		for q: Array in [[some[k], a, b], [some[k + 1], b, a]]:
			var r: Array = rows[q[0]]
			r[0] += 1
			r[1 if q[1] > q[2] else 2 if q[1] == q[2] else 3] += 1
			r[4] += q[1]
			r[5] += q[2]
			r[6] += 3 if q[1] > q[2] else 1 if q[1] == q[2] else 0
		if c.club.i in [some[k], some[k + 1]]:
			var home: bool = some[k] == c.club.i
			_ours(c, day, some[k + 1] if home else some[k], a if home else b, b if home else a, quiet)


func _ours(c: Career, day: int, who: int, ours: int, theirs: int, _quiet: bool) -> void:
	var on := men.filter(func(p): return p.hurt <= c.w.day)
	on.sort_custom(func(a, b): return a.rating + (3 if talents.has(a.id) else 0) > b.rating + (3 if talents.has(b.id) else 0))
	on = on.slice(0, 11)
	for p: Footballer in on:
		p.apps += 1
		p.played += 1
		p.marks += clampf(6.4 + signi(ours - theirs) * .25 + c.w.dice.randfn(0, .4), 4, 9)
	var names := []
	for g in ours:
		var all := 0.0
		for p: Footballer in on:
			all += [0, .3, .4, .3, .5, 1, 2, 2.2, 2.2, 3.6][p.pos]
		var x: float = c.w.dice.randf() * all
		for p: Footballer in on:
			x -= [0, .3, .4, .3, .5, 1, 2, 2.2, 2.2, 3.6][p.pos]
			if x <= 0:
				p.goals += 1
				p.marks += .8
				names.append(p.last())
				break
	last.push_front([day, who, ours, theirs, names])
	if last.size() > 6:
		last.pop_back()


func table() -> Array:
	var t := rows.keys()
	t.sort_custom(func(a, b):
		var x: Array = rows[a]
		var y: Array = rows[b]
		return x[6] * 1000 + (x[4] - x[5]) * 10 + x[4] * .01 > y[6] * 1000 + (y[4] - y[5]) * 10 + y[4] * .01)
	return t


# ---------------------------------------------------------------- they grow
## what a boy gains in a year here
func gain(c: Career, p: Footballer) -> float:
	var x: float = World.rise(p.years(c.w.day), maxf(0, p.top - p.rating)) * (1.0 + .045 * (c.house.school - 2)) * (1.0 + Coaches.EACH * c.coaches.stars(4)) * float(Traits.LEARNS[Traits.man(p)[Traits.PROFESSIONAL] - 1])
	return x * (1.42 if talents.has(p.id) else 1.0)


func night(c: Career) -> void:
	for p in men:
		if p.hurt > c.w.day:
			continue
		var g := gain(c, p) / 365.25
		var way: int = WAY_AT[talents.get(p.id, 0)]
		for i in 9:
			p.s[i] = clampf(p.s[i] + g * (1.0 if way < 0 else 2.4 if way == i else .82), 8, 98)
		p.settle()
		p.top = maxf(p.top, p.rating)


## one man gets special attention, or no longer. "" = done
func watch(p: Footballer, way: int) -> String:
	if way < 0:
		talents.erase(p.id)
		return ""
	if not talents.has(p.id) and talents.size() >= TALENTS:
		return "Three boys get special attention already"
	talents[p.id] = way
	return ""


## he comes up into the first team. "" = done
func promote(c: Career, p: Footballer) -> String:
	if c.club.men.size() >= 36:
		return "Your squad is full"
	if p.years(c.w.day) < 16:
		return "He has to be 16 for a contract"
	_away(p)
	p.club = c.club.i
	p.until = Day.of(Day.year(c.w.day) + 3, 6, 30)
	p.wage = int(Market.tidy(Market.fair(p.rating, c.league().rich) * .5))
	p.bonus = 0
	p.mood = 84
	p.apps = 0
	p.goals = 0
	p.marks = 0
	p.played = 0
	c.club.men.append(p)
	c.w.number(c.club)
	c.boys[p.id] = true
	c.grown[p.id] = p.rating
	return ""


func let_go(p: Footballer) -> void:
	_away(p)
	p.club = -2


func _away(p: Footballer) -> void:
	men.erase(p)
	talents.erase(p.id)


# ---------------------------------------------------------------- the days
func morning(c: Career) -> void:
	var p := Day.parts(c.w.day)
	if plays_on(c.w.day - 1):
		round_(c, c.w.day - 1)
	if p[2] == 1 and not men.is_empty():
		var best := men.duplicate()
		best.sort_custom(func(a, b): return a.top - a.years(c.w.day) * .5 > b.top - b.years(c.w.day) * .5)
		var ready: Array = men.filter(func(q): return q.rating > c.club.level - 14 and q.years(c.w.day) >= 16.5)
		ready = ready.filter(func(q): return not c.told.has(-absi(q.id) - 10000000))
		if not ready.is_empty():
			ready.sort_custom(func(a, b): return a.rating > b.rating)
			c.told[-absi(ready[0].id) - 10000000] = 1
			c.say("youth", null, "%s is ready for more" % ready[0].last(), "He is %d and has a rating of %d in the youth team" % [ready[0].age(c.w.day), roundi(ready[0].rating)], c.w.day + 9)
	if p[1] == 6 and p[2] == 1:
		var old := too_old(c)
		if not old.is_empty():
			c.say("youth", null, "%d boys get too old for the youth team" % old.size() if old.size() > 1 else "%s gets too old for the youth team" % old[0].last(), "Give them a contract before July, or they leave", c.w.day + 29)


## who will be over 19 in July
func too_old(c: Career) -> Array:
	var d := Day.next(7, 1, c.w.day)
	return men.filter(func(p): return p.years(d) >= 19.0)


## the first of July: the old ones leave, new boys come, the league begins again
func summer(c: Career) -> void:
	for p: Footballer in men.duplicate():
		if p.years(c.w.day) >= 19.0:
			let_go(p)
		else:
			p.apps = 0
			p.goals = 0
			p.marks = 0
			p.played = 0
	var new := []
	for k in clampi(ROOM - men.size(), 3, 7):
		new.append(boy(c, c.w.dice.randf_range(15.3, 16.7)))
	table_new(c)
	new.sort_custom(func(a, b): return a.top > b.top)
	c.say("youth", null, "%d new boys in the youth team" % new.size(), "%s could reach %d" % [new[0].last(), roundi(new[0].top)], c.w.day + 14)


func pack(index: Dictionary) -> Dictionary:
	return {"men": men.map(func(p): return index.get(p, -1)), "talents": talents, "rows": rows, "last": last}


static func unpack(d: Dictionary, all: Array) -> Youth:
	var y := Youth.new()
	for k: int in d.men:
		if k >= 0:
			y.men.append(all[k])
	y.talents = d.talents
	y.rows = d.rows
	y.last = d.last
	return y
