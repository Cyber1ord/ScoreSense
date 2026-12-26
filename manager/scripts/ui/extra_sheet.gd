class_name ExtraSheet extends Sheet
## One man works on one skill after training, a little every day.
var place := 0
var men: Array[Footballer] = []
var who: Footballer
var first: Footballer                                                        # whom he meant when he came here
var skill := -1
var list := Rows.new()
var go := Tap.new("Start", "club")


func about(k: int) -> ExtraSheet:
	place = k
	return self


func build() -> void:
	centre(520, 310)
	title = "Extra work"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	men.assign(g.c.club.men)
	men.sort_custom(func(a, b): return a.pos < b.pos if a.pos != b.pos else a.rating > b.rating)
	if place < g.c.extra.size():
		who = g.c.extra[place][0]
		skill = g.c.extra[place][1]
	elif first:
		who = first
	add(list.at(box.position.x + 14, box.position.y + 44, 232, box.size.y - 58))
	list.high = 30
	list.draw_row = _row
	list.fill(men.size())
	list.picked.connect(func(i):
		who = men[i]
		list.chosen = i
		skill = -1 if skill == Footballer.KEEP and who.pos != 0 else skill
		_say())
	if who:
		list.chosen = men.find(who)
		list.show_row(list.chosen)
	add(go.at(box.end.x - 116, box.end.y - 48, 100, 34)).tapped.connect(_start)
	if place < g.c.extra.size():
		add(Tap.new("Stop it").at(box.end.x - 210, box.end.y - 48, 84, 34)).tapped.connect(func():
			g.c.extra.remove_at(place)
			close())
	_say()


func _say() -> void:
	go.off = who == null or skill < 0 or not (who.pos == 0 or skill != Footballer.KEEP)
	go.queue_redraw()
	queue_redraw()


func _start() -> void:
	for k in range(g.c.extra.size() - 1, -1, -1):                              # nobody works on two things
		if g.c.extra[k][0] == who and k != place:
			g.c.extra.remove_at(k)
			place = mini(place, g.c.extra.size())
	if place < g.c.extra.size():
		g.c.extra[place] = [who, skill]
	else:
		g.c.extra.append([who, skill])
	g.say("%s works on his %s" % [who.last(), Footballer.SKILLS[skill].to_lower()])
	close()


func spot(k: int) -> Rect2:
	@warning_ignore("integer_division")
	return Rect2(box.position.x + 262 + (k % 2) * 122, box.position.y + 74 + (k / 2) * 34, 116, 30)


func draw_inside() -> void:
	var x := box.position.x + 262
	if who == null:
		Look.put(self, "Choose a player", x, box.position.y + 56, 12.5, Look.HAZE)
		return
	Look.put(self, "What should %s work on?" % who.last(), x, box.position.y + 56, 12.5, Look.CHALK, Look.semi(), 0, 240)
	for k in 9:
		if k == Footballer.KEEP and who.pos != 0:
			continue
		var r := spot(k if k < Footballer.KEEP or who.pos == 0 else k - 1)
		var on := k == skill
		Look.box(self, r, Look.CHALK if on else Color(Look.CHALK, .08), 5)
		Look.put(self, Footballer.SKILLS[k], r.position.x + 10, r.get_center().y, 12.5, Look.NIGHT if on else Look.CHALK, Look.semi())
		Look.put(self, str(roundi(who.s[k])), r.end.x - 9, r.get_center().y, 14, Look.NIGHT if on else Look.CHALK, Look.head(), 2)
	Look.lines(self, "It costs him one point of energy a day. After 30 it helps only half as much.", x, box.end.y - 84 if who.pos else box.end.y - 78, 240, 11.5, Look.HAZE)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed and who:
		for k in 9:
			if k == Footballer.KEEP and who.pos != 0:
				continue
			if spot(k if k < Footballer.KEEP or who.pos == 0 else k - 1).has_point(e.position):
				accept_event()
				skill = k
				_say()
				return
	super(e)


func _row(on: CanvasItem, i: int, r: Rect2) -> void:
	var p := men[i]
	var s := Skinned.disc(g.c.club, p)
	var y := r.get_center().y
	Look.disc(on, Vector2(17, y), 12, p.num, p.energy, s[0], s[1])
	Look.put(on, p.last(), 38, y, 12.5, Look.CHALK, Look.semi(), 0, 110)
	Look.put(on, Footballer.POS[p.pos], 156, y, 12.5, Look.HAZE)
	Look.put(on, str(p.age(g.c.w.day)), 194, y, 12.5, Look.HAZE, null, 1)
	Look.put(on, str(roundi(p.rating)), r.size.x - 8, y, 14, Look.CHALK, Look.head(), 2)
