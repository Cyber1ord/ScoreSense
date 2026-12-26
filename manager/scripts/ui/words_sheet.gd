class_name WordsSheet extends Sheet
## What he says to the team before the match.
func build() -> void:
	centre(560, 214)
	title = "What do you tell them?"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


func spot(k: int) -> Rect2:
	return Rect2(box.position.x + 16 + k * 179, box.position.y + 50, 170, 148)


func does(k: int) -> String:
	if k == 1:
		var c := g.c
		var win := c.odds(c.next_match())[0]
		return "You are the favourites: they will believe it." if win > .44 else "It is an even match: it helps a little." if win > .32 else "You are the outsiders: they will not believe it."
	return Career.WORDS[k][2]


func draw_inside() -> void:
	for k in 3:
		var r := spot(k)
		var on: bool = g.c.spoke == k and g.c.spoke_on == g.c.w.day
		Look.fade(self, r, Look.hue(Color("#334553"), Color("#383b40")), Look.hue(Color("#1e2a34"), Color("#232528")), 7)
		Look.ring(self, r, Look.CHALK if on else Look.EDGE, 7, 2.4 if on else 1.2)
		var y := r.position.y + 21
		y += Look.lines(self, Career.WORDS[k][0], r.position.x + 13, y, r.size.x - 22, 15, Look.CHALK, Look.head(), 1.15) + 6
		y += Look.lines(self, Career.WORDS[k][1], r.position.x + 13, y, r.size.x - 24, 11.6, Look.CHALK) + 6
		Look.lines(self, does(k), r.position.x + 13, y, r.size.x - 24, 11, Look.HAZE)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
		for k in 3:
			if spot(k).has_point(e.position):
				accept_event()
				g.c.speak(k)
				close()
				g.say(["They nod. No hurry today", "They look at each other and stand up", "They shout. You can hear it in the corridor"][k])
				return
	super(e)
