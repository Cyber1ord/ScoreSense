class_name TableTop extends TextureRect
## The eleven as men on a pitch that lies like a table. They breathe and look around; one of them can be taken with the finger.
const L := 18.0                                                              # so many metres between the goals, and between the touchlines
const B := 12.8
var port := SubViewport.new()
var cam := Camera3D.new()
var crew := Crew.new()
var men: Array[Footballer] = []                                              # as they stand; null = nobody
var places := PackedVector2Array()                                           # where, in percent of the pitch
var alive := true                                                            # false: one picture is enough
var eye := Vector3(0, 21.6, 20.6)
var aim := Vector3(0, .3, .25)
var fov := 25.6
var shape := Vector2(1600, 1000)                                             # the shape the camera was set up for
var held := -1                                                               # this one hangs on the finger
var held_at := Vector3.ZERO
var marked := -1
var _ring: MeshInstance3D
var _shades: Array[MeshInstance3D] = []
var _suits := []
var _turns: Array[Quaternion] = []
var _t := 0.0
var _wait := 0.0
var _new := true
static var _ground: StandardMaterial3D
static var _shade: StandardMaterial3D


func _init() -> void:
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	stretch_mode = TextureRect.STRETCH_SCALE
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	port.transparent_bg = true
	port.own_world_3d = true
	port.msaa_3d = Viewport.MSAA_4X
	port.render_target_update_mode = SubViewport.UPDATE_DISABLED
	cam.cull_mask = 1
	port.add_child(cam)
	port.add_child(crew)
	add_child(port)
	if _ground == null:
		_ground = _matt(load("res://ui/pitch.webp"), 0)
		var g := GradientTexture2D.new()
		g.fill = GradientTexture2D.FILL_RADIAL
		g.fill_from = Vector2(.5, .5)
		g.fill_to = Vector2(1, .5)
		g.gradient = Gradient.new()
		g.gradient.offsets = PackedFloat32Array([0, .35, .7, 1])
		g.gradient.colors = PackedColorArray([Color(0, .05, 0, .60), Color(0, .05, 0, .34), Color(0, .05, 0, .09), Color(0, .05, 0, 0)])
		_shade = _matt(g, 1)
	port.add_child(_flat(_ground, L * 1.08, B * 1.12, 0))


static func _matt(t: Texture2D, order: int) -> StandardMaterial3D:
	var s := StandardMaterial3D.new()
	s.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	s.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	s.albedo_texture = t
	s.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	s.render_priority = order
	return s


func _flat(m: Material, w: float, h: float, y: float) -> MeshInstance3D:
	var o := MeshInstance3D.new()
	var p := PlaneMesh.new()
	p.size = Vector2(w, h)
	o.mesh = p
	o.material_override = m
	o.position.y = y
	return o


func at(x: float, y: float, w: float, h: float) -> TableTop:
	position = Vector2(x, y)
	size = Vector2(w, h)
	return self


## who stands where. kits: the shirt and the keeper's one
func show_men(who: Array, where: PackedVector2Array, kits: Array, w: World) -> void:
	var others := kits != _suits
	if others:
		_suits = kits.duplicate(true)
		crew.dress(kits.map(Looks.kit))
	for i in who.size():
		var p: Footballer = who[i]
		if i < men.size() and men[i] == p and not others:
			continue
		var l := {"head": 6, "number": -1}
		if p:
			l = Looks.of(p, w).duplicate()
			l["number"] = p.num
		var suit := 1 if p and p.pos == 0 else 0
		if i < crew.men.size():
			crew.change(i, l, suit)
		else:
			crew.add(l, suit)
			var s := _flat(_shade, 1.5, .9, .01)
			_shades.append(s)
			port.add_child(s)
	men.assign(who)
	places = where
	_new = true
	_wait = 1


## a place in percent of the pitch, in metres
static func ground(v: Vector2) -> Vector3:
	return Vector3((v.x * .01 - .5) * L, 0, (v.y * .01 - .5) * B)


## where a point of the pitch is on the page. up = metres above the grass
func spot(v: Vector2, up := 0.0) -> Vector2:
	_aim()
	return cam.unproject_position(ground(v) + Vector3.UP * up) * size / Vector2(port.size) + position


## the point of the pitch under a finger
func under(p: Vector2) -> Vector3:
	_aim()
	var q := (p - position) * Vector2(port.size) / size
	var o := cam.project_ray_origin(q)
	var d := cam.project_ray_normal(q)
	return o + d * (-o.y / minf(d.y, -.01))


func _aim() -> void:
	if port.size.x < 100 or absf(float(port.size.x) / port.size.y - size.x / size.y) > .02:
		_measure()
	# the pitch keeps its width when the box is a little lower or higher
	cam.fov = rad_to_deg(2 * atan(tan(deg_to_rad(fov) * .5) * (shape.x / shape.y) / (size.x / size.y)))
	if cam.is_inside_tree():
		cam.look_at_from_position(eye, aim)


func _measure() -> void:
	if size.x < 4 or size.y < 4:
		return
	var s := get_viewport().get_screen_transform().get_scale().x * get_viewport().get_final_transform().get_scale().x if is_inside_tree() and get_viewport() else 1.0
	var want := Vector2i((size * clampf(s, 1, 3)).ceil())
	if port.size != want:
		port.size = want
		_new = true


func _process(dt: float) -> void:
	if not is_visible_in_tree() or men.is_empty():
		return
	_t += dt
	_wait += dt
	if not alive and not _new or _wait < .0325:                              # thirty pictures a second are enough
		return
	var step := _wait
	_wait = 0
	_measure()
	_aim()
	if texture == null:
		texture = port.get_texture()
	for i in men.size():
		var p := men[i]
		var m := crew.men[i]
		m.visible = p != null
		_shades[i].visible = p != null
		if p == null:
			continue
		m.px = 420
		var own := float(absi(hash(p.id)) % 200) * .1
		m.position = held_at if i == held else m.position.lerp(ground(places[i]), 1.0 if _new else 1 - exp(-step * 9))
		m.yaw = .42 + (float(absi(hash(p.id)) % 20) - 10) * .025
		m.feel("happy", .2)
		m.feel("shut", 1.0 if fmod(_t * .25 + own, 1.0) > .968 else .04)
		var clip: String = ["stand", "wait", "stand", "look", "stand", "breathe", "wait", "stretch" if alive else "stand"][absi(hash(p.id + 3)) % 8]
		var h := People.idle(_turns, clip, _t + own)
		if i == held:                                                        # he hangs a hand's breadth above the grass
			m.position.y = .35
		crew.pose(m, h, _turns, step, false)
		_shades[i].position = Vector3(m.position.x - .22, .01, m.position.z - .06)
	crew.send()
	crew.sort_men()
	if marked >= 0 and _ring == null:
		var g := TorusMesh.new()
		g.inner_radius = .62
		g.outer_radius = .74
		var s := StandardMaterial3D.new()
		s.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		s.albedo_color = Look.CHALK
		_ring = MeshInstance3D.new()
		_ring.mesh = g
		_ring.material_override = s
		_ring.scale.y = .05
		port.add_child(_ring)
	if _ring:
		_ring.visible = marked >= 0
		if marked >= 0:
			_ring.position = Vector3(crew.men[marked].position.x, .02, crew.men[marked].position.z)
	_new = false
	port.render_target_update_mode = SubViewport.UPDATE_ONCE
