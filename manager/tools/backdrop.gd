extends Node
## The picture behind the menus: the stadium at night, nobody on the pitch.  -- out=/tmp/x.png [cam=x,y,z,lx,ly,lz,fov]
func _ready() -> void:
	var opt := {}
	for a in OS.get_cmdline_user_args():
		var k := a.split("=", true, 1)
		opt[k[0]] = k[1] if k.size() > 1 else "1"
	MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin"))
	var view := MatchView.new()
	add_child(view)
	var d: Array = load("res://tools/play.gd").demo()
	d[0].name = "ProofPick"
	d[0].short = "ProofPick"
	d[1].name = "Manager"
	d[1].short = "Manager"
	d[0].crowd = ["#24416e", "#e7ecef"]
	d[1].crowd = ["#8b2f3a", "#d9dee6"]
	view.build(d)
	var core := MatchCore.new()
	core.start(7, {"rate": 0.32})
	view.start(core)
	view.show_match(0.0)
	for m in view.men:
		m.visible = false
	view.ball.visible = false
	view.ring.visible = false
	view.stadium.write("", "")
	var c: PackedStringArray = str(opt.get("cam", "-40,24,37,14,-1,-9,46")).split(",")
	view.cam.look_at_from_position(Vector3(float(c[0]), float(c[1]), float(c[2])), Vector3(float(c[3]), float(c[4]), float(c[5])))
	view.cam.fov = float(c[6])
	view.stadium.seen_from(view.cam.position)
	for i in 23:
		view.stadium.under(i, 0, 0, false)
	for i in 6:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(opt.get("out", "/tmp/x.png"))
	get_tree().quit()
