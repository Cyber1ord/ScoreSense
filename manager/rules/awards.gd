class_name Awards
## Who is honoured, and how often: man of the match, player and manager of the month, and at the end of the season the Golden Boot, the Golden Glove, the playmaker, the best and the best young player.
const NAMES := {"boot": "Golden Boot", "glove": "Golden Glove", "maker": "Playmaker of the season", "best": "Player of the season", "young": "Best young player", "month": "Player of the month", "boss": "Manager of the month"}
var from := {}                                                               # man's id: [marks, matches, goals, assists] when this month began
var month := -1                                                              # year * 12 + month
var first := 0                                                               # the day it began
var league := -1
var best := {}                                                               # man's id: how often man of the match this season
var won: Array[Dictionary] = []                                              # {day, kind, id, name, club, mine, text}


static func _key(day: int) -> int:
	var p := Day.parts(day)
	return p[0] * 12 + p[1]


## every morning. On the first of a month the last one is looked back on
func morning(c: Career) -> void:
	var now := _key(c.w.day)
	if now == month and league == c.club.league:
		return
	if month >= 0 and now == month + 1 and league == c.club.league:
		_month(c)
	month = now
	league = c.club.league
	first = c.w.day
	from.clear()
	for k in c.league().clubs:
		for p in c.w.clubs[k].men:
			from[p.id] = [p.marks, p.played, p.goals, p.helps]


## how good this month was: his marks, and what he did for goals
static func worth(marks: float, matches: int, goals: int, helps: int) -> float:
	return marks / maxi(1, matches) + (goals * .42 + helps * .22) / maxi(3, matches) + mini(matches, 5) * .03


func _month(c: Career) -> void:
	var l := c.league()
	var one: Footballer = null
	var most := 0.0
	var what := []
	for k in l.clubs:
		for p in c.w.clubs[k].men:
			var was: Array = from.get(p.id, [])
			if was.is_empty():
				continue
			var n: int = p.played - was[1]
			if n < 2:                                                        # too few, or a new season has begun
				continue
			var x := worth(p.marks - was[0], n, p.goals - was[2], p.helps - was[3])
			if x > most:
				most = x
				one = p
				what = [(p.marks - was[0]) / n, n, p.goals - was[2], p.helps - was[3]]
	if one == null:
		return
	var name_: String = Day.MONTHS[Day.parts(first)[1] - 1]
	var did := []
	for q in 2:
		if what[2 + q] > 0:
			did.append("%d %s%s" % [what[2 + q], ["goal", "assist"][q], "" if what[2 + q] == 1 else "s"])
	var text := "%s in %s" % [" and ".join(did), name_] if not did.is_empty() else "%.1f on average in %s" % [what[0], name_]
	give(c, "month", one, text)
	if one.club == c.club.i:
		one.mood = minf(100, one.mood + 10)
		one.form = minf(1.5, one.form + .35)
		c.tally_("Prize of the month", 40)
		c.say("award", one, "%s is player of the month" % one.last(), "%s. 40 points for you" % text, c.w.day + 9)
	else:
		c.say("award", one, "Player of the month: %s" % one.last(), "%s, %s" % [c.w.clubs[one.club].short, text], c.w.day + 6)
	# and the club that won most points a match
	var sums := {}
	for g in l.games:
		if g[0] >= first and g[0] < c.w.day and g[3] >= 0:
			for z in 2:
				var s: Array = sums.get_or_add(g[1 + z], [0, 0, 0])
				var d := (g[3] - g[4]) * (1 if z == 0 else -1)
				s[0] += 3 if d > 0 else 1 if d == 0 else 0
				s[1] += 1
				s[2] += d
	var top := -1
	var high := -1.0
	for k: int in sums:
		var s: Array = sums[k]
		var y: float = float(s[0]) / s[1] + s[2] * .02 + mini(s[1], 5) * .05
		if s[1] >= 2 and y > high:
			high = y
			top = k
	if top == c.club.i:
		won.append({"day": c.w.day, "kind": "boss", "id": -1, "name": "You", "club": c.club.short, "mine": true, "text": "%d points from %d matches in %s" % [sums[top][0], sums[top][1], name_]})
		c.tally_("Prize of the season", 60)
		c.trust = minf(100, c.trust + 3)
		c.say("award", null, "You are manager of the month", "%d points from %d matches. 60 points for you" % [sums[top][0], sums[top][1]], c.w.day + 9)


func give(c: Career, kind: String, p: Footballer, text: String) -> void:
	won.append({"day": c.w.day, "kind": kind, "id": p.id, "name": p.last(), "club": c.w.clubs[p.club].short if p.club >= 0 else "", "mine": p.club == c.club.i, "text": text})
	if won.size() > 160:
		won.pop_front()


## the man of the match. How often he has been it this season
func star(p: Footballer) -> int:
	best[p.id] = best.get(p.id, 0) + 1
	return best[p.id]


## the league is over: the great prizes. s is what the page about the season shows
func season(c: Career, s: Dictionary) -> void:
	for k: String in ["best", "scorer", "keeper", "maker", "young"]:
		var p: Footballer = s.get(k)
		if p == null:
			continue
		var kind: String = {"scorer": "boot", "keeper": "glove"}.get(k, k)
		give(c, kind, p, {"boot": "%d goals" % p.goals, "glove": "%d matches without a goal against" % s.get("clean", 0), "maker": "%d assists" % p.helps}.get(kind, "%.1f on average" % p.mark()))
		if p.club == c.club.i:
			c.tally_("Prize of the season", 80)
			p.mood = minf(100, p.mood + 12)
	best.clear()


## the matches without a goal against, for every club of a league
static func clean(l: League) -> Dictionary:
	var out := {}
	for g in l.games:
		if g[3] >= 0:
			if g[4] == 0:
				out[g[1]] = out.get(g[1], 0) + 1
			if g[3] == 0:
				out[g[2]] = out.get(g[2], 0) + 1
	return out


## the race for the Golden Glove: [keeper, matches without a goal against, goals against], the best first. For each club the keeper who plays
static func gloves(w: World, l: League) -> Array:
	var none := clean(l)
	var out := []
	for k in l.clubs:
		var c := w.clubs[k]
		var he: Footballer = null
		for p in c.men:
			if p.pos == 0 and p.played > 0 and (he == null or p.played > he.played):
				he = p
		if he:
			out.append([he, none.get(k, 0), c.row[5]])
	out.sort_custom(func(a, b): return a[1] * 1000 - a[2] > b[1] * 1000 - b[2])
	return out


func pack() -> Dictionary:
	return {"from": from, "month": month, "first": first, "league": league, "best": best, "won": won}


static func unpack(d: Dictionary) -> Awards:
	var a := Awards.new()
	a.from = d.get("from", {})
	a.month = d.get("month", -1)
	a.first = d.get("first", 0)
	a.league = d.get("league", -1)
	a.best = d.get("best", {})
	a.won.assign(d.get("won", []))
	return a
