extends SceneTree
## Turns the raw figures (*.bin) into meshes the phone can load at once, with simpler versions for far away.
## godot --headless --path . --script res://tools/make_people.gd


func _init() -> void:
	var total := 0
	for f in DirAccess.get_files_at("res://people"):
		if not f.ends_with(".bin") or f == "moves.bin":
			continue
		var n := f.get_basename()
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
		if n in ["kit", "skin", "boots", "head00", "head01", "hair00"]:
			print(n, " faces ", m.surface_get_arrays(0)[Mesh.ARRAY_INDEX].size() / 3, " simpler ", lods)
	print("all together ", total / 1024, " KB")
	quit()
