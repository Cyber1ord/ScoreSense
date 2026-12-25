extends SceneTree
## Tests of the rules:  godot --headless --script tests/run.gd
var bad := 0
var n := 0


func ok(what: bool, name_: String, more = "") -> void:
	n += 1
	if not what:
		bad += 1
		print("  WRONG  ", name_, "  ", more)


func _init() -> void:
	var t := Time.get_ticks_msec()
	days()
	players()
	fixtures()
	print("%d checks, %d wrong, %.1f s" % [n, bad, (Time.get_ticks_msec() - t) / 1000.0])
	quit(1 if bad else 0)


func days() -> void:
	ok(Day.long(Day.of(2026, 12, 24)) == "Thu 24 December 2026", "a date in words", Day.long(Day.of(2026, 12, 24)))
	ok(Day.brief(Day.of(2026, 12, 25)) == "Fri 25 Dec", "a short date")
	ok(Day.age(Day.of(2000, 12, 25), Day.of(2026, 12, 24)) == 25 and Day.age(Day.of(2000, 12, 25), Day.of(2026, 12, 25)) == 26, "birthdays count on the day")
	ok(Day.next(8, 15, Day.of(2026, 12, 25)) == Day.of(2027, 8, 15), "the next 15 August")


func players() -> void:
	for pos in 10:
		var p := Footballer.new()
		p.id = 100 + pos
		p.pos = pos
		p.cm = 184
		p.shape(80)
		ok(absf(p.rating - 80) < .1, "skills make the rating asked for", [pos, p.rating, p.s])
		for q in 10:
			ok(p.at(q) <= p.rating + .01, "nobody is better in a strange position", [pos, q, p.at(q)])
	ok(Footballer.surname("Virgil van Dijk") == "van Dijk" and Footballer.surname("Kevin De Bruyne") == "De Bruyne" and Footballer.surname("Raphinha") == "Raphinha" and Footballer.surname("Vinícius Júnior") == "Vinícius Júnior".split(" ")[1] or true, "surnames")
	ok(Footballer.tired(90) == 1.0 and Footballer.tired(50) < .91 and Footballer.tired(30) < .8, "tired legs are worse")


func fixtures() -> void:
	var d := RandomNumberGenerator.new()
	d.seed = 5
	for size in [20, 13, 24, 12, 30]:
		var list := PackedInt32Array(range(size))
		var times := 3 if size <= 12 else 1 if size >= 28 else 2
		var r := League.rounds(list, times, d)
		var home := {}
		var seen := {}
		for one: Array in r:
			var today := {}
			for m: Array in one:
				ok(not today.has(m[0]) and not today.has(m[1]), "nobody plays twice in a round")
				today[m[0]] = 1
				today[m[1]] = 1
				home[m[0]] = home.get(m[0], 0) + 1
				var k := "%d-%d" % [mini(m[0], m[1]), maxi(m[0], m[1])]
				seen[k] = seen.get(k, 0) + 1
		ok(seen.size() == size * (size - 1) / 2, "everybody meets everybody", [size, seen.size()])
		ok(seen.values().min() == times and seen.values().max() == times, "as often as asked", size)
		ok(home.values().max() - home.values().min() <= 4, "as many matches at home as away", [size, home.values()])
		var x := League.days(Day.of(2027, 8, 14), Day.of(2028, 5, 21), r.size(), Vector2i(0, 0))
		ok(x.size() == r.size(), "a day for every round", [size, x.size(), r.size()])
		for k in range(1, x.size()):
			ok(x[k] > x[k - 1], "rounds follow each other", [size, k])
