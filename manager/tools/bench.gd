extends Node
## The small test app: the match runs, the phone goes through four levels of quality and shows how many pictures a second it manages.
const LEVELS := [
	{"name": "Best", "msaa": Viewport.MSAA_4X, "shadow": 2048, "scale": 1.0, "thin": false},
	{"name": "Good", "msaa": Viewport.MSAA_2X, "shadow": 1536, "scale": 1.0, "thin": false},
	{"name": "Light", "msaa": Viewport.MSAA_2X, "shadow": 1024, "scale": 0.8, "thin": false},
	{"name": "Lightest", "msaa": Viewport.MSAA_DISABLED, "shadow": 1024, "scale": 0.67, "thin": true}]
const SECONDS := 12.0

var view: MatchView
var core: MatchCore
var level := -1
var t := 0.0
var slow := 0.0
var frames := 0
var times := PackedFloat32Array()
var results := []
var label := Label.new()
var table := Label.new()
var button := Button.new()
var done := false


func _ready() -> void:
	var ui := CanvasLayer.new()
	add_child(ui)
	var f: Font = load("res://ui/Archivo-Semi.ttf")
	for l: Label in [label, table]:
		l.add_theme_font_override("font", f)
		l.add_theme_constant_override("outline_size", 10)
		l.add_theme_color_override("font_outline_color", Color(0.03, 0.06, 0.1, 0.85))
		ui.add_child(l)
	label.add_theme_font_size_override("font_size", 34)
	label.position = Vector2(110, 18)
	label.text = "Loading the stadium"
	table.add_theme_font_size_override("font_size", 38)
	table.position = Vector2(110, 90)
	button.text = "Camera"
	button.add_theme_font_override("font", f)
	button.add_theme_font_size_override("font_size", 30)
	button.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	button.position = Vector2(1420, 660)
	button.custom_minimum_size = Vector2(210, 96)
	ui.add_child(button)
	button.pressed.connect(func(): view.near = not view.near)
	await get_tree().process_frame
	await get_tree().process_frame
	var t0 := Time.get_ticks_msec()
	MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin"))
	view = MatchView.new()
	add_child(view)
	view.build(load("res://tools/play.gd").demo())
	_new_match()
	results.append("Loading took %.1f seconds" % ((Time.get_ticks_msec() - t0) / 1000.0))
	next()


func _new_match() -> void:
	core = MatchCore.new()
	core.start(randi() % 100000, {"rate": 0.32, "replay": true})
	for e in [[2, 0, 5], [8, 0, 7], [1, 0, 10], [4, 1, 14], [8, 1, 18], [32, 1, 21], [1, 1, 26], [2, 1, 30], [8, 0, 34], [4, 0, 38], [1, 0, 44], [16, 1, 50], [2, 0, 55], [8, 0, 58], [1, 1, 64], [4, 1, 70], [8, 0, 74], [2, 0, 78], [1, 0, 84]]:
		core.add_event(e[0], e[1], e[2], 0)
	view.start(core)


func next() -> void:
	if level >= 0:
		var a := Array(times)
		a.sort()
		results.append("%s: %.0f pictures a second, the slowest hundredth %.0f" % [LEVELS[level].name, frames / t, 1.0 / maxf(0.001, a[int(a.size() * 0.99)])])
	level += 1
	done = level >= LEVELS.size()
	if done:
		apply(0)
		label.text = "Done. Please send me a picture of this screen"
	else:
		apply(level)
	table.text = "\n".join(results)
	t = -1.5
	frames = 0
	times.clear()


func apply(i: int) -> void:
	var l: Dictionary = LEVELS[i]
	var v := get_viewport()
	v.msaa_3d = l.msaa
	v.scaling_3d_scale = l.scale
	view.shade.size = Vector2i(l.shadow, l.shadow)
	view.stadium.thin(l.thin)


func _process(dt: float) -> void:
	if core == null:
		return
	if core.state().done:
		_new_match()
	core.step(minf(dt, 0.05))
	view.show_match(minf(dt, 0.05))
	for m in core.messages():
		if m.k == "sound" and m.text == "goal":
			view.stadium.cheer(1.0, 0 if core.state().star < 11 else 1)
	view.stadium.write("%d - %d" % [core.state().score.x, core.state().score.y], "%d'" % int(core.state().clock))
	t += dt
	if done:
		return
	if t > 0:
		frames += 1
		times.append(dt)
		label.text = "Test %d of 4, %s: %d pictures a second. Wait %d seconds" % [level + 1, LEVELS[level].name, Engine.get_frames_per_second(), int((LEVELS.size() - level) * SECONDS - t)]
		if t >= SECONDS:
			next()
