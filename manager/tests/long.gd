extends SceneTree
## Cup matches in 3D that go to the very end: ninety minutes, extra time and penalties.  godot --headless --script tests/long.gd -- 6
func _init() -> void:
	MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin"))
	var args := OS.get_cmdline_user_args()
	var bad := 0
	for n in int(args[0]) if args else 4:
		var w := World.fresh(100 + n)
		var h := w.clubs[n * 3]
		var a := w.clubs[n * 3 + 7]
		for c: Club in [h, a]:
			w.prepare(c, a)
		var c := Contest.of(h, a, w.day, w.dice)
		c.ko = true
		LiveMatch.row = false
		var l := LiveMatch.of(c, 0)
		var seen := {}
		var t := 0.0
		var goals_ := 0
		while not l.over and t < 4000:
			l.step(1 / 30.0)
			t += 1 / 30.0
			var st: Dictionary = l.core.state()
			if st.film:
				l.core.film_over()
			l.look(st)
			if n % 3 < 2 and c.normal == 0 and l.clock > 88 or n % 3 == 0 and l.clock > 118:   # so that it is level at the end
				c.lead = [-c.sides[0].goals, -c.sides[1].goals]
			for q in l.news:
				seen[q.k] = seen.get(q.k, 0) + 1
				if not seen.has("t_" + q.k):
					seen["t_" + q.k] = roundf(t)
				if q.k == "goal":
					goals_ += 1
				if q.k in ["half", "extra"]:
					l.second_half()
			l.news.clear()
			if int(t * 30) % 60000 == 59999: print("  ", roundf(t), " clock ", l.clock, " half ", l.half, " min ", c.minute, " len ", c.length, " how ", c.how, " open ", l.core.open_events(), " ", Time.get_ticks_msec())
		var fine: bool = l.over and l.score == Vector2i(c.sides[0].goals, c.sides[1].goals) and l.score.x + l.score.y == goals_ and c.winner() >= 0 and (c.how < 2 or l.spots() == Vector2i(c.spots[0], c.spots[1]) and l.shoot.size() == c.pens.size())
		bad += 0 if fine else 1
		print("ok   " if fine else "WRONG", " ", h.short, " ", l.score, " ", a.short, "  how ", c.how, " spots ", l.spots(), " of ", l.shoot.size(), " clock ", roundf(l.clock), " after ", roundf(t), " s; extra at ", seen.get("t_extra"), " pens at ", seen.get("t_pens"), " end ", seen.get("t_end"))
	print("wrong: ", bad)
	quit(1 if bad else 0)
