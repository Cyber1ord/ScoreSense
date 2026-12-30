class_name Traits
## What a man is made of, in detail. The nine skills stay what the game counts with; every detail hangs on one of them,
## and the details of one skill have exactly that skill as their mean. So they grow and fade with it and need no place in the save.
const NAMES := ["First touch", "Passing", "Crossing", "Dribbling", "Finishing", "Long shots", "Tackling", "Marking", "Heading", "Technique",
	"Anticipation", "Decisions", "Composure", "Concentration", "Vision", "Teamwork", "Aggression", "Positioning", "Work rate",
	"Acceleration", "Sprint speed", "Stamina", "Strength", "Agility", "Balance", "Jumping", "Natural fitness",
	"Reflexes", "Handling", "Placing", "One on one", "Aerial reach", "Kicking", "Distribution"]
enum {TOUCH, PASSING, CROSS, DRIBBLE, FINISHING, LONG_SHOT, TACKLE, MARKING, HEADING, TECHNIQUE, ANTICIPATE, DECIDE, COMPOSED, CONCENTRATE, VISION, TEAMWORK, AGGRESSION, PLACED, WORK,
	BURST, SPRINT, LASTING, POWER, AGILE, BALANCED, JUMP, FIT, REFLEX, HANDLE, STANDS, ONE_ON_ONE, REACH, KICK, THROW}
const FIELD := ["Technical", "Mental", "Physical", "Goalkeeping"]
const GROUPS := [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [10, 11, 12, 13, 14, 15, 16, 17, 18], [19, 20, 21, 22, 23, 24, 25, 26], [27, 28, 29, 30, 31, 32, 33]]
## the skill each detail hangs on: for the men in the field, and for keepers
const OF := [3, 2, 2, 3, 1, 1, 4, 4, 6, 3, 2, 2, 1, 4, 2, 2, 5, 4, 8, 0, 0, 8, 5, 0, 3, 6, 8, 7, 7, 7, 7, 7, 7, 7]
const OF_KEEPER := [3, 2, 2, 3, 1, 1, 4, 4, 6, 3, 7, 7, 7, 7, 2, 7, 5, 4, 8, 0, 0, 8, 5, 7, 7, 7, 8, 7, 7, 7, 7, 7, 7, 7]
## what the positions are better at than the rest of what they can: position: {detail: points}
const BENT := {1: {2: 6, 20: 3, 18: 2, 6: 2}, 3: {2: 6, 20: 3, 18: 2, 6: 2}, 2: {7: 4, 17: 3, 8: 2, 25: 2}, 4: {15: 4, 6: 3, 10: 2, 5: 3}, 5: {1: 3, 15: 3, 5: 4}, 6: {14: 6, 0: 3, 9: 2}, 7: {2: 5, 3: 4, 19: 3}, 8: {2: 5, 3: 4, 19: 3}, 9: {4: 6, 12: 3, 0: 2, 25: 2}}
const SPREAD := 6.0

enum {PROFESSIONAL, AMBITION, LOYALTY, TEMPER, LEADER, ADAPT, STEADY}
const CHARACTER := ["Professionalism", "Ambition", "Loyalty", "Temperament", "Leadership", "Adaptability", "Consistency"]
const MEANS := [["Learns much slower in training", "Learns a little slower in training", "Learns at a normal pace", "Learns faster in training", "Learns much faster in training"],
	["Happy at a small club", "In no hurry for a bigger club", "Wants a club of his own level", "Wants a bigger club", "Thinks only of bigger clubs"],
	["Leaves for a little more money", "Asks for more to sign again", "Normal talks about a contract", "Signs again more easily", "Wants to stay at his club"],
	["Gets many cards", "Gets more cards than others", "Gets an ordinary number of cards", "Gets few cards", "Is hardly ever booked"],
	["Follows the others", "Not a captain", "Could be captain one day", "A good captain", "A born captain"],
	["Needs very long to settle at a club", "Needs time to settle at a club", "Settles in about ten matches", "Settles quickly at a club", "Is at home anywhere at once"],
	["Great one week, poor the next", "Up and down", "Now and then a quiet day", "Reliable", "The same every week"]]
const LEARNS := [.86, .93, 1.0, 1.07, 1.14]
const SETTLES := [.65, .82, 1.0, 1.22, 1.5]
const HEAT := [1.75, 1.32, 1.0, .72, .5]
const SWINGS := [1.3, 1.15, 1.0, .86, .72]

static var _book := {}                                                       # man's id: [calm, loyal, adaptable], 0 = nobody knows; from tools/records.py
static var _read := false


static func book() -> Dictionary:
	if not _read:
		_read = true
		var f := FileAccess.open("res://data/records.bin", FileAccess.READ)
		if f:
			var ids := f.get_buffer(f.get_32() * 4).to_int32_array()
			var what := f.get_buffer(ids.size())
			for i in ids.size():
				_book[ids[i]] = what[i]
	return _book


## how much better or worse he is in each detail than in the skill it hangs on. Always the same for him
static func bend(p: Footballer) -> PackedFloat32Array:
	if p._bend.size() == NAMES.size() and p._bend_pos == p.pos:
		return p._bend
	var d := RandomNumberGenerator.new()
	d.seed = hash([p.id, "detail"])
	var out := PackedFloat32Array()
	out.resize(NAMES.size())
	var of_: Array = OF_KEEPER if p.pos == 0 else OF
	var bent: Dictionary = BENT.get(p.pos, {})
	var sum := PackedFloat32Array([0, 0, 0, 0, 0, 0, 0, 0, 0])
	var n := PackedInt32Array([0, 0, 0, 0, 0, 0, 0, 0, 0])
	for k in out.size():
		out[k] = clampf(d.randfn(0, SPREAD), -13, 13) + float(bent.get(k, 0))
		if used(p, k):
			sum[of_[k]] += out[k]
			n[of_[k]] += 1
	for k in out.size():
		out[k] -= sum[of_[k]] / maxi(1, n[of_[k]])
	p._bend = out
	p._bend_pos = p.pos
	return out


## one of the nine skills as it counts for one thing: with the mean of the one or two details that this thing needs
static func at(p: Footballer, skill: int, a: int, b := -1) -> float:
	var x := bend(p)
	var s := p.s[skill]
	return s + (x[a] if b < 0 else (x[a] + x[b]) * .5) * minf(1, (99 - s) / 14.0)


## only keepers have the skills of keepers
static func used(p: Footballer, k: int) -> bool:
	return k < REFLEX or p.pos == 0


static func of(p: Footballer, k: int) -> float:
	var s: float = p.s[OF_KEEPER[k] if p.pos == 0 else OF[k]]
	return clampf(s + bend(p)[k] * minf(1, (99 - s) / 14.0), 5, 99)           # near the top there is no room for much more


## the groups that count for him, in the order of the page
static func groups(p: Footballer) -> Array:
	return [3, 1, 2] if p.pos == 0 else [0, 1, 2]


static func left(p: Footballer) -> bool:
	var b: int = book().get(p.id, 0)
	if b >> 6 & 3:                                                           # 1 right, 2 left: from tools/facts.txt
		return (b >> 6 & 3) == 2
	return hash([p.id, "foot"]) % 100 < [14, 4, 26, 84, 22, 22, 26, 38, 30, 20][p.pos]


## his character: seven numbers from 1 to 5
static func man(p: Footballer) -> PackedInt32Array:
	if p._char.is_empty():
		var d := RandomNumberGenerator.new()
		d.seed = hash([p.id, "character"])
		p._char.resize(7)
		for k in 7:
			var x := d.randf()
			p._char[k] = 1 if x < .08 else 2 if x < .28 else 3 if x < .72 else 4 if x < .92 else 5
		for k in 3:
			var v := known(p, [TEMPER, LOYALTY, ADAPT][k])
			if v:
				p._char[[TEMPER, LOYALTY, ADAPT][k]] = v
	var c := p.dead_ball(5)
	p._char[LEADER] = 5 if c >= 68 else 4 if c >= 61 else 3 if c >= 53 else 2 if c >= 46 else 1
	return p._char


## what the real record says about him: 2, 3 or 4, or 0 when nobody knows. A record of a few seasons is no reason for a 1 or a 5
static func known(p: Footballer, k: int) -> int:
	var at := [TEMPER, LOYALTY, ADAPT].find(k)
	return 0 if at < 0 else [0, 2, 3, 4][int(book().get(p.id, 0)) >> at * 2 & 3]


## how often he is booked beside the others: his temperament, and how hard he goes into a duel
static func heat(p: Footballer) -> float:
	return HEAT[man(p)[TEMPER] - 1] * clampf(1 + bend(p)[AGGRESSION] * .025, .7, 1.35)


static func kind(p: Footballer) -> String:
	var c := man(p)
	if c[LEADER] >= 5:
		return "Born captain"
	if c[PROFESSIONAL] >= 4:
		return "Ambitious professional" if c[AMBITION] >= 4 else "Loyal professional" if c[LOYALTY] >= 4 else "Hard worker"
	if c[LOYALTY] >= 4:
		return "Club man"
	if c[AMBITION] >= 4:
		return "Ambitious"
	if c[STEADY] >= 4:
		return "Reliable"
	return "Free spirit" if c[STEADY] <= 1 or c[PROFESSIONAL] <= 1 else "Balanced"
