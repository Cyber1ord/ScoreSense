extends Node3D
## The eleven of a club as stock figures: godot --path . res://tools/team.tscn -- club=Arsenal out=/tmp/x.png [face=1]
func _ready() -> void:
	var opt := {}
	for a in OS.get_cmdline_user_args():
		var k := a.split("=", true, 1)
		opt[k[0]] = k[1] if k.size() > 1 else "1"
	var world := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#14233a")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED
	env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	world.environment = env
	add_child(world)
	RenderingServer.global_shader_parameter_set("around", load("res://ground/around.webp"))
	RenderingServer.global_shader_parameter_set("exposure", 1.0)
	var shade := Shade.new(2048)
	add_child(shade)
	var w := World.fresh(1)
	var c: Club = w.clubs.filter(func(x): return x.name == opt.club or x.short == opt.club)[0]
	var face: bool = opt.has("face")
	var step := .46 if face else .78
	for i in 11:
		var p := c.plan.xi[i]
		var l := Looks.of(p, w)
		var k := Looks.kit(c.home_kit if i else ["#2f9e57", "#2f9e57", "#2f9e57", "#2f9e57", "#1c1c1c", "#2f9e57", "#ffffff", "#ffffff", "", 0, 3])
		k["number"] = p.num
		var m := Man.new().build(l.head, k, l)
		add_child(m)
		m.bones.scale = Vector3(l.tall * l.broad, l.tall, l.tall * l.broad)
		m.position = Vector3((i - 5) * step, 0, 0)
		People.idle(m.bones, "stand" if i % 2 else "wait", i * .9)
		m.feel("happy", .35)
		m.feel("shut", .05)
		print(p.name, " ", l.head)
	shade.aim(Vector3(0, 1, 0), 12.0)
	var cam := Camera3D.new()
	cam.cull_mask = 1
	add_child(cam)
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = .44 if face else 2.1
	cam.look_at_from_position(Vector3(0, 1.66 if face else 1.0, 9), Vector3(0, 1.66 if face else 1.0, 0))
	for i in 6:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(opt.get("out", "/tmp/team.png"))
	get_tree().quit()
