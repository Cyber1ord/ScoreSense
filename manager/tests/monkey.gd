extends SceneTree
## Presses anywhere, thousands of times, like a child with the phone. Wrong are the errors that the engine prints while it does.
## godot --headless --path . -s res://tests/monkey.gd -- presses=2000 seed=1 [team=Barnet]
var g: Game
var dice := RandomNumberGenerator.new()
var opt := {"presses": "1500", "seed": "1"}
var been := {}


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		var k := a.split("=", true, 1)
		opt[k[0]] = k[1] if k.size() > 1 else "1"
	dice.seed = int(opt.seed)
	g = (load("res://game.tscn") as PackedScene).instantiate()
	g.opt = {"start": "1"}
	root.add_child(g)
	run()


func press(p: Vector2, q: Vector2) -> void:
	for k in 5:
		var e: InputEventMouse
		if k == 0 or k == 4:
			var b := InputEventMouseButton.new()
			b.button_index = MOUSE_BUTTON_LEFT
			b.pressed = k == 0
			e = b
		else:
			if p == q:
				continue
			e = InputEventMouseMotion.new()
			e.button_mask = MOUSE_BUTTON_MASK_LEFT
			e.relative = (q - p) / 3
		e.position = p.lerp(q, k / 4.0)
		e.global_position = e.position
		root.push_input(e, true)
	await process_frame


func run() -> void:
	while g.now == "" or g.pages[g.now].get("w") == null:
		await process_frame
	var w: World = g.pages.start.w
	if opt.has("team"):
		for c in w.clubs:
			if c.short == opt.team:
				g.begin(w, c.i)
				g.go("office")
	var n := int(opt.presses)
	var days := 0
	var matches := 0
	var changes := 0
	for k in n:
		var size: Vector2 = g.size
		been[g.now] = been.get(g.now, 0) + 1
		for s in g.sheets.get_children():
			var name_: String = s.get_script().resource_path.get_file()
			been[name_] = been.get(name_, 0) + 1
		if opt.has("loud") and k % int(opt.loud) == 0:
			print("press %d, %s, day %d, %.0f s" % [k, g.now, g.c.w.day if g.c else 0, Time.get_ticks_msec() / 1000.0])
		var before := g.c.w.day if g.c else 0
		var p := Vector2(dice.randf() * size.x, dice.randf() * size.y)
		var x := dice.randf()
		if x < .16 and g.sheets.get_child_count() == 0:
			p = g.arc.position + g.arc.size * .6                                       # the big button
		elif x < .28 and g.sheets.get_child_count() == 0 and g.now != "match":
			p = Vector2([20, size.x - 20][dice.randi() % 2], 18)             # back and home
		var q := p if dice.randf() < .85 else Vector2(dice.randf() * size.x, dice.randf() * size.y)
		await press(p, q)
		if dice.randf() < .03:
			g._notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST) if g.now != "office" and g.now != "start" else null
		if g.now == "match":
			var page: Page = g.pages["match"]
			var turns := 0
			while page.live == null and turns < 200:
				turns += 1
				await process_frame
			if page.live and not page.paused and not page.break_ and page.board == null and g.sheets.get_child_count() == 0:
				for j in 6000 if opt.has("quick") else dice.randi_range(1, 300):
					page.live.step(1 / 30.0)
					var st: Dictionary = page.live.core.state()
					if st.film:
						page.live.core.film_over()
					if st.view == 7 and dice.randf() < .01:                   # the teams have stood in a row long enough
						page.live.core.end_show()
					page.live.look(st)
					page.view.st = st
					page._news()
					if int(page.live.clock) != page.minute:
						page.minute = int(page.live.clock)
						page._legs()
					if page.live == null or page.break_ or page.live.over:
						break
				changes = maxi(changes, 5 - page.live.me().changes)
		if g.c and g.c.w.day != before:
			days += 1
		if g.c and not g.c.slip.is_empty() and g.c.slip.day == g.c.w.day and g.now == "after":
			matches += 1
		if g.c and (g.c.club.plan.xi.size() != 11 or g.now not in ["match"] and g.c.club.plan.xi.has(null)):
			print("WRONG: not eleven men, page ", g.now, " after press ", k)
			break
		if g.c:
			var all := {}
			for m in g.c.club.plan.xi + g.c.club.plan.bench:
				if m and all.has(m):
					print("WRONG: ", m.name, " is there twice, page ", g.now, " after press ", k)
				all[m] = true
	print("presses ", n, ", days ", days, ", result pages ", matches, ", changes in one match ", changes, ", seen ", been)
	quit()
