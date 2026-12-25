extends SceneTree
## Turns the raw figures (*.bin) into meshes the phone can load at once, with simpler versions for men who are further away.
## Every point carries its joints as plain numbers: our own shader bends the figures (shaders/crew.gdshaderinc), not the engine.
## godot --headless --path . --script res://tools/make_people.gd [-- head13 head09]
const BONES := Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT  # with four small numbers the engine passes on only the first (4.7, Compatibility)
const EACH := [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TANGENT, Mesh.ARRAY_TEX_UV, Mesh.ARRAY_TEX_UV2, Mesh.ARRAY_COLOR, Mesh.ARRAY_CUSTOM0]
var total := 0
var distant := {}


func _init() -> void:
	var only := OS.get_cmdline_user_args()
	for f in DirAccess.get_files_at("res://people"):
		if not f.ends_with(".bin") or f == "moves.bin":
			continue
		var n := f.get_basename()
		if not only.is_empty() and not only.has(n):
			continue
		_part(n)
	if distant.has("kit"):
		_body()
	print("all together ", total / 1024, " KB")
	quit()


func _keep(m: Resource, n: String) -> void:
	m.resource_name = n
	ResourceSaver.save(m, "res://people/" + n + ".res", ResourceSaver.FLAG_COMPRESS)
	total += FileAccess.get_file_as_bytes("res://people/" + n + ".res").size()


func _mesh(list: Array) -> ArrayMesh:
	var o := ArrayMesh.new()
	for a: Array in list:
		o.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, BONES)
	o.custom_aabb = AABB(Vector3(-70, -2, -60), Vector3(140, 8, 120))        # the men are anywhere on the pitch
	return o


## only the points these triangles need, in their old order
func _slim(a: Array, pick: PackedInt32Array) -> Array:
	var used := {}
	for i in pick:
		used[i] = 0
	var order := PackedInt32Array(used.keys())
	order.sort()
	for k in order.size():
		used[order[k]] = k
	var index := PackedInt32Array()
	index.resize(pick.size())
	for k in pick.size():
		index[k] = used[pick[k]]
	return _order(a, order, index)


func _order(a: Array, order: PackedInt32Array, index: PackedInt32Array) -> Array:
	var b := []
	b.resize(Mesh.ARRAY_MAX)
	b[Mesh.ARRAY_INDEX] = index
	var n: int = a[Mesh.ARRAY_VERTEX].size()
	for k: int in EACH:
		if a[k] == null:
			continue
		var per: int = a[k].size() / n
		var out = a[k].duplicate()
		out.resize(order.size() * per)
		for i in order.size():
			for j in per:
				out[i * per + j] = a[k][order[i] * per + j]
		b[k] = out
	return b


func _part(n: String) -> void:
	var f := People._open(n)
	var h: Dictionary = f[0]
	var body: PackedByteArray = f[1]
	var cut := func(k: String) -> PackedByteArray: return body.slice(int(h[k][0]), int(h[k][0]) + int(h[k][1]))
	var points := int(h.points)
	var c: PackedFloat32Array = cut.call("c").to_float32_array()
	var bones: PackedInt32Array = cut.call("b").to_int32_array()
	var weights: PackedFloat32Array = cut.call("w").to_float32_array()
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	var colour := PackedColorArray()
	colour.resize(points)
	var held := PackedFloat32Array()                                         # joint + strength / 256
	held.resize(points * 4)
	for i in points:
		colour[i] = Color(c[i * 4], c[i * 4 + 1], c[i * 4 + 2], c[i * 4 + 3])
		var left := 255
		var most := 0
		for k in 4:
			var v := int(roundf(weights[i * 4 + k] * 255))
			v = 0 if v < 3 else v
			held[i * 4 + k] = bones[i * 4 + k] + v / 256.0
			left -= v
			if weights[i * 4 + k] > weights[i * 4 + most]:
				most = k
		held[i * 4 + most] += left / 256.0                                      # together exactly one
	a[Mesh.ARRAY_VERTEX] = cut.call("p").to_vector3_array()
	a[Mesh.ARRAY_NORMAL] = cut.call("n").to_vector3_array()
	a[Mesh.ARRAY_TANGENT] = cut.call("t").to_float32_array()
	a[Mesh.ARRAY_TEX_UV] = cut.call("u").to_vector2_array()
	if n in ["kit", "skin", "boots"]:                                        # the place on the cloth in metres
		var v2 := PackedVector2Array()
		v2.resize(points)
		a[Mesh.ARRAY_TEX_UV2] = cut.call("v").to_vector2_array() if h.has("v") else v2
	a[Mesh.ARRAY_COLOR] = colour
	a[Mesh.ARRAY_CUSTOM0] = held
	var index: PackedInt32Array = cut.call("i").to_int32_array()
	var tufts := int(h.get("tufts", 0)) * 3
	var skin := index.slice(0, index.size() - tufts)
	a[Mesh.ARRAY_INDEX] = skin
	# the points that move with an expression come first; what they do goes into a picture
	var facts := {}
	var order := PackedInt32Array()
	if h.has("d"):
		var d: PackedVector3Array = cut.call("d").to_vector3_array()
		var dn: PackedVector3Array = cut.call("dn").to_vector3_array()
		var kinds := d.size() / points
		var rest := PackedInt32Array()
		var used := {}
		for i in skin:
			used[i] = true
		for i in points:
			if not used.has(i):
				continue
			var most := 0.0
			for k in kinds:
				most = maxf(most, d[k * points + i].length())
			if most > 0.00004:
				order.append(i)
			else:
				rest.append(i)
		var moving := order.size()
		var texels := kinds * moving * 2
		var im := PackedFloat32Array()
		var rows := (texels + 255) / 256
		im.resize(256 * rows * 4)
		for k in kinds:
			for i in moving:
				var at := (k * moving + i) * 8
				var p := d[k * points + order[i]]
				var q := dn[k * points + order[i]]
				im[at] = p.x; im[at + 1] = p.y; im[at + 2] = p.z
				im[at + 4] = q.x; im[at + 5] = q.y; im[at + 6] = q.z
		var pic := Image.create_from_data(256, rows, false, Image.FORMAT_RGBAF, im.to_byte_array())
		pic.convert(Image.FORMAT_RGBAH)
		var tex := ImageTexture.create_from_image(pic)
		tex.set_meta("moving", moving)
		tex.set_meta("kinds", kinds)
		_keep(tex, n + "_shapes")
		order.append_array(rest)
		var new_ := PackedInt32Array()
		new_.resize(points)
		for k in order.size():
			new_[order[k]] = k
		var ix := PackedInt32Array()
		ix.resize(skin.size())
		for k in skin.size():
			ix[k] = new_[skin[k]]
		var before := a
		a = _order(before, order, ix)
		if tufts:
			_keep(_mesh([_slim(before, index.slice(index.size() - tufts))]), n + "_tufts")
	elif tufts:
		_keep(_mesh([_slim(a, index.slice(index.size() - tufts))]), n + "_tufts")
	_keep(_mesh([a]), n)
	if n.begins_with("hair"):
		return
	# simpler versions
	var im2 := ImporterMesh.new()
	var plain := []
	plain.resize(Mesh.ARRAY_MAX)
	for k in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TANGENT, Mesh.ARRAY_TEX_UV, Mesh.ARRAY_COLOR, Mesh.ARRAY_INDEX]:
		plain[k] = a[k]
	im2.add_surface(Mesh.PRIMITIVE_TRIANGLES, plain)
	im2.generate_lods(25.0, 60.0, [])
	var all: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	var mid := all
	var far := all
	for l in im2.get_surface_lod_count(0):
		var x := im2.get_surface_lod_indices(0, l)
		if x.size() < mid.size() and x.size() >= all.size() * 0.42:
			mid = x
		if x.size() < far.size() and x.size() >= all.size() * 0.2:
			far = x
	if h.has("j"):                                                           # made by hand: the coarser cuts of the cloth
		mid = cut.call("j").to_int32_array()
		far = cut.call("f").to_int32_array()
	if not n.begins_with("head"):                                            # same points, fewer triangles: the expressions still fit
		var m2 := a.duplicate()
		m2[Mesh.ARRAY_INDEX] = mid
		_keep(_mesh([m2 if not h.has("j") else _slim(a, mid)]), n + "_mid")
		distant[n] = _slim(a, far)
	else:
		_keep(_mesh([_slim(a, far)]), n + "_far")
	print(n, " points ", a[Mesh.ARRAY_VERTEX].size(), ", faces ", all.size() / 3, " / ", mid.size() / 3, " / ", far.size() / 3)


## kit, skin and boots of the simplest version in one mesh
func _body() -> void:
	var o := []
	o.resize(Mesh.ARRAY_MAX)
	var from := 0
	for n in ["kit", "skin", "boots"]:
		var a: Array = distant[n]
		if n == "skin":
			for i in a[Mesh.ARRAY_COLOR].size():
				a[Mesh.ARRAY_COLOR][i].g = .6
		var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX].duplicate()
		for i in ix.size():
			ix[i] += from
		from += a[Mesh.ARRAY_VERTEX].size()
		for k: int in EACH + [Mesh.ARRAY_INDEX]:
			var more = ix if k == Mesh.ARRAY_INDEX else a[k]
			if o[k] == null:
				o[k] = more.duplicate()
			else:
				o[k].append_array(more)
	_keep(_mesh([o]), "body_far")
	print("body_far points ", from, ", faces ", o[Mesh.ARRAY_INDEX].size() / 3)
