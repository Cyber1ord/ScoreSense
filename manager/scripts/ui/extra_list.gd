class_name ExtraList extends Sheet
## A few men stay on after training, each works on one skill.
func build() -> void:
	centre(724, 116 + 72 * ceili(g.c.benches() / 3.0) if g.c.benches() <= 9 else 372)
	title = "Extra work after training"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


func spot(k: int) -> Rect2:
	@warning_ignore("integer_division")
	return Rect2(box.position.x + 18 + (k % 3) * 232, box.position.y + 48 + (k / 3) * 70, 224, 63)


func draw_inside() -> void:
	var c := g.c
	for k in c.benches():
		var r := spot(k)
		Look.box(self, r, Color(Look.CHALK, .08), 6)
		if k < c.extra.size():
			var p: Footballer = c.extra[k][0]
			var s: int = c.extra[k][1]
			Look.face(self, Rect2(r.position + Vector2(8, 8), Vector2(50, 50)), p)
			Look.put(self, p.last(), r.position.x + 68, r.position.y + 18, 13, Look.CHALK, Look.semi(), 0, 150)
			Look.put(self, Footballer.SKILLS[s], r.position.x + 68, r.position.y + 35, 12, Look.HAZE)
			Look.put(self, str(roundi(p.s[s])), r.end.x - 14, r.position.y + 35, 19, Look.CHALK, Look.head(), 2)
			Look.bar(self, Rect2(r.position.x + 68, r.position.y + 50, 104, 5), p.s[s] / 100.0, Look.FIT)
		else:
			draw_texture_rect(Look.icon("plus"), Rect2(r.position + Vector2(20, 21), Vector2(24, 24)), false, Look.HAZE)
			Look.put(self, "Choose a man", r.position.x + 68, r.get_center().y, 12.5, Look.HAZE)
	Look.put(self, "A little every day, at any age. It costs him one point of energy a day. The training ground makes room for more men.", box.position.x + 18, box.end.y - 20, 11.5, Look.HAZE)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
		for k in g.c.benches():
			if spot(k).has_point(e.position):
				accept_event()
				g.sheet(ExtraSheet.new().about(mini(k, g.c.extra.size())))
				return
	super(e)
