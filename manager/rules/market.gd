class_name Market
## What a player is worth, what he earns, and who buys whom.


static func worth(p: Footballer, today: int) -> float:
	var a := p.age(today) - (3 if p.pos == 0 else 0)
	var k := 1.0
	if a <= 21:
		k = 1.2 + clampf((p.top - p.rating) * .07, 0, .9)
	elif a <= 24:
		k = 1.15 + clampf((p.top - p.rating) * .04, 0, .4)
	else:
		k = [1.08, 1.08, 1.05, .98, .86, .70, .55, .42, .31, .22, .13][mini(a - 25, 10)]
	var left := (p.until - today) / 365.25
	k *= .45 if left < .5 else .62 if left < 1 else .85 if left < 2 else 1.0
	return Market.tidy(500000.0 * exp((p.rating - 60) * .18) * k)


## a price as people say it: three figures at most
static func tidy(x: float) -> float:
	if x < 1000:
		return roundf(x / 10) * 10
	var s := 1.0
	while x / s >= 100:
		s *= 10
	var y := x / s                                                           # 10 to 99.9
	return roundf(y * (2 if y < 50 else 1)) / (2 if y < 50 else 1) * s


## a fair wage a week in a league
static func fair(rating: float, rich: float) -> float:
	return 60000.0 * exp((rating - 75) * .092) * pow(rich, .75)


## what his club asks for him
static func ask(p: Footballer, world: World) -> float:
	var c := world.clubs[p.club]
	var k := 1.0
	if p.sale:
		k = .82
	elif c.plan.xi.has(p):
		k = 1.22 + clampf((p.rating - c.level) * .03, 0, .3)
	elif p.rating < c.level - 7 and p.top < c.level:
		k = .85
	if p.age(world.day) <= 21 and p.top > c.level:
		k *= 1.12
	return Market.tidy(Market.worth(p, world.day) * k)


## how sure his club is to say yes to a fee: 0 to 1
static func club_says(p: Footballer, fee: float, world: World, t := {}) -> float:
	var door := Deal.clause(p, world)
	if door > 0 and fee >= door and Deal.pay(t) == 1:
		return 1.0
	var x := Deal.value(p, fee, world, t) / maxf(1, Market.ask(p, world))
	return clampf(1.0 / (1.0 + exp(-(x - .97) * 26)), 0, 1)


## the wage he has in mind for this club
static func wish(p: Footballer, c: Club, world: World) -> float:
	var there := Market.fair(p.rating, world.leagues[c.league].rich)
	var now := float(p.wage) if p.club != c.i else p.wage * .98
	var a := p.age(world.day)
	var hope := maxf(there, now * (1.06 if a < 31 else .95))
	if p.club == c.i:
		hope = maxf(there * (.95 if a < 31 else .85), now)
	return Market.tidy(hope)


## does he want to come? About -2 (never) to 2 (at once)
static func he_says(p: Footballer, c: Club, wage: float, years: int, bonus: float, world: World, t := {}) -> float:
	var want := Market.wish(p, c, world)
	var x := 3.2 * log(maxf(1, wage + bonus * .45) / maxf(1, want))
	var who := Traits.man(p)
	x += .10 * (c.fame - (world.clubs[p.club].fame if p.club >= 0 else c.fame - 4)) * (1 + .18 * (who[Traits.AMBITION] - 3))
	x += (.16 if p.club == c.i else -.12 if p.club >= 0 else 0.0) * (who[Traits.LOYALTY] - 3)   # stays with his club, or does not
	if p.club == c.i:                                                        # too good for this club: who wants more says so
		x -= .09 * (who[Traits.AMBITION] - 3) * clampf((p.rating - c.level) / 3.0, 0, 2)
	x -= .16 * maxf(0, p.rating - c.level - 4)                               # too good for this team
	x += .25 if p.rating >= c.level - 3 else -.3                             # will he play?
	var a := p.age(world.day)
	x += (.12 * (years - 3) if a >= 28 else -.05 * absf(years - 4)) - (.5 if a + years > 38 else 0.0)
	if p.club == c.i:
		x += (p.mood - 60) * .018 + .35
	return clampf(x + .35 + Deal.pleases(p, world, t), -2, 2)


## what a club can spend in a year
static func budget(c: Club, l: League) -> float:
	return 40e6 * pow(l.rich, 1.1) * exp((c.level - 80) / 9.0)


## the computer's clubs do business: a few clubs every day while the window is open
static func deals(world: World, share: float) -> void:
	var n := maxi(1, roundi(world.clubs.size() * share))
	for k in n:
		var c := world.clubs[world.dice.randi_range(0, world.clubs.size() - 1)]
		if c.i != world.me:
			Market.shop(c, world)


## how many men a club wants for each position
const NEED := [3, 2, 4, 2, 2, 4, 2, 2, 2, 4]


## one club looks for one man
static func shop(c: Club, world: World) -> void:
	var l := world.leagues[c.league]
	if c.men.size() >= 32:
		Market.let_go(c, world)
	# where does it hurt most: the best man of each position beside the club's level, and how many there are
	var where := -1
	var worst := -INF
	for p in 10:
		var best := 0.0
		var n := 0
		for m in c.men:
			if m.pos == p or m.also.has(p):
				n += 1
				best = maxf(best, m.at(p))
		var x := c.fame - best + 3.0 * maxi(0, NEED[p] - 1 - n) + world.dice.randf() * 5.0
		if x > worst:
			worst = x
			where = p
	if worst < 2.0 and c.men.size() > 24:
		return
	var pick: Footballer = null
	var good := -INF
	var top := c.fame + 5.0
	var pool: Array = world.by_place[where]
	for k in 46:
		var p: Footballer = pool[world.dice.randi_range(0, pool.size() - 1)]
		if p.club == c.i or p.club == world.me or p.club < -1 or p.rating > top or p.rating < c.fame - 9 or p.hurt > world.day + 30:
			continue
		var a := p.years(world.day)
		if a > 33 or world.moved.has(p):
			continue
		if p.club >= 0:
			var from := world.clubs[p.club]
			if from.men.size() <= 21 or from.fame > c.fame + 3 and from.plan.xi.has(p):
				continue
		var fee := Market.ask(p, world) if p.club >= 0 else 0.0
		if fee > c.cash:
			continue
		var x := p.rating + maxf(0, p.top - p.rating) * .35 - maxf(0, a - 28) * .7 - 9.0 * fee / maxf(1, c.cash) - (4.0 if p.club >= 0 and world.leagues[world.clubs[p.club].league].rich > l.rich * 2.2 and p.rating > c.fame else 0.0)
		if x > good:
			good = x
			pick = p
	if pick == null or good < c.fame - 7:
		return
	if Market.he_says(pick, c, Market.wish(pick, c, world), 4, 0, world) < -.6:
		return
	world.move(pick, c, Market.ask(pick, world) if pick.club >= 0 else 0.0, Market.wish(pick, c, world), world.dice.randi_range(2, 5) if pick.years(world.day) < 30 else world.dice.randi_range(1, 2))


## too many men: the least useful one goes
static func let_go(c: Club, world: World) -> void:
	var worst: Footballer = null
	var least := INF
	for p in c.men:
		if p.pos == 0 and c.men.filter(func(q: Footballer): return q.pos == 0).size() <= 2:
			continue
		var x := p.rating + maxf(0, p.top - p.rating) * .6
		if x < least and not c.plan.xi.has(p) and not world.moved.has(p):
			least = x
			worst = p
	if worst:
		world.release(worst)
