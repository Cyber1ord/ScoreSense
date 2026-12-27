class_name Hall extends RefCounted
## What will be remembered: the best players he has had, the seasons, the records.
var men := {}                                                                # man's id: {name, pos, nation, clubs: [], from, to, apps, goals, helps, marks, played, best}
var noted := {}                                                              # man's id: what of this season is in the book already
var records := {}                                                            # what: [value, words, year]




## the season of a man goes into the book. At the end of the year, or when he leaves
func note(c: Career, p: Footballer) -> void:
	if p.apps + p.cups <= 0:
		return
	men[p.id] = _with(c, p)
	noted[p.id] = _now(c, p)


## which season these numbers belong to, and the numbers
static func _now(c: Career, p: Footballer) -> Array:
	var d := Day.parts(c.w.day)
	return [d[0] - int(c.league().start[0] >= 7 and d[1] < 7), p.apps + p.cups, p.goals + p.cup_goals, p.helps, p.marks, p.played]



func _with(c: Career, p: Footballer) -> Dictionary:
	var y := Day.year(c.w.day)
	var d: Dictionary = men.get(p.id, {"name": p.name, "pos": p.pos, "nation": p.nation, "clubs": [], "from": y, "to": y, "apps": 0, "goals": 0, "helps": 0, "marks": 0.0, "played": 0, "best": 0.0}).duplicate(true)
	d.to = y
	var now := _now(c, p)
	var was: Array = noted.get(p.id, [0, 0, 0, 0, 0.0, 0])
	if was[0] != now[0]:                                                      # a new season has begun
		was = [0, 0, 0, 0, 0.0, 0]
	for k in 5:
		d[["apps", "goals", "helps", "marks", "played"][k]] += now[k + 1] - was[k + 1]
	d.best = maxf(d.best, p.rating)
	if not d.clubs.has(c.club.short):
		d.clubs.append(c.club.short)
	return d


## the book with this season in it: [id, entry], the best first
func book(c: Career) -> Array:
	var all := men.duplicate()
	for p in c.club.men:
		if p.apps + p.cups > 0:
			all[p.id] = _with(c, p)
	var out := []
	for id in all:
		out.append([id, all[id]])
	out.sort_custom(func(a, b): return Hall.points(a[1]) > Hall.points(b[1]))
	return out


## how great he was: how long, how good, what he has done
static func points(d: Dictionary) -> float:
	var worth: float = [.4, 1.3, 1.6, 1.3, 1.2, 1.1, 1.0, 1.0, 1.0, .9][d.pos]
	var mark: float = d.marks / maxi(1, d.played)
	return d.apps * .8 + d.goals * 1.7 * worth + d.helps * 1.1 + maxf(0, mark - 6.2) * 26 * minf(1, d.apps / 20.0) + maxf(0, d.best - 68) * .9


## the best eleven of all his years, in the places of a 4-3-3
func eleven(c: Career) -> Array:
	var some := book(c)
	var out := []
	for q: Array in Plan.SHAPES["4-3-3"]:
		var him := []
		for turn in 2:                                                       # first a man of this position, then anybody near it
			for x: Array in some:
				if him.is_empty() and not out.has(x) and (x[1].pos == q[0] or turn and (x[1].pos == 0) == (q[0] == 0) and Footballer.STRANGE[x[1].pos][q[0]] <= 7):
					him = x
		out.append(him)
	return out


## after a match: is something of it a record?
func match_(c: Career, ours: int, theirs: int, who: String, crowd: int, scored: Dictionary) -> Array:
	var y := Day.year(c.w.day)
	var new := []
	var put := func(k: String, v: float, words: String) -> void:
		if v > 0 and (not records.has(k) or v > records[k][0]):
			if records.has(k):
				new.append(k)
			records[k] = [v, words, y]
	if ours > theirs:
		put.call("Biggest win", (ours - theirs) * 100 + ours, "%d–%d against %s" % [ours, theirs, who])
	elif theirs > ours:
		put.call("Heaviest defeat", (theirs - ours) * 100 + theirs, "%d–%d against %s" % [ours, theirs, who])
	put.call("Wins in a row", c.running, "%d" % c.running)
	put.call("Most people", crowd, "%s against %s" % [Money.dots(crowd), who])
	for p: Footballer in scored:
		put.call("Goals in one match", scored[p], "%s, %d against %s" % [p.last(), scored[p], who])
	return new


func pack() -> Dictionary:
	return {"men": men, "records": records, "noted": noted}


static func unpack(d: Dictionary) -> Hall:
	var h := Hall.new()
	h.men = d.men
	h.records = d.records
	h.noted = d.noted
	return h
