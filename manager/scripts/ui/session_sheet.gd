class_name SessionSheet extends Sheet
## What the team does in one half of a day.
const SAYS := {"Rest": "Everybody stays at home", "Recovery": "Bath, massage, a light run", "Shape": "The team learns the formation", "Set pieces": "Corners and free kicks",
	"Passing": "Passing and dribbling", "Finishing": "Shooting and heading", "Gym": "Strength, pace, stamina", "Pressing": "Stamina and defending"}
const KIND := {"r": Color("#24523f"), "l": Color("#33435c"), "m": Color("#5b5134"), "h": Color("#643a3d")}
var day := 0
var half := 0


func about(d: int, k: int) -> SessionSheet:
	day = d
	half = k
	return self


func build() -> void:
	centre(520, 286)
	title = "%s, %s" % [Day.full(day), "in the morning" if half == 0 else "in the afternoon"]
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	var t := add(Tap.new("Let the assistant plan all days", "bare", 11.5).at(box.position.x + 10, box.end.y - 38, 0, 30)) as Tap
	t.tapped.connect(func():
		for d: int in g.c.week.keys():
			if d >= g.c.w.day:
				g.c.week.erase(d)
		for d in 15:
			g.c.plan_day(g.c.w.day + d)
		g.say("The assistant has planned the next two weeks")
		close())


func spot(k: int) -> Rect2:
	@warning_ignore("integer_division")
	return Rect2(box.position.x + 16 + (k % 2) * 246, box.position.y + 46 + (k / 2) * 50, 240, 45)


func draw_inside() -> void:
	var now: String = g.c.plan_day(day)[half]
	for k in Career.SESSIONS.size():
		var s: String = Career.SESSIONS[k]
		var r := spot(k)
		Look.box(self, r, KIND[Career.WORK[s][1]], 5, Look.CHALK if s == now else Color(0, 0, 0, 0), 1.6 if s == now else 0.0)
		Look.put(self, s, r.position.x + 12, r.position.y + 15, 13.5, Look.CHALK, Look.semi())
		Look.put(self, SAYS[s], r.position.x + 12, r.position.y + 31, 11, Color(Look.CHALK, .75))
		var e: float = Career.WORK[s][0]
		Look.put(self, ("+%.1f" if e > 0 else "−%.1f") % absf(e), r.end.x - 12, r.position.y + 15, 14, Look.FIT if e > 0 else Look.CHALK, Look.head(), 2)
		Look.put(self, "energy", r.end.x - 12, r.position.y + 31, 10.5, Color(Look.CHALK, .6), null, 2)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
		for k in Career.SESSIONS.size():
			if spot(k).has_point(e.position):
				accept_event()
				var s: Array = g.c.plan_day(day).duplicate()
				s[half] = Career.SESSIONS[k]
				g.c.week[day] = s
				close()
				return
	super(e)
