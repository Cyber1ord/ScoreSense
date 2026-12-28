class_name CoachSheet extends Sheet
## The assistant coach makes the changes himself: on or off, at which minutes, how many each time, and who goes off first.
const WHO := ["Off: the most tired", "Off: the worst mark", "Off: tired and weak"]
var power := Tap.new("", "full", 14)
var who := Tap.new("", "blue", 12.5)
var bits := []                                                               # for each time: [minus, plus, how many]
var done_: Callable


func about(after: Callable = Callable()) -> CoachSheet:
	done_ = after
	return self


func build() -> void:
	centre(minf(620, size.x - 30), 316)
	title = "Assistant coach: automatic changes"
	add(Tap.new("Done", "go", 13).at(box.end.x - 92, box.position.y + 8, 80, 30)).tapped.connect(close)
	add(power)
	power.tapped.connect(func():
		_c().on = not _c().on
		_fresh())
	add(who)
	who.tapped.connect(func():
		_c().who = (int(_c().who) + 1) % 3
		_fresh())
	for k in 3:
		var less := add(Tap.new("−", "blue", 17)) as Tap
		var more := add(Tap.new("+", "blue", 17)) as Tap
		var many := add(Tap.new("", "line", 12.5)) as Tap
		less.tapped.connect(func(): _move(k, -1))
		more.tapped.connect(func(): _move(k, 1))
		many.tapped.connect(func():
			_c().many[k] = (int(_c().many[k]) + 1) % 4
			_fresh())
		bits.append([less, more, many])
	_fresh()


func _c() -> Dictionary:
	return g.c.coach


func close() -> void:
	super()
	if done_.is_valid():
		done_.call()


func _move(k: int, way: int) -> void:
	var at: Array = _c().at
	var low := 15 if k == 0 else int(at[k - 1]) + 1
	var high := 89 if k == 2 else int(at[k + 1]) - 1
	at[k] = clampi(int(at[k]) + way, low, high)
	_fresh()


func _card(k: int) -> Rect2:
	var w := (box.size.x - 28 - 16) / 3
	return Rect2(box.position.x + 14 + k * (w + 8), box.position.y + 100, w, 128)


func _fresh() -> void:
	var c := _c()
	power.text = "Auto sub is on" if c.on else "Auto sub is off"
	power.kind = "go" if c.on else "line"
	power.at(box.position.x + 14, box.position.y + 50, 180, 38)
	power.queue_redraw()
	who.text = WHO[int(c.who)]
	who.at(box.position.x + 14, box.end.y - 78, 168, 34)
	who.queue_redraw()
	for k in 3:
		var r := _card(k)
		bits[k][0].at(r.position.x + 9, r.position.y + 34, 40, 40)
		bits[k][1].at(r.end.x - 49, r.position.y + 34, 40, 40)
		bits[k][2].text = ["Nobody", "1 change", "2 changes", "3 changes"][int(c.many[k])]
		bits[k][2].at(r.position.x + 9, r.end.y - 42, r.size.x - 18, 32)
		for t: Tap in bits[k]:
			t.queue_redraw()
	queue_redraw()


func draw_inside() -> void:
	var c := _c()
	Look.lines(self, "He changes players himself at the minutes you set. Every other change stays yours." if c.on else "Nobody is changed without you.", box.position.x + 208, box.position.y + 62, box.size.x - 226, 12, Look.CHALK if c.on else Look.HAZE)
	for k in 3:
		var r := _card(k)
		Look.box(self, r, Look.hue(Color(0.096, 0.166, 0.222), Color(0.140, 0.153, 0.172), .9), 6, Color(Look.FIT, .7) if c.on and int(c.many[k]) else Color(Look.CHALK, .18), 1.2)
		Look.put(self, ["First time", "Second time", "Third time"][k], r.get_center().x, r.position.y + 17, 12, Look.HAZE, Look.semi(), 1)
		Look.put(self, "%d'" % int(c.at[k]), r.get_center().x, r.position.y + 55, 30, Look.CHALK if int(c.many[k]) else Color(Look.HAZE, .6), Look.head(), 1)
	var sum: int = int(c.many[0]) + int(c.many[1]) + int(c.many[2])
	Look.lines(self, "%sA man who is hurt is changed at once. If nobody on the bench is good enough for a place, he leaves it as it is." % ("You have 5 changes in a match, so the last ones may not be made. " if sum > 5 else ""), box.position.x + 196, box.end.y - 70, box.size.x - 214, 11.6, Look.HAZE)
