class_name TrainedSheet extends Sheet
## What a day of training has brought.
var day := 0
var did := []
var jumps := []                                                              # [man, skill, value now]
var before := 0.0


func about(d: int, sessions: Array, was: Dictionary, energy: float) -> TrainedSheet:
	day = d
	did = sessions
	before = energy
	for p: Footballer in was:
		if p.s.size() != 9:
			continue
		for i in 9:
			if (i == Footballer.KEEP) != (p.pos == 0 and i == Footballer.KEEP) and i == Footballer.KEEP:
				continue
			if floorf(p.s[i]) > floorf(was[p][i]):
				jumps.append([p, i, int(p.s[i])])
	jumps.sort_custom(func(a, b): return a[0].rating > b[0].rating)
	return self


func build() -> void:
	var n := mini(4, jumps.size())
	centre(456, 118 + (n + 1) / 2 * 58 if n else 142)
	title = "Trained: %s" % " and ".join(did.filter(func(s): return s != "Travel").map(func(s): return s.to_lower()))
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


func draw_inside() -> void:
	var c := g.c
	var x := box.position.x + 18
	var y := box.position.y + 50
	if jumps.is_empty():
		Look.put(self, "Everybody has learnt a little. Nobody has made a step today.", x, y + 14, 12.5, Look.HAZE)
		y += 40
	else:
		for k in mini(4, jumps.size()):
			@warning_ignore("integer_division")
			var r := Rect2(x + (k % 2) * 214, y + (k / 2) * 58, 206, 50)
			var p: Footballer = jumps[k][0]
			Look.box(self, r, Color(Look.CHALK, .08), 5)
			Look.face(self, Rect2(r.position + Vector2(5, 5), Vector2(40, 40)), p)
			Look.put(self, p.last(), r.position.x + 53, r.position.y + 16, 12.4, Look.CHALK, Look.semi(), 0, 100)
			Look.put(self, Footballer.SKILLS[jumps[k][1]], r.position.x + 53, r.position.y + 33, 11.4, Look.HAZE)
			Look.put(self, str(jumps[k][2]), r.end.x - 10, r.get_center().y, 20, Look.FIT, Look.head(), 2)
		@warning_ignore("integer_division")
		y += (mini(4, jumps.size()) + 1) / 2 * 58 + 8
	var e := c.eleven_energy()
	Look.parts(self, [["Energy of the eleven after the night: ", Look.HAZE], [str(roundi(e)), Look.level(e), Look.bold()], [" (%+d)" % (roundi(e) - roundi(before)), Look.HAZE]], x, box.end.y - 24, 12.5)
