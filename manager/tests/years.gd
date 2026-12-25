extends SceneTree
## Many years without anybody playing: does the world stay as it should be?  godot --headless --script tests/years.gd -- seed years [school]
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var seed_ := int(a[0]) if a.size() > 0 else 1
	var years := int(a[1]) if a.size() > 1 else 10
	if a.size() > 2:
		World.SCHOOL = float(a[2])
	var w := World.fresh(seed_)
	var g := {"n": 0, "goals": 0, "home": 0, "draw": 0}
	print("start ", facts(w))
	for y in years:
		var t := Time.get_ticks_msec()
		for k in 365:
			w.tick()
			var p := Day.parts(w.day)
			if p[1] == 6 and p[2] == 30:
				var out := []
				for c in ["eng.1", "eng.2", "eng.3", "eng.4", "esp.1", "ger.1", "ita.1", "nga.1"]:
					var l: League = w.leagues.filter(func(x): return x.code == c)[0]
					var tb := l.table(w)
					if tb[0].row[0] == 0: continue
					var s := [0, 0, 0, 0]
					for m in l.games:
						if m[3] >= 0:
							s[0] += 1
							s[1] += m[3] + m[4]
							s[2] += 1 if m[3] > m[4] else 0
							s[3] += 1 if m[3] == m[4] else 0
					out.append("%s %s %d (%d) last %d, goals %.2f home %d%% draw %d%%" % [c, tb[0].short, tb[0].row[6], tb[1].row[6], tb[-1].row[6], s[1] / maxf(1, s[0]), 100 * s[2] / maxi(1, s[0]), 100 * s[3] / maxi(1, s[0])])
				print(p[0], " ", " | ".join(out))
				var top := {}
				for m in w.men:
					if m.club >= 0 and m.goals > top.get("g", 0):
						top = {"g": m.goals, "n": m.name, "c": w.clubs[m.club].short}
				print("     top scorer ", top.get("n"), " ", top.get("c"), " ", top.get("g"))
		print("  ", w.day, " ", facts(w), " ", Time.get_ticks_msec() - t, " ms")
	quit()


func facts(w: World) -> String:
	var n := {90: 0, 85: 0, 80: 0, 75: 0, 70: 0, 60: 0}
	var age := 0.0
	var r := 0.0
	var k := 0
	var size := [99, 0]
	for p in w.men:
		if p.club < 0: continue
		k += 1
		r += p.rating
		age += p.years(w.day)
		for x in n:
			if p.rating >= x: n[x] += 1
	for c in w.clubs:
		size[0] = mini(size[0], c.men.size())
		size[1] = maxi(size[1], c.men.size())
	var l := w.leagues[0]
	var lv := []
	for i in [0, 1, 2, 3, 4, 31]:
		var m := w.leagues[i]
		var x := 0.0
		for c in m.clubs: x += w.clubs[c].level
		lv.append("%.1f" % (x / m.clubs.size()))
	var best: Array = w.clubs.duplicate()
	best.sort_custom(func(a, b): return a.level > b.level)
	return "%d men, free %d, rating %.1f, age %.1f, %s, squads %s, leagues %s, best %s" % [k, w.free.size(), r / k, age / k, n, size, lv, ", ".join(best.slice(0, 8).map(func(c): return "%s %.0f" % [c.short, c.level]))]
