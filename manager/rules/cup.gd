class_name Cup extends RefCounted
## A cup of this season. Rounds with a draw, and whoever loses is out. In Europe it begins with one table of 36.
enum {DAY, HOME, AWAY, GH, GA, WHICH, ROUND, HOW, PH, PA, LEG}               # what the numbers of a cup match mean; the first five are as in a league
enum {NINETY, EXTRA, SPOT}                                                   # how it was decided
const TITLE := {2: "Final", 4: "Semi-final", 8: "Quarter-final", 16: "Last 16", 24: "Play-off", 32: "Last 32", 64: "Last 64"}
## the way to the final: clubs left before the round, month, day, weekday (0 = Monday), and for two legs the second month and day
const WAYS := {
	"eng.fa": [[64, 1, 9, 5], [32, 1, 30, 5], [16, 2, 20, 5], [8, 3, 20, 5], [4, 4, 24, 5], [2, 5, 22, 5]],
	"eng.league_cup": [[32, 9, 22, 1], [16, 10, 27, 1], [8, 12, 15, 1], [4, 1, 12, 1, 2, 2], [2, 2, 28, 6]],
	"esp.copa_del_rey": [[32, 12, 16, 2], [16, 1, 6, 2], [8, 2, 3, 2], [4, 2, 10, 2, 3, 3], [2, 4, 24, 5]],
	"ger.dfb_pokal": [[32, 10, 27, 1], [16, 12, 1, 1], [8, 2, 2, 1], [4, 4, 20, 1], [2, 5, 29, 5]],
	"ita.coppa_italia": [[32, 9, 23, 2], [16, 12, 2, 2], [8, 2, 3, 2], [4, 3, 3, 2, 4, 21], [2, 5, 19, 2]],
	"fra.coupe_de_france": [[32, 1, 9, 5], [16, 2, 3, 2], [8, 3, 3, 2], [4, 4, 21, 2], [2, 5, 22, 5]],
	"ned.cup": [[16, 1, 13, 2], [8, 2, 3, 2], [4, 3, 3, 2], [2, 4, 18, 6]],
	"por.taca.portugal": [[16, 12, 16, 2], [8, 1, 13, 2], [4, 2, 3, 2, 4, 21], [2, 5, 23, 6]],
	"sco.tennents": [[32, 1, 16, 5], [16, 2, 6, 5], [8, 3, 6, 5], [4, 4, 17, 5], [2, 5, 22, 5]],
	"spring": [[16, 5, 12, 1], [8, 6, 23, 1], [4, 8, 11, 1], [2, 9, 22, 1]],
	"": [[32, 10, 27, 2], [16, 12, 2, 2], [8, 2, 10, 2], [4, 4, 14, 2], [2, 5, 12, 2]],
	"1": [[24, 2, 16, 1, 2, 23], [16, 3, 9, 1, 3, 16], [8, 4, 6, 1, 4, 13], [4, 4, 27, 1, 5, 4], [2, 6, 5, 5]],
	"2": [[24, 2, 18, 3, 2, 25], [16, 3, 11, 3, 3, 18], [8, 4, 8, 3, 4, 15], [4, 4, 29, 3, 5, 6], [2, 5, 26, 2]],
	"3": [[24, 2, 18, 3, 2, 25], [16, 3, 11, 3, 3, 18], [8, 4, 8, 3, 4, 15], [4, 4, 29, 3, 5, 6], [2, 6, 2, 2]]}
## where the matches of the big table are played: month and day
const TABLE := {1: [[9, 8], [9, 29], [10, 20], [11, 3], [11, 24], [12, 8], [1, 19], [1, 26]], 2: [[9, 17], [10, 1], [10, 22], [11, 5], [11, 26], [12, 10], [1, 21], [1, 28]], 3: [[10, 1], [10, 22], [11, 5], [11, 26], [12, 10], [12, 17]]}
const PLAY_OFFS := ["England", "Spain", "Italy", "Netherlands"]
const NAMES := {"England": "FA Cup", "Spain": "Copa del Rey", "Germany": "DFB-Pokal", "Italy": "Coppa Italia", "France": "Coupe de France", "Netherlands": "KNVB Cup", "Portugal": "Taça de Portugal", "Scotland": "Scottish Cup", "Belgium": "Belgian Cup", "Turkey": "Turkish Cup",
	"Greece": "Greek Cup", "Denmark": "Danish Cup", "Sweden": "Swedish Cup", "Austria": "Austrian Cup", "Switzerland": "Swiss Cup", "South Africa": "Nedbank Cup", "United States": "US Open Cup", "Mexico": "Copa MX", "Argentina": "Copa Argentina", "Saudi Arabia": "King's Cup", "Australia": "Australia Cup",
	"Brazil": "Copa do Brasil", "Norway": "Norwegian Cup", "Russia": "Russian Cup", "Colombia": "Copa Colombia", "Chile": "Copa Chile", "Uruguay": "Copa Uruguay", "Ecuador": "Copa Ecuador", "Paraguay": "Copa Paraguay", "Peru": "Peruvian Cup",
	"Japan": "Emperor's Cup", "China": "Chinese FA Cup", "India": "Super Cup", "Nigeria": "President Federation Cup"}
const FINALS := {"eng.fa": "Wembley Stadium", "eng.league_cup": "Wembley Stadium", "esp.copa_del_rey": "La Cartuja, Seville", "ger.dfb_pokal": "Olympiastadion, Berlin", "ita.coppa_italia": "Stadio Olimpico, Rome", "fra.coupe_de_france": "Stade de France", "ned.cup": "De Kuip, Rotterdam", "por.taca.portugal": "Estádio do Jamor", "sco.tennents": "Hampden Park", "eng.shield": "Wembley Stadium"}
const BIG := ["Metropolitano, Madrid", "Waldstadion, Frankfurt", "Besiktas Park, Istanbul", "Wembley Stadium", "Allianz Arena, Munich", "San Siro, Milan", "Stade de France", "Camp Nou, Barcelona", "Olympiastadion, Berlin", "Estádio da Luz, Lisbon", "Johan Cruijff Arena, Amsterdam", "Puskás Aréna, Budapest"]
## how many clubs of a country go to which European cup. The two countries whose clubs do best in Europe this season get one more place in the first
const PLACES := {"England": [4, 2, 1], "Spain": [4, 2, 1], "Germany": [4, 2, 1], "Italy": [4, 2, 1], "France": [3, 2, 1], "Netherlands": [2, 2, 1], "Portugal": [2, 2, 1], "Belgium": [1, 2, 2], "Turkey": [1, 1, 2], "Scotland": [1, 1, 2], "Greece": [1, 1, 2], "Austria": [1, 1, 2], "Denmark": [0, 1, 2], "Switzerland": [0, 1, 1], "Sweden": [0, 1, 1], "Norway": [1, 1, 1]}

var i := 0
var code := ""
var name := ""
var land := ""                                                               # empty: Europe
var rank := 0                                                                # 0 the cup of a country, 5 its league cup, 1 to 3 the European cups, 6 play-offs, 7 champions against cup winners, 8 the same for Europe
var clubs := PackedInt32Array()                                              # who began
var alive := PackedInt32Array()                                              # who is still in it
var rounds: Array[Dictionary] = []                                           # {left, name, table, legs, day, day2, neutral, join, target, draw, drawn, games, wait}
var now := 0
var over := false
var winner := -1
var second := -1
var years := []                                                              # [year, club]
var _rows := {}
var _seen := -1


static func of(code_: String, name_: String, land_: String, rank_: int) -> Cup:
	var c := Cup.new()
	c.code = code_
	c.name = name_
	c.land = land_
	c.rank = rank_
	return c


# ---------------------------------------------------------------- the plan of a season
## the day in this season (it begins in July; for the countries that play from spring to autumn in January) that falls on this weekday, next to month and day
static func on(year: int, m: int, d: int, weekday: int, spring := false) -> int:
	var n := Day.of(year if m >= 7 or spring else year + 1, m, d)
	return n + posmod(weekday - Day.week(n) + 3, 7) - 3


func way() -> Array:
	return WAYS.get(str(rank) if rank in [1, 2, 3] else code, WAYS[""])


func add(left: int, day: int, legs := 1, day2 := 0, title := "") -> Dictionary:
	var r := {"left": left, "name": title if title else str(TITLE.get(left, "First round")), "table": false, "legs": legs, "day": day, "day2": day2, "neutral": left == 2 or left == 4 and code == "eng.fa", "join": PackedInt32Array(), "target": left / 2, "draw": 0, "drawn": false, "games": [], "wait": PackedInt32Array()}
	rounds.append(r)
	return r


## the rounds from the first one with at most so many clubs
func add_way(from: int, year: int, spring := false) -> void:
	for x: Array in way() if not spring else WAYS.spring:
		if x[0] <= from:
			var r := add(x[0], Cup.on(year, x[1], x[2], x[3], spring), 2 if x.size() > 4 else 1, Cup.on(year, x[4], x[5], x[3], spring) if x.size() > 4 else 0)
			if x[0] == 24:
				r.target = 16
	if code == "eng.fa":
		for r in rounds:
			r.name = {64: "Third round", 32: "Fourth round"}.get(r.left, r.name)
	elif code == "eng.league_cup":
		for r in rounds:
			r.name = {32: "Third round", 16: "Fourth round"}.get(r.left, r.name)


# ---------------------------------------------------------------- the cups of 25 December 2026, as they really stood
static func real(w: World, list: Array) -> void:
	w.cups.clear()
	for x: Array in list:
		var c := Cup.of(x[0], x[1], x[2], int(x[3]))
		c.i = w.cups.size()
		w.cups.append(c)
		c.alive = PackedInt32Array(x[6])
		c.clubs = c.alive.duplicate()
		if c.rank in [1, 2, 3]:
			c.rounds.append({"left": 36, "name": "League phase", "table": true, "legs": 1, "day": 0, "day2": 0, "neutral": false, "join": PackedInt32Array(), "target": 36, "draw": 0, "drawn": true, "games": [], "wait": PackedInt32Array()})
			for g: Array in x[5]:
				c.rounds[0].games.append(PackedInt32Array([int(g[0]), int(g[1]), int(g[2]), int(g[3]), int(g[4]), c.i, 0, 0, 0, 0, 0]))
			c.rounds[0].day = c.rounds[0].games[-1][0]
			c.add_way(24, 2026)
			if c.rounds[0].games.all(func(g): return g[GH] >= 0):
				c._next(w)
			continue
		var played: Array = x[5]
		var slug: String = x[4]
		var left: int = {"third-round": 64, "round-of-32": 32, "fourth-round": 32, "round-of-16": 16, "5th-round": 16, "second-round": 16, "quarterfinals": 8, "semifinals": 4}[slug]
		c.add_way(left, 2026)
		var r := c.rounds[0]
		if played.is_empty():                                                # the next round has not been drawn yet
			r.draw = w.day + 3
			r.day = maxi(r.day, w.day + 9)
			continue
		var pairs := {}
		for g: Array in played:
			var a := int(g[1])
			var b := int(g[2])
			var leg := 0
			if r.legs == 2:
				leg = 2 if pairs.has([b, a]) else 1
				pairs[[a, b]] = true
			r.games.append(PackedInt32Array([int(g[0]), a, b, int(g[3]), int(g[4]), c.i, 0, int(g[5]), int(g[6]), int(g[7]), leg]))
		r.drawn = true
		r.day = r.games[-1][0]
		for g in r.games:                                                    # who is out already
			for k in [a_(g), b_(g)]:
				if not c.clubs.has(k):
					c.clubs.append(k)
	# the other countries: the last sixteen are drawn in January
	for l in w.leagues:
		if l.level == 1 and l.start[0] >= 7 and w.cups.filter(func(c): return c.land == l.land).is_empty():
			var c := Cup.of(l.code.left(4) + "cup", NAMES.get(l.land, "National Cup"), l.land, 0)
			c.i = w.cups.size()
			w.cups.append(c)
			var some := Array(l.clubs)
			some.sort_custom(func(a, b): return w.clubs[a].fame > w.clubs[b].fame)
			c.alive = PackedInt32Array(some.slice(0, 16 if some.size() >= 16 else 8))
			c.clubs = c.alive.duplicate()
			c.add_way(c.alive.size(), 2026)
			for r in c.rounds:
				if r.left == 16:
					r.day = Cup.on(2026, 1, 20, 2)
				r.neutral = r.left == 2
			c.rounds[0].draw = w.day + 5


static func a_(g: PackedInt32Array) -> int:
	return g[HOME]


static func b_(g: PackedInt32Array) -> int:
	return g[AWAY]


# ---------------------------------------------------------------- a new season
const BIG_FIVE := ["England", "Spain", "Germany", "Italy", "France"]
const SUPER := {"England": ["eng.shield", "Community Shield"], "Spain": ["esp.super", "Supercopa de España"], "Germany": ["ger.super", "DFL-Supercup"], "Italy": ["ita.super", "Supercoppa Italiana"], "France": ["fra.super", "Trophée des Champions"], "Netherlands": ["ned.super", "Johan Cruijff Shield"], "Portugal": ["por.super", "Supertaça"]}


## how well the clubs of each country do in Europe this season, points for each club: [[country, points]], the best first
static func ranking(w: World) -> Array:
	var sum := {}
	var many := {}
	for c in w.cups:
		if not c.rank in [1, 2, 3]:
			continue
		var t: Array = c.order(w) if c.rounds[0].table else Array(c.clubs)
		for k in t.size():
			var land_ := w.leagues[w.clubs[t[k]].league].land
			many[land_] = many.get(land_, 0) + 1
			sum[land_] = sum.get(land_, 0.0) + (6.0 if c.rank == 1 else 0.0) + [6.0, 6.0, 4.0][c.rank - 1] * maxf(0, 24 - k) / 24.0
		for r in c.rounds:
			var inside := {}
			for g: PackedInt32Array in r.games:
				for z in 2:
					var land_ := w.leagues[w.clubs[g[HOME + z]].league].land
					if g[GH] >= 0:                                           # two for a win, one for a draw
						sum[land_] = sum.get(land_, 0.0) + (2.0 if g[GH + z] > g[GA - z] else 1.0 if g[GH] == g[GA] else 0.0)
					if not r.table and r.left <= 16 and not inside.has(g[HOME + z]):
						inside[g[HOME + z]] = true
						sum[land_] = sum.get(land_, 0.0) + [1.5, 1.0, .5][c.rank - 1]
	var out := []
	for k: String in sum:
		out.append([k, sum[k] / many[k]])
	out.sort_custom(func(a, b): return a[1] > b[1])
	return out


## the two countries with one more place in the Champions League
static func extra_places(w: World) -> Array:
	return ranking(w).filter(func(x): return PLACES.has(x[0])).slice(0, 2).map(func(x): return x[0])


## who plays in Europe if the season ends as things stand: {club: [1 to 3, why]}. why: "holders", "cup", "league_cup" or his place in the table
static func entries(w: World) -> Dictionary:
	var out := {}
	var won := {}                                                            # country: the winner of its cup
	var small := {}                                                          # and of its league cup
	var third := -1
	for c in w.cups:
		if c.winner < 0:
			continue
		if c.rank == 0:
			won[c.land] = c.winner
		elif c.rank == 5:
			small[c.land] = c.winner
		elif c.rank in [1, 2]:                                               # the winners of the two big ones play in the first
			out[c.winner] = [1, "holders"]
		elif c.rank == 3:
			third = c.winner
	var more := extra_places(w)
	for l in w.leagues:
		if l.level != 1 or not PLACES.has(l.land):
			continue
		var t := l.table(w).map(func(c): return c.i)
		var n: Array = PLACES[l.land]
		for k in mini(n[0], t.size()):
			if not out.has(t[k]):
				out[t[k]] = [1, str(k + 1)]
		if more.has(l.land):                                                 # the best one who is not in it yet
			for k in t.size():
				if not out.has(t[k]):
					out[t[k]] = [1, str(k + 1)]
					break
		var two: int = n[1]
		var three: int = n[2]
		if two > 0 and won.has(l.land) and not out.has(won[l.land]):
			out[won[l.land]] = [2, "cup"]
			two -= 1
		for k in t.size():
			if two > 0 and not out.has(t[k]):
				out[t[k]] = [2, str(k + 1)]
				two -= 1
		if three > 0 and small.has(l.land) and not out.has(small[l.land]):
			out[small[l.land]] = [3, "league_cup"]
			three -= 1
		for k in t.size():
			if three > 0 and not out.has(t[k]):
				out[t[k]] = [3, str(k + 1)]
				three -= 1
	if third >= 0 and out.get(third, [9])[0] > 2:                            # who wins the third cup goes up to the second, over and above the others
		var freed: bool = out.has(third)
		out[third] = [2, "holders"]
		if freed:
			for l in w.leagues:
				if l.level == 1 and l.land == w.leagues[w.clubs[third].league].land:
					for c in l.table(w):
						if not out.has(c.i):
							out[c.i] = [3, str(l.table(w).find(c) + 1)]
							break
	return out


## who has earned which European cup: {1: clubs, 2: clubs, 3: clubs}, and who plays for the cups at the start of the season.
## Called on the last day of a season, while the tables still stand
static func europe(w: World) -> Dictionary:
	var out := {1: [], 2: [], 3: [], "super": {}, "big": []}
	var used := entries(w)
	for k: int in used:
		out[used[k][0]].append(k)
	# the others: from the countries that have no league in this game and from the smaller ones, whoever is strongest. In truth they come through the qualifying rounds of the summer
	var rest := w.clubs.filter(func(c): return not used.has(c.i) and w.leagues[c.league].land not in BIG_FIVE and (w.leagues[c.league].level == 9 or w.leagues[c.league].level == 1 and PLACES.has(w.leagues[c.league].land)))
	rest.sort_custom(func(a, b): return a.fame + (4 if w.leagues[a.league].level == 9 else 0) > b.fame + (4 if w.leagues[b.league].level == 9 else 0))
	for r in [1, 2, 3]:
		while r < 3 and out[r].size() > 36:
			out[r + 1].push_front(out[r].pop_back())
		while out[r].size() < 36 and not rest.is_empty():
			out[r].append(rest.pop_front().i)
	for c in w.cups:
		if c.winner >= 0 and c.rank in [1, 2]:
			out.big.append(c.winner)
		if c.winner >= 0 and c.rank == 0 and SUPER.has(c.land):
			for l in w.leagues:
				if l.level == 1 and l.land == c.land:
					var t := l.table(w)
					out.super[c.land] = [t[0].i, c.winner if c.winner != t[0].i else t[1].i]
	return out


## the cups of a new season for the countries that begin now. spring = those that play from spring to autumn
static func season(w: World, spring: bool, abroad: Dictionary) -> void:
	var year := Day.year(w.day)
	var old: Array = w.cups.duplicate()
	var keep := func(code_: String) -> Array:
		for c in old:
			if c.code == code_:
				return c.years
		return []
	var mine := func(land_: String) -> bool:                                 # does this country begin its season now?
		for l in w.leagues:
			if l.level == 1 and l.land == land_:
				return (l.start[0] < 7) == spring
		return false
	w.cups.assign(w.cups.filter(func(c): return c.rank in [1, 2, 3, 8] and spring or c.rank not in [1, 2, 3, 8] and not mine.call(c.land)))
	var goes := {}
	if not spring:
		for r: int in [1, 2, 3]:
			var c := Cup.of(["", "uefa.champions", "uefa.europa", "uefa.europa.conf"][r], ["", "Champions League", "Europa League", "Conference League"][r], "", r)
			c.years = keep.call(c.code)
			w.cups.append(c)
			c.clubs = PackedInt32Array(abroad[r])
			c.alive = c.clubs.duplicate()
			for k in c.clubs:
				goes[k] = true
			c._table(w, year)
			c.add_way(24, year)
	for l in w.leagues:
		if l.level != 1 or (l.start[0] < 7) != spring:
			continue
		var all := w.clubs.filter(func(c): return w.leagues[c.league].land == l.land)
		all.sort_custom(func(a, b): return w.leagues[a.league].level * 100 - a.fame < w.leagues[b.league].level * 100 - b.fame)
		var ids := PackedInt32Array(all.map(func(c): return c.i))
		var c := Cup.of(["", "eng.fa", "esp.copa_del_rey", "ger.dfb_pokal", "ita.coppa_italia", "fra.coupe_de_france", "ned.cup", "por.taca.portugal", "sco.tennents"][["", "England", "Spain", "Germany", "Italy", "France", "Netherlands", "Portugal", "Scotland"].find(l.land)] if l.land in ["England", "Spain", "Germany", "Italy", "France", "Netherlands", "Portugal", "Scotland"] else l.code.left(4) + "cup", NAMES.get(l.land, "National Cup"), l.land, 0)
		c.years = keep.call(c.code)
		w.cups.append(c)
		if l.land == "England":
			c._england(w, all, year)
			var k := Cup.of("eng.league_cup", "League Cup", "England", 5)
			k.years = keep.call(k.code)
			w.cups.append(k)
			k._league_cup(w, all, year, goes)
			continue
		var p := 32
		while p > ids.size():
			@warning_ignore("integer_division")
			p = p / 2
		if spring or c.way()[0][0] < p:
			p = mini(p, 16)
		c.clubs = ids.slice(0, mini(ids.size(), 2 * p))
		c.alive = c.clubs.duplicate()
		if c.clubs.size() > p:
			var first: Array = (WAYS.spring if spring else c.way()).filter(func(x): return x[0] <= p)[0]
			var r := c.add(2 * p, Cup.on(year, first[1], first[2], first[3], spring) - (42 if first[1] in [10, 12, 1] else 28), 1, 0, "First round")
			r.target = p
			r.join = c.clubs.duplicate()
		c.add_way(p, year, spring)
		if c.rounds[0].left == p:
			c.rounds[0].join = c.clubs.duplicate()
		c.rounds[0].draw = w.day
	var one := {}                                                            # the matches before the season: one evening, one cup
	if not spring:
		for land_: String in abroad.super:
			for l in w.leagues:
				if l.level == 1 and l.land == land_ and not l.games.is_empty():
					one[SUPER[land_]] = [land_, 7, abroad.super[land_], maxi(w.day + 25, l.games[0][0] - 6)]
		if abroad.big.size() == 2 and abroad.big[0] != abroad.big[1]:
			one[["uefa.super", "UEFA Super Cup"]] = ["", 8, abroad.big, Cup.on(year, 8, 12, 2)]
		for q: Array in one:
			var c := Cup.of(q[0], q[1], one[q][0], one[q][1])
			c.years = keep.call(c.code)
			w.cups.append(c)
			c.clubs = PackedInt32Array(one[q][2])
			c.alive = c.clubs.duplicate()
			var r := c.add(2, one[q][3])
			r.drawn = true
			r.drawn_on = w.day
			r.games.append(PackedInt32Array([one[q][3], one[q][2][0], one[q][2][1], -1, -1, 0, 0, 0, 0, 0, 0]))
	for k in w.cups.size():
		w.cups[k].i = k
		for r in w.cups[k].rounds.size():
			for g in w.cups[k].rounds[r].games:
				g[WHICH] = k
	for c in w.cups:
		if not c.over and not c.rounds[c.now].drawn and c.rounds[c.now].draw <= w.day:
			c.draw(w)
	var book := w.diary()
	for c in w.cups:
		if c.rank in [7, 8] and not c.over:
			var g: PackedInt32Array = c.rounds[0].games[0]
			World._unnote(book, g)
			g[DAY] = w.room(book, g, g[DAY])
			World._note(book, g)
			c.rounds[0].games[0] = g
			c.rounds[0].day = g[DAY]
			w.clear_way(book, g)
		if c.rounds[0].table and c.now == 0:
			for g in c.rounds[0].games:
				if g[GH] < 0:
					w.clear_way(book, g)
	for l in w.leagues:
		l.sort()


# ---------------------------------------------------------------- play-offs
## the league is over: the last place that goes up is played for. Four clubs, two semi-finals with two matches each, one final
static func play_off(w: World, l: League) -> void:
	if l.up < 2 or not l.land in PLAY_OFFS:
		return
	var t := l.table(w).map(func(c): return c.i)
	if t.size() < l.up + 3:
		return
	var c := Cup.of("play." + l.code, "%s play-offs" % l.name, l.land, 6)
	c.i = w.cups.size()
	w.cups.append(c)
	var four: Array = t.slice(l.up - 1, l.up + 3)
	c.clubs = PackedInt32Array(four)
	c.alive = c.clubs.duplicate()
	var first := w.day + 4
	var r := c.add(4, first, 2, first + 4)
	c.add(2, first + 13)
	r.drawn = true
	r.drawn_on = w.day
	for k in 2:                                                              # the better one is at home in the second match
		var good: int = four[k]
		var other: int = four[3 - k]
		r.games.append(PackedInt32Array([first + k, other, good, -1, -1, c.i, 0, 0, 0, 0, 1]))
		r.games.append(PackedInt32Array([first + 4 + k, good, other, -1, -1, c.i, 0, 0, 0, 0, 2]))
	r.games.sort_custom(func(a, b): return a[DAY] < b[DAY])


## who goes up from this league: straight, or through the play-offs
static func promoted(w: World, l: League, n: int) -> Array:
	var t := l.table(w)
	for c in w.cups:
		if c.code == "play." + l.code and c.winner >= 0:
			var out := t.slice(0, n - 1)
			out.append(w.clubs[c.winner])
			return out
	return t.slice(0, n)


## the places that lead into the play-offs, counted from 0: [from, behind the last], or nothing
static func play_places(l: League) -> Array:
	return [l.up - 1, l.up + 3] if l.up >= 2 and l.land in PLAY_OFFS else []


## half an hour more before the penalties?
func longer(g: PackedInt32Array) -> bool:
	if rank in [7, 8]:                                                       # there the penalties come at once
		return false
	return not code in ["eng.league_cup", "fra.coupe_de_france"] or rounds[g[ROUND]].left == 2


## two rounds for the clubs of the third and fourth league, then the big ones come in
func _england(w: World, all: Array, year: int) -> void:
	var small := PackedInt32Array(all.filter(func(c): return w.leagues[c.league].level > 2).map(func(c): return c.i))
	var big := PackedInt32Array(all.filter(func(c): return w.leagues[c.league].level <= 2).map(func(c): return c.i))
	small = small.slice(0, 80)
	clubs = big + small
	alive = clubs.duplicate()
	var need := 64 - big.size()
	var a := add(small.size() + big.size(), Cup.on(year, 11, 7, 5), 1, 0, "First round")
	a.join = small
	a.target = need * 2
	var b := add(need * 2 + big.size(), Cup.on(year, 12, 5, 5), 1, 0, "Second round")
	b.target = need
	add_way(64, year)
	rounds[2].join = big
	a.draw = Cup.on(year, 10, 17, 5)


## the League Cup: 72 clubs begin in August, then the Premier League, last those who play in Europe
func _league_cup(w: World, all: Array, year: int, goes: Dictionary) -> void:
	var low := PackedInt32Array(all.filter(func(c): return w.leagues[c.league].level in [2, 3, 4]).map(func(c): return c.i))
	var top := all.filter(func(c): return w.leagues[c.league].level == 1)
	var late := top.filter(func(c): return goes.has(c.i)).slice(0, 8)
	var early := top.filter(func(c): return not late.has(c))
	clubs = PackedInt32Array(top.map(func(c): return c.i)) + low
	alive = clubs.duplicate()
	@warning_ignore("integer_division")
	var half := low.size() / 2
	var a := add(clubs.size(), Cup.on(year, 8, 11, 1), 1, 0, "First round")
	half = low.size() - half                                                 # an odd one waits
	a.join = low
	a.target = half
	a.draw = w.day
	var b := add(half + top.size(), Cup.on(year, 8, 25, 1), 1, 0, "Second round")
	b.join = PackedInt32Array(early.map(func(c): return c.i))
	b.target = 32 - late.size()
	add_way(32, year)
	rounds[2].join = PackedInt32Array(late.map(func(c): return c.i))


## 36 clubs, eight matches each (six in the third cup): nobody meets a club of his own country, four at home and four away
func _table(w: World, year: int) -> void:
	var r := {"left": 36, "name": "League phase", "table": true, "legs": 1, "day": 0, "day2": 0, "neutral": false, "join": PackedInt32Array(), "target": 36, "draw": 0, "drawn": true, "games": [], "wait": PackedInt32Array()}
	rounds.append(r)
	var n: int = TABLE[rank].size()
	var least := INF
	var plan := []
	var order := Array(clubs)
	for t in 12:                                                             # twelve throws of the dice, the best one counts
		for k in range(order.size() - 1, 0, -1):
			var j := w.dice.randi_range(0, k)
			var x = order[k]
			order[k] = order[j]
			order[j] = x
		var o := order.duplicate()
		var bad := 0.0
		var home := {}
		var hard := {}
		var list := []
		for q in n:
			@warning_ignore("integer_division")
			for k in o.size() / 2:
				var a: int = o[k]
				var b: int = o[o.size() - 1 - k]
				if home.get(a, 0) > home.get(b, 0) or home.get(a, 0) == home.get(b, 0) and (q + k) % 2:
					var x := a
					a = b
					b = x
				home[a] = home.get(a, 0) + 1
				list.append([q, a, b])
				if w.leagues[w.clubs[a].league].land == w.leagues[w.clubs[b].league].land:
					bad += 40
				hard[a] = hard.get(a, 0.0) + w.clubs[b].fame
				hard[b] = hard.get(b, 0.0) + w.clubs[a].fame
			o.insert(1, o.pop_back())
		@warning_ignore("integer_division")
		for k: int in order:
			bad += pow(home.get(k, 0) - n / 2, 2) * 6
		var mean := 0.0
		for k: int in hard:
			mean += hard[k] / hard.size()
		for k: int in hard:
			bad += pow((hard[k] - mean) / n, 2) * 1.5
		if bad < least:
			least = bad
			plan = list
	# then two clubs change places as long as fewer countrymen meet
	var meets := {}
	for x: Array in plan:
		for s in 2:
			if not meets.has(x[1 + s]):
				meets[x[1 + s]] = []
			meets[x[1 + s]].append(x[2 - s])
	var lands := {}
	for k: int in clubs:
		lands[k] = w.leagues[w.clubs[k].league].land
	var sits := {}                                                           # place in the plan: the club that has it now
	for k: int in clubs:
		sits[k] = k
	var clash := func(p: int) -> int:
		var n_ := 0
		for q: int in meets[p]:
			n_ += 1 if lands[sits[q]] == lands[sits[p]] else 0
		return n_
	for t in 4000:
		var p: int = clubs[w.dice.randi_range(0, clubs.size() - 1)]
		var old: int = clash.call(p)
		if old == 0:
			continue
		var q: int = clubs[w.dice.randi_range(0, clubs.size() - 1)]
		if p == q:
			continue
		old += clash.call(q)
		var x: int = sits[p]
		sits[p] = sits[q]
		sits[q] = x
		if clash.call(p) + clash.call(q) > old:
			sits[q] = sits[p]
			sits[p] = x
	for x: Array in plan:
		x[1] = sits[x[1]]
		x[2] = sits[x[2]]
	for x: Array in plan:
		var d: Array = TABLE[rank][x[0]]
		var day := Cup.on(year, d[0], d[1], 1 if rank == 1 else 3) + (1 if rank == 1 and w.dice.randf() < .5 else 0)
		r.games.append(PackedInt32Array([day, x[1], x[2], -1, -1, i, 0, 0, 0, 0, 0]))
	r.games.sort_custom(func(a, b): return a[0] < b[0])
	r.day = r.games[-1][0]


# ---------------------------------------------------------------- day by day
func round_() -> Dictionary:
	return rounds[mini(now, rounds.size() - 1)]


func tick(w: World) -> void:
	if over:
		return
	var r := round_()
	if not r.drawn:
		if r.draw > 0 and w.day >= r.draw:
			draw(w)
		return
	var open_ := false
	for g: PackedInt32Array in r.games:
		if g[GH] < 0:
			if g[DAY] <= w.day:
				w.cup_match(self, g)
			else:
				open_ = true
	if not open_:
		_next(w)


## who wins this pairing: the one match, or both together. -1 = nobody yet
func through(g: PackedInt32Array) -> int:
	if g[GH] < 0:
		return -1
	if g[HOW] == SPOT:
		return g[HOME] if g[PH] > g[PA] else g[AWAY]
	var d := g[GH] - g[GA]
	if g[LEG] == 2:
		var f := first(g)
		d += f[GA] - f[GH]
	return g[HOME] if d > 0 else g[AWAY] if d < 0 else -1


## the first of two matches between these two
func first(g: PackedInt32Array) -> PackedInt32Array:
	for x: PackedInt32Array in rounds[g[ROUND]].games:
		if x[LEG] == 1 and x[HOME] == g[AWAY] and x[AWAY] == g[HOME]:
			return x
	return PackedInt32Array([0, g[AWAY], g[HOME], 0, 0, i, g[ROUND], 0, 0, 0, 1])


## must this match have a winner today?
func decides(g: PackedInt32Array) -> bool:
	return not rounds[g[ROUND]].table and g[LEG] != 1


## a round is over: who is still in it, and when is the next draw?
func _next(w: World) -> void:
	var r := round_()
	if r.table:
		var t := order(w)
		alive = PackedInt32Array(t.slice(0, 24))
		now += 1
		var p := round_()
		p.wait = PackedInt32Array(t.slice(0, 8))
		p.seeds = t.slice(8, 24)
		p.draw = maxi(w.day + 1, Cup.before(p, 12))
		return
	var on_: Array = Array(r.wait)
	for g: PackedInt32Array in r.games:
		if g[LEG] != 1:
			on_.append(through(g))
	if r.left == 2:
		var g: PackedInt32Array = r.games[0]
		winner = through(g)
		second = g[AWAY] if winner == g[HOME] else g[HOME]
		alive = PackedInt32Array([winner])
		over = true
		years.append([Day.year(w.day), winner])
		w.news.append([w.day, "%s win the %s" % [w.clubs[winner].name, name]])
		return
	alive = PackedInt32Array(on_)
	for k in range(now + 1, rounds.size()):                                  # and those who come in later
		alive.append_array(rounds[k].join)
	now += 1
	var q := round_()
	if r.left == 24:                                                         # the first eight of the table meet the winners of the play-off
		q.seeds = Array(r.wait) + on_.filter(func(k): return not r.wait.has(k))
		on_ = q.seeds
	q.pool = on_
	q.draw = w.day + 2
	if q.day - q.draw < 4:
		q.draw = w.day + 1


static func before(r: Dictionary, days: int) -> int:
	return r.day - days


## the lots are drawn: who meets whom, and when
func draw(w: World) -> void:
	var r := round_()
	var pool: Array = r.get("pool", [])
	for k in r.join:
		if not pool.has(k):
			pool.append(k)
	if r.has("seeds") and r.left == 24:
		pool = r.seeds.duplicate()
	elif pool.is_empty():
		pool = Array(alive)
	var pairs := []
	if r.has("seeds"):                                                       # the better half is at home in the second match
		@warning_ignore("integer_division")
		var h := pool.size() / 2
		var good := pool.slice(0, h)
		var others := pool.slice(h)
		_mix(others, w.dice)
		for t in 12:                                                         # not two of one country, if it can be helped
			for k in h:
				if _same(w, good[k], others[k]):
					var j := w.dice.randi_range(0, h - 1)
					var x = others[k]
					others[k] = others[j]
					others[j] = x
		for k in h:
			pairs.append([others[k], good[k]])
	else:
		var many := pool.size() - int(r.target)                              # so many matches; the weakest play, the others wait
		if many * 2 < pool.size():
			pool.sort_custom(func(a, b): return w.leagues[w.clubs[a].league].level * 100 - w.clubs[a].fame > w.leagues[w.clubs[b].league].level * 100 - w.clubs[b].fame)
			r.wait = PackedInt32Array(pool.slice(many * 2))
			pool = pool.slice(0, many * 2)
		_mix(pool, w.dice)
		@warning_ignore("integer_division")
		for k in pool.size() / 2:
			var a: int = pool[k * 2]
			var b: int = pool[k * 2 + 1]
			if land in ["Spain", "Germany", "France", "Netherlands"] and w.leagues[w.clubs[b].league].level > w.leagues[w.clubs[a].league].level and not r.neutral:   # there the small one plays at home
				pairs.append([b, a])
			else:
				pairs.append([a, b])
	_mix(pairs, w.dice)
	r.games = []
	var book := w.diary()
	for p: Array in pairs:
		for leg in ([1, 2] if r.legs == 2 else [0]):
			var g := PackedInt32Array([0, p[0] if leg != 2 else p[1], p[1] if leg != 2 else p[0], -1, -1, i, now, 0, 0, 0, leg])
			var want: int = r.day if leg != 2 else r.day2
			if r.games.size() % 2 and Day.week(want) in [1, 5]:              # Tuesday and Wednesday, Saturday and Sunday
				want += 1
			g[DAY] = w.room(book, g, maxi(want, w.day + 3))
			World._note(book, g)
			r.games.append(g)
	r.drawn = true
	r.drawn_on = w.day
	if not w.catching_up:
		var some := {}
		for g in r.games:
			w.clear_way(book, g)
			for k in [HOME, AWAY]:
				some[w.clubs[g[k]].league] = true
		for k: int in some:
			w.leagues[k].sort()
	r.games.sort_custom(func(a, b): return a[DAY] < b[DAY])


static func _mix(a: Array, dice: RandomNumberGenerator) -> void:
	for k in range(a.size() - 1, 0, -1):
		var j := dice.randi_range(0, k)
		var x = a[k]
		a[k] = a[j]
		a[j] = x


static func _same(w: World, a: int, b: int) -> bool:
	return w.leagues[w.clubs[a].league].land == w.leagues[w.clubs[b].league].land


# ---------------------------------------------------------------- the table of Europe
## {club: [played, won, drawn, lost, for, against, points]}
func rows() -> Dictionary:
	var g: Array = rounds[0].games
	var n := 0
	for x: PackedInt32Array in g:
		n += 1 if x[GH] >= 0 else 0
	if n != _seen:
		_seen = n
		_rows = {}
		for k in clubs:
			_rows[k] = PackedInt32Array([0, 0, 0, 0, 0, 0, 0])
		for x: PackedInt32Array in g:
			if x[GH] < 0:
				continue
			for s in 2:
				var r: PackedInt32Array = _rows[x[HOME + s]]
				var a := x[GH + s]
				var b := x[GA - s]
				r[0] += 1
				r[1 if a > b else 2 if a == b else 3] += 1
				r[4] += a
				r[5] += b
				r[6] += 3 if a > b else 1 if a == b else 0
				_rows[x[HOME + s]] = r
	return _rows


func order(w: World) -> Array:
	var r := rows()
	var t := Array(clubs)
	t.sort_custom(func(a: int, b: int) -> bool:
		var x: PackedInt32Array = r[a]
		var y: PackedInt32Array = r[b]
		if x[6] != y[6]:
			return x[6] > y[6]
		if x[4] - x[5] != y[4] - y[5]:
			return x[4] - x[5] > y[4] - y[5]
		if x[4] != y[4]:
			return x[4] > y[4]
		if x[1] != y[1]:
			return x[1] > y[1]
		return w.clubs[a].name < w.clubs[b].name)
	return t


# ---------------------------------------------------------------- how a club stands in it
## the matches of one club, played or not
func games_of(c: int) -> Array[PackedInt32Array]:
	var out: Array[PackedInt32Array] = []
	for r in rounds:
		for g: PackedInt32Array in r.games:
			if g[HOME] == c or g[AWAY] == c:
				out.append(g)
	return out


func next_of(c: int) -> PackedInt32Array:
	for g in games_of(c):
		if g[GH] < 0:
			return g
	return PackedInt32Array()


## in a few words: "4th of 36", "Third round", "Out in the last 16", "Winners"
func state(w: World, c: int) -> String:
	if not clubs.has(c):
		return "Already out" if land == w.leagues[w.clubs[c].league].land else "Not this season"
	if winner == c:
		return "Winners"
	if second == c:
		return "Lost the final"
	if alive.has(c):
		var r := round_()
		if r.table:
			var at := order(w).find(c) + 1
			return "%s of 36" % Cup.nth(at)
		for k in range(now + 1, rounds.size()):                              # the big ones come in later
			if rounds[k].join.has(c):
				return "You begin in the %s" % rounds[k].name.to_lower()
		return r.name
	for k in range(rounds.size() - 1, -1, -1):
		for g: PackedInt32Array in rounds[k].games:
			if (g[HOME] == c or g[AWAY] == c) and not rounds[k].table:
				return "Out: %s" % rounds[k].name.to_lower()
	return "Out after the league phase" if rank in [1, 2, 3] else "Out"


static func nth(n: int) -> String:
	return "%d%s" % [n, "th" if n % 100 in [11, 12, 13] else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")]


## the round a match belongs to, for the head of a page: "FA Cup, third round" or "Champions League, matchday 7"
func title(g: PackedInt32Array) -> String:
	var r: Dictionary = rounds[g[ROUND]]
	if r.table:
		var n := 1
		for x in games_of(g[HOME]):
			if x[DAY] < g[DAY] and rounds[x[ROUND]].table:
				n += 1
		return "%s, matchday %d" % [name, n]
	return "%s, %s%s" % [name, r.name.to_lower(), "" if g[LEG] == 0 else ", first match" if g[LEG] == 1 else ", second match"]


## where it is played
func ground(w: World, g: PackedInt32Array) -> String:
	if not rounds[g[ROUND]].neutral:
		return w.clubs[g[HOME]].ground
	return FINALS.get(code, BIG[(Day.year(g[DAY]) + rank * 5 - 2032) % BIG.size() if land == "" else hash(code) % BIG.size()]) if land == "" or FINALS.has(code) else "National Stadium"


# ---------------------------------------------------------------- money
## what a won match brings: for the round with so many clubs, or for a match of the table
func prize(left: int, l: League) -> float:
	match rank:
		1: return {36: 2.1e6, 24: 1e6, 16: 11e6, 8: 12.5e6, 4: 15e6, 2: 25e6}[left]
		2: return {36: .45e6, 24: .3e6, 16: 1.75e6, 8: 2.5e6, 4: 4.2e6, 2: 13e6}[left]
		3: return {36: .4e6, 24: .2e6, 16: .8e6, 8: 1.3e6, 4: 2.5e6, 2: 7e6}[left]
	if rank == 8:
		return 4.5e6
	if rank == 6:
		return Market.tidy({4: 4e6, 2: 34e6}.get(left, 0.0) * pow(l.rich * 2.5, .8))
	var x: float = {64: .16e6, 32: .28e6, 16: .45e6, 8: .85e6, 4: 1.6e6, 2: 4.2e6}.get(left, .08e6)
	return Market.tidy(x * (.45 if rank in [5, 7] else 1.0) * pow(l.rich, .55))
