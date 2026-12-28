extends SceneTree
## Builds everything of the stadium that is the same for all clubs, once, and stores it in res://ground.
## godot --headless --path . --script res://tools/make_ground.gd
## The stands run around the pitch along one line: four straight sides joined by four round corners, clockwise from the far side.

const LX := 58.7
const LZ := 39.9
const ROUND := 9.0
# two tiers of 17 rows. light = how much of the floodlight the first and the last row get, way = the rows a way out goes through
const TIER := [
	{"d": 0.5, "y": 1.7, "rows": 17, "deep": 0.86, "up": 0.52, "light": [0.86, 0.5], "way": [6, 10]},
	{"d": 15.5, "y": 14.5, "rows": 17, "deep": 0.86, "up": 0.74, "light": [0.6, 0.26], "way": [3, 6]}]
var seed_ := 20
var part := []


func dice() -> float:
	seed_ = (seed_ * 16807) % 2147483647
	return seed_ / 2147483647.0


func rn(a: float, b: float) -> float:
	return a + dice() * (b - a)


## how long a part is, d metres behind the front wall
func long(p: Dictionary, d: float) -> float:
	return (ROUND + d) * PI / 2 if p.round else 2.0 * p.half


## the place at u (0 to 1) along a part and d metres behind the front wall: x, z and the way out of the ground there
func at(p: Dictionary, u: float, d: float) -> Array:
	if not p.round:
		return [p.ox * (p.far + d) + p.ax * (u - 0.5) * 2 * p.half, p.oz * (p.far + d) + p.az * (u - 0.5) * 2 * p.half, p.ox, p.oz]
	var c := cos(u * PI / 2)
	var s := sin(u * PI / 2)
	var nx: float = p.ox * c + p.ax * s
	var nz: float = p.oz * c + p.az * s
	return [p.ox * (p.far - ROUND) + p.ax * p.half + nx * (ROUND + d), p.oz * (p.far - ROUND) + p.az * p.half + nz * (ROUND + d), nx, nz]


func lit(t: Dictionary, row: float) -> float:
	return t.light[0] + (t.light[1] - t.light[0]) * (row / t.rows)


## the middle of every flight of stairs, in metres along a row
func stairs(p: Dictionary, t: Dictionary, row: float) -> Array:
	var l := long(p, t.d + row * t.deep)
	var n: int = (4 if t.d > 9 else 2) if p.round else roundi(l / 12.4)
	var all := range(n + 1).map(func(i): return i * l / n)
	return all.slice(1, -1) if p.round else all.map(func(m): return clampf(m, 0.62, l - 0.62))


class Pieces:
	var p := PackedVector3Array()
	var v := PackedVector2Array()
	var k := PackedColorArray()
	var i := PackedInt32Array()
	var g: SceneTree

	func _init(owner: SceneTree) -> void:
		g = owner

	# colours are kept as roots, so that very dark and very bright ones both fit into a byte
	static func _c(s) -> Color:
		var c := Vector3(s * 0.96, s, s * 1.06) if s is float or s is int else Vector3(s[0], s[1], s[2])
		return Color(sqrt(c.x / 4), sqrt(c.y / 4), sqrt(c.z / 4))

	# corners as someone on the pitch sees them: bottom left, bottom right, top right, top left. low and high = how bright the lower and the upper edge is
	func add(a: Vector3, b: Vector3, c: Vector3, d: Vector3, u0: float, u1: float, v0: float, v1: float, low, high) -> void:
		var n := p.size()
		p.append_array([a, b, c, d])
		v.append_array([Vector2(u0, 1 - v0), Vector2(u1, 1 - v0), Vector2(u1, 1 - v1), Vector2(u0, 1 - v1)])
		k.append_array([_c(low), _c(low), _c(high), _c(high)])
		i.append_array([n, n + 2, n + 1, n, n + 3, n + 2])

	# a strip along the whole ring, from (d0, y0) at its lower edge to (d1, y1) at its upper edge
	func ring(d0: float, y0: float, d1: float, y1: float, metres: float, v0: float, v1: float, low, high) -> void:
		var run := 0.0
		for q in g.part:
			var n := 9 if q.round else 4
			var l: float = g.long(q, d0)
			var pt := func(u: float, d: float, y: float) -> Vector3:
				var o: Array = g.at(q, u, d)
				return Vector3(o[0], y, o[1])
			for j in n:
				var a := float(j) / n
				var b := float(j + 1) / n
				add(pt.call(a, d0, y0), pt.call(b, d0, y0), pt.call(b, d1, y1), pt.call(a, d1, y1), (run + a * l) / metres, (run + b * l) / metres, v0, v1, low, high)
			run += l

	# what stands on the side of the main camera goes into a file of its own, so that it can be left out when the camera stands behind it
	func split(name: String) -> void:
		var other := Pieces.new(g)
		var rest := Pieces.new(g)
		for q in p.size() / 4:
			var o := other if p[q * 4].z > 36 and p[q * 4 + 1].z > 36 and p[q * 4 + 2].z > 36 and p[q * 4 + 3].z > 36 else rest
			var n := o.p.size()
			for j in 4:
				o.p.append(p[q * 4 + j])
				o.v.append(v[q * 4 + j])
				o.k.append(k[q * 4 + j])
			o.i.append_array([n, n + 2, n + 1, n, n + 3, n + 2])
		rest.save(name)
		other.save(name + "_near")

	func save(name: String) -> void:
		var a := []
		a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = p
		a[Mesh.ARRAY_TEX_UV] = v
		a[Mesh.ARRAY_COLOR] = k
		a[Mesh.ARRAY_INDEX] = i
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		ResourceSaver.save(m, "res://ground/" + name + ".res", ResourceSaver.FLAG_COMPRESS)
		print(name, " ", i.size() / 3, " faces")


func _init() -> void:
	for o in [[0, -1], [1, 0], [0, 1], [-1, 0]]:
		var ox := float(o[0])
		var oz := float(o[1])
		var far := LX if ox else LZ
		var half := (LZ if ox else LX) - ROUND
		for r in [false, true]:
			part.append({"round": r, "ox": ox, "oz": oz, "ax": -oz, "az": ox, "far": far, "half": half})
	bowl()
	people()
	goal()
	ball()
	quit()


func bowl() -> void:
	var seats := Pieces.new(self)
	var plain := Pieces.new(self)
	for t in TIER:
		var high: bool = t.d > 9
		seats.ring(t.d, t.y, t.d + t.rows * t.deep, t.y + t.rows * t.up, 2.3, 0, t.rows, t.light[0] * 0.3, t.light[1] * 0.24)
		plain.ring(t.d - 0.06, 13.5 if high else 0.0, t.d - 0.06, t.y + 0.86, 9, 0, 1, 0.012 if high else 0.02, 0.02 if high else 0.05) # the wall in front of the first row
		for p in part:
			var from := stairs(p, t, 0)
			var to := stairs(p, t, t.rows)
			for n in from.size():
				var pt := func(row: float, side: float) -> Vector3:
					var d: float = t.d + row * t.deep
					var q := at(p, (from[n] + (to[n] - from[n]) * row / t.rows + side) / long(p, d), d)
					return Vector3(q[0], t.y + row * t.up + 0.05, q[1])
				for k in t.rows: # step by step: light on top, dark in front
					var s := lit(t, k) * 0.17
					plain.add(pt.call(k, -0.6), pt.call(k, 0.6), pt.call(k + 0.5, 0.6), pt.call(k + 0.5, -0.6), 0, 1, 0, 1, s * 0.45, s * 0.45)
					plain.add(pt.call(k + 0.5, -0.6), pt.call(k + 0.5, 0.6), pt.call(k + 1, 0.6), pt.call(k + 1, -0.6), 0, 1, 0, 1, s, s)
				if p.round or n % 2 == 0 or n == from.size() - 1:
					continue
				var y: float = t.y + t.way[0] * t.up
				var d: float = t.d + t.way[0] * t.deep
				var l := long(p, d)
				var v: float = t.light[0]
				var deep: float = 2.3 / t.up * t.deep
				var w := func(side: float, h: float, more: float) -> Vector3:
					var q := at(p, (from[n] + side) / l, d + more)
					return Vector3(q[0], y + h, q[1])
				var wall := v * 0.028
				var dark := v * 0.004
				plain.add(w.call(-1.5, -0.3, -0.1), w.call(1.5, -0.3, -0.1), w.call(1.5, 2.3, -0.1), w.call(-1.5, 2.3, -0.1), 0, 1, 0, 1, wall, wall)
				plain.add(w.call(-1.5, 2.3, -0.1), w.call(1.5, 2.3, -0.1), w.call(1.5, 2.3, deep), w.call(-1.5, 2.3, deep), 0, 1, 0, 1, wall * 1.6, wall)
				plain.add(w.call(-1.1, -0.2, -0.16), w.call(1.1, -0.2, -0.16), w.call(1.1, 2.05, -0.16), w.call(-1.1, 2.05, -0.16), 0, 1, 0, 1, dark, [0.055 * v, 0.042 * v, 0.024 * v])
	plain.ring(15.1, 10.5, 15.1, 10.9, 9, 0, 1, 0.012, 0.012)
	plain.ring(30.2, 27.1, 30.2, 32.6, 9, 0, 1, 0.01, 0.006)
	plain.ring(6, 30.5, 6, 31.7, 9, 0, 1, 0.1, 0.16) # the front edge of the roof
	seats.split("seats")
	# banners of the supporters along the front wall
	var hung := Pieces.new(self)
	for k in part.size():
		var p: Dictionary = part[k]
		var n := 6 if p.round else 4
		var l := long(p, 0.36)
		var v := 0.0 if k == 1 else 0.5
		for i in n:
			var pt := func(u: float, y: float) -> Vector3:
				var q := at(p, u, 0.36)
				return Vector3(q[0], y, q[1])
			hung.add(pt.call(float(i) / n, 1.22), pt.call(float(i + 1) / n, 1.22), pt.call(float(i + 1) / n, 2.4), pt.call(float(i) / n, 2.4), i * l / n / 38 + k * 0.31, (i + 1) * l / n / 38 + k * 0.31, v, v + 0.5, 0.26, 0.3)
	hung.split("banners")
	var roof := Pieces.new(self)
	roof.ring(30.2, 32.5, 6, 30.5, 9, 0, 1, 0.03, 0.2)
	roof.save("roof")
	var glass := Pieces.new(self)
	glass.ring(15.05, 10.9, 15.05, 13.5, 21, 0, 1, 0.3, 0.3)
	glass.save("rooms")
	var boards := Pieces.new(self)
	var c := [[-54.2, -38.6], [54.2, -38.6], [57.2, -35.6], [57.2, 35.6], [54.2, 38.6], [-54.2, 38.6], [-57.2, 35.6], [-57.2, -35.6]]
	for i in 8:
		var a: Array = c[i]
		var b: Array = c[(i + 1) % 8]
		var pt := func(q: Array, y: float) -> Vector3: return Vector3(q[0], y, q[1])
		var out := func(q: Array) -> Array: return [q[0] * 1.0035, q[1] * 1.005]
		boards.add(pt.call(a, 0.04), pt.call(b, 0.04), pt.call(b, 0.98), pt.call(a, 0.98), 0, Vector2(b[0] - a[0], b[1] - a[1]).length() / 40, 0.75, 1, 0.92, 0.92)
		plain.add(pt.call(a, 0.98), pt.call(b, 0.98), pt.call(out.call(b), 0.98), pt.call(out.call(a), 0.98), 0, 1, 0, 1, 0.07, 0.07)
		plain.add(pt.call(out.call(b), 0), pt.call(out.call(a), 0), pt.call(out.call(a), 0.98), pt.call(out.call(b), 0.98), 0, 1, 0, 1, 0.022, 0.05)
	boards.ring(14.95, 13.5, 14.95, 14.5, 43, 0.75, 1, 0.8, 0.8)
	boards.split("boards")
	plain.split("walls")
	# a big screen in each of the two far corners
	var screens := Pieces.new(self)
	for k in [1, 7]:
		var q := at(part[k], 0.5, 9)
		var pt := func(s: float, y: float, b: float) -> Vector3: return Vector3(q[0] + q[2] * b - q[3] * s, y, q[1] + q[3] * b + q[2] * s)
		screens.add(pt.call(-7.8, 21.8, 0.1), pt.call(7.8, 21.8, 0.1), pt.call(7.8, 30, 0.1), pt.call(-7.8, 30, 0.1), 0.001, 0.002, 0.001, 0.002, 0.2, 0.2)
		screens.add(pt.call(-7.4, 22.2, 0), pt.call(7.4, 22.2, 0), pt.call(7.4, 29.6, 0), pt.call(-7.4, 29.6, 0), 0, 1, 0, 1, 1.0, 1.0)
	screens.save("screens")
	# lamps along the edge of the roof, and where their glow stands
	var lamps := Pieces.new(self)
	var glow := PackedVector3Array()
	for k in part.size():
		var p: Dictionary = part[k]
		var n := 1 if p.round else (4 if k % 4 else 6)
		for i in n:
			var q := at(p, (i + 0.5) / n, 5.7)
			var pt := func(s: float, y: float) -> Vector3: return Vector3(q[0] - q[3] * s, y, q[1] + q[2] * s)
			lamps.add(pt.call(-3.4, 30.2), pt.call(3.4, 30.2), pt.call(3.4, 31.9), pt.call(-3.4, 31.9), 0, 1, 0, 1, 2.6, 2.6)
			glow.append(Vector3(q[0], 31.05, q[1]))
	lamps.save("lamps")
	var halo := MultiMesh.new()
	halo.transform_format = MultiMesh.TRANSFORM_3D
	halo.use_custom_data = true
	halo.mesh = _quad(-1, -1, 1, 1)
	halo.instance_count = glow.size() + 14 # the last ones are camera flashes in the crowd
	for i in halo.instance_count:
		halo.set_instance_transform(i, Transform3D(Basis(), glow[i] if i < glow.size() else Vector3(0, -9, 0)))
		halo.set_instance_custom_data(i, Color(17 if i < glow.size() else 0, 0, 0, 0))
	ResourceSaver.save(halo, "res://ground/halo.res", ResourceSaver.FLAG_COMPRESS)


func _quad(x0: float, y0: float, x1: float, y1: float, n := 1) -> ArrayMesh:
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	var p := PackedVector3Array()
	var ix := PackedInt32Array()
	for i in n + 1:
		var x := x0 + (x1 - x0) * i / n
		p.append_array([Vector3(x, y0, 0), Vector3(x, y1, 0)])
		if i < n:
			ix.append_array([i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2])
	a[Mesh.ARRAY_VERTEX] = p
	a[Mesh.ARRAY_INDEX] = ix
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	m.custom_aabb = AABB(Vector3(-3, -1, -3), Vector3(6, 6, 6))
	return m


## where everybody stands: one MultiMesh for each part. Custom data: face, a number of his own, colour of the clothes, side (2 = staff) and light.
## The visitors have the far right corner. Every second man comes later in the list, for a slow phone to leave out
func people() -> void:
	seed_ = 20
	var places := []
	for i in 9:
		places.append([])
	for k in part.size():
		var p: Dictionary = part[k]
		for t in TIER:
			for r in t.rows:
				var d: float = t.d + (r + 0.5) * t.deep
				var l := long(p, d)
				var n := floori(l / (0.64 if t.d > 9 else 0.56))
				var steps := stairs(p, t, r + 0.5)
				var way: bool = not p.round and r >= t.way[0] - 1 and r <= t.way[1]
				for i in n:
					var m: float = (i + 0.5 + (r % 2) * 0.35 + rn(-0.14, 0.14)) * l / n
					if dice() < 0.045:
						continue
					var hole := false
					for j in steps.size():
						if absf(m - steps[j]) < (1.75 if way and j % 2 and j < steps.size() - 1 else 0.82):
							hole = true
					if hole:
						continue
					var q := at(p, m / l, d)
					var guest: bool = k > 0 and q[0] > 45 and q[1] < 3
					var own := dice() < (0.74 if guest else 0.56)
					places[k].append([Vector3(q[0], t.y + r * t.up, q[1]), lit(t, r), floori(dice() * 16), dice(), ((4 if guest else 0) + floori(dice() * 4)) if own else 8 + floori(dice() * 7), 1 if guest else 0])
	var steward := func(x: float, z: float) -> void: places[8].append([Vector3(x, -0.6, z), 0.95, floori(dice() * 16), dice(), 15, 2])
	for i in range(-4, 5):
		steward.call(i * 12.4 + rn(-2, 2), -39.2)
	for s in [1, -1]:
		for z in [-19, -11, -6, 6, 11, 19]:
			steward.call(s * 57.9, z + rn(-1, 1))
	var quad := _quad(-0.5, 0, 0.5, 1)
	var all := 0
	for k in 9:
		var l: Array = places[k]
		for x in l:
			x.append((0.0 if dice() < 0.5 else 100.0) + x[0].y)
		l.sort_custom(func(a, b): return a[6] < b[6])
		var m := MultiMesh.new()
		m.transform_format = MultiMesh.TRANSFORM_3D
		m.use_custom_data = true
		m.mesh = quad
		m.instance_count = l.size()
		var half := 0
		var box := AABB(l[0][0], Vector3.ZERO)
		for i in l.size():
			m.set_instance_transform(i, Transform3D(Basis(), l[i][0]))
			m.set_instance_custom_data(i, Color(l[i][2], l[i][3], l[i][4], l[i][5] + l[i][1] * 0.9))
			box = box.expand(l[i][0])
			half += 1 if l[i][6] < 90 else 0
		m.custom_aabb = box.grow(2.5)
		m.set_meta("half", half)
		ResourceSaver.save(m, "res://ground/crowd%d.res" % k, ResourceSaver.FLAG_COMPRESS)
		all += l.size()
	print("people ", all)
	# flags on poles
	var spots := []
	for k in [0, 1, 2, 6, 7]:
		var rows: Array = places[k].filter(func(x): return x[0].y > 3 and x[0].y < 24)
		var mine := rows.filter(func(x): return x[5] == 0)
		var theirs := rows.filter(func(x): return x[5] == 1)
		for i in (7 if k >= 6 else (0 if k else 5)) if mine.size() else 0:
			spots.append(mine[floori(dice() * mine.size())])
		for i in (7 if k == 1 else 2) if theirs.size() else 0:
			spots.append(theirs[floori(dice() * theirs.size())])
	var f := MultiMesh.new()
	f.transform_format = MultiMesh.TRANSFORM_3D
	f.use_custom_data = true
	f.mesh = _quad(0, 0, 1, 1, 8)
	f.instance_count = spots.size()
	for i in spots.size():
		f.set_instance_transform(i, Transform3D(Basis(), spots[i][0]))
		f.set_instance_custom_data(i, Color(dice(), spots[i][5], spots[i][1] * 0.9, 0))
	f.custom_aabb = AABB(Vector3(-100, -5, -100), Vector3(200, 60, 200))
	ResourceSaver.save(f, "res://ground/flags.res", ResourceSaver.FLAG_COMPRESS)


## one goal, standing at x = 0 and open to the left; the net as four sheets
func goal() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var pole := func(grey: float, r: float, a: Vector3, b: Vector3) -> void:
		var c := CylinderMesh.new()
		c.top_radius = r
		c.bottom_radius = r
		c.height = a.distance_to(b)
		c.radial_segments = 14
		c.rings = 1
		var y := (b - a).normalized()
		var x := y.cross(Vector3(0.3, 0.2, 0.93)).normalized()
		var arr := c.get_mesh_arrays()
		var t := Transform3D(Basis(x, y, x.cross(y)), (a + b) / 2)
		var n0: PackedVector3Array = arr[Mesh.ARRAY_NORMAL]
		var p0: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		for i in arr[Mesh.ARRAY_INDEX]:
			st.set_color(Color(grey, grey, grey))
			st.set_normal(t.basis * n0[i])
			st.add_vertex(t * p0[i])
	var deep := 2.0
	var far := 2.9
	for z in [-3.72, 3.72]:
		pole.call(0.92, 0.06, Vector3(0, 0, z), Vector3(0, 2.5, z))
		pole.call(0.92, 0.025, Vector3(0, 0.03, z), Vector3(deep, 0.03, z))
		pole.call(0.16, 0.022, Vector3(far, 0, z * 1.06), Vector3(far, 2.75, z * 1.06)) # the poles that hold the net up
		pole.call(0.16, 0.01, Vector3(far, 2.72, z * 1.06), Vector3(deep - 0.55, 2.5, z * 0.985))
	pole.call(0.92, 0.06, Vector3(0, 2.5, -3.78), Vector3(0, 2.5, 3.78))
	pole.call(0.92, 0.025, Vector3(deep, 0.03, -3.72), Vector3(deep, 0.03, 3.72))
	st.index()
	ResourceSaver.save(st.commit(), "res://ground/goal.res", ResourceSaver.FLAG_COMPRESS)
	# the net: fine enough that the ball can push a dent into it
	var p := PackedVector3Array()
	var v := PackedVector2Array()
	var k := PackedColorArray()
	var ix := PackedInt32Array()
	var sheet := func(w: float, h: float, nx: int, ny: int, bend: Callable, rx: float, ry: float, give: float) -> void:
		var o := p.size()
		for j in ny + 1:
			for i in nx + 1:
				var a := (float(i) / nx - 0.5) * w
				var b := (float(j) / ny - 0.5) * h
				p.append(bend.call(a, b))
				v.append(Vector2(float(i) / nx * rx / 0.21, float(j) / ny * ry / 0.12))
				k.append(Color(give, 0, 0))
		for j in ny:
			for i in nx:
				var q := o + j * (nx + 1) + i
				ix.append_array([q, q + 1, q + nx + 2, q, q + nx + 2, q + nx + 1])
	sheet.call(7.44, 2.5, 40, 15, func(a, b): return Vector3(deep - 0.55 * pow(b / 2.5 + 0.5, 2), b + 1.25, a), 7.44, 2.5, 1.0)
	sheet.call(7.44, 1.5, 34, 8, func(a, b): return Vector3((deep - 0.55) * (b / 1.5 + 0.5), 2.5 - 0.1 * sin((b / 1.5 + 0.5) * PI), a), 7.44, 1.5, 0.0)
	for s in [-1, 1]:
		sheet.call(1.0, 1.0, 10, 13, func(a, b): return Vector3((a + 0.5) * (deep - 0.55 * pow(b + 0.5, 2)), (b + 0.5) * 2.5, s * 3.72), 2.0, 2.5, 0.0)
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = p
	a[Mesh.ARRAY_TEX_UV] = v
	a[Mesh.ARRAY_COLOR] = k
	a[Mesh.ARRAY_INDEX] = ix
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	m.custom_aabb = AABB(Vector3(-0.5, -0.5, -5), Vector3(5, 4, 10))
	ResourceSaver.save(m, "res://ground/net.res", ResourceSaver.FLAG_COMPRESS)


## twelve dark patches where the corners of a twenty-sided body are, seams half-way between them; and the small pictures that are the same for all clubs
func ball() -> void:
	var corner := []
	var t := (1 + sqrt(5.0)) / 2
	for a in [-1.0, 1.0]:
		for b in [-t, t]:
			corner.append_array([Vector3(0, a, b).normalized(), Vector3(a, b, 0).normalized(), Vector3(b, 0, a).normalized()])
	var im := Image.create(512, 256, false, Image.FORMAT_RGB8)
	for j in 256:
		for i in 512:
			var u := i / 512.0 * TAU
			var w := (j + 0.5) / 256.0 * PI
			var q := Vector3(sin(u) * sin(w), cos(w), cos(u) * sin(w))
			var a := -1.0
			var b := -1.0
			for c: Vector3 in corner:
				var k := q.dot(c)
				if k > a:
					b = a
					a = k
				elif k > b:
					b = k
			var g := 28 if a > 0.927 else (168 if absf(a - b) < 0.018 or absf(a - 0.927) < 0.008 else 244)
			im.set_pixel(i, j, Color8(g, g, 34 if g == 28 else g))
	im.save_png("res://ground/ball.png")
