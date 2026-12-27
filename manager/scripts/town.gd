class_name Town extends TextureRect
## The town of the club, built by my own hand out of walls and roofs: the ground, and around it the houses, which grow with every level.
signal chosen(what: String)
const PLACES := {"stadium": Vector3(-62, 0, -34), "training": Vector3(112, 0, -62), "medical": Vector3(-116, 0, 98), "school": Vector3(8, 0, 104), "scouts": Vector3(124, 0, 72)}
const TOPS := {"stadium": 44.0, "training": 24.0, "medical": 28.0, "school": 26.0, "scouts": 40.0}
const HOME := Vector3(12, 0, 12)
enum {PLAIN, WINDOWS, GLASS, PITCH, GRASS, SEATS, ROAD, BAYS, SHEETS, LEAVES, LAMP}
const STONE := Color("#d9d6cf")
const PALE := Color("#eceef0")
const TAR := Color("#4a4e55")
const PAVE := Color("#a7a49b")
const TURF := Color("#4d8f3c")
const LAWN := Color("#5b8a45")
var port := SubViewport.new()
var cam := Camera3D.new()
var sun := DirectionalLight3D.new()
var ground := Node3D.new()
var houses := {}                                                             # what: its node
var look := ShaderMaterial.new()
var colours := [Color.RED, Color.WHITE]
var turn := .42                                                              # where the eye stands
var near := 0.0                                                              # 0 the whole town, 1 before one house
var chosen_ := ""
var _at := HOME
var _wide := 0.0
var _down := Vector2.ZERO
var _moved := 0.0
var _held := false
var _s: SurfaceTool
var _cars: MultiMesh
var _crane: Node3D
var _t := 0.0
var _dice := RandomNumberGenerator.new()


func _init() -> void:
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	stretch_mode = TextureRect.STRETCH_SCALE
	mouse_filter = Control.MOUSE_FILTER_STOP
	port.own_world_3d = true
	port.msaa_3d = Viewport.MSAA_2X
	port.render_target_update_mode = SubViewport.UPDATE_WHEN_PARENT_VISIBLE
	look.shader = load("res://shaders/town.gdshader")
	var air := Environment.new()
	air.background_mode = Environment.BG_COLOR
	air.background_color = Color("#a9c6dc")
	air.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	air.ambient_light_color = Color("#b4c8e2")
	air.ambient_light_energy = .75
	air.fog_enabled = true
	air.fog_light_color = Color("#a9c6dc")
	air.fog_density = .00055
	air.fog_sky_affect = 0.0
	var world := WorldEnvironment.new()
	world.environment = air
	port.add_child(world)
	sun.rotation = Vector3(-.78, .95, 0)
	sun.light_color = Color("#ffedcf")
	sun.light_energy = 1.5
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	sun.directional_shadow_max_distance = 620
	sun.shadow_opacity = .82
	sun.shadow_blur = 1.2
	port.add_child(sun)
	cam.near = 10
	cam.far = 1500
	cam.fov = 27
	port.add_child(cam)
	port.add_child(ground)
	add_child(port)


## evening after seven and before seven, by the clock of the phone
func light(hour: int) -> void:
	var e := 1.0 if hour >= 19 or hour < 6 else .0
	look.set_shader_parameter("evening", e)
	sun.light_color = Color("#ffedcf").lerp(Color("#8fa4dc"), e)
	sun.light_energy = lerpf(1.5, .75, e)
	var air: Environment = (port.get_child(0) as WorldEnvironment).environment
	air.background_color = Color("#a9c6dc").lerp(Color("#27324f"), e)
	air.fog_light_color = air.background_color
	air.ambient_light_color = Color("#b4c8e2").lerp(Color("#8794c4"), e)


## the whole town of this career
func of(c: Career) -> void:
	var a := Arena.of(c.club)
	colours = [a.seats, a.seats2]
	look.set_shader_parameter("seat1", Vector3(colours[0].r, colours[0].g, colours[0].b))
	look.set_shader_parameter("seat2", Vector3(colours[1].r, colours[1].g, colours[1].b))
	for k in ground.get_children():
		ground.remove_child(k)
		k.queue_free()
	houses.clear()
	_crane = null
	_land(c)
	for what: String in PLACES:
		_dice.seed = hash(what)
		_s = SurfaceTool.new()
		_s.begin(Mesh.PRIMITIVE_TRIANGLES)
		match what:
			"stadium": _stadium(c.club.seats, a)
			"training": _training(c.house.training)
			"medical": _medical(c.house.medical)
			"school": _school(c.house.school)
			"scouts": _scouts(c.house.scouts)
		var m := _done()
		m.position = PLACES[what]
		houses[what] = m
		if not c.building(what).is_empty():
			_works(m, what)


func _done() -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = _s.commit()
	m.material_override = look
	ground.add_child(m)
	return m


# ---------------------------------------------------------------- bricks
func _quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color, kind := PLAIN, uv := Vector2.ZERO, from := Vector2.ZERO, extra := 0.0) -> void:
	var n := (b - a).cross(c - a).normalized()
	if uv == Vector2.ZERO:
		uv = Vector2(a.distance_to(b), a.distance_to(d))
	var t := [from, from + Vector2(uv.x, 0), from + uv, from + Vector2(0, uv.y)]
	var p := [a, b, c, d]
	for i: int in [0, 1, 2, 0, 2, 3]:
		_s.set_color(col)
		_s.set_normal(n)
		_s.set_uv(t[i])
		_s.set_uv2(Vector2(kind, extra))
		_s.add_vertex(p[i])


## a house: middle of its floor, its size, turned by so much
func _box(at: Vector3, big: Vector3, col: Color, kind := PLAIN, roof := Color(-1, 0, 0), turned := 0.0, top := PLAIN) -> void:
	var b := Basis(Vector3.UP, turned)
	var p := func(x: float, y: float, z: float) -> Vector3: return at + b * Vector3(x * big.x * .5, y * big.y, z * big.z * .5)
	for q: Array in [[-1, 1, 1, 1], [1, 1, 1, -1], [1, -1, -1, -1], [-1, -1, -1, 1]]:
		_quad(p.call(q[0], 0, q[1]), p.call(q[2], 0, q[3]), p.call(q[2], 1, q[3]), p.call(q[0], 1, q[1]), col, kind)
	_quad(p.call(-1, 1, 1), p.call(1, 1, 1), p.call(1, 1, -1), p.call(-1, 1, -1), col if roof.r < 0 else roof, top)


## a flat roof with an edge around it and a few things on it
func _block(at: Vector3, big: Vector3, col: Color, kind: int, edge: Color, turned := 0.0) -> void:
	_box(at, big, col, kind, Color("#8d9196"), turned)
	var b := Basis(Vector3.UP, turned)
	for s: float in [-1.0, 1.0]:
		_box(at + b * Vector3(0, big.y, s * (big.z * .5 - .4)), Vector3(big.x + .5, 1.1, .9), edge, PLAIN, edge, turned)
		_box(at + b * Vector3(s * (big.x * .5 - .4), big.y, 0), Vector3(.9, 1.1, big.z + .5), edge, PLAIN, edge, turned)
	for k in int(big.x * big.z / 170.0):
		_box(at + b * Vector3(_dice.randf_range(-.34, .34) * big.x, big.y, _dice.randf_range(-.3, .3) * big.z), Vector3(3.2, 1.7, 2.4), Color("#b9bdc1"), PLAIN, Color(-1, 0, 0), turned)


func _gable(at: Vector3, big: Vector3, high: float, wall: Color, roof: Color, turned := 0.0, kind := WINDOWS) -> void:
	_box(at, big, wall, kind, roof, turned)
	var b := Basis(Vector3.UP, turned)
	var x := big.x * .5 + .7
	var z := big.z * .5 + .8
	var p := func(q: Vector3) -> Vector3: return at + b * (q + Vector3(0, big.y, 0))
	_quad(p.call(Vector3(-x, -.3, z)), p.call(Vector3(x, -.3, z)), p.call(Vector3(x, high, 0)), p.call(Vector3(-x, high, 0)), roof, SHEETS)
	_quad(p.call(Vector3(x, -.3, -z)), p.call(Vector3(-x, -.3, -z)), p.call(Vector3(-x, high, 0)), p.call(Vector3(x, high, 0)), roof, SHEETS)
	for s: float in [-1.0, 1.0]:
		var e := s * big.x * .5
		_quad(p.call(Vector3(e, 0, s * big.z * .5)), p.call(Vector3(e, 0, -s * big.z * .5)), p.call(Vector3(e, high - .3, 0)), p.call(Vector3(e, high - .3, 0)), wall)


## a hall with a round roof
func _hall(at: Vector3, big: Vector3, wall: Color, roof: Color, turned := 0.0) -> void:
	_box(at, big, wall, GLASS, roof, turned)
	var b := Basis(Vector3.UP, turned)
	var last := Vector3(0, 0, big.z * .5 + .6)
	for k in range(1, 11):
		var g := PI * k / 10.0
		var next := Vector3(0, sin(g) * big.z * .20, cos(g) * (big.z * .5 + .6))
		var x := Vector3(big.x * .5 + .6, 0, 0)
		var up := Vector3(0, big.y, 0)
		_quad(at + b * (last - x + up), at + b * (last + x + up), at + b * (next + x + up), at + b * (next - x + up), roof, SHEETS)
		for s: float in [-1.0, 1.0]:
			_quad(at + b * (last + x * s + up), at + b * (next + x * s + up), at + b * (x * s + up), at + b * (x * s + up), wall)
		last = next


func _tube(at: Vector3, r0: float, r1: float, high: float, col: Color, kind := PLAIN, n := 14, cap := true) -> void:
	for k in n:
		var a := TAU * k / n
		var b := TAU * (k + 1) / n
		var p := Vector3(sin(a), 0, cos(a))
		var q := Vector3(sin(b), 0, cos(b))
		_quad(at + p * r0, at + q * r0, at + q * r1 + Vector3(0, high, 0), at + p * r1 + Vector3(0, high, 0), col, kind, Vector2(TAU * r0 / n, high), Vector2(TAU * r0 / n * k, 0))
		if cap and r1 > .05:
			_quad(at + p * r1 + Vector3(0, high, 0), at + q * r1 + Vector3(0, high, 0), at + Vector3(0, high, 0), at + Vector3(0, high, 0), col.lightened(.08))


## flat on the ground
func _floor(at: Vector3, wide_: float, deep: float, col: Color, kind := PLAIN, turned := 0.0, uv := Vector2.ZERO, extra := 0.0) -> void:
	var b := Basis(Vector3.UP, turned)
	var x := wide_ * .5
	var z := deep * .5
	_quad(at + b * Vector3(-x, 0, z), at + b * Vector3(x, 0, z), at + b * Vector3(x, 0, -z), at + b * Vector3(-x, 0, -z), col, kind, uv, Vector2.ZERO, extra)


func _pitch(at: Vector3, long: float, deep: float, turned := 0.0, col := TURF, stripes := 7.0) -> void:
	_floor(at + Vector3(0, .02, 0), long + 7, deep + 7, col.darkened(.12), GRASS, turned)
	_floor(at + Vector3(0, .10, 0), long, deep, col, PITCH, turned, Vector2.ONE, stripes)
	var b := Basis(Vector3.UP, turned)
	var w := .55
	var line := func(x: float, z: float, a: float, c: float) -> void: _floor(at + b * Vector3(x, .22, z), a, c, Color("#eef4ea"), PLAIN, turned)
	for s: float in [-1.0, 1.0]:
		line.call(0, s * deep * .5, long, w)
		line.call(s * long * .5, 0, w, deep)
		line.call(s * long * .345, 0, w, deep * .59)
		line.call(s * long * .4225, deep * .295, long * .155, w)
		line.call(s * long * .4225, -deep * .295, long * .155, w)
		_box(at + b * Vector3(s * (long * .5 + .8), 0, 0), Vector3(1.6, 2.4, 7.3), Color(.93, .94, .95), PLAIN, Color(-1, 0, 0), turned)
	line.call(0, 0, w, deep)
	var r := deep * .135
	for k in 24:
		var p := TAU * k / 24
		var q := TAU * (k + 1) / 24
		_quad(at + b * Vector3(sin(p) * r, .22, cos(p) * r), at + b * Vector3(sin(q) * r, .22, cos(q) * r), at + b * Vector3(sin(q) * (r - w), .22, cos(q) * (r - w)), at + b * Vector3(sin(p) * (r - w), .22, cos(p) * (r - w)), Color("#eef4ea"))


func _lamp(at: Vector3, high: float, to: Vector3) -> void:
	_tube(at, .55, .35, high, Color("#c3c9cf"), PLAIN, 6)
	var a := atan2(to.x - at.x, to.z - at.z)
	_box(at + Vector3(0, high - 1, 0), Vector3(high * .22, high * .13, 1.0), Color("#fff7de"), LAMP, Color("#9aa1a8"), a)


func _fence(at: Vector3, wide_: float, deep: float, col := Color("#6f7a80")) -> void:
	for s: float in [-1.0, 1.0]:
		_box(at + Vector3(0, 0, s * deep * .5), Vector3(wide_, 1.5, .3), col)
		_box(at + Vector3(s * wide_ * .5, 0, 0), Vector3(.3, 1.5, deep), col)


func _flag(at: Vector3, k: int) -> void:
	_tube(at, .28, .2, 15, Color("#dfe3e6"), PLAIN, 5)
	_quad(at + Vector3(0, 9.6, 0), at + Vector3(0, 9.6, 5.6), at + Vector3(0, 14.6, 5.6), at + Vector3(0, 14.6, 0), colours[k % 2])


# ---------------------------------------------------------------- the ground
## a rounded square around the pitch, so far away from the lines
func _around(off: float) -> PackedVector2Array:
	var out := PackedVector2Array()
	var a := 54.0
	var b := 36.0
	var r := 7.0 + off
	for q: Array in [[1, 1, 0], [-1, 1, 1], [-1, -1, 2], [1, -1, 3]]:
		var mid := Vector2(q[0] * (a - 5), q[1] * (b - 5))
		for k in 9:
			var g: float = PI * .5 * (q[2] + k / 8.0)
			out.append(mid + Vector2(cos(g), sin(g)) * r)
		var g2: float = PI * .5 * (q[2] + 1)                                  # and pieces along the straight side
		var from := mid + Vector2(cos(g2), sin(g2)) * r
		var to := from + (Vector2(-2 * (a - 5), 0) if q[2] == 0 else Vector2(0, -2 * (b - 5)) if q[2] == 1 else Vector2(2 * (a - 5), 0) if q[2] == 2 else Vector2(0, 2 * (b - 5)))
		for k in range(1, 6):
			out.append(from.lerp(to, k / 6.0))
	return out


## one step of a stand all around: from here to there. open: the corners stay empty
func _tier(o0: float, h0: float, o1: float, h1: float, kind: int, col: Color, open: bool, rows := 0.0, only := -1) -> void:
	var a := _around(o0)
	var b := _around(o1)
	var n := a.size()
	var x := 0.0
	for k in n:
		var l := (k + 1) % n
		var d := b[k].distance_to(b[l])
		var corner := k % 14 < 8
		@warning_ignore("integer_division")
		if not (open and corner) and (only < 0 or k / 14 == only):
			_quad(Vector3(a[l].x, h0, a[l].y), Vector3(a[k].x, h0, a[k].y), Vector3(b[k].x, h1, b[k].y), Vector3(b[l].x, h1, b[l].y), col, kind, Vector2(d, rows if rows > 0 else absf(h1 - h0) + absf(o1 - o0) * .2), Vector2(x, 0), .13)
			if open and k % 14 in [8, 13]:                                   # the side wall of a stand
				var at := k if k % 14 == 8 else l
				_quad(Vector3(a[at].x, 0, a[at].y), Vector3(b[at].x, 0, b[at].y), Vector3(b[at].x, h1, b[at].y), Vector3(a[at].x, h0, a[at].y), STONE)
		x += d


func _stadium(seats: int, a: Dictionary) -> void:
	var c0: Color = colours[0]
	var c1: Color = colours[1]
	var much := sqrt(clampf(seats, 2500, 90000) / 60000.0)
	var deep := 7.0 + 27.0 * much                                             # how far the stands reach outwards
	var high := 3.0 + 24.0 * much * much
	var open: bool = seats < 26000
	var way: Color = Color("#8f9296")
	_floor(Vector3(0, .05, 0), 2 * (54 + deep) + 44, 2 * (36 + deep) + 40, PAVE, PLAIN)
	_floor(Vector3(0, .12, 0), 126, 88, TURF.darkened(.2), GRASS)
	_pitch(Vector3(0, .1, 0), 105, 68, 0.0, Color("#5a9f42"), 9.0)
	var two := seats >= 24000
	var o := 5.0
	if two:
		var mid := o + deep * .50
		_tier(o, 1.3, mid, high * .38, SEATS, c0, open, deep * .7)
		_tier(mid, high * .38, mid, high * .52, GLASS, c1, open)              # the glass of the boxes
		_tier(mid - 2, high * .52, o + deep, high, SEATS, c0, open, deep * .7)
		_tier(mid - 2, high * .50, mid - 2, high * .56, PLAIN, c1, open)
	else:
		_tier(o, 1.3, o + deep, high, SEATS, c0, open, deep * .9)
	_tier(o, 0, o, 1.3, PLAIN, c1, open)
	# the wall outside: stone below, a belt in the colours, glass
	var out := o + deep
	_tier(out + 2.2, 0, out + 2.2, high * .30, WINDOWS, STONE, open)
	_tier(out + 2.2, high * .30, out + 1.4, high * .42, PLAIN, c0, open)
	_tier(out + 1.4, high * .42, out + 1.0, high * 1.04, GLASS if seats >= 30000 else SHEETS, PALE, open)
	_tier(out, high, out + 1.0, high * 1.04, PLAIN, way, open)
	if seats >= 9000:                                                         # a roof
		var roof: Color = a.roof
		var over := deep * (.42 + .40 * much)
		var up := high * 1.04 + 2.2 + 2.4 * much
		var all := seats >= 20000
		for k in ([-1] if all else [0, 2]):
			_tier(out + 3.0, up, out - over, up + 2.6, SHEETS, roof, open, 0.0, k)
			_tier(out + 3.0, up - 1.2, out - over, up + 1.2, PLAIN, roof.darkened(.35), open, 0.0, k)
			_tier(out - over, up + 1.2, out - over, up + 2.8, PLAIN, c0, open, 0.0, k)
			_tier(out + 3.0, up - 1.2, out + 3.0, up + .2, PLAIN, c0, open, 0.0, k)
		var posts := _around(out + 1.6)
		for k in posts.size():
			@warning_ignore("integer_division")
			if k % 2 == 0 and not (open and k % 14 < 8) and (all or k / 14 in [0, 2]):
				_tube(Vector3(posts[k].x, 0, posts[k].y), .8, .6, up, Color("#e3e6e8"), PLAIN, 5, false)
		if seats >= 42000:                                                    # great arms that carry the roof
			for k in posts.size():
				if k % 14 in [3, 8, 11]:
					var p := Vector3(posts[k].x, 0, posts[k].y)
					var in_ := Vector3(-p.x, 0, -p.z).normalized()
					var top := p + Vector3(0, up + 11, 0) - in_ * 3
					_beam(p - in_ * 3 + Vector3(0, up * .4, 0), top, 1.2, Color("#f1f3f4"))
					_beam(top, p + in_ * (over + 1) + Vector3(0, up + 3, 0), .55, Color("#f1f3f4"))
	if seats < 42000:                                                         # masts with lamps in the corners
		for s: Vector2 in [Vector2(1, 1), Vector2(1, -1), Vector2(-1, 1), Vector2(-1, -1)]:
			_lamp(Vector3(s.x * (59 + deep * .8), 0, s.y * (41 + deep * .8)), 26 + 16 * much, Vector3.ZERO)
	# the way in, with the flags
	var z := 36 + out + 8
	_box(Vector3(0, 0, z - 4), Vector3(30, high * .5 + 3, 9), PALE, GLASS, c0)
	_box(Vector3(0, high * .5 + 3, z - 4), Vector3(32, 2.4, 11), c0)
	for k in 8:
		_flag(Vector3(-49 + k * 14, 0, z + 9), k)
	_shop(Vector3(-46, 0, z + 1), c0)


func _shop(at: Vector3, c0: Color) -> void:
	_box(at, Vector3(18, 6, 8), PALE, GLASS, Color("#8d9196"))
	_box(at + Vector3(0, 4.6, 4.2), Vector3(18.4, 1.8, 1.2), c0)


func _beam(a: Vector3, b: Vector3, r: float, col: Color) -> void:
	var d := (b - a).normalized()
	var x := d.cross(Vector3.UP if absf(d.y) < .95 else Vector3.RIGHT).normalized() * r
	var z := d.cross(x).normalized() * r
	for q: Array in [[x, z], [z, -x], [-x, -z], [-z, x]]:
		_quad(a + q[0], a + q[1], b + q[1], b + q[0], col)


# ---------------------------------------------------------------- the houses
func _training(n: int) -> void:
	var c0: Color = colours[0]
	_floor(Vector3(0, .04, 0), 128, 82, PAVE.lightened(.05))
	_fence(Vector3.ZERO, 128, 82)
	_pitch(Vector3(-26, .05, 17), 62, 38, 0, TURF, 6)
	if n >= 3:
		_pitch(Vector3(37, .05, 17), 44, 38, 0, Color("#57983f"), 5)
	else:
		_floor(Vector3(37, .1, 17), 44, 40, LAWN, GRASS)
	if n >= 5:
		for q: Vector2 in [Vector2(-60, 38), Vector2(8, 38), Vector2(8, -4), Vector2(-60, -4)] + ([Vector2(61, 38), Vector2(61, -4)] if n >= 7 else []):
			_lamp(Vector3(q.x, 0, q.y), 17, Vector3(-26 if q.x < 20 else 37, 0, 17))
	var long := 26.0 + 3.4 * n                                                # the house with the dressing rooms
	var floors := 1 + int(n >= 4) + int(n >= 8)
	_block(Vector3(-58 + long * .5, 0, -24), Vector3(long, floors * 3.9, 17), PALE, GLASS if n >= 6 else WINDOWS, c0)
	_box(Vector3(-58 + long * .5, 0, -14.4), Vector3(9, 4.4, 4), c0, PLAIN, PALE)
	if n >= 2:                                                                # the hall grows to a whole pitch under a roof
		var l := 22.0 + 3.0 * n
		_hall(Vector3(60 - l * .5, 0, -23), Vector3(l, 5.5 + .35 * n, 24), PALE, c0.lerp(PALE, .72) if n < 7 else Color("#eef1f4"))
	for k in mini(n, 6):
		_tree(Vector3(-60 + k * 10, 0, -37.5), .9)


func _medical(n: int) -> void:
	var green := Color("#2f9e77")
	_floor(Vector3(0, .04, 0), 74, 62, PAVE.lightened(.08))
	_floor(Vector3(0, .09, 22), 70, 14, Color("#5a5e64"), BAYS)
	var h := 7.4 + 3.7 * floorf(n / 2.0)
	_block(Vector3(-6, 0, -10), Vector3(34, h, 20), PALE, WINDOWS, green)
	_block(Vector3(14 if n < 5 else 20, 0, 1), Vector3(14 + n * .8, 4.0 + 3.7 * floorf(n / 4.0), 20), Color("#dfe7ea"), GLASS, green)
	_box(Vector3(-6, 0, 2.6), Vector3(11, 4.2, 6), green, PLAIN, PALE)
	for q: Vector2 in [Vector2(6.0, 1.9), Vector2(1.9, 6.0)]:                  # a green cross on the wall
		_box(Vector3(-6, h - 4.6 - q.y * .5, .4), Vector3(q.x, q.y, .7), green)
	if n >= 6:
		_block(Vector3(-28, 0, 0), Vector3(12, h * .62, 30), PALE, WINDOWS, green)
	if n >= 8:                                                                # a place for the helicopter
		_tube(Vector3(-6, h + 1.1, -10), 7, 7, .8, Color("#5d6269"), PLAIN, 20)
		_floor(Vector3(-8, h + 2.0, -10), 1.1, 6, Color.WHITE)
		_floor(Vector3(-4, h + 2.0, -10), 1.1, 6, Color.WHITE)
		_floor(Vector3(-6, h + 2.0, -10), 4, 1.1, Color.WHITE)
	for k in 6:
		_tree(Vector3(-33 + k * 13, 0, 30), .85)
	_car(Vector3(4, 0, 12), 0.0, Color.WHITE)


func _school(n: int) -> void:
	var c0: Color = colours[0]
	var brick := Color("#b5654a")
	_floor(Vector3(0, .04, 0), 92, 56, PAVE.lightened(.05))
	_floor(Vector3(19, .06, 6), 52, 40, LAWN, GRASS)
	_pitch(Vector3(21, .05, 7), 40, 25, 0, Color("#3f9a6a") if n >= 4 else TURF, 4)
	_fence(Vector3(21, 0, 7), 48, 33, c0.lerp(Color("#59636b"), .5))
	var h := 4.0 + 3.7 * (1 + int(n >= 4) + int(n >= 8))
	_gable(Vector3(-27, 0, -14), Vector3(28 + n * .9, h, 15), 5.6, brick, Color("#5b4a48"))
	if n >= 3:
		_gable(Vector3(-37, 0, 7), Vector3(24, h * .72, 13), 4.6, brick.lightened(.06), Color("#5b4a48"), PI / 2)
	if n >= 5:                                                                # where the boys sleep
		_block(Vector3(14, 0, -19), Vector3(20 + n, 4 + 3.7 * floorf(n / 3.0), 11), PALE, WINDOWS, c0)
	_box(Vector3(-27, 0, -5), Vector3(7, 4.6, 4), c0, PLAIN, PALE)
	if n >= 6:                                                                # a small tower with a clock
		_box(Vector3(-27, h, -14), Vector3(5, 9, 5), brick, PLAIN, c0)
		_tube(Vector3(-27, h + 9, -14), 3.9, 0, 6, c0, SHEETS, 4)
		_tube(Vector3(-27, h + 5.4, -11.7), 1.7, 1.7, .5, Color.WHITE, PLAIN, 14)
	if n >= 7:
		for q: Vector2 in [Vector2(-3, -8), Vector2(45, -8), Vector2(-3, 23), Vector2(45, 23)]:
			_lamp(Vector3(q.x, 0, q.y), 13, Vector3(21, 0, 7))
	for k in 5:
		_tree(Vector3(-42 + k * 7.5, 0, 24), .8)


func _scouts(n: int) -> void:
	var c0: Color = colours[0]
	_floor(Vector3(0, .04, 0), 60, 58, PAVE.lightened(.08))
	_floor(Vector3(0, .09, 20), 56, 14, Color("#5a5e64"), BAYS)
	var h := 7.6 + 3.6 * n * .85
	_block(Vector3(4, 0, -9), Vector3(19, h, 19), Color("#c9d3da"), GLASS, c0)
	_block(Vector3(-15, 0, -6), Vector3(18, 5 + 1.1 * n, 24), STONE, WINDOWS, c0)
	_box(Vector3(4, 0, 2.4), Vector3(8, 4.4, 5), c0, PLAIN, PALE)
	var top := Vector3(4, h + 1, -9)
	for k in 1 + int(n >= 4) + int(n >= 7):                                   # dishes that look to the whole world
		var at := top + Vector3(-4 + k * 4.4, 0, -3 + k * 3.0)
		_tube(at, .4, .4, 2.6, Color("#d5dadd"), PLAIN, 6)
		_dish(at + Vector3(0, 3.6, 0), 2.7, -.6 + k * .8)
	if n >= 5:
		_tube(top + Vector3(5, 0, -5), .35, .12, 13, Color("#e2574c"), PLAIN, 5)
	for k in 5:
		_tree(Vector3(-26 + k * 13, 0, 28), .85)


func _dish(at: Vector3, r: float, turned: float) -> void:
	var b := Basis(Vector3.UP, turned) * Basis(Vector3.RIGHT, .75)
	for k in 12:
		var p := TAU * k / 12
		var q := TAU * (k + 1) / 12
		_quad(at + b * Vector3(sin(p) * r, r * .34, cos(p) * r), at + b * Vector3(sin(q) * r, r * .34, cos(q) * r), at, at, Color("#f3f5f6"))


# ---------------------------------------------------------------- what stands around
func _tree(at: Vector3, big := 1.0, far := false) -> void:
	var green: Color = [Color("#3f7a35"), Color("#4d8a3a"), Color("#356b33"), Color("#5f9440")][_dice.randi() % 4]
	big *= _dice.randf_range(.8, 1.25)
	_tube(at, .5 * big, .35 * big, 2.6 * big, Color("#6b4d36"), PLAIN, 5, false)
	var tall := _dice.randf() < .28
	if tall:                                                                  # a fir
		_tube(at + Vector3(0, 1.8 * big, 0), 2.7 * big, .9 * big, 4.6 * big, green.darkened(.18), LEAVES, 7, false)
		_tube(at + Vector3(0, 5.2 * big, 0), 2.0 * big, 0, 5.0 * big, green.darkened(.10), LEAVES, 7, false)
	else:
		_ball(at + Vector3(0, 5.2 * big, 0), 3.3 * big, green)
		if far:
			return
		_ball(at + Vector3(1.7, 4.2, .9) * big, 2.1 * big, green.lightened(.07))
		_ball(at + Vector3(-1.6, 4.4, -.9) * big, 2.2 * big, green.darkened(.06))


## round, with soft light: the normals look outwards
func _ball(at: Vector3, r: float, col: Color) -> void:
	for i in 4:
		for k in 7:
			var p := []
			for q: Vector2i in [Vector2i(k, i), Vector2i(k + 1, i), Vector2i(k + 1, i + 1), Vector2i(k, i + 1)]:
				var u := PI * q.y / 4.0
				var v := TAU * (q.x + (i % 2) * .5) / 7.0
				p.append(Vector3(sin(u) * sin(v), -cos(u), sin(u) * cos(v)))
			for j: int in [0, 1, 2, 0, 2, 3]:
				_s.set_color(col)
				_s.set_normal(p[j])
				_s.set_uv(Vector2.ZERO)
				_s.set_uv2(Vector2(LEAVES, 0))
				_s.add_vertex(at + p[j] * Vector3(r, r * .88, r))


func _car(at: Vector3, turned: float, col: Color) -> void:
	_box(at + Vector3(0, .4, 0), Vector3(4.4, 1.0, 1.9), col, PLAIN, Color(-1, 0, 0), turned)
	_box(at + Vector3(0, 1.4, 0), Vector3(2.4, .75, 1.7), Color("#28323c"), PLAIN, col, turned)


func _road(a: Vector2, b: Vector2, wide_ := 5.0, y := .07) -> void:
	var d := (b - a).normalized()
	var n := Vector2(-d.y, d.x) * wide_
	var walk := n * 1.45
	_quad(Vector3(a.x - walk.x, y - .03, a.y - walk.y), Vector3(a.x + walk.x, y - .03, a.y + walk.y), Vector3(b.x + walk.x, y - .03, b.y + walk.y), Vector3(b.x - walk.x, y - .03, b.y - walk.y), PAVE.lightened(.1))
	_quad(Vector3(a.x - n.x, y + .04, a.y - n.y), Vector3(a.x + n.x, y + .04, a.y + n.y), Vector3(b.x + n.x, y + .04, b.y + n.y), Vector3(b.x - n.x, y + .04, b.y - n.y), TAR, ROAD, Vector2(2, a.distance_to(b)), Vector2(-1, 0))


const LOOP := [Vector2(-178, 54), Vector2(182, 54), Vector2(182, -118), Vector2(-178, -118)]      # the ring road
const STREETS := [[Vector2(-520, 54), Vector2(560, 54)], [Vector2(-178, 420), Vector2(-178, -520)], [Vector2(182, 420), Vector2(182, -520)], [Vector2(-520, -118), Vector2(560, -118)], [Vector2(36, 54), Vector2(36, -118)], [Vector2(68, 420), Vector2(68, 54)], [Vector2(-66, 420), Vector2(-66, 54)], [Vector2(-520, 150), Vector2(560, 150)], [Vector2(-520, -230), Vector2(560, -230)]]


func _free(p: Vector2, room: float) -> bool:
	for s: Array in STREETS:
		if Geometry2D.get_closest_point_to_segment(p, s[0], s[1]).distance_to(p) < room + 7:
			return false
	return not (p.x > -178 and p.x < 182 and p.y > -118 and p.y < 150)


func _land(c: Career) -> void:
	_dice.seed = hash(c.club.name)
	_s = SurfaceTool.new()
	_s.begin(Mesh.PRIMITIVE_TRIANGLES)
	_floor(Vector3(0, -.1, -60), 2400, 1800, LAWN, GRASS)
	for k in STREETS.size():
		_road(STREETS[k][0], STREETS[k][1], 5.0, .06 + .012 * k)
	var walls := [Color("#d8c9b2"), Color("#c98f6c"), Color("#e6e1d6"), Color("#b8674e"), Color("#cfd4d6"), Color("#d9b98a")]
	var roofs := [Color("#8a4b3b"), Color("#5a5f66"), Color("#a55a40"), Color("#6d5247")]
	for row: float in [-150.0, -192.0, -262.0, -300.0, -345.0, 176.0, 214.0]:  # streets of houses
		var x := -500.0
		while x < 540:
			x += _dice.randf_range(15, 24)
			var p := Vector2(x, row + _dice.randf_range(-4, 4))
			if not _free(p, 8):
				continue
			if _dice.randf() < .17:
				_tree(Vector3(p.x, 0, p.y), 1.3, row < -200)
				continue
			if _dice.randf() < .10 and row < 0:
				_block(Vector3(p.x, 0, p.y), Vector3(16, _dice.randi_range(4, 9) * 3.6, 14), walls[_dice.randi() % 6].lightened(.2), WINDOWS, Color("#8d9196"))
			else:
				_gable(Vector3(p.x, 0, p.y), Vector3(_dice.randf_range(10, 14), 3.6 * _dice.randi_range(1, 2) + 1, _dice.randf_range(8, 10)), _dice.randf_range(3.2, 4.6), walls[_dice.randi() % 6], roofs[_dice.randi() % 4], PI / 2 if _dice.randf() < .3 else 0.0)
			if _dice.randf() < .5:
				_tree(Vector3(p.x + 8, 0, p.y + 9), .9, true)
	for side: float in [-1.0, 1.0]:                                            # and left and right of the club
		for k in 60:
			var p := Vector2(side * _dice.randf_range(204, 480), _dice.randf_range(-100, 140))
			if not _free(p, 9):
				continue
			if _dice.randf() < .5:
				_tree(Vector3(p.x, 0, p.y), 1.2)
			else:
				_gable(Vector3(p.x, 0, p.y), Vector3(12, 5.5, 9), 4, walls[_dice.randi() % 6], roofs[_dice.randi() % 4], PI / 2 if _dice.randf() < .5 else 0.0)
	for k in 150:                                                             # a wood behind everything
		_tree(Vector3(_dice.randf_range(-640, 640), 0, _dice.randf_range(-560, -385)), 2.0, true)
	for k in 27:                                                              # trees along the ring road
		for z: float in [44.5, 63.5]:
			var p := Vector3(-172 + k * 13.2, 0, z)
			if absf(p.x - 36) > 11 and absf(p.x - 68) > 10 and absf(p.x + 66) > 10:
				_tree(p, .7)
	_floor(Vector3(112, .06, 24), 128, 32, Color("#565a61"), BAYS)       # the car park by the ground
	for k in 44:
		if _dice.randf() < .62:
			@warning_ignore("integer_division")
			_car(Vector3(52.5 + (k % 22) * 5.4 + 1.35, 0, 12 + (k / 22) * 24), PI / 2, [Color("#d33c33"), Color("#e9ebec"), Color("#30363d"), Color("#3a6fb0"), Color("#9aa1a8"), Color("#e2b13c")][_dice.randi() % 6])
	_done()
	var body := BoxMesh.new()                                                  # the cars that drive
	body.size = Vector3(4.6, 1.5, 2.0)
	_cars = MultiMesh.new()
	_cars.transform_format = MultiMesh.TRANSFORM_3D
	_cars.use_colors = true
	_cars.mesh = body
	_cars.instance_count = 22
	var m := MultiMeshInstance3D.new()
	m.multimesh = _cars
	var paint := StandardMaterial3D.new()
	paint.vertex_color_use_as_albedo = true
	paint.vertex_color_is_srgb = true
	m.material_override = paint
	ground.add_child(m)
	for k in _cars.instance_count:
		_cars.set_instance_color(k, [Color("#d33c33"), Color("#e9ebec"), Color("#30363d"), Color("#3a6fb0"), Color("#e2b13c")][k % 5])


## something is being built here: a fence, a crane that turns, earth
func _works(house: Node3D, what: String) -> void:
	_s = SurfaceTool.new()
	_s.begin(Mesh.PRIMITIVE_TRIANGLES)
	var yellow := Color("#f0b323")
	_box(Vector3.ZERO, Vector3(3, 38, 3), yellow, PLAIN)
	_floor(Vector3(0, .3, 0), 20, 16, Color("#8a6b4a"), GRASS)
	_box(Vector3(7, 0, 4), Vector3(6, 2.6, 2.6), Color("#e8ebed"), WINDOWS)
	var foot := _done()
	ground.remove_child(foot)
	house.add_child(foot)
	foot.position = {"stadium": Vector3(88, 0, 30), "training": Vector3(8, 0, -34), "medical": Vector3(30, 0, -20), "school": Vector3(-6, 0, -20), "scouts": Vector3(22, 0, -10)}[what]
	_s = SurfaceTool.new()
	_s.begin(Mesh.PRIMITIVE_TRIANGLES)
	_box(Vector3(11, 38, 0), Vector3(40, 1.6, 1.6), yellow)
	_box(Vector3(-8, 36, 0), Vector3(4, 4, 3), Color("#6f757b"))
	_box(Vector3(25, 20, 0), Vector3(.3, 18, .3), Color("#444a50"))
	_box(Vector3(25, 18, 0), Vector3(5, 1.6, 2.4), Color("#c4703f"))
	_beam(Vector3(0, 44, 0), Vector3(28, 39, 0), .25, yellow)
	_box(Vector3(0, 38, 0), Vector3(1.6, 6, 1.6), yellow)
	_crane = _done()
	ground.remove_child(_crane)
	foot.add_child(_crane)


# ---------------------------------------------------------------- the eye
func _process(dt: float) -> void:
	if not is_visible_in_tree():
		return
	_t += dt
	var s := Vector2i((size * get_viewport_transform().get_scale() * .8).clamp(Vector2(64, 64), Vector2(1920, 1200)))
	if port.size != s:
		port.size = s
		texture = port.get_texture()
	var to := 1.0 if chosen_ != "" else 0.0
	near = lerpf(near, to, 1.0 - exp(-dt * 5.0))
	_at = _at.lerp(PLACES[chosen_] + Vector3(0, 6, 0) if chosen_ != "" else HOME, 1.0 - exp(-dt * 5.0))
	_aim()
	if _crane:
		_crane.rotation.y = sin(_t * .16) * 1.5
	for k in _cars.instance_count:                                             # around the club, on the right side of the road
		var back := k % 2 == 1
		var way := fposmod(_t * (13.0 + k % 3) * (-1.0 if back else 1.0) + k * 97.0, 1064.0)
		var i := 0
		while way > LOOP[i].distance_to(LOOP[(i + 1) % 4]):
			way -= LOOP[i].distance_to(LOOP[(i + 1) % 4])
			i = (i + 1) % 4
		var d: Vector2 = (LOOP[(i + 1) % 4] - LOOP[i]).normalized()
		var p: Vector2 = LOOP[i] + d * way + Vector2(d.y, -d.x) * (2.4 if back else -2.4)
		_cars.set_instance_transform(k, Transform3D(Basis(Vector3.UP, -d.angle()), Vector3(p.x, 1.1, p.y)))


func _aim() -> void:
	var big: float = 1.95 if chosen_ == "stadium" else 1.0
	var off := lerpf(500.0, 212.0 * big, near)
	var down := lerpf(.52, .50, near)
	var way := Vector3(sin(turn) * cos(down), sin(down), cos(turn) * cos(down))
	var side := Vector3(cos(turn), 0, -sin(turn)) * lerpf(0.0, off * .11, near)   # the card stands on the right
	cam.position = _at + side + way * off
	cam.look_at(_at + side)


## everything at once, without the way there: for pictures
func now() -> void:
	near = 1.0 if chosen_ != "" else 0.0
	_at = PLACES[chosen_] + Vector3(0, 6, 0) if chosen_ != "" else HOME
	_aim()


## where the sign of a house stands on the page
func sign_at(what: String) -> Vector2:
	var p: Vector3 = PLACES[what] + Vector3(0, TOPS[what], 0)
	if port.size.x < 2 or cam.is_position_behind(p):
		return Vector2(-999, -999)
	return cam.unproject_position(p) / Vector2(port.size) * size


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		if e.pressed:
			_down = e.position
			_moved = 0
			_held = true
		elif _held:
			_held = false
			if _moved < 12:
				_tapped(e.position)
	elif e is InputEventMouseMotion and _held:
		_moved += e.relative.length()
		turn = clampf(turn - e.relative.x * .0034, -.75, 1.25)


func _tapped(at: Vector2) -> void:
	var from := cam.project_ray_origin(at / size * Vector2(port.size))
	var way := cam.project_ray_normal(at / size * Vector2(port.size))
	var best := ""
	var far := INF
	for what: String in PLACES:
		var half: Vector3 = {"stadium": Vector3(90, 18, 70), "training": Vector3(64, 7, 41), "medical": Vector3(37, 10, 31), "school": Vector3(46, 9, 28), "scouts": Vector3(30, 18, 29)}[what]
		var hit: Variant = AABB(PLACES[what] - Vector3(half.x, 0, half.z), half * 2).intersects_ray(from, way)
		if hit != null and from.distance_to(hit) < far:
			far = from.distance_to(hit)
			best = what
	chosen.emit(best)
