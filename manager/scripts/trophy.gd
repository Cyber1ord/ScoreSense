class_name Trophy extends TextureRect
## A cup of my own drawing, turned on a lathe: for the league, for the cup, for Europe. With ribbons in the colours of who has won it.
const SHAPES := {
	# radius, height: a slender cup with a lid
	"league": [[.118, .085], [.116, .098], [.070, .118], [.036, .148], [.028, .190], [.046, .212], [.050, .226], [.032, .244], [.040, .262], [.092, .300], [.126, .360], [.140, .440], [.146, .520], [.158, .536], [.158, .548], [.146, .556], [.120, .590], [.066, .622], [.026, .640], [.020, .656], [.036, .676], [.036, .694], [.018, .712], [.0, .722]],
	# a wide bowl, open at the top
	"cup": [[.108, .085], [.104, .098], [.060, .112], [.034, .140], [.030, .176], [.052, .196], [.034, .216], [.060, .236], [.122, .276], [.164, .340], [.180, .410], [.184, .462], [.194, .472], [.194, .482], [.182, .484], [.172, .462], [.160, .380], [.110, .290], [.0, .262]],
	# a twisted vase that carries a ball
	"europe": [[.120, .085], [.112, .104], [.080, .128], [.062, .170], [.060, .230], [.070, .310], [.092, .400], [.118, .480], [.132, .535], [.120, .556], [.096, .566], [.0, .570]]}
const TURNS := 56
var port := SubViewport.new()
var cam := Camera3D.new()
var stand := Node3D.new()
var t := 0.0
var still := false                                                           # one picture is enough
var _kind := ""


func _init() -> void:
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	stretch_mode = TextureRect.STRETCH_SCALE
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	port.transparent_bg = true
	port.own_world_3d = true
	port.msaa_3d = Viewport.MSAA_4X
	port.render_target_update_mode = SubViewport.UPDATE_WHEN_PARENT_VISIBLE
	port.add_child(cam)
	port.add_child(stand)
	cam.near = .1
	cam.far = 10
	add_child(port)


## kind: league, cup, europe. silver: the second one of its kind. ribbon: the colours of the winners, or nothing
func of(kind: String, silver := false, ribbon := []) -> Trophy:
	_kind = kind
	for k in stand.get_children():
		k.queue_free()
	var metal := _metal(silver)
	stand.add_child(_mesh(_lathe(SHAPES[kind], kind == "europe"), metal))
	if kind == "europe":
		var s := SphereMesh.new()
		s.radius = .098
		s.height = .196
		s.radial_segments = 40
		s.rings = 20
		var b := _mesh(s, _metal(not silver))
		b.position.y = .655
		stand.add_child(b)
		for k in 3:                                                          # three rings around the ball
			var r := TorusMesh.new()
			r.inner_radius = .0955
			r.outer_radius = .1015
			r.rings = 40
			r.ring_segments = 6
			var q := _mesh(r, metal)
			q.position.y = .655
			q.rotation = Vector3(PI / 2 if k else 0.0, 0, PI / 3 if k == 2 else 0.0) + Vector3(.35, 0, .2)
			stand.add_child(q)
	else:
		var way := [Vector2(.128, .345), Vector2(.182, .330), Vector2(.224, .385), Vector2(.226, .470), Vector2(.186, .512), Vector2(.146, .505)] if kind == "league" else [Vector2(.150, .312), Vector2(.226, .286), Vector2(.284, .340), Vector2(.286, .420), Vector2(.242, .462), Vector2(.186, .456)]
		for s: float in [-1.0, 1.0]:
			stand.add_child(_mesh(_pipe(way, .0125 if kind == "league" else .0145, s), metal))
			if not ribbon.is_empty():
				stand.add_child(_ribbon(way[2], s, Color(ribbon[0]), Color(ribbon[1])))
	var foot := CylinderMesh.new()
	foot.top_radius = .128
	foot.bottom_radius = .140
	foot.height = .085
	foot.radial_segments = 48
	var wood := StandardMaterial3D.new()
	wood.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	wood.albedo_color = Color("#14181f")
	var f := _mesh(foot, wood)
	f.position.y = .0425
	stand.add_child(f)
	var belt := CylinderMesh.new()                                           # the band with the names of the winners
	belt.top_radius = .1345
	belt.bottom_radius = .1375
	belt.height = .030
	belt.radial_segments = 48
	var g := _mesh(belt, _metal(silver, .55))
	g.position.y = .042
	stand.add_child(g)
	return self


func at(x: float, y: float, w: float, h: float) -> Trophy:
	position = Vector2(x, y)
	size = Vector2(w, h)
	return self


func _metal(silver: bool, dull := 0.0) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/gold.gdshader")
	if silver:
		m.set_shader_parameter("tint", Color(.93, .95, .99))
		m.set_shader_parameter("deep", Color(.38, .42, .50))
	m.set_shader_parameter("dull", dull)
	return m


func _mesh(m: Mesh, look: Material) -> MeshInstance3D:
	var i := MeshInstance3D.new()
	i.mesh = m
	i.material_override = look
	return i


## the profile goes once around. fluted: with five soft edges that wind upwards
func _lathe(shape: Array, fluted: bool) -> ArrayMesh:
	var line := PackedVector2Array()
	for i in shape.size() - 1:
		var a := Vector2(shape[maxi(0, i - 1)][0], shape[maxi(0, i - 1)][1])
		var b := Vector2(shape[i][0], shape[i][1])
		var c := Vector2(shape[i + 1][0], shape[i + 1][1])
		var d := Vector2(shape[mini(shape.size() - 1, i + 2)][0], shape[mini(shape.size() - 1, i + 2)][1])
		for k in 5:
			line.append(b.cubic_interpolate(c, a, d, k / 5.0))
	line.append(Vector2(shape[-1][0], shape[-1][1]))
	var s := SurfaceTool.new()
	s.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in line.size():
		for k in TURNS + 1:
			var g := TAU * k / TURNS
			var r := maxf(0, line[i].x)
			if fluted:
				r *= 1.0 + .13 * cos(5 * g + line[i].y * 9.0) * smoothstep(.10, .20, line[i].y) * smoothstep(.57, .50, line[i].y)
			s.add_vertex(Vector3(cos(g) * r, line[i].y, sin(g) * r))
	for i in line.size() - 1:
		for k in TURNS:
			var a := i * (TURNS + 1) + k
			var b := a + TURNS + 1
			for v: int in [a, b, a + 1, a + 1, b, b + 1]:
				s.add_index(v)
	s.generate_normals()
	return s.commit()


## a handle: a round bar along a bent way
func _pipe(way: Array, r: float, side: float) -> ArrayMesh:
	var line := PackedVector2Array()
	for i in way.size() - 1:
		for k in 7:
			line.append((way[i] as Vector2).cubic_interpolate(way[i + 1], way[maxi(0, i - 1)], way[mini(way.size() - 1, i + 2)], k / 7.0))
	line.append(way[-1])
	var s := SurfaceTool.new()
	s.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in line.size():
		var d := (line[mini(line.size() - 1, i + 1)] - line[maxi(0, i - 1)]).normalized()
		var n := Vector2(-d.y, d.x)
		for k in 13:
			var g := TAU * k / 12.0
			var o := n * cos(g) * r
			s.add_vertex(Vector3((line[i].x + o.x) * side, line[i].y + o.y, sin(g) * r))
	for i in line.size() - 1:
		for k in 12:
			var a := i * 13 + k
			var b := a + 13
			for v: int in [a, b, a + 1, a + 1, b, b + 1]:
				s.add_index(v)
	s.generate_normals()
	return s.commit()


## two bands of cloth that hang from a handle
func _ribbon(from: Vector2, side: float, a: Color, b: Color) -> Node3D:
	var n := Node3D.new()
	for k in 2:
		var s := SurfaceTool.new()
		s.begin(Mesh.PRIMITIVE_TRIANGLES)
		var long := .30 + .05 * k
		for i in 15:
			var u := i / 14.0
			var x := (from.x + .004 + .020 * sin(u * 4.2 + k * 1.3) * u + .016 * k) * side
			var z := .020 + .026 * k * u + .020 * sin(u * 5.0 + k * 2.1 + side)
			var wide := .017
			for j in 2:
				s.set_color((a if k == 0 else b) * Color(1, 1, 1) * (.74 + .34 * sin(u * 6.0 + k * 2.0 + j)))
				s.add_vertex(Vector3(x + (j * 2 - 1) * wide * .55, from.y - u * long, z + (j * 2 - 1) * wide * .85))
		for i in 14:
			for v: int in [i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2]:
				s.add_index(v)
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.vertex_color_use_as_albedo = true
		m.vertex_color_is_srgb = true
		n.add_child(_mesh(s.commit(), m))
	return n


func _process(dt: float) -> void:
	if not is_visible_in_tree() or _kind == "":
		return
	var s := get_viewport().get_screen_transform().get_scale().x * get_viewport().get_final_transform().get_scale().x if get_viewport() else 1.0
	var want := Vector2i((size * clampf(s, 1, 3.2)).ceil())
	if port.size != want:
		port.size = want
	if texture == null:
		texture = port.get_texture()
	if not still:
		t += dt
	stand.rotation.y = sin(t * .55) * .55 - .25
	var high := .54 if _kind == "cup" else .76
	var seen := maxf(high * 1.10, {"cup": .66, "league": .56}.get(_kind, .36) * size.y / maxf(1, size.x))
	cam.fov = rad_to_deg(2 * atan(seen * .5 / 2.4))
	cam.look_at_from_position(Vector3(0, high * .5 + .22, 2.4), Vector3(0, high * .49, 0))
