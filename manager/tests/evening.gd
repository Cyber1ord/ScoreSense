extends SceneTree
## Whole matches on the match page, from the kick-off to the slip with the money, with everything a manager does in between.
## godot --headless --path . -s res://tests/evening.gd -- team=Arsenal seed=1 matches=3
var opt := {"team": "Arsenal", "seed": "1", "matches": "3"}
var dice := RandomNumberGenerator.new()
var wrong := 0


var seen_ := 0


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		var k := a.split("=", true, 1)
		opt[k[0]] = k[1] if k.size() > 1 else "1"
	dice.seed = int(opt.seed)
	run()


func ok(yes: bool, what: String, more = null) -> void:
	if not yes:
		wrong += 1
		print("WRONG: ", what, "  ", more if more != null else "")


func run() -> void:
	var g: Game = (load("res://game.tscn") as PackedScene).instantiate()
	g.opt = {"club": opt.team, "seed": opt.seed}
	root.add_child(g)
	for k in 4:
		await process_frame
	var c := g.c
	for n in int(opt.matches):
		while c.match_today().is_empty():
			await g.next_day()
			await process_frame
		var games: int = c.club.row[0] + (0 if c.next_match().size() > 5 else 1)
		if OS.get_cmdline_user_args().has("say"):
			print("next ", c.next_match(), " ", c.title(c.next_match()), " ", Day.date(c.w.day))
		var plan := c.club.plan.v.duplicate()
		var shape := c.club.plan.shape
		var called := c.club.plan.calls.duplicate()
		var known := c.club.plan.known.duplicate()
		var tasks := c.club.plan.jobs.duplicate(true)
		var cash := c.club.cash
		g.go("match")
		var p = g.pages["match"]
		while p.live == null:
			await process_frame
		var live: LiveMatch = p.live
		var did := {"swaps": 0, "boards": 0, "moods": 0, "cards": 0, "goals": 0, "calls": 0, "views": 0, "roles": 0}
		var steps := 0
		var t := Time.get_ticks_msec()
		p.speed = 2.0
		while not live.over and steps < 40000:
			steps += 1
			if steps % 1000 == 0 and opt.has("loud"):
				print("   step %d, minute %d, %.1f s" % [steps, int(live.clock), (Time.get_ticks_msec() - t) / 1000.0])
			p._process(.05)
			if p.goal.visible:                                               # the goal card: he looks at it, or taps it away
				if dice.randf() < .01:
					p.goal.away(dice.randf() < .5)
				p.goal._process(.05)
				if not p.goal.visible:
					did.goals += 1
			elif p.break_:
				ok(live.c.minute >= 45, "half time after 45 minutes", live.c.minute)
				if dice.randf() < .97:                                       # they walk off for a while
					continue
				p.arc_tapped()
				if p.half_:
					await scenes_(p)
					for k in 2:
						p._process(.05)
					if dice.randf() < .7:                                    # he tells them something
						var e := InputEventMouseButton.new()
						e.button_index = MOUSE_BUTTON_LEFT
						e.pressed = true
						e.position = p.half_.spot(dice.randi() % 3).get_center()
						p.half_._gui_input(e)
						ok(p.half_.said_ >= 0, "his words at half time")
					p.arc_tapped()
				ok(not p.break_, "the second half begins")
			elif p.card.visible and dice.randf() < .02:
				did.cards += 1
				if dice.randf() < .6:
					p.card.yes.tapped.emit()
				else:
					p.card.no.tapped.emit()
			var r := dice.randf()
			if r < .0006 and live.me().changes > 0:                          # a change of his own
				var j := dice.randi_range(1, 10)
				if live.me().on[j]:
					var q := live.c.reserve(live.me(), j)
					if q and live.swap(j, q):
						did.swaps += 1
						ok(live.me().on[j] == q, "the new man stands there")
			elif r < .0014:
				did.moods += 1
				p.set_mood(dice.randf())
			elif r < .0018:
				did.boards += 1
				p.show_board()
				for k in 3:
					await process_frame
				p.back()
			elif r < .0022:
				did.calls += 1
				var k := dice.randi() % 5                                    # opens the choices of a button and takes one
				p.calls.fan.open(k)
				p.calls.chosen.emit(k, dice.randi() % Plan.CALLS[k][1].size())
				p.calls.shut()
			elif r < .003:
				p.lens.tapped.emit()
			elif r < .0033:
				p.paused = true
				p._process(.05)
				p.arc_tapped()
			elif r < .0037:                                                  # from above, and back
				did.views += 1
				p.tools[3].tapped.emit()
			elif r < .0039:
				p.tools[4].tapped.emit()
			elif r < .0062 and not p.break_ and not p.opening and not p.goal.visible and p.board == null and live.core.state().get("play", false):
				did.roles += 1
				card_(p, live)
			for s in g.sheets.get_children():
				s.free()
			if steps % 400 == 0:
				await process_frame
		var score := live.score
		ok(live.over, "the match ends", steps)
		ok(live.score == Vector2i(live.c.sides[0].goals, live.c.sides[1].goals), "the picture shows the score of the model", [live.score, live.c.sides[0].goals, live.c.sides[1].goals])
		for k in 40:
			p._process(.05)
		await scenes_(p)
		p.arc_tapped()
		for k in 5:
			await process_frame
		ok(g.now == "after", "the slip comes", g.now)
		ok(c.club.row[0] == games, "the match counts", [games, c.club.row[0]])
		ok(c.club.plan.v == plan and c.club.plan.shape == shape and c.club.plan.calls == called, "his own plan is back", [plan, c.club.plan.v, c.club.plan.calls])
		ok(c.club.plan.jobs == tasks and c.club.plan.own.size() in [0, 11], "his tasks are those of before the match", [tasks, c.club.plan.jobs])
		ok(known.get(Plan.OWN, 0.0) == 0.0 or absf(c.club.plan.known.get(Plan.OWN, 0.0) - known[Plan.OWN]) < 6, "nothing learnt by swapping")
		ok(c.club.cash != cash and Vector2i(c.slip.score[0], c.slip.score[1]) == score if c.slip.has("score") else true, "money and score on the slip")
		ok(g.find_children("*", "SubViewport", true, false).filter(func(x): return x is MatchView).is_empty() and p.view == null, "the stadium is gone")
		print("%s %d - %d %s, %d steps, %.1f s, %s" % [c.slip.home.short, score.x, score.y, c.slip.away.short, steps, (Time.get_ticks_msec() - t) / 1000.0, did])
		for k in 3:                                                          # the result, the players, what it brings
			ok(g.pages.after.visible and g.pages.after.step_ == k, "the pages after the match come one after the other", k)
			g.pages.after.arc_tapped()
			for j in 2:
				await process_frame
		ok(g.now == "office", "and then the office", g.now)
	print("highlights ", seen_)
	print("%d wrong" % wrong)
	quit(1 if wrong else 0)


## the card of one man: another position, alone or with somebody, another task
func card_(p: Page, live: LiveMatch) -> void:
	var g := p.g
	var j := dice.randi_range(0, 10)
	if live.me().on[j] == null:
		return
	var was: bool = p.from_above
	p.from_above = true                                                      # from above every man of his is under his own disc
	for k in 11:
		var at: Vector2 = p.spot_of(k)
		if at != Vector2.INF:
			var hit: int = p.man_at(at)
			ok(hit >= 0 and p.spot_of(hit).distance_to(at) < 1.0, "the man under the finger, from above", [k, hit])
			ok(at.x > 0 and at.x < p.size.x and at.y > 0 and at.y < p.size.y, "and he is on the screen", at)
	p.from_above = was
	var where := live.me().on.duplicate()
	var men := []
	for i in 22:
		men.append(p.view.men[i].position)
	g.sheet(RoleSheet.new().about(live, j, Vector2(dice.randf() * g.size.x, dice.randf() * g.size.y)))
	var s := g.sheets.get_child(-1) as RoleSheet
	ok(s.box.position.x >= 0 and s.box.end.x <= s.size.x and s.box.position.y >= 0 and s.box.end.y <= maxf(s.size.y, 330), "the card is on the screen", [s.box, s.size])
	var before := live.me().plan.places().duplicate(true)
	if not s.rows.is_empty():
		var had := []
		for x in s.rows:
			ok(not had.has(x[0]) and x[0] in range(1, 10), "every position once", s.rows)
			had.append(x[0])
		s.pick = dice.randi() % s.rows.size()
		s.swap = dice.randf() < .6
	s._look()
	var to := s._to()
	var with: int = s.partner if s.swap else -1
	var chip: Array = s.chips[dice.randi() % s.chips.size()]
	var e := InputEventMouseButton.new()
	e.button_index = MOUSE_BUTTON_LEFT
	e.pressed = true
	e.position = (chip[1] as Rect2).get_center()
	s._gui_input(e)
	ok(s.task == chip[0], "the task under the finger", [s.task, chip[0]])
	var task := s.task
	var picked := s.pick
	s._go()
	var now_ := live.me().plan.places()
	ok(now_.size() == 11 and now_[j][0] == to, "he plays there now", [now_[j], to])
	ok(live.me().plan.job(live.me().on[j]) == task, "and has his task", task)
	if picked and with >= 0:
		ok(now_[with][0] == before[j][0] and now_[j][1] == float(before[with][1]), "two have changed places", [before[j], before[with], now_[j], now_[with]])
	for k in range(1, 11):
		var who: Footballer = live.me().on[k]
		if who:
			ok(Plan.JOBS[live.me().plan.job(who)][3].has(now_[k][0]) or k != j and k != with, "nobody has a task that his place does not know", [k, now_[k]])
	ok(live.me().on == where, "nobody has left the pitch")
	p._process(.05)
	var far := 0.0
	for i in 22:
		far = maxf(far, p.view.men[i].position.distance_to(men[i]))
	ok(far < 3 or p.view.st.get("snap", false) or not p.view.st.get("play", false), "nobody jumps", far)


## the highlights run through, or he breaks them off; the picture is the match again afterwards
func scenes_(p: Page) -> void:
	if p.clips.is_empty():
		return
	var n: int = p.clips.size()
	p.watch()
	ok(p.showing == 0 and p.arc()[0] == "Skip", "the highlights begin", n)
	var most := 0
	var k := 0
	while p.showing >= 0 and k < 30 * 30 * (n + 1):
		p._process(1 / 30.0)
		most = maxi(most, p.showing)
		k += 1
		if k == 200 and dice.randf() < .3:
			p.arc_tapped()
			most = n - 1
	seen_ += n
	ok(p.showing < 0 and most == n - 1, "all of them, then back", [most, n, k])
	ok(not p.strip_.visible, "and nothing stays on the screen")
