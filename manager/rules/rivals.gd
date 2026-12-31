class_name Rivals
## Matches that are more than a match (tools/rivals.txt). For both sides alike: more fouls, a full ground, and the days after it are better or worse.
static var _of := {}                                                         # number of a club: {number of the other: [how much, name]}


## [how much, 0 to 3, what people call it]
static func of(a: Club, b: Club) -> Array:
	if _of.is_empty():
		for x: Array in JSON.parse_string(FileAccess.get_file_as_string("res://data/rivals.json")):
			for k in 2:
				if not _of.has(int(x[k])):
					_of[int(x[k])] = {}
				_of[int(x[k])][int(x[1 - k])] = [int(x[2]), x[3]]
	return _of.get(a.id, {}).get(b.id, [0, ""])


static func much(a: Club, b: Club) -> int:
	return Rivals.of(a, b)[0]


## what it is called, or a plain word when it has no name
static func called(a: Club, b: Club) -> String:
	var x := Rivals.of(a, b)
	return "" if x[0] == 0 else x[1] if x[1] else "Rivals meet"


## the clubs his supporters want to beat most, the hottest first
static func list(c: Club, w: World) -> Array[Club]:
	Rivals.of(c, c)
	var out: Array[Club] = []
	for q in w.clubs:
		if _of.get(c.id, {}).has(q.id):
			out.append(q)
	out.sort_custom(func(a, b): return Rivals.much(c, a) > Rivals.much(c, b))
	return out
