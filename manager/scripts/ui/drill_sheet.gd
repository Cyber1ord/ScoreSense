class_name DrillSheet extends Sheet
## Special training: one man, one drill, and what it has given him.
var who: Footballer
var got: PackedFloat32Array
var which := ""
var was := PackedFloat32Array()
var came := 0.0


func about(p: Footballer, gained := PackedFloat32Array(), what := "", before := PackedFloat32Array()) -> DrillSheet:
	who = p
	got = gained
	which = what
	was = before
	return self


func build() -> void:
	title = "Special training" if which == "" else which
	if which != "":
		centre(430, 300)
		add(Tap.new("Go on", "go").at(box.position.x + 24, box.end.y - 52, box.size.x - 48, 38)).tapped.connect(func(): instead(DrillSheet.new().about(who)))
		return
	var n: int = g.c.drill_list(who).size()
	centre(44 + n * 144, 346)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


func card(k: int) -> Rect2:
	return Rect2(box.position.x + 26 + k * 144, box.position.y + 100, 134, 188)


func _process(dt: float) -> void:
	if which != "" and came < 1.2:
		came += dt
		queue_redraw()


func draw_inside() -> void:
	var c := g.c
	var x := box.position.x + 24
	var y := box.position.y + 48
	Look.face(self, Rect2(x, y, 44, 44), who)
	Look.put(self, who.name, x + 56, y + 14, 14.5, Look.CHALK, Look.head(), 0, 190)
	Look.put(self, "%s, %d" % [Footballer.PLACE[who.pos], who.age(c.w.day)], x + 56, y + 33, 11.4, Look.HAZE)
	Look.rate(self, Rect2(box.end.x - 62, y + 8, 38, 28), who.rating, who.pos, 19)
	if which != "":
		var n := 0
		var t := 1 - pow(1 - clampf(came / 1.0, 0, 1), 3)
		for i in 9:
			if got[i] < .01:
				continue
			var b := y + 62 + n * 24
			n += 1
			Look.put(self, Footballer.SKILLS[i], x, b, 13, Look.CHALK, Look.semi())
			Look.bar(self, Rect2(x + 120, b - 4, 160, 8), who.s[i] / 100.0, Look.FIT)
			Look.bar(self, Rect2(x + 120, b - 4, 160, 8), (who.s[i] - got[i]) / 100.0, Look.CHALK)
			Look.put(self, "%.1f" % lerpf(was[i], who.s[i], t), x + 322, b, 14, Look.CHALK, Look.head(), 2)
			Look.put(self, "+%.1f" % (got[i] * t), box.end.x - 24, b, 14, Look.FIT, Look.head(), 2)
		return
	Look.put(self, "%d of %d today" % [c.drills_left(), Career.DRILLS], box.end.x - 76, y + 22, 11.4, Look.HAZE, null, 2)
	var best := c.best_drill(who)
	var list: Array = c.drill_list(who)
	for k in list.size():
		var r := card(k)
		SessionCard.paint(self, r, list[k], c)
		var g_ := c.drill_gives(who, list[k])
		var top := 0
		for i in 9:
			if g_[i] > g_[top]:
				top = i
		Look.ring(self, r, Look.LAMP if list[k] == best else Color(Look.CHALK, .3), 7, 2.2 if list[k] == best else 1.2)
		if list[k] == best:
			Look.box(self, Rect2(r.position.x + 8, r.position.y + 8, 62, 17), Look.LAMP, 4)
			Look.put(self, "Best for him", r.position.x + 39, r.position.y + 16.5, 9.4, Color("#221800"), Look.bold(), 1)
	Look.put(self, "Each drill costs %d points. One a day for each man, three men a day." % Career.DRILL_COST, x, box.end.y - 26, 11.4, Look.HAZE)


func _gui_input(e: InputEvent) -> void:
	if which == "" and e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
		var list: Array = g.c.drill_list(who)
		for k in list.size():
			if card(k).has_point(e.position):
				accept_event()
				var before := who.s.duplicate()
				var out: Array = g.c.drill(who, list[k])
				if out[0]:
					g.say(out[0])
				else:
					g.save_game()
					instead(DrillSheet.new().about(who, out[1], list[k], before))
				return
	super(e)
