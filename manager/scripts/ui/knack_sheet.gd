class_name KnackSheet extends Sheet
## The special skills of a man, their levels, and what he could learn. They cost points, the ones that matches bring.
var who: Footballer
var wakes := 1                                                               # 0 those that always work, 1 those that wake up in a match
var can: Array = []


func about(p: Footballer, which := -1) -> KnackSheet:
	who = p
	wakes = which
	return self


func build() -> void:
	if wakes < 0:
		wakes = 1
	can = range(Footballer.KNACKS.size()).filter(func(k): return Footballer.KNACKS[k][2].has(who.pos) and (k >= Footballer.ALWAYS) == (wakes == 1))
	can.sort_custom(func(a, b): return _rank(a) > _rank(b))
	centre(724, maxf(150, 64 + ceili(can.size() / 2.0) * 45.6))
	title = "Special skills of %s" % who.last()
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	for t in 2:
		var b := add(Tap.new(["Wake up in a match", "Always work"][t], "full" if wakes == 1 - t else "line", 11.5).at(box.position.x + 330 + t * 150, box.position.y + 10, 144, 28)) as Tap
		b.tapped.connect(func(): instead(KnackSheet.new().about(who, 1 - t)))
	for i in can.size():
		var k: int = can[i]
		var r := spot(i)
		if who.has(k):
			if who.level(k) < Footballer.TOP:
				var t := _button(r, Career.level_cost(who.level(k)))
				t.tapped.connect(func(): _after(g.c.sharpen(who, k), "%s: level %d" % [Footballer.KNACKS[k][0], who.level(k)]))
		elif who.may_learn(k) and who.knacks().size() < Footballer.MOST:
			var t := _button(r, Career.KNACK_COST)
			t.tapped.connect(func(): _after(g.c.teach(who, k), "%s has learnt it: %s" % [who.last(), Footballer.KNACKS[k][0].to_lower()]))


func _button(r: Rect2, cost: int) -> Tap:
	var t := add(Tap.new(str(cost), "go", 12).at(r.end.x - 66, r.get_center().y - 14, 58, 28)) as Tap
	t.sign_ = "points"
	return t


func _after(wrong: String, right: String) -> void:
	g.say(wrong if wrong else right)
	if wrong == "":
		g.save_game()
		instead(KnackSheet.new().about(who, wakes))


func _rank(k: int) -> float:
	return 200.0 + who.level(k) if who.has(k) else who.s[Footballer.KNACKS[k][3]] - Footballer.KNACKS[k][4]


func spot(i: int) -> Rect2:
	@warning_ignore("integer_division")
	return Rect2(box.position.x + 14 + (i % 2) * 350, box.position.y + 48 + (i / 2) * 45.6, 346, 42)


func draw_inside() -> void:
	for i in can.size():
		var k: int = can[i]
		var q: Array = Footballer.KNACKS[k]
		var r := spot(i)
		var mine := who.has(k)
		Look.box(self, r, Look.hue(Color("#111b25"), Color("#202327"), .95), 5, Look.LAMP if mine else Look.hue(Color("#596c7b"), Color("#5b5f64")), 1.0)
		var on := mine or who.may_learn(k)
		var w := Look.put(self, q[0], r.position.x + 11, r.position.y + 14, 13, Look.CHALK if on else Look.HAZE, Look.head())
		Look.put(self, q[1], r.position.x + 11, r.position.y + 31, 9.8, Look.HAZE, Look.semi(), 0, r.size.x - 82)
		if mine:
			for n in Footballer.TOP:                                         # ten small steps, as many bright as his level
				Look.fill(self, Rect2(r.position.x + 20 + w + n * 9, r.position.y + 10, 7, 7), Look.LAMP if n < who.level(k) else Color(Look.CHALK, .16), 1.5)
			if who.level(k) >= Footballer.TOP:
				Look.put(self, "Highest", r.end.x - 10, r.get_center().y, 11, Look.LAMP, Look.semi(), 2)
		elif not on:
			Look.put(self, "%s %d of %d" % [Footballer.SKILLS[q[3]], roundi(who.s[q[3]]), q[4]], r.end.x - 10, r.position.y + 14, 10.4, Look.HAZE, Look.semi(), 2)
