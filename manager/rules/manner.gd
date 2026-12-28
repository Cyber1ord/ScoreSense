class_name Manner
## How the other clubs play. Each has a manager with an idea of football that he keeps the whole year, so that there is somebody to beat and not only a number.
## [name, what he wants, what hurts him, attitude pressing tempo width line, what he calls: the list of Plan.CALLS]
const ALL := [
	["Possession", "They want the ball all day: short passes, patience, a high line", "Press them high, or let them come and counter", [.56, .60, .36, .52, .62], [1, 0, 1, 0, 2, 1, 1, 0, 1, 1, 0, 0, 0]],
	["High press", "They hunt you from the first minute, right up to your goal", "Long balls over their press, and fresh legs late in the match", [.60, .72, .62, .52, .66], [0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 1, 1]],
	["Counter-attack", "They give you the ball, wait, and are gone when you lose it", "Do not rush forward: patience, and nobody caught in front", [.40, .36, .62, .52, .36], [0, 0, 2, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0]],
	["Long ball", "High balls to big men, and a fight for every second ball", "Stand deep and win the headers, then keep the ball", [.52, .52, .66, .52, .44], [2, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0]],
	["Wing play", "Everything goes down the sides and into your box", "Go through the middle: they are stretched there", [.58, .52, .56, .72, .54], [0, 4, 0, 0, 0, 0, 0, 0, 0, 2, 2, 0, 0]],
	["Deep wall", "Ten men behind the ball. A draw is a good day for them", "Width, and shots from far away", [.30, .32, .44, .34, .26], [0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 2, 0]],
	["All attack", "They want one goal more than you, never mind how many", "Quick counters into the room they leave", [.74, .60, .62, .60, .62], [0, 0, 0, 0, 1, 1, 0, 2, 0, 0, 0, 1, 0]]]
enum {HOLD, PRESS, COUNTER, LONG, WINGS, WALL, STORM}


## what suits this club: its men, how strong it is in its league, and the man on its bench
static func of(c: Club, w: World) -> int:
	if c.manner >= 0:
		return c.manner
	var mine := _men(c)
	var usual := [0.0, 0.0, 0.0, 0.0]                                        # beside the clubs it plays against, not beside the world
	var l: PackedInt32Array = w.leagues[c.league].clubs
	for q in l:
		var x := _men(w.clubs[q])
		for k in 4:
			usual[k] += x[k] / l.size()
	var over := clampf((c.level - w.mean(w.leagues[c.league])) / 5.0, -1.6, 1.6)
	var mean := 0.0
	for k in 4:
		mine[k] -= usual[k]
		mean += mine[k] / 4
	var a: float = (mine[0] - mean) * .16                                    # passing, pace, heading, stamina: what they do better than the rest they do
	var b: float = (mine[1] - mean) * .16
	var h: float = (mine[2] - mean) * .16
	var r: float = (mine[3] - mean) * .16
	var like := [a + over * .70, r + over * .45, b - over * .40, h - over * .35, b * .6 + .20, -over * .95 - .25, over * .25 - .10]
	var best := 0
	for k in ALL.size():
		like[k] += (hash([c.id, "manner", k]) % 1000) / 1000.0 * 1.5
		if like[k] > like[best]:
			best = k
	c.manner = best
	return best


## passing, pace, heading and stamina of its better men
static func _men(c: Club) -> Array:
	var x := [0.0, 0.0, 0.0, 0.0]
	var n := 0
	for p in c.men:
		if p.pos and p.rating > c.level - 6:
			for k in 4:
				x[k] += p.s[[Footballer.PASS, Footballer.PACE, Footballer.HEAD, Footballer.STAM][k]]
			n += 1
	return x.map(func(v): return v / maxi(1, n))


static func name_(c: Club, w: World) -> String:
	return ALL[of(c, w)][0]
