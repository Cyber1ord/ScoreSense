class_name People
extends RefCounted
## Reads the figures made by build_people.py: bodies, heads, hair and every recorded movement. Everything is read once and then shared.

const DIR := "res://people/"
const LOOKS := ["bold", "happy", "sad", "shut", "breathe", "effort", "raise", "left", "right", "down"] ## the ten expressions, in their order in the files

const HANDS := ["closed", "open"] ## the two shapes of the hands; without either they hang loose

static var _files := {}
static var _meshes := {}
static var _moves := {}
static var _bones := {}


static func _open(name: String) -> Array:
	if not _files.has(name):
		var b := FileAccess.get_file_as_bytes(DIR + name + ".bin")
		var n := b.decode_u32(0)
		_files[name] = [JSON.parse_string(b.slice(4, 4 + n).get_string_from_utf8()), b.slice(4 + n)]
	return _files[name]


static func _v3(b: PackedByteArray) -> PackedVector3Array:
	return b.to_vector3_array()


## One part of a man as a mesh that follows the skeleton
static func mesh(name: String) -> ArrayMesh:
	if not _meshes.has(name):
		_meshes[name] = _plain(load(DIR + name + ".res"))
	return _meshes[name]


## without the shapes for faces and hands. The engine mixes them in several rounds, and on some phones a round begins
## before the one before it is ready: then points of the face hang down to the chest
static func _plain(m: ArrayMesh) -> ArrayMesh:
	if m.get_blend_shape_count() == 0:
		return m
	var o := ArrayMesh.new()
	for i in m.get_surface_count():
		o.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, m.surface_get_arrays(i))
	o.custom_aabb = m.custom_aabb
	return o


## The same from the raw numbers: only for make_people.gd
static func raw(name: String) -> ArrayMesh:
	var f := _open(name)
	var h: Dictionary = f[0]
	var body: PackedByteArray = f[1]
	var cut := func(k: String) -> PackedByteArray: return body.slice(int(h[k][0]), int(h[k][0]) + int(h[k][1]))
	var c: PackedFloat32Array = cut.call("c").to_float32_array()
	var colour := PackedColorArray()
	colour.resize(int(h.points))
	for i in int(h.points):
		colour[i] = Color(c[i * 4], c[i * 4 + 1], c[i * 4 + 2], c[i * 4 + 3])
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = _v3(cut.call("p"))
	a[Mesh.ARRAY_NORMAL] = _v3(cut.call("n"))
	a[Mesh.ARRAY_TANGENT] = cut.call("t").to_float32_array()
	a[Mesh.ARRAY_TEX_UV] = cut.call("u").to_vector2_array()
	a[Mesh.ARRAY_COLOR] = colour
	a[Mesh.ARRAY_BONES] = cut.call("b").to_int32_array()
	a[Mesh.ARRAY_WEIGHTS] = cut.call("w").to_float32_array()
	a[Mesh.ARRAY_INDEX] = cut.call("i").to_int32_array()
	var m := ArrayMesh.new()
	var faces := []
	if h.has("d"):
		# the engine stores the light direction of a shape as a full direction, never as a small difference: so every shape is given whole
		m.blend_shape_mode = Mesh.BLEND_SHAPE_MODE_NORMALIZED
		var d := _v3(cut.call("d"))
		var dn := _v3(cut.call("dn"))
		var n := int(h.points)
		var p0: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		var n0: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
		for s in d.size() / n:
			m.add_blend_shape(LOOKS[s] if d.size() / n > 2 else HANDS[s])
			var b := []
			b.resize(Mesh.ARRAY_MAX)
			var p := p0.duplicate()
			var q := n0.duplicate()
			for i in n:
				p[i] += d[s * n + i]
				q[i] = (q[i] + dn[s * n + i]).normalized()
			b[Mesh.ARRAY_VERTEX] = p
			b[Mesh.ARRAY_NORMAL] = q
			b[Mesh.ARRAY_TANGENT] = a[Mesh.ARRAY_TANGENT]
			faces.append(b)
	var tufts := int(h.get("tufts", 0))
	if tufts > 0:
		var all: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		var at := all.size() - tufts * 3
		a[Mesh.ARRAY_INDEX] = all.slice(0, at)
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, faces)
		a[Mesh.ARRAY_INDEX] = all.slice(at)
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, faces)
	m.custom_aabb = AABB(Vector3(-1.2, -0.4, -1.2), Vector3(2.4, 2.9, 2.4))
	return m


static func moves() -> Dictionary:
	if _moves.is_empty():
		var f := _open("moves")
		_moves = {"head": f[0], "data": (f[1] as PackedByteArray).to_float32_array()}
	return _moves


static func bones() -> Dictionary:
	if _bones.is_empty():
		_bones = JSON.parse_string(FileAccess.get_file_as_string(DIR + "bones.json"))
	return _bones


## The skeleton: 22 joints, at rest every joint is only shifted from the one before it
static func skeleton() -> Skeleton3D:
	var h := bones()
	var s := Skeleton3D.new()
	for i in h.bones.size():
		s.add_bone(h.bones[i])
	for i in h.bones.size():
		var p := int(h.parents[i])
		var b := Vector3(h.bind[i][0], h.bind[i][1], h.bind[i][2])
		if p >= 0:
			s.set_bone_parent(i, p)
			b -= Vector3(h.bind[p][0], h.bind[p][1], h.bind[p][2])
		s.set_bone_rest(i, Transform3D(Basis(), b))
	s.reset_bone_poses()
	return s


static func skin() -> Skin:
	var h := bones()
	var k := Skin.new()
	for i in h.bones.size():
		k.add_bind(i, Transform3D(Basis(), -Vector3(h.bind[i][0], h.bind[i][1], h.bind[i][2])))
	return k


## Puts the skeleton into the picture t (seconds) of a movement
## arms = how far the arms are held away from the body, in radians: the kit is wider than the clothes the movements were recorded in
static func pose(s: Skeleton3D, clip: String, t: float, loop := true, arms := 0.0) -> void:
	var c: Array = moves().head.clips[clip]
	var d: PackedFloat32Array = moves().data
	var n := int(c[1])
	var f := t * 30.0
	f = fposmod(f, n - 1) if loop else clampf(f, 0, n - 1.001)
	var i := int(f)
	var u := f - i
	var a := int(c[0]) / 4 + i * 91
	var b := a + 91
	s.set_bone_pose_position(0, Vector3(d[a], d[a + 1], d[a + 2]).lerp(Vector3(d[b], d[b + 1], d[b + 2]), u))
	for k in 22:
		var x := a + 3 + k * 4
		var y := b + 3 + k * 4
		var q := Quaternion(d[x], d[x + 1], d[x + 2], d[x + 3]).slerp(Quaternion(d[y], d[y + 1], d[y + 2], d[y + 3]), u)
		if arms != 0.0 and (k == 7 or k == 11):
			q = Quaternion(Vector3.BACK, arms if k == 7 else -arms) * q
		s.set_bone_pose_rotation(k, q)


## a calm movement for the men in the menus (data/idle.bin): stand, wait, breathe, look, stretch, clap, cheer, cross
static var _idle := {}


static func idle(s: Skeleton3D, clip: String, t: float, arms := 0.12) -> void:
	if _idle.is_empty():
		var b := FileAccess.get_file_as_bytes("res://data/idle.bin")
		var n := b.decode_u32(0)
		var d := PackedFloat32Array()
		@warning_ignore("integer_division")
		var k := (b.size() - 4 - n) / 2
		d.resize(k)
		for i in k:
			d[i] = b.decode_half(4 + n + i * 2)
		_idle = {"clips": JSON.parse_string(b.slice(4, 4 + n).get_string_from_utf8()).clips, "d": d}
	var c: Array = _idle.clips[clip]
	var d: PackedFloat32Array = _idle.d
	var n := int(c[1])
	# forwards and back again, so that it never jumps
	var f := fposmod(t * 30.0, 2.0 * (n - 1))
	if f > n - 1:
		f = 2.0 * (n - 1) - f
	f = minf(f, n - 1.001)
	var i := int(f)
	var u := f - i
	var a := int(c[0]) + i * 91
	var b := a + 91
	s.set_bone_pose_position(0, Vector3(d[a], d[a + 1], d[a + 2]).lerp(Vector3(d[b], d[b + 1], d[b + 2]), u))
	for k in 22:
		var x := a + 3 + k * 4
		var y := b + 3 + k * 4
		var q := Quaternion(d[x], d[x + 1], d[x + 2], d[x + 3]).normalized().slerp(Quaternion(d[y], d[y + 1], d[y + 2], d[y + 3]).normalized(), u)
		if arms != 0.0 and (k == 7 or k == 11):
			q = Quaternion(Vector3.BACK, arms if k == 7 else -arms) * q
		s.set_bone_pose_rotation(k, q)
