class_name Coaches extends RefCounted
## The men who help him: five places, each with one coach of one to five stars. A better one makes the players learn faster, and costs more.
const PLACES := [
	["Attack", "Attack and technique", ["Attack", "Technique", "Set pieces"]],
	["Defence", "Defence and team shape", ["Defence", "Team shape"]],
	["Fitness", "Speed and strength, fewer injuries", ["Speed", "Strength"]],
	["Keepers", "Everything your keepers train", []],
	["Youth", "The youth team", []]]
const EACH := .045                                                           # what a star adds to what a session teaches
var men := [{}, {}, {}, {}, {}]                                              # for each place: {id, name, nation, born, stars, wage}, or nothing
var seeking := []                                                            # who would come: [place, coach]
var month := -1                                                              # when that list was made


static func fresh_ones(c: Career) -> Coaches:
	var k := Coaches.new()
	var good := clampf((c.club.fame - 58) / 14.0, 0, 2)
	for i in 5:
		var n := clampi(roundi(good + c.w.dice.randf_range(-1.1, .5)), 0, 3)
		if n > 0:
			k.men[i] = k.one(c, n)
	k.look(c)
	return k


## the best who would work for a club of this name
static func most(c: Career) -> int:
	return clampi(1 + floori((c.club.fame - 54) / 7.0), 2, 5)


func one(c: Career, stars: int) -> Dictionary:
	c.w.ids -= 1
	var nation := c.w.nation_of(c.club)
	return {"id": c.w.ids, "name": c.w.invent(nation), "nation": nation, "born": c.w.day - int(c.w.dice.randf_range(37, 62) * 365.25), "stars": stars,
		"wage": Market.tidy(Market.fair(57.0 + stars * 5.5, c.league().rich) * .34 * c.w.dice.randf_range(.9, 1.15))}


## every month other coaches look for work: two for each place
func look(c: Career) -> void:
	month = Day.parts(c.w.day)[0] * 12 + Day.parts(c.w.day)[1]
	seeking.clear()
	for i in 5:
		for j in 2:
			var n := clampi(roundi(most(c) - absf(c.w.dice.randfn(0, 1.4))), 1, 5)
			seeking.append([i, one(c, n)])


func stars(place: int) -> int:
	return int(men[place].get("stars", 0))


## by how much a session teaches more
func helps(session: String, keeper: bool) -> float:
	if keeper:
		return 1.0 + EACH * stars(3)
	for i in 3:
		if PLACES[i][2].has(session):
			return 1.0 + EACH * stars(i)
	return 1.0


func hire(c: Career, k: int) -> String:
	var q: Array = seeking[k]
	var old: Dictionary = men[q[0]]
	if not old.is_empty():                                                   # who has to go is paid for eight weeks more
		if c.club.cash < old.wage * 8:
			return "You cannot pay %s off" % old.name
		c.book("Wages and bonuses", -old.wage * 8)
	men[q[0]] = q[1]
	seeking.remove_at(k)
	return ""


func wages() -> float:
	return men.reduce(func(a, q): return a + q.get("wage", 0.0), 0.0)


func pack() -> Dictionary:
	return {"men": men, "seeking": seeking, "month": month}


static func unpack(d: Dictionary) -> Coaches:
	var k := Coaches.new()
	k.men = d.men
	k.seeking = d.seeking
	k.month = d.month
	return k
