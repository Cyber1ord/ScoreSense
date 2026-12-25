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


## One part of a man (made by tools/make_people.gd)
static func mesh(name: String) -> ArrayMesh:
	if not _meshes.has(name):
		_meshes[name] = load(DIR + name + ".res")
	return _meshes[name]


## what the expressions of a head do to its points (or closed and open hands), as a picture
static func shapes(name: String) -> Texture2D:
	return mesh_like(name + "_shapes")


static func mesh_like(name: String) -> Resource:
	if not _meshes.has(name):
		_meshes[name] = load(DIR + name + ".res")
	return _meshes[name]


static func moves() -> Dictionary:
	if _moves.is_empty():
		var f := _open("moves")
		_moves = {"head": f[0], "data": (f[1] as PackedByteArray).to_float32_array()}
	return _moves


static func bones() -> Dictionary:
	if _bones.is_empty():
		_bones = JSON.parse_string(FileAccess.get_file_as_string(DIR + "bones.json"))
	return _bones


## the 22 joints: whose child each one is, where it lies in the figure as it was made
static var _parents := PackedInt32Array()
static var _places := PackedVector3Array()


static func parents() -> PackedInt32Array:
	if _parents.is_empty():
		for x in bones().parents:
			_parents.append(int(x))
		for x: Array in bones().bind:
			_places.append(Vector3(x[0], x[1], x[2]))
	return _parents


static func places() -> PackedVector3Array:
	parents()
	return _places


## a man held still in the middle of a movement (data/poses.json): sprint, shot, header … Gives the hips; the 22 turns go into q
static var _poses := {}


static func still(q: Array[Quaternion], name: String) -> Vector3:
	if _poses.is_empty():
		_poses = JSON.parse_string(FileAccess.get_file_as_string("res://data/poses.json"))
	var a: Array = _poses[name]
	q.resize(22)
	for k in 22:
		q[k] = Quaternion(a[3 + k * 4], a[4 + k * 4], a[5 + k * 4], a[6 + k * 4]).normalized()
	return Vector3(a[0], a[1], a[2])


## a calm movement for the men in the menus (data/idle.bin): stand, wait, breathe, look, stretch, clap, cheer, cross
static var _idle := {}


## gives the hips; the 22 turns go into q
static func idle(q: Array[Quaternion], clip: String, t: float, arms := 0.05, palms := 0.0) -> Vector3:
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
	q.resize(22)
	for k in 22:
		var x := a + 3 + k * 4
		var y := b + 3 + k * 4
		q[k] = Quaternion(d[x], d[x + 1], d[x + 2], d[x + 3]).normalized().slerp(Quaternion(d[y], d[y + 1], d[y + 2], d[y + 3]).normalized(), u)
		if arms != 0.0 and (k == 7 or k == 11):
			q[k] = Quaternion(Vector3.BACK, arms if k == 7 else -arms) * q[k]
		elif palms != 0.0 and (k == 8 or k == 9 or k == 12 or k == 13):       # the palms turn to the thighs: half in the forearm, half in the wrist
			var left := k < 10
			q[k] = q[k] * Quaternion((places()[9 if left else 13] - places()[8 if left else 12]).normalized(), palms * (.5 if left else -.5))
	return Vector3(d[a], d[a + 1], d[a + 2]).lerp(Vector3(d[b], d[b + 1], d[b + 2]), u)
