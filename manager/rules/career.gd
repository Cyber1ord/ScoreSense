class_name Career extends RefCounted
## The job: one club, its team, its money, its board, day after day.
## what a session costs in energy and what it teaches (a share of the growth for each of the nine skills)
const WORK := {
	"Rest": [1.3, "r", []], "Recovery": [1.7, "r", []], "Travel": [.2, "r", []],
	"Set pieces": [-1.6, "l", [0, .35, .1, 0, .1, .25, .8, .8, 0]],
	"Team shape": [-1.2, "l", [0, 0, .5, 0, .8, 0, 0, .7, .1]],
	"Attack": [-3.2, "m", [0, 1.35, .5, .25, 0, 0, .35, .9, 0]],
	"Defence": [-3.4, "m", [0, 0, .15, 0, 1.4, .35, .5, .9, .2]],
	"Speed": [-4.6, "h", [1.35, 0, 0, .25, 0, 0, 0, .5, 1.0]],
	"Strength": [-3.8, "l", [.15, 0, 0, 0, 0, 1.35, .8, .7, .5]],
	"Technique": [-2.8, "m", [0, .15, .95, 1.25, 0, 0, 0, .8, 0]]}
const SESSIONS := ["Attack", "Defence", "Speed", "Strength", "Technique", "Team shape", "Set pieces", "Recovery", "Rest"]
const WERE := {"Finishing": "Attack", "Pressing": "Speed", "Gym": "Strength", "Passing": "Technique", "Shape": "Team shape"}  # their names in older games
const BASE := .25                                                            # what a day of an ordinary life teaches, and how much more a session does
const DRILL := 1.8
const HOUSES := {
	"training": ["Training ground", "Players grow 6% faster, and one more man can do extra work", 2.3e6, 4],
	"medical": ["Medical centre", "Energy comes back 8% faster", 1.9e6, 3],
	"school": ["Academy", "Better boys every summer, and the youth team learns faster", 2.0e6, 4],
	"scouts": ["Scouts", "Better eyes. More scouts at level 4 and 7", .85e6, 2]}
const PACK := 22.0

var w: World
var club: Club
var trust := 70.0
var packs := 1
var running := 0                                                             # wins in a row
var desk: Array[Dictionary] = []
var week := {}                                                               # day: [morning, afternoon]
var extra := []                                                              # [man, skill]
var energies := []                                                           # [day, energy of the first eleven]
var house := {"training": 1, "medical": 1, "school": 1, "scouts": 1}
var works := []                                                              # {what, until, seats}
var books := {}                                                              # month: {in: {}, out: {}}
var sponsor := {}
var aims := []
var talks := {}                                                              # man's id: [refusals, day]
var slip := {}                                                               # what the last match brought
var boys := {}                                                               # ids of the club's own boys
var sacked := false
var wished: Array[Footballer] = []                                           # the men on his list
var seasons := []                                                            # [year, league, place, points]
var honours := []                                                            # what he has won: [year, kind, name, club]
var gala := {}                                                               # the season is over: who was the best, what it was for him. Until he has seen it
var piece := 40.0                                                            # how well set pieces are known, 0 to 100
var dues := []                                                               # what is still to be paid, by him (below 0) or to him: [day, sum, the man's name, the other club]
var bids := []                                                               # offers for his men: {man, club, fee, until, asked}
var grown := {}                                                              # man's id: rating at the start of the month
var told := {}                                                               # man's id: how often his contract was brought up
var scouts: Array[Dictionary] = []                                           # {name, task, until, found, seen}: the men who look for players
var known := {}                                                              # man's id: a scout has seen him, on that day


static func take(world: World, c: int) -> Career:
	var k := Career.new()
	k.w = world
	k.join(c)
	return k


func league() -> League:
	return w.leagues[club.league]


func join(c: int) -> void:
	w.me = c
	club = w.clubs[c]
	eleven = 0
	other = {}
	habit = []
	w.fill_free()
	since = w.day
	tally = [0, 0, 0, 0]
	if repute <= 0:                                                          # his first job: they know what they get
		repute = club.fame
	club.plan = Plan.new()
	club.plan.shape = "4-3-3"
	club.plan.known = {"4-3-3": 80.0, "4-2-3-1": 45.0, "4-4-2": 40.0, "3-5-2": 25.0, "5-3-2": 25.0, "3-4-3": 20.0}
	var best := -INF
	for s: String in Plan.NAMES:                                             # the formation that suits these men
		club.plan.shape = s
		club.plan.known = {s: 100.0}
		club.plan.pick(club.men, w.day)
		var x := Plan.one(club.plan.numbers(club.plan.xi, false)) - (.6 if s != "4-3-3" and s != "4-2-3-1" else 0.0)
		if x > best:
			best = x
			club.set_meta("shape", s)
	club.plan.shape = club.get_meta("shape")
	club.plan.known = {"4-3-3": 40.0, "4-2-3-1": 40.0, "4-4-2": 40.0, "3-5-2": 25.0, "5-3-2": 25.0, "3-4-3": 20.0}
	club.plan.known[club.plan.shape] = 85.0
	club.plan.pick(club.men, w.day)
	club.level = Plan.one(club.plan.numbers(club.plan.xi, false))
	var l := league()
	club.cash = Career.purse(w, club)
	var x := clampi(roundi((club.fame - 52) / 9.0), 1, 5)
	house = {"training": x, "medical": maxi(1, x - 1), "school": x, "scouts": maxi(1, x - 1)}
	trust = 70.0
	packs = 1
	running = 0
	desk.clear()
	works.clear()
	bids.clear()
	dues.clear()
	week.clear()
	extra.clear()
	energies.clear()
	sacked = false
	scouts.clear()
	star = {"until": 0, "found": [], "seen": true, "yes": []}
	drilled.clear()
	known.clear()
	lessons.clear()
	hire()
	loans = Loans.new()
	coaches = Coaches.fresh_ones(self)
	youth = Youth.fresh_ones(self)
	if not w.contract_over.is_connected(_gone):
		w.contract_over.connect(_gone)
	var y := Day.year(w.day) + (1 if Day.parts(w.day)[1] >= 7 else 0)
	sponsor = {"year": Money.shirt(club, l), "win": Market.tidy(Money.shirt(club, l) / 230.0), "until": y + w.dice.randi_range(0, 2)}
	set_aims()
	for p in club.men:
		grown[p.id] = p.rating
	for d in 4:                                                              # the days before he came
		energies.append([w.day - 4 + d, 80.0 + w.dice.randf_range(-4, 5)])
	energies.append([w.day, eleven_energy()])
	for d in 15:
		plan_day(w.day + d)
	say("board", null, "Welcome to %s" % club.short, "The board wants: %s." % aims[0].text.to_lower() if aims.size() else "", 0)
	morning()


# ---------------------------------------------------------------- those around the team
var coaches := Coaches.new()
var youth := Youth.new()
var loans := Loans.new()
var hall := Hall.new()


# ---------------------------------------------------------------- another job
var repute := 0.0                                                            # his name, on the same scale as the fame of a club
var past := []                                                               # the clubs before: [from, until, club, league, played, won, drawn, lost]
var since := 0
var tally := [0, 0, 0, 0]                                                    # matches here: played, won, drawn, lost
var left := {}                                                               # club: the houses he has built there
var vacant := {}                                                             # club: until when they look for a manager
var invited := {}                                                            # club: until when they wait for his answer
var bosses := {}                                                             # club: how often it has changed its manager
var press := {}                                                              # now: the question that waits [number, words, man's id], day: when he spoke last, words: what it does to the next match


## who sits on the bench of this club
func boss(c: Club) -> String:
	return Bosses.name_(c, w, bosses.get(c.i, 0))


## the papers have a question for him: at most one every nine days, and only when there is a reason
func _papers() -> void:
	if press.has("now") or w.day - int(press.get("day", -99)) < Press.REST:
		return
	var q := Press.occasion(self)
	if q.is_empty():
		return
	press.now = [q[0], q[1], q[2].id if q[2] else -1]
	press.day = w.day
	say("press", q[2], "The papers have a question", q[1], maxi(w.day + 1, next_match()[0]))




## what a club thinks of him: [2 they want him, 1 they would take him, 0 not yet, -1 it is his own], and in words
func wanted(c: Club) -> Array:
	if c == club and not sacked:
		return [-1, "Your club"]
	if invited.get(c.i, 0) >= w.day:
		return [2, "They want you"]
	var far := c.fame - repute
	if vacant.get(c.i, 0) >= w.day and far <= 3.0:
		return [2 if far <= 1 else 1, "They look for a manager"]
	if far <= .8:
		return [1, "They would take you"]
	return [0, "They want a bigger name"]


## who looks for a manager, and who has asked for him; the best first
func openings() -> Array[Club]:
	var out: Array[Club] = []
	for k: int in invited:
		if invited[k] >= w.day and k != club.i:
			out.append(w.clubs[k])
	for k: int in vacant:
		if vacant[k] >= w.day and k != club.i and not out.has(w.clubs[k]) and w.clubs[k].fame - repute < 6:
			out.append(w.clubs[k])
	out.sort_custom(func(a, b): return invited.has(a.i) and not invited.has(b.i) or invited.has(a.i) == invited.has(b.i) and a.fame > b.fame)
	return out


## once a week: some boards lose patience with their manager, and some of them think of him
func _jobs() -> void:
	for d: Dictionary in [vacant, invited]:
		for k: int in d.keys():
			if d[k] < w.day:
				d.erase(k)
				if is_same(d, vacant) and k != club.i:                                  # they have found somebody, and he has ideas of his own
					bosses[k] = int(bosses.get(k, 0)) + 1
					var c := w.clubs[k]
					var way := Bosses.comes(c, w, bosses[k])
					if c.league == club.league or Rivals.much(c, club) > 0:
						say("boss", null, "%s have a new manager" % c.name, "%s. %s" % [boss(c), Manner.ALL[way][1]], w.day + 9, {"club": k})
	if Day.week(w.day) != 0 and not sacked:
		return
	for l in w.leagues:
		if l.level == 9 or w.dice.randf() > .45:
			continue
		var worst: Club = null
		var most := 0.0
		var by_fame := Array(l.clubs)
		by_fame.sort_custom(func(a, b): return w.clubs[a].fame > w.clubs[b].fame)
		var t := l.table(w)
		for k in t.size():
			var x := k - by_fame.find(t[k].i) + w.dice.randf_range(0, 5)     # places behind what the money should bring
			if t[k].i != club.i and not vacant.has(t[k].i) and x > most:
				most = x
				worst = t[k]
		if worst and (most > 6 or l.over and w.dice.randf() < .5):
			vacant[worst.i] = w.day + w.dice.randi_range(12, 30)
	var ask := func(low: float, high_: float) -> void:
		var some := vacant.keys().filter(func(k): return not invited.has(k) and k != club.i and w.clubs[k].fame - repute <= high_ and w.clubs[k].fame - repute >= low)
		if some.is_empty():
			return
		var c: Club = w.clubs[some[w.dice.randi_range(0, some.size() - 1)]]
		invited[c.i] = w.day + 14
		vacant[c.i] = maxi(vacant[c.i], w.day + 14)
		var l := w.leagues[c.league]
		say("job", null, "%s want you as their manager" % c.name, "%s, %s. They wait for two weeks" % [l.name if l.land in ["England", "Spain", "Germany", "Italy", "France"] else "%s, %s" % [l.name, l.land], "place %d" % l.place(w, c.i) if c.row[0] else "a new season"], w.day + 14, {"club": c.i})
	if sacked:
		for k in 3:
			ask.call(-16.0, 1.0)
	elif w.dice.randf() < .16 + (.14 if trust > 75 else 0.0):
		ask.call(-3.0, 3.0)


## he packs his things. His points, packs, honours and his name go with him; the team, the money and the houses stay
func move_to(c: int) -> void:
	var l := league()
	past.append([since, w.day, club.short, l.name, tally[0], tally[1], tally[2], tally[3]])
	left[club.i] = house.duplicate()
	for q in loans.some.duplicate():                                         # everybody goes to where he belongs
		loans.home(self, q, false)
	for p in youth.men.duplicate():
		youth.let_go(p)
	for p in club.men:
		hall.note(self, p)
	var old := club
	old.plan = Plan.new()
	old.plan.pick(old.men, w.day)
	for p in old.men:
		p.sale = false
	awards = Awards.new()
	var kept := [packs, treats, treated]
	for d: Dictionary in [talks, boys, grown, told, books, slip, gala, invited]:
		d.clear()
	slip = {}
	gala = {}
	piece = 40.0
	vacant.erase(c)
	vacant[old.i] = w.day + 12
	join(c)
	packs = kept[0]
	treats = []
	treated = {}
	if left.has(c):
		house = left[c]
		hire()


# ---------------------------------------------------------------- the desk
func say(kind: String, man: Footballer, title: String, text: String, until := 0, data := {}) -> Dictionary:
	for m in desk:                                                           # the same thing is not said twice
		if m.kind == kind and m.man == man and m.title == title:
			m.day = w.day
			m.text = text
			return m
	var m := {"kind": kind, "man": man, "title": title, "text": text, "day": w.day, "until": until if until else w.day + 7, "data": data, "seen": false}
	desk.push_front(m)
	if desk.size() > 40:
		desk.resize(40)
	return m


func morning() -> void:
	desk = desk.filter(func(m): return m.until >= w.day and (m.man == null or m.man.club == club.i or m.kind in ["news", "gone", "scout", "loan"]))
	for b: Dictionary in bids.duplicate():                                   # a release clause waits for nobody
		if b.get("door", false) and b.until < w.day and b.man.club == club.i:
			var to_ := w.clubs[b.club]
			say("money", null, "%s have paid for %s" % [to_.short, b.man.last()], accept(b), w.day + 9)
	bids = bids.filter(func(b): return b.until >= w.day and b.man.club == club.i)
	_dues()
	_papers()
	var g := next_match()
	var soon := not g.is_empty() and g[0] - w.day <= 3
	if soon:
		var tired := club.plan.xi.filter(func(p): return p != null and p.energy < 68)
		tired.sort_custom(func(a, b): return a.energy < b.energy)
		for p: Footballer in tired.slice(0, 2):
			say("tired", p, "%s is tired" % p.last(), "Rest him or give him energy", g[0])
	for p in club.men:
		if p.hurt == w.day:
			p.what = ""
			desk = desk.filter(func(m): return not (m.kind == "hurt" and m.man == p))
			say("back", p, "%s can play again" % p.last(), "He is back in training", w.day + 2)
		if Day.age(p.born, w.day) != Day.age(p.born, w.day - 1):
			var a := Day.age(p.born, w.day)
			if a == 30 and p.pos != 0 or a == 33 and p.pos == 0:
				say("old", p, "%s is %d" % [p.last(), a], "His pace will drop from now on" if p.pos else "His best years are behind him", w.day + 4)
			elif a == 17 and p.top > club.level:
				say("contract", p, "%s is 17" % p.last(), "Offer him his first real contract", w.day + 14)
	if w.day % 7 == 1:
		for p in club.men:
			if p.mood < 38:
				say("mood", p, "%s is unhappy" % p.last(), "He wants to play more" if p.apps < club.row[0] * .4 else "He is thinking about leaving", w.day + 10)
		_ending()
	var o := World.window(w.day)
	if o and not World.window(w.day - 1):
		say("window", null, "The transfer window is open", "Until %s" % Day.date(o), w.day + 5)
	elif o and o - w.day == 3:
		say("window", null, "The window closes in three days", "Then not again before %s" % Day.date(World.opens(o + 1)), o)


## what was agreed in earlier deals: payments on the first of July, and shares of men who were sold on
func _dues() -> void:
	for d: Array in dues.duplicate():
		if d[0] <= w.day:
			dues.erase(d)
			book("Transfers", d[1])
			say("money", null, "%s for %s" % ["You have paid" if d[1] < 0 else "Money", d[2]], "%s %s %s, as agreed" % [Money.text(absf(d[1])), "to" if d[1] < 0 else "from", w.clubs[d[3]].short], w.day + 6)
	for x: Array in w.shares:
		book("Transfers", x[1])
		say("money", null, "%s has been sold on" % x[0].last(), "Your share is %s" % Money.text(x[1]), w.day + 8)
	w.shares.clear()


## what he owes to others for men he has bought
func owes() -> float:
	return -dues.reduce(func(a, d): return a + minf(0, d[1]), 0.0)


## and what others still owe to him
func gets() -> float:
	return dues.reduce(func(a, d): return a + maxf(0, d[1]), 0.0)


## more than this the board does not let him owe
func may_owe() -> float:
	return (Money.tv_year(league()) + sponsor.get("year", 0.0) + Money.shop(club, league())) * Deal.WAITS


func _later(p: Footballer, fee: float, t: Dictionary, other: int, way: float) -> float:
	var x := Deal.parts(fee, w.day, t)
	for d: int in x[2]:
		dues.append([d, way * x[1], p.last(), other])
	return x[0]


## contracts that run out come up twice, half a year and ten weeks before the end; three or more in one message
func _ending() -> void:
	var men: Array[Footballer] = []
	var new := false
	for p in club.men:
		var left := p.until - w.day
		if not loans.of(p).is_empty():
			continue
		if left >= 200:
			told.erase(p.id)
		elif (p.rating > club.level - 5 or p.top > club.level + 1) and p.years(w.day) < 34:
			men.append(p)
			var turn := 1 if left > 70 else 2
			if told.get(p.id, 0) < turn:
				told[p.id] = turn
				new = true
	if not new:
		return
	men.sort_custom(func(a, b): return a.rating > b.rating)
	var months := {}
	for p in men:
		months[Day.MONTHS[Day.parts(p.until)[1] - 1]] = 1
	var when: String = "in " + months.keys()[0] if months.size() == 1 else "soon"
	desk = desk.filter(func(m): return m.kind != "ending")
	if men.size() < 3:
		for p in men:
			say("contract", p, "%s's contract ends %s" % [p.last(), when], "Renew it, or he leaves for nothing", w.day + 30)
	else:
		say("ending", null, "%d contracts end %s" % [men.size(), when], "%s, %s and %d more" % [men[0].last(), men[1].last(), men.size() - 2], w.day + 30)


## all matches of his club, league and cups, in order: those to come, or all of this season
func games(all := false) -> Array[PackedInt32Array]:
	var out := league().of(club.i, all)
	for c in w.cups:
		if c.clubs.has(club.i):
			for g in c.games_of(club.i):
				if all or g[3] < 0:
					out.append(g)
	out.sort_custom(func(a, b): return a[0] < b[0])
	return out


## the next one
func next_match() -> PackedInt32Array:
	var o := games()
	return o[0] if not o.is_empty() else PackedInt32Array()


func cup_of(g: PackedInt32Array) -> Cup:
	return w.cups[g[Cup.WHICH]] if g.size() > 5 else null


## "Premier League, matchday 18" or "FA Cup, third round"
func title(g: PackedInt32Array) -> String:
	if g.size() > 5:
		return cup_of(g).title(g)
	return "%s, matchday %d" % [league().name, club.row[0] + 1]


func ground(g: PackedInt32Array) -> String:
	return cup_of(g).ground(w, g) if g.size() > 5 else w.clubs[g[1]].ground


## the sky over the ground of this match
func weather(g: PackedInt32Array) -> String:
	return Weather.over(w.leagues[w.clubs[g[1]].league].land, g[0], g[1])


func neutral(g: PackedInt32Array) -> bool:
	return g.size() > 5 and cup_of(g).rounds[g[Cup.ROUND]].neutral


## the cups he is still in, the most important first
func my_cups() -> Array[Cup]:
	var out: Array[Cup] = []
	out.assign(w.cups.filter(func(c): return c.clubs.has(club.i) or c.land == league().land and c.rank in [0, 5]))
	var worth := {0: 2, 1: 9, 2: 8, 3: 7, 5: 3, 6: 10, 7: 1, 8: 6, 11: 9, 12: 8, 13: 9, 14: 8}
	out.sort_custom(func(a, b): return worth[a.rank] > worth[b.rank])
	return out


func match_today() -> PackedInt32Array:
	var g := next_match()
	return g if not g.is_empty() and g[0] <= w.day else PackedInt32Array()


# ---------------------------------------------------------------- training
## what the assistant suggests for a day
func suggest(d: int) -> Array:
	var before := 99
	var after := 99
	var away := false
	for g in games(true):
		if g[0] == d:
			return []
		if g[0] > d and g[0] - d < after:
			after = g[0] - d
			away = g[2] == club.i
		if g[0] < d and d - g[0] < before:
			before = d - g[0]
	if before == 1:
		return ["Recovery", "Rest"]
	if after == 1:
		return ["Team shape", "Travel" if away else "Set pieces"]
	if before == 2:
		return ["Recovery", "Technique"] if after > 3 else ["Rest", "Rest"]
	if after == 2:
		return ["Technique", "Rest"]
	if after == 3:
		return ["Speed", "Team shape"]
	if after == 4:
		return ["Defence", "Attack"]
	return [["Strength", "Technique"], ["Speed", "Attack"], ["Defence", "Team shape"], ["Strength", "Attack"], ["Speed", "Set pieces"], ["Rest", "Rest"], ["Rest", "Rest"]][d % 7] if after > 8 else ["Strength", "Technique"]


## how many men may stay on after training: the better the training ground, the more
func benches() -> int:
	return mini(12, 5 + int(house.training))


func plan_day(d: int) -> Array:
	if not week.has(d):
		week[d] = suggest(d)
	return week[d]


static func back(e: float, medical: int) -> float:
	return (2.9 + .188 * (100 - e)) * (1.0 + .027 * medical)


## how much of it comes back at his age
static func years_back(y: float) -> float:
	return clampf(1.0 - maxf(0, y - 28) * .026, .62, 1.0)


## energy after a night with these sessions
func night_energy(p: Footballer, sessions: Array) -> float:
	var x := Career.back(p.energy, house.medical) * (1.0 + (Traits.at(p, Footballer.STAM, Traits.FIT) - 76) * .004) * Career.years_back(p.years(w.day))
	if p.hurt <= w.day:
		for s: String in sessions:
			x += WORK[s][0] * (1.0 if WORK[s][0] > 0 else (1.0 + maxf(0, p.years(w.day) - 31) * .03))
		for k: Array in extra:
			if k[0] == p and not sessions.is_empty() and WORK[sessions[0]][1] != "r":
				x -= 1.1
	return clampf(p.energy + x, 5, 100)


func eleven_energy() -> float:
	var x := 0.0
	var n := 0
	for p in club.plan.xi:
		if p:
			x += p.energy
			n += 1
	return x / maxi(1, n)


## the energy of the first eleven in the days to come: [[day, energy, is a match day]]
func forecast(days: int) -> Array:
	var e := eleven_energy()
	var out := []
	var play := {}
	for g in games():
		play[g[0]] = true
	for k in days:
		var d := w.day + k
		if k:
			out.append([d, e, play.has(d)])
		if play.has(d):
			e = maxf(20, e - club.plan.burns() * .97)
			out.append([d, e, true, "after"])
			e += Career.back(e, house.medical)
			continue
		e += Career.back(e, house.medical)
		for s: String in plan_day(d):
			e += WORK[s][0]
		e = clampf(e, 10, 99)
	return out


## what a man may gain in a year as things are: his age, how much he plays, the training ground
func gain(p: Footballer) -> float:
	var share := clampf(float(p.apps) / maxi(6, club.row[0]), 0, 1) if club.row[0] >= 6 else .5
	return World.rise(p.years(w.day), maxf(0, p.top - p.rating)) * (.66 + .42 * share) * (1.0 + .06 * (house.training - 2)) * float(Traits.LEARNS[Traits.man(p)[Traits.PROFESSIONAL] - 1])


## what one session is worth for a man: points of rating, if he is fit
func lesson(p: Footballer, session: String) -> float:
	var teach: Array = WORK[session][2]
	if teach.is_empty() or p.hurt > w.day:
		return 0.0
	var x := 0.0
	var weigh: Array = Footballer.WEIGH[p.pos]
	for i in 8:
		if (i == Footballer.KEEP) == (p.pos == 0 and i == Footballer.KEEP):
			x += weigh[i] * teach[i]
	return x * gain(p) / 365.25 * (DRILL if p.pos else DRILL * .72) * coaches.helps(session, p.pos == 0)


## a night: the men get their energy back, learn what they trained, and get older
func night(played: bool) -> void:
	var s: Array = [] if played else plan_day(w.day)
	var t := 1.0 / 365.25
	var hard := 0
	for d in range(w.day - 6, w.day + 1):
		for x: String in week.get(d, []):
			hard += 1 if WORK[x][1] in ["m", "h", "l"] else 0
	var work := clampf(.62 + hard * .055, .62, 1.18)
	for p in club.men:
		p.energy = night_energy(p, s)
		var a := p.years(w.day)
		var g := gain(p) * t * work if p.hurt <= w.day else 0.0
		var f := World.fall(a, p.pos == 0) * t
		if g > 0 or f > 0:
			for i in 9:
				var x := g * BASE
				for k: String in s:
					var teach: Array = WORK[k][2]
					if not teach.is_empty() and (i == Footballer.KEEP) == (p.pos == 0 and i == Footballer.KEEP):
						x += g * teach[i] * (DRILL if p.pos else DRILL * .72) * coaches.helps(k, p.pos == 0)
				p.s[i] = clampf(p.s[i] + x - f * World.FADE_BY[i], 8, 98)
			if a > 28:
				p.top = maxf(p.rating, p.top - 1.2 * t)
		for k: Array in extra:                                               # extra work on one skill: a little every day, for every age
			if k[0] == p and p.hurt <= w.day and not played:
				var room := 1.0 - smoothstep(p.top - 2, p.top + 9, p.s[k[1]])
				p.s[k[1]] = clampf(p.s[k[1]] + .011 * (1.0 + .06 * house.training) * room * (1.3 if a < 24 else 1.0 if a < 29 else .55), 8, 98)
		p.settle()
		p.top = maxf(p.top, p.rating)
		if not s.is_empty() and p.hurt <= w.day and w.dice.randf() < (.0004 if "Speed" in s else .00022) * (1.0 + maxf(0, 62 - p.energy) * .05) * (1.0 - .07 * coaches.stars(2)):
			Harm.happens(p, w.day, w.dice, .04 * house.medical)
			say("hurt", p, "%s is hurt" % p.last(), "%s in training. Back on %s" % [p.what.capitalize() if false else p.what.left(1).to_upper() + p.what.substr(1), Day.date(p.hurt)], p.hurt)
	var known: Dictionary = club.plan.known
	for k: String in known:
		known[k] = maxf(known[k] - .05, 0.0)
	for x: String in s:
		if x == "Team shape":
			for p in club.men:
				p.settled = minf(1, p.settled + .02 * float(Traits.SETTLES[Traits.man(p)[Traits.ADAPT] - 1]))
			known[club.plan.shape] = minf(100, known.get(club.plan.shape, 20.0) + 3.2)
		elif x == "Set pieces":
			piece = minf(100, piece + 3.0 * coaches.helps(x, false))
	piece = maxf(15, piece - .35)
	if played:
		known[club.plan.shape] = minf(100, known.get(club.plan.shape, 20.0) + 4.0)


# ---------------------------------------------------------------- points, and what they buy
## every match brings points. They pay for energy, for a man who is hurt or out of form; the club's money can pay as well
## what it is: [points, share of what a win brings in money, how much it gives]
const CARE := {"team": [100, .35, 18.0], "man": [25, .05, PACK], "form": [40, .09, .9], "mood": [35, .08, 12.0], "drink": [60, .20, 10.0]}
var lessons := {}                                                            # man's id: [the new position, days he has trained for it]
const KNACK_COST := 250


## points for the next level of a special skill
static func level_cost(now_: int) -> int:
	return 30 + now_ * 20


## "" = he is one level better in it
func sharpen(p: Footballer, k: int) -> String:
	if not p.has(k):
		return "He does not have it"
	var now_ := p.level(k)
	if now_ >= Footballer.TOP:
		return "That is the highest level"
	if stars < level_cost(now_):
		return "You need %d points for that" % level_cost(now_)
	tally_("Skill of %s raised" % p.last(), -level_cost(now_))
	p._level[k] = now_ + 1
	return ""


var awards := Awards.new()
var coach := {"on": false, "at": [60, 72, 82], "many": [2, 2, 1], "who": 2}  # the assistant coach and his changes
var stops := {"goalkick": false, "hurt": true, "red": true}                  # when a match stops by itself, so that he can change something
var stars := 100
var bonus := 0                                                               # the last present of points he has had
const BONUS := [1, 5000]                                                     # which present it is, and how many points


## a present of points, once for every manager. How many he got
func present() -> int:
	if bonus >= BONUS[0]:
		return 0
	bonus = BONUS[0]
	tally_("Present", BONUS[1])
	say("bonus", null, "%d bonus points" % BONUS[1], "For energy, training and special skills", w.day + 14)
	return BONUS[1]


var treats := []                                                             # [day, what]: whoever does it again within a week pays more
var treated := {}                                                            # man's id: the day a doctor looked at him


static func earned(points: int, mine_: int, theirs: int, away: bool) -> int:
	return (60 if points == 3 else 28 if points == 1 else 12) + mini(mine_, 5) * 8 + (12 if theirs == 0 else 0) + (10 if points == 3 and away else 0)


func care_cost(kind: String, money: bool) -> int:
	var n := treats.filter(func(t): return t[1] == kind and w.day - t[0] < 7).size() if kind == "team" else 0
	if money:
		return int(Market.tidy(Money.win(league()) * CARE[kind][1] * pow(1.7, n)))
	return int(round(CARE[kind][0] * pow(1.5, n) / 5.0) * 5)


## "" = done, otherwise why not
func care(kind: String, p: Footballer, money: bool) -> String:
	if kind == "team":
		if club.men.all(func(q): return q.energy > 96 or q.hurt > w.day):
			return "Nobody needs it"
	elif kind == "man" and (p.hurt > w.day or p.energy > 98):
		return "He does not need it" if p.hurt <= w.day else "He is hurt. He needs a treatment kit"
	elif kind == "form" and p.form >= 1.4:
		return "He could not be in better form"
	elif kind == "mood" and p.mood >= 92:
		return "He could not be happier"
	var cost := care_cost(kind, money)
	if kind == "man" and packs > 0:
		packs -= 1
	elif money:
		if club.cash < cost:
			return "You need %s for that" % Money.text(cost)
		book("Upkeep", -cost)
	else:
		if stars < cost:
			return "You need %d points for that" % cost
		tally_({"man": "Energy for %s" % p.last() if p else "Energy", "team": "Energy for the team", "form": "Form", "mood": "Mood"}.get(kind, "Treatment"), -cost)
	treats.append([w.day, kind])
	if treats.size() > 30:
		treats.pop_front()
	match kind:
		"team":
			for q in club.men:
				if q.hurt <= w.day:
					q.energy = minf(100, q.energy + CARE.team[2])
		"man": p.energy = minf(100, p.energy + PACK)
		"mood": p.mood = minf(100, p.mood + CARE.mood[2])
		"form": p.form = minf(1.5, p.form + CARE.form[2])
	return ""


## treatment kits, in grades: [name, points, share of what a win brings, how much sooner he is back, at most so many days]
const KITS := [["Basic kit", 50, .10, .25, 10], ["Advanced kit", 110, .25, .45, 30], ["Elite kit", 240, .60, .70, 100]]
var kits := [2, 1, 0]                                                        # what lies in the cupboard


func kit_cost(k: int, money: bool) -> int:
	return int(Market.tidy(Money.win(league()) * KITS[k][2])) if money else int(KITS[k][1])


## "" = it lies in the cupboard now
func buy_kit(k: int, money: bool) -> String:
	var cost := kit_cost(k, money)
	if money:
		if club.cash < cost:
			return "You need %s for that" % Money.text(cost)
		book("Upkeep", -cost)
	else:
		if stars < cost:
			return "You need %d points for that" % cost
		tally_("Treatment kit", -cost)
	kits[k] += 1
	return ""


## so many days sooner he is back with this kit. The medical centre helps
func kit_days(p: Footballer, k: int) -> int:
	var left := p.hurt - w.day
	if left <= 1:
		return 0
	return clampi(ceili(left * minf(.85, KITS[k][3] + .015 * house.medical)), 1, mini(KITS[k][4], left - 1))


## has this grade been used on this injury already? Each one works once
func kit_used(p: Footballer, k: int) -> bool:
	var t = treated.get(p.id)
	return t is Array and t[0] == p.hurt and t[1].has(k) or t is int and t == p.hurt and k == 0


## a kit from the cupboard. "" = done
func treat(p: Footballer, k: int) -> String:
	if p.hurt <= w.day:
		return "He is not hurt"
	if kit_days(p, k) <= 0:
		return "He is back tomorrow anyway"
	if kit_used(p, k):
		return "This kit has done what it can for him"
	if kits[k] <= 0:
		return "There is none left. Buy one first"
	var t = treated.get(p.id)
	var used: Array = t[1].duplicate() if t is Array and t[0] == p.hurt else [0] if t is int and t == p.hurt else []
	kits[k] -= 1
	p.hurt -= kit_days(p, k)
	used.append(k)
	treated[p.id] = [p.hurt, used]
	for m in desk:                                                           # what lies on his desk about it
		if m.kind == "hurt" and m.man == p:
			m.text = "%s. Back on %s" % [p.what.left(1).to_upper() + p.what.substr(1), Day.date(p.hurt)]
			m.until = p.hurt
	return ""


## a special skill for points. "" = he has it now
func teach(p: Footballer, k: int) -> String:
	if p.has(k):
		return "He has it already"
	if p.knacks().size() >= Footballer.MOST:
		return "Four special skills are the most"
	if not p.may_learn(k):
		return "He needs %s %d for that" % [Footballer.SKILLS[Footballer.KNACKS[k][3]].to_lower(), Footballer.KNACKS[k][4]]
	if stars < KNACK_COST:
		return "You need %d points for that" % KNACK_COST
	tally_("Special skill", -KNACK_COST)
	p._own.append(k)
	p._level[k] = 1
	return ""


# ---------------------------------------------------------------- skills as a prize
## what a title is worth: the level of the special skill he may give to one of his men
static func gift_level(rank: int, level_ := 1) -> int:
	if rank < 0:                                                             # a league
		return 10 if level_ == 1 else 5
	if rank in [1, 11, 13]:
		return 10
	if rank in [0, 2, 3, 12, 14]:
		return 5
	return 1


func gift(name_: String, level_: int) -> void:
	gifts.append([name_, level_])
	say("gift", null, "A special skill, level %d" % level_, "Your prize for the %s. Choose who gets it" % name_, w.day + 4000)


## one man gets the skill. Whoever has it already rises to that level, or by two if he is there. off = the skill that goes, if he has four
func give_skill(n: int, p: Footballer, k: int, off := -1) -> String:
	if n >= gifts.size():
		return "Nothing to give"
	if not Footballer.KNACKS[k][2].has(p.pos):
		return "That is nothing for a %s" % Footballer.PLACE[p.pos].to_lower()
	if not p.has(k):
		if p.knacks().size() >= Footballer.MOST:
			if off < 0:
				return "He has four special skills already"
			p._own.remove_at(p._own.find(off))
			p._level.erase(off)
		p._own.append(k)
		p._level[k] = gifts[n][1]
	else:
		if p.level(k) >= Footballer.TOP:
			return "He is at the highest level already"
		p._level[k] = mini(Footballer.TOP, maxi(p.level(k) + 2, gifts[n][1]))
	var was: Array = gifts[n]
	gifts.remove_at(n)
	for m in desk.duplicate():
		if m.kind == "gift" and m.title.ends_with(" %d" % was[1]) and m.text.contains(was[0]):
			desk.erase(m)
			break
	return ""


# ---------------------------------------------------------------- the first and the second eleven
const TWO := ["First eleven", "Second eleven"]
const PLAN_NAMES := ["Normal", "Attack", "Protect the lead", "Counter", "Against a press", "Against a deep line", "At home", "Away", "Strong opponent", "Weak opponent", "Last minutes", "Cup"]
var saved := [{}, {}, {}, {}, {}]                                            # whole plans for one press: see Plan.kept
var gifts: Array = []                                                        # titles whose prize he has not given yet: [name, level]
var eleven := 0                                                              # which of the two plays now
var other := {}                                                              # the one that waits: {xi, bench, shape, own, jobs, later}


func _keep_eleven() -> Dictionary:
	var p := club.plan
	return {"xi": p.xi.duplicate(), "bench": p.bench.duplicate(), "shape": p.shape, "own": p.own.duplicate(true), "jobs": p.jobs.duplicate(true), "later": p.later.duplicate(true)}


## the other eleven comes in. The first time it is made from the men who are not in this one
func switch_eleven(to: int) -> void:
	if to == eleven:
		return
	var p := club.plan
	var had := _keep_eleven()
	if other.is_empty():
		var rest: Array[Footballer] = []
		for q in club.men:
			if not p.xi.has(q):
				rest.append(q)
		p.jobs = {}
		p.later = []
		p.pick(rest if rest.filter(func(q): return q.pos == 0).size() and rest.size() >= 11 else club.men, w.day)
		p.fill_bench(club.men.filter(func(q): return not p.xi.has(q)), w.day)
	else:
		p.xi.assign(other.xi)
		p.bench.assign(other.bench)
		p.shape = other.shape
		p.own = other.own
		p.jobs = other.jobs
		p.later = other.later
	other = had
	eleven = to
	p.repair(club.men, w.day)


## the men of one of the two, playing or waiting
func men_of(k: int) -> Array:
	return club.plan.xi if k == eleven else other.get("xi", [])


## how many days it takes him to feel at home in another position
static func lesson_days(p: Footballer, pos: int) -> int:
	return 24 + int(Footballer.STRANGE[p.pos][pos] * 6)


## two men at a time learn a new position. "" = he begins tomorrow
func learn_place(p: Footballer, pos: int) -> String:
	if p.pos == 0 or pos == 0:
		return "Keepers stay keepers"
	if p.also.has(pos) or p.pos == pos:
		return "He can play there already"
	if not lessons.has(p.id) and lessons.size() >= 2:
		return "Two men are learning already"
	lessons[p.id] = [pos, 0]
	return ""


func _lessons() -> void:
	for p in club.men:
		if not lessons.has(p.id) or p.hurt > w.day:
			continue
		var x: Array = lessons[p.id]
		x[1] += 1
		if x[1] >= Career.lesson_days(p, x[0]):
			lessons.erase(p.id)
			p.also.append(x[0])
			p.settle()
			say("better", p, "%s has learnt a new position" % p.last(), "He can also play %s" % Footballer.PLACE[x[0]].to_lower(), w.day + 7)
	for k in lessons.keys():
		if not club.men.any(func(p): return p.id == k):
			lessons.erase(k)


## what a match teaches a man, in points of rating: more for a good mark, more for the young, most for those who are far from their best
static func learnt(p: Footballer, minutes: int, mark: float, today: int, ground: int) -> float:
	var a := p.years(today)
	var good := minutes / 90.0 * clampf(.55 + (mark - 6.0) * .45, .15, 2.2)
	var young := 1.25 if a < 21 else 1.1 if a < 24 else 1.0 if a < 28 else .7 if a < 31 else .45 if a < 34 else .3
	var room := clampf((99.0 - p.rating) / 15.0, .05, 1)                      # the best of the world hardly get better
	return maxf(.01, good * young * (.075 * room + .012 * clampf(p.top - p.rating, 0, 25)) * (1.0 + .04 * (ground - 2)))


## half time: drinks for the men on the pitch
func drink(m: Contest, side: int) -> String:
	if stars < CARE.drink[0]:
		return "You need %d points for that" % CARE.drink[0]
	tally_("Drinks for the team", -CARE.drink[0])
	var s := m.sides[side]
	for j in 11:
		if s.on[j]:
			s.energy[j] = minf(100, s.energy[j] + CARE.drink[2])
	m.stale = true
	return ""


func use_pack(p: Footballer) -> bool:
	if packs <= 0 or p.energy > 98 or p.hurt > w.day:
		return false
	packs -= 1
	p.energy = minf(100, p.energy + PACK)
	return true


# ---------------------------------------------------------------- the match
## what he can say to the team before a match: [title, what he says, what it does]
const WORDS := [
	["Stay calm", "“Keep the ball, keep your place, save your legs.”", "They run a little less and end with more energy."],
	["You are better than them", "“Go out and show it.”", ""],
	["Give everything", "“Run until you drop.”", "A stronger team today. It costs more energy."]]
const HALF := [["Save your legs", "They nod and sit down"], ["Well done, go on like this", "They look at each other and smile"], ["That is not enough", "It is very quiet in here. Then they stand up"]]  # his words at half time
var spoke := -1
var spoke_on := 0


## his words change the team a little. Favourites like to hear that they are; outsiders do not believe it
func speak(k: int) -> void:
	spoke = k
	spoke_on = w.day


func _words(s: Contest.Eleven, win: float) -> void:
	if spoke < 0 or spoke_on != w.day:
		return
	match spoke:
		0:
			s.legs = .93
		1:
			s.spirit = .055 if win > .44 else .015 if win > .32 else -.035
		2:
			s.spirit = .045
			s.legs = 1.09


## what his words at half time do. d: goals ahead
static func half_effect(k: int, d: int) -> String:
	match k:
		0: return "They run less and keep more energy for the end."
		1: return "You are ahead: it makes them believe." if d > 0 else "All level: it helps a little." if d == 0 else "You are behind: they will not believe it."
	return "You are behind and they know it: a stronger second half, tired legs." if d < 0 else "It wakes them up. It costs energy." if d == 0 else "You are ahead: they do not understand you."


func half_words(k: int, m: Contest, side: int) -> String:
	var s := m.sides[side]
	var d := s.goals - m.sides[1 - side].goals
	match k:
		0:
			s.legs *= .90
			s.spirit -= .015
		1:
			s.spirit += .05 if d > 0 else .02 if d == 0 else -.035
		2:
			s.spirit += .05 if d < 0 else .045 if d == 0 else -.03
			s.legs *= 1.07 if d <= 0 else 1.0
	m.stale = true
	return HALF[k][1]


var _met := [-1, -1]


## on the day of the match the other team is known: what the scouts see before it is what comes out of the tunnel
func meet(other: Club) -> void:
	if _met == [w.day, other.i] and other.plan.xi.size() == 11 and other.plan.xi.all(func(p): return p != null and p.can_play(w.day)):
		return
	w.prepare(other, club)
	_met = [w.day, other.i]


## the two teams and the model for today's match
func kick_off(watched: bool) -> Contest:
	var g := match_today()
	var h := w.clubs[g[1]]
	var a := w.clubs[g[2]]
	var other := a if h == club else h
	meet(other)
	club.plan.repair(club.men, w.day)
	var c := Contest.of(h, a, w.day, w.dice)
	c.brain = 1 if h == club else 0
	c.wit = WITS[level]
	c.when = TIMES[level]
	if level:                                                                # he has watched your last match and has an answer to it
		var now_ := [club.plan.calls, club.plan.v]
		if not habit.is_empty():
			club.plan.calls = PackedInt32Array(habit[0])
			club.plan.v = PackedFloat32Array(habit[1])
		c.think(c.brain, c.wit)
		club.plan.calls = now_[0]
		club.plan.v = now_[1]
		if level == 3:                                                       # on the highest level everybody plays the match of his life against you
			c.sides[c.brain].spirit += .05
	habit = [Array(club.plan.calls), Array(club.plan.v)]
	c.sky = weather(g)
	if g.size() > 5:
		c.terms(cup_of(g), g)
	else:
		c.weigh()
	var me := c.sides[0 if h == club else 1]
	me.auto = not watched
	me.coach = coach
	var o := Contest.odds(c.sides[0].rate, c.sides[1].rate)
	_words(me, o[0] if h == club else o[2])
	if press.has("words"):
		me.spirit += float(press.words[1])
		c.sides[1 if h == club else 0].spirit += float(press.words[2])
	c.hot = 1.0 + .13 * Rivals.much(h, a)
	c.stale = true
	return c


## how hard it is: how well the other managers answer his plan, and how often they do during a match
const LEVELS := ["Easy", "Normal", "Hard", "Legend"]
const WITS := [0.0, .25, .60, .85]
const TIMES := [[], [46, 70], [28, 46, 61, 76], [18, 32, 46, 57, 68, 79]]
var level := 2
var habit := []                                                              # how his team played last time: [calls, sliders]


## chances before a match: [he wins, draw, he loses]
func odds(g: PackedInt32Array) -> PackedFloat32Array:
	if g.is_empty():
		return PackedFloat32Array([0, 0, 0])
	var h := w.clubs[g[1]]
	var a := w.clubs[g[2]]
	var had := []
	for c: Club in [h, a]:
		if c != club and c.plan.xi.size() != 11:
			c.look(w.day)
		for p in c.plan.xi:                                                  # a look ahead: nobody gets tired by it
			had.append([p, p.energy if p else 0.0])
	var c := Contest.of(h, a, w.day, w.dice)
	c.neutral = neutral(g)
	c.weigh()
	var o := Contest.odds(c.sides[0].rate, c.sides[1].rate)
	c.calm(0)
	c.calm(1)
	for x: Array in had:
		if x[0]:
			x[0].energy = x[1]
	return o if h == club else PackedFloat32Array([o[2], o[1], o[0]])


## the match is over: table, money, board, mood, packs. Gives the slip.
func full_time(c: Contest) -> Dictionary:
	var g := match_today()
	var l := league()
	var i := 0 if g[1] == club.i else 1
	var me := c.sides[i]
	var it := c.sides[1 - i]
	var o := Contest.odds(c.sides[0].expect, c.sides[1].expect)
	var hoped := (o[0] if i == 0 else o[2]) * 3 + o[1]
	var head_ := title(g)
	var where := ground(g)
	var why := c.why(i)                                                      # before the plans are put away
	w.done(g, c)
	var points := 3 if me.goals > it.goals else 1 if me.goals == it.goals else 0
	var cup := cup_of(g)
	var on_ := 0                                                             # a cup match that decides: 1 through, -1 out
	if cup and cup.decides(g):
		on_ = 1 if cup.through(g) == club.i else -1
		points = 3 if on_ > 0 else 0
		hoped = ((o[0] if i == 0 else o[2]) + o[1] * .5) * 3
	var far := neutral(g)
	var rows := []
	var pay := func(kind: String, what: String, x: float) -> void:
		if absf(x) >= 1:
			rows.append([what, x])
			book(kind, x)
	running = running + 1 if points == 3 else 0
	if far:
		var n := int(w.dice.randf_range(61000, 88000)) if cup.land in ["", "England"] else int(w.dice.randf_range(38000, 66000))
		slip = {"crowd": n}
		pay.call("Tickets", "Half of the tickets", Market.tidy(n * .42 * Money.price(club, l)))
	elif i == 0:
		var n := mini(int(club.seats * .998), int(Money.crowd(club, it.club, l, w.dice) * (1 + .10 * Rivals.much(club, it.club))))
		slip = {"crowd": n}
		pay.call("Tickets", "Tickets, %s people" % Money.dots(n), Market.tidy(n * Money.price(club, l)))
	else:
		slip = {}
	if cup:
		var left: int = cup.rounds[g[Cup.ROUND]].left
		if on_ > 0:
			pay.call("Television and prizes", cup.name + (": the winners" if left == 2 else ": into the next round"), cup.prize(left, l))
		elif cup.rounds[g[Cup.ROUND]].table and points:
			pay.call("Television and prizes", cup.name, cup.prize(36, l) * (1.0 if points == 3 else .33))
	if points == 3:
		if cup == null:
			pay.call("Television and prizes", "Prize for the win", Money.win(l))
		pay.call("Sponsors", "Sponsor, %s win running" % ["", "", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"][mini(running, 10)] if running > 1 else "Sponsor, for the win", sponsor.win * mini(running, 4))
		pay.call("Sponsors", "Shirts sold", Market.tidy(Money.shop(club, l) * .0016 * (1 + .1 * me.goals)))
		var b := 0.0
		for p: Footballer in me.marks:
			b += p.bonus
		pay.call("Wages and bonuses", "Win bonus for the players", -Market.tidy(b))
	elif points == 1 and cup == null:
		pay.call("Television and prizes", "Prize for the draw", Market.tidy(Money.win(l) * .32))
	if i == 1 or far:
		pay.call("Upkeep", "Travel", -Money.travel(l))
	var sum := 0.0
	for r: Array in rows:
		sum += r[1]
	var was := trust
	var hate := Rivals.much(club, it.club)
	trust = clampf(trust + (points - hoped) * (1.9 if points - hoped > 0 else 1.6) * (1 + .22 * hate), 0, 100)
	press.erase("words")
	press.erase("now")
	desk = desk.filter(func(q): return q.kind != "press")
	var more := 0
	if points == 3:
		more = 2 if running % 3 == 0 else 1
		packs = mini(12, packs + more)                                       # nobody can hoard them
	var gains := {}
	for p: Footballer in me.marks:                                           # everybody who has played is a little better than before
		var was_ := p.rating
		var x := Career.learnt(p, me.minutes.get(p, 0), me.marks[p], w.day, house.training)
		for k in 9:
			if k == Footballer.STAM or Footballer.WEIGH[p.pos][k] > 0:
				p.s[k] = minf(98, p.s[k] + x)
		p.settle()
		p.top = maxf(p.top, p.rating)
		gains[p] = p.rating - was_
	var bright := Career.earned(points, me.goals, it.goals, i == 1)
	tally_("Match against %s" % it.club.short, bright)
	tally[0] += 1
	tally[1 if points == 3 else 2 if points == 1 else 3] += 1
	repute = clampf(repute + clampf((points - hoped) * .05, -.10, .13), 40, 95)
	var up := 0.0
	for p in club.men:
		var plays := me.marks.has(p)
		var x := (points - hoped) * 1.4 * (1 + .25 * hate) + (1.2 if plays else -.9 * clampf((p.rating - club.level + 6) * .18, 0, 1.6))
		if p.hurt > w.day:
			x = maxf(x, 0)
		p.mood = clampf(p.mood + x * .7 - (p.mood - 66) * .04, 5, 100)
		up += x
	for e in c.events:
		if e.kind == Contest.HURT and e.side == i and e.by.hurt > w.day:
			e.by.hurt = w.day + maxi(2, roundi((e.by.hurt - w.day) * (1.0 - .04 * house.medical)))
			say("hurt", e.by, "%s is hurt" % e.by.last(), "%s. Back on %s" % [e.by.what.left(1).to_upper() + e.by.what.substr(1), Day.date(e.by.hurt)], e.by.hurt)
		elif e.kind == Contest.RED and e.side == i:
			say("ban", e.by, "%s is banned" % e.by.last(), "He misses %s" % ("the next match" if e.by.banned == 1 else "%d matches" % e.by.banned), w.day + 9)
	var goals := []
	for e in c.events:
		if e.kind == Contest.GOAL:
			goals.append([e.minute, e.by.last() if e.by else "", e.help.last() if e.help else "", e.side, e.how])
	var scored := {}
	for e in c.events:
		if e.kind == Contest.GOAL and e.side == i and e.by:
			scored[e.by] = scored.get(e.by, 0) + 1
	slip.records = hall.match_(self, me.goals, it.goals, it.club.short, slip.get("crowd", 0) if i == 0 else 0, scored)
	var best := c.best()
	slip.stars_of = awards.star(best[0]) if best[0] else 0
	if best[0] and best[2] == i:
		tally_("Man of the match", 10)
		best[0].mood = minf(100, best[0].mood + 3)
	slip.merge({"home": c.sides[0].club, "away": c.sides[1].club, "score": [c.sides[0].goals, c.sides[1].goals], "points": points, "rows": rows, "sum": sum, "packs": more, "trust": [roundi(was), roundi(trust)], "mood": "Up" if up > 1 else "Down" if up < -1 else "Same", "goals": goals, "best": best,
		"stars": bright, "men": me.marks.keys().map(func(p): return [p, me.marks[p], p.energy, gains[p]]), "theirs": it.marks.keys().map(func(p): return [p, it.marks[p], p.energy]), "stats": [c.numbers(0), c.numbers(1)], "day": w.day, "ground": c.sides[0].club.ground})
	slip.why = why
	for k: String in ["men", "theirs"]:
		slip[k].sort_custom(func(a, b): return a[1] > b[1])
	slip.merge({"title": head_, "ground": where, "through": on_, "how": c.how, "pens": c.spots, "lead": c.lead if cup else [0, 0], "legs": cup != null and g[Cup.LEG] == 2, "leg_one": cup != null and g[Cup.LEG] == 1}, true)
	if cup:
		_after_cup(cup, g, on_, me, it)
	var plays_again := next_match()
	if not plays_again.is_empty():
		var who := w.clubs[plays_again[2] if plays_again[1] == club.i else plays_again[1]]
		var left := plays_again[0] - w.day
		slip.next = "%s wait on %s. %s" % [who.short, Day.WEEK[Day.week(plays_again[0])] if left < 7 else Day.date(plays_again[0]), "Plan two days of recovery." if left <= 4 else "You have %d days to train." % (left - 1)]
	if trust < 10:
		_sack()
	elif trust < 25:
		say("board", null, "The board is losing patience", "Win the next matches", w.day + 7)
	return slip


## what a cup match means for the club
func _after_cup(cup: Cup, g: PackedInt32Array, on_: int, me: Contest.Eleven, it: Contest.Eleven) -> void:
	var left: int = cup.rounds[g[Cup.ROUND]].left
	if on_ > 0 and left == 2:
		repute += {0: 1.0, 1: 2.2, 2: 1.6, 3: 1.2, 5: .6, 6: 1.2, 7: .3, 8: .8, 11: 2.0, 12: 1.4, 13: 1.7, 14: 1.2}[cup.rank]
		trust = clampf(trust + (4 if cup.rank == 7 else 14 if cup.rank in Cup.ABROAD else 12 if cup.rank == 6 else 9 if cup.rank == 0 else 6), 0, 100)
		tally_("%s won" % cup.name, 150)
		honours.append([Day.year(w.day), "europe" if cup.rank == 8 or cup.rank in Cup.ABROAD else "cup", cup.name, club.short])
		gift(cup.name, Career.gift_level(cup.rank))
		for p in club.men:
			p.mood = minf(100, p.mood + 9)
		var best: Footballer = null
		for p: Footballer in me.marks:
			if best == null or me.marks[p] > me.marks[best]:
				best = p
		var up := ""
		if cup.rank == 6:
			for k in w.leagues:
				if k.land == cup.land and k.level == league().level - 1:
					up = k.name
		gala = {"what": "cup", "cup": cup.name, "rank": cup.rank, "land": cup.land, "day": w.day, "other": it.club.name, "score": [me.goals, it.goals], "how": g[Cup.HOW], "pens": [maxi(g[Cup.PH], g[Cup.PA]), mini(g[Cup.PH], g[Cup.PA])], "ground": cup.ground(w, g), "mine": best, "to": up, "at": 1, "money": cup.prize(2, league())}
	elif on_ > 0:
		slip.word = "Through to the next round" if left > 4 else "You are in the final!"
	elif on_ < 0:
		slip.word = "You lose the final" if left == 2 else "Out of the %s" % cup.name if cup.rank != 6 else "No promotion this time"


# ---------------------------------------------------------------- money
var spent := []                                                              # every point that came or went, the last one first: [day, what for, how many, how many he had then]


func tally_(what: String, x: int) -> void:
	stars += x
	spent.push_front([w.day, what, x, stars])
	if spent.size() > 80:
		spent.resize(80)


func book(kind: String, x: float) -> void:
	club.cash += x
	var p := Day.parts(w.day)
	var m := p[0] * 12 + p[1] - 1
	if not books.has(m):
		books[m] = {}
	var b: Dictionary = books[m]
	b[kind] = b.get(kind, 0.0) + x


## what the accounts say for the season: {kind: sum}
func season_books() -> Dictionary:
	var out := {}
	var p := Day.parts(w.day)
	var from := (p[0] if p[1] >= 7 else p[0] - 1) * 12 + 6
	for m: int in books:
		if m >= from:
			for k: String in books[m]:
				out[k] = out.get(k, 0.0) + books[m][k]
	return out


## [in, out] of a month, or what is to be expected
func month(m: int) -> Array:
	if books.has(m) and m <= Day.parts(w.day)[0] * 12 + Day.parts(w.day)[1] - 1:
		var a := 0.0
		var b := 0.0
		for k: String in books[m]:
			if k == "Transfers" or k == "Building":
				continue
			if books[m][k] > 0:
				a += books[m][k]
			else:
				b -= books[m][k]
		return [a, b, true]
	var l := league()
	var home := 0
	var all := 0
	for g in games(true):
		var p := Day.parts(g[0])
		if p[0] * 12 + p[1] - 1 == m:
			all += 1
			home += 1 if g[1] == club.i else 0
	var x: float = home * club.fans * .95 * Money.price(club, l) + (Money.tv_year(l) + sponsor.year + Money.shop(club, l)) / 12.0 + all * Money.win(l) * .5
	if m % 12 == 4:
		x += Money.place(l, l.place(w, club.i))
	return [x, (club.wages() + coaches.wages() + loans.wages(self)) * 52 / 12.0 + Money.upkeep(club, l, levels()) / 12.0 + all * Money.win(l) * .06, false]


func levels() -> int:
	return house.values().reduce(func(a, b): return a + b, 0)


func pay_day() -> void:
	var l := league()
	if Day.week(w.day) == 0:
		book("Wages and bonuses", -club.wages() - coaches.wages() - loans.wages(self))
	var p := Day.parts(w.day)
	if p[2] == 1:
		book("Television and prizes", Money.tv_year(l) / 12.0)
		book("Sponsors", (sponsor.year + Money.shop(club, l)) / 12.0)
		book("Upkeep", -Money.upkeep(club, l, levels()) / 12.0)
		if club.cash < 0:
			trust = clampf(trust - 6, 0, 100)
			say("money", null, "The club owes money", "Sell somebody. The board is watching", w.day + 12)
		if trust > 62:                                                       # good will does not last for ever
			trust = lerpf(trust, 62, .10)
		var place := l.place(w, club.i)
		if club.row[0] > 5 and aims.size() and aims[0].kind == "place":
			trust = clampf(trust + clampf((aims[0].value - place) * .5, -3, 2.0), 0, 100)
		var better := []
		for m in club.men:
			var d: float = m.rating - grown.get(m.id, m.rating)
			if d >= .45 and floorf(m.rating) > floorf(grown.get(m.id, m.rating)):
				better.append([d, m])
			grown[m.id] = m.rating
		better.sort_custom(func(a, b): return a[0] > b[0])
		if not better.is_empty():
			say("better", better[0][1], "%s is getting better" % better[0][1].last(), "Rating %d now" % roundi(better[0][1].rating), w.day + 4)


func build_cost(what: String) -> Array:
	var l := league()
	if what == "stadium":
		var seats := maxi(500, roundi(club.seats * .066 / 500.0) * 500)
		return [Market.tidy(seats * 9500.0 * pow(l.rich, .55)), 18 + mini(30, seats / 300), seats]
	var h: Array = HOUSES[what]
	return [Market.tidy(h[2] * pow(house[what], 1.3) * pow(l.rich, .75)), int(h[3]) * int(house[what]) / 2 + 4, 0]


func building(what: String) -> Dictionary:
	for x: Dictionary in works:
		if x.what == what:
			return x
	return {}


func build(what: String) -> bool:
	var c := build_cost(what)
	if club.cash < c[0] or not building(what).is_empty() or what != "stadium" and house[what] >= 10:
		return false
	book("Building", -c[0])
	works.append({"what": what, "until": w.day + c[1] * 7, "seats": c[2]})
	return true


func done_building() -> void:
	for x: Dictionary in works.duplicate():
		if x.until <= w.day:
			works.erase(x)
			if x.what == "stadium":
				club.seats += x.seats
				say("built", null, "The new stand is open", "%s seats now" % Money.dots(club.seats), w.day + 6)
			else:
				house[x.what] += 1
				hire()
				say("built", null, "%s: level %d" % [HOUSES[x.what][0], house[x.what]], HOUSES[x.what][1], w.day + 6)


# ---------------------------------------------------------------- special training: one man, one drill, for points
const DRILL_COST := 40
const DRILLS := 3                                                            # so many on one day, and nobody twice
var drilled := {}                                                            # man's id: the day of his last special training


## what this drill would give him: nine numbers
func drill_gives(p: Footballer, session: String) -> PackedFloat32Array:
	var out := PackedFloat32Array()
	out.resize(9)
	var teach: Array = WORK[session][2]
	var a := p.years(w.day)
	for i in 9:
		if teach.is_empty() or teach[i] < .3 or (i == Footballer.KEEP) != (p.pos == 0) and i in [Footballer.KEEP, Footballer.SHOOT, Footballer.DRIB]:
			continue
		var room_ := 1.0 - smoothstep(p.top - 1, p.top + 9, p.s[i])
		out[i] = .34 * minf(1.35, teach[i]) * room_ * (1.35 if a < 22 else 1.15 if a < 25 else 1.0 if a < 29 else .55) * (1.0 + .04 * house.training)
	return out


## keepers get most from "Defence": there their own skill is trained
func drill_list(p: Footballer) -> Array:
	return ["Attack", "Defence", "Speed", "Strength", "Technique"] if p.pos else ["Defence", "Strength", "Speed"]


## the drill that lifts his rating most
func best_drill(p: Footballer) -> String:
	var best_ := ""
	var most := -1.0
	for s: String in drill_list(p):
		var x := 0.0
		var g := drill_gives(p, s)
		for i in 9:
			x += g[i] * (Footballer.WEIGH[p.pos][i] if i < Footballer.WEIGH[p.pos].size() else .0)
		if x > most:
			most = x
			best_ = s
	return best_


func drills_left() -> int:
	return DRILLS - drilled.values().filter(func(d): return d == w.day).size()


## [what stands in the way or "", what each skill has gained]
func drill(p: Footballer, session: String) -> Array:
	if p.hurt > w.day:
		return ["He is hurt", null]
	if drilled.get(p.id, -1) == w.day:
		return ["He has trained enough for today", null]
	if drills_left() <= 0:
		return ["The coaches have time for three men a day", null]
	if p.energy < 45:
		return ["He is too tired for that", null]
	if stars < DRILL_COST:
		return ["You need %d points for that" % DRILL_COST, null]
	tally_("Special training", -DRILL_COST)
	drilled[p.id] = w.day
	var g := drill_gives(p, session)
	for i in 9:
		p.s[i] = clampf(p.s[i] + g[i], 8, 98)
	p.energy = maxf(5, p.energy - 4)
	p.settle()
	p.top = maxf(p.top, p.rating)
	return ["", g]


# ---------------------------------------------------------------- the star scout: he looks only for men with special skills
const STAR_COST := 150
var star := {"until": 0, "found": [], "seen": true, "yes": []}                # yes: the ids he has stamped


func send_star() -> String:
	if star.until > w.day:
		return "He is on the road"
	if stars < STAR_COST:
		return "You need %d points for that" % STAR_COST
	tally_("Star scout", -STAR_COST)
	star = {"until": w.day + 1, "found": [], "seen": true, "yes": []}
	return ""


## eight men of other clubs with at least one special skill, whom this club could get. Every sheet is a real player with a price: nothing is hidden, nothing is won
func star_home() -> void:
	if star.until == 0 or star.until > w.day:
		return
	star.until = 0
	var some := []
	for p: Footballer in w.men:
		if p.club < 0 or p.club == club.i or p.rating < club.level - 7 or p.age(w.day) > 31 or w.moved.has(p) or w.leagues[w.clubs[p.club].league].level > 2 and club.level > 70:
			continue
		var n := p.knacks().size()
		if n == 0:
			continue
		var x := Market.ask(p, w)
		if x > club.cash * 1.3 or Market.he_says(p, club, Market.wish(p, club, w) * 1.08, 3, 0, w) < -.15:
			continue
		some.append([p.rating * .5 + p.top * .4 + n * 1.6 + w.dice.randfn(0, 3.2 - .2 * house.scouts), p])
	some.sort_custom(func(a, b): return a[0] > b[0])
	star.found = some.slice(0, 8).map(func(x): return x[1])
	star.found.sort_custom(func(a, b): return a.rating < b.rating)           # the best one lies at the bottom of the folder
	star.seen = false
	for p: Footballer in star.found:
		known[p.id] = w.day
	if star.found.is_empty():
		say("scout", null, "The star scout is back", "Nobody who would come for the money you have", w.day + 5)
	else:
		say("scout", null, "The star scout is back", "A folder with %d players is waiting under Transfers" % star.found.size(), w.day + 5)


# ---------------------------------------------------------------- scouts
const LOOK_AGES := [["Any age", 99], ["Under 19", 18], ["Under 22", 21], ["Under 26", 25], ["Under 30", 29]]
const LOOK_PRICES := [["What I have", -1.0], ["No fee", 0.0], ["Up to €1m", 1e6], ["Up to €5m", 5e6], ["Up to €15m", 15e6], ["Up to €30m", 30e6], ["Up to €60m", 60e6]]


## one scout, two from level 4 of the department, three from level 7
func hire() -> void:
	var n := 1 + int(house.scouts >= 4) + int(house.scouts >= 7)
	while scouts.size() < n:
		scouts.append({"name": w.invent(w.nation_of(club)), "task": {"plays": _weakest(), "age": 3, "price": 0, "land": league().land}, "until": 0, "found": [], "seen": true})


## where a new man would help most: [position, who plays there, what the four best clubs of the league have there], the worst gap first
func gaps() -> Array:
	var best: Array[Club] = []
	for i in league().clubs:
		if i != club.i:
			best.append(w.clubs[i])
	best.sort_custom(func(a, b): return a.level > b.level)
	best = best.slice(0, 4)
	var out := []
	for i in 11:
		var p := club.plan.xi[i] if i < club.plan.xi.size() else null
		if p == null:
			continue
		var pos: int = club.plan.places()[i][0]
		var sum := 0.0
		for c: Club in best:
			var top := 0.0
			for q in c.men:
				top = maxf(top, q.at(pos))
			sum += top
		var there := sum / maxi(1, best.size())
		if out.any(func(x): return x[0] == pos and x[3] >= there - p.at(pos)):
			continue                                                         # two centre backs: only the weaker one counts
		out = out.filter(func(x): return x[0] != pos)
		out.append([pos, p, there, there - p.at(pos) + maxf(0, p.years(w.day) - 30) * .8])
	out.sort_custom(func(a, b): return a[3] > b[3])
	return out


## the position where the team is weakest
func _weakest() -> int:
	var g := gaps().filter(func(x): return x[0] != 0)
	return 3 if g.is_empty() else g[0][0]


## so many days on the road
func scout_days(land: String) -> int:
	var d := 3 if land == league().land else 7 if land == "" else 5
	return maxi(2, d - int(house.scouts >= 5) - int(house.scouts >= 8))


func scout_cost(land: String) -> float:
	return maxf(200, Market.tidy(40000.0 * pow(league().rich, .8) * (1.0 if land == league().land else 2.2 if land == "" else 1.6)))


func send_scout(k: int) -> bool:
	var s := scouts[k]
	var cost := scout_cost(s.task.land)
	if s.until > w.day or club.cash < cost:
		return false
	book("Upkeep", -cost)
	s.until = w.day + scout_days(s.task.land)
	s.found = []
	s.seen = true
	return true


## every morning: who has come back, and with whom in his notebook?
func scouts_home() -> void:
	for s in scouts:
		if s.until == 0 or s.until > w.day:
			continue
		s.until = 0
		s.found = _search(s.task)
		s.seen = false
		for p: Footballer in s.found:
			known[p.id] = w.day
		var n: int = s.found.size()
		var what: String = Footballer.PLACE[s.task.plays].to_lower()
		if n == 0:
			say("scout", null, "%s is back" % s.name, "No %s like that for this price. Look wider" % what, w.day + 5)
		else:
			say("scout", s.found[0], "%s is back" % s.name, "He has found %s" % many(s.task.plays, n), w.day + 5)


## 3 left backs
static func many(pos: int, n: int) -> String:
	var a := ["goalkeeper", "right back", "centre back", "left back", "holding midfielder", "midfielder", "playmaker", "right winger", "left winger", "striker"]
	return "%d %s%s" % [n, a[pos], "" if n == 1 else "s"]


func _search(task: Dictionary) -> Array:
	var limit: float = LOOK_PRICES[task.price][1]
	if limit < 0:
		limit = club.cash
	var oldest: int = LOOK_AGES[task.age][1]
	var some := []
	for p: Footballer in w.by_place[task.plays]:
		if p.club == club.i or p.club < -1 or p.age(w.day) > oldest or p.rating < club.level - 11 or w.moved.has(p):
			continue
		if task.land != "" and (p.club < 0 or w.leagues[w.clubs[p.club].league].land != task.land):
			continue
		var x := Market.ask(p, w) if p.club >= 0 else 0.0
		if x > limit or Market.he_says(p, club, Market.wish(p, club, w) * 1.08, 3, 0, w) < -.15:
			continue
		var good := p.rating * .55 + p.top * .45 - maxf(0, p.years(w.day) - 29) * .8
		some.append([good + w.dice.randfn(0, 2.6 - .2 * house.scouts), p])
	some.sort_custom(func(a, b): return a[0] > b[0])
	var out := some.slice(0, 5 + house.scouts / 4).map(func(x): return x[1])
	out.sort_custom(func(a, b): return a.top > b.top)
	return out


# ---------------------------------------------------------------- transfers
## what the scouts think he can become: the truth, blurred by how good they are
## on his list, or off it again
func wish_for(p: Footballer) -> bool:
	if wished.has(p):
		wished.erase(p)
		return false
	wished.append(p)
	return true


func could_reach(p: Footballer) -> Vector2i:
	if p.top < p.rating + .5:
		return Vector2i(roundi(p.rating), roundi(p.rating))
	var near := p.club == club.i or known.has(p.id) or p.club == Youth.HERE  # they see him every day, but nobody knows what becomes of a boy
	var blur: float = clampf((25.0 - p.years(w.day)) * .75, 0, 6) * (1.0 - .09 * house.scouts) if near else maxf(0, 7.5 - house.scouts * 1.1)
	var off := (float(hash(p.id) % 1000) / 1000.0 - .5) * blur
	var m := clampf(p.top + off, p.rating, 96)
	return Vector2i(maxi(roundi(p.rating), roundi(m - blur * .45)), mini(96, roundi(m + blur * .45)))


func patience(p: Footballer) -> int:
	var t: Array = talks.get(p.id, [0, 0])
	return 3 if w.day - t[1] >= 7 else maxi(0, 3 - t[0])


## an offer to another club and its player. Gives {club: yes?, man: yes?, says}
func bid(p: Footballer, fee: float, wage: float, years: int, bonus: float, t := {}) -> Dictionary:
	var from: Club = w.clubs[p.club] if p.club >= 0 else null
	var cut := Deal.agent(p, fee, wage, t)
	var x := Deal.parts(fee, w.day, t)
	if x[0] + cut > club.cash:
		return {"club": false, "man": false, "says": "You do not have that much."}
	if x[1] > 0 and owes() + fee - x[0] > may_owe():
		return {"club": false, "man": false, "says": "The board does not want to owe more than %s." % Money.text(Market.tidy(may_owe()))}
	if from and World.window(w.day) == 0:
		return {"club": false, "man": false, "says": "The window is closed until %s." % Day.date(World.opens(w.day))}
	if club.men.size() >= 36:
		return {"club": false, "man": false, "says": "Your squad is full. Let somebody go first."}
	if patience(p) <= 0:
		return {"club": false, "man": false, "says": "%s have ended the talks. Try again in a week." % (from.short if from else p.last())}
	if from:
		var want := Market.ask(p, w)
		var least := want * (.92 + float(hash(p.id + w.day / 7) % 100) / 1000.0)
		var door := Deal.clause(p, w)
		if Deal.value(p, fee, w, t) < least and not (door > 0 and fee >= door and Deal.pay(t) == 1):
			_refused(p)
			var next := Deal.fee_for(p, maxf(want, Deal.value(p, fee, w, t) * 1.04), w, t)
			var why := "is too little for a boy of %d" % p.age(w.day) if p.age(w.day) < 21 else "is too little for one of our best men" if from.plan.xi.has(p) else "is not enough"
			return {"club": false, "man": false, "price": next, "says": "“%s %s. Come back with %s.”" % [Money.text(fee), why, Money.text(next)] if fee > want * .6 else "“%s? Please do not waste our time.”" % Money.text(fee)}
	var h := Market.he_says(p, club, wage, years, bonus, w, t)
	if h < 0:
		_refused(p)
		var wish := Market.wish(p, club, w)
		var says := "“I need at least %s a week.”" % Money.text(Market.tidy(wish * 1.08), false) if wage < wish * 1.02 else "“I want to play for a bigger club.”" if club.fame < p.rating - 4 else "“Give me a better contract and we can talk.”"
		return {"club": true, "man": false, "says": says}
	var part := Deal.settle(p, fee)
	if part and part[0] == club.i:                                           # he had sold him with a share in the next sale
		book("Transfers", part[1])
	var now_ := _later(p, fee, t, from.i, -1.0) if from else fee
	w.move(p, club, 0.0, wage, years, bonus)
	book("Transfers", -now_ - cut)
	p.clause = t.get("clause", 0.0)
	if from:
		from.cash += fee * .85
		if t.get("share", 0.0) > 0:
			p.owed = [from.i, clampf(t.share, 0, Deal.SHARE)]
	trust = clampf(trust + (1.5 if p.rating > club.level else 0.0), 0, 100)
	grown[p.id] = p.rating
	if fee > maxf(15e6, Market.worth(p, w.day) * .8):
		press.new = [p.id, w.day]
	club.plan.repair(club.men, w.day)
	say("news", p, "%s is here" % p.last(), "He signed until %d. It takes him about ten matches, or Team shape in training, to know the others" % Day.year(p.until), w.day + 4)
	return {"club": true, "man": true, "says": "“I am happy to be here.”"}


func _refused(p: Footballer) -> void:
	var t: Array = talks.get(p.id, [0, 0])
	if w.day - t[1] >= 7:
		t = [0, w.day]
	talks[p.id] = [t[0] + 1, w.day]


func renew(p: Footballer, wage: float, years: int, bonus: float) -> Dictionary:
	if not loans.of(p).is_empty():
		return {"man": false, "says": "“I belong to %s.”" % w.clubs[loans.of(p).from].short}
	if patience(p) <= 0:
		return {"man": false, "says": "He does not want to talk this week."}
	var h := Market.he_says(p, club, wage, years, bonus, w)
	if h < 0:
		_refused(p)
		return {"man": false, "says": "“I need at least %s a week.”" % Money.text(Market.tidy(Market.wish(p, club, w) * 1.05), false) if p.mood > 40 else "“I am not happy here. Let me play, then we talk.”"}
	p.wage = int(wage)
	p.bonus = int(bonus)
	p.clause = 0.0                                                           # with the old contract the door closes
	bids = bids.filter(func(b): return not (b.man == p and b.get("door", false)))
	var y := Day.year(w.day) + years + (0 if Day.parts(w.day)[1] < 7 else 0)
	p.until = maxi(Day.of(y, 6, 30), p.until)
	p.mood = minf(100, p.mood + 7)
	desk = desk.filter(func(m): return not (m.kind == "contract" and m.man == p))
	return {"man": true, "says": "“Thank you. I will give everything.”"}


## other clubs ask for his men while the window is open
func visitors() -> void:
	if World.window(w.day) == 0 or w.dice.randf() > .17 or club.men.size() <= 17:
		return
	var p: Footballer = null
	var most := -INF
	for m in club.men:
		if bids.any(func(b): return b.man == m) or w.moved.has(m):
			continue
		var x := w.dice.randf() * 3 + (2.6 if m.sale else 0.0) + (.8 if m.mood < 45 else 0.0) + (.7 if not club.plan.xi.has(m) else 0.0) + (m.rating - club.level) * .04
		if x > most:
			most = x
			p = m
	if p == null:
		return
	var price := Market.ask(p, w)
	var who: Club = null
	for k in 60:
		var c := w.clubs[w.dice.randi_range(0, w.clubs.size() - 1)]
		if c.i != club.i and c.cash > price * .8 and c.fame > p.rating - 7 and c.fame < p.rating + 6:
			who = c
			break
	if who == null:
		return
	var fee := Market.tidy(minf(who.cash, price * w.dice.randf_range(.72, 1.12)))
	var until := w.day + w.dice.randi_range(3, 6)
	var r := w.dice.randf()
	var t := {"pay": 1 if r < .62 else 2 if r < .86 else 3, "share": 0.0}
	if p.years(w.day) < 24 and p.top > p.rating + 2 and w.dice.randf() < .4:
		t.share = [.10, .15, .20][w.dice.randi_range(0, 2)]
	if t.pay > 1 or t.share > 0:
		fee = Market.tidy(minf(who.cash, Deal.fee_for(p, fee, w, t)))
	bids.append({"man": p, "club": who.i, "fee": fee, "until": until, "asked": 0, "pay": t.pay, "share": t.share})
	say("offer", p, "%s want %s" % [who.short, p.last()], "%s, answer by %s" % [Money.text(fee), Day.WEEK[Day.week(until)]], until, {"club": who.i})


## a man with a release clause: when he is worth it, somebody pays, and nobody asks his club. Only a new contract keeps him
func _doors() -> void:
	if World.window(w.day) == 0 or club.men.size() <= 14:
		return
	for p in club.men:
		if p.clause <= 0 or w.moved.has(p) or not loans.of(p).is_empty() or bids.any(func(b): return b.man == p):
			continue
		var x: float = Market.worth(p, w.day) / p.clause
		if x < .8 or w.dice.randf() > .015 + .09 * clampf(x - .8, 0, 1):
			continue
		for k in 80:
			var c := w.clubs[w.dice.randi_range(0, w.clubs.size() - 1)]
			if c.i != club.i and c.cash > p.clause and c.fame > p.rating - 6 and c.fame < p.rating + 7 and c.men.size() < 34:
				var until := w.day + 3
				bids.append({"man": p, "club": c.i, "fee": p.clause, "until": until, "asked": 0, "pay": 1, "share": 0.0, "door": true})
				say("offer", p, "%s pay the release clause of %s" % [c.short, p.last()], "%s. A new contract before %s keeps him" % [Money.text(p.clause), Day.WEEK[Day.week(until + 1)]], until, {"club": c.i})
				break


## he takes an offer: does the player go?
func accept(b: Dictionary) -> String:
	var p: Footballer = b.man
	var to := w.clubs[b.club]
	var wage := Market.tidy(Market.wish(p, to, w) * 1.06)
	if Market.he_says(p, to, wage, 4 if p.years(w.day) < 30 else 2, 0, w) < -.55 and not p.sale:
		bids.erase(b)
		if b.get("door", false):
			p.mood = minf(100, p.mood + 4)
		return "%s does not want to go to %s." % [p.last(), to.short]
	var star := p.rating > club.level + 1.5
	hall.note(self, p)
	var part := Deal.settle(p, b.fee)                                        # the club he came from may have a share in it
	var now_ := _later(p, b.fee, b, to.i, 1.0)
	w.move(p, to, 0.0, wage, 4 if p.years(w.day) < 30 else 2)
	to.cash -= b.fee
	book("Transfers", now_ - (part[1] if part and part[0] != club.i else 0.0))
	if part and part[0] != club.i:
		w.clubs[part[0]].cash += part[1]
	if b.get("share", 0.0) > 0:
		p.owed = [club.i, b.share]
	bids.erase(b)
	extra = extra.filter(func(x): return x[0] != p)
	club.plan.repair(club.men, w.day)
	if star:
		trust = clampf(trust - 4, 0, 100)
		for m in club.men:
			m.mood = maxf(5, m.mood - 2)
	return "%s goes to %s for %s." % [p.last(), to.short, Money.text(b.fee)]


## he wants more for his man
func ask_more(b: Dictionary, fee: float) -> String:
	var to := w.clubs[b.club]
	var limit := Market.ask(b.man, w) * (1.0 + float(hash(b.man.id + b.club) % 26) / 100.0)
	b.asked += 1
	if fee <= minf(limit, to.cash):
		b.fee = fee
		return "%s agree: %s." % [to.short, Money.text(fee)]
	if b.asked >= 2:
		bids.erase(b)
		return "%s have walked away." % to.short
	b.fee = Market.tidy(maxf(b.fee, minf(minf(limit, to.cash), b.fee * 1.05)))
	return "%s say %s is their last word." % [to.short, Money.text(b.fee)]


func fire(p: Footballer) -> float:
	if not loans.of(p).is_empty():
		loans.home(self, loans.of(p), false)
		return 0.0
	hall.note(self, p)
	var cost := Market.tidy(p.wage * clampf((p.until - w.day) / 7.0, 4, 60) * .5)
	book("Wages and bonuses", -cost)
	w.release(p)
	club.plan.repair(club.men, w.day)
	return cost


func _gone(p: Footballer) -> void:
	say("gone", p, "%s has left" % p.last(), "He has stopped playing" if p.club == -2 else "His contract was over", w.day + 9)


# ---------------------------------------------------------------- the board
func set_aims() -> void:
	var h := Career.hope(w, club)
	aims = [{"kind": "place", "value": h[0], "text": h[1]}, {"kind": "boys", "value": 2, "text": "Two boys under 21 in the team"}, {"kind": "money", "value": 0, "text": "No debts at the end of June"}]


## what the board of a club wants from its manager: [place, in words]
static func hope(world: World, c: Club) -> Array:
	var l := world.leagues[c.league]
	var order: Array = Array(l.clubs).map(func(k): return world.clubs[k])
	order.sort_custom(func(a: Club, b: Club): return a.fame > b.fame)
	var at := order.find(c) + 1
	var n := order.size()
	var now := l.place(world, c.i) if c.row[0] >= 8 else at
	at = roundi(at * .6 + now * .4)
	var ahead: bool = order[0] == c and c.fame - order[1].fame > 2.0
	var two: bool = n >= 16 and at <= 2 and order.find(c) < 3 and order[0].fame - c.fame < 1.6 and c.fame - order[3].fame > 2.4  # they and one more are above the rest
	var goal := 1 if ahead else 2 if at <= 2 and n < 16 or two else 4 if at <= 4 else 6 if at <= 6 else 8 if at <= 9 and n >= 16 else roundi(n / 2.0) if at <= n / 2.0 + 1 else n - maxi(1, l.down) if l.down > 0 else n - 2
	var text := "Win the league" if goal == 1 else "First or second place" if goal == 2 else "Go up to the league above" if l.up > 0 and at <= l.up + 1 else "Stay in this league" if goal >= n - 4 and l.down > 0 else "Not among the last two" if goal >= n - 3 else "A place in the top %d" % goal
	if l.up > 0 and at <= l.up + 1:
		goal = l.up
	return [goal, text]


## what a new manager gets to spend
static func purse(world: World, c: Club) -> float:
	return Market.tidy(Market.budget(c, world.leagues[c.league]) * .55)


## how things stand with an aim: [done so far, wanted, good?]
func aim_state(a: Dictionary) -> Array:
	match a.kind:
		"place":
			var p := league().place(w, club.i)
			return [p, a.value, p <= a.value]
		"boys":
			var n := club.men.filter(func(p): return p.years(w.day) < 21 and p.apps >= 5).size()
			return [n, a.value, n >= a.value]
	return [club.cash, 0, club.cash >= 0]


## the last match of his league has been played: the table is final. Who was the best, and what does it mean for his club?
func close_season(l: League) -> void:
	if club.row[0] < 5:                                                      # he only came when everything was over
		return
	var t := l.table(w)
	var at := t.find(club) + 1
	var some: Array[Footballer] = []
	var most := 1
	for k in l.clubs:
		for p in w.clubs[k].men:
			if p.apps > 0:
				some.append(p)
				most = maxi(most, p.played)
	var good := func(p: Footballer) -> float: return p.mark() + (p.rating - 70) * .012 + p.apps * .004 + (p.goals * .42 + p.helps * .24) / maxi(10, p.played)
	var often := some.filter(func(p): return p.played >= most * .45)
	often.sort_custom(func(a, b): return good.call(a) > good.call(b))
	some.sort_custom(func(a, b): return a.goals * 100 + a.helps > b.goals * 100 + b.helps)
	var eleven := []
	for place: int in [0, 1, 2, 2, 3, 4, 5, 6, 7, 9, 8]:
		var him: Footballer = null
		for p in often:
			if p.pos == place and not eleven.has(p):
				him = p
				break
		if him == null:                                                      # nobody of this position played often enough
			for p in often:
				if not eleven.has(p) and p.pos and (him == null or p.at(place) > him.at(place)):
					him = p
		eleven.append(him)
	var young: Footballer = null
	for p in often:
		if p.age(w.day) <= 21 and (young == null or good.call(p) > good.call(young)):
			young = p
	var gloves := Awards.gloves(w, l).filter(func(q): return q[0].played >= most * .45)  # the keeper with the most matches without a goal against
	var safe: Footballer = gloves[0][0] if not gloves.is_empty() else null
	var maker: Footballer = null
	for p in some:
		if p.helps > 0 and (maker == null or p.helps * 100 - p.played > maker.helps * 100 - maker.played):
			maker = p
	var mine: Footballer = null
	for p in club.men:
		if p.played >= most * .3 and (mine == null or good.call(p) > good.call(mine)):
			mine = p
	var play := Cup.play_places(l)
	var what := "title" if at == 1 else "play" if play and at > play[0] and at <= play[1] else "up" if l.up > 0 and at <= l.up else "down" if l.down > 0 and at > t.size() - l.down else "stay"
	var to := ""
	if at <= l.up or what in ["down", "play"]:
		for k in w.leagues:
			if k.land == l.land and k.level == l.level + (1 if what == "down" else -1):
				to = k.name
	if at == 1:
		honours.append([Day.year(w.day), "league", l.name, club.short])
		gift(l.name, Career.gift_level(-1, l.level))
	gala = {"league": l.name, "level": l.level, "land": l.land, "day": w.day, "at": at, "of": t.size(), "what": what, "to": to, "row": club.row.duplicate(), "money": Money.place(l, at), "scorer": some[0] if some and some[0].goals else null, "best": often[0] if often else null, "young": young, "keeper": safe, "maker": maker, "clean": gloves[0][1] if not gloves.is_empty() else 0,
		"xi": eleven, "mine": mine, "aims": aims.map(func(a): return [a.text, aim_state(a)[2]]), "first": t.slice(0, 3).map(func(c): return [c.i, c.row[6]])}
	awards.season(self, gala)


func year_end() -> void:
	var l := league()
	if club.row[0] < 5:                                                      # he only came when everything was over
		return
	var at := l.place(w, club.i)
	seasons.append([Day.year(w.day), l.name, at, club.row[6]])
	for p in club.men:
		hall.note(self, p)
	repute = clampf(lerpf(repute, maxf(repute, club.fame), .3) + clampf((Career.hope(w, club)[0] - at) * .2, -2.0, 2.0) + (1.6 if at == 1 else 0.0), 40, 95)
	var money := Money.place(l, at)
	book("Television and prizes", money)
	for a: Dictionary in aims:
		var s := aim_state(a)
		var x := 9.0 if a.kind == "place" else 3.0
		if a.kind == "place":
			trust = clampf(trust + (x if s[2] else -x * clampf((at - a.value) * .35, .5, 1.6)), 0, 100)
		else:
			trust = clampf(trust + (x if s[2] else -x), 0, 100)
	say("season", null, "Season over: place %d" % at, "%s from television for it" % Money.text(money), w.day + 20)
	var y := Day.year(w.day)
	if sponsor.until <= y:
		sponsor = {"year": Money.shirt(club, l), "win": Market.tidy(Money.shirt(club, l) / 230.0), "until": y + w.dice.randi_range(2, 4)}
		say("sponsor", null, "New shirt sponsor until June %d" % sponsor.until, "%s a year and %s for every win" % [Money.text(sponsor.year), Money.text(sponsor.win, false)], w.day + 20)
	var fair := Market.budget(club, l) * 2.2
	if club.cash > fair:                                                     # the owners do not leave everything on the table
		var take_ := (club.cash - fair) * .6
		book("Upkeep", -take_)
		say("board", null, "The owners take %s" % Money.text(take_), "%s stay for the team" % Money.text(club.cash), w.day + 20)
	if trust < 10:
		_sack()


func _sack() -> void:
	sacked = true
	repute -= 2.5
	_jobs()


## the lots of last night: he may watch them
func _drawn() -> void:
	for c in w.cups:
		if c.over or not c.alive.has(club.i) or c.rank == 6 and c.now == 0:
			continue
		var r := c.round_()
		if r.drawn and (not r.table or r.has("groups")) and r.get("drawn_on", -1) == w.day - 1 and not c.next_of(club.i).is_empty():
			say("draw", null, "%s: %s" % [c.name, "you know when the final is" if r.left == 2 else "the draw for the %s" % r.name.to_lower()], "See whom you get" if r.left > 2 else Day.full(r.games[0][0]), c.next_of(club.i)[0], {"cup": c.i, "round": c.now})


# ---------------------------------------------------------------- one day
## ends the day. A match of today has to be played first.
func next_day() -> void:
	var played: bool = not slip.is_empty() and slip.get("day", 0) == w.day
	night(played)
	youth.night(self)
	_lessons()
	pay_day()
	visitors()
	_doors()
	var before := league()
	var was_over := before.over
	var parts := Day.parts(w.day + 1)
	var turning := parts[2] == 1 and (parts[1] == 7 and before.start[0] >= 7 or parts[1] == 1 and before.start[0] < 7)
	if turning:
		if not before.over:
			w.finish(before)
		year_end()
		var had := {}
		for p in club.men:
			had[p.id] = true
		w.tick()
		for p in club.men.duplicate():
			if not had.has(p.id):
				if club.men.size() > 20:                                     # boys begin in the youth team
					club.men.erase(p)
					p.club = Youth.HERE
					p.num = 0
					youth.men.append(p)
				boys[p.id] = true
				p.top = clampf(p.top + (house.school - 3) * 1.1, p.rating, 95)
		youth.summer(self)
		set_aims()
		for c in w.cups:
			if c.rank in Cup.ABROAD and (before.start[0] >= 7) != (c.land == Cup.SOUTH) and c.clubs.has(club.i):
				var g := c.next_of(club.i)
				var r: Dictionary = c.rounds.filter(func(q): return q.join.has(club.i) or q.table)[0]
				say("board", null, "You play in the %s" % c.name, "The first match is on %s" % Day.date(g[0]) if not g.is_empty() else "You begin in the %s. The draw is on %s" % [r.name.to_lower(), Day.date(r.draw)] if r.draw > w.day else "You begin in the %s" % r.name.to_lower(), w.day + 30)
		week.clear()
	else:
		w.tick()
		if not was_over and before.over:
			close_season(before)
		if not was_over and before.over and not before.years.is_empty() and before.years[-1][1] == club.i:
			trust = clampf(trust + 12, 0, 100)
			say("title", null, "Champions!", "%s win the %s" % [club.name, before.name], w.day + 30)
			book("Television and prizes", Money.place(before, 1) * .5)
	done_building()
	_drawn()
	_jobs()
	var busy_ := {}
	for g in games():
		busy_[g[0]] = true
	for d: int in week.keys():                                               # a match has got another day: the plan follows
		if d >= w.day and busy_.has(d) != week[d].is_empty():
			week.erase(d)
	for d in 15:
		plan_day(w.day + d)
	for d: int in week.keys():
		if d < w.day - 8:
			week.erase(d)
	energies.append([w.day, eleven_energy()])
	if energies.size() > 12:
		energies.pop_front()
	club.level = Plan.one(club.plan.numbers(club.plan.xi, false)) if club.plan.xi.size() == 11 else club.level
	club.fame = lerpf(club.fame, club.level, .0006)
	club.plan.repair(club.men, w.day)
	scouts_home()
	star_home()
	loans.morning(self)
	youth.morning(self)
	awards.morning(self)
	if Day.parts(w.day)[2] == 1 or coaches.month < 0:
		coaches.look(self)
	morning()
