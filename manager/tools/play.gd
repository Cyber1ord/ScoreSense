extends Node
## A match to look at: godot --path . res://tools/play.tscn -- at=20 out=/tmp/x.png [seed=7] [near=1] [until=party]
var opt := {}
var view := MatchView.new()
var core: MatchCore


static func kit(d: Dictionary) -> Dictionary:
	var o := {}
	for k in d:
		o[k] = Color(d[k]) if d[k] is String else d[k]
	return o


static func demo() -> Array:
	var boots := ["#ffffff", "#161616", "#d8ff3e", "#ff5a1f", "#19c3ff", "#f4f4f4", "#ff2d6f", "#ffd21f"]
	var heads := [[0, 3, 4, 9, 6, 1, 10, 8, 2, 13, 5], [7, 11, 14, 16, 17, 18, 19, 20, 21, 22, 15]]
	var out := []
	for s in 2:
		var m := []
		for i in 11:
			m.append({"head": heads[s][i], "number": [1, 2, 5, 6, 3, 4, 8, 10, 7, 9, 11][i], "boot": boots[(i * 3 + s) % 8], "tall": [1.04, 0.98, 1.03, 1.03, 0.99, 1.0, 0.98, 0.97, 0.98, 1.02, 0.97][i]})
		out.append(m)
	return [
		{"name": "Arsenal", "short": "Arsenal", "crowd": ["#db0007", "#ffffff"], "kit": kit({"shirt": "#d2122e", "sleeve": "#f4f4f2", "shorts": "#f4f4f2", "socks": "#d2122e", "trim": "#f4f4f2", "ink": "#ffffff", "low": "#c0102a", "weave": 4}), "keeper": kit({"shirt": "#e8c62e", "sleeve": "#e8c62e", "shorts": "#e8c62e", "socks": "#e8c62e", "trim": "#14181f", "ink": "#14181f", "low": "#14181f"}), "men": out[0]},
		{"name": "Crystal Palace", "short": "Palace", "crowd": ["#1b458f", "#c4122e"], "kit": kit({"shirt": "#1b458f", "second": "#c4122e", "sleeve": "#1b458f", "shorts": "#1b458f", "socks": "#1b458f", "trim": "#c4122e", "ink": "#ffffff", "low": "#ffffff", "look": 1, "weave": 1}), "keeper": kit({"shirt": "#3fae5a", "sleeve": "#3fae5a", "shorts": "#3fae5a", "socks": "#3fae5a", "trim": "#14181f", "ink": "#14181f", "low": "#14181f"}), "men": out[1]}]


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		var k := a.split("=", true, 1)
		opt[k[0]] = k[1] if k.size() > 1 else "1"
	var t0 := Time.get_ticks_msec()
	MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin"))
	var t1 := Time.get_ticks_msec()
	add_child(view)
	view.build(demo())
	view.near = opt.has("near")
	view.far = 0.0 if not opt.has("far") else float(opt.far)
	core = MatchCore.new()
	core.start(int(opt.get("seed", "7")), {"rate": 0.32, "replay": true})
	for e in [[2, 0, 3], [8, 0, 5], [4, 1, 7], [1, 0, 11], [16, 1, 25], [32, 1, 18], [1, 1, 32]]:
		core.add_event(e[0], e[1], e[2], 0)
	view.start(core)
	print("movements ", t1 - t0, " ms, stadium and men ", Time.get_ticks_msec() - t1, " ms")
	if opt.has("out"):
		run()


func run() -> void:
	var t := 0.0
	var goal: String = opt.get("until", "")
	var extra := float(opt.get("more", "0"))
	while t < 400:
		core.step(1 / 60.0)
		t += 1 / 60.0
		if goal != "":
			var s := core.state()
			if s.snap:
				view._snap = true
			if s.view == ["tv", "near", "corner", "party", "hero", "film", "card"].find(goal) and goal != "card" or (goal == "film" and s.film) or (goal == "card" and s.card):
				break
		elif t >= float(opt.get("at", "10")):
			break
	var e := 0.0
	while e < extra or e == 0.0:
		core.step(1 / 60.0)
		view.show_match(1 / 60.0)
		e += 1 / 60.0
	for m in view.men:
		m._was = m.position
	for i in 5:
		view.show_match(0.0001)
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(opt.out)
	print("at ", t, " clock ", core.state().clock, " faces ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), " calls ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), " ", view._last)
	get_tree().quit()


func _process(dt: float) -> void:
	if opt.has("out"):
		return
	core.step(minf(dt, 0.05))
	view.show_match(minf(dt, 0.05))
