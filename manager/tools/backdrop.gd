extends Node
## The stadium behind the menus, at night, nobody on the pitch. Three photographs from one place: people and seats in black, then the club's first colour in white,
## then the second one. tools/backdrop.py makes one picture and one plan of the colours out of them; the app paints it in the colours of his club.
## -- out=/tmp/x (writes /tmp/x0.png, x1.png, x2.png) [cam=x,y,z,lx,ly,lz,fov] [soft=0..3]
func _ready() -> void:
	var opt := {}
	for a in OS.get_cmdline_user_args():
		var k := a.split("=", true, 1)
		opt[k[0]] = k[1] if k.size() > 1 else "1"
	MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin"))
	for turn in (1 if opt.has("quick") else 3):
		var view := MatchView.new()
		add_child(view)
		var d: Array = load("res://tools/play.gd").demo()
		d[0].name = "ProofPick"
		d[0].short = "ProofPick"
		d[1].name = "Manager"
		d[1].short = "Manager"
		var now := ["#db0007" if opt.has("quick") else "#ffffff" if turn == 1 else "#000000", "#ffffff" if turn == 2 or opt.has("quick") else "#000000"]
		d[0].crowd = now
		d[1].crowd = now
		view.build(d)
		d[0].crowd = ["#1d3f74", "#e7ecef"]                                  # the boards keep their colours
		d[1].crowd = ["#1d3f74", "#e7ecef"]
		var core := MatchCore.new()
		core.start(7, {"rate": 0.32})
		view.start(core)
		view.show_match(0.0)
		view.crew.visible = false
		view.ball.visible = false
		view.ring.visible = false
		view.stadium.write("", "")
		var c: PackedStringArray = str(opt.get("cam", "-34,24,54,8,3,-10,58")).split(",")
		view.cam.look_at_from_position(Vector3(float(c[0]), float(c[1]), float(c[2])), Vector3(float(c[3]), float(c[4]), float(c[5])))
		view.cam.fov = float(c[6])
		view.stadium.seen_from(view.cam.position)
		view.stadium.out_of_focus(float(opt.get("soft", "0")))
		for i in 23:
			view.stadium.under(i, 0, 0, false)
		for i in 6:
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s%d.png" % [opt.get("out", "/tmp/x"), turn])
		view.queue_free()
		await get_tree().process_frame
	get_tree().quit()
