class_name Footballer extends RefCounted
## One player: what he can do, how he is, what he earns.
enum {GK, RB, CB, LB, DM, CM, AM, RW, LW, ST}
enum {PACE, SHOOT, PASS, DRIB, DEF, STR, HEAD, KEEP, STAM}
const POS := ["GK", "RB", "CB", "LB", "DM", "CM", "AM", "RW", "LW", "ST"]
const PLACE := ["Goalkeeper", "Right back", "Centre back", "Left back", "Holding midfield", "Midfield", "Attacking midfield", "Right wing", "Left wing", "Striker"]
const SKILLS := ["Pace", "Shooting", "Passing", "Dribbling", "Defending", "Strength", "Heading", "Keeping", "Stamina"]
## how much each skill counts in each position
const WEIGH := [
	[.04, .0, .06, .0, .0, .07, .0, .83],
	[.24, .0, .18, .14, .32, .08, .04, .0],
	[.10, .0, .08, .0, .46, .18, .18, .0],
	[.24, .0, .18, .14, .32, .08, .04, .0],
	[.07, .06, .28, .10, .35, .14, .0, .0],
	[.07, .13, .36, .20, .16, .08, .0, .0],
	[.12, .22, .32, .30, .0, .04, .0, .0],
	[.28, .20, .18, .32, .02, .0, .0, .0],
	[.28, .20, .18, .32, .02, .0, .0, .0],
	[.18, .42, .04, .13, .0, .10, .13, .0]]
## a typical man of each position: his skills beside his rating
const SHAPE := [
	[-34, -58, -20, -42, -52, -6, -46, 3, -4],
	[3, -20, -3, -3, 0, -6, -11, -62, 3],
	[-8, -35, -12, -20, 3, 4, 4, -60, -2],
	[3, -20, -3, -3, 0, -6, -11, -62, 3],
	[-7, -13, 1, -4, 1, 4, -5, -62, 4],
	[-5, -6, 3, 1, -9, -5, -12, -62, 5],
	[-2, -1, 2, 3, -29, -13, -19, -62, 0],
	[5, -4, -4, 4, -33, -13, -23, -62, 1],
	[5, -4, -4, 4, -33, -13, -23, -62, 1],
	[0, 3, -10, -2, -43, 1, 0, -62, -3]]
## how strange a position is for a man of another one: points lost, on top of the skills he lacks there. Rows: he is; columns: he plays.
const STRANGE := [
	[0, 30, 30, 30, 30, 30, 30, 30, 30, 30],
	[30, 0, 3, 3, 4, 5, 7, 4, 6, 9],
	[30, 3, 0, 3, 3, 6, 9, 9, 9, 9],
	[30, 3, 3, 0, 4, 5, 7, 6, 4, 9],
	[30, 4, 3, 4, 0, 1, 4, 7, 7, 9],
	[30, 5, 6, 5, 1, 0, 1.5, 4, 4, 7],
	[30, 7, 9, 7, 4, 1.5, 0, 2, 2, 3],
	[30, 4, 9, 6, 7, 4, 2, 0, 1.5, 3],
	[30, 6, 9, 4, 7, 4, 2, 1.5, 0, 3],
	[30, 9, 9, 9, 9, 7, 3, 3, 3, 0]]

var id := 0
var name := ""
var born := 0
var nation := 0
var pos := CM
var also := PackedInt32Array()
var cm := 0
var num := 0
var s := PackedFloat32Array()                                                # the nine skills
var top := 0.0                                                               # what he may reach
var rating := 0.0
var club := -1
var energy := 92.0
var mood := 70.0
var settled := 1.0                                                           # how well he and the others know each other: .2 on his first day, 1 after ten matches
var form := 0.0                                                              # about -1.5 to 1.5
var hurt := 0                                                                # back on this day
var what := ""                                                               # what he has
var banned := 0                                                              # matches
var yellows := 0
var until := 0                                                               # last day of the contract
var wage := 0                                                                # euros a week
var bonus := 0                                                               # euros for a win
var clause := 0.0                                                           # for how much he may always leave, 0 = never; only his own club's men have it here, see Deal
var owed := []                                                               # [club, share]: who gets a part when he is sold
var apps := 0
var goals := 0
var helps := 0
var cups := 0                                                                # matches in cups and in Europe, and goals there; the league counts its own
var cup_goals := 0
var per := {}                                                                # and what he did in each of them: {the cup's name: [matches, goals, assists]}
var marks := 0.0                                                             # sum of the marks of this season
var played := 0                                                              # matches with a mark
var sale := false
var looks := ""                                                              # for the best-known men: skin, hair, style (see tools/facts.txt)
var old := []                                                                # seasons before: [year, club's short name, matches, goals, rating]
var _at := PackedFloat32Array()
var _own := PackedInt32Array()                                               # his special skills
var _seen := false
var _bend := PackedFloat32Array()                                          # see Traits: both are always the same for him and are not saved
var _bend_pos := -1
var _char := PackedInt32Array()


## special skills: name, what it does, for which positions, which skill it needs and how much of it
const KNACKS := [
	["Finisher", "Scores more often from close in", [6, 7, 8, 9], SHOOT, 80],
	["Long shot", "Dangerous from outside the box", [4, 5, 6, 7, 8, 9], SHOOT, 76],
	["Header", "Wins more high balls at both ends", [2, 4, 9], HEAD, 80],
	["Through ball", "The team makes more chances", [4, 5, 6, 7, 8], PASS, 80],
	["Ball winner", "The others make fewer chances", [1, 2, 3, 4, 5], DEF, 80],
	["Engine", "Loses less energy in a match", [1, 2, 3, 4, 5, 6, 7, 8, 9], STAM, 82],
	["Leader", "Lifts the team when it is behind", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], STR, 70],
	["Dead ball", "Better penalties, free kicks and corners", [1, 3, 5, 6, 7, 8, 9], PASS, 76],
	["Safe hands", "Harder to beat, also from the spot", [0], KEEP, 80],
	["Speedster", "Runs in behind a high line", [1, 3, 6, 7, 8, 9], PACE, 84],
	# from here on: skills that wake up when something happens in the match
	["Goal rush", "Finds the ball in the box. Each goal gives energy and brings the next one closer", [4, 5, 6, 7, 8, 9], SHOOT, 68],
	["Shot hungry", "Shoots more often, and each shot gives him energy", [5, 6, 7, 8, 9], SHOOT, 66],
	["Brick wall", "Every save gives him energy and lifts him", [0], KEEP, 68],
	["Ball thief", "Every ball he wins gives him energy", [1, 2, 3, 4, 5], DEF, 68],
	["Heartbeat", "Gets energy back while the team keeps the ball", [1, 2, 3, 4, 5, 6], PASS, 70],
	["Super sub", "Fresh and strong for 25 minutes when he comes on", [1, 2, 3, 4, 5, 6, 7, 8, 9], PACE, 62],
	["Shadow", "Marking a man and tracking back cost him far less", [1, 2, 3, 4, 5, 7, 8], STAM, 70],
	["Quick starter", "At his best in the first 20 minutes", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], STR, 55],
	["Late hero", "At his best in the last 20 minutes", [1, 2, 3, 4, 5, 6, 7, 8, 9], STAM, 68],
	["Fighter", "Stronger as long as the team is behind", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], STR, 62],
	["Cup man", "Stronger in every cup match", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], STR, 58],
	["Giant killer", "Stronger against a better team", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], STR, 58],
	["Countryman", "Stronger with men of his country beside him", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], STR, 50]]
enum {FINISH, LONG, AIR, THROUGH, WINNER, ENGINE, LEADER, STILL, HANDS, SPEED, RUSH, HUNGRY, WALL, THIEF, BEAT, SUB, SHADOW, START, LATE, FIGHT, CUP, GIANT, LAND}
const ALWAYS := 10                                                           # so many of them work all the time
const MOST := 4                                                              # nobody has more than four
const TOP := 10                                                              # levels
var _level := {}                                                             # skill: 1 to 10. Who has nothing here is at 3, an ordinary professional
var lift := 0.0                                                              # only during a match: points of rating that his skills give him now


## up to three. What he brings with him comes from his numbers and never changes; the rest he learns
func knacks() -> PackedInt32Array:
	if not _seen:
		_seen = true
		var some := []
		for k in ALWAYS:
			if may_learn(k) and hash([id, k, "own"]) % 100 < 42:
				some.append([s[KNACKS[k][3]] - float(KNACKS[k][4]) + (hash([id, k]) % 60) * .1, k])
		some.sort_custom(func(a, b): return a[0] > b[0])
		for x: Array in some.slice(0, 2):
			_own.append(x[1])
		some.clear()                                                         # and one of the others, for every third man
		for k in range(ALWAYS, KNACKS.size()):
			if may_learn(k) and hash([id, k, "wakes"]) % 100 < 5:
				some.append([hash([id, k]) % 60, k])
		some.sort_custom(func(a, b): return a[0] > b[0])
		if not some.is_empty():
			_own.append(some[0][1])
	return _own


func level(k: int) -> int:
	return int(_level.get(k, 3))


## how strong the skill is: 1 at level 3, 0 for who does not have it
func force(k: int) -> float:
	return .70 + .10 * level(k) if has(k) else 0.0


func has(k: int) -> bool:
	return knacks().has(k)


func may_learn(k: int) -> bool:
	return KNACKS[k][2].has(pos) and s[KNACKS[k][3]] >= KNACKS[k][4]


## first skills: his rating, the shape of his position, his height and some luck that is always the same for him
func shape(r: float) -> void:
	var dice := RandomNumberGenerator.new()
	dice.seed = hash(id)
	s.resize(9)
	var o: Array = SHAPE[pos]
	var tall := (cm - 182) / 6.0 if cm > 0 else 0.0
	for i in 9:
		s[i] = r + o[i] + dice.randfn(0, 4.2)
	s[STAM] = 76 + o[STAM] * 1.3 + dice.randfn(0, 6)
	s[HEAD] += tall * 3.5
	s[STR] += tall * 2.5
	s[PACE] -= tall * 1.8
	fit(r)


## moves the skills that count for him so that they make this rating
func fit(r: float) -> void:
	var w: Array = WEIGH[pos]
	for k in 5:
		var now := 0.0
		for i in 8:
			now += w[i] * s[i]
		if absf(r - now) < 0.02:
			break
		for i in 8:
			if w[i] > 0:
				s[i] = clampf(s[i] + r - now, 12, 98)
	for i in 9:
		s[i] = clampf(s[i], 8, 98)
	settle()


## call after every change of a skill
func settle() -> void:
	_at = PackedFloat32Array()
	var w: Array = WEIGH[pos]
	var r := 0.0
	for i in 8:
		r += w[i] * s[i]
	rating = r


## how good he is in a position
func at(p: int) -> float:
	if p == pos:
		return rating
	if _at.is_empty():
		_at.resize(10)
		for q in 10:
			var w: Array = WEIGH[q]
			var r := 0.0
			for i in 8:
				r += w[i] * s[i]
			_at[q] = r - (1.0 if also.has(q) else float(STRANGE[pos][q]))
			if q != pos:
				_at[q] = minf(_at[q], rating - .5)
	return _at[p]


## a dead ball: 0 a penalty, 1 a free kick at the goal, 2 a corner from the left, 3 from the right, 4 a free kick from far out, 5 how good a captain he is. Shooting or passing, and something of his own that never changes
func dead_ball(kind: int) -> float:
	var own := (hash([id, kind]) % 1000) / 1000.0 * 2.0 - 1.0 + .8 * force(STILL)
	match kind:
		0: return .78 * Traits.at(self, SHOOT, Traits.COMPOSED, Traits.FINISHING) + .22 * s[PASS] + own * 6
		1: return .44 * Traits.at(self, SHOOT, Traits.LONG_SHOT) + .42 * s[PASS] + .14 * Traits.at(self, DRIB, Traits.TECHNIQUE) + own * 7 - 2.4
		4: return .50 * Traits.at(self, SHOOT, Traits.LONG_SHOT) + .24 * s[PASS] + .26 * s[STR] + own * 7
		5: return 50.0 + .22 * (rating - 60) + (own - .8 * force(STILL)) * 9 + 14.0 * force(LEADER) + clampf(played * .05, 0, 2)
	return .78 * (Traits.at(self, PASS, Traits.CROSS) - 2) + .22 * Traits.at(self, DRIB, Traits.TECHNIQUE) + own * 4


## how much of it is there today: tired legs, form and mood
func fresh() -> float:
	return tired(energy) * (1.0 + form * .012 + (mood - 65) * (.0005 if mood > 65 else .0014))   # an unhappy man costs more than a happy one brings


static func tired(e: float) -> float:
	if e >= 78:
		return 1.0
	if e >= 50:
		return 1.0 - (78 - e) * .0036
	return .90 - (50 - e) * .006


func age(today: int) -> int:
	return Day.age(born, today)


func years(today: int) -> float:
	return (today - born) / 365.25


func can_play(today: int) -> bool:
	return hurt <= today and banned <= 0


func last() -> String:
	return Footballer.surname(name)


static func surname(n: String) -> String:
	var p := n.split(" ", false)
	if p.size() < 2:
		return n
	var k := p.size() - 1
	if p[k].trim_suffix(".") in ["Jr", "Júnior", "Junior", "Neto", "Filho", "II", "III"] and k > 1:
		k -= 1
	var out := p[k]
	while k > 1 and p[k - 1].to_lower() in ["van", "von", "de", "der", "den", "di", "da", "dos", "del", "la", "le", "el", "al", "ter", "ten", "bin", "ben", "mac", "st."]:
		k -= 1
		out = p[k] + " " + out
	return out


func mark() -> float:
	return marks / played if played else 0.0


## something in a cup is written down under the name of that cup
func in_cup(name_: String, k: int) -> void:
	if not per.has(name_):
		per[name_] = [0, 0, 0]
	per[name_][k] += 1


## this season, one line for every competition: [name, matches, goals, assists]
func record(league: String) -> Array:
	var out := []
	if apps + goals + helps > 0:
		out.append([league, apps, goals, helps])
	var names := per.keys()
	names.sort_custom(func(a, b): return per[a][0] > per[b][0])
	for k in names:
		out.append([k] + per[k])
	return out
