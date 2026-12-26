class_name SettingsSheet extends Sheet
## Sound, commentary, save, begin again, the speed test.
var sure := false
const STEP := 38.0


func build() -> void:
	centre(600, 380)
	title = "Settings"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	var x := box.end.x - 138
	var y := box.position.y + 44
	_switch(x, y, Music.on, func(v): Music.on = v)
	add(Tap.new("Next", "bare").at(x - 62, y, 56, 34)).tapped.connect(func():
		g.music.skip()
		get_tree().create_timer(.4).timeout.connect(queue_redraw))
	y += STEP
	_switch(x, y, MatchSound.on, func(v): MatchSound.on = v)
	_switch(x, y + STEP, Talk.on, func(v): Talk.on = v)
	var c := add(Tap.new("Gold" if Look.gold else "Steel").at(x, y + STEP * 2, 120, 32)) as Tap
	c.tapped.connect(func():
		Look.gold = not Look.gold
		c.text = "Gold" if Look.gold else "Steel"
		g.keep_settings()
		g.propagate_call("queue_redraw"))
	var d := add(Tap.new(Career.LEVELS[g.c.level] if g.c else "Hard").at(x, y + STEP * 3, 120, 32)) as Tap
	d.tapped.connect(func():
		if g.c:
			g.c.level = (g.c.level + 1) % Career.LEVELS.size()
			d.say(Career.LEVELS[g.c.level])
			queue_redraw())
	add(Tap.new("Save now").at(x, y + STEP * 4, 120, 32)).tapped.connect(func():
		g.save_game()
		g.say("Saved")
		close())
	add(Tap.new("Speed test").at(x, y + STEP * 5, 120, 32)).tapped.connect(func():
		g.save_game()
		get_tree().change_scene_to_file("res://tools/bench.tscn"))
	var n := add(Tap.new("New career").at(x, y + STEP * 6, 120, 32)) as Tap
	n.tapped.connect(func():
		if not sure:
			sure = true
			n.kind = "club"
			n.say("Yes, begin again")
			n.queue_redraw()
			queue_redraw()
			return
		g.go("start"))


func _switch(x: float, y: float, now: bool, set_to: Callable) -> void:
	var q := add(Tap.new("On" if now else "Off", "full" if now else "line").at(x, y, 120, 32)) as Tap
	q.tapped.connect(func():
		var v := q.text == "Off"
		set_to.call(v)
		q.kind = "full" if v else "line"
		q.text = "On" if v else "Off"
		q.queue_redraw()
		g.keep_settings())


func draw_inside() -> void:
	var x := box.position.x + 18
	var y := box.position.y + 61
	var rows := [["Music", "Three songs, silent in a match.\nNow: %s" % Music.title() if Music.on else "Three songs take turns on these pages.\nSilent during a match."], ["Sound", "Crowd, singing, whistle and ball, and the taps on the pages."], ["Commentary", "Two people talk about the match. In\nthe 2D view you can also read them."], ["Colours", "Steel blue and emerald, or charcoal\nand gold."], ["Difficulty", ["Other managers never change\ntheir plan during a match.", "They look at your plan twice\nduring a match.", "They study you before the match and\nanswer your plan four times.", "The best brains: they answer six\ntimes and nearly always rightly."][g.c.level if g.c else 2]], ["Save", "The game also saves by itself after\nevery match and when you leave it."], ["Speed", "Measures how fast the 3D match runs\non this phone. Takes a minute."],
		["Begin again", "Another club, a new world. This career\nis lost once you have taken over." if not sure else "This career is lost once you have\ntaken over another club."]]
	for k in rows.size():
		var s := [rows[k][1].replace("\n", " ")]
		Look.put(self, rows[k][0], x, y - 7 + k * STEP, 12.5, Look.CHALK, Look.semi())
		for j in s.size():
			Look.put(self, s[j], x, y + 9 + k * STEP, 11, Look.LAMP if sure and k == 7 else Look.HAZE)
	Look.put(self, "Players, clubs and tables: ESPN, 25 December 2026", x, box.end.y - 29, 10, Color(Look.HAZE, .8))
	Look.put(self, "Figures: Rocketbox. Movements: CMU. Voices: Kokoro. Instruments: FluidR3", x, box.end.y - 14, 10, Color(Look.HAZE, .8))
