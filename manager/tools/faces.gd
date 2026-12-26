extends Node3D
## A sheet of faces in the light of the match: columns = heads, rows = what they show, seen from any side of the ground.
## godot --path . res://tools/faces.tscn -- out=/tmp/x.png heads=13,9 rows="neutral;happy:1;bold:0.6+happy:0.8" from=90 look=20

var opt := {}


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		var k := a.split("=", true, 1)
		opt[k[0]] = k[1] if k.size() > 1 else "1"
	var world := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#1a2733")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED
	env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	world.environment = env
	add_child(world)
	var im := Image.load_from_file("/tmp/gd/pano.png")
	im.generate_mipmaps()
	RenderingServer.global_shader_parameter_set("around", ImageTexture.create_from_image(im))
	RenderingServer.global_shader_parameter_set("exposure", float(opt.get("exp", "1.0")))
	var shade := Shade.new(2048)
	add_child(shade)
	var heads: Array = str(opt.get("heads", "0,1,2,3,4,5,6,7")).split(",")
	var rows: Array = str(opt.get("rows", "neutral")).split(";")
	var side := deg_to_rad(float(opt.get("from", "0")))
	var turn := deg_to_rad(float(opt.get("look", "0")))
	var stage := Basis(Vector3.UP, side)
	var crew := Crew.new()
	crew.dress([{"shirt": Color("#d2122e"), "sleeve": Color("#f4f4f2"), "shorts": Color("#f4f4f2"), "socks": Color("#d2122e"), "trim": Color("#f4f4f2"), "ink": Color("#ffffff"), "low": Color("#c0102a"), "look": 0, "weave": 4}])
	add_child(crew)
	var wide := 0.44
	var high := 0.42
	var q: Array[Quaternion] = []
	for r in rows.size():
		for c in heads.size():
			var m := crew.add({"head": int(heads[c]), "number": 9, "hair": opt.get("hair", "1") == "1", "curl": 0.0, "shape": JSON.parse_string("[" + str(opt.get("shape", "0/0/0/0/0/0/0/0/0/0")).split(";")[r % str(opt.get("shape","0")).split(";").size()].replace("/", ",") + "]") if opt.has("shape") else [0,0,0,0,0,0,0,0,0,0], "beard": int(str(opt.get("beard","0")).split(",")[r % str(opt.get("beard","0")).split(",").size()]), "thick": float(str(opt.get("thick","0")).split(",")[r % str(opt.get("thick","0")).split(",").size()])}, 0)
			m.position = stage * Vector3((c - (heads.size() - 1) / 2.0) * wide, -r * high, r * 1.1)
			m.yaw = turn + side
			m.px = float(opt.get("px", "1000"))
			if rows[r] != "neutral":
				for f: String in rows[r].split("+"):
					m.feel(f.get_slice(":", 0), float(f.get_slice(":", 1)))
			crew.pose(m, People.idle(q, opt.get("clip", "stand"), float(opt.get("t", str(c * 0.7)))), q)
	crew.sort_men()
	shade.aim(stage * Vector3(0, 1.62 - (rows.size() - 1) * high / 2, 0.55 * (rows.size() - 1)), maxf(heads.size() * wide, rows.size() * 1.3) + 0.8)
	var cam := Camera3D.new()
	cam.cull_mask = 1
	cam.near = 0.05
	add_child(cam)
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = rows.size() * high
	var middle := stage * Vector3(0, 1.655 - (rows.size() - 1) * high / 2, 0)
	cam.look_at_from_position(middle + stage * Vector3(0, 0.0, 8), middle)
	for i in 6:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(opt.get("out", "/tmp/faces.png"))
	get_tree().quit()
