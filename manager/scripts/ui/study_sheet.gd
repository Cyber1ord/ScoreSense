class_name StudySheet extends Sheet
## Another club, usually the next one to play against: how they play, who is dangerous, what might help.
var o: Club
var men: Array = []


func about(club: Club) -> StudySheet:
	o = club
	return self


func build() -> void:
	centre(520, 340)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	if o == null:
		o = g.other(g.c.next_match())
	title = o.name


func draw_inside() -> void:
	var c := g.c
	var next_ := c.next_match()
	if not next_.is_empty() and next_[0] <= c.w.day and g.other(next_) == o:
		c.meet(o)                                                            # today: this is what comes out of the tunnel
	elif o.plan.xi.size() != 11:
		o.look(c.w.day)
	var x := box.position.x + 18
	var y := box.position.y
	Look.put(self, "%s, place %d, %s%s" % [c.w.leagues[o.league].name, c.w.leagues[o.league].place(c.w, o.i), o.plan.label(), ", last five %s" % " ".join(o.last.split("")) if o.last else ""], x, y + 47, 12.5, Look.HAZE)
	var a := c.club.plan.numbers()
	var b := o.plan.numbers()
	Look.put(self, "You", x + 122, y + 74, 11.5, Look.HAZE, null, 2)
	Look.put(self, "They", x + 172, y + 74, 11.5, Look.HAZE, null, 2)
	for k in 4:
		var yy := y + 96 + k * 23
		draw_line(Vector2(x, yy - 11.5), Vector2(x + 172, yy - 11.5), Look.THIN, 1)
		Look.put(self, ["Attack", "Midfield", "Defence", "Keeper"][k], x, yy, 12.5)
		Look.put(self, str(roundi(a[k])), x + 122, yy, 14.5, Look.FIT if a[k] > b[k] + 1 else Look.CHALK, Look.head(), 2)
		Look.put(self, str(roundi(b[k])), x + 172, yy, 14.5, Look.FLARE if b[k] > a[k] + 1 else Look.CHALK, Look.head(), 2)
	men = o.plan.xi.filter(func(p): return p != null)
	men.sort_custom(func(p, q): return p.rating > q.rating)
	Look.put(self, "Watch out for", x + 212, y + 74, 14, Look.CHALK, Look.head())
	for k in mini(4, men.size()):
		var p: Footballer = men[k]
		var yy := y + 98 + k * 26
		var kit := o.home_kit
		Look.disc(self, Vector2(x + 225, yy), 11.5, p.num, p.energy, Color(kit[0]) if p.pos else Color("#e8c62e"), Color(kit[6]) if p.pos else Look.hue(Color("#131619"), Color("#18191a")))
		Look.put(self, p.name, x + 243, yy, 12.5, Look.CHALK, Look.semi(), 0, 118)
		Look.put(self, Footballer.POS[p.pos], x + 372, yy, 12.5, Look.HAZE)
		Look.put(self, str(p.goals), x + 420, yy, 12.5, Look.HAZE, null, 2)
		Look.put(self, str(roundi(p.rating)), x + 450, yy, 14.5, Look.CHALK, Look.head(), 2)
	var way: Array = Manner.ALL[Manner.of(o, c.w)]
	Look.put(self, way[0], x, y + 206, 16, Look.LAMP, Look.head())
	Look.put(self, "Today: %s" % o.plan.words() if o.plan.base.size() else "", box.end.x - 18, y + 206, 11.6, Look.HAZE, Look.semi(), 2, 330)
	var yy := y + 226
	yy += Look.lines(self, way[1] + ".", x, yy, box.size.x - 40, 12.5, Look.CHALK) + 2
	yy += Look.lines(self, "How to hurt them: %s%s." % [way[2].left(1).to_lower(), way[2].substr(1)], x, yy, box.size.x - 40, 12.5, Look.FIT) + 7
	for t: String in advice(o, a, b):
		yy += Look.lines(self, t, x, yy, box.size.x - 40, 12.5, Look.CHALK) + 3


func advice(o: Club, a: PackedFloat32Array, b: PackedFloat32Array) -> Array:
	var c := g.c
	var day := c.w.day
	var out := []
	var me := Contest.of(c.club, o, day, c.w.dice)
	me.calm(0)
	me.calm(1)
	for q: Array in me.reasons(0).slice(0, 2):                               # plan against plan comes first: it decides most
		out.append(("Good: " if q[0] > 0 else "Bad: ") + q[1] + ".")
	var quick := me.speed(1)
	if quick > 3:
		out.append("Their forwards are quicker than your centre backs. Drop your back line.")
	elif quick < -5:
		out.append("Their forwards are slow. A high back line is safe.")
	if a[1] < b[1] - 2:
		out.append("They are stronger in midfield. A calm tempo and a third man there help.")
	elif a[1] > b[1] + 2:
		out.append("The midfield is yours. Press them.")
	if me.wings(0) > 2.5:
		out.append("Your wings are your best weapon. Play wide.")
	elif me.wings(0) < -2.5:
		out.append("You are better through the middle. Play narrow.")
	if out.is_empty():
		out.append("The two teams are much alike. Fresh legs will decide.")
	return out.slice(0, 2)


func _gui_input(e: InputEvent) -> void:                                      # a press on one of their men shows him
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
		for k in mini(4, men.size()):
			if Rect2(box.position.x + 224, box.position.y + 85 + k * 26, 260, 26).has_point(e.position):
				accept_event()
				g.sheet(PlayerSheet.new().about(men[k]))
				return
	super(e)
