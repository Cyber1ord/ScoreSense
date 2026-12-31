extends SceneTree
## Deals the looks out: in every club the men from the best to the last, each takes the one of his sixteen looks that is least like those the others have. Writes data/dealt.bin.
## Godot --headless --path . --script res://tools/deal_looks.gd
static func alike(a: Array, b: Array) -> float:
	var x := 0.0
	x += 3.0 if a[0] == b[0] else 0.0                                         # the same head
	x += 2.0 if a[1] == b[1] and absi(a[2] - b[2]) < 2 else 0.0              # hair of the same cut
	x += 1.2 if a[3] == b[3] else .3 if absi(a[3] - b[3]) == 1 else 0.0      # skin
	x += 1.2 if a[4] == b[4] else 0.0                                        # colour of the hair
	x += .8 if (a[5] > 1) == (b[5] > 1) else 0.0                             # beard
	x += 5.0 if a[0] == b[0] and a[1] == b[1] and a[4] == b[4] else 0.0      # head and hair both: twins
	x += .6 if a[6] == b[6] else 0.0                                         # what he wears
	return x


static func signs(o: Dictionary) -> Array:
	return [o.head, o.cut, Looks.FULL.find(o.full), o.skin, o.key, o.beards, o.extra]


func _init() -> void:
	var w := World.fresh(1)
	Looks._dealt[-1] = 0
	var ids := PackedInt32Array()
	var which := PackedByteArray()
	var teams: Array = w.clubs.map(func(c): return c.men) + [w.free]
	for men: Array in teams:
		var some := men.duplicate()
		some.sort_custom(func(a, b): return a.rating > b.rating)
		var there := []
		for i in some.size():
			var best := 0
			var least := 1e9
			var his := []
			for k in 16:
				var s := signs(Looks.of(some[i], w, k))
				var sum := k * .001 + (6.0 if s[6] & 4 and there.any(func(q): return q[6] & 4) else 0.0) + (2.0 if s[6] & 4 else 0.0)  # one band around a head is a sign, five are a uniform
				for j in there.size():
					var x := alike(s, there[j])
					sum += x * x * x * (1.0 if j < 16 else .35)
				if sum < least:
					least = sum
					best = k
					his = s
			there.append(his)
			ids.append(some[i].id)
			which.append(best)
	var f := FileAccess.open("res://data/dealt.bin", FileAccess.WRITE)
	f.store_32(ids.size())
	f.store_buffer(ids.to_byte_array())
	f.store_buffer(which)
	print(ids.size(), " men")
	quit()
