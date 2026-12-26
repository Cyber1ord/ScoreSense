extends Control
## The speed test: the same seconds of the same match again and again, each time with one thing left out. So it shows what costs how much.
const RUNS := [["As in the match", ""], ["Without the crowd", "crowd"], ["Without the players", "men"], ["Without shadows", "shade"], ["Without the pitch", "grass"], ["Picture at half size", "half"], ["Everything at its simplest", "low"]]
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
	add_child(view)
	move_child(view, 0)
	view.build(load("res://tools/play.gd").demo(), 1536)
	loading = (Time.get_ticks_msec() - t0) / 1000.0
	Engine.max_fps = 0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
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
	Quality.apply(view, 4 if what == "low" else was)                      # as his own match is drawn
	for c in view.stadium.crowd:
		c.set_meta("off", what == "crowd")
	view.visible = true
	view.stadium.lawn.visible = what != "grass"
	view.shade.render_target_update_mode = SubViewport.UPDATE_DISABLED if what == "shade" else SubViewport.UPDATE_ALWAYS
	if what == "half":
		get_viewport().scaling_3d_scale = .5
	_match()
	t = -1.0
	times.clear()
	script_ms = 0
	draw_ms = 0
	if done:
		back.visible = true
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED)
		Engine.max_fps = Quality.pace()
	paper.queue_redraw()


func _process(dt: float) -> void:
	if core == null:
		return
	var t0 := Time.get_ticks_usec()
	core.step(minf(dt, .05))
	view.show_match(minf(dt, .05))
	var what: String = RUNS[run][1] if not done else ""
	if what == "crowd":
		for c in view.stadium.crowd:
			c.visible = false
	elif what == "men":
		view.crew.visible = false
	var t1 := Time.get_ticks_usec()
	if done:
		return
	t += dt
	if t > 0:
		times.append(dt)
		script_ms += (t1 - t0) / 1000000.0
		draw_ms += RenderingServer.viewport_get_measured_render_time_cpu(get_viewport().get_viewport_rid()) + RenderingServer.get_frame_setup_time_cpu()
		if t >= SECONDS:
			_next()
	paper.queue_redraw()


func _table() -> void:
	paper.draw_rect(Rect2(0, 0, 560, paper.size.y), Color(Look.NIGHT, .86))
	if core == null:
		Look.put(paper, "Loading the stadium", 24, 30, 21, Look.CHALK, Look.head())
		return
	Look.put(paper, "Done. Please send me a picture of this" if done else "Test %d of %d, wait %d seconds" % [run + 1, RUNS.size(), int((RUNS.size() - run) * (SECONDS + 1) - t)], 24, 30, 21, Look.CHALK, Look.head())
	Look.put(paper, "All numbers are thousandths of a second for one picture. 33 are allowed.", 24, 54, 11.5, Look.HAZE)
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
		Look.put(paper, "Loading %.1f s, %s, %d × %d" % [loading, RenderingServer.get_video_adapter_name(), get_window().size.x, get_window().size.y], 24, 104 + RUNS.size() * 27.0 + 6, 11.5, Look.HAZE)
	back.at(24, paper.size.y - 50, 0, 34)
