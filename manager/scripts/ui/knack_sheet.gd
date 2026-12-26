class_name KnackSheet extends Sheet
## The special skills a man could learn. They cost points, the ones that matches bring.
var who: Footballer
var can: Array = []


func about(p: Footballer) -> KnackSheet:
	who = p
	return self


func build() -> void:
	can = range(Footballer.KNACKS.size()).filter(func(k): return Footballer.KNACKS[k][2].has(who.pos))
	can.sort_custom(func(a, b): return _rank(a) > _rank(b))
	centre(560, 62 + ceili(can.size() / 2.0) * 58)
	title = "Special skills of %s" % who.last()
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	for i in can.size():
		var k: int = can[i]
		if not who.has(k) and who.may_learn(k) and who.knacks().size() < 3:
			var r := spot(i)
			var t := add(Tap.new(str(Career.KNACK_COST), "go", 12).at(r.end.x - 66, r.get_center().y - 14, 58, 28)) as Tap
			t.sign_ = "points"
			t.tapped.connect(func():
				var s: String = g.c.teach(who, k)
				g.say(s if s else "%s has learnt it: %s" % [who.last(), Footballer.KNACKS[k][0].to_lower()])
				if s == "":
					close())


func _rank(k: int) -> float:
	return 200.0 if who.has(k) else who.s[Footballer.KNACKS[k][3]] - Footballer.KNACKS[k][4]


func spot(i: int) -> Rect2:
	@warning_ignore("integer_division")
	return Rect2(box.position.x + 16 + (i % 2) * 266, box.position.y + 48 + (i / 2) * 58, 260, 51)


func draw_inside() -> void:
	for i in can.size():
		var k: int = can[i]
		var q: Array = Footballer.KNACKS[k]
		var r := spot(i)
		var mine := who.has(k)
		Look.box(self, r, Look.hue(Color("#111b25"), Color("#202327"), .95), 5, Look.LAMP if mine else Look.hue(Color("#596c7b"), Color("#5b5f64")), 1.0)
		var on := mine or who.may_learn(k)
		Look.put(self, q[0], r.position.x + 11, r.position.y + 16, 13, Look.CHALK if on else Look.HAZE, Look.head())
		Look.put(self, q[1], r.position.x + 11, r.position.y + 35, 9.6, Look.HAZE, Look.semi(), 0, r.size.x - (84 if on and not mine else 20))
		if mine:
			Look.put(self, "He has it", r.end.x - 10, r.position.y + 16, 10.4, Look.LAMP, Look.semi(), 2)
		elif not on:
			Look.put(self, "%s %d of %d" % [Footballer.SKILLS[q[3]], roundi(who.s[q[3]]), q[4]], r.end.x - 10, r.position.y + 16, 10.4, Look.HAZE, Look.semi(), 2)
