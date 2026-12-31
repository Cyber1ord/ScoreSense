class_name FaceSheet extends Sheet
## How a player looks: he sets it himself, and it is kept in the save. Our own figures, nobody's likeness.
var who: Footballer
var man := Figure.new()
var v: Array = []                                                            # what he has set, see Looks.PARTS
var before := ""
const LEFT := 214.0


func about(p: Footballer) -> FaceSheet:
	who = p
	before = p.looks
	v = Looks.parts(p, g_world())
	return self


func g_world() -> World:
	return Studio.world


func build() -> void:
	centre(700, 376)
	title = "Change the look of %s" % who.last()
	add(Tap.new("Cancel", "bare").at(box.end.x - 84, box.position.y + 8, 70, 32)).tapped.connect(func():
		who.looks = before
		Looks.forget(who)
		close())
	add(man)
	man.at(box.position.x + 12, box.position.y + 48, LEFT - 16, box.size.y - 60)
	man.frame = Vector2(1.40, 1.90)
	for k in Looks.PARTS.size():
		var r := spot(k)
		for side in 2:
			var t := add(Tap.new("", "blue").at(r.end.x - (138 if side == 0 else 34), r.position.y + 2, 34, r.size.y - 4)) as Tap
			t.sign_ = "back" if side == 0 else "next"
			t.tapped.connect(_step.bind(k, -1 if side == 0 else 1))
	var y := box.end.y - 43
	var had := Photo.of(who) != null
	add(Tap.new("Remove picture" if had else "Choose picture", "blue").at(box.position.x + 24, y, 138, 32)).tapped.connect(func():
		if had:
			Photo.drop(who)
			g.say("%s has his face of the game again" % who.last())
			close()
			return
		if not Photo.choose(func(x):
				if not is_instance_valid(self):
					return
				if x is Image:
					instead(PhotoSheet.new().about(who, x))
				else:
					g.say(x)):
			g.say("This phone cannot open its pictures from here"))
	add(Tap.new("Turn him", "blue").at(box.position.x + LEFT, y, 92, 32)).tapped.connect(func(): man.turn_to = 0.0 if absf(man.turn_to) > .9 else man.turn_to + .75)
	add(Tap.new("Surprise me", "blue").at(box.position.x + LEFT + 100, y, 104, 32)).tapped.connect(func():
		for k in Looks.PARTS.size():
			if k not in [1, 9]:                                              # his skin and height stay
				v[k] = randi() % Looks.PARTS[k][1].size() if k == 0 or k == 3 or k > 9 else clampi(roundi(randfn(2, 1.1)), 0, Looks.PARTS[k][1].size() - 1)
		_show())
	add(Tap.new("As he was", "blue").at(box.position.x + LEFT + 212, y, 92, 32)).tapped.connect(func():
		who.looks = who.looks.get_slice("|", 0)
		Looks.forget(who)
		v = Looks.parts(who, g_world())
		man.wear(who, g_world(), _kit(), false)
		queue_redraw())
	add(Tap.new("Keep it", "go", 14).at(box.end.x - 128, y, 114, 32)).tapped.connect(func():
		g.save_game()
		close())
	man.wear(who, g_world(), _kit(), false)
	man.turn = .25
	man.turn_to = .25


func _kit() -> Array:
	return g.c.club.home_kit if who.pos else Kits.keeper(g.c.club.home_kit, g.c.club.away_kit, 0)


func spot(k: int) -> Rect2:
	@warning_ignore("integer_division")
	return Rect2(box.position.x + LEFT + (k % 2) * 238, box.position.y + 46 + (k / 2) * pitch(), 230, pitch() - 3)


func pitch() -> float:
	return minf(46, (box.size.y - 46 - 48) / ceilf(Looks.PARTS.size() / 2.0))


func _step(k: int, by: int) -> void:
	v[k] = posmod(v[k] + by, Looks.PARTS[k][1].size())
	_show()


func _show() -> void:
	who.looks = who.looks.get_slice("|", 0) + "|" + ",".join(v.map(func(x): return str(x)))
	Looks.forget(who)
	var t := man.turn
	man.wear(who, g_world(), _kit(), false)
	man.turn = t
	queue_redraw()


func close() -> void:
	super()


func draw_inside() -> void:
	Look.glow(self, Rect2(box.position.x + 6, box.position.y + 70, LEFT - 6, 260), Color(1, 1, 1, .13))
	for k in Looks.PARTS.size():
		var r := spot(k)
		Look.box(self, r, Look.hue(Color("#111b25"), Color("#202327"), .85), 5)
		Look.put(self, Looks.PARTS[k][0], r.position.x + 10, r.get_center().y, 12, Look.CHALK, Look.semi())
		Look.put(self, Looks.PARTS[k][1][v[k]], r.end.x - 69, r.get_center().y, 11, Look.CHALK, Look.semi(), 1, 66)
