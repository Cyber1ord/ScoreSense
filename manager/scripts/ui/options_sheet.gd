class_name OptionsSheet extends Sheet
## The tactical options: with the ball, without it, during the match. A press on a line opens it.
const WITH := Color("#c8403c")
const WITHOUT := Color("#3f8fd6")
const DURING := Color("#3fae5a")
const STOPS := [["Stop at a goal kick", "goalkick"], ["Stop at an injury", "hurt"], ["Stop at a red card", "red"]]
## what each choice means, in the order of Plan.CALLS
const WORDS := {
	Plan.FREEDOM: ["Everybody keeps his place. Easy to defend from, and easy to read.", "Men in midfield and attack change places and look for the gap. Needs good passers and a formation they know."],
	Plan.RANGE: ["The nearest men stand about 13 metres from the ball.", "They come close and offer short passes. Good against teams that wait, risky against a press.", "They keep away from each other. The ball flies over a press, and finds nobody against a deep line."],
	Plan.FORWARDS: ["The midfield goes along, the full backs now and then.", "Only the front men attack. Few goals at either end.", "Full backs and midfield go too. More goals, and more grass behind them."],
	Plan.CORNERS: ["The corner goes straight into the box. Good for tall men.", "One man comes close and gets it to his feet. Good for small teams with good passers."],
	Plan.WIN: ["They go for the ball wherever it is.", "They shut the middle and win it there. The wings stay open.", "They wait on the wings and close them. The middle stays open."],
	-1: ["The last line stands near your own box. Little room behind it, much in front.", "The last line stands where most teams have it.", "The last line stands high. It squeezes them, and quick forwards get behind it."],
	Plan.TIGHT: ["The usual room between the lines.", "Defence, midfield and attack stand close together. No gap in the middle, free wings.", "The lines are far apart. The wings are covered, and there is room between the lines."],
	Plan.BACKS: ["The wingers help, the striker waits.", "The front three stay up for the counter.", "Everybody gets behind the ball. Hard to beat, and a long way to their goal."],
	Plan.TRAP: ["The defenders go back with their men.", "The back line steps up as one man and leaves them offside. Once too late, and he is alone with your keeper."]}
var plan: Plan
var rows: Array = []                                                         # [rectangle, what it is, a colour]
var down := -1
var was := PackedInt32Array()
var line_was := 0.5
var before := PackedFloat32Array()                                           # the four numbers when he came
var done := Callable()


func about(p: Plan, then := Callable()) -> OptionsSheet:
	plan = p
	done = then
	return self


static func order(k: int) -> Array:
	return [0, 1, 2] if k == -1 else [1, 0, 2] if Plan.CALLS[k][1].size() == 3 else [0, 1]


static func name_(k: int) -> String:
	return "Back line" if k == -1 else Plan.CALLS[k][0]


static func word(k: int, w: int) -> String:
	return Plan.LINE_NAMES[w] if k == -1 else Plan.CALLS[k][1][w][0]


static func now_(p: Plan, k: int) -> int:
	return p.line_() if k == -1 else p.calls[k]


func build() -> void:
	box = Rect2(Vector2.ZERO, size)
	was = plan.calls.duplicate()
	line_was = plan.v[4]
	before = plan.shown()
	var back := add(Tap.new("", "bare")) as Tap
	back.sign_ = "back"
	back.at(2, 3, 44, 32)
	back.tapped.connect(_undo)
	add(Tap.new("Use this", "go", 14).at(size.x - 14 - 158, size.y - 14 - 40, 158, 40)).tapped.connect(close)
	var w := (size.x - 40) * .5
	var y := 66.0
	for k: int in [Plan.FREEDOM, Plan.RANGE, Plan.FORWARDS, Plan.CORNERS]:
		rows.append([Rect2(14, y, w, 28), k, WITH])
		y += 30
	y += 24
	for k: int in [Plan.WIN, -1, Plan.TIGHT, Plan.BACKS, Plan.TRAP]:
		rows.append([Rect2(14, y, w, 28), k, WITHOUT])
		y += 30
	y = 66
	for k in 4:
		rows.append([Rect2(26 + w, y, w, 28), 100 + k, DURING])
		y += 30


func _undo() -> void:
	plan.calls = was
	plan.v[4] = line_was
	close()


func close() -> void:
	super()
	if done.is_valid():
		done.call()


func _word(k: int) -> String:
	if k < 100:
		return OptionsSheet.word(k, OptionsSheet.now_(plan, k))
	if k == 100:
		return "On" if g.c.coach.on else "Off"
	return "On" if g.c.stops[STOPS[k - 101][1]] else "Off"


func draw_box() -> void:
	draw_rect(Rect2(-60, 0, size.x + 120, size.y), Look.NIGHT)
	Look.ground(self, Rect2(-60, 0, size.x + 120, size.y))
	Look.fade(self, Rect2(-60, 0, size.x + 120, 38), Look.hue(Color("#3c5f7e"), Color("#4a505a")), Look.hue(Color("#1b2f42"), Color("#25282e")))
	draw_line(Vector2(-60, 38), Vector2(size.x + 60, 38), Look.hue(Color("#7398b5"), Color("#828994")), 1)


func draw_inside() -> void:
	Look.put(self, "Tactical options", 52, 20, 17, Look.CHALK, Look.head())
	var w := (size.x - 40) * .5
	var x := 26 + w
	Look.put(self, "With the ball", 14, 54, 12.5, WITH.lightened(.42), Look.bold())
	Look.put(self, "Without the ball", 14, 199, 12.5, WITHOUT.lightened(.40), Look.bold())
	Look.put(self, "During the match", x, 54, 12.5, DURING.lightened(.42), Look.bold())
	for k in rows.size():
		var r: Rect2 = rows[k][0]
		var c: Color = rows[k][2]
		Look.fade(self, r, Look.hue(Color("#4a7296"), Color("#565c66")) if down == k else Look.hue(Color("#3a5d7c"), Color("#474c55")), Look.hue(Color("#21394f"), Color("#2b2e35")))
		draw_rect(Rect2(r.position, Vector2(7, r.size.y)), c)
		draw_rect(Rect2(r.end.x - 7, r.position.y, 7, r.size.y), c)
		var what: int = rows[k][1]
		var label: String = OptionsSheet.name_(what) if what < 100 else "Automatic changes" if what == 100 else STOPS[what - 101][0]
		Look.put(self, label, r.position.x + 20, r.get_center().y, 13, Look.CHALK, Look.semi())
		var word_ := _word(what)
		var plain := word_ in ["Medium", "Off", "Anywhere", "Normal", "Keep formation"]
		Look.put(self, word_, r.end.x - 18, r.get_center().y, 13, Look.CHALK if plain else Look.LAMP, Look.bold(), 2)
	Look.put(self, "What it does to your team", x, 206, 12.5, Look.HAZE, Look.semi())
	var now := plan.shown()
	for k in 4:
		var b := Rect2(x + k * ((w + 8) / 4.0), 218, (w + 8) / 4.0 - 8, 48)
		Look.box(self, b, Look.hue(Color(.043, .086, .125, .7), Color(.07, .075, .085, .7)), 5)
		Look.put(self, ["Attack", "Midfield", "Defence", "Energy used"][k], b.position.x + 9, b.position.y + 14, 11, Look.HAZE)
		var d := roundi(now[k]) - roundi(before[k])
		Look.put(self, str(roundi(now[k])), b.position.x + 9, b.position.y + 34, 20, Look.CHALK if d == 0 else Look.FIT if (d > 0) != (k == 3) else Look.FLARE, Look.head())
	Look.lines(self, plan.advice(), x, 288, w - 4, 12.2, Look.CHALK.darkened(.08), null, 1.4)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		accept_event()
		var at := -1
		for k in rows.size():
			if rows[k][0].grow(1).has_point(e.position):
				at = k
		if e.pressed:
			down = at
		else:
			if at >= 0 and at == down:
				_press(rows[at][1])
			down = -1
		queue_redraw()


func _press(k: int) -> void:
	if k < 100:
		Beep.play("tap")
		g.sheet(OptionSheet.new().about(k, plan, queue_redraw))
	elif k == 100:
		Beep.play("tap")
		g.sheet(CoachSheet.new().about(queue_redraw))
	else:
		Beep.play("switch")
		var what: String = STOPS[k - 101][1]
		g.c.stops[what] = not g.c.stops[what]
