class_name Contest extends RefCounted
## One match, minute by minute. The same model plays the quick results and tells the 3D match what happens.
enum {GOAL = 1, SAVE = 2, WIDE = 4, CORNER = 8, OFFSIDE = 16, CARD = 32, RED = 64, HURT = 128, SWAP = 256}
enum {OPEN, PENALTY, FREE}                                                    # "how" of a goal, a save or a miss
const HOME := 1.47                                                           # goals of two equal teams, at home and away
const AWAY := 1.20
const STEP := .046                                                           # one point more: so much more goals (as a power of e)
const SHOTS := 11.4
const HALTS := 3                                                             # stops for changes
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
	var coach := {}                                                          # the assistant coach: {on, at: [three minutes], many: [how many each time], who: 0 tired, 1 weak, 2 both}
	var coached := [false, false, false]                                     # which of the three times are over
	var minutes := {}                                                        # man: minutes on the pitch
	var marks := {}                                                          # man: his mark
	var power := PackedFloat32Array([60, 60, 60, 60])
	var changes := 5
	var halts := 0                                                           # how often the match was stopped for his changes: three times are allowed, half time does not count
	var halted := -9                                                         # the minute of the last one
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
	var sparks := {}                                                         # man: [[points of rating, until which minute], …], from what he has done in this match
	var burn := PackedFloat32Array()                                         # what a minute costs each of the eleven, beside the plan of the team
	var space := {}                                                          # man: how much room he has with somebody at his heels, 1 = nobody
	var alert: Array = []                                                    # [place, skill] of those who win balls or live from keeping it
	var came := {}                                                           # man: the minute he came on
	var before: Array = []                                                   # his formation at kick-off, if he has changed it during the match
	var turns := 0
	var hand := false                                                        # his planned changes are made by the 3D match, when the picture gets there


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
var _was := [0, 0]                                                           # by how many goals each side was behind a minute ago
var _first := 0
var added := 0
var wing := PackedFloat32Array([0, 0])
var old_v := PackedFloat32Array()
var stale := true
var hot := 1.0                                                               # rivals: harder tackles on both sides
var resting := false                                                         # half time, and the break before extra time
var event_ := ""                                                             # the competition's name
var cup := false
var live := false                                                            # somebody watches: goals, shots and corners come from the pitch, nobody knows them before
var brain := -1                                                              # the side whose manager thinks during the match, -1 = nobody
var wit := 0.0                                                               # and how good he is at it: 0 to 1
var when: Array = []                                                         # the minutes in which he does
var minds: Array[Dictionary] = []                                            # what he has changed: {minute, side, words}
var woke: Array[Dictionary] = []                                             # what the special skills have done: {minute, side, man, skill, energy, goal}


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
	cup = true
	event_ = c.name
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
		s.changes += 1                                                       # one more man may come on, and one more stop
		s.halts -= 1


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
				s.on[i].lift = 0.0
	for i in 2:
		for p in sides[i].on:
			if p:
				p.lift = lift(i, p)
	for s in sides:
		s.power = s.plan.numbers(s.on)
	for i in 2:
		_look(i)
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
	var x := .14 * me.t(0) + .13 * it.t(0)                                   # attack brings goals at both ends
	x += .05 * me.t(2) + .05 * it.t(2)                                       # so does a high tempo
	x += .05 * me.t(1) - .02 * it.t(1)                                       # pressing wins the ball; it costs energy
	x += .05 * it.t(1) * clampf((sides[i].power[1] - 74) / 12.0, -1, 1)      # good passers play through a press
	x += .03 * me.t(4) + it.t(4) * (.045 + speed(i) * .011)                  # a high line squeezes, and is open to quick forwards
	x += me.t(3) * wings(i) * .012                                           # wide play is worth it with good wings
	for p in sides[i].on:                                                    # special skills
		if p:
			x += .014 * p.force(Footballer.THROUGH) + (.03 * p.force(Footballer.LEADER) if sides[i].goals < sides[1 - i].goals else 0.0)
	for p in sides[1 - i].on:
		if p and p.has(Footballer.WINNER):
			x -= .014 * p.force(Footballer.WINNER)
	var chief := sides[i].plan.taker(5, sides[i].on)                         # a good captain holds them together
	if chief:
		x += clampf((chief.dead_ball(5) - 62) * .0016, -.02, .04) * (1.6 if sides[i].goals < sides[1 - i].goals else 1.0)
	x += me.extra(0) + it.extra(2)
	return x + called(i) + BRAIN * tanh(clash(i) / BRAIN) + ordered(i)


## what his five calls do with the men he has
func called(i: int) -> float:
	var k := sides[i].plan.calls
	var x := 0.0
	match sky:
		"rain": x += [.01, -.035, .035][k[0]] + (.02 if k[4] == 1 else 0.0)
	match k[0]:
		1: x += clampf((feet(i) - 73) * .006, -.06, .07)                     # short: for good passers
		2: x += clampf(air(i) * .010, -.08, .09)                             # long: for men who win the ball in the air
	match k[1]:
		1: x += clampf(flank(i, -1) * .010, -.09, .11) - .006
		2: x += clampf(centre(i) * .010, -.09, .11) - .006
		3: x += clampf(flank(i, 1) * .010, -.09, .11) - .006
		4: x += clampf((flank(i, 1) + flank(i, -1)) * .004, -.06, .07)
	if k[2] == 2:
		x += clampf(speed(i) * .009, -.07, .10) - .03
	match k[Plan.RANGE]:
		1: x += clampf((feet(i) - 73) * .004, -.04, .045)                    # close together: for good passers
		2: x += clampf((feet(i) - 73) * -.002, -.02, .02) + clampf(speed(i) * .003, -.02, .02)   # far apart: for runners
	if k[Plan.FREEDOM] == 1:                                                 # they leave their places: good when they know the formation and can play
		x += clampf((feet(i) - 72) * .004, -.03, .04) - .07 * (1.0 - clampf(sides[i].plan.known.get(sides[i].plan.shape, 0.0), 0, 100) * .01)
	if k[Plan.CORNERS] == 1:                                                 # for small men with good feet; who is strong in the air gives something away
		x += clampf((feet(i) - 73) * .002 - air(i) * .004, -.035, .035)
	return x


const BRAIN := .38                                                           # more than this (as a power of e) the better plan is never worth


## plan against plan: which way of playing beats which. This decides more than two or three points of rating. Nothing is best against everybody.
## say: a list that gets every reason as [how much, in words], from the side of i
func clash(i: int, say = null) -> float:
	var me := sides[i].plan
	var it := sides[1 - i].plan
	var k := me.calls
	var j := it.calls
	var press := maxf(0, it.t(1))
	var wait_ := maxf(0, -it.t(1))
	var high := maxf(0, it.t(4))
	var deep := maxf(0, -it.t(4))
	var open_ := maxf(0, it.t(0))
	var shut := maxf(0, -it.t(0))
	var broad := maxf(0, it.t(3))
	var tight := maxf(0, -it.t(3))
	var wide_ := maxf(0, me.t(3)) + (.35 if k[1] in [1, 3, 4] else 0.0)
	var mid := maxf(0, -me.t(3)) + (.45 if k[1] == 2 else 0.0)
	var x := 0.0
	var a := 0.0
	match k[0]:
		1:
			a = .13 * wait_ - .34 * press
			if say != null: say.append([a, "Short passes die in their press" if a < 0 else "They wait, so your short passes find the gaps"])
		2:
			a = .36 * press + .12 * high - .26 * deep
			if say != null: say.append([a, "Long balls fly over their press" if a > 0 else "They stand deep and head your long balls away"])
		_:
			a = -.10 * press
			if say != null: say.append([a, "Their press takes balls off you"])
	x += a
	a = .34 * wide_ * tight - .20 * wide_ * broad
	x += a
	if say != null: say.append([a, "They are narrow and you come down the wings" if a > 0 else "They are wide too and close your wings"])
	a = .34 * mid * broad - .26 * mid * tight
	x += a
	if say != null: say.append([a, "They are stretched and you go through the middle" if a > 0 else "The middle is full and you run into it"])
	if k[2] == 2:
		a = .34 * open_ + .26 * high - .26 * deep - .20 * shut - .05
		if say != null: say.append([a, "They come forward and your counters hurt them" if a > 0 else "They stay back, there is nothing to counter"])
		x += a
	elif k[2] == 1:
		a = .10 * wait_ - .15 * press
		if say != null: say.append([a, "They let you keep the ball" if a > 0 else "Keeping the ball under their press costs you"])
		x += a - .04
	if k[4] == 2:
		a = .13 * deep - .08 * high
		if say != null: say.append([a, "Patience opens their deep line" if a > 0 else "With so much room, shoot sooner"])
		x += a
	elif k[4] == 1:
		a = .10 * shut + .07 * deep - .08 * open_
		if say != null: say.append([a, "Shots from far away surprise a team that sits back" if a > 0 else "Bad shots give the ball away"])
		x += a
	# the tactical options of the others
	if j[Plan.WIN] == 1:
		a = .20 * wide_ - .22 * mid - .012
		x += a
		if say != null: say.append([a, "They close the middle and you go round it" if a > 0 else "They close the middle, just where you want to go"])
	elif j[Plan.WIN] == 2:
		a = .24 * mid - .20 * wide_ - .008
		x += a
		if say != null: say.append([a, "They wait on the wings and you go through the middle" if a > 0 else "They wait on the wings, just where you want to go"])
	if j[Plan.TIGHT] == 1:
		a = .20 * wide_ - .16 * mid + (.05 if k[0] == 2 else 0.0)
		x += a
		if say != null: say.append([a, "They stand tight and your wings are free" if a > 0 else "They stand tight and you find no gap in the middle"])
	elif j[Plan.TIGHT] == 2:
		a = .18 * mid - .14 * wide_ + (.04 if k[0] == 1 else 0.0)
		x += a
		if say != null: say.append([a, "Their lines are far apart and you play between them" if a > 0 else "They are spread out and close your wings"])
	if j[Plan.TRAP] == 1:
		a = clampf(speed(i) * .011, -.09, .11) - .035 + .16 * deep - .05 * high + (.05 if k[2] == 2 else 0.0)
		x += a
		if say != null: say.append([a, "Your quick men run through their offside trap" if a > 0 else "Their offside trap catches your forwards"])
	if j[Plan.FORWARDS] == 2 and k[2] == 2:
		a = .10
		x += a
		if say != null: say.append([a, "They send many men forward and you counter into the gaps"])
	if j[Plan.BACKS] == 2 and k[2] == 2:
		a = -.06
		x += a
		if say != null: say.append([a, "Too many men behind the ball for a counter"])
	if k[Plan.RANGE] == 1 or k[Plan.RANGE] == 2:                             # a short way to the next man dies in a press, a long one flies over it
		a = (.12 * wait_ - .15 * press) if k[Plan.RANGE] == 1 else (.13 * press - .10 * deep)
		x += a
		if say != null: say.append([a, ("Your men come close and play round them" if a > 0 else "Your men come close, and their press has them all at once") if k[Plan.RANGE] == 1 else ("Your men stand far apart and their press runs into nothing" if a > 0 else "Your men stand far apart and never get through their deep line")])
	# a plan that does not hold together: hunting in front and standing deep behind leaves a hole between
	var mine_ := maxf(0, me.t(1)) * maxf(0, -me.t(4))
	var theirs := press * deep
	if theirs > .02:
		a = .55 * theirs
		x += a
		if say != null: say.append([a, "They hunt in front and stand deep behind: you play in the hole between"])
	x -= .20 * mine_ + .30 * maxf(0, me.t(4)) * maxf(0, -me.t(1))            # or a high line and nobody who puts pressure on the ball
	# what the way of the others does to my goals: their ball is my wait
	if j[2] == 1:
		x -= .10 * (1.0 - maxf(0, me.t(1)))
	if deep > 0 and k[0] != 2 and k[4] != 2 and wide_ < .3:                  # nobody finds a way through a wall
		a = -.20 * deep
		x += a
		if say != null: say.append([a, "You find no way through their deep line"])
	return x


## the reasons for and against his plan, the strongest first: [how much, words]. Above 0 is good for side i
func reasons(i: int) -> Array:
	var good := []
	var bad := []
	clash(i, good)
	clash(1 - i, bad)
	for q: Array in bad:                                                     # the same, seen from the other bench
		q[0] = -q[0]
		q[1] = SEEN.get(q[1], q[1])
	good.append_array(bad)
	good = good.filter(func(q): return absf(q[0]) >= .03)
	good.sort_custom(func(a, b): return absf(a[0]) > absf(b[0]))
	return good


## three things that explain the result: [good or bad for him, words]
func why(i: int) -> Array:
	var me := sides[i]
	var it := sides[1 - i]
	var d := me.goals - it.goals
	var out := []
	for q: Array in reasons(i):
		out.append([q[0], q[1] + "."])
	var team := Plan.together(me.on.filter(func(p): return p != null))
	if team < .86:
		out.append([-(1 - team) * 5.0 * STEP * 1.6, "Your new men and the others do not know each other yet: teamwork %d%%." % roundi(team * 100)])
	var legs_ := [0.0, 0.0]
	for k in 2:
		var n := 0
		for j in range(1, 11):
			if sides[k].on[j]:
				legs_[k] += sides[k].energy[j]
				n += 1
		legs_[k] /= maxi(1, n)
	if absf(legs_[i] - legs_[1 - i]) > 6:
		out.append([(legs_[i] - legs_[1 - i]) * .010, "Fresher legs at the end: %d%% against %d%%." % [roundi(legs_[i]), roundi(legs_[1 - i])] if legs_[i] > legs_[1 - i] else "Tired legs at the end: %d%% against %d%%." % [roundi(legs_[i]), roundi(legs_[1 - i])]])
	var sad := me.marks.keys().filter(func(p): return p.mood < 48)
	if sad.size():
		out.append([-.05 * sad.size(), "%s played with no joy." % (sad[0].last() if sad.size() == 1 else "%s and %d others" % [sad[0].last(), sad.size() - 1])])
	if absf(me.power[1] - it.power[1]) > 2.5:
		out.append([(me.power[1] - it.power[1]) * .02, "Your midfield was the better one." if me.power[1] > it.power[1] else "Their midfield was the better one."])
	if me.shots > it.shots + 5 and d <= 0:
		out.append([-.16 if d < 0 else -.12, "%d shots to %d, but their keeper and bad luck stood in the way." % [me.shots, it.shots]])
	elif it.shots > me.shots + 5 and d >= 0:
		out.append([.14, "%d shots against you, and %s held it." % [it.shots, me.on[0].last() if me.on[0] else "your keeper"]])
	if me.red > it.red:
		out.append([-.4, "A man short."])
	elif it.red > me.red:
		out.append([.4, "One man more than they had."])
	# what fits the result comes first
	out.sort_custom(func(a, b): return absf(a[0]) * (1.6 if a[0] * d > 0 else 1.0) > absf(b[0]) * (1.6 if b[0] * d > 0 else 1.0))
	return out.slice(0, 3)


## -1 to 1: whose plan is better, only the plans, not the men
func balance(i: int) -> float:
	return clampf((clash(i) - clash(1 - i)) * 2.0, -1, 1)


const SEEN := {"Short passes die in their press": "Your press eats their short passes", "They wait, so your short passes find the gaps": "You wait, so they pass through you", "Long balls fly over their press": "Their long balls fly over your press",
	"They stand deep and head your long balls away": "You stand deep and head their long balls away", "Their press takes balls off you": "Your press takes balls off them", "They are narrow and you come down the wings": "You are narrow and they come down the wings",
	"They are wide too and close your wings": "You are wide too and close their wings", "They are stretched and you go through the middle": "You are stretched and they go through the middle", "The middle is full and you run into it": "Your middle is full and they run into it",
	"They come forward and your counters hurt them": "You come forward and their counters hurt you", "They stay back, there is nothing to counter": "You stay back, they have nothing to counter", "They let you keep the ball": "You let them keep the ball",
	"Keeping the ball under their press costs you": "Your press hurts their long spells on the ball", "Patience opens their deep line": "Their patience opens your deep line", "With so much room, shoot sooner": "They wait too long with their shots",
	"Shots from far away surprise a team that sits back": "Their shots from far away are a danger", "Bad shots give the ball away": "Their bad shots give you the ball", "They hunt in front and stand deep behind: you play in the hole between": "You hunt in front and stand deep behind: they play in the hole between",
	"You find no way through their deep line": "They find no way through your deep line",
	"They close the middle and you go round it": "You close the middle and they go round it", "They close the middle, just where you want to go": "You close the middle, just where they want to go",
	"They wait on the wings and you go through the middle": "You wait on the wings and they go through the middle", "They wait on the wings, just where you want to go": "You wait on the wings, just where they want to go",
	"They stand tight and your wings are free": "You stand tight and their wings are free", "They stand tight and you find no gap in the middle": "You stand tight and they find no gap in the middle",
	"Their lines are far apart and you play between them": "Your lines are far apart and they play between them", "They are spread out and close your wings": "You are spread out and close their wings",
	"Your quick men run through their offside trap": "Their quick men run through your offside trap", "Their offside trap catches your forwards": "Your offside trap catches their forwards",
	"They send many men forward and you counter into the gaps": "You send many men forward and they counter into the gaps", "Too many men behind the ball for a counter": "You keep so many men behind the ball that they cannot counter",
	"Your men come close and play round them": "Their men come close and play round you", "Your men come close, and their press has them all at once": "Their men come close, and your press has them all at once",
	"Your men stand far apart and their press runs into nothing": "Their men stand far apart and your press runs into nothing", "Your men stand far apart and never get through their deep line": "Their men stand far apart and never get through your deep line"}


# ---------------------------------------------------------------- a manager who thinks
## he looks at the other plan and finds an answer. wit: 0 he does not care, 1 he finds the best one
func think(i: int, wit: float) -> bool:
	var t := begin_thought(i, wit)
	ponder(t, t.list.size())
	return decide(t)


func begin_thought(i: int, wit: float) -> Dictionary:
	var p := sides[i].plan
	var list := []
	for turn in 2:
		for k in Plan.CALLS.size():
			for c in Plan.CALLS[k][1].size():
				list.append([true, k, c])
		for k in 5:
			for c: float in [.25, .4, .6, .75]:
				list.append([false, k, c])
	return {"i": i, "wit": wit, "list": list, "at": 0, "best": -INF, "calls": p.calls.duplicate(), "v": p.v.duplicate()}


## he tries n more ideas. The plan itself stays as it is until he decides
func ponder(t: Dictionary, n: int) -> void:
	var i: int = t.i
	var p := sides[i].plan
	var calls := p.calls
	var v := p.v
	p.calls = t.calls
	p.v = t.v
	var d := sides[i].goals - sides[1 - i].goals
	var want := 0.0                                                          # behind he wants goals, ahead he wants peace
	if minute > 55:
		want = clampf(-d, -1, 1) * (.35 if minute < 75 else .7)
	var value := func() -> float:
		var a := tactic(i)
		var b := tactic(1 - i)
		var far := 0.0                                                       # how far from his own idea
		if p.base.size() == 2:
			for k in 5:
				far += absf(p.v[k] - p.base[1][k]) * .10
			for k in p.base[0].size():
				far += .022 if p.calls[k] != p.base[0][k] else 0.0
		return (a - b) + want * (a + b) - far - maxf(0, p.t(1)) * .06 + dice.randfn(0, .20 * (1.0 - t.wit))
	if t.best == -INF:
		t.best = value.call()
	while n > 0 and t.at < t.list.size():
		n -= 1
		var x: Array = t.list[t.at]
		t.at += 1
		var k: int = x[1]
		var was: Variant = p.calls[k] if x[0] else p.v[k]
		if x[0] and was == x[2]:
			continue
		if x[0]:
			p.calls[k] = x[2]
		else:
			p.v[k] = x[2]
		var y: float = value.call()
		if y > t.best + .015:
			t.best = y
		elif x[0]:
			p.calls[k] = was
		else:
			p.v[k] = was
	t.calls = p.calls
	t.v = p.v
	p.calls = calls
	p.v = v


func decide(t: Dictionary) -> bool:
	var p := sides[t.i].plan
	var new_: bool = p.calls != t.calls or p.v != t.v
	p.calls = t.calls
	p.v = t.v
	stale = true
	return new_


## in the 3D match he thinks beside the play, a little with every picture
func muse() -> void:
	if thought.is_empty():
		return
	ponder(thought, 1)
	if thought.at >= thought.list.size():
		var t := thought
		thought = {}
		if decide(t):
			minds.append({"minute": clock(), "side": t.i, "words": sides[t.i].plan.words()})


var thought := {}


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
			a += (Traits.at(p, Footballer.PACE, Traits.BURST, Traits.SPRINT) * .35 + Traits.at(p, Footballer.DRIB, Traits.DRIBBLE) * .35 + (Traits.at(p, Footballer.PASS, Traits.CROSS) - 2.5) * .3) * p.fresh() * w
			n += w
		if q and signf(t[2] - 50) == -side and absf(t[2] - 50) > 25:
			var w := 1.0 if t[1] < 50 else .3
			b += (Traits.at(q, Footballer.DEF, Traits.TACKLE) * .6 + Traits.at(q, Footballer.PACE, Traits.SPRINT) * .4) * q.fresh() * w
			m += w
	return clampf((a / n if n else 60.0) - (b / m if m else 62.0) - 2.0, -12, 12)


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
			a += (Traits.at(p, Footballer.PASS, Traits.VISION, Traits.PASSING) * .4 + Traits.at(p, Footballer.DRIB, Traits.TOUCH, Traits.TECHNIQUE) * .35 + Traits.at(p, Footballer.SHOOT, Traits.COMPOSED) * .25) * p.fresh()
			n += 1
		if q and sides[1 - i].plan.places()[j][0] in [2, 4]:
			b += (Traits.at(q, Footballer.DEF, Traits.MARKING, Traits.PLACED) * .8 + q.s[Footballer.STR] * .2) * q.fresh()
			m += 1
	return clampf((a / n if n else 60.0) - (b / m if m else 64.0) + 3.0, -12, 12)


## how well the men in the middle and at the back pass
func feet(i: int) -> float:
	var a := 0.0
	var n := 0
	for j in range(1, 11):
		var p := sides[i].on[j]
		if p and sides[i].plan.places()[j][0] in [1, 2, 3, 4, 5, 6]:
			a += Traits.at(p, Footballer.PASS, Traits.PASSING, Traits.DECIDE) * p.fresh()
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
			a += Traits.at(p, Footballer.HEAD, Traits.HEADING, Traits.JUMP) + 5 * p.force(Footballer.AIR)
			n += 1
		if q and sides[1 - i].plan.places()[j][0] == 2:
			b += Traits.at(q, Footballer.HEAD, Traits.HEADING, Traits.JUMP) + 5 * q.force(Footballer.AIR)
			k += 1
	return clampf(a / maxi(1, n) - b / maxi(1, k) + 2.5, -10, 10) if n else -8.0


## how well his midfielders and forwards shoot
func aim(i: int) -> float:
	var a := 0.0
	var n := 0
	for j in range(1, 11):
		var p := sides[i].on[j]
		if p and sides[i].plan.places()[j][0] >= 5:
			a += Traits.at(p, Footballer.SHOOT, Traits.LONG_SHOT) * p.fresh()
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
			a += Traits.at(p, 0, Traits.BURST, Traits.SPRINT) + 4 * p.force(Footballer.SPEED)
			n += 1
		if q and sides[1 - i].plan.places()[j][0] == 2:
			b += Traits.at(q, 0, Traits.SPRINT)
			k += 1
	return clampf(a / maxi(1, n) - b / maxi(1, k) - 9.2, -14, 14)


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
		x += ([0.0, 2.0, -3.2][k[0]] + [0.0, 3.4, -3.4][k[2]] + sides[i].plan.extra(1)) * (1 - 2 * i)
	x += 2.6 * (sides[0].plan.t(1) - sides[1].plan.t(1)) - 2.0 * (sides[0].plan.t(2) - sides[1].plan.t(2)) + 1.6 * (sides[0].plan.t(4) - sides[1].plan.t(4))
	return clampf(.5 + x * .0125, .24, .76)


## what does not change from minute to minute, worked out when the sides are weighed
func _look(i: int) -> void:
	var me := sides[i]
	var slots := me.plan.places()
	me.burn.resize(11)
	me.alert.clear()
	me.space.clear()
	var orders := not me.plan.jobs.is_empty()
	for j in 11:
		var p := me.on[j]
		if p == null:
			continue
		me.burn[j] = cost(p, today) * float(RUNS[slots[j][0]]) * (job_cost(i, p) if orders else 1.0)
		for k in p.knacks():
			if j and k in [Footballer.THIEF, Footballer.BEAT, Footballer.WINNER, Footballer.SPEED]:
				me.alert.append([j, k])
	if not sides[1 - i].plan.jobs.is_empty():
		for q in sides[1 - i].on:
			var who := marked_by(1 - i, q)
			if who:
				me.space[who] = me.space.get(who, 1.0) * (1 - .6 * grip(q, who))


# ---------------------------------------------------------------- orders for one man
## the opponent he marks, if both are on the pitch
func marked_by(i: int, p: Footballer) -> Footballer:
	var plan := sides[i].plan
	if p == null or plan.job(p) != Plan.MARK:
		return null
	for q in sides[1 - i].on:
		if q and q.id == plan.jobs[p.id][1]:
			return q
	return null


## how much p takes from q: 0 nothing, 1 all of it
static func grip(p: Footballer, q: Footballer) -> float:
	var a := (Traits.at(p, Footballer.DEF, Traits.MARKING, Traits.CONCENTRATE) * .55 + p.s[Footballer.PACE] * .25 + Traits.at(p, Footballer.STAM, Traits.WORK) * .20 + p.lift) * p.fresh()
	var b := (Traits.at(q, Footballer.DRIB, Traits.DRIBBLE, Traits.BALANCED) * .45 + Traits.at(q, Footballer.PACE, Traits.BURST, Traits.AGILE) * .35 + Traits.at(q, Footballer.PASS, Traits.ANTICIPATE) * .20 + q.lift) * q.fresh()
	return clampf(.52 + (a - b) * .018 + .05 * p.force(Footballer.SHADOW), .12, .85)


## what the orders of both sides do to the goals of side i. Every order gives something and costs something
func ordered(i: int) -> float:
	var x := 0.0
	var me := sides[i]
	var it := sides[1 - i]
	if me.plan.jobs.is_empty() and it.plan.jobs.is_empty():
		return 0.0
	var held := {}
	for j in range(1, 11):
		var p := me.on[j]
		if p:
			match me.plan.job(p):
				Plan.MARK: x -= .036 if marked_by(i, p) else 0.0             # he is missing when his team attacks
				Plan.TRACK: x -= .020
				Plan.FORWARD: x += clampf(.030 + (p.at(7 if absf(me.plan.places()[j][2] - 50) > 25 else 5) - 72) * .0016, .010, .050)
				Plan.HOLD: x -= .018
				Plan.STAY: x += .020 + .030 * maxf(0, it.plan.t(4)) + .015 * maxf(0, it.plan.t(0))
				Plan.FREE_ROLE: x += clampf((p.s[Footballer.DRIB] * .6 + p.s[Footballer.PASS] * .4 - 76) * .0035, -.03, .05)
		var q := it.on[j]
		if q:
			match it.plan.job(q):
				Plan.MARK:
					var who := marked_by(1 - i, q)
					if who and me.on.has(who):                               # the better the man, the more the team misses him; a second marker adds little
						var k: float = GIVES_GOALS[me.plan.places()[me.on.find(who)][0]]
						x -= grip(q, who) * k * clampf(1 + (who.rating - me.power[0]) * .05, .4, 1.8) * (.35 if held.has(who) else 1.0)
						held[who] = true
				Plan.TRACK: x -= clampf(.030 + (q.s[Footballer.STAM] + q.s[Footballer.DEF] - 140) * .0004, .015, .040)
				Plan.FORWARD: x += .024
				Plan.HOLD: x -= .026
				Plan.STAY: x += .018
				Plan.FREE_ROLE: x += .010
	return x


## what a man of each position means for the goals of his team, if he is taken out completely
const GIVES_GOALS := [.0, .05, .02, .05, .04, .10, .15, .15, .15, .17]


func job_cost(i: int, p: Footballer) -> float:
	var k: float = [1.0, 1.16, 1.14, 1.12, .95, .88, 1.05][sides[i].plan.job(p)]
	if k > 1 and p.has(Footballer.SHADOW):
		k = maxf(.96, 1 + (k - 1) * (1 - .55 * p.force(Footballer.SHADOW)))
	return k


# ---------------------------------------------------------------- special skills that wake up
## points of rating that his skills give him in this minute
func lift(i: int, p: Footballer) -> float:
	var me := sides[i]
	var it := sides[1 - i]
	var x := 0.0
	var some := p.knacks()
	if some.is_empty() or some[-1] < Footballer.RUSH and not me.sparks.has(p):
		var up := false
		for k in some:
			up = up or k >= Footballer.RUSH
		if not up:
			return 0.0
	for k: int in some:
		if k < Footballer.RUSH:
			continue
		var f := p.force(k)
		match k:
			Footballer.START: x += 3.6 * f if minute <= 20 else 0.0
			Footballer.LATE: x += 3.6 * f if clock() >= 70 else 0.0
			Footballer.FIGHT: x += 2.6 * f * mini(2, it.goals - me.goals) if it.goals > me.goals else 0.0
			Footballer.CUP: x += 2.0 * f if cup else 0.0
			Footballer.GIANT: x += 2.4 * f if Plan.one(it.power) > Plan.one(me.power) + 2 else 0.0
			Footballer.SUB: x += 4.0 * f if me.came.has(p) and minute - me.came[p] <= 25 else 0.0
			Footballer.LAND:
				var n := 0
				for q in me.on:
					if q and q != p and q.nation == p.nation:
						n += 1
				x += .5 * f * mini(n, 5)
	for s: Array in me.sparks.get(p, []):
		if minute <= s[1]:
			x += s[0]
	return minf(x, 9.0)


## what the skills gave during a match is over
func calm(i: int) -> void:
	for p in sides[i].club.men:
		p.lift = 0.0


## something has happened that wakes his skill: energy now, and points of rating for a while. Gives [man, energy, spark], or nothing
func wake(i: int, p: Footballer, k: int, energy: float, points: float, until: int, tell_ := true) -> Array:
	if p == null or not p.has(k):
		return []
	var me := sides[i]
	var at := me.on.find(p)
	if at < 0:
		return []
	var f := p.force(k)
	var e := minf(energy * f, 100 - me.energy[at])
	me.energy[at] += e
	var s := [points * f, until]
	if not me.sparks.has(p):
		me.sparks[p] = []
	me.sparks[p].append(s)
	p.lift = minf(9.0, p.lift + s[0])                                        # the team feels it at the next weighing, he at once
	if tell_:
		note(i, p, k, e)
	return [p, e, s]


func note(i: int, p: Footballer, k: int, e: float) -> void:
	woke.append({"minute": clock(), "side": i, "man": p, "skill": k, "energy": e, "event": -1})


## a skill that always works has just made the difference. at = the event that shows it, so that nobody hears of it before he sees it
func used(i: int, p: Footballer, k: int, at := -1) -> void:
	if p and p.has(k):
		woke.append({"minute": clock(), "side": i, "man": p, "skill": k, "energy": 0.0, "event": at})


## balls won in the open, and a team that keeps the ball
func win_ball(i: int, share_: float) -> void:
	var me := sides[i]
	for x: Array in me.alert:
		var p := me.on[x[0]]
		if p == null or live and x[1] != Footballer.BEAT:                    # what can be seen on the pitch is counted there
			continue
		if x[1] == Footballer.WINNER:
			if dice.randf() < .030:
				used(i, p, Footballer.WINNER)
			continue
		if x[1] == Footballer.SPEED:
			if dice.randf() < .012 * (1 + 2 * maxf(0, sides[1 - i].plan.t(4))):
				used(i, p, Footballer.SPEED)
			continue
		if x[1] == Footballer.THIEF:
			if dice.randf() < .045 * (1.4 if me.plan.job(p) == Plan.MARK else 1.0):
				wake(i, p, Footballer.THIEF, 2.2, .5, minute + 15)
		elif minute % 10 == 0 and share_ > .5:
			wake(i, p, Footballer.BEAT, 1.9, .4, minute + 10)


## the changes he has planned before the match. ahead_ = goals ahead, at = the minute people see
func planned(i: int, ahead_: int, at: int) -> Array:
	var me := sides[i]
	for x: Array in me.plan.later.duplicate():
		if at < x[0]:
			continue
		me.plan.later.erase(x)
		if x[3] == 1 and ahead_ >= 0 or x[3] == 2 and ahead_ != 0 or x[3] == 3 and ahead_ <= 0:
			continue
		var on_: Footballer = null
		for p in me.bench:
			if p.id == x[1]:
				on_ = p
		for j in 11:
			if on_ and me.on[j] and me.on[j].id == x[2] and left(i) > 0:
				if me.hand:
					return [j, on_]
				swap(i, j, on_)
				break
	return []


## what the assistant coach wants to change now: [[place in the eleven, who comes on], ...]
func coach_says(i: int, at: int) -> Array:
	var me := sides[i]
	var out := []
	if not me.coach.get("on", false):
		return out
	for k in 3:
		if me.coached[k] or at < int(me.coach.at[k]):
			continue
		me.coached[k] = true
		out.append_array(relief(i, mini(int(me.coach.many[k]), left(i) - out.size()), int(me.coach.who), out))
	return out


## from now on he looks after the changes: only the times that are still to come count
func coach_on(i: int, at: int) -> void:
	for k in 3:
		sides[i].coached[k] = at >= int(sides[i].coach.at[k])


## the n men who should go off, each with the best man for his place
func relief(i: int, n: int, who: int, taken := []) -> Array:
	var me := sides[i]
	var some := []
	for j in range(1, 11):
		var p := me.on[j]
		if p == null or taken.any(func(x): return x[0] == j):
			continue
		var tired_ := 100.0 - me.energy[j]
		var weak: float = (6.6 - me.marks.get(p, 6.0)) * 26.0 + (12.0 if me.yellow.has(p) else 0.0)
		some.append([tired_ if who == 0 else weak if who == 1 else tired_ + weak * .7, j])
	some.sort_custom(func(a, b): return a[0] > b[0])
	var out := []
	var used := taken.map(func(x): return x[1])
	for x: Array in some:
		if out.size() >= n:
			break
		var j: int = x[1]
		var place: int = me.plan.places()[j][0]
		var best: Footballer = null
		for p in me.bench:
			if p.pos and not used.has(p) and p.hurt <= today and (best == null or p.at(place) * p.fresh() > best.at(place) * best.fresh()):
				best = p
		if best and best.at(place) * best.fresh() > me.on[j].at(place) * Footballer.tired(me.energy[j]) - (9.0 if me.energy[j] < 45 else 5.0):
			out.append([j, best])
			used.append(best)
	return out


func someone(s: Eleven, weights: Array, skill: int, not_him: Footballer = null) -> Footballer:
	var sum := 0.0
	var w := PackedFloat32Array()
	w.resize(11)
	var slots := s.plan.places()
	for i in 11:
		var p := s.on[i]
		if p and p != not_him:
			var k: float = weights[slots[i][0]]
			w[i] = k * exp((p.s[skill] + p.lift - 70) * .032) * (s.space.get(p, 1.0) if s.space else 1.0) * (hunger(s, p)[0] if skill == 1 and not_him == null else 1.0) * (Traits.heat(p) if skill == Footballer.STR else 1.0)   # strength is only asked for when somebody is booked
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


## what the two skills of a goal scorer do for his chances: [how often the ball comes to him, how well he shoots]
func hunger(s: Eleven, p: Footballer) -> Array:
	var a := 1.0
	var b := 1.0
	if p.has(Footballer.HUNGRY):
		a += .16 * p.force(Footballer.HUNGRY)
		b += .05 * p.force(Footballer.HUNGRY)
	if p.has(Footballer.RUSH):                                               # he has the taste for goals, and more so after each of his own today
		var n := 0
		for e in events:
			if e.kind == GOAL and e.by == p:
				n += 1
		var f := p.force(Footballer.RUSH) * (.35 + mini(n, 3))
		a += .16 * f
		b += .09 * f
	return [a, b]


func tell(kind: int, side: int, by: Footballer = null, help: Footballer = null) -> Dictionary:
	var e := {"minute": clock(), "kind": kind, "side": side, "by": by, "help": help, "n": events.size(), "how": OPEN}
	events.append(e)
	return e


## skills that begin with a moment of the match: he is told once when they do
func _moments() -> void:
	for i in 2:
		var d := sides[1 - i].goals - sides[i].goals
		var now := []
		if minute == 1:
			now = [Footballer.START, Footballer.LAND]
			if cup:
				now.append(Footballer.CUP)
			if Plan.one(sides[1 - i].power) > Plan.one(sides[i].power) + 2:
				now.append(Footballer.GIANT)
		elif clock() == 70 and minute == 70:
			now = [Footballer.LATE]
		if d > 0 and _was[i] <= 0:
			now += [Footballer.FIGHT, Footballer.LEADER]
		_was[i] = d
		for k: int in now:
			for p in sides[i].on:
				used(i, p, k)


## one minute. Gives what happened in it.
func play() -> Array[Dictionary]:
	var first := events.size()
	minute += 1
	if minute % 5 == 1 or stale:
		weigh()
	_moments()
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
		if dice.randf() < chance and not live:
			shot(i, p)
		if dice.randf() < 1.75 / 93.0 * (1 + .3 * it.plan.t(4)) * (1.9 if it.plan.calls[Plan.TRAP] == 1 else 1.0):
			me.offsides += 0 if live else 1
			tell(OFFSIDE, i, someone(me, TAKES, 0))
		if dice.randf() < 10.8 / 93.0 * hot * (1 + .18 * me.plan.t(1)):
			foul(i)
		win_ball(i, h if i == 0 else 1 - h)
		tire(i)
	for i in 2:
		if not sides[i].hand:
			planned(i, sides[i].goals - sides[1 - i].goals, clock())
			for x: Array in coach_says(i, clock()):
				swap(i, x[0], x[1])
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
	var with := -1                                                           # the skill he shoots with
	if kind > 1 and who.has(Footballer.FINISH):
		with = Footballer.FINISH
		more = 1 + .10 * who.force(Footballer.FINISH)
	elif kind < 1 and who.has(Footballer.LONG):
		with = Footballer.LONG
		more = 1 + .18 * who.force(Footballer.LONG)
	more *= hunger(me, who)[1]
	if keeper and keeper.has(Footballer.HANDS):
		more *= 1 - .05 * keeper.force(Footballer.HANDS)
	more *= shoots(who, kind < 1)
	wake(i, who, Footballer.HUNGRY, 1.8, .7, minute + 20)
	var q := clampf(p * kind * more * exp(((who.at(9) + who.lift) * who.fresh() - me.power[0]) * .012), .01, .8)
	if dice.randf() < q:
		var help := someone(me, GIVES, 2, who) if dice.randf() < .74 else null
		me.on_goal += 1
		if with >= 0:
			used(i, who, with, events.size())
		if help:
			used(i, help, Footballer.THROUGH, events.size())
		score(tell(GOAL, i, who, help))
	elif dice.randf() < .26 + .05 * kind:
		me.on_goal += 1
		if keeper:
			it.marks[keeper] += .10 + .10 * minf(kind, 2)
			wake(1 - i, keeper, Footballer.WALL, 2.2, 1.0, 200)
			if kind > 1:
				used(1 - i, keeper, Footballer.HANDS, events.size())
		if with >= 0:
			used(i, who, with, events.size())
		tell(SAVE, i, who)
		if dice.randf() < .46:
			corner(i)
	else:
		tell(WIDE, i, who)
		if dice.randf() < .42:
			corner(i)
		me.marks[who] -= .03


# ---------------------------------------------------------------- a match that somebody watches
## how good he is in front of the goal now, beside the average of his team
## half a chance is a shot from far out, the others are for men who stay calm before the keeper
func shoots(p: Footballer, far: bool) -> float:
	return exp(((Traits.at(p, Footballer.SHOOT, Traits.LONG_SHOT) if far else Traits.at(p, Footballer.SHOOT, Traits.FINISHING, Traits.COMPOSED) - 1.5) - p.s[Footballer.SHOOT]) * .014)


func eye(i: int, p: Footballer) -> float:
	var x := exp(((p.at(9) + p.lift) * p.fresh() - sides[i].power[0]) * .012) * float(hunger(sides[i], p)[1])
	return x * (.6 * .47 * (1 + .18 * p.force(Footballer.LONG)) * shoots(p, true) + (.3 * 1.22 + .1 * 3.6) * (1 + .10 * p.force(Footballer.FINISH)) * shoots(p, false)) / 1.008


## goals from open play in ninety minutes, as things are now: the same sum as in play() and shot(), without the dice
func strength(i: int) -> float:
	if stale:
		weigh()
	var me := sides[i]
	var x := me.rate / 1.335
	var g := SHOTS * pow(x, .62) / 93.0 * 90.0 * .095 * pow(x, .38)
	if me.goals < sides[1 - i].goals and minute > 60:
		g *= 1.08
	if me.plan.calls[4] == 1:
		g *= 1.32 * clampf(.76 + (aim(i) - me.power[0]) * .008, .60, .88)
	elif me.plan.calls[4] == 2:
		g *= .80 * clampf(1.22 + (feet(i) - me.power[1]) * .008, 1.12, 1.34)
	var keeper := sides[1 - i].on[0]
	if keeper and keeper.has(Footballer.HANDS):
		g *= 1 - .05 * keeper.force(Footballer.HANDS)
	return g * mean_eye(i)


func mean_eye(i: int) -> float:
	var me := sides[i]
	var slots := me.plan.places()
	var sum := 0.0
	var all := 0.0
	for j in 11:
		var p := me.on[j]
		if p:
			var w: float = TAKES[slots[j][0]] * exp((p.s[Footballer.SHOOT] + p.lift - 70) * .032) * float(hunger(me, p)[0])
			sum += w * eye(i, p)
			all += w
	return sum / all if all > 0 else 1.0


## the picture has shown it, so it has happened. e: what the rules had announced (a penalty, a free kick, a card), or nothing
func seen(kind: int, i: int, by: Footballer, help: Footballer, at: float, e := {}) -> Dictionary:
	var me := sides[i]
	var it := sides[1 - i]
	if e.is_empty():
		e = tell(kind, i, by, help)
	e.kind = kind
	e.seen = true
	e.minute = clampi(ceili(at), 1, 90 if normal == 0 else 120)
	if by:
		e.by = by
	var how_: int = e.how
	var keeper := it.on[0]
	match kind:
		GOAL, SAVE, WIDE:
			me.shots += 1
			me.on_goal += 0 if kind == WIDE else 1
			if how_ == OPEN and by:
				wake(i, by, Footballer.HUNGRY, 1.8, .7, minute + 20)
			if kind == GOAL:
				e.help = help
				if how_ == OPEN:
					used(i, by, Footballer.FINISH, e.n)
				score(e)
			elif how_ == PENALTY:
				if me.marks.has(e.by):
					me.marks[e.by] -= .55
			elif kind == WIDE and me.marks.has(e.by):
				me.marks[e.by] -= .03
			if kind == SAVE and keeper:
				it.marks[keeper] += .75 if how_ == PENALTY else .20
				if how_ == OPEN:
					wake(1 - i, keeper, Footballer.WALL, 2.2, 1.0, 200)
					used(1 - i, keeper, Footballer.HANDS, e.n)
		CORNER: me.corners += 1
		OFFSIDE: me.offsides += 1
		CARD:
			if by and me.marks.has(by) and not me.yellow.has(by):
				me.yellow[by] = minute
				me.marks[by] -= .25
		RED:
			if by and me.on.has(by):
				e.place = me.on.find(by)
				off(i, by)
	return e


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
	if e.has("rush"):                                                        # somebody else has scored it after all: what it gave to the first one goes back
		var r: Array = e.rush
		var at := sides[e.side].on.find(r[0])
		if at >= 0:
			sides[e.side].energy[at] -= r[1]
		sides[e.side].sparks[r[0]].erase(r[2])
		e.erase("rush")
	e.by = by
	e.help = help
	if by and m.has(by):
		var r := wake(e.side, by, Footballer.RUSH, 7.0, 2.6, 200, false)
		if r:
			e.rush = r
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
	if live:
		me.fouls -= 1                                                        # counted when it is seen
	var x := sides[1 - i].rate / 1.335                                       # who attacks more is fouled more often near the goal
	var where := dice.randf()
	if where < .0125 * x:
		penalty(1 - i)
	elif where < (.0125 + .040) * x:
		free_kick(1 - i)
	if dice.randf() > .175 * minf(hot, 1.25) or me.red >= 4:                                   # with fewer than seven men a match could not go on
		return
	var who := someone(me, [.12, 1, 1.05, 1, 1.35, 1, .7, .65, .65, .75], 5)
	if who == null:
		return
	if live:                                                                 # the referee is about to reach for a card. Whom it hits the pitch will say
		tell(RED if me.yellow.has(who) and dice.randf() < .42 or dice.randf() < .022 else CARD, i, who).place = -1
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
	return clampf(.775 + (still(who, 0) - (keeper.at(0) if keeper else 40.0)) * .0048 - (.04 * keeper.force(Footballer.HANDS) if keeper else 0.0), .5, .93)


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
	if live:
		var e := tell(WIDE, i, who)
		e.how = PENALTY
		e.q = from_the_spot(who, keeper)
		e.held = .68
		return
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
	var kind := 1 if dice.randf() < .62 else 4                               # close to the box, or from far out
	var who := me.plan.taker(kind, me.on)
	if who == null:
		return
	var keeper := it.on[0]
	if live:
		var e := tell(WIDE, i, who)
		e.how = FREE
		e.q = clampf(.076 * exp((still(who, kind) - (keeper.at(0) if keeper else 40.0)) * .032), .012, .24)
		e.held = .40
		return
	me.shots += 1
	if dice.randf() < clampf(.076 * exp((still(who, kind) - (keeper.at(0) if keeper else 40.0)) * .032), .012, .24):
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
		if gk and left(i) > 0:
			_halts(i)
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
	me.came[p] = minute
	if p.has(Footballer.SUB):
		me.energy[j] = minf(100, me.energy[j] + 6 + p.level(Footballer.SUB))
		note(i, p, Footballer.SUB, 6 + p.level(Footballer.SUB))


## how many men he may still change now: five in a match, at three stops. What is changed together, or at half time, costs no other stop
func left(i: int) -> int:
	var me := sides[i]
	return me.changes if resting or me.halts < HALTS or minute - me.halted <= 1 else 0


func _halts(i: int) -> void:
	var me := sides[i]
	if resting or minute - me.halted <= 1:
		return
	me.halts += 1
	me.halted = minute


## a change: the man from the bench goes to place j
func swap(i: int, j: int, p: Footballer) -> bool:
	var me := sides[i]
	if left(i) <= 0 or not me.bench.has(p):
		return false
	var out := me.on[j]
	if out == null:
		return false
	out.energy = me.energy[j]
	_halts(i)
	me.changes -= 1
	me.bench.erase(p)
	enter(i, j, p)
	var e := tell(SWAP, i, p, out)
	e.place = j
	stale = true
	return true


func tire(i: int) -> void:
	var me := sides[i]
	var burn: float = me.plan.burns() * me.legs / 93.0 * (1.13 if sky == "heat" else 1.0)
	for j in 11:
		var p := me.on[j]
		if p == null:
			continue
		me.minutes[p] += 1
		me.energy[j] = maxf(4, me.energy[j] - burn * me.burn[j])
		if dice.randf() < .0001 * (1 + maxf(0, 70 - me.energy[j]) * .035) * (1 + .15 * me.plan.t(1)):
			hurt(i, j, p)


## what his years cost him in the legs: nothing between 21 and 28, then more with every birthday
static func years_cost(y: float) -> float:
	return 1.0 + maxf(0, 21 - y) * .02 + maxf(0, y - 28) * .022 + maxf(0, y - 33) * .035


static func cost(p: Footballer, day: int) -> float:
	return (1.0 + (76 - Traits.at(p, 8, Traits.LASTING)) * .009) * Contest.years_cost(p.years(day)) * (1 - .12 * p.force(Footballer.ENGINE))


func hurt(i: int, j: int, p: Footballer) -> void:
	var e := tell(HURT, i, p)
	e.place = j
	Harm.happens(p, today, dice)
	var me := sides[i]
	p.energy = me.energy[j]
	if me.auto:
		var q := reserve(me, j)
		if q and left(i) > 0:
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
	if i == brain and minute in when:
		if live:
			thought = begin_thought(i, wit)
		elif think(i, wit):
			minds.append({"minute": clock(), "side": i, "words": me.plan.words()})
	if i == brain and wit > 0 and me.turns < 2 and minute in [66, 79]:        # and another formation, when the score asks for it
		var d := ahead(i) if ko else me.goals - it.goals
		var to := "3-4-3" if d < 0 else "5-3-2" if d > 0 and minute == 79 else ""
		if to and me.red == 0 and me.plan.shape != to and not (me.before.size() and me.before[3] == to):
			var first_: Array = me.before if me.before.size() else [me.plan.shape, me.plan.own, me.plan.known.duplicate(), to]
			me.plan.turn_to(to)
			me.before = [first_[0], first_[1], first_[2], to]
			me.turns += 1
			stale = true
			minds.append({"minute": clock(), "side": i, "words": "three at the back, everybody goes forward" if d < 0 else "five at the back, they want to keep this"})
	if minute == 60 or minute == 75 or minute == 84:
		var d := me.goals - it.goals
		var was := me.plan.v[0]
		if d < 0:
			me.plan.v[0] = minf(.95, was + .16)
		elif d > 0 and minute >= 75:
			me.plan.v[0] = maxf(.2, was - .13)
		stale = true
	for turn in (0 if left(i) <= 0 or minute < 58 or (minute - 58) % 8 != i * 3 else 1 if minute < 64 else 2):   # two men at one stop later on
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
				me.on[j].lift = 0.0
		calm(i)
		me.plan.jobs = me.plan.jobs.duplicate()
		for id: int in me.plan.jobs.keys():                                  # whom he marked is over with this match
			if me.plan.jobs[id][0] == Plan.MARK:
				me.plan.jobs.erase(id)
		me.plan.later.clear()
		if me.before.size():
			me.plan.shape = me.before[0]
			me.plan.own = me.before[1]
			me.plan.known = me.before[2]
			me.before = []
		var win := me.goals - it.goals
		for p: Footballer in me.marks:
			var place := p.pos
			var m: float = me.marks[p]
			var share_: float = me.minutes[p] / 90.0
			m += clampf(win, -2, 2) * .22 * share_ + dice.randfn(0, .38 * float(Traits.SWINGS[Traits.man(p)[Traits.STEADY] - 1])) + (p.rating - me.club.level) * .025
			if it.goals == 0 and place <= 3 and me.minutes[p] >= 60:
				m += .55 if place else .7
			me.marks[p] = clampf(m, 3.0, 10.0)
			p.settled = minf(1, p.settled + .085 * clampf(share_ * 1.4, .25, 1) * float(Traits.SETTLES[Traits.man(p)[Traits.ADAPT] - 1]))
			if cup:
				p.cups += 1
				p.in_cup(event_, 0)
			else:
				p.apps += 1
				p.played += 1
				p.marks += me.marks[p]
			p.form = clampf(p.form * .72 + (me.marks[p] - 6.45) * .45 * float(Traits.SWINGS[Traits.man(p)[Traits.STEADY] - 1]) * minf(1, share_ * 1.4), -1.6, 1.6)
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
				e.by.in_cup(event_, 1)
			elif e.by:
				e.by.goals += 1
			if e.help and cup:
				e.help.in_cup(event_, 2)
			elif e.help:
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
