extends Node
## The small test app: the match runs, the phone goes through four levels of quality and shows how many pictures a second it manages.
const LEVELS := [
	{"name": "Best", "msaa": Viewport.MSAA_4X, "shadow": 2048, "scale": 1.0, "thin": false},
	{"name": "Good", "msaa": Viewport.MSAA_2X, "shadow": 1536, "scale": 1.0, "thin": false},
	{"name": "Light", "msaa": Viewport.MSAA_2X, "shadow": 1024, "scale": 0.8, "thin": false},
	{"name": "Lightest", "msaa": Viewport.MSAA_DISABLED, "shadow": 1024, "scale": 0.67, "thin": true}]
const SECONDS := 10.0
const TOURS := [[0, false], [1, false], [2, false], [3, false], [1, true]]    # which quality, and from near by: always the same seconds of the same match

var view: MatchView
var core: MatchCore
var level := -1
var t := 0.0
var frames := 0
var times := PackedFloat32Array()
var results := []
var label := Label.new()
var table := Label.new()
var button := Button.new()
var faces := Button.new()
var done := false
var face := -1                                                               # whose face fills the screen
var shown := 0.0


func _ready() -> void:
	var ui := CanvasLayer.new()
	ui.scale = Vector2(.5, .5)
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
	button.position = Vector2(1420, 660)
	button.custom_minimum_size = Vector2(210, 96)
	ui.add_child(button)
	button.pressed.connect(func():
		face = -1
		view.near = not view.near
		view._snap = true)
	faces.text = "Faces"
	faces.add_theme_font_override("font", f)
	faces.add_theme_font_size_override("font_size", 30)
	faces.position = Vector2(1190, 660)
	faces.custom_minimum_size = Vector2(210, 96)
	faces.visible = false
	ui.add_child(faces)
	faces.pressed.connect(func():
		face = (face + 1) % 22
		shown = 0.0
		table.visible = false
		faces.text = "Next face"
		label.text = "")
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


func _new_match(seed_ := 0) -> void:
	core = MatchCore.new()
	core.start(seed_ if seed_ else randi() % 100000, {"rate": 0.32, "replay": true})
	for e in [[2, 0, 5], [8, 0, 7], [1, 0, 10], [4, 1, 14], [8, 1, 18], [32, 1, 21], [1, 1, 26], [2, 1, 30], [8, 0, 34], [4, 0, 38], [1, 0, 44], [16, 1, 50], [2, 0, 55], [8, 0, 58], [1, 1, 64], [4, 1, 70], [8, 0, 74], [2, 0, 78], [1, 0, 84]]:
		core.add_event(e[0], e[1], e[2], 0)
	view.start(core)


func next() -> void:
	if level >= 0:
		var a := Array(times)
		a.sort()
		results.append("%s%s: %.0f pictures a second, the slowest hundredth %.0f" % [LEVELS[TOURS[level][0]].name, " from near by" if TOURS[level][1] else "", frames / t, 1.0 / maxf(0.001, a[int(a.size() * 0.99)])])
	level += 1
	done = level >= TOURS.size()
	if done:
		apply(1)
		view.near = false
		faces.visible = true
		Engine.max_fps = 30
		label.text = "Done. Please send me a picture of this screen, then press Faces"
	else:
		apply(TOURS[level][0])
		view.near = TOURS[level][1]
		_new_match(7)
		for k in 240:
			core.step(1 / 60.0)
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
	if face < 0:
		if core.state().done:
			_new_match()
		core.step(minf(dt, 0.05))
	view.show_match(minf(dt, 0.05))
	if face >= 0:
		_look_at_face(dt)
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
		label.text = "Test %d of 5, %s: %d pictures a second. Wait %d seconds" % [level + 1, LEVELS[TOURS[level][0]].name, Engine.get_frames_per_second(), int((TOURS.size() - level) * (SECONDS + 1.5) - t)]
		if t >= SECONDS:
			next()


## one man after another: earnest, smiling, laughing
func _look_at_face(dt: float) -> void:
	shown += dt
	var m := view.men[face]
	var g := m.bones.global_transform * m.bones.get_bone_global_pose(5)
	var front := g.basis.z.normalized()
	var at := g.origin + g.basis.y.normalized() * 0.075
	view.cam.look_at_from_position(at + front * 1.35 + front.cross(Vector3.UP) * 0.28 + Vector3(0, 0.03, 0), at)
	view.cam.fov = 21
	view.shade.aim(Vector3(at.x, 1.3, at.z), 3.0)
	m.detail(2000)
	var laugh := smoothstep(2.6, 3.0, shown) - smoothstep(4.6, 5.0, shown)
	var smile := smoothstep(1.0, 1.5, shown) - smoothstep(2.6, 3.0, shown) + 0.6 * smoothstep(4.6, 5.0, shown)
	for k in ["sad", "breathe", "effort"]:
		m.feel(k, 0.0)
	m.feel("bold", laugh)
	m.feel("happy", smile)
