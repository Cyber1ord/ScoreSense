class_name Deal
## The terms of a transfer beside the fee: {"pay": in how many years it is paid, 1 to 3, "share": what the old club gets of a resale, "clause": for how much
## he may always leave, 0 = none, "agent": what the man's agent gets, as a part of the fee}. A deal without terms is paid at once and has nothing else in it.
const PAYS := [1.0, .955, .915]                                              # what a fee is worth to the club that waits for it
const SHARE := .20                                                           # more of a resale nobody gives
const AGENT := .05                                                           # what an agent expects
const MOST := .10
const WAITS := .55                                                           # so much of a year's income may be owed to others


static func pay(t: Dictionary) -> int:
	return clampi(t.get("pay", 1), 1, 3)


## what an offer is worth to the club that sells
static func value(p: Footballer, fee: float, world: World, t := {}) -> float:
	var young := 1.0 + clampf((p.top - p.rating) * .05, 0, .6)
	return fee * float(PAYS[pay(t) - 1]) + minf(Market.worth(p, world.day), fee) * clampf(t.get("share", 0.0), 0, SHARE) * .50 * young


## and the other way round: the fee that is worth so much to them with these terms
static func fee_for(p: Footballer, worth_: float, world: World, t := {}) -> float:
	var x := worth_
	for k in 6:
		x += worth_ - value(p, x, world, t)
	return Market.tidy(x)


## what the terms do to the man himself: a door he can leave by, and an agent who speaks well of the club
static func pleases(p: Footballer, world: World, t := {}) -> float:
	var x := 0.0
	var c: float = t.get("clause", 0.0)
	if c > 0:
		x += clampf((3.2 - c / maxf(1, Market.worth(p, world.day))) * .14, 0, .28) * (1 + .2 * (Traits.man(p)[Traits.AMBITION] - 3))
	if t.has("agent"):
		x += clampf((float(t.agent) - AGENT) * 4.5, -.25, .25)
	return x


## without a fee the agent counts in wages
static func agent(p: Footballer, fee: float, wage: float, t := {}) -> float:
	return Market.tidy(maxf(fee, wage * 52) * clampf(t.agent, 0, MOST)) if t.get("agent", 0.0) > 0 else 0.0


## what is due today and what later: [now, then, [the days]]
static func parts(fee: float, day: int, t := {}) -> Array:
	var n := pay(t)
	if n == 1 or fee <= 0:
		return [fee, 0.0, []]
	var each := Market.tidy(fee / n)
	var y := Day.year(day)
	if Day.of(y, 7, 1) - day < 100:
		y += 1
	return [fee - each * (n - 1), each, range(n - 1).map(func(k): return Day.of(y + k, 7, 1))]


## for how much another club's man may leave whatever they say, 0 = there is nothing like that in his contract
static func clause(p: Footballer, world: World) -> float:
	if p.club < 0:
		return 0.0
	if p.club == world.me:
		return p.clause
	return Market.tidy(Market.worth(p, world.day) * (1.12 + hash([p.id, "door"]) % 50 * .01)) if hash([p.id, p.until, "clause"]) % 100 < 22 else 0.0


## he is sold: who had a share in it gets it. Gives [club, sum], or nothing
static func settle(p: Footballer, fee: float) -> Array:
	var o := p.owed
	p.owed = []
	p.clause = 0.0
	return [o[0], Market.tidy(fee * float(o[1]))] if o.size() == 2 and fee > 0 and o[1] > 0 else []
