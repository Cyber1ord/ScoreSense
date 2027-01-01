extends SceneTree
## Figures for the TV camera, where a man is a hundred dots tall, and figures that only throw a shadow. Made from the simplest ones make_people.gd has made.
## A phone pays for every triangle, however small, and twice when it has a shadow: this is what keeps the match smooth when the phone is warm.
## godot --headless --path . --script res://tools/make_light.gd
const BONES := Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
const EACH := [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TANGENT, Mesh.ARRAY_TEX_UV, Mesh.ARRAY_TEX_UV2, Mesh.ARRAY_COLOR, Mesh.ARRAY_CUSTOM0]


func _init() -> void:
	var body := People.mesh("body_far").surface_get_arrays(0)
	# skin, cloth and boots each on their own: fingers must not eat the triangles of the shorts, and skin under cloth is not needed at all
	_keep(_one(_one(_few(_only(body, 0), 250), _few(_only(body, 1), 680)), _few(_only(body, 2), 90)), "body_tiny")
	for k in 54:
		var n := "head%02d" % k
		if ResourceLoader.exists("res://people/%s_far.res" % n):
			if k > 23:                                                       # finer heads: from the stand they need no more than the others
				_keep(_few(People.mesh(n + "_far").surface_get_arrays(0), 820), n + "_far")
			_keep(_few(People.mesh(n + "_far").surface_get_arrays(0), 190), n + "_tiny")
	_keep(_one(_one(_only(body, 0), _only(body, 1)), _only(body, 2)), "body_seen")
	var both := _one(body, People.mesh("head00_far").surface_get_arrays(0))
	_keep(both, "cast_near")
	_keep(_few(_weld(both), 480), "cast_far")
	quit()


## what = 0 the bare skin that shows, 1 the cloth, 2 the boots
func _only(a: Array, what: int) -> Array:
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var c: PackedColorArray = a[Mesh.ARRAY_COLOR]
	var ix := PackedInt32Array()
	var old: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	for t in old.size() / 3:
		var hid := 0
		var part := roundi(c[old[t * 3]].g * 10.0)
		if (0 if part == 0 or part == 6 else 2 if part == 5 else 1) != what:
			continue
		if what == 0:
			for k in 3:
				var p := v[old[t * 3 + k]]
				var along := (absf(p.x) - .2104) * 2.521 - (p.y - 1.4281) * 2.429
				hid += int(along < .70 if absf(p.x) > .25 and p.y > .9 else p.y > .600)
		if hid < 3:
			ix.append_array([old[t * 3], old[t * 3 + 1], old[t * 3 + 2]])
	var b := _slim(a, ix)
	var nn: PackedVector3Array = b[Mesh.ARRAY_NORMAL]
	var vv: PackedVector3Array = b[Mesh.ARRAY_VERTEX]
	for i in vv.size():                                                      # so few triangles cut corners: skin a little in, the edge of the shorts a little out
		var p := vv[i]
		var leg := absf(p.x) < .25
		if what == 0:
			vv[i] -= nn[i] * (.016 * smoothstep(.560, .600, p.y) + .010 * (1.0 - smoothstep(.435, .455, p.y)) if leg and p.y < .9 else 0.0)
		elif what == 1 and leg:
			vv[i] += nn[i] * .008 * (1.0 - smoothstep(.60, .72, p.y)) * smoothstep(.50, .55, p.y)
	b[Mesh.ARRAY_VERTEX] = vv
	return b


## body and head in one piece
func _one(a: Array, b: Array) -> Array:
	var o := []
	o.resize(Mesh.ARRAY_MAX)
	var n: int = a[Mesh.ARRAY_VERTEX].size()
	for k: int in EACH:
		if a[k] != null and b[k] != null:
			o[k] = a[k].duplicate()
			o[k].append_array(b[k])
	var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX].duplicate()
	for i: int in b[Mesh.ARRAY_INDEX]:
		ix.append(i + n)
	o[Mesh.ARRAY_INDEX] = ix
	return o


## a shadow has no colours: points at the same place are one point, so that much more can go
func _weld(a: Array) -> Array:
	var seen := {}
	var to := PackedInt32Array()
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	to.resize(v.size())
	for i in v.size():
		var key := v[i].snappedf(.004)
		if not seen.has(key):
			seen[key] = i
		to[i] = seen[key]
	var b := a.duplicate()
	var ix := PackedInt32Array()
	var old: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	for t in old.size() / 3:
		var x := to[old[t * 3]]
		var y := to[old[t * 3 + 1]]
		var z := to[old[t * 3 + 2]]
		if x != y and y != z and x != z:
			ix.append_array([x, y, z])
	b[Mesh.ARRAY_INDEX] = ix
	return _slim(b, ix)


## the same figure with about so many triangles
func _few(a: Array, want: int) -> Array:
	var now_: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	var best := now_
	var out := a
	for turn in 6:                                                           # it stops early at a rough edge: what is left goes in once more
		var st := SurfaceTool.new()
		var plain := []
		plain.resize(Mesh.ARRAY_MAX)
		plain[Mesh.ARRAY_VERTEX] = out[Mesh.ARRAY_VERTEX]
		plain[Mesh.ARRAY_NORMAL] = out[Mesh.ARRAY_NORMAL]
		plain[Mesh.ARRAY_INDEX] = out[Mesh.ARRAY_INDEX]
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, plain)
		st.create_from(m, 0)
		var x := st.generate_lod(1.0, want * 3)
		if x.is_empty() or x.size() >= best.size():
			break
		best = x
		out = _slim(out, x)
		if x.size() <= want * 3.15:
			break
	return out


func _slim(a: Array, pick: PackedInt32Array) -> Array:
	var used := {}
	for i in pick:
		used[i] = 0
	var order := PackedInt32Array(used.keys())
	order.sort()
	for k in order.size():
		used[order[k]] = k
	var index := PackedInt32Array()
	for i in pick:
		index.append(used[i])
	var b := []
	b.resize(Mesh.ARRAY_MAX)
	var n: int = a[Mesh.ARRAY_VERTEX].size()
	for k: int in EACH:
		if a[k] == null:
			continue
		var each: int = a[k].size() / n
		var c = a[k].duplicate()
		c.resize(order.size() * each)
		for i in order.size():
			for j in each:
				c[i * each + j] = a[k][order[i] * each + j]
		b[k] = c
	b[Mesh.ARRAY_INDEX] = index
	return b


func _keep(a: Array, n: String) -> void:
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, BONES)
	m.custom_aabb = AABB(Vector3(-70, -2, -60), Vector3(140, 8, 120))
	m.resource_name = n
	ResourceSaver.save(m, "res://people/" + n + ".res", ResourceSaver.FLAG_COMPRESS)
	print(n, " points ", a[Mesh.ARRAY_VERTEX].size(), " faces ", a[Mesh.ARRAY_INDEX].size() / 3)
