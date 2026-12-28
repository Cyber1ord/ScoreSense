class_name Stadium
extends Node3D
## The ground on a match night: grass, goals with nets that move, the stands full of people, light boards, floodlights, sky.
## Nothing here knows the match. The view says where the camera is and which side has scored.

const LX := 58.7
const LZ := 39.9
const ROUND := 9.0
const FLASH := 14

var joy := Vector2.ZERO
var clock := 0.0
var crowd: Array[MultiMeshInstance3D] = []
var nets := []
var lawn: MeshInstance3D
var hits := [{}, {}]
var patches: MultiMesh
var _boards: ShaderMaterial
var _party := 0.0
var _scored := 0
var _tick := 0.0
var _halo: MultiMesh
var _seats := []
var _near: Array[MeshInstance3D] = [] ## the stand under the main camera
var _screen: Screen
var _dice := RandomNumberGenerator.new()
var look := {"kind": "", "motif": 0, "lawn": 0, "fill": 1.0}                 # how this ground looks: Arena.of()
var _path := ""
var _fall: MeshInstance3D
var _drops: ShaderMaterial


static func lin(c: Color) -> Vector3:
	var l := c.srgb_to_linear()
	return Vector3(l.r, l.g, l.b)


func _mesh(res: String, m: Material, layers := 1) -> MeshInstance3D:
	var o := MeshInstance3D.new()
	o.mesh = load("res://ground/" + _path + res + ".res")
	o.material_override = m
	o.layers = layers
	add_child(o)
	return o


## a part of the ring whose piece on the camera's side can be left out
func _ring(res: String, m: Material) -> void:
	_mesh(res, m)
	_near.append(_mesh(res + "_near", m))


## clubs = two times {name, short, crowd: [main colour, second colour]}
func build(clubs: Array, place := {}) -> void:
	look.merge(place, true)
	_path = look.kind + "/" if look.kind else ""
	var c0: Array = clubs[0].crowd
	var c1: Array = clubs[1].crowd
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	var sky := Sky.new()
	sky.sky_material = Crew.look("night", {"clouds": load("res://ground/clouds.png")})
	sky.radiance_size = Sky.RADIANCE_SIZE_32
	env.environment.sky = sky
	env.environment.background_mode = Environment.BG_SKY
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED
	env.environment.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	env.environment.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	add_child(env)
	RenderingServer.global_shader_parameter_set("around", load("res://ground/around.webp"))
	RenderingServer.global_shader_parameter_set("exposure", 1.06)

	var plane := PlaneMesh.new()
	plane.size = Vector2(172, 132)
	var grass := MeshInstance3D.new()
	grass.mesh = plane
	grass.material_override = Crew.look("grass", {"blades": load("res://ground/grass.webp"), "again": load("res://ground/grass.webp"), "blots": load("res://ground/clouds.png"), "marks": load("res://ground/marks.png"), "green": look.get("green", Color.WHITE)})
	var own := Shader.new()                                                   # its own programme: the pattern and the rain are built in
	own.code = (load("res://shaders/grass.gdshader") as Shader).code.replace("#define CUT 0", "#define CUT %d" % look.lawn).replace("#define WET 0", "#define WET %d" % int(Light.now.ends_with("rain")))
	grass.material_override.shader = own
	add_child(grass)
	lawn = grass

	_ring("walls", Crew.look("ring", {"has_pic": 0.0}))
	_ring("seats", Crew.look("ring", {"pic": load("res://ground/seatrow.png"), "tint": look.get("seats", Color(c0[0])), "tint2": look.get("seats2", Color(c0[1])), "motif": look.motif, "tinted": 1.0}))
	_mesh("roof", Crew.look("ring", {"pic": load("res://ground/beams.png"), "tint": look.get("roof", Color.WHITE), "tinted": 1.0}))
	var sunny := Light.sunny and not Light.now.begins_with("dusk")
	if look.kind == "":
		_mesh("rooms", Crew.look("ring", {"pic": load("res://ground/rooms.png"), "own_light": .8}))
	else:                                                                    # here one sees out of the ground
		_path = ""
		_mesh("land", Crew.look("ring", {"has_pic": 0.0}))
		if look.kind != "ring":
			_mesh("town", Crew.look("ring", {"pic": load("res://ground/town.png")}))
		_path = look.kind + "/"
	_mesh("lamps", Crew.look("ring", {"pic": load("res://ground/lampface.png"), "hazy": 0.0, "own_light": 1.0, "tint": Color(.12, .13, .15) if sunny else Color.WHITE, "tinted": 1.0 if sunny else 0.0}))
	_boards = Crew.look("ring", {"own_light": 1.0})
	_ring("boards", _boards)
	var banners := Crew.look("ring", {"own_light": 1.0})
	_ring("banners", banners)
	var screen := Crew.look("ring", {"own_light": 1.0})
	_mesh("screens", screen)
	var words := Words.new()
	words.clubs = clubs
	add_child(words)
	words.ready_for(_boards, banners)
	_screen = Screen.new()
	_screen.clubs = clubs
	add_child(_screen)
	screen.set_shader_parameter("pic", _screen.get_texture())

	var pale := func(c) -> Color: return Color(c).lerp(Color.WHITE, 0.25)
	var dye := PackedVector3Array()
	for c in [c0, c1]:
		dye.append_array([lin(Color(c[0])), lin(Color(c[1])), lin(Color(c[0])) * 0.78, lin(Color(c[0]))])
	for c in ["#15181c", "#1c2733", "#2f3a45", "#5a646c", "#8d9499", "#d4d6d4", "#4a3a2c", "#d8e62a"]:
		dye.append(lin(Color(c)))
	dye.append_array([lin(pale.call(c0[1])), lin(pale.call(c1[1]))])
	var folk := Crew.look("crowd", {"pic": load("res://ground/crowd.webp"), "dye": dye})
	for k in 9:
		var o := MultiMeshInstance3D.new()
		o.multimesh = load("res://ground/%scrowd%d.res" % [_path, k])
		o.material_override = folk
		add_child(o)
		crowd.append(o)
	thin(false)
	if Light.now.ends_with("rain"):
		_let_it_fall()
	var f := MultiMeshInstance3D.new()
	f.multimesh = load("res://ground/%sflags.res" % _path)
	f.material_override = Crew.look("flags", {"dye": dye})
	add_child(f)
	_halo = load("res://ground/%shalo.res" % _path).duplicate()
	var h := MultiMeshInstance3D.new()
	h.multimesh = _halo
	h.material_override = Crew.look("halo")
	h.custom_aabb = AABB(Vector3(-120, -10, -120), Vector3(240, 80, 240))
	h.visible = not sunny                                                    # the floodlights are off
	add_child(h)

	_path = ""
	for side in [1, -1]:
		var g := _mesh("goal", Crew.look("frame"), 3)
		var n := _mesh("net", Crew.look("net"))
		hits[0 if side < 0 else 1] = {"was": Vector3(-50, 0, 0), "within": false, "dents": [[Vector3.ZERO, Vector3.ZERO, Vector3.ZERO], [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]], "swing": 0.0, "clock": 0.0, "moves": false}
		for o in [g, n]:
			o.position.x = side * 52.5
			o.rotation.y = 0.0 if side > 0 else PI
		nets.append(n)
	var pole := CylinderMesh.new()
	pole.top_radius = 0.022
	pole.bottom_radius = 0.022
	pole.height = 1.5
	pole.radial_segments = 6
	pole.rings = 1
	var cloth := PlaneMesh.new()
	cloth.size = Vector2(0.46, 0.32)
	cloth.orientation = PlaneMesh.FACE_Z
	cloth.center_offset = Vector3(0.23, 0, 0)
	cloth.subdivide_width = 6
	for x in [-52.5, 52.5]:
		for z in [-34.0, 34.0]:
			for e in [[pole, "frame", 0.75], [cloth, "cornerflag", 1.32]]:
				var o := MeshInstance3D.new()
				o.mesh = e[0]
				o.material_override = Crew.look(e[1], {"paint": Color(c0[0]) if e[1] == "cornerflag" else Color.WHITE})
				o.position = Vector3(x, e[2], z)
				o.layers = 3 if e[1] == "frame" else 1
				add_child(o)

	var spot := PlaneMesh.new()
	spot.size = Vector2.ONE
	patches = MultiMesh.new()
	patches.transform_format = MultiMesh.TRANSFORM_3D
	patches.use_colors = true
	patches.mesh = spot
	patches.instance_count = 24 + 69
	for i in 93:
		patches.set_instance_color(i, Color(0, 0, 0, 0.42 if i < 24 else 0.17))
		patches.set_instance_transform(i, Transform3D(Basis().scaled(Vector3.ZERO), Vector3.ZERO))
	var p := MultiMeshInstance3D.new()
	p.multimesh = patches
	p.material_override = Crew.look("patch")
	p.custom_aabb = AABB(Vector3(-90, -1, -70), Vector3(180, 3, 140))
	add_child(p)


## rain: nine hundred drops in a box that goes with the camera
func _let_it_fall() -> void:
	var q := QuadMesh.new()
	q.size = Vector2(2, 2)
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_custom_data = true
	m.mesh = q
	m.instance_count = 900
	for i in m.instance_count:
		m.set_instance_transform(i, Transform3D())
		m.set_instance_custom_data(i, Color(_dice.randf(), _dice.randf(), _dice.randf(), _dice.randf()))
	_drops = Crew.look("fall")
	var o := MultiMeshInstance3D.new()
	o.multimesh = m
	o.material_override = _drops
	o.custom_aabb = AABB(Vector3(-200, -60, -200), Vector3(400, 200, 400))
	add_child(o)


const WAY := [Vector3(-0.8036, -0.5952, 1.470), Vector3(0.7214, 0.6925, 1.516), Vector3(-0.6044, 0.7967, 1.593)]


## the soft patches under man i
func under(i: int, x: float, z: float, on: bool) -> void:
	var s := 1.0 if on else 0.0
	patches.set_instance_transform(i, Transform3D(Basis().scaled(Vector3(0.95 * s, 1, 0.95 * s)), Vector3(x, 0.012, z)))
	for k in 3:
		var w: Vector3 = WAY[k]
		patches.set_instance_transform(24 + i * 3 + k, Transform3D(Basis(Vector3.UP, atan2(w.x, w.y)) * Basis().scaled(Vector3(0.5 * s, 1, w.z * 1.5 * s)), Vector3(x + w.x * w.z * 0.55, 0.01, z + w.y * w.z * 0.55)))


func under_ball(p: Vector3) -> void:
	var e := 0.34 + clampf(p.y, 0, 6) * 0.12
	patches.set_instance_transform(23, Transform3D(Basis().scaled(Vector3(e, 1, e)), Vector3(p.x, 0.013, p.z)))


## v = how glad (1 = a goal), side = whose supporters, -1 = both
func cheer(v: float, side: int) -> void:
	if side != 1:
		joy.x = maxf(joy.x, v)
	if side != 0:
		joy.y = maxf(joy.y, v)
	if v >= 1:
		_party = 7
		_scored = maxi(side, 0)


## the nets give way where the ball is, in the match and in the film alike. Returns how hard it has just been hit (0 = not at all)
func netting(b: Vector3, dt: float) -> float:
	var hard := 0.0
	for g in 2:
		var h: Dictionary = hits[g]
		var side := 1.0 if g else -1.0
		var p := Vector3(b.x * side - 52.5, b.y, b.z * side)                  # seen from this goal: over the line, up, across
		var back := 2.0 - .55 * pow(clampf(p.y / 2.5, 0, 1), 2)
		var was: Vector3 = h.was
		h.was = p
		if p.x <= 0 or p.x > 3.4:
			h.within = false
		elif was.distance_to(p) > 3:                                         # a cut: he sees at once whether it lies inside
			h.within = absf(p.z) < 4 and p.y < 2.6 and p.x < back + .3
		elif was.x <= 0:
			h.within = absf(p.z) < 3.72 and p.y < 2.5
		var a := Vector3.ZERO
		var c := Vector3.ZERO
		if p.x > 0 and p.x < 3.4 and absf(p.z) < 4.8 and p.y < 3.4:
			var out := signf(p.z)
			if h.within:
				a.x = maxf(0, p.x + .112 - back)
				c.z = out * maxf(0, absf(p.z) + .112 - 3.72)
				if p.x < 1.45:
					c.y = maxf(0, p.y + .112 - 2.5)
			else:
				var beside := 3.832 - absf(p.z)
				var above := 2.612 - p.y
				var behind := back + .112 - p.x
				if beside > 0 and above > 0 and behind > 0:
					if above < beside and above < behind and p.x < 1.45:
						c.y = -above
					elif beside < behind:
						c.z = -out * beside
					else:
						a.x = -behind
		var some := false
		for k in 2:
			var d: Array = h.dents[k]                                          # where, how far, how fast
			var want := (a if k == 0 else c).limit_length(.9)
			if want.length() > .004:
				if dt > 0:
					var v: Vector3 = (want - d[1]) / dt
					if d[1].length() < .05 and v.length() > 4:
						hard = maxf(hard, v.length())
						h.swing = maxf(h.swing, minf(.05, v.length() * .003))
					d[2] = v.limit_length(9)
				d[0] = p
				d[1] = want
			else:                                                              # let go: it swings back and out again a few times
				var left := minf(dt, .1)
				while left > 0:
					var t := minf(left, .01)
					left -= t
					d[2] += (d[1] * -190.0 - d[2] * 5.5) * t
					d[1] += d[2] * t
			some = some or d[1].length() > .003 or d[2].length() > .03
		h.swing *= exp(-dt * 1.7)
		h.clock += dt
		some = some or h.swing > .002
		if some or h.moves:
			var m := nets[0 if g else 1].material_override as ShaderMaterial
			m.set_shader_parameter("at_a", h.dents[0][0])
			m.set_shader_parameter("push_a", h.dents[0][1])
			m.set_shader_parameter("at_b", h.dents[1][0])
			m.set_shader_parameter("push_b", h.dents[1][1])
			m.set_shader_parameter("swing", h.swing * sin(h.clock * 9.0) if some else 0.0)
		h.moves = some
	return hard


## a camera that stands inside a stand would see only the nearest backs: that part is left out
func seen_from(eye: Vector3, on_ := Vector3.ZERO, open := 60.0) -> void:
	if _drops:                                                               # the box stands before the camera, small for a long lens
		var k := clampf(open / 34.0, .55, 1.2)
		_drops.set_shader_parameter("middle", eye + (on_ - eye).normalized() * 13.0 * k)
		_drops.set_shader_parameter("span", Vector3(26, 16, 26) * k)
	for k in 9:
		var on := false
		if k == 8:
			on = eye.y > 6 or (absf(eye.x) < 48 and absf(eye.z) < 37.5) # the stewards have no legs: never from beside them
		else:
			var x := eye.x * (1 if k < 5 else -1) - LX
			var z := eye.z * (-1 if k == 0 or k == 1 or k == 7 else 1) - LZ # metres behind the front walls
			on = (x < -ROUND or z < -ROUND or Vector2(x + ROUND, z + ROUND).length() < ROUND - 0.6) if k % 2 else (x if k % 4 else z) < -0.3
		crowd[k].visible = on
	for o in _near:
		o.visible = eye.z < LZ - 0.3


## behind a close picture the crowd is out of focus: 0 = sharp
func out_of_focus(deep: float) -> void:
	RenderingServer.global_shader_parameter_set("soft", deep * 1.8)
	RenderingServer.global_shader_parameter_set("haze_span", Vector2(Light.span.x * (1 - .84 * deep), Light.span.y - 120 * deep))


func write(score: String, time: String) -> void:
	_screen.show_(score, time)


## for a slower phone: every second seat stays empty
func thin(on := true) -> void:
	for o in crowd:
		o.multimesh.visible_instance_count = int(o.multimesh.instance_count * minf(look.fill, .5 if on else 1.0))


func step(dt: float) -> void:
	clock += dt
	joy = Vector2(maxf(0, joy.x - dt * 0.13), maxf(0, joy.y - dt * 0.13))
	_party = maxf(0, _party - dt)
	RenderingServer.global_shader_parameter_set("now", fmod(clock, 3600.0))
	RenderingServer.global_shader_parameter_set("joy", joy)
	_boards.set_shader_parameter("slide", Vector2(fmod(clock * 0.012, 1.0), 0.25 + 0.25 * _scored if fmod(_party, 0.9) > 0.28 else 0.0))
	_tick += dt
	if _tick < 0.07:
		return
	_tick = 0
	var n := _halo.instance_count
	for i in FLASH:
		var at := Vector3(0, -9, 0)
		var size := 0.0
		if maxf(joy.x, joy.y) > 0.15 and _dice.randf() < 0.5:
			var m: MultiMesh = crowd[_dice.randi() % 8].multimesh
			if m.visible_instance_count > 0:
				at = m.get_instance_transform(_dice.randi() % m.visible_instance_count).origin + Vector3(0, 1.7, 0)
				size = _dice.randf_range(0.7, 1.7)
		_halo.set_instance_transform(n - 1 - i, Transform3D(Basis(), at))
		_halo.set_instance_custom_data(n - 1 - i, Color(size, 0, 0, 0))


static func on(c: Color) -> Color: ## letters that can be read on this colour
	return Color("#10181a") if c.r * 0.3 + c.g * 0.59 + c.b * 0.11 > 0.55 else Color.WHITE


## The words on boards and banners, painted once for the two clubs
class Words:
	extends SubViewport
	var clubs: Array
	var _to: Array

	func ready_for(boards: ShaderMaterial, banners: ShaderMaterial) -> void:
		_to = [boards, banners]
		size = Vector2i(2048, 384)
		disable_3d = true
		transparent_bg = true
		render_target_update_mode = SubViewport.UPDATE_ONCE
		var d := Paint.new()
		d.clubs = clubs
		add_child(d)
		_take()

	func _take() -> void:
		for i in 3:
			await RenderingServer.frame_post_draw
		var im := get_texture().get_image()
		im.convert(Image.FORMAT_RGBA8)
		for e in [[0, 256, 0], [256, 128, 1]]:
			var part := im.get_region(Rect2i(0, e[0], 2048, e[1]))
			part.generate_mipmaps()
			_to[e[2]].set_shader_parameter("pic", ImageTexture.create_from_image(part))
		queue_free()


class Paint:
	extends Node2D
	var clubs: Array
	var font: Font = load("res://ui/Archivo-Bold.ttf")

	func _put(s: String, c: float, y: float, most: float, colour: Color, size := 40) -> void:
		var w := font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
		var k := minf(1.0, most / w)
		draw_set_transform(Vector2(c - w * k / 2, y + size * 0.36), 0, Vector2(k, 1))
		draw_string(font, Vector2.ZERO, s, HORIZONTAL_ALIGNMENT_LEFT, -1, size, colour)
		draw_set_transform(Vector2.ZERO)

	func _draw() -> void:
		var home := [Color(clubs[0].crowd[0]), Color(clubs[0].crowd[1])]
		var away := [Color(clubs[1].crowd[0]), Color(clubs[1].crowd[1])]
		# light boards. Four rows: the usual words, a goal of the home side, a goal of the visitors, the usual words again
		var usual := [["ProofPick Manager", Color("#0b3f2b"), Color("#42f59a")], [clubs[0].name, home[0], Stadium.on(home[0])], [clubs[0].name + "  v  " + clubs[1].name, Color("#101a2e"), Color("#ffce54")], ["ProofPick Manager", Color("#e9f3ee"), Color("#0a3a28")]]
		for y in [0, 192]:
			for i in 4:
				draw_rect(Rect2(i * 512, y, 512, 64), usual[i][1])
				_put(usual[i][0], (i + 0.5) * 512, y + 32, 472, usual[i][2])
		for side in 2:
			var c: Array = [home, away][side]
			for i in 8:
				draw_rect(Rect2(i * 256, 64 + side * 64, 256, 64), c[i % 2])
				_put("GOAL!", (i + 0.5) * 256, 96 + side * 64, 200, Stadium.on(c[i % 2]))
		for y in range(0, 256, 4):
			draw_rect(Rect2(0, y, 2048, 1), Color(0, 0, 0, 0.16))
		# banners of the supporters
		for half in 2:
			var c: Array = [home, away][half]
			var y := 256 + half * 64
			var say: String = clubs[half].name.to_upper()
			var short: String = clubs[half].short
			var l := [[0, 300, 0, say], [312, 150, 1, ""], [474, 210, 1, short], [696, 330, 0, say], [1042, 130, 0, ""], [1184, 300, 1, say], [1500, 190, 0, short], [1702, 330, 0, say]]
			for i in l.size():
				var e: Array = l[i]
				draw_rect(Rect2(e[0], y + 5 + i % 3, e[1], 52), c[e[2]])
				if e[3] != "":
					_put(e[3], e[0] + e[1] / 2.0, y + 32 + i % 3, e[1] - 24, Stadium.on(c[e[2]]), 38)
				else:
					for q in 5:
						draw_rect(Rect2(e[0] + q * e[1] / 5.0, y + 5 + i % 3, e[1] / 5.0, 52), c[q % 2])


## What the big screens say
class Screen:
	extends SubViewport
	var clubs: Array
	var _p: Board
	var _last := ""

	func _ready() -> void:
		size = Vector2i(512, 256)
		disable_3d = true
		render_target_update_mode = SubViewport.UPDATE_DISABLED
		_p = Board.new()
		_p.clubs = clubs
		add_child(_p)
		show_("0 - 0", "0'")

	func show_(score: String, time: String) -> void:
		if score + time == _last:
			return
		_last = score + time
		_p.score = score
		_p.time = time
		_p.queue_redraw()
		render_target_update_mode = SubViewport.UPDATE_ONCE


class Board:
	extends Node2D
	var clubs: Array
	var score := ""
	var time := ""
	var font: Font = load("res://ui/Archivo-Bold.ttf")

	func _put(s: String, y: float, size: int, c: Color) -> void:
		draw_string(font, Vector2(30, y + size * 0.36), s, HORIZONTAL_ALIGNMENT_CENTER, 452, size, c)

	func _draw() -> void:
		draw_rect(Rect2(0, 0, 512, 256), Color("#0c2038"))
		draw_rect(Rect2(0, 0, 14, 256), Color(clubs[0].crowd[0]))
		draw_rect(Rect2(498, 0, 14, 256), Color(clubs[1].crowd[0]))
		_put(clubs[0].short + "   v   " + clubs[1].short, 48, 40, Color.WHITE)
		_put(score, 142, 92, Color.WHITE)
		_put(time, 220, 40, Color("#42f59a"))
