class_name League extends RefCounted
var i := 0
var code := ""
var name := ""
var land := ""
var level := 1
var start := PackedInt32Array([8, 15])                                       # month and day of the first weekend
var end := PackedInt32Array([5, 23])
var up := 0
var down := 0
var rich := 1.0
var clubs := PackedInt32Array()
var games: Array[PackedInt32Array] = []                                      # day, home, away, goals home, goals away (-1 = to come), in order of days
var next := 0                                                                # the first match that is still to come
var over := false
var years := []                                                              # champions: [year, club]


func table(world: World) -> Array[Club]:
	var t: Array[Club] = []
	for c in clubs:
		t.append(world.clubs[c])
	t.sort_custom(League.better)
	return t


static func better(a: Club, b: Club) -> bool:
	if a.row[6] != b.row[6]:
		return a.row[6] > b.row[6]
	var x := a.row[4] - a.row[5]
	var y := b.row[4] - b.row[5]
	if x != y:
		return x > y
	if a.row[4] != b.row[4]:
		return a.row[4] > b.row[4]
	return a.name < b.name


func place(world: World, c: int) -> int:
	var me := world.clubs[c]
	var n := 1
	for k in clubs:
		if k != c and League.better(world.clubs[k], me):
			n += 1
	return n


## matches of one club: from now on, or all
func of(c: int, all := false) -> Array[PackedInt32Array]:
	var out: Array[PackedInt32Array] = []
	for g in range(0 if all else next, games.size()):
		var m := games[g]
		if (m[1] == c or m[2] == c) and (all or m[3] < 0):
			out.append(m)
	return out


## when a match begins. Only the day is in the list; the hour is always the same for the same match
static func hour(g: PackedInt32Array) -> String:
	var k := absi(hash([g[0], g[1], g[2]]))
	match Day.week(g[0]):
		5: return ["12:30", "15:00", "15:00", "15:00", "17:30"][k % 5]
		6: return ["14:00", "14:00", "16:30"][k % 3]
		4: return "20:00"
	return ["19:30", "19:45", "20:00"][k % 3]


func sort() -> void:
	games.sort_custom(func(a: PackedInt32Array, b: PackedInt32Array) -> bool: return a[0] < b[0] if a[0] != b[0] else a[1] < b[1])
	next = 0
	while next < games.size() and games[next][3] >= 0:
		next += 1


## who plays whom: every club meets every other `times` times. Gives rounds of [home, away].
static func rounds(list: PackedInt32Array, times: int, dice: RandomNumberGenerator) -> Array:
	var t := Array(list)
	for k in range(t.size() - 1, 0, -1):
		var j := dice.randi_range(0, k)
		var x = t[k]
		t[k] = t[j]
		t[j] = x
	if t.size() % 2:
		t.append(-1)
	var n := t.size()
	var one := []
	for r in n - 1:
		var games_ := []
		@warning_ignore("integer_division")
		for k in n / 2:
			var a: int = t[k]
			var b: int = t[n - 1 - k]
			if a >= 0 and b >= 0:
				games_.append([b, a] if (r % 2 == 1 if k == 0 else k % 2 == 1) else [a, b])
		one.append(games_)
		t.insert(1, t.pop_back())
	var out := []
	for k in times:
		for g in one:
			out.append(g if k % 2 == 0 else g.map(func(m): return [m[1], m[0]]))
	return out


## days for so many rounds between two days: weekends first, then midweeks where they are needed. winter = no matches between these two days
static func days(first: int, last_: int, n: int, winter: Vector2i) -> PackedInt32Array:
	var sat := PackedInt32Array()
	var mid := PackedInt32Array()
	var d := first + posmod(5 - Day.week(first), 7)
	while d <= last_:
		var p := Day.parts(d)
		var away := p[1] in [9, 10, 11] and p[2] >= 5 and p[2] <= 12 or p[1] == 3 and p[2] >= 23 and p[2] <= 29     # national teams
		if not away and not (d >= winter.x and d <= winter.y):
			sat.append(d)
		if d + 3 <= last_ and not away and not (d + 3 >= winter.x and d + 3 <= winter.y):
			mid.append(d + 3)
		d += 7
	var out := Array(sat)
	if out.size() > n:                                                       # more weekends than rounds: leave some free, evenly
		var some := []
		for k in n:
			some.append(out[roundi(k * (out.size() - 1.0) / maxf(1, n - 1))])
		out = some
	elif out.size() < n:
		var need := n - out.size()
		for k in need:
			if mid.is_empty():
				out.append(last_ - 7 * k)
			else:
				out.append(mid[mini(mid.size() - 1, roundi((k + .5) * mid.size() / need))])
		out.sort()
		for k in range(1, out.size()):                                       # never two rounds on one day
			if out[k] <= out[k - 1]:
				out[k] = out[k - 1] + 3
	return PackedInt32Array(out)


## a new list of matches
func make(first: int, last_: int, times: int, dice: RandomNumberGenerator, keep_table := false) -> void:
	var r := League.rounds(clubs, times, dice)
	var winter := Vector2i(0, 0)
	if land in ["Germany", "Austria", "Switzerland", "Denmark", "Netherlands", "Turkey", "Sweden", "France", "Spain", "Italy", "Belgium"]:
		var y := Day.year(first)
		winter = Vector2i(Day.of(y, 12, 22), Day.of(y, 12, 31) + int({"Germany": 11, "Austria": 40, "Switzerland": 18, "Denmark": 44}.get(land, 3)))
	var d := League.days(first, last_, r.size(), winter)
	var new_: Array[PackedInt32Array] = []
	for k in r.size():
		for m in r[k]:
			var on := d[k]
			if Day.week(on) == 5:                                            # a weekend: Saturday and Sunday, now and then Friday and Monday
				var x := dice.randf()
				on += 0 if x < .52 else 1 if x < .9 else -1 if x < .95 else 2
			elif dice.randf() < .5:
				on += 1
			new_.append(PackedInt32Array([on, m[0], m[1], -1, -1]))
	if keep_table:
		games = games.filter(func(g): return g[3] >= 0)
	else:
		games.clear()
	games.append_array(new_)
	sort()
	apart()
	over = false


## nobody plays twice within two days
func apart() -> void:
	var seen := {}
	for m in games:
		if m[3] >= 0:
			continue
		for k in [1, 2]:
			if seen.has(m[k]) and m[0] - seen[m[k]] < 2:
				m[0] = seen[m[k]] + 2
		seen[m[1]] = m[0]
		seen[m[2]] = m[0]
	sort()
