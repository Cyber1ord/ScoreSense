class_name Loans extends RefCounted
## Men on loan: his own at other clubs, and others' men with him. All of them go home on the 30th of June.
const IN := 3
const OUT := 6
var some: Array[Dictionary] = []                                             # {man, from, to, until, pays: the part of the wage the club pays that has him, rating: when it began}


func of(p: Footballer) -> Dictionary:
	for q: Dictionary in some:
		if q.man == p:
			return q
	return {}


func out_(c: Career) -> Array:
	return some.filter(func(q): return q.from == c.club.i)


func in_(c: Career) -> Array:
	return some.filter(func(q): return q.to == c.club.i)


## the last day of a loan that begins today
static func end(c: Career) -> int:
	return Day.next(6, 30, c.w.day + 45)


## why he cannot go on loan now, or ""
func stays(c: Career, p: Footballer) -> String:
	if not of(p).is_empty():
		return "He is only here on loan"
	if World.window(c.w.day) == 0:
		return "The window is closed until %s" % Day.date(World.opens(c.w.day))
	if out_(c).size() >= OUT:
		return "%d men are away already" % OUT
	if p.years(c.w.day) > 31:
		return "He is too old for that"
	if p.until <= end(c) + 30:
		return "His contract ends too soon. Renew it first"
	if p.hurt > c.w.day + 20:
		return "He is hurt"
	if c.club.men.size() <= 17:
		return "You need every man"
	if p.pos == 0 and c.club.men.filter(func(q): return q.pos == 0).size() <= 2:
		return "You need two keepers"
	return ""


## clubs that would take him: [club, how much he would play 0 to 1, part of the wage they pay]
func wants(c: Career, p: Footballer) -> Array:
	var out := []
	var w := c.w
	for q in w.clubs:
		if q.i == c.club.i or q.league == c.club.league or w.leagues[q.league].level == 9 or q.men.size() >= 31 or absf(q.level - p.rating) > 6.5:
			continue
		var best := 0.0
		for m in q.men:
			if m.pos == p.pos:
				best = maxf(best, m.rating)
		if p.rating < best - 4:
			continue
		var near := 1.0 if w.leagues[q.league].land == c.league().land else 0.0
		out.append([q.i, clampf(.62 + (p.rating - best) * .09, .25, .95), snappedf(clampf(.55 + (p.rating - best) * .08, .3, 1), .1), near * 1.2 + (hash([p.id, q.i, w.day / 12]) % 100) * .03 + (p.rating - best) * .05])
	out.sort_custom(func(a, b): return a[3] > b[3])
	return out.slice(0, 4)


func send(c: Career, p: Footballer, offer: Array) -> void:
	c.extra = c.extra.filter(func(x): return x[0] != p)
	c.bids = c.bids.filter(func(b): return b.man != p)
	some.append({"man": p, "from": c.club.i, "to": offer[0], "until": end(c), "pays": offer[2], "rating": p.rating, "apps": p.apps, "goals": p.goals})
	p.sale = false
	_pass(c, p, c.club, c.w.clubs[offer[0]])
	c.club.plan.repair(c.club.men, c.w.day)


## would his club lend him to us? [yes?, words, what it costs at once]
func ask(c: Career, p: Footballer) -> Array:
	if p.club < 0 or p.club == c.club.i:
		return [false, "", 0.0]
	if World.window(c.w.day) == 0:
		return [false, "The window is closed until %s" % Day.date(World.opens(c.w.day)), 0.0]
	var q := c.w.clubs[p.club]
	var price := Market.tidy(Market.worth(p, c.w.day) * .07)
	if in_(c).size() >= IN:
		return [false, "You have %d men on loan already" % IN, price]
	if not of(p).is_empty() or c.w.moved.has(p):
		return [false, "He has only just moved", price]
	if c.club.men.size() >= 36:
		return [false, "Your squad is full", price]
	if q.plan.xi.has(p) and p.rating > q.level - 4:
		return [false, "%s need him themselves" % q.short, price]
	if p.years(c.w.day) > 31 or p.until <= end(c):
		return [false, "%s would only sell him" % q.short, price]
	if p.years(c.w.day) > 23 and p.rating > q.level - 1:
		return [false, "%s would only sell him" % q.short, price]
	if p.rating > c.club.level + 5 or c.club.fame < q.fame - 24:
		return [false, "%s wants a stronger team" % p.last(), price]
	if p.rating < c.club.level - 9:
		return [false, "He would not play at your club", price]
	return [true, "%s would lend him until %s" % [q.short, Day.date(end(c))], price]


func borrow(c: Career, p: Footballer) -> String:
	var a := ask(c, p)
	if not a[0]:
		return a[1]
	if c.club.cash < a[2]:
		return "You do not have the money"
	var q := c.w.clubs[p.club]
	c.book("Transfers", -a[2])
	q.cash += a[2]
	some.append({"man": p, "from": q.i, "to": c.club.i, "until": end(c), "pays": 1.0, "rating": p.rating, "apps": p.apps, "goals": p.goals})
	_pass(c, p, q, c.club)
	c.grown[p.id] = p.rating
	c.club.plan.repair(c.club.men, c.w.day)
	return ""


func _pass(c: Career, p: Footballer, from: Club, to: Club) -> void:
	from.men.erase(p)
	from.due = 0
	to.men.append(p)
	to.due = 0
	p.club = to.i
	p.num = 0
	c.w.moved[p] = true
	c.w.number(to)


func home(c: Career, q: Dictionary, word := true) -> void:
	some.erase(q)
	var p: Footballer = q.man
	if p.club != q.to:                                                       # he has stopped playing meanwhile
		return
	var mine: bool = q.from == c.club.i
	var there: int = p.apps - q.apps
	if there > 0 and mine:
		p.old.append([Day.year(c.w.day), c.w.clubs[q.to].short, there, p.goals - q.goals, roundi(p.rating)])
		p.apps = q.apps
		p.goals = q.goals
	_pass(c, p, c.w.clubs[q.to], c.w.clubs[q.from])
	if mine:
		c.grown[p.id] = p.rating
	if q.to == c.club.i:
		var all := p.apps
		p.apps -= q.apps
		c.hall.note(c, p)
		p.apps = all
		c.extra = c.extra.filter(func(x): return x[0] != p)
	c.club.plan.repair(c.club.men, c.w.day)
	if word:
		c.say("loan" if mine else "news", p if mine else null, "%s is back from %s" % [p.last(), c.w.clubs[q.to].short] if mine else "%s goes back to %s" % [p.last(), c.w.clubs[q.from].short],
			"%d matches there, rating %d now (%+d)" % [there, roundi(p.rating), roundi(p.rating) - roundi(q.rating)] if mine else "The loan is over", c.w.day + 12)


## what the wages of the week are changed by: we get a part for those who are away
func wages(c: Career) -> float:
	var x := 0.0
	for q: Dictionary in some:
		if q.from == c.club.i:
			x += q.man.wage * (1.0 - q.pays)
	return x


func morning(c: Career) -> void:
	for q: Dictionary in some.duplicate():
		c.w.moved[q.man] = true                                              # nobody buys or sells him meanwhile
		if q.until <= c.w.day:
			home(c, q)
	if Day.parts(c.w.day)[2] == 1:
		var away := out_(c)
		if not away.is_empty():
			away.sort_custom(func(a, b): return a.man.rating - a.rating > b.man.rating - b.rating)
			var p: Footballer = away[0].man
			c.say("loan", null, "%d of your men on loan" % away.size() if away.size() > 1 else "%s on loan at %s" % [p.last(), c.w.clubs[p.club].short],
				"%s: %d matches, rating %d (%+.1f)" % [p.last(), maxi(0, p.apps - away[0].apps), roundi(p.rating), p.rating - away[0].rating], c.w.day + 8)


func pack(index: Dictionary) -> Array:
	return some.map(func(q): return q.merged({"man": index.get(q.man, -1)}, true))


static func unpack(d: Array, all: Array) -> Loans:
	var l := Loans.new()
	for q: Dictionary in d:
		if q.man >= 0:
			q.man = all[q.man]
			l.some.append(q)
	return l
