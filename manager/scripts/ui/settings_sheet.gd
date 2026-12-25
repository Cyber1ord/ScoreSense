class_name SettingsSheet extends Sheet
## Sound, save, begin again, the speed test.
var sure := false


func build() -> void:
	centre(400, 262)
	title = "Settings"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	var x := box.end.x - 138
	var y := box.position.y + 50
	var q := add(Tap.new("On" if MatchSound.on else "Off", "full" if MatchSound.on else "line").at(x, y, 120, 34)) as Tap
	q.tapped.connect(func():
		MatchSound.on = not MatchSound.on
		q.kind = "full" if MatchSound.on else "line"
		q.text = "On" if MatchSound.on else "Off"
		q.queue_redraw()
		g.keep_settings())
	y += 46
	add(Tap.new("Save now").at(x, y, 120, 34)).tapped.connect(func():
		g.save_game()
		g.say("Saved")
		close())
	add(Tap.new("Speed test").at(x, y + 46, 120, 34)).tapped.connect(func():
		g.save_game()
		get_tree().change_scene_to_file("res://tools/bench.tscn"))
	var n := add(Tap.new("New career").at(x, y + 92, 120, 34)) as Tap
	n.tapped.connect(func():
		if not sure:
			sure = true
			n.kind = "club"
			n.say("Yes, begin again")
			n.queue_redraw()
			queue_redraw()
			return
		g.go("start"))


func draw_inside() -> void:
	var x := box.position.x + 18
	var y := box.position.y + 67
	var rows := [["Sound", "Crowd, whistle and ball during\na match."], ["Save", "The game also saves by itself after\nevery match and when you leave it."], ["Speed", "Measures how fast the 3D match runs\non this phone. Takes a minute."],
		["Begin again", "Another club, a new world. This career\nis lost once you have taken over." if not sure else "This career is lost once you have\ntaken over another club."]]
	for k in 4:
		var s: PackedStringArray = rows[k][1].split("\n")
		Look.put(self, rows[k][0], x, y - 9 + k * 46, 12.5, Look.CHALK, Look.semi())
		for j in s.size():
			Look.put(self, s[j], x, y + 5 + j * 13 + k * 46, 11, Look.LAMP if sure and k == 3 else Look.HAZE)
	Look.put(self, "Players, clubs and tables: ESPN, 25 December 2026", x, box.end.y - 16, 10.5, Color(Look.HAZE, .8))
