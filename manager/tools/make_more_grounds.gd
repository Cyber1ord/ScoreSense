extends "res://tools/make_ground.gd"
## Three more grounds beside the big bowl, each in a folder of its own. Same pieces, same crowd, other stands.
## godot --path . --rendering-method gl_compatibility --script res://tools/make_more_grounds.gd   (not headless: the crowd would be lost)
## ring: one tier all around. box: four stands, open corners, the long ones with two tiers, masts in the corners. field: low stands for a small club, a roof only over the far one.
const KIND := {
	"ring": {"corners": true, "ends": [{"d": .5, "y": 1.7, "rows": 24, "deep": .86, "up": .60, "light": [.86, .38], "way": [8, 12]}], "sides": [{"d": .5, "y": 1.7, "rows": 24, "deep": .86, "up": .60, "light": [.86, .38], "way": [8, 12]}],
		"roof_sides": [21.6, 21.5, 5.0, 20.0], "roof_ends": [21.6, 21.5, 5.0, 20.0], "masts": false},
	"box": {"corners": false, "ends": [{"d": .5, "y": 1.5, "rows": 18, "deep": .84, "up": .50, "light": [.86, .5], "way": [6, 10]}],
		"sides": [{"d": .5, "y": 1.5, "rows": 14, "deep": .84, "up": .50, "light": [.86, .55], "way": [5, 9]}, {"d": 12.6, "y": 11.4, "rows": 13, "deep": .84, "up": .72, "light": [.62, .30], "way": [3, 6]}],
		"roof_sides": [24.2, 25.4, 4.5, 23.6], "roof_ends": [16.2, 15.2, 4.0, 13.6], "masts": true},
	"field": {"corners": false, "ends": [{"d": .8, "y": .5, "rows": 5, "deep": .72, "up": .34, "light": [.80, .62], "way": [9, 9]}],
		"sides": [{"d": .8, "y": 1.1, "rows": 10, "deep": .80, "up": .42, "light": [.84, .56], "way": [4, 8]}], "roof_sides": [9.6, 8.6, 2.2, 7.6], "roof_ends": [], "masts": true}}
var to := ""


func _init() -> void:
	for k: String in KIND:
		to = "res://ground/%s/" % k
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(to))
		part.clear()
		seed_ = 20 + k.length()
		for o in [[0, -1], [1, 0], [0, 1], [-1, 0]]:
			var ox := float(o[0])
			var oz := float(o[1])
			var far := LX if ox else LZ
			var full := (LZ if ox else LX) - ROUND
			var c: Dictionary = KIND[k]
			for r in ([false, true] if c.corners else [false]):
				# without corners a stand is as long as the pitch and a little more; a small one is shorter
				part.append({"round": r, "ox": ox, "oz": oz, "ax": -oz, "az": ox, "far": far, "half": full if c.corners else full + (3.4 if k == "box" else -2.0 if ox else -14.0),
					"tiers": c.ends if ox or r and false else c.sides, "roof": [] if k == "field" and oz >= 0 else c.roof_ends if ox else c.roof_sides, "no": part.size()})
		stands(k, KIND[k])
		crowd_(k)
	backdrop()
	quit()


func _point(p: Dictionary, u: float, d: float, y: float) -> Vector3:
	var o := at(p, u, d)
	return Vector3(o[0], y, o[1])


## a strip along one part
func strip(to_: Pieces, p: Dictionary, d0: float, y0: float, d1: float, y1: float, metres: float, v0: float, v1: float, low, high, run := 0.0) -> void:
	var n := 9 if p.round else 4
	var l := long(p, d0)
	for j in n:
		var a := float(j) / n
		var b := float(j + 1) / n
		to_.add(_point(p, a, d0, y0), _point(p, b, d0, y0), _point(p, b, d1, y1), _point(p, a, d1, y1), (run + a * l) / metres, (run + b * l) / metres, v0, v1, low, high)


func stands(kind: String, c: Dictionary) -> void:
	var seats := Pieces.new(self)
	var plain := Pieces.new(self)
	var roof := Pieces.new(self)
	var hung := Pieces.new(self)
	var run := 0.0
	for p in part:
		for t: Dictionary in p.tiers:
			var high: bool = t.d > 9
			strip(seats, p, t.d, t.y, t.d + t.rows * t.deep, t.y + t.rows * t.up, 2.3, 0, t.rows, t.light[0] * .3, t.light[1] * .24, run)
			strip(plain, p, t.d - .06, t.y - 1.0 if high else 0.0, t.d - .06, t.y + .86, 9, 0, 1, .012 if high else .02, .02 if high else .05)
			var from := stairs(p, t, 0)
			var end := stairs(p, t, t.rows)
			for n in from.size():
				var pt := func(row: float, side: float) -> Vector3:
					var d: float = t.d + row * t.deep
					var q := at(p, (from[n] + (end[n] - from[n]) * row / t.rows + side) / long(p, d), d)
					return Vector3(q[0], t.y + row * t.up + .05, q[1])
				for k in t.rows:
					var s := lit(t, k) * .17
					plain.add(pt.call(k, -.6), pt.call(k, .6), pt.call(k + .5, .6), pt.call(k + .5, -.6), 0, 1, 0, 1, s * .45, s * .45)
					plain.add(pt.call(k + .5, -.6), pt.call(k + .5, .6), pt.call(k + 1, .6), pt.call(k + 1, -.6), 0, 1, 0, 1, s, s)
			if not p.round and not c.corners:                                     # what one sees of a stand from its side, both ways round
				for u: float in [0.0, 1.0]:
					var a := _point(p, u, t.d, 0)
					var b := _point(p, u, t.d + t.rows * t.deep, 0)
					var c_ := _point(p, u, t.d + t.rows * t.deep, t.y + t.rows * t.up)
					var d_ := _point(p, u, t.d, t.y)
					plain.add(a, b, c_, d_, 0, 1, 0, 1, .045, .085)
					plain.add(b, a, d_, c_, 0, 1, 0, 1, .045, .085)
		var last: Dictionary = p.tiers[-1]
		var back: float = last.d + last.rows * last.deep
		var top: float = last.y + last.rows * last.up
		if p.roof:
			var r: Array = p.roof
			strip(plain, p, back + .2, top, back + .2, r[1] + .1, 9, 0, 1, .016, .010)     # the wall behind the last row
			strip(roof, p, r[0], r[1], r[2], r[3], 9, 0, 1, .03, .2, run)
			strip(plain, p, r[2], r[3], r[2], r[3] + (1.1 if kind != "field" else .5), 9, 0, 1, .1, .16)
			if not c.corners:                                                 # the side of the roof, and glass at the side of the stand
				for u: float in [0.0, 1.0]:
					for way: Array in [[0, 1], [1, 0]]:
						var e := [_point(p, u, r[2], r[3]), _point(p, u, r[0], r[1])]
						plain.add(e[way[0]], e[way[1]], e[way[1]] + Vector3.UP * .7, e[way[0]] + Vector3.UP * .7, 0, 1, 0, 1, .09, .12)
		else:
			strip(plain, p, back + .1, top, back + .1, top + 1.1, 9, 0, 1, .06, .10)
		run += long(p, .5)
		# banners along the front wall
		var n := 6 if p.round else 4 if kind != "field" else 2
		for i in n:
			if kind == "field" and i % 2 == 1 and p.ox == 0:
				continue
			var l := long(p, .36)
			hung.add(_point(p, float(i) / n, p.tiers[0].d - .14, .5 if kind == "field" else 1.2), _point(p, float(i + 1) / n, p.tiers[0].d - .14, .5 if kind == "field" else 1.2), _point(p, float(i + 1) / n, p.tiers[0].d - .14, 1.4 if kind == "field" else 2.3), _point(p, float(i) / n, p.tiers[0].d - .14, 1.4 if kind == "field" else 2.3), i * l / n / 38 + p.no * .31, (i + 1) * l / n / 38 + p.no * .31, 0.0 if p.ox > 0 else .5, .5 if p.ox > 0 else 1.0, .26, .3)
	# the light boards are the same everywhere
	var boards := Pieces.new(self)
	var o := [[-54.2, -38.6], [54.2, -38.6], [57.2, -35.6], [57.2, 35.6], [54.2, 38.6], [-54.2, 38.6], [-57.2, 35.6], [-57.2, -35.6]]
	for i in 8:
		var a: Array = o[i]
		var b: Array = o[(i + 1) % 8]
		var pt := func(q: Array, y: float) -> Vector3: return Vector3(q[0], y, q[1])
		var out := func(q: Array) -> Array: return [q[0] * 1.0035, q[1] * 1.005]
		boards.add(pt.call(a, .04), pt.call(b, .04), pt.call(b, .98), pt.call(a, .98), 0, Vector2(b[0] - a[0], b[1] - a[1]).length() / 40, .75, 1, .92, .92)
		plain.add(pt.call(a, .98), pt.call(b, .98), pt.call(out.call(b), .98), pt.call(out.call(a), .98), 0, 1, 0, 1, .07, .07)
		plain.add(pt.call(out.call(b), 0), pt.call(out.call(a), 0), pt.call(out.call(a), .98), pt.call(out.call(b), .98), 0, 1, 0, 1, .022, .05)
	# lamps: along the roof, or on a mast in each corner
	var lamps := Pieces.new(self)
	var glow := PackedVector3Array()
	if c.masts:
		var high := 34.0 if kind == "box" else 21.0
		for sx: float in [-1.0, 1.0]:
			for sz: float in [-1.0, 1.0]:
				var foot := Vector3(sx * (LX + 6), 0, sz * (LZ + 6))
				var way := Vector3(-sx * .8, 0, -sz * .6).normalized()
				var side := Vector3(-way.z, 0, way.x)
				for q: Array in [[side, way], [way, -side], [-side, -way], [-way, side]]:     # a square pole
					var r := .42
					plain.add(foot + (q[0] * -r + q[1] * r), foot + (q[0] * r + q[1] * r), foot + (q[0] * r * .5 + q[1] * r * .5) + Vector3.UP * high, foot + (q[0] * -r * .5 + q[1] * r * .5) + Vector3.UP * high, 0, 1, 0, 1, .10, .16)
				var m := foot + Vector3.UP * high + way * .3
				var w := 3.6 if kind == "box" else 2.2
				var t := 4.6 if kind == "box" else 2.0
				lamps.add(m + side * w, m - side * w, m - side * w + Vector3.UP * t - way * .5, m + side * w + Vector3.UP * t - way * .5, 0, 1, 0, 1, 2.6, 2.6)
				lamps.add(m - side * w, m + side * w, m + side * w + Vector3.UP * t - way * .5, m - side * w + Vector3.UP * t - way * .5, 0, .01, 0, .01, .05, .05)
				glow.append(m + Vector3.UP * t * .5)
				if kind == "box":
					glow.append(m + Vector3.UP * t * .5 + side * 2.0)
	else:
		for p in part:
			var n := 1 if p.round else (5 if p.oz else 3)
			for i in n:
				var q := at(p, (i + .5) / n, p.roof[2] - .3)
				var pt := func(s: float, y: float) -> Vector3: return Vector3(q[0] - q[3] * s, y, q[1] + q[2] * s)
				lamps.add(pt.call(-3.0, p.roof[3] - .2), pt.call(3.0, p.roof[3] - .2), pt.call(3.0, p.roof[3] + 1.2), pt.call(-3.0, p.roof[3] + 1.2), 0, 1, 0, 1, 2.6, 2.6)
				glow.append(Vector3(q[0], p.roof[3] + .5, q[1]))
	var halo := MultiMesh.new()
	halo.transform_format = MultiMesh.TRANSFORM_3D
	halo.use_custom_data = true
	halo.mesh = _quad(-1, -1, 1, 1)
	halo.instance_count = glow.size() + 14
	for i in halo.instance_count:
		halo.set_instance_transform(i, Transform3D(Basis(), glow[i] if i < glow.size() else Vector3(0, -9, 0)))
		halo.set_instance_custom_data(i, Color(17 if i < glow.size() else 0, 0, 0, 0))
	ResourceSaver.save(halo, to + "halo.res", ResourceSaver.FLAG_COMPRESS)
	# the big screen: in the far corners, on legs; a small ground has a little one behind a goal
	var screens := Pieces.new(self)
	for sx: float in ([-1.0, 1.0] if kind != "field" else [1.0]):
		var m := Vector3(sx * (LX + 3), 0, -(LZ + 3)) if kind != "field" else Vector3(LX + 9, 0, -14)
		var way := Vector3(-sx * .72, 0, .69) if kind != "field" else Vector3(-1, 0, 0)
		var side := Vector3(-way.z, 0, way.x)
		var y := {"ring": 21.8, "box": 9.0, "field": 5.0}[kind] as float
		var w := {"ring": 7.4, "box": 6.2, "field": 3.4}[kind] as float
		if kind == "ring":
			m = Vector3(sx * (LX + 5), 0, -(LZ + 5))
		screens.add(m - side * (w + .4) - way * .1 + Vector3.UP * (y - .4), m + side * (w + .4) - way * .1 + Vector3.UP * (y - .4), m + side * (w + .4) - way * .1 + Vector3.UP * (y + w + .4), m - side * (w + .4) - way * .1 + Vector3.UP * (y + w + .4), .001, .002, .001, .002, .2, .2)
		screens.add(m - side * w + Vector3.UP * y, m + side * w + Vector3.UP * y, m + side * w + Vector3.UP * (y + w), m - side * w + Vector3.UP * (y + w), 0, 1, 0, 1, 1.0, 1.0)
		if kind != "ring":
			for s: float in [-.7, .7]:
				var q := m + side * w * s - way * .3
				plain.add(q - side * .3, q + side * .3, q + side * .3 + Vector3.UP * y, q - side * .3 + Vector3.UP * y, 0, 1, 0, 1, .05, .08)
	_store(seats, "seats", true)
	_store(plain, "walls", true)
	_store(roof, "roof", false)
	_store(hung, "banners", true)
	_store(boards, "boards", true)
	_store(lamps, "lamps", false)
	_store(screens, "screens", false)


func _store(p: Pieces, name_: String, two: bool) -> void:
	if two:
		p.split("%s/%s" % [to.get_slice("/", 3), name_])
	else:
		p.save("%s/%s" % [to.get_slice("/", 3), name_])


## the same people on other stands; nine lists as in the bowl, so that the view can leave out who is behind the camera
func crowd_(kind: String) -> void:
	var places := []
	for i in 9:
		places.append([])
	for p in part:
		var k: int = p.no if KIND[kind].corners else p.no * 2
		for t in p.tiers:
			for r in t.rows:
				var d: float = t.d + (r + .5) * t.deep
				var l := long(p, d)
				var n := floori(l / (.64 if t.d > 9 else .56 if kind != "field" else .62))
				var steps := stairs(p, t, r + .5)
				for i in n:
					var m: float = (i + .5 + (r % 2) * .35 + rn(-.14, .14)) * l / n
					if dice() < (.045 if kind != "field" else .22) or steps.any(func(s): return absf(m - s) < .82):
						continue
					var q := at(p, m / l, d)
					var guest: bool = q[0] > (45 if kind == "ring" else 58) and q[1] < 3
					var own := dice() < (.74 if guest else .56)
					places[k].append([Vector3(q[0], t.y + r * t.up, q[1]), lit(t, r), floori(dice() * 16), dice(), ((4 if guest else 0) + floori(dice() * 4)) if own else 8 + floori(dice() * 7), 1 if guest else 0])
	for i in (range(-4, 5) if kind != "field" else [-3, 0, 3]):
		places[8].append([Vector3(i * 12.4 + rn(-2, 2), -.6, -39.2), .95, floori(dice() * 16), dice(), 15, 2])
	for s in [1, -1]:
		for z in ([-19, -11, -6, 6, 11, 19] if kind != "field" else [-9, 9]):
			places[8].append([Vector3(s * 57.9, -.6, z + rn(-1, 1)), .95, floori(dice() * 16), dice(), 15, 2])
	var quad := _quad(-.5, 0, .5, 1)
	var all := 0
	for k in 9:
		var l: Array = places[k]
		for x in l:
			x.append((0.0 if dice() < .5 else 100.0) + x[0].y)
		l.sort_custom(func(a, b): return a[6] < b[6])
		var m := MultiMesh.new()
		m.transform_format = MultiMesh.TRANSFORM_3D
		m.use_custom_data = true
		m.mesh = quad
		m.instance_count = l.size()
		var half := 0
		var box := AABB(l[0][0], Vector3.ZERO) if l else AABB(Vector3.ZERO, Vector3.ONE)
		for i in l.size():
			m.set_instance_transform(i, Transform3D(Basis(), l[i][0]))
			m.set_instance_custom_data(i, Color(l[i][2], l[i][3], l[i][4], l[i][5] + l[i][1] * .9))
			box = box.expand(l[i][0])
			half += 1 if l[i][6] < 90 else 0
		m.custom_aabb = box.grow(2.5)
		m.set_meta("half", half)
		ResourceSaver.save(m, to + "crowd%d.res" % k, ResourceSaver.FLAG_COMPRESS)
		all += l.size()
	print(kind, ": people ", all)
	var spots := []
	for k in 8:
		for i in (3 if kind == "field" else 6) if places[k].size() > 20 else 0:
			spots.append(places[k][floori(dice() * places[k].size())])
	var f := MultiMesh.new()
	f.transform_format = MultiMesh.TRANSFORM_3D
	f.use_custom_data = true
	f.mesh = _quad(0, 0, 1, 1, 8)
	f.instance_count = spots.size()
	for i in spots.size():
		f.set_instance_transform(i, Transform3D(Basis(), spots[i][0]))
		f.set_instance_custom_data(i, Color(dice(), spots[i][5], spots[i][1] * .9, 0))
	f.custom_aabb = AABB(Vector3(-100, -5, -100), Vector3(200, 60, 200))
	ResourceSaver.save(f, to + "flags.res", ResourceSaver.FLAG_COMPRESS)


## what stands behind the low stands: the ground outside, and trees and houses all around
func backdrop() -> void:
	var land := Pieces.new(self)
	var r := 190.0
	land.add(Vector3(-r, -.06, r), Vector3(r, -.06, r), Vector3(r, -.06, -r), Vector3(-r, -.06, -r), 0, 1, 0, 1, [.030, .038, .026], [.030, .038, .026])
	land.save("land")
	var ring := Pieces.new(self)
	var n := 48
	for i in n:
		var a := TAU * i / n
		var b := TAU * (i + 1) / n
		var p := func(g: float, y: float) -> Vector3: return Vector3(sin(g) * 150, y, -cos(g) * 122)
		ring.add(p.call(a, -1), p.call(b, -1), p.call(b, 27), p.call(a, 27), i * 3.0 / n, (i + 1) * 3.0 / n, .02, .97, .16, .20)
	ring.save("town")
