class_name Plan extends RefCounted
## Formation, the five sliders, the eleven and the bench.
## the places in the order of the match code: position, and where it stands on the board (percent; to the right is forward)
const SHAPES := {
	"4-3-3": [[0, 7, 50], [1, 26, 86], [2, 22, 63], [2, 22, 37], [3, 26, 14], [4, 44, 50], [5, 57, 72], [5, 59, 29], [7, 80, 85], [9, 87, 50], [8, 80, 15]],
	"4-2-3-1": [[0, 7, 50], [1, 26, 86], [2, 22, 63], [2, 22, 37], [3, 26, 14], [4, 43, 64], [5, 43, 36], [6, 64, 50], [7, 74, 85], [9, 87, 50], [8, 74, 15]],
	"4-4-2": [[0, 7, 50], [1, 26, 86], [2, 22, 63], [2, 22, 37], [3, 26, 14], [4, 46, 63], [5, 46, 37], [9, 84, 36], [7, 56, 86], [9, 84, 64], [8, 56, 14]],
	"3-5-2": [[0, 7, 50], [1, 48, 88], [2, 23, 74], [2, 20, 50], [2, 23, 26], [4, 42, 50], [5, 59, 68], [5, 59, 32], [3, 48, 12], [9, 85, 64], [9, 85, 36]],
	"5-3-2": [[0, 7, 50], [1, 30, 88], [2, 22, 72], [2, 19, 50], [2, 22, 28], [4, 43, 50], [5, 59, 70], [5, 59, 30], [3, 30, 12], [9, 85, 64], [9, 85, 36]],
	"3-4-3": [[0, 7, 50], [1, 47, 88], [2, 23, 74], [2, 20, 50], [2, 23, 26], [4, 45, 63], [5, 45, 37], [3, 47, 12], [7, 79, 83], [9, 87, 50], [8, 79, 17]]}
## what a formation is good and bad at beside the 4-3-3: points of attack, midfield, defence. None is best for everybody.
const LEANS := {"4-3-3": [.0, .0, .0], "4-2-3-1": [.4, .3, -.6], "4-4-2": [1.3, -1.1, .1], "3-5-2": [.3, 1.2, -1.9], "5-3-2": [-1.9, .4, 1.8], "3-4-3": [2.0, -.4, -1.9]}
const NAMES := ["4-3-3", "4-2-3-1", "4-4-2", "3-5-2", "5-3-2", "3-4-3"]
const SLIDERS := [["Attitude", "Defend", "Attack"], ["Pressing", "Wait", "Hunt"], ["Tempo", "Calm", "Fast"], ["Width", "Narrow", "Wide"], ["Back line", "Deep", "High"]]
## what each position gives to attack, midfield and defence
const GIVES := [[.0, .0, .0], [.26, .35, .78], [.05, .06, 1.0], [.26, .35, .78], [.15, .92, .62], [.45, 1.0, .30], [.80, .78, .10], [.85, .40, .14], [.85, .40, .14], [1.0, .12, .03]]

var shape := "4-3-3"
var v := PackedFloat32Array([.5, .5, .5, .5, .5])                            # attitude, pressing, tempo, width, back line
var xi: Array[Footballer] = []
var bench: Array[Footballer] = []
const TAKES := 6
var takes: Array = [null, null, null, null, null, null]                      # who takes penalties, close free kicks, corners from the left and from the right, far free kicks, and the captain; null = the best man for it
var known := {"4-3-3": 80.0}                                                 # how well the team knows a formation: 0 to 100


const OWN := "Own"
var own: Array = []                                                          # his own formation: eleven places like those above, wherever he has put the men


func places() -> Array:
	return own if shape == OWN and own.size() == 11 else SHAPES.get(shape, SHAPES["4-3-3"])


## what a man plays who stands here (percent of the pitch, to the right is forward)
static func zone(x: float, y: float) -> int:
	if x < 35:
		return 1 if y > 77 else 3 if y < 23 else 2
	if x < 52:
		return 1 if y > 78 else 3 if y < 22 else 4
	if x < 70:
		return 7 if y > 76 else 8 if y < 24 else 5 if x < 62 else 6
	return 7 if y > 68 else 8 if y < 32 else 6 if x < 75 else 9


## one man goes to another place on the pitch: from now on it is his own formation
func put(i: int, x: float, y: float) -> void:
	if i < 1 or i > 10:
		return
	var now_ := places().map(func(q): return [q[0], float(q[1]), float(q[2])])
	x = clampf(x, 12, 92)
	y = clampf(y, 6, 94)
	now_[i] = [Plan.zone(x, y), x, y]
	if shape != OWN:                                                         # they know most of it already
		known[OWN] = maxf(known.get(OWN, 0.0), known.get(shape, 0.0) * .8)
	own = now_
	shape = OWN


## 4-2-3-1, counted from the back
func label() -> String:
	if shape != OWN:
		return shape
	var n := [0, 0, 0, 0]
	for i in range(1, 11):
		var q: Array = places()[i]
		n[0 if q[1] < 35 else 1 if q[1] < 52 else 2 if q[1] < 72 else 3] += 1
	return "-".join(n.filter(func(k): return k > 0).map(func(k): return str(k)))


## what an own formation is good and bad at: how many men work in attack, midfield and defence, beside a 4-3-3. Whoever leaves the back open pays for it
func leans() -> Array:
	if shape != OWN:
		return LEANS.get(shape, [.0, .0, .0])
	var a := [.0, .0, .0]
	var b := [.0, .0, .0]
	for i in range(1, 11):
		for k in 3:
			a[k] += GIVES[places()[i][0]][k]
			b[k] += GIVES[SHAPES["4-3-3"][i][0]][k]
	var out := []
	for k in 3:
		var x := log(maxf(.05, a[k] / b[k]))
		out.append(clampf(x * (13.0 if x < 0 else 5.0), -28, 3.5))
	# the two sides of the pitch: nobody on one of them is a hole
	for side: float in [-1.0, 1.0]:
		var wide_ := 0
		for i in range(1, 11):
			if (float(places()[i][2]) - 50) * side > 18:
				wide_ += 1
		if wide_ == 0:
			out[2] -= 3.0
			out[1] -= 1.5
	return out


## what he can ask of one man: [name, sign, what it means, who can do it]
const JOBS := [["His position", "shape", "Plays his place as the team does", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]],
	["Mark a man", "aim", "Sticks to one opponent wherever he goes", [1, 2, 3, 4, 5]],
	["Track back", "deep", "Runs back with his full back. Costs energy", [4, 5, 6, 7, 8, 9]],
	["Go forward", "press", "Joins every attack, and leaves a gap", [1, 2, 3, 4, 5]],
	["Hold his place", "hold", "Stays behind the ball when others go", [1, 2, 3, 4, 5]],
	["Stay up front", "arrow", "Waits for the counter. Saves energy", [6, 7, 8, 9]],
	["Free role", "ways", "Goes where the gaps are. For good dribblers", [5, 6, 7, 8, 9]]]
enum {PLACE, MARK, TRACK, FORWARD, HOLD, STAY, FREE_ROLE}
var jobs := {}                                                               # man's id: [job, id of the man he marks or -1]
var later: Array = []                                                        # planned changes: [minute, id who comes on, id who goes off, when: 0 always, 1 behind, 2 level, 3 ahead]


func job(p: Footballer) -> int:
	return int(jobs[p.id][0]) if p and jobs.has(p.id) else PLACE


func give(p: Footballer, what: int, whom := -1) -> void:
	if what == PLACE:
		jobs.erase(p.id)
	else:
		jobs[p.id] = [what, whom]


## who has come to another place drops a task that this place does not know
func fitting() -> void:
	var at := places()
	for i in mini(11, xi.size()):
		if xi[i] and not JOBS[job(xi[i])][3].has(at[i][0]):
			give(xi[i], PLACE)


static func want(p: Footballer, place: int, today: int, care: float) -> float:
	if not p.can_play(today):
		return -99.0 + p.rating * .01
	var e := p.energy
	return p.at(place) * lerpf(1.0, Footballer.tired(e), care) - maxf(0, 66 - e) * .12 * care


## the best eleven for this formation and nine for the bench. care = how much tired legs count
func pick(men: Array[Footballer], today: int, care := 1.0) -> void:
	var slots: Array = places()
	var n := men.size()
	# how good every man is in every place that is needed, worked out once
	var need := PackedInt32Array()
	need.resize(11)
	var w: Array[PackedFloat32Array] = []
	w.resize(10)
	for i in 11:
		var place: int = slots[i][0]
		need[i] = place
		if w[place].is_empty():
			var row := PackedFloat32Array()
			row.resize(n)
			for k in n:
				row[k] = Plan.want(men[k], place, today, care)
			w[place] = row
	var free := PackedByteArray()
	free.resize(n)
	free.fill(1)
	var who := PackedInt32Array()
	who.resize(11)
	for i: int in [0, 9, 2, 3, 1, 4, 5, 6, 7, 8, 10]:
		var row := w[need[i]]
		var best := -1
		var most := -INF
		for k in n:
			if free[k] and row[k] > most and (men[k].pos == 0) == (need[i] == 0):
				most = row[k]
				best = k
		if best < 0:                                                         # nobody of his kind is left
			for k in n:
				if free[k]:
					best = k
					break
		who[i] = best
		if best >= 0:
			free[best] = 0
	# two men change places, or one from outside comes in, as long as it gets better
	for turn in 3:
		var better := false
		for i in range(1, 11):
			if who[i] < 0:
				continue
			var a := w[need[i]]
			for j in range(i + 1, 11):
				if need[i] == need[j] or who[j] < 0:
					continue
				var b := w[need[j]]
				if a[who[j]] + b[who[i]] > a[who[i]] + b[who[j]] + .05:
					var x := who[i]
					who[i] = who[j]
					who[j] = x
					better = true
			var now := a[who[i]]
			var best := -1
			for k in n:
				if free[k] and a[k] > now + .05 and men[k].pos != 0:
					now = a[k]
					best = k
			if best >= 0:
				free[who[i]] = 1
				free[best] = 0
				who[i] = best
				better = true
		if not better:
			break
	xi.resize(11)
	for i in 11:
		xi[i] = men[who[i]] if who[i] >= 0 else null
	var left := []
	for k in n:
		if free[k]:
			left.append(men[k])
	fill_bench(left, today)


func fill_bench(left: Array, today: int) -> void:
	bench.clear()
	var ready := []
	for p: Footballer in left:
		if p.can_play(today):
			ready.append([p.rating * Footballer.tired(p.energy), p])
	ready.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
	var line := [0, 0, 0, 0]                                                 # one keeper, two for every line, then the best
	for x: Array in ready:
		var p: Footballer = x[1]
		@warning_ignore("integer_division")
		var k := (p.pos + 2) / 3 if p.pos else 0
		k = mini(k, 3)
		if line[k] < (2 if k else 1):
			line[k] += 1
			bench.append(p)
	for x: Array in ready:
		if bench.size() >= 9:
			break
		if not bench.has(x[1]) and x[1].pos != 0:
			bench.append(x[1])


## throws out who cannot play and puts the best man for the place in; says whether anything changed
func repair(men: Array[Footballer], today: int) -> bool:
	var changed := false
	if xi.size() != 11:
		pick(men, today)
		return true
	for i in 11:
		if xi[i] == null or not men.has(xi[i]) or not xi[i].can_play(today):
			var place: int = places()[i][0]
			var best: Footballer = null
			var most := -INF
			for p in men:
				if xi.has(p) or (p.pos == 0) != (place == 0):
					continue
				var w := Plan.want(p, place, today, 1.0)
				if w > most:
					most = w
					best = p
			if best:
				xi[i] = best
				changed = true
	var keep := bench.filter(func(p: Footballer): return men.has(p) and p.can_play(today) and not xi.has(p))
	if keep.size() < mini(9, men.size() - 11):
		var left := men.filter(func(p: Footballer): return not xi.has(p))
		var had := bench.duplicate()
		fill_bench(left, today)
		for p: Footballer in had:
			if keep.has(p) and not bench.has(p) and bench.size() > 1:
				bench[bench.size() - 1] = p
		changed = true
	return changed


## the other formation: every man goes to the place that suits him best
func reshape(to: String, today: int) -> void:
	shape = to
	var men: Array[Footballer] = []
	for p in xi:
		if p:
			men.append(p)
	var spare := bench.duplicate()
	pick(men, today, 0.0)
	bench = spare


## all but the men: what a saved strategy holds
func kept(name_: String) -> Dictionary:
	return {"name": name_, "shape": shape, "own": own.duplicate(true), "v": v.duplicate(), "calls": calls.duplicate()}


func back_to(d: Dictionary) -> void:
	shape = d.shape
	own = d.own.duplicate(true)
	v = d.v.duplicate()
	calls = d.calls.duplicate()


## who takes it: the man he has named, if he is on the pitch, or the best of the others
func taker(kind: int, on: Array = xi, not_these := []) -> Footballer:
	if takes.size() <= kind:
		takes.resize(TAKES)
	if takes[kind] and on.has(takes[kind]) and not not_these.has(takes[kind]):
		return takes[kind]
	var best: Footballer = null
	for p: Footballer in on:
		if p and (p.pos != 0 or kind == 5) and not not_these.has(p) and (best == null or p.dead_ball(kind) > best.dead_ball(kind)):
			best = p
	return best


## attack, midfield, defence, goal of the men on the pitch. on: null where a man is missing
func numbers(on: Array = xi, tired := true) -> PackedFloat32Array:
	var a := 0.0
	var m := 0.0
	var d := 0.0
	var wa := 0.0
	var wm := 0.0
	var wd := 0.0
	var g := 40.0
	var slots: Array = places()
	for i in 11:
		var place: int = slots[i][0]
		var p: Footballer = on[i]
		if place == 0:
			g = (p.at(0) + p.lift) * (p.fresh() if tired else 1.0) if p else 25.0
			continue
		var k: Array = GIVES[place]
		wa += k[0]
		wm += k[1]
		wd += k[2]
		if p == null:                                                        # a man short: the others cover a part of his work
			a += k[0] * 22
			m += k[1] * 22
			d += k[2] * 22
			continue
		var r := (p.at(place) + p.lift) * (p.fresh() if tired else 1.0)
		a += k[0] * r
		m += k[1] * r
		d += k[2] * r
	var k: Array = leans()
	var strange := (1.0 - clampf(known.get(shape, 0.0), 0, 100) * .01) * 2.6 + (1.0 - Plan.together(on)) * 5.0  # a formation the team has not trained, and men who do not know each other
	return PackedFloat32Array([a / wa + k[0] - strange, m / wm + k[1] - strange, d / wd + k[2] - strange, g])


## how well these men know each other, 0 to 1. One stranger is felt, five are a problem
static func together(on: Array) -> float:
	var sum := 0.0
	var least := 1.0
	var n := 0
	for p: Footballer in on:
		if p:
			sum += p.settled
			least = minf(least, p.settled)
			n += 1
	return sum / n * .9 + least * .1 if n else 1.0


## teamwork as the pages show it, 0 to 100: the formation and the men
func unity() -> float:
	return clampf(known.get(shape, 0.0), 0, 100) * Plan.together(xi)


## during a match: the same men, each goes to the nearest place of another formation
func turn_to(target: String) -> void:
	var was: Array = places().duplicate(true)
	var free: Array = range(1, 11)
	var new_: Array = was.duplicate(true)
	var pairs := []
	for i in range(1, 11):
		for k in range(1, 11):
			var q: Array = SHAPES[target][k]
			pairs.append([absf(was[i][1] - q[1]) + absf(was[i][2] - q[2]) * .6 + (0 if was[i][0] == q[0] else 6), i, k])
	pairs.sort_custom(func(x, y): return x[0] < y[0])
	var done := {}
	for x: Array in pairs:
		if not done.has(x[1]) and free.has(x[2]):
			done[x[1]] = true
			free.erase(x[2])
			new_[x[1]] = SHAPES[target][x[2]].duplicate()
	known[OWN] = 78.0
	own = new_
	shape = OWN


static func one(p: PackedFloat32Array) -> float:
	return p[0] * .33 + p[1] * .27 + p[2] * .29 + p[3] * .11


func t(i: int) -> float:
	return (now(i) - .5) * 2.0


## what he can call, before a match or from the bench. One choice of each of the five, and all five work together: [what it is about, [name, sign, what it does to the sliders]]
const CALLS := [
	["Passes", [["Mixed", "mixed", []], ["Short passes", "short", [.0, .0, -.04, -.05, .0]], ["Long balls", "long", [.0, .0, .14, .0, .0]]]],
	["Attack through", [["Anywhere", "ways", []], ["The left", "left", []], ["The middle", "middle", [.0, .0, .0, -.22, .0]], ["The right", "right", []], ["Both wings", "wide", [.0, .0, .0, .36, .0]]]],
	["With the ball", [["Normal", "ball", []], ["Keep it", "hold", [-.03, .0, -.30, .0, .0]], ["Quick counter", "counter", [-.06, -.05, .24, .0, -.10]]]],
	["Without the ball", [["Normal", "shape", []], ["Press high", "press", [.0, .36, .05, .0, .08]], ["Stand deep", "deep", [-.10, -.22, .0, -.06, -.34]]]],
	["Shooting", [["Normal", "aim", []], ["On sight", "shoot", [.0, .0, .06, .0, .0]], ["Good chances", "patient", [.0, .0, -.05, .0, .0]]]],
	# the tactical options: they stand on a page of their own. The first of each is how a team plays that has been told nothing
	["Positioning", [["Keep formation", "shape", []], ["Flexible", "ways", []]]],
	["Support range", [["Medium", "short", []], ["Short", "short", []], ["Long", "long", []]]],
	["Numbers in attack", [["Medium", "ball", []], ["Few", "deep", []], ["Many", "press", []]]],
	["Short corners", [["Off", "aim", []], ["On", "short", []]]],
	["Where to win the ball", [["Anywhere", "ways", []], ["Middle", "middle", []], ["Wide", "wide", []]]],
	["Compactness", [["Medium", "shape", []], ["Tight", "hold", []], ["Loose", "wide", []]]],
	["Numbers in defence", [["Medium", "shape", []], ["Few", "press", []], ["Many", "deep", []]]],
	["Offside trap", [["Off", "shape", []], ["On", "press", []]]]]
enum {PASSES, THROUGH, BALL, WITHOUT, SHOTS, FREEDOM, RANGE, FORWARDS, CORNERS, WIN, TIGHT, BACKS, TRAP}
const NOTHING := [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
var calls := PackedInt32Array(NOTHING):
	set(x):                                                                  # an old save, or a list with the first five: the rest is as it was
		calls = x
		if calls.size() != NOTHING.size():
			calls.resize(NOTHING.size())
const LINES := [.22, .5, .78]                                                # the back line as an option: deep, normal, high
const LINE_NAMES := ["Deep", "Normal", "High"]
var base := []                                                               # another manager's own idea of football: [calls, sliders]. He does not throw it away for every little thing


## a slider with his calls on top
func now(i: int) -> float:
	var x := v[i]
	for k in FREEDOM:
		var does: Array = CALLS[k][1][calls[k]][2]
		if not does.is_empty():
			x += does[i]
	return clampf(x, 0, 1)


func values() -> Array:
	return range(5).map(now)


## the five sliders in two or three words
func style() -> String:
	if v[1] > .62 and v[4] > .52:
		return "High press"
	if v[0] < .44 and v[2] > .54:
		return "Counter-attack"
	if v[0] > .66:
		return "All attack"
	if v[0] < .36:
		return "Sits deep"
	if v[2] < .41:
		return "Keeps the ball"
	if v[3] > .61:
		return "Down the wings"
	if v[3] < .39:
		return "Through the middle"
	if v[2] > .61:
		return "Quick and direct"
	return "Balanced"


## how he plays, in the words a scout would use: at most three things
func words() -> String:
	var out := []
	if t(1) > .3:
		out.append("high press")
	elif t(1) < -.3:
		out.append("wait for the ball")
	if t(4) < -.3:
		out.append("deep line")
	elif t(4) > .3:
		out.append("high line")
	for k in [0, 2, 1]:
		if calls[k]:
			out.append([["", "short passes", "long balls"], ["", "down the left", "through the middle", "down the right", "down both wings"], [], ["", "keep the ball", "quick counters"]][{0: 0, 1: 1, 2: 3}[k]][calls[k]])
	if t(3) > .3 and not calls[1]:
		out.append("wide")
	elif t(3) < -.3 and not calls[1]:
		out.append("narrow")
	for q: Array in [[TRAP, 1, "offside trap"], [FORWARDS, 2, "many men forward"], [BACKS, 2, "many men behind the ball"], [TIGHT, 1, "tight together"], [WIN, 1, "closes the middle"], [WIN, 2, "closes the wings"], [FREEDOM, 1, "men change places"]]:
		if calls[q[0]] == q[1] and out.size() < 3:
			out.append(q[2])
	if out.is_empty():
		out.append("all attack" if t(0) > .4 else "careful" if t(0) < -.4 else "nothing special")
	return ", ".join(out.slice(0, 3))


## energy a man of 27 with ordinary stamina leaves on the pitch in 90 minutes
func burns() -> float:
	return 36.0 * (1.0 + t(1) * .19 + t(2) * .09 + t(0) * .04 + extra(3))


## what the tactical options give and take whoever the opponent is: 0 our goals, 1 the ball, 2 their goals (both as a power of e), 3 energy
func extra(k: int) -> float:
	var x := 0.0
	for q: Array in [[FORWARDS, 1, [-.080, .0, -.078, -.03]], [FORWARDS, 2, [.085, .0, .083, .03]], [BACKS, 1, [.060, .0, .062, -.02]], [BACKS, 2, [-.072, .0, -.075, .02]],
		[TIGHT, 1, [-.012, .8, -.014, .03]], [TIGHT, 2, [.014, -.8, .016, -.02]], [FREEDOM, 1, [.024, .4, .026, .025]], [RANGE, 1, [-.004, 1.2, -.004, .01]], [RANGE, 2, [.004, -1.2, .004, .0]]]:
		if calls[q[0]] == q[1]:
			x += q[2][k]
	return x


## the back line as one of three
func line_() -> int:
	return 0 if v[4] < .38 else 2 if v[4] > .62 else 1


## one sentence about how the options go together: what bites most comes first
func advice() -> String:
	if calls[TRAP] == 1 and now(4) < .42:
		return "An offside trap needs a high line. Yours stands deep, so forwards run through it."
	if calls[FORWARDS] == 2 and calls[BACKS] == 1:
		return "Many forward and few behind: goals at both ends. Good when you are behind, risky when you lead."
	if calls[FORWARDS] == 2 and now(4) < .42:
		return "Many men forward and a deep line leave a hole in the middle. Bring the lines closer, or send fewer men up."
	if calls[FORWARDS] == 1 and calls[BACKS] == 2:
		return "Almost everybody stays behind the ball. Hard to beat, and you will hardly score."
	if calls[TIGHT] == 1 and calls[WIN] == 2:
		return "Tight together and winning the ball on the wings do not fit: nobody is out there."
	if calls[TIGHT] == 2 and calls[WIN] == 1:
		return "Loose lines leave room in the middle, just where you want to win the ball."
	if calls[RANGE] == 1 and calls[PASSES] == 2:
		return "Your men come close and you ask for long balls. Take a long support range, or short passes."
	if calls[RANGE] == 2 and calls[PASSES] == 1:
		return "Your men stand far apart and you ask for short passes. Take a short support range."
	if calls[FREEDOM] == 1 and known.get(shape, 0.0) < 60:
		return "The team does not know this formation well yet. If they leave their places now, they get lost."
	if calls[TRAP] == 1:
		return "The trap works against slow forwards. Quick ones only need to get it right once."
	if calls[FORWARDS] == 2:
		return "More men in their box, and more grass behind them for a counter."
	if calls[BACKS] == 2:
		return "Many men behind the ball: fewer goals against you, and longer ways to their goal."
	if now(1) > .68 and now(4) < .4:
		return "You hunt in front and stand deep behind. They play in the hole between."
	return "Nothing here works against itself. Look at what the next opponent does well."


## the same four numbers with what the sliders do to them: attack, midfield, defence, energy used. For the tactics page; one point here is one point of rating.
func shown() -> PackedFloat32Array:
	var n := numbers()
	n[0] += (.17 * t(0) + .05 * t(2) + .085 * t(1) + .03 * t(4)) / .0285
	n[1] += (2.6 * t(1) - 2.0 * t(2) + 1.6 * t(4)) / 1.25
	n[2] -= (.15 * t(0) + .05 * t(2) - .02 * t(1) + .045 * t(4)) / .0205
	n[0] += extra(0) / .0285
	n[1] += extra(1)
	n[2] -= extra(2) / .0205
	n[3] = burns()
	return n
