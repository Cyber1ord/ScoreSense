class_name SettingsSheet extends Sheet
## Two pages. The game: music, sound, commentary, colours, difficulty. The phone: battery, speed test, save, backup, begin again.
static var page := 0
var sure := false
const STEP := 50.0


func build() -> void:
	centre(620, 352)
	title = "Settings"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	for k in 2:
		add(Tap.new(["Game", "Phone and career"][k], "full" if k == page else "line", 12).at(box.position.x + 130 + k * 98, box.position.y + 9, [90, 150][k], 29)).tapped.connect(func():
			page = k
			instead(SettingsSheet.new()))
	var x := box.end.x - 142
	var y := box.position.y + 54
	if page == 0:
		_switch(x, y, Music.on, func(v): Music.on = v)
		add(Tap.new("Next", "bare").at(x - 62, y, 56, 34)).tapped.connect(func():
			g.music.skip()
			get_tree().create_timer(.4).timeout.connect(queue_redraw))
		_switch(x, y + STEP, MatchSound.on, func(v): MatchSound.on = v)
		_switch(x, y + STEP * 2, Talk.on, func(v): Talk.on = v)
		var c := add(Tap.new("Gold" if Look.gold else "Steel").at(x, y + STEP * 3, 124, 32)) as Tap
		c.tapped.connect(func():
			Look.gold = not Look.gold
			c.text = "Gold" if Look.gold else "Steel"
			g.keep_settings()
			g.propagate_call("queue_redraw"))
		var d := add(Tap.new(Career.LEVELS[g.c.level] if g.c else "Hard").at(x, y + STEP * 4, 124, 32)) as Tap
		d.tapped.connect(func():
			if g.c:
				g.c.level = (g.c.level + 1) % Career.LEVELS.size()
				d.say(Career.LEVELS[g.c.level])
				queue_redraw())
		return
	_switch(x, y, Quality.saver, func(v):
		Quality.saver = v
		queue_redraw())
	add(Tap.new("Speed test").at(x, y + STEP, 124, 32)).tapped.connect(func():
		g.save_game()
		get_tree().change_scene_to_file("res://tools/bench.tscn"))
	add(Tap.new("Save now").at(x, y + STEP * 2, 124, 32)).tapped.connect(func():
		g.save_game()
		g.say("Saved")
		close())
	add(Tap.new("Backup").at(x, y + STEP * 3, 124, 32)).tapped.connect(func():
		if g.c:
			g.save_game()
			instead(BackupSheet.new()))
	var n := add(Tap.new("New career").at(x, y + STEP * 4, 124, 32)) as Tap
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
	var q := add(Tap.new("On" if now else "Off", "full" if now else "line").at(x, y, 124, 32)) as Tap
	q.tapped.connect(func():
		var v := q.text == "Off"
		set_to.call(v)
		q.kind = "full" if v else "line"
		q.text = "On" if v else "Off"
		q.queue_redraw()
		g.keep_settings())


func draw_inside() -> void:
	var x := box.position.x + 18
	var y := box.position.y + 62
	var rows := [["Music", "Three songs, silent in a match. Now: %s" % Music.title() if Music.on else "Three songs take turns on these pages. Silent during a match."], ["Sound", "Crowd, singing, whistle and ball, and the taps on the pages."], ["Commentary", "Two people talk about the match. In the 2D view you can also read them."], ["Colours", "Steel blue and emerald, or charcoal and gold."],
		["Difficulty", ["Other managers never change their plan during a match.", "They look at your plan twice during a match.", "They study you before the match and answer your plan four times.", "The best brains: they answer six times and nearly always rightly."][g.c.level if g.c else 2]]] if page == 0 else [
		["Battery saver", "30 pictures a second instead of 60. The phone stays cooler and lasts longer." if Quality.saver else "Off: 60 pictures a second. On: 30, a cooler phone and a longer battery."], ["Speed test", "Measures how fast the 3D match runs on this phone. Takes a minute."], ["Save", "The game also saves by itself after every match and when you leave it."], ["Backup", "Keep your career in a file or in your cloud, or fetch it on a new phone."],
		["Begin again", "Another club, a new world. This career is lost once you have taken over." if not sure else "This career is lost once you have taken over another club."]]
	for k in rows.size():
		Look.put(self, rows[k][0], x, y - 1 + k * STEP, 13.5, Look.CHALK, Look.semi())
		Look.put(self, rows[k][1], x, y + 17 + k * STEP, 11.4, Look.LAMP if sure and page == 1 and k == 4 else Look.HAZE, null, 0, box.size.x - (230 if page == 0 and k == 0 else 172))
	Look.put(self, "Players, clubs and tables: ESPN, 25 December 2026. Figures: Rocketbox. Movements: CMU. Voices: Kokoro. Instruments: FluidR3", x, box.end.y - 15, 9.6, Color(Look.HAZE, .8))
