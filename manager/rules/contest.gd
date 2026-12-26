class_name Contest extends RefCounted
## One match, minute by minute. The same model plays the quick results and tells the 3D match what happens.
enum {GOAL = 1, SAVE = 2, WIDE = 4, CORNER = 8, OFFSIDE = 16, CARD = 32, RED = 64, HURT = 128, SWAP = 256}
enum {OPEN, PENALTY, FREE}                                                    # "how" of a goal, a save or a miss
const HOME := 1.47                                                           # goals of two equal teams, at home and away
const AWAY := 1.20
const STEP := .046                                                           # one point more: so much more goals (as a power of e)
const SHOTS := 11.4
const TAKES := [.004, .11, .14, .11, .18, .44, .68, .80, .80, 1.08]          # who shoots, by position
const GIVES := [.02, .42, .10, .42, .42, .85, 1.10, 1.0, 1.0, .50]           # who gives the last pass
const RUNS := [.24, 1.06, .86, 1.06, 1.02, 1.10, 1.0, 1.08, 1.08, .95]       # how much a position costs


class Eleven:
	var club: Club
	var plan: Plan
	var on: Array[Footballer] = []                                           # eleven places; null = sent off or hurt without a change
	var bench: Array[Footballer] = []
	var energy := PackedFloat32Array()                                       # of the men on the pitch
	var was := {}                                                            # man: energy at kick-off
	var minutes := {}                                                        # man: minutes on the pitch
	var marks := {}                                                          # man: his mark
	var power := PackedFloat32Array([60, 60, 60, 60])
	var changes := 5
	var goals := 0
	var shots := 0
	var on_goal := 0
	var corners := 0
	var offsides := 0
	var fouls := 0
	var yellow := {}
	var red := 0
	var ball := 0.0                                                          # sum of the share of the ball
	var auto := true                                                         # the computer makes the changes
	var rate := 0.0                                                          # goals to expect in 90 minutes, as things are now
	var expect := 0.0                                                        # at kick-off
	var spirit := 0.0                                                        # what the manager's words have done: goals, as a power of e
	var legs := 1.0                                                          # and how much more they run


var sides: Array[Eleven] = []
var minute := 0
var today := 0
var dice: RandomNumberGenerator
var events: Array[Dictionary] = []                                           # {minute, kind, side, by, help, off, on}
var length := 90
var sky := "sun"                                                             # the weather, a word of Weather
var neutral := false
var ko := false                                                              # a cup match: somebody has to win today
var longer := true                                                           # half an hour more before the penalties
var lead := [0, 0]                                                           # goals of the first match, when there are two
var how := 0                                                                 # 0 in ninety minutes, 1 after extra time, 2 on penalties
var normal := 0                                                              # how long the ninety minutes were, once extra time has begun
var pens: Array[Dictionary] = []                                             # the shoot-out: {side, by, kind}
var spots := [0, 0]                                                          # and how many went in
var _order := [[], []]
var _first := 0
var added := 0
var wing := PackedFloat32Array([0, 0])
var old_v := PackedFloat32Array()
var stale := true


static func of(home: Club, away: Club, day: int, dice_: RandomNumberGenerator) -> Contest:
	var c := Contest.new()
	c.today = day
	c.dice = dice_
	for k: Club in [home, away]:
		var s := Eleven.new()
		s.club = k
		s.plan = k.plan
		s.on.assign(k.plan.xi)
		s.bench.assign(k.plan.bench)
		s.energy.resize(11)
		for i in 11:
			var p := s.on[i]
			if p:
				s.energy[i] = p.energy
				s.was[p] = p.energy
				s.minutes[p] = 0
				s.marks[p] = 6.0
		c.sides.append(s)
	c.length = 91 + dice_.randi_range(1, 5)
	c.weigh()
	c.sides[0].expect = c.sides[0].rate
	c.sides[1].expect = c.sides[1].rate
	return c


# ---------------------------------------------------------------- cups: extra time and penalties
## the rules of this cup match
func terms(c: Cup, g: PackedInt32Array) -> void:
	neutral = c.rounds[g[Cup.ROUND]].neutral
	ko = c.decides(g)
	longer = c.longer(g)
	if g[Cup.LEG] == 2:
		var f := c.first(g)
		lead = [f[Cup.GA], f[Cup.GH]]
	weigh()
	sides[0].expect = sides[0].rate
	sides[1].expect = sides[1].rate


## goals ahead for side i, both matches together
func ahead(i: int) -> int:
	return sides[i].goals + lead[i] - sides[1 - i].goals - lead[1 - i]


## the referee has whistled: what comes now? "" = it is over, "extra" = half an hour more, "pens" = penalties
func then() -> String:
	if not ko or minute < length or how == 2 or ahead(0) != 0:
		return ""
	return "extra" if longer and normal == 0 else "pens"


func begin_extra() -> void:
	normal = length
	length += 30 + dice.randi_range(1, 2)
	how = 1
	for s in sides:
		s.changes += 1                                                       # one more man may come on


func begin_pens() -> void:
	how = 2
	_first = dice.randi_range(0, 1)
	for i in 2:
		var men := sides[i].on.filter(func(p): return p != null)
		var one := sides[i].plan.taker(0, sides[i].on)
		men.sort_custom(func(a, b): return still(a, 0) + (50 if a == one else 0) - (60 if a.pos == 0 else 0) > still(b, 0) + (50 if b == one else 0) - (60 if b.pos == 0 else 0))
		_order[i] = men


## whose turn is it? -1 = it is decided
func turn() -> int:
	var n := [0, 0]
	for p in pens:
		n[p.side] += 1
	for i in 2:
		if n[i] <= 5 and n[1 - i] <= 5 and spots[i] > spots[1 - i] + 5 - n[1 - i]:
			return -1
	if n[0] == n[1] and n[0] >= 5 and spots[0] != spots[1]:
		return -1
	return _first if n[0] == n[1] else 0 if n[0] < n[1] else 1


## one penalty of the shoot-out
func kick() -> Dictionary:
	var i := turn()
	if i < 0:
		return {}
	var n := pens.filter(func(p): return p.side == i).size()
	var who: Footballer = _order[i][n % _order[i].size()]
	var keeper := sides[1 - i].on[0]
	var kind := GOAL
	if dice.randf() < clampf(from_the_spot(who, keeper) - .03, .45, .92):
		spots[i] += 1
		sides[i].marks[who] += .06
	else:
		kind = SAVE if dice.randf() < .66 and keeper else WIDE
		sides[i].marks[who] -= .22
		if kind == SAVE:
			sides[1 - i].marks[keeper] += .30
	var k := {"side": i, "by": who, "kind": kind}
	pens.append(k)
	return k


## the same for a match nobody looks at: how many go in on both sides
static func lots(p: float, q: float, d: RandomNumberGenerator) -> Array:
	var s := [0, 0]
	var n := [0, 0]
	while true:
		for i in 2:
			n[i] += 1
			if d.randf() < (p if i == 0 else q):
				s[i] += 1
			for k in 2:
				if n[k] <= 5 and n[1 - k] <= 5 and s[k] > s[1 - k] + 5 - n[1 - k]:
					return s
		if n[0] >= 5 and s[0] != s[1]:
			return s
	return s


## the minute as people say it: added time is still the ninetieth
func clock() -> int:
	return mini(minute, 90) if normal == 0 or minute <= normal else 90 + clampi(minute - normal, 1, 30)


## chances of home win, draw, away win and the goals to expect, before the match
static func odds(l: float, m: float) -> PackedFloat32Array:
	var h := 0.0
	var d := 0.0
	var p := PackedFloat32Array()
	var q := PackedFloat32Array()
	var x := exp(-l)
	var y := exp(-m)
	for k in 11:
		p.append(x)
		q.append(y)
		x *= l / (k + 1)
		y *= m / (k + 1)
	for i in 11:
		for j in 11:
			var w := p[i] * q[j]
			if i > j:
				h += w
			elif i == j:
				d += w
	return PackedFloat32Array([h, d, maxf(0, 1 - h - d)])


## works out again how strong both sides are now and what that means for the goals
func weigh() -> void:
	stale = false
	for s in sides:
		for i in 11:
			if s.on[i]:
				s.on[i].energy = s.energy[i]                                 # the men carry their energy of this minute
		s.power = s.plan.numbers(s.on)
	for i in 2:
		var me := sides[i]
		var it := sides[1 - i]
		var a := me.power
		var b := it.power
		var delta := .62 * (a[0] - (.72 * b[2] + .28 * b[3])) + .38 * (a[1] - b[1])
		var x := tactic(i)
		var base := (HOME if i == 0 else AWAY) if not neutral else (HOME + AWAY) * .5
		x += me.spirit - it.spirit * .6
		me.rate = clampf(base * exp(STEP * delta + x), .08, 7.5)


## what the sliders of both sides do to the goals of side i (as a power of e)
func tactic(i: int) -> float:
	var me := sides[i].plan
	var it := sides[1 - i].plan
	var x := .17 * me.t(0) + .15 * it.t(0)                                   # attack brings goals at both ends
	x += .05 * me.t(2) + .05 * it.t(2)                                       # so does a high tempo
	x += .085 * me.t(1) - .02 * it.t(1)                                      # pressing wins the ball; it costs energy
	x += .05 * it.t(1) * clampf((sides[i].power[1] - 74) / 12.0, -1, 1)      # good passers play through a press
	x += .03 * me.t(4) + it.t(4) * (.045 + speed(i) * .011)                  # a high line squeezes, and is open to quick forwards
	x += me.t(3) * wings(i) * .012                                           # wide play is worth it with good wings
	for p in sides[i].on:                                                    # special skills
		if p:
			x += (.014 if p.has(Footballer.THROUGH) else 0.0) + (.03 if sides[i].goals < sides[1 - i].goals and p.has(Footballer.LEADER) else 0.0)
	for p in sides[1 - i].on:
		if p and p.has(Footballer.WINNER):
			x -= .014
	return x + called(i)


## what his five calls do to the goals of side i. Each one pays only where he has the men for it, or where the others leave the door open
func called(i: int) -> float:
	var k := sides[i].plan.calls
	var it := sides[1 - i].plan
	var x := 0.0
	match sky:
		"rain": x += [.01, -.035, .035][k[0]] + (.02 if k[4] == 1 else 0.0)
		"snow": x += [-.03, -.07, .02][k[0]]
		"fog": x += [-.01, .015, -.05][k[0]]
	match k[0]:
		1: x += clampf((feet(i) - 73) * .006, -.06, .07) - .10 * maxf(0, it.t(1))    # short: good passers, but a press eats it
		2: x += clampf(air(i) * .010, -.08, .09) + .07 * maxf(0, it.t(1))    # long: men who win the ball in the air; it flies over a press
	match k[1]:
		1: x += clampf(flank(i, -1) * .010, -.09, .11) - .006
		2: x += clampf(centre(i) * .010, -.09, .11) - .006
		3: x += clampf(flank(i, 1) * .010, -.09, .11) - .006
		4: x += clampf((flank(i, 1) + flank(i, -1)) * .004, -.06, .07)
	match k[2]:
		1: x -= .05
		2: x += clampf(speed(i) * .009, -.07, .10) + .13 * maxf(0, it.t(0)) + .08 * maxf(0, it.t(4)) - .03
	if it.calls[2] == 1:                                                     # the others keep the ball: they see less of it
		x -= .085
	return x


## a side of the pitch: how much better my men there are than the two who defend it. side: 1 my right, -1 my left
func flank(i: int, side: int) -> float:
	var a := 0.0
	var n := 0.0
	var b := 0.0
	var m := 0.0
	for j in range(1, 11):
		var p := sides[i].on[j]
		var q := sides[1 - i].on[j]
		var s: Array = sides[i].plan.places()[j]
		var t: Array = sides[1 - i].plan.places()[j]
		if p and signf(s[2] - 50) == side and absf(s[2] - 50) > 25:
			var w := 1.0 if s[1] > 50 else .55
			a += (p.s[Footballer.PACE] * .35 + p.s[Footballer.DRIB] * .35 + p.s[Footballer.PASS] * .3) * p.fresh() * w
			n += w
		if q and signf(t[2] - 50) == -side and absf(t[2] - 50) > 25:
			var w := 1.0 if t[1] < 50 else .3
			b += (q.s[Footballer.DEF] * .6 + q.s[Footballer.PACE] * .4) * q.fresh() * w
			m += w
	return clampf((a / n if n else 60.0) - (b / m if m else 62.0) - 1.0, -12, 12)


## and through the middle: passes and dribbles against the centre backs and the man before them
func centre(i: int) -> float:
	var a := 0.0
	var n := 0
	var b := 0.0
	var m := 0
	for j in range(1, 11):
		var p := sides[i].on[j]
		var q := sides[1 - i].on[j]
		if p and sides[i].plan.places()[j][0] in [5, 6, 9]:
			a += (p.s[Footballer.PASS] * .4 + p.s[Footballer.DRIB] * .35 + p.s[Footballer.SHOOT] * .25) * p.fresh()
			n += 1
		if q and sides[1 - i].plan.places()[j][0] in [2, 4]:
			b += (q.s[Footballer.DEF] * .8 + q.s[Footballer.STR] * .2) * q.fresh()
			m += 1
	return clampf((a / n if n else 60.0) - (b / m if m else 64.0) + 3.5, -12, 12)


## how well the men in the middle and at the back pass
func feet(i: int) -> float:
	var a := 0.0
	var n := 0
	for j in range(1, 11):
		var p := sides[i].on[j]
		if p and sides[i].plan.places()[j][0] in [1, 2, 3, 4, 5, 6]:
			a += p.s[Footballer.PASS] * p.fresh()
			n += 1
	return a / maxi(1, n)


## how much better the forwards of i are in the air than the centre backs of the others
func air(i: int) -> float:
	var a := 0.0
	var n := 0
	var b := 0.0
	var k := 0
	for j in range(1, 11):
		var p := sides[i].on[j]
		var q := sides[1 - i].on[j]
		if p and sides[i].plan.places()[j][0] == 9:
			a += p.s[Footballer.HEAD] + (5 if p.has(Footballer.AIR) else 0)
			n += 1
		if q and sides[1 - i].plan.places()[j][0] == 2:
			b += q.s[Footballer.HEAD] + (5 if q.has(Footballer.AIR) else 0)
			k += 1
	return clampf(a / maxi(1, n) - b / maxi(1, k) + 3.0, -10, 10) if n else -8.0


## how well his midfielders and forwards shoot
func aim(i: int) -> float:
	var a := 0.0
	var n := 0
	for j in range(1, 11):
		var p := sides[i].on[j]
		if p and sides[i].plan.places()[j][0] >= 5:
			a += p.s[Footballer.SHOOT] * p.fresh()
			n += 1
	return a / maxi(1, n)


## how much quicker the forwards of i are than the defenders of the others
func speed(i: int) -> float:
	var a := 0.0
	var n := 0
	var b := 0.0
	var k := 0
	for j in range(1, 11):
		var p := sides[i].on[j]
		var q := sides[1 - i].on[j]
		if p and sides[i].plan.places()[j][0] >= 7:
			a += p.s[0] + (4 if p.has(Footballer.SPEED) else 0)
			n += 1
		if q and sides[1 - i].plan.places()[j][0] == 2:
			b += q.s[0]
			k += 1
	return clampf(a / maxi(1, n) - b / maxi(1, k) - 8.0, -14, 14)


## how much better the wings are than the middle
func wings(i: int) -> float:
	var a := 0.0
	var n := 0
	var b := 0.0
	var k := 0
	for j in range(1, 11):
		var p := sides[i].on[j]
		if p == null:
			continue
		var place: int = sides[i].plan.places()[j][0]
		if place in [1, 3, 7, 8]:
			a += p.at(place)
			n += 1
		elif place >= 4:
			b += p.at(place)
			k += 1
	return clampf(a / maxi(1, n) - b / maxi(1, k), -10, 10)


func share() -> float:
	var x := sides[0].power[1] - sides[1].power[1] + (1.5 if not neutral else 0.0)
	for i in 2:                                                              # short passes and patience keep the ball, long balls and counters lose it
		var k := sides[i].plan.calls
		x += ([0.0, 2.0, -3.2][k[0]] + [0.0, 3.4, -3.4][k[2]]) * (1 - 2 * i)
	x += 2.6 * (sides[0].plan.t(1) - sides[1].plan.t(1)) - 2.0 * (sides[0].plan.t(2) - sides[1].plan.t(2)) + 1.6 * (sides[0].plan.t(4) - sides[1].plan.t(4))
	return clampf(.5 + x * .0125, .24, .76)


func someone(s: Eleven, weights: Array, skill: int, not_him: Footballer = null) -> Footballer:
	var sum := 0.0
	var w := PackedFloat32Array()
	w.resize(11)
	var slots := s.plan.places()
	for i in 11:
		var p := s.on[i]
		if p and p != not_him:
			var k: float = weights[slots[i][0]]
			w[i] = k * exp((p.s[skill] - 70) * .032)
			sum += w[i]
	var x := dice.randf() * sum
	for i in 11:
		x -= w[i]
		if x <= 0 and w[i] > 0:
			return s.on[i]
	for p in s.on:
		if p:
			return p
	return null


func tell(kind: int, side: int, by: Footballer = null, help: Footballer = null) -> Dictionary:
	var e := {"minute": clock(), "kind": kind, "side": side, "by": by, "help": help, "n": events.size(), "how": OPEN}
	events.append(e)
	return e


## one minute. Gives what happened in it.
func play() -> Array[Dictionary]:
	var first := events.size()
	minute += 1
	if minute % 5 == 1 or stale:
		weigh()
	var h := share()
	sides[0].ball += h
	sides[1].ball += 1 - h
	for i in 2:
		var me := sides[i]
		var it := sides[1 - i]
		var x := me.rate / 1.335
		var chance := SHOTS * pow(x, .62) / 93.0
		if me.goals < it.goals and minute > 60:
			chance *= 1.08                                                   # behind: everybody forward
		var p := .095 * pow(x, .38)
		if me.plan.calls[4] == 1:                                            # more shots, from worse places: only worth it for men who can shoot
			chance *= 1.32
			p *= clampf(.76 + (aim(i) - sides[i].power[0]) * .008, .60, .88)
		elif me.plan.calls[4] == 2:                                          # fewer, from better places: only worth it for men who find the gap
			chance *= .80
			p *= clampf(1.22 + (feet(i) - sides[i].power[1]) * .008, 1.12, 1.34)
		if dice.randf() < chance:
			shot(i, p)
		if dice.randf() < 1.75 / 93.0 * (1 + .3 * it.plan.t(4)):
			me.offsides += 1
			tell(OFFSIDE, i, someone(me, TAKES, 0))
		if dice.randf() < 10.8 / 93.0 * (1 + .18 * me.plan.t(1)):
			foul(i)
		tire(i)
	for i in 2:
		if sides[i].auto:
			manage(i)
	return events.slice(first)


func shot(i: int, p: float) -> void:
	var me := sides[i]
	var it := sides[1 - i]
	me.shots += 1
	var who := someone(me, TAKES, 1)
	if who == null:
		return
	var r := dice.randf()
	var kind := .47 if r < .60 else 1.22 if r < .90 else 3.6                 # half chances, good ones, great ones: on average 1
	var keeper := it.on[0]
	var more := 1.0
	if kind > 1 and who.has(Footballer.FINISH):
		more = 1.10
	elif kind < 1 and who.has(Footballer.LONG):
		more = 1.18
	if keeper and keeper.has(Footballer.HANDS):
		more *= .95
	var q := clampf(p * kind * more * exp((who.at(9) * who.fresh() - me.power[0]) * .012), .01, .8)
	if dice.randf() < q:
		var help := someone(me, GIVES, 2, who) if dice.randf() < .74 else null
		me.on_goal += 1
		score(tell(GOAL, i, who, help))
	elif dice.randf() < .26 + .05 * kind:
		me.on_goal += 1
		if keeper:
			it.marks[keeper] += .10 + .10 * minf(kind, 2)
		tell(SAVE, i, who)
		if dice.randf() < .46:
			corner(i)
	else:
		tell(WIDE, i, who)
		if dice.randf() < .42:
			corner(i)
		me.marks[who] -= .03


func score(e: Dictionary) -> void:
	var i: int = e.side
	var me := sides[i]
	var it := sides[1 - i]
	me.goals += 1
	credit(e, e.by, e.help)
	for j in 11:
		var p := it.on[j]
		if p:
			it.marks[p] -= .28 if it.plan.places()[j][0] <= 3 else .08
		p = me.on[j]
		if p:
			me.marks[p] += .06


## the 3D match says who really scored
func credit(e: Dictionary, by: Footballer, help: Footballer) -> void:
	var m := sides[e.side].marks
	if e.has("paid"):
		for k: Array in e.paid:
			m[k[0]] -= k[1]
	e.by = by
	e.help = help
	e.paid = []
	for k: Array in [[by, .72 if e.how == PENALTY else 1.05], [help, .62]]:
		if k[0] and m.has(k[0]):
			m[k[0]] += k[1]
			e.paid.append(k)


## the 3D match shows another man with a card than the model had in mind: the picture is right
func card_for(e: Dictionary, by: Footballer) -> void:
	var me := sides[e.side]
	var had: Footballer = e.by
	if by == null or by == had or not me.marks.has(by):
		return
	if e.kind == CARD:
		if me.yellow.has(by) or not me.yellow.has(had):
			return
		me.yellow.erase(had)
		me.yellow[by] = minute
		me.marks[had] += .25
		me.marks[by] -= .25
		e.by = by
	elif e.kind == RED:
		var j := me.on.find(by)
		if j < 0 or e.place < 0 or me.on[e.place] != null:                   # he has been changed meanwhile, or the place is taken
			return
		me.on[e.place] = had
		me.on[j] = null
		if j < 11 and e.place < 11:
			me.energy[e.place] = had.energy
		me.marks[had] += 1.6
		me.marks[by] -= 1.6
		e.by = by
		e.place = j
		stale = true


func corner(i: int) -> void:
	sides[i].corners += 1
	tell(CORNER, i)


func foul(i: int) -> void:
	var me := sides[i]
	me.fouls += 1
	var x := sides[1 - i].rate / 1.335                                       # who attacks more is fouled more often near the goal
	var where := dice.randf()
	if where < .0125 * x:
		penalty(1 - i)
	elif where < (.0125 + .040) * x:
		free_kick(1 - i)
	if dice.randf() > .175:
		return
	var who := someone(me, [.12, 1, 1.05, 1, 1.35, 1, .7, .65, .65, .75], 5)
	if who == null:
		return
	if me.yellow.has(who) and dice.randf() < .42 or dice.randf() < .022:
		tell(RED, i, who).place = me.on.find(who)
		off(i, who)
	elif not me.yellow.has(who):
		me.yellow[who] = minute
		me.marks[who] -= .25
		tell(CARD, i, who)


## eleven metres. Three out of four go in; a good man scores more often, a good keeper holds more
static func from_the_spot(who: Footballer, keeper: Footballer) -> float:
	return clampf(.775 + (still(who, 0) - (keeper.at(0) if keeper else 40.0)) * .0048 - (.04 if keeper and keeper.has(Footballer.HANDS) else 0.0), .5, .93)


## what he can do with a dead ball now: tired legs count only half
static func still(who: Footballer, kind: int) -> float:
	return who.dead_ball(kind) * (1.0 + who.fresh()) * .5


func penalty(i: int) -> void:
	var me := sides[i]
	var it := sides[1 - i]
	var who := me.plan.taker(0, me.on)
	if who == null:
		return
	var keeper := it.on[0]
	me.shots += 1
	if dice.randf() < from_the_spot(who, keeper):
		me.on_goal += 1
		var e := tell(GOAL, i, who)
		e.how = PENALTY
		score(e)
		return
	me.marks[who] -= .55
	if dice.randf() < .68 and keeper:
		me.on_goal += 1
		it.marks[keeper] += .75
		tell(SAVE, i, who).how = PENALTY
	else:
		tell(WIDE, i, who).how = PENALTY


## from twenty to twenty-eight metres, over the wall
func free_kick(i: int) -> void:
	var me := sides[i]
	var it := sides[1 - i]
	var who := me.plan.taker(1, me.on)
	if who == null:
		return
	var keeper := it.on[0]
	me.shots += 1
	if dice.randf() < clampf(.076 * exp((still(who, 1) - (keeper.at(0) if keeper else 40.0)) * .032), .012, .24):
		me.on_goal += 1
		var e := tell(GOAL, i, who)
		e.how = FREE
		score(e)
	elif dice.randf() < .40 and keeper:
		me.on_goal += 1
		it.marks[keeper] += .14
		tell(SAVE, i, who).how = FREE
	else:
		tell(WIDE, i, who).how = FREE


func off(i: int, who: Footballer) -> void:
	var me := sides[i]
	me.red += 1
	me.marks[who] -= 1.6
	var j := me.on.find(who)
	if j >= 0:
		me.on[j] = null
	if j == 0:                                                               # the keeper is off: a field player goes, the second keeper comes
		var gk: Footballer = null
		for p in me.bench:
			if p.pos == 0:
				gk = p
		if gk and me.changes > 0:
			me.changes -= 1
			me.bench.erase(gk)
			enter(i, 0, gk)
			for k in [9, 10, 8, 7]:
				if me.on[k]:
					tell(SWAP, i, gk, me.on[k])
					me.on[k] = null
					break
	stale = true


func enter(i: int, j: int, p: Footballer) -> void:
	var me := sides[i]
	me.on[j] = p
	me.energy[j] = p.energy
	if not me.was.has(p):
		me.was[p] = p.energy
		me.minutes[p] = 0
		me.marks[p] = 6.0


## a change: the man from the bench goes to place j
func swap(i: int, j: int, p: Footballer) -> bool:
	var me := sides[i]
	if me.changes <= 0 or not me.bench.has(p):
		return false
	var out := me.on[j]
	if out == null:
		return false
	out.energy = me.energy[j]
	me.changes -= 1
	me.bench.erase(p)
	enter(i, j, p)
	var e := tell(SWAP, i, p, out)
	e.place = j
	stale = true
	return true


func tire(i: int) -> void:
	var me := sides[i]
	var burn: float = me.plan.burns() * me.legs / 93.0 * {"heat": 1.13, "snow": 1.07}.get(sky, 1.0)
	var slots := me.plan.places()
	for j in 11:
		var p := me.on[j]
		if p == null:
			continue
		me.minutes[p] += 1
		me.energy[j] = maxf(4, me.energy[j] - cost(p, today) * burn * float(RUNS[slots[j][0]]))
		if dice.randf() < .0001 * (1 + maxf(0, 70 - me.energy[j]) * .035) * (1 + .15 * me.plan.t(1)):
			hurt(i, j, p)


static func cost(p: Footballer, day: int) -> float:
	return (1.0 + (76 - p.s[8]) * .009) * (1.0 + maxf(0, p.years(day) - 29) * .014) * (.88 if p.has(Footballer.ENGINE) else 1.0)


func hurt(i: int, j: int, p: Footballer) -> void:
	var e := tell(HURT, i, p)
	e.place = j
	Harm.happens(p, today, dice)
	var me := sides[i]
	p.energy = me.energy[j]
	if me.auto:
		var q := reserve(me, j)
		if q and me.changes > 0:
			swap(i, j, q)
			return
	if not me.auto:
		me.energy[j] = minf(me.energy[j], 24)                                # the manager decides; until then he limps
		stale = true
		return
	me.on[j] = null
	stale = true


func reserve(me: Eleven, j: int) -> Footballer:
	var place: int = me.plan.places()[j][0]
	var best: Footballer = null
	var most := -INF
	for p in me.bench:
		if (p.pos == 0) != (place == 0):
			continue
		var w := p.at(place) * p.fresh()
		if w > most:
			most = w
			best = p
	return best


## the manager on the other bench: changes for tired men, more risk when behind, less when ahead
func manage(i: int) -> void:
	var me := sides[i]
	var it := sides[1 - i]
	if minute == 60 or minute == 75 or minute == 84:
		var d := me.goals - it.goals
		var was := me.plan.v[0]
		if d < 0:
			me.plan.v[0] = minf(.95, was + .16)
		elif d > 0 and minute >= 75:
			me.plan.v[0] = maxf(.2, was - .13)
		stale = true
	if me.changes > 0 and minute >= 58 and (minute - 58) % 8 == i * 3:
		var j := -1
		var least := 1e9
		for k in range(1, 11):
			var p := me.on[k]
			if p == null:
				continue
			var w := me.energy[k] + (p.rating - me.club.level) * .8 + (6 if me.yellow.has(p) else 10)
			if w < least:
				least = w
				j = k
		if j >= 0:
			var q := reserve(me, j)
			var place: int = me.plan.places()[j][0]
			if q and q.at(place) * q.fresh() > me.on[j].at(place) * Footballer.tired(me.energy[j]) - 3.5:
				swap(i, j, q)


## the numbers of a side as the sheet shows them: goals, shots, on goal, ball, corners, offsides, fouls, yellow, red
func numbers(i: int) -> Array:
	var s := sides[i]
	return [s.goals, s.shots, s.on_goal, roundi(100.0 * s.ball / maxf(1, minute)) if i == 0 else 100 - roundi(100.0 * sides[0].ball / maxf(1, minute)), s.corners, s.offsides, s.fouls, s.yellow.size(), s.red]


func over() -> bool:
	return minute >= length


func finish() -> void:
	while not over():
		play()
	if then() == "extra":
		begin_extra()
		while not over():
			play()
	if then() == "pens":
		begin_pens()
	if how == 2:
		while turn() >= 0:
			kick()


## who has won: 0, 1, or -1 for a draw
func winner() -> int:
	var d := ahead(0) if ko else sides[0].goals - sides[1].goals
	if how == 2:
		d = spots[0] - spots[1]
	return 0 if d > 0 else 1 if d < 0 else -1


## after the last whistle: energy, matches, goals, cards and marks go to the men. cup: they do not count for the league
func close(cup := false) -> void:
	for i in 2:
		var me := sides[i]
		var it := sides[1 - i]
		for j in 11:
			if me.on[j]:
				me.on[j].energy = me.energy[j]
		var win := me.goals - it.goals
		for p: Footballer in me.marks:
			var place := p.pos
			var m: float = me.marks[p]
			var share_: float = me.minutes[p] / 90.0
			m += clampf(win, -2, 2) * .22 * share_ + dice.randfn(0, .38) + (p.rating - me.club.level) * .025
			if it.goals == 0 and place <= 3 and me.minutes[p] >= 60:
				m += .55 if place else .7
			me.marks[p] = clampf(m, 3.0, 10.0)
			if cup:
				p.cups += 1
			else:
				p.apps += 1
				p.played += 1
				p.marks += me.marks[p]
			p.form = clampf(p.form * .72 + (me.marks[p] - 6.45) * .45 * minf(1, share_ * 1.4), -1.6, 1.6)
			p.banned = maxi(0, p.banned)
		if not cup:
			for p: Footballer in me.yellow:
				p.yellows += 1
				if p.yellows % 5 == 0:
					p.banned = 1
	for e in events:
		if e.kind == GOAL:
			if e.by and cup:
				e.by.cup_goals += 1
			elif e.by:
				e.by.goals += 1
			if e.help and not cup:
				e.help.helps += 1
		elif e.kind == RED:
			e.by.banned = 1 if sides[e.side].yellow.has(e.by) else dice.randi_range(2, 3)


func best() -> Array:
	var out: Array = [null, 0.0, 0]
	for i in 2:
		for p: Footballer in sides[i].marks:
			if sides[i].marks[p] > out[1]:
				out = [p, sides[i].marks[p], i]
	return out
