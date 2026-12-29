extends Control
## The speed test: the same seconds of the same match again and again, each time with one thing left out. So it shows what costs how much.
## A phone never shows more than its screen can, 60 a second as a rule, so a quick one gives the same number for everything. That is why the last three draw more and more, until it gets slow: from there the true cost can be worked out.
const RUNS := [["As in the match", ""], ["In step with the screen", "beat"], ["With words and boxes", "words"], ["Without shadows", "shade"], ["Twice as many dots", "2"], ["Three times as many", "3"], ["Four times as many", "4"]]
const SECONDS := 6.0
var view: MatchView
var core: MatchCore
var run := -1
var t := 0.0
var times := PackedFloat32Array()
var script_ms := 0.0
var draw_ms := 0.0
var rows := []
var done := false
var was := 0
var back := Tap.new("Back to the game", "full")
var paper := Control.new()
var loading := 0.0


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	was = Quality.level
	add_child(paper)
	paper.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	paper.mouse_filter = Control.MOUSE_FILTER_IGNORE
	paper.draw.connect(_table)
	add_child(back)
	back.visible = false
	back.tapped.connect(func():
		Quality.level = was
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED)
		get_tree().change_scene_to_file("res://game.tscn"))
	for k in 3:
		await get_tree().process_frame
	var t0 := Time.get_ticks_msec()
	MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin"))
	view = MatchView.new()
	add_child(Stage.new(view))
	move_child(view.stage, 0)
	view.build(load("res://tools/play.gd").demo(), 1536)
	loading = (Time.get_ticks_msec() - t0) / 1000.0
	Engine.max_fps = 0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	for v: Viewport in [get_viewport(), view.stage.port]:
		RenderingServer.viewport_set_measure_render_time(v.get_viewport_rid(), true)
	_next()


func _match() -> void:
	core = MatchCore.new()
	core.start(7, {"rate": .27, "live": true})
	for e in [[2, 0, 3], [8, 0, 5], [4, 1, 7], [16, 1, 12]]:
		core.add_event(e[0], e[1], e[2], 0)
	view.start(core)
	view.far = 0
	for k in 300:
		core.step(1 / 60.0)


func _next() -> void:
	if run >= 0:
		var a := Array(times)
		a.sort()
		var sum := 0.0
		for x: float in a:
			sum += x
		rows.append([RUNS[run][0], 1000 * sum / a.size(), 1000 * float(a[int(a.size() * .99)]), 1000 * script_ms / a.size(), draw_ms / a.size()])
	run += 1
	done = run >= RUNS.size()
	var what: String = RUNS[run][1] if not done else ""
	Quality.apply(view, was)                                                 # as his own match is drawn
	for c in view.stadium.crowd:
		c.set_meta("off", what == "crowd")
	view.visible = true
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if what == "beat" else DisplayServer.VSYNC_DISABLED)
	view.crew.visible = what != "men"
	view.shade.render_target_update_mode = SubViewport.UPDATE_DISABLED if what == "shade" else SubViewport.UPDATE_ALWAYS
	if what.is_valid_int():
		view.stage.fit(minf(2.0, view.stage.scale_ * sqrt(float(what))))
	_match()
	t = -1.0
	times.clear()
	script_ms = 0
	draw_ms = 0
	if done:
		back.visible = true
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED)
		Engine.max_fps = 60
	paper.queue_redraw()


func _process(dt: float) -> void:
	if core == null:
		return
	var t0 := Time.get_ticks_usec()
	core.step(minf(dt, .05))
	view.show_match(minf(dt, .05))
	var what: String = RUNS[run][1] if not done else ""
	var t1 := Time.get_ticks_usec()
	if done:
		return
	t += dt
	if t > 0:
		times.append(dt)
		script_ms += (t1 - t0) / 1000000.0
		draw_ms += RenderingServer.viewport_get_measured_render_time_cpu(get_viewport().get_viewport_rid()) + RenderingServer.viewport_get_measured_render_time_cpu(view.stage.port.get_viewport_rid()) + RenderingServer.get_frame_setup_time_cpu()
		if t >= SECONDS:
			_next()
	paper.queue_redraw()


## what one picture costs the phone in truth. more: how many times the dots, cost: thousandths of a second for each. least: quicker than this the screen cannot show it.
## Gives [cost of a picture as in the match, how many times the dots would still go at the screen's speed]; the first is 0 where nothing made it slow
static func room(more: Array, cost: Array, least: float) -> Array:
	var x := []
	var y := []
	for i in more.size():
		if cost[i] > least * 1.06:
			x.append(float(more[i]))
			y.append(float(cost[i]))
	if x.is_empty():
		return [0.0, float(more[-1])]
	var a := 0.0                                                             # what does not grow with the dots
	var b: float = y[0] / x[0]
	if x.size() > 1 and y[-1] > y[0]:
		b = (y[-1] - y[0]) / (x[-1] - x[0])
		a = maxf(0.0, y[0] - b * x[0])
		if a == 0.0:
			b = y[0] / x[0]
	return [a + b, maxf(0.0, (least - a) / b)]


func _verdict() -> String:
	var rate := DisplayServer.screen_get_refresh_rate()
	var least := 1000.0 / (rate if is_finite(rate) and rate > 29 and rate < 241 else 60.0)
	var r := room([1, 2, 3, 4], [rows[0][1], rows[4][1], rows[5][1], rows[6][1]], least)
	var now_ := "Your matches: %d pictures a second, sharpness %d%%. " % [Quality.LEVELS[was].fps, roundi(100 * float(Quality.LEVELS[was].scale))]
	if Quality.story:
		now_ += "Last match: " + Quality.story
	if r[0] == 0:
		return now_ + "Four times as many dots are no trouble: there is a lot of room"
	return now_ + "One picture really costs about %.1f of the %.1f. Room for %.1f times the dots" % [r[0], least, r[1]]


func _table() -> void:
	if not done and RUNS[run][1] == "words":                                 # as many names, boxes and round corners as lie over a match
		for k in 40:
			Look.box(paper, Rect2(600 + (k % 5) * 44, 60 + int(k / 5.0) * 20, 40, 16), Color(.1, .12, .15, .5 + .01 * (k + randi() % 3)), 4)
			Look.put(paper, "Player %d" % k, 603 + (k % 5) * 44, 68 + int(k / 5.0) * 20, 9)
	paper.draw_rect(Rect2(0, 0, 560, paper.size.y), Color(Look.NIGHT, .86))
	if core == null:
		Look.put(paper, "Loading the stadium", 24, 30, 21, Look.CHALK, Look.head())
		return
	Look.put(paper, "Done. Please send me a picture of this" if done else "Test %d of %d, wait %d seconds" % [run + 1, RUNS.size(), int((RUNS.size() - run) * (SECONDS + 1) - t)], 24, 30, 21, Look.CHALK, Look.head())
	Look.put(paper, "Thousandths of a second for one picture. 16.7 are allowed for 60 a second, 33 for 30.", 24, 54, 11.5, Look.HAZE)
	for k in 4:
		Look.put(paper, ["Picture", "Slowest", "Match", "Drawing"][k], [300, 372, 444, 524][k], 80, 11.5, Look.HAZE, null, 2)
	for i in rows.size():
		var y := 104 + i * 27.0
		var q: Array = rows[i]
		if i:
			paper.draw_line(Vector2(24, y - 13.5), Vector2(526, y - 13.5), Look.THIN, 1)
		Look.put(paper, q[0], 24, y, 12.5, Look.CHALK, Look.semi() if i == 0 else null)
		for k in 4:
			Look.put(paper, "%.1f" % q[1 + k], [300, 372, 444, 524][k], y, 14, Look.CHALK if k < 2 else Look.HAZE, Look.head(), 2)
	if done:
		Look.put(paper, "Loading %.1f s, %s, %d × %d" % [loading, RenderingServer.get_video_adapter_name(), get_window().size.x, get_window().size.y], 170, paper.size.y - 33, 10, Look.HAZE)
		Look.lines(paper, _verdict(), 24, 104 + RUNS.size() * 27.0 + 2, 515, 11.5 if Quality.story == "" else 10.0, Look.CHALK)
	back.at(24, paper.size.y - 50, 0, 34)
