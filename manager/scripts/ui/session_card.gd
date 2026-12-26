class_name SessionCard
## A session of the training as a picture: a colour, a man in the middle of it, what it is good for.
## two colours, the pose, which men are good models for it, what it brings
const LOOKS := {
	"Attack": [Color("#6b1a20"), Color("#260f1c"), "back", [9, 8, 7], "Shooting, passing"],
	"Defence": [Color("#2a4459"), Color("#18242e"), "crouch", [2, 4, 1], "Defending, heading"],
	"Speed": [Color("#7a5a12"), Color("#2a2212"), "sprint", [7, 8, 1], "Pace, stamina"],
	"Strength": [Color("#3f2d70"), Color("#191a38"), "head", [2, 9, 4], "Strength, heading"],
	"Technique": [Color("#17603a"), Color("#10281f"), "dribble", [6, 5, 8], "Dribbling, passing"],
	"Team shape": [Color("#334553"), Color("#181f27"), "run", [4, 5, 3], "Everybody knows his place"],
	"Set pieces": [Color("#7d3f16"), Color("#2b1910"), "shot", [6, 5, 3], "Corners, free kicks"],
	"Recovery": [Color("#125f62"), Color("#0d2a2d"), "stretch@1.9", [3, 1, 5], "Bath, massage, a light run"],
	"Rest": [Color("#3f4b55"), Color("#191e24"), "stand@2.0", [5, 9, 2], "Everybody stays at home"],
	"Travel": [Color("#3f4b55"), Color("#191e24"), "stand@4.0", [4, 9, 2], "The team is on the road"]}


## who shows it: the best of the men whose job it is, and not the same one on every card
static func model(c: Career, session: String) -> Footballer:
	for pos: int in LOOKS[session][3]:
		var best: Footballer = null
		for p in c.club.plan.xi:
			if p and p.pos == pos and (best == null or p.rating > best.rating):
				best = p
		if best:
			return best
	return c.club.plan.xi[5]


static func paint(on: CanvasItem, r: Rect2, session: String, c: Career, t := 0.0) -> void:
	var l: Array = LOOKS[session]
	Look.fade(on, r, l[0], l[1], 7)
	# the grass he stands on
	var foot := Rect2(r.position.x, r.end.y - 58, r.size.x, 58)
	Look.glow(on, Rect2(r.position.x - r.size.x * .06, r.end.y - 46, r.size.x * 1.12, 62).intersection(r), Color(0.270, 0.580, 0.240, .85))
	var man := model(c, session)
	if man:
		var pic := Studio.act(man, l[2])
		if pic:
			var z := Vector2(.8, 1) * r.size.y * (1.36 if session != "Strength" else 1.24)
			var at := Vector2(r.get_center().x + r.size.x * .06 * t - z.x * .5, r.position.y - r.size.y * (.205 if session != "Strength" else -.02))
			# only what lies inside the card
			var box := Rect2(at, z)
			var cut := box.intersection(r)
			Look.picture(on, pic, cut, 0, Rect2((cut.position - at) / z, cut.size / z))
	Look.fade(on, foot.grow_individual(0, 16, 0, 0), Color(0.048, 0.066, 0.085, 0), Color(0.048, 0.066, 0.085, .94), 7, false, 12)
	Look.put(on, session, r.position.x + 11, r.end.y - 30, 17, Look.CHALK, Look.head())
	Look.put(on, l[4], r.position.x + 11, r.end.y - 13, 10.4, Look.HAZE, null, 0, r.size.x - 18)
	var e := roundi(Career.WORK[session][0])
	var ink := Look.FIT if e > 0 else Look.CHALK
	var x := r.end.x - 9
	x -= Look.put(on, ("+%d" if e > 0 else "−%d") % absi(e), x, r.position.y + 14, 13, ink, Look.head(), 2) + 1
	on.draw_texture_rect(Look.icon("pack"), Rect2(x - 12, r.position.y + 7.5, 12, 12), false, Look.LAMP)
