extends SceneTree
## Turns the raw figures (*.bin) into meshes the phone can load at once, with simpler versions for far away.
## godot --headless --path . --script res://tools/make_people.gd


func _init() -> void:
	var total := 0
	for f in DirAccess.get_files_at("res://people"):
		if not f.ends_with(".bin") or f == "moves.bin":
			continue
		var n := f.get_basename()
		var only := OS.get_cmdline_user_args()                               # -- head13 head09: only these
		if not only.is_empty() and not only.has(n):
			continue
		var m := People.raw(n)
		var im := ImporterMesh.new()
		im.set_blend_shape_mode(m.blend_shape_mode)
		for s in m.get_blend_shape_count():
			im.add_blend_shape(m.get_blend_shape_name(s))
		for s in m.get_surface_count():
			var a := m.surface_get_arrays(s)
			im.add_surface(Mesh.PRIMITIVE_TRIANGLES, a, m.surface_get_blend_shape_arrays(s))
		if not n.begins_with("hair"):
			im.generate_lods(25.0, 60.0, [])
		var o := im.get_mesh()
		o.custom_aabb = m.custom_aabb
		o.resource_name = n
		ResourceSaver.save(o, "res://people/" + n + ".res", ResourceSaver.FLAG_COMPRESS)
		var lods := []
		for s in im.get_surface_count():
			for l in im.get_surface_lod_count(s):
				lods.append(im.get_surface_lod_indices(s, l).size() / 3)
		total += FileAccess.get_file_as_bytes("res://people/" + n + ".res").size()
		if not n.begins_with("hair"):
			total += far(n, im, m)
		if n in ["kit", "skin", "boots", "head00", "head01", "hair00"]:
			print(n, " faces ", m.surface_get_arrays(0)[Mesh.ARRAY_INDEX].size() / 3, " simpler ", lods)
	print("all together ", total / 1024, " KB")
	quit()


## The same part for a man who is small in the picture: a quarter of the faces, only the points they need, no expressions.
## The phone moves every point of every man in every picture, so this is where most of its time goes.
func far(n: String, im: ImporterMesh, m: ArrayMesh) -> int:
	var a := m.surface_get_arrays(0)
	var all: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	var pick := all
	for l in im.get_surface_lod_count(0):
		var x := im.get_surface_lod_indices(0, l)
		if x.size() < pick.size() and x.size() >= all.size() * 0.2:
			pick = x
	var new_ := {}
	var order := PackedInt32Array()
	var index := PackedInt32Array()
	for i in pick:
		if not new_.has(i):
			new_[i] = order.size()
			order.append(i)
		index.append(new_[i])
	var b := []
	b.resize(Mesh.ARRAY_MAX)
	b[Mesh.ARRAY_INDEX] = index
	for k in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TANGENT, Mesh.ARRAY_TEX_UV, Mesh.ARRAY_COLOR, Mesh.ARRAY_BONES, Mesh.ARRAY_WEIGHTS]:
		var per: int = a[k].size() / a[Mesh.ARRAY_VERTEX].size()
		var out = a[k].duplicate()
		out.resize(order.size() * per)
		for i in order.size():
			for j in per:
				out[i * per + j] = a[k][order[i] * per + j]
		b[k] = out
	var o := ArrayMesh.new()
	o.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, b)
	o.custom_aabb = m.custom_aabb
	o.resource_name = n + "_far"
	ResourceSaver.save(o, "res://people/" + n + "_far.res", ResourceSaver.FLAG_COMPRESS)
	print(n, " far: points ", a[Mesh.ARRAY_VERTEX].size(), " to ", order.size(), ", faces ", all.size() / 3, " to ", index.size() / 3)
	return FileAccess.get_file_as_bytes("res://people/" + n + "_far.res").size()
