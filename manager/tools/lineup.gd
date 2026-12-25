extends Node3D
## A test stage: men on the pitch at night. Pictures: godot --path . -- out=/tmp/x.png shot=face who=3

var opt := {}
var men: Array[Man] = []
var cam := Camera3D.new()
var shade := Shade.new(2048)


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		var k := a.split("=", true, 1)
		opt[k[0]] = k[1] if k.size() > 1 else "1"
	var world := WorldEnvironment.new()
	var env := Environment.new()
	var sky := Sky.new()
	var im := Image.load_from_file("/tmp/gd/pano.png")
	im.generate_mipmaps()
	var pano := ImageTexture.create_from_image(im)
	sky.sky_material = Man.look("stands", {"around_pic": pano, "blur": float(opt.get("blur", "2.2"))})
	sky.process_mode = Sky.PROCESS_MODE_QUALITY
	sky.radiance_size = Sky.RADIANCE_SIZE_32
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED
	env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	world.environment = env
	add_child(world)
	RenderingServer.global_shader_parameter_set("around", pano)
	RenderingServer.global_shader_parameter_set("exposure", float(opt.get("exp", "1.0")))
	add_child(shade)
	cam.cull_mask = 1
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(160, 160)
	ground.mesh = plane
	ground.material_override = Man.look("grass", {"blades": _tex("res://ground/grass.webp"), "blots": _tex("res://ground/clouds.png")})
	add_child(ground)
	var kit := {"shirt": Color("#d2122e"), "sleeve": Color("#f4f4f2"), "shorts": Color("#f4f4f2"), "socks": Color("#d2122e"), "trim": Color("#f4f4f2"), "ink": Color("#ffffff"), "low": Color("#c0102a"), "look": 0, "weave": 4}
	var heads: Array = str(opt.get("heads", "0,1,2,3,4,5,6,7,8,9,10")).split(",")
	for i in heads.size():
		var k := kit.duplicate()
		k["number"] = i + 1
		var m := Man.new().build(int(heads[i]), k, {"hair": opt.get("hair", "1") == "1", "boot": Color(["#f2f2f0", "#d8ff3a", "#16181c", "#ff5b3a", "#f2f2f0", "#29c4e8", "#f2f2f0", "#ff6fa8", "#16181c", "#f7c531", "#e9e9ee"][i % 11])})
		add_child(m)
		m.position = Vector3((i - (heads.size() - 1) / 2.0) * 0.72, 0, 0)
		People.pose(m.bones, opt.get("clip", "m_idle_neutral_01"), float(opt.get("t", str(i * 0.7))), true, deg_to_rad(float(opt.get("arms", "7"))))
		men.append(m)
	add_child(cam)
	cam.fov = float(opt.get("fov", "24"))
	cam.near = 0.05
	var who := men[int(opt.get("who", "0"))]
	var eye := who.bones.global_transform * who.bones.get_bone_global_pose(5) * Vector3(0, 0.07, 0.09)
	match opt.get("shot", "face"):
		"face":
			cam.look_at_from_position(eye + Vector3(float(opt.get("x", "0.25")), 0.03, 1.15), eye + Vector3(0, -0.02, 0))
		"bust":
			cam.look_at_from_position(eye + Vector3(float(opt.get("x", "0.9")), 0.0, 2.2), eye + Vector3(0, -0.22, 0))
		"body":
			cam.look_at_from_position(Vector3(who.position.x + float(opt.get("x", "0.0")), 1.2, 5.2), Vector3(who.position.x, 0.95, 0))
		"arm":
			var a := who.bones.global_transform * who.bones.get_bone_global_pose(9) * Vector3.ZERO
			cam.look_at_from_position(a + Vector3(0.5, 0.25, 1.1), a + Vector3(0, 0.12, 0))
		"hand":
			var a := who.bones.global_transform * who.bones.get_bone_global_pose(9) * Vector3.ZERO + Vector3(0, -0.07, 0)
			var w := deg_to_rad(float(opt.get("turn", "0")))
			cam.look_at_from_position(a + Vector3(sin(w), 0.1, cos(w)) * 0.9, a)
		"hip":
			var a := who.bones.global_transform * who.bones.get_bone_global_pose(0) * Vector3.ZERO
			var w := deg_to_rad(float(opt.get("turn", "0")))
			cam.look_at_from_position(a + Vector3(sin(w), 0.05, cos(w)) * 1.7, a + Vector3(0, -0.15, 0))
		"knee":
			cam.look_at_from_position(Vector3(who.position.x + 0.5, 0.75, 1.9), Vector3(who.position.x, 0.42, 0))
		"line":
			cam.look_at_from_position(Vector3(0, 1.35, 9.2), Vector3(0, 0.95, 0))
	shade.aim(Vector3(who.position.x, 1.0, 0) if opt.get("shot", "face") != "line" else Vector3(0, 1, 0), 3.0 if opt.get("shot", "face") != "line" else 11.0)
	if opt.has("hands"):
		for m in men:
			m.hold(float(opt.hands))
	if opt.has("feel"):
		for m in men:
			m.feel(opt.feel, 1.0)
	if opt.has("out"):
		for i in 6:
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(opt.out)
		print("faces ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), " calls ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))
		get_tree().quit()


func _tex(p: String) -> Texture2D:
	var i := Image.load_from_file(ProjectSettings.globalize_path(p))
	i.generate_mipmaps()
	return ImageTexture.create_from_image(i)
