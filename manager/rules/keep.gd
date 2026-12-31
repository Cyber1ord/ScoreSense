class_name Keep
## Writes the whole game into one file and reads it again.
const VERSION := 1
const WHOLE := ["id", "born", "nation", "pos", "cm", "num", "club", "hurt", "banned", "yellows", "until", "wage", "bonus", "apps", "goals", "helps", "played"]
const BROKEN := ["top", "energy", "mood", "form", "marks"]
const WORDS := ["name", "what", "looks"]


static func save(path: String, c: Career) -> bool:
	var w := c.w
	var index := {}
	var whole := PackedInt64Array()
	var broken := PackedFloat32Array()
	var words := PackedStringArray()
	var also := []
	var old := []
	var sale := PackedByteArray()
	var n := w.men.size()
	whole.resize(n * WHOLE.size())
	broken.resize(n * (BROKEN.size() + 9))
	words.resize(n * 3)
	var a := 0
	var b := 0
	for i in n:
		var p := w.men[i]
		index[p] = i
		whole[a] = p.id
		whole[a + 1] = p.born
		whole[a + 2] = p.nation
		whole[a + 3] = p.pos
		whole[a + 4] = p.cm
		whole[a + 5] = p.num
		whole[a + 6] = p.club
		whole[a + 7] = p.hurt
		whole[a + 8] = p.banned
		whole[a + 9] = p.yellows
		whole[a + 10] = p.until
		whole[a + 11] = p.wage
		whole[a + 12] = p.bonus
		whole[a + 13] = p.apps
		whole[a + 14] = p.goals
		whole[a + 15] = p.helps
		whole[a + 16] = p.played
		a += 17
		broken[b] = p.top
		broken[b + 1] = p.energy
		broken[b + 2] = p.mood
		broken[b + 3] = p.form
		broken[b + 4] = p.marks
		for k in 9:
			broken[b + 5 + k] = p.s[k]
		b += 14
		words[i * 3] = p.name
		words[i * 3 + 1] = p.what
		words[i * 3 + 2] = p.looks
		also.append(p.also)
		old.append(p.old)
		sale.append(1 if p.sale else 0)
	var clubs := []
	for x in w.clubs:
		clubs.append([x.id, x.name, x.short, x.code, x.league, x.seats, x.ground, x.home_kit, x.away_kit, x.fame, x.fans, x.cash, x.power, x.level, x.due, x.row, x.last, x.titles, x.plan.shape, x.plan.v, x.plan.known, x.plan.xi.map(func(p): return index.get(p, -1)), x.plan.bench.map(func(p): return index.get(p, -1)), x.plan.takes.map(func(p): return index.get(p, -1)), x.plan.calls, x.plan.own, x.plan.jobs, x.plan.later, x.manner])
	var leagues := []
	for l in w.leagues:
		leagues.append([l.code, l.name, l.land, l.level, l.start, l.end, l.up, l.down, l.rich, l.clubs, l.games, l.next, l.over, l.years])
	var man := func(p): return index.get(p, -1)
	var in_cups := PackedInt32Array()
	in_cups.resize(n * 2)
	var per := {}
	for i in n:
		in_cups[i * 2] = w.men[i].cups
		in_cups[i * 2 + 1] = w.men[i].cup_goals
		if not w.men[i].per.is_empty():
			per[i] = w.men[i].per
	var cups := w.cups.map(func(q): return [q.code, q.name, q.land, q.rank, q.clubs, q.alive, q.rounds, q.now, q.over, q.winner, q.second, q.years])
	var knacks := {}
	var levels := {}
	for i in n:
		if w.men[i]._seen:
			knacks[i] = w.men[i]._own
		if not w.men[i]._level.is_empty():
			levels[i] = w.men[i]._level
	var terms := {}
	for i in n:
		if w.men[i].clause > 0 or w.men[i].owed:
			terms[i] = [w.men[i].clause, w.men[i].owed]
	var new_ := {}
	for p in w.men:
		if p.settled < 1:
			new_[index[p]] = p.settled
	var data := {"strangers": new_, "terms": terms, "v": VERSION, "whole": whole, "broken": broken, "words": words, "also": also, "old": old, "sale": sale, "clubs": clubs, "leagues": leagues, "nations": w.nations, "names": w.names, "day": w.day, "first": w.first_day, "me": w.me, "ids": w.ids, "news": w.news, "dice": w.dice.state, "moved": w.moved.keys().map(man), "knacks": knacks, "levels": levels, "cups": cups, "in_cups": in_cups, "per": per, "late": true, "done": w.swaps.map(func(x): return [x[0], index.get(x[1], -1), x[2], x[3], x[4]]),
		"job": {"wished": c.wished.map(man), "stops": c.stops, "trust": c.trust, "packs": c.packs, "running": c.running, "week": c.week, "energies": c.energies, "house": c.house, "works": c.works, "books": c.books, "sponsor": c.sponsor, "aims": c.aims, "talks": c.talks, "boys": c.boys, "sacked": c.sacked, "seasons": c.seasons, "piece": c.piece, "grown": c.grown, "told": c.told, "known": c.known, "honours": c.honours, "stars": c.stars, "bonus": c.bonus, "lessons": c.lessons, "treats": c.treats, "treated": c.treated, "kits": c.kits, "coach": c.coach, "awards": c.awards.pack(), "level": c.level, "habit": c.habit, "gifts": c.gifts, "saved": c.saved, "eleven": c.eleven, "other": {} if c.other.is_empty() else c.other.merged({"xi": c.other.xi.map(man), "bench": c.other.bench.map(man)}, true), "drilled": c.drilled, "star": {"until": c.star.until, "found": c.star.found.map(man), "seen": c.star.seen, "yes": c.star.yes}, "gala": _plain(c.gala, index), "scouts": c.scouts.map(func(s): return {"name": s.name, "task": s.task, "until": s.until, "found": s.found.map(man), "seen": s.seen}),
			"extra": c.extra.map(func(x): return [index.get(x[0], -1), x[1]]), "bids": c.bids.map(func(x): return [index.get(x.man, -1), x.club, x.fee, x.until, x.asked, x.get("pay", 1), x.get("share", 0.0), x.get("door", false)]), "dues": c.dues, "desk": c.desk.map(func(m): return [m.kind, index.get(m.man, -1), m.title, m.text, m.day, m.until, m.data, m.seen]), "slip_day": c.slip.get("day", 0), "repute": c.repute, "past": c.past, "since": c.since, "tally": c.tally, "left": c.left, "vacant": c.vacant, "invited": c.invited, "bosses": c.bosses, "press": c.press, "spent": c.spent, "hall": c.hall.pack(), "coaches": c.coaches.pack(), "youth": c.youth.pack(index), "loans": c.loans.pack(index)}}
	# first beside the old one, then in its place; the one before stays as well, in case the phone dies while it writes
	var f := FileAccess.open_compressed(path + ".new", FileAccess.WRITE, FileAccess.COMPRESSION_ZSTD)
	if f == null:
		return false
	f.store_var(data)
	f.close()
	var d := DirAccess.open(path.get_base_dir())
	if FileAccess.file_exists(path):
		d.rename(path, path + ".old")
	return d.rename(path + ".new", path) == OK


## a dictionary with men in it: their places in the list instead of them
static func _plain(d: Dictionary, index: Dictionary) -> Dictionary:
	var out := {}
	for k in d:
		var v = d[k]
		out[k] = [-9, index.get(v, -1)] if v is Footballer else [-8, v.map(func(p): return index.get(p, -1))] if k == "xi" else v
	return out


static func _whole(d: Dictionary, men: Array) -> Dictionary:
	var man := func(i: int): return men[i] if i >= 0 else null
	var out := {}
	for k in d:
		var v = d[k]
		out[k] = man.call(v[1]) if v is Array and v.size() == 2 and v[0] is int and v[0] == -9 else v[1].map(man) if v is Array and v.size() == 2 and v[0] is int and v[0] == -8 else v
	return out


static func there(path: String) -> bool:
	return FileAccess.file_exists(path) or FileAccess.file_exists(path + ".old")


static func read(path: String) -> Career:
	for end: String in ["", ".new", ".old"]:
		if FileAccess.file_exists(path + end):
			var c := _read(path + end)
			if c:
				return c
	return null


static func _read(path: String) -> Career:
	var f := FileAccess.open_compressed(path, FileAccess.READ, FileAccess.COMPRESSION_ZSTD)
	if f == null:
		return null
	var d = f.get_var()
	f.close()
	if not d is Dictionary or d.get("v", 0) != VERSION:
		return null
	var w := World.new()
	w.day = d.day
	w.first_day = d.first
	w.me = d.me
	w.ids = d.ids
	w.news = d.news
	w.nations = d.nations
	w.names = d.names
	w.dice.state = d.dice
	for x: Array in d.leagues:
		var l := League.new()
		l.i = w.leagues.size()
		l.code = x[0]
		l.name = x[1]
		l.land = x[2]
		l.level = x[3]
		l.start = x[4]
		l.end = x[5]
		l.up = x[6]
		l.down = x[7]
		l.rich = x[8]
		l.clubs = x[9]
		l.games.assign(x[10])
		l.next = x[11]
		l.over = x[12]
		l.years = x[13]
		w.leagues.append(l)
	for x: Array in d.clubs:
		var k := Club.new()
		k.i = w.clubs.size()
		k.id = x[0]
		k.name = x[1]
		k.short = x[2]
		k.code = x[3]
		k.league = x[4]
		k.seats = x[5]
		k.ground = x[6]
		k.home_kit = x[7]
		k.away_kit = x[8]
		k.fame = x[9]
		k.fans = x[10]
		k.cash = x[11]
		k.power = x[12]
		k.level = x[13]
		k.due = x[14]
		k.row = x[15]
		k.last = x[16]
		k.titles = x[17]
		k.plan.shape = x[18]
		k.plan.v = x[19]
		k.plan.known = x[20]
		w.clubs.append(k)
	var whole: PackedInt64Array = d.whole
	var broken: PackedFloat32Array = d.broken
	var words: PackedStringArray = d.words
	var a := 0
	var b := 0
	for i in words.size() / 3:
		var p := Footballer.new()
		p.id = whole[a]
		p.born = whole[a + 1]
		p.nation = whole[a + 2]
		p.pos = whole[a + 3]
		p.cm = whole[a + 4]
		p.num = whole[a + 5]
		p.club = whole[a + 6]
		p.hurt = whole[a + 7]
		p.banned = whole[a + 8]
		p.yellows = whole[a + 9]
		p.until = whole[a + 10]
		p.wage = whole[a + 11]
		p.bonus = whole[a + 12]
		p.apps = whole[a + 13]
		p.goals = whole[a + 14]
		p.helps = whole[a + 15]
		p.played = whole[a + 16]
		a += 17
		p.top = broken[b]
		p.energy = broken[b + 1]
		p.mood = broken[b + 2]
		p.form = broken[b + 3]
		p.marks = broken[b + 4]
		p.s = broken.slice(b + 5, b + 14)
		b += 14
		p.name = words[i * 3]
		p.what = words[i * 3 + 1]
		p.looks = words[i * 3 + 2]
		p.also = d.also[i]
		p.old = d.old[i]
		p.sale = d.sale[i] == 1
		p.settle()
		w.men.append(p)
		if p.club >= 0:
			w.clubs[p.club].men.append(p)
		elif p.club == -1:
			w.free.append(p)
	var in_cups: PackedInt32Array = d.get("in_cups", PackedInt32Array())
	for i in in_cups.size() / 2:
		w.men[i].cups = in_cups[i * 2]
		w.men[i].cup_goals = in_cups[i * 2 + 1]
	var per: Dictionary = d.get("per", {})
	for i: int in per:
		w.men[i].per = per[i]
	for x: Array in d.get("cups", []):
		var q := Cup.of(x[0], x[1], x[2], x[3])
		q.i = w.cups.size()
		q.clubs = x[4]
		q.alive = x[5]
		q.rounds.assign(x[6])
		q.now = x[7]
		q.over = x[8]
		q.winner = x[9]
		q.second = x[10]
		q.years = x[11]
		w.cups.append(q)
	var man := func(i: int): return w.men[i] if i >= 0 else null
	for i in d.clubs.size():
		w.clubs[i].plan.xi.assign(d.clubs[i][21].map(man))
		w.clubs[i].plan.bench.assign(d.clubs[i][22].map(man))
		if d.clubs[i].size() > 23:
			w.clubs[i].plan.takes = d.clubs[i][23].map(man)
			w.clubs[i].plan.takes.resize(Plan.TAKES)
		if d.clubs[i].size() > 24:
			w.clubs[i].plan.calls = d.clubs[i][24]
		if d.clubs[i].size() > 25:
			w.clubs[i].plan.own = d.clubs[i][25]
		if d.clubs[i].size() > 27:
			w.clubs[i].plan.jobs = d.clubs[i][26]
			w.clubs[i].plan.later = d.clubs[i][27]
	for i in d.clubs.size():
		if d.clubs[i].size() > 28:
			w.clubs[i].manner = d.clubs[i][28]
	var new_: Dictionary = d.get("strangers", {})
	for i: int in new_:
		w.men[i].settled = new_[i]
		w.strangers[w.men[i]] = true
	for i: int in d.moved:
		if i >= 0:
			w.moved[w.men[i]] = true
	if not d.has("cups"):
		w.join_cups()
	elif not w.leagues.any(func(l): return l.code == "x.egyp"):
		w.join_continents()
	var knacks: Dictionary = d.get("knacks", {})
	for i: int in knacks:
		w.men[i]._own = knacks[i]
		w.men[i]._seen = true
	for i: int in d.get("levels", {}):
		w.men[i]._level = d.levels[i]
	for q in w.cups:
		q.mend(w)
	if not d.has("late"):
		w.join_late()
	w.sort_places()
	var c := Career.new()
	c.w = w
	c.club = w.clubs[w.me]
	var j: Dictionary = d.job
	c.trust = j.trust
	c.packs = j.packs
	c.running = j.running
	c.week = j.week
	for on in c.week:                                                        # sessions had other names once
		c.week[on] = c.week[on].map(func(x): return Career.WERE.get(x, x))
	c.energies = j.energies
	c.house = j.house
	c.works = j.works
	c.books = j.books
	c.sponsor = j.sponsor
	c.aims = j.aims
	c.talks = j.talks
	c.boys = j.boys
	c.told = j.get("told", {})                                               # what came later than the first version is read like this
	c.sacked = j.sacked
	c.seasons = j.seasons
	c.piece = j.piece
	c.grown = j.grown
	for x: Array in j.extra:
		if x[0] >= 0:
			c.extra.append([w.men[x[0]], x[1]])
	for x: Array in j.bids:
		if x[0] >= 0:
			c.bids.append({"man": w.men[x[0]], "club": x[1], "fee": x[2], "until": x[3], "asked": x[4], "pay": x[5] if x.size() > 5 else 1, "share": x[6] if x.size() > 6 else 0.0, "door": x[7] if x.size() > 7 else false})
	c.dues = j.get("dues", [])
	var terms: Dictionary = d.get("terms", {})
	for i: int in terms:
		w.men[i].clause = terms[i][0]
		w.men[i].owed = terms[i][1]
	for x: Array in j.desk:
		c.desk.append({"kind": x[0], "man": man.call(x[1]), "title": x[2], "text": x[3], "day": x[4], "until": x[5], "data": x[6], "seen": x[7]})
	if j.slip_day:
		c.slip = {"day": j.slip_day}
	c.known = j.get("known", {})
	c.honours = j.get("honours", [])
	c.stars = j.get("stars", 100)
	c.bonus = j.get("bonus", 0)
	c.repute = j.get("repute", c.club.fame)
	c.past = j.get("past", [])
	c.since = j.get("since", w.first_day)
	c.tally = j.get("tally", [0, 0, 0, 0])
	c.left = j.get("left", {})
	c.vacant = j.get("vacant", {})
	c.invited = j.get("invited", {})
	c.bosses = j.get("bosses", {})
	c.press = j.get("press", {})
	c.spent = j.get("spent", [])
	c.lessons = j.get("lessons", {})
	c.treats = j.get("treats", [])
	c.treated = j.get("treated", {})
	c.kits = j.get("kits", c.kits)
	c.coach = j.get("coach", c.coach)
	c.stops.merge(j.get("stops", {}), true)
	c.awards = Awards.unpack(j.get("awards", {}))
	c.drilled = j.get("drilled", {})
	c.level = j.get("level", 2)
	c.habit = j.get("habit", [])
	c.gifts = j.get("gifts", [])
	c.saved = j.get("saved", c.saved)
	c.eleven = j.get("eleven", 0)
	if j.get("other"):
		c.other = j.other
		c.other.xi = c.other.xi.map(man)
		c.other.bench = c.other.bench.map(man).filter(func(p): return p != null)
	if w.free.size() < 40:
		w.fill_free()
	c.wished.assign(j.get("wished", []).filter(func(k): return k >= 0 and k < w.men.size()).map(func(k): return w.men[k]))
	w.swaps = d.get("done", []).filter(func(x): return x[1] >= 0 and x[1] < w.men.size()).map(func(x): return [x[0], w.men[x[1]], x[2], x[3], x[4]])
	if j.has("star"):
		c.star = {"until": j.star.until, "found": j.star.found.filter(func(k): return k >= 0).map(func(k): return w.men[k]), "seen": j.star.seen, "yes": j.star.yes}
	c.gala = _whole(j.get("gala", {}), w.men)
	for s: Dictionary in j.get("scouts", []):
		s.found = s.found.map(man).filter(func(p): return p != null)
		c.scouts.append(s)
	c.hire()
	if j.has("hall"):
		c.hall = Hall.unpack(j.hall)
	if j.has("loans"):
		c.coaches = Coaches.unpack(j.coaches)
		c.youth = Youth.unpack(j.youth, w.men)
		c.loans = Loans.unpack(j.loans, w.men)
	else:                                                                    # a career from before 0.34
		c.coaches = Coaches.fresh_ones(c)
		c.youth = Youth.fresh_ones(c)
	if not d.has("cups"):                                                    # cup matches have come in: the training days are planned anew
		c.week.clear()
	w.contract_over.connect(c._gone)
	return c
