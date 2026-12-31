class_name LiveMatch extends RefCounted
## Ties the 3D match to the model. The model goes along minute by minute and says how strong both sides are now; what happens, happens on the pitch.
## Nobody knows a goal before the ball is hit.
const SKILLS := [Footballer.THROUGH, Footballer.LONG, Footballer.SPEED, Footballer.THIEF, Footballer.WINNER, Footballer.SHADOW, Footballer.AIR, Footballer.HUNGRY]   # those that change how he plays, in the order of the core
static var row := true                                                       # both teams stand in a row before the kick-off
const RATE := .22                                                            # minutes of the match in a second

var _woke := 0
var _minds := 0
var times := {}                                                              # how often each skill of each man has done something: "id skill": n
var c: Contest
var core := MatchCore.new()
var mine := 0                                                                # the side the person manages
var man := {}                                                                # number: who
var number := {}                                                             # who: number
var shown: Array[Footballer] = []                                            # the 22 in the picture
var clock := 0.0
var half := 1
var score := Vector2i.ZERO
var over := false
var word := ""                                                              # the last thing the people at the microphone heard of
var news: Array[Dictionary] = []                                             # for the page: goal, card, red, hurt, in, half, end
var _eye := {}                                                               # man: how good he is in front of the goal, beside his team
var shoot: Array[Dictionary] = []                                            # the penalties that have been seen: {side, by, kind}
var pens := false                                                            # it is the time of the penalties
var _told := 0
var _mean := PackedFloat32Array()
var _turns := 0


static func of(contest: Contest, my_side: int) -> LiveMatch:
	var l := LiveMatch.new()
	l.c = contest
	l.mine = my_side
	contest.live = true
	l._begin()
	return l


func _begin() -> void:
	for s in c.sides:
		for p in s.on + s.bench:
			if p:
				man[man.size()] = p
				number[p] = man.size() - 1
	_mean.resize(9)
	var n := 0
	for s in c.sides:
		for p in s.on:
			if p and p.pos != 0:
				n += 1
				for k in 9:
					_mean[k] += p.s[k]
	for k in 9:
		_mean[k] /= maxi(1, n)
	var sides := []
	for s in c.sides:
		var a := []
		for j in 11:
			a.append(values(s.on[j], s.energy[j]))
			shown.append(s.on[j])
		sides.append(a)
	core.start(c.dice.randi() % 1000000, {"rate": RATE, "replay": true, "live": true, "open": true, "added": c.length - 90, "show": row, "mine": mine, "share": c.share(), "sides": sides,
		"formations": [c.sides[0].plan.shape, c.sides[1].plan.shape], "tactics": [c.sides[0].plan.values(), c.sides[1].plan.values()]})
	for i in 2:
		core.set_calls(i, Array(c.sides[i].plan.calls))
		if c.sides[i].plan.shape == Plan.OWN:
			core.set_places(i, c.sides[i].plan.places())
	orders()
	me().hand = true
	core.hold_half(true)
	core.ask_end(c.ko)
	corner_men()
	_strong()


## what single men have been asked to do goes to the pitch
func orders() -> void:
	for i in 2:
		var a := []
		for j in 11:
			var p := c.sides[i].on[j]
			var plan := c.sides[i].plan
			var whom := -1
			if p and plan.job(p) == Plan.MARK:
				var q := c.marked_by(i, p)
				whom = number.get(q, -1) if q else -1
			a.append([plan.job(p) if p else 0, whom])
		core.set_orders(i, a)
	c.stale = true


## who takes the corners of each side
func corner_men() -> void:
	for i in 2:
		for right in 2:
			core.set_corner_man(i, right, number.get(c.sides[i].plan.taker(2 + right, c.sides[i].on), -1))


## what a man brings into the 3D match, beside the others on this pitch. Tired legs are slower.
func values(p: Footballer, e: float) -> Dictionary:
	if p == null:
		return {"id": -1, "num": 0}
	var by := func(k: int, wide: float, a := -1, b := -1) -> float: return clampf(((p.s[k] if a < 0 else Traits.at(p, k, a, b)) - _mean[k]) / wide, -1.0, 1.0)
	return {"id": number.get(p, -1), "num": p.num, "top": (7.75 + by.call(Footballer.PACE, 22.0, Traits.SPRINT, Traits.BURST) * .7) * lerpf(.84, 1.0, clampf((e - 15) / 50.0, 0, 1)), "pass": by.call(Footballer.PASS, 16.0, Traits.PASSING),
		"cross": by.call(Footballer.PASS, 16.0, Traits.CROSS), "vision": by.call(Footballer.PASS, 16.0, Traits.VISION), "touch": by.call(Footballer.DRIB, 16.0, Traits.TOUCH), "cool": by.call(Footballer.SHOOT, 18.0, Traits.COMPOSED), "far": by.call(Footballer.SHOOT, 18.0, Traits.LONG_SHOT), "heat": Traits.heat(p), "left": Traits.left(p),
		"shoot": by.call(Footballer.SHOOT, 18.0, Traits.FINISHING), "trick": by.call(Footballer.DRIB, 16.0, Traits.DRIBBLE, Traits.BALANCED), "stop": by.call(Footballer.DEF, 20.0, Traits.TACKLE), "sure": by.call(Footballer.KEEP, 14.0) if p.pos == 0 else 0.0, "air": by.call(Footballer.HEAD, 14.0, Traits.HEADING, Traits.JUMP) + .35 * p.force(Footballer.AIR), "eye": _eye.get(p, 1.0), "skills": SKILLS.map(func(k): return p.force(k)), "energy": e, "face": Looks._seen.get(p.id, {}).get("head", -1)}


## the match goes on by dt seconds. After it the page shows the picture and then calls look() with the state of it.
func step(dt: float) -> void:
	core.step(dt)
	for m: Dictionary in core.messages():
		_hear(m)


func look(st: Dictionary) -> void:
	clock = st.clock
	half = st.half
	score = st.score
	c.muse()
	_ahead()
	while _woke < c.woke.size() and c.woke[_woke].minute <= clock + .5:      # his special skills have done something: he hears of it when the picture is there
		var x := c.woke[_woke]
		_woke += 1
		if x.event == -1:                                                    # with a number it belongs to a goal or a save, and is told when that is seen
			_skill(x.side, x.man, x.skill, x.energy)
	while _minds < c.minds.size() and c.minds[_minds].minute <= clock + .5:  # the other manager has found an answer
		news.append({"k": "mind", "side": c.minds[_minds].side, "words": c.minds[_minds].words})
		_minds += 1
	var x := c.planned(mine, score[mine] - score[1 - mine], int(clock)) if clock > 1 and not over else []
	if not x.is_empty():
		var out: Footballer = me().on[x[0]]
		if swap(x[0], x[1]):
			news.append({"k": "mine", "in": x[1], "out": out})
	if clock > 1 and not over and not pens:
		for q: Array in c.coach_says(mine, int(clock)):
			var off_: Footballer = me().on[q[0]]
			if swap(q[0], q[1]):
				news.append({"k": "coach", "in": q[1], "out": off_})
	if st.get("snap", false):
		_who_is_on()


func _skill(side: int, p: Footballer, k: int, energy := 0.0) -> void:
	var key := "%d %d" % [p.id, k]
	times[key] = times.get(key, 0) + 1
	news.append({"k": "woke", "side": side, "man": p, "skill": k, "energy": energy, "n": times[key]})


## the skills that made this goal or this save, if it was really that man who did it in the picture
func _shown(n: int, who: Array) -> void:
	for x in c.woke:
		if x.event == n and who.has(x.man):
			_skill(x.side, x.man, x.skill, x.energy)
	for x in c.woke:
		if x.event == n:
			x.event = -2                                                     # told, or never to be told


## how strong both sides are now
func _strong() -> void:
	core.set_strength(c.strength(0), c.strength(1), c.share())
	for i in 2:
		var mean := c.mean_eye(i)
		for p in c.sides[i].on:
			if p:
				_eye[p] = clampf(c.eye(i, p) / mean, .5, 2.0)


## the model goes along with the clock of the picture
func _ahead() -> void:
	var limit := 45 if half == 1 else c.normal if half == 2 and c.normal else c.normal + 15 if half == 3 else c.length
	while c.minute < limit and _at(c.minute + 1) <= clock and not pens:
		c.play()
		_tell()
		_strong()
		for i in 2:
			for j in 11:
				var p := c.sides[i].on[j]
				if p and shown[i * 11 + j] == p:
					core.set_values(i, j, values(p, c.sides[i].energy[j]))
		core.set_tactic(1 - mine, c.sides[1 - mine].plan.values())
		core.set_calls(1 - mine, Array(c.sides[1 - mine].plan.calls))
		if c.sides[1 - mine].turns != _turns:                                # another formation over there
			_turns = c.sides[1 - mine].turns
			core.set_places(1 - mine, c.sides[1 - mine].plan.places())


## a minute of the model on the clock of the picture: the model has added time, the picture has none
func _at(n: int) -> int:
	return n if c.normal == 0 or n <= c.normal else 90 + n - c.normal


## ninety minutes, or a hundred and twenty: is it decided?
func _ask() -> void:
	while c.minute < c.length:
		c.play()
		_tell()
	match c.then():
		"extra":
			c.begin_extra()
			core.go_on(1, -1)
			c.resting = true
			news.append({"k": "extra"})
		"pens":
			c.begin_pens()
			pens = true
			core.go_on(2, -1)
			news.append({"k": "pens"})
			_kick()
		_:
			core.go_on(0, c.winner())


func _kick() -> void:
	var k := c.kick()
	if k.is_empty():
		core.no_more(c.winner())
	else:
		core.add_event(k.kind, k.side, clock, -100 - c.pens.size(), 3, number.get(k.by, -1))


## how many each side has scored in the shoot-out, as far as it has been seen
func spots() -> Vector2i:
	var v := Vector2i.ZERO
	for k in shoot:
		if k.kind == Contest.GOAL:
			v[k.side] += 1
	return v


## what the model announces goes to the picture: a foul in the box, a card, a change. How a penalty ends is decided when it is taken
func _tell() -> void:
	while _told < c.events.size():
		var e := c.events[_told]
		_told += 1
		if e.has("seen"):
			continue
		match e.kind:
			Contest.CARD, Contest.RED, Contest.OFFSIDE:
				core.add_event(e.kind, e.side, clock, e.n)
			Contest.GOAL, Contest.SAVE, Contest.WIDE:
				core.add_event(e.kind, e.side, clock, e.n, e.how, number.get(e.by, -1), e.q, e.held)
			Contest.HURT:
				if e.side == mine:
					news.append({"k": "hurt", "man": e.by, "place": e.place, "at": e.minute})
			Contest.SWAP:
				if e.side != mine and e.has("place"):
					core.change(e.side, e.place, values(e.by, 90.0))
					news.append({"k": "their", "in": e.by, "out": e.help, "at": e.minute})


func _hear(m: Dictionary) -> void:
	match m.k:
		"ask":
			_ask()
		"kicked":
			_kick()
		"note":
			if m.id <= -100:                                                 # a penalty of the shoot-out
				var k := c.pens[-101 - m.id]
				shoot.append(k)
				news.append({"k": "pen", "side": k.side, "man": k.by, "kind": k.kind})
				return
			var by: Footballer = man.get(m.by)
			var help: Footballer = man.get(m.help)
			var second: bool = c.sides[m.side].yellow.has(by)
			var e := c.seen(m.kind, m.side, by, help if help != by else null, m.minute, c.events[m.id] if m.id >= 0 else {})
			match m.kind:
				Contest.GOAL:
					if e.has("rush"):
						_skill(e.side, e.by, Footballer.RUSH, e.rush[1])
					_shown(e.n, [e.by, e.help])
					news.append({"k": "goal", "side": e.side, "man": e.by, "help": e.help, "minute": e.minute, "how": e.how})
				Contest.CARD, Contest.RED:
					news.append({"k": "card" if m.kind == Contest.CARD else "red", "side": e.side, "man": e.by, "second": second, "minute": e.minute})
				Contest.SAVE, Contest.WIDE:
					if e.how == Contest.PENALTY:
						news.append({"k": "missed", "side": e.side, "man": e.by, "saved": m.kind == Contest.SAVE})
					elif m.kind == Contest.SAVE:
						_shown(e.n, c.sides[0].on + c.sides[1].on)
						if by:
							news.append({"k": "save", "side": e.side, "man": by})
			c.stale = true
			_strong()
		"cap":
			if m.text == "Half time":
				c.resting = true
				news.append({"k": "half"})
			elif m.text == "Penalty":
				news.append({"k": "penalty", "side": m.side})
		"sound":
			news.append({"k": "sound", "what": m.text})
		"skill":                                                             # it has just been seen on the pitch
			var who: Footballer = man.get(m.a)
			if who:
				if SKILLS[m.b] == Footballer.THIEF:
					c.wake(m.side, who, Footballer.THIEF, 2.2, .5, c.minute + 15)
				else:
					_skill(m.side, who, SKILLS[m.b])
		"talk":
			word = m.text
			if m.text == "kickoff":
				c.resting = false
			if m.text == "foul" and m.side >= 0:
				c.sides[m.side].fouls += 1
			news.append({"k": "talk", "what": m.text, "side": m.side, "a": man.get(m.a), "b": man.get(m.b), "x": m.x})
		"end":
			while c.minute < c.length and not pens:                             # the last seconds of the model
				c.play()
			over = true
			news.append({"k": "end"})
		"replay":
			news.append({"k": "replay"})
		"lift":
			news.append({"k": "lift", "side": m.side})


## after a cut: who of the 22 is somebody else now?
func _who_is_on() -> void:
	for i in 22:
		var p: Footballer = man.get(core.man(i).id)
		if p and p != shown[i]:
			news.append({"k": "in", "i": i, "in": p, "out": shown[i]})
			shown[i] = p
			corner_men()


# ---------------------------------------------------------------- what the manager does
func me() -> Contest.Eleven:
	return c.sides[mine]


## how many men he may still change now, and why not
func changes() -> int:
	return c.left(mine)


func no_change() -> String:
	return "No changes left" if me().changes <= 0 else "You have stopped the match three times. At half time you may still change men" if half == 1 else "Your three stops for changes are used"


func swap(j: int, p: Footballer) -> bool:
	var before := c.events.size()
	if not c.swap(mine, j, p):
		return false
	if _told == before:                                                      # he knows about it, nobody has to tell him
		_told = c.events.size()
	core.change(mine, j, values(p, me().energy[j]))
	orders()
	return true


## their energy has changed: the 3D match runs with the new legs
func legs() -> void:
	for j in 11:
		if me().on[j]:
			core.set_values(mine, j, values(me().on[j], me().energy[j]))


## the sliders have moved
func sliders() -> void:
	core.set_tactic(mine, me().plan.values())
	core.set_calls(mine, Array(me().plan.calls))
	c.stale = true


## something he calls from the bench: k = which of the things of Plan.CALLS, way = what he wants there, 0 = nothing special
func call_out(k: int, way: int) -> void:
	me().plan.calls[k] = way
	sliders()


## another formation, or men who change places: on = the eleven as they should stand
func arrange(shape: String, on: Array, own := []) -> void:
	var s := me()
	var e := {}
	for j in 11:
		if s.on[j]:
			e[s.on[j]] = s.energy[j]
	if shape == Plan.OWN:
		s.plan.shape = shape
		s.plan.own = own.duplicate(true)
		core.set_places(mine, s.plan.places())
	elif s.plan.shape != shape:
		s.plan.shape = shape
		core.set_formation(mine, shape)
	for j in 11:
		var p: Footballer = on[j]
		if p != s.on[j]:
			s.on[j] = p
			if p:
				s.energy[j] = e.get(p, p.energy)
				core.change(mine, j, values(p, s.energy[j]))
	c.stale = true


func second_half() -> void:
	c.resting = false
	core.hold_half(false)


## he does not want to see the rest
func skip() -> void:
	c.sides[mine].auto = true
	c.sides[mine].hand = false
	c.live = false                                                           # from here on the model plays alone, with its own dice
	c.finish()
	core.finish()
	shoot = c.pens.duplicate()
	score = Vector2i(c.sides[0].goals, c.sides[1].goals)
	over = true


## the numbers of the match as far as the picture is
func numbers() -> Array:
	var a := [c.numbers(0), c.numbers(1)]
	for i in 2:
		a[i][0] = score[i]
	return a
