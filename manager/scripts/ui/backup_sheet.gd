class_name BackupSheet extends Sheet
## The career that is here and the one from the file beside each other. Nothing is replaced before he has seen both.
var x := {}                                                                  # what Backup.open has found; empty = only this phone


func about(found: Dictionary) -> BackupSheet:
	x = found
	return self


func build() -> void:
	centre(640, 300)
	title = "Backup" if x.is_empty() else "Which career do you want?"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	var y := box.end.y - 48
	if not x.is_empty():
		add(Tap.new("Keep the one here" if g.c else "Not now", "blue").at(box.position.x + 18, y, 293, 34)).tapped.connect(close)
		add(Tap.new("Take the one from the file", "go").at(box.position.x + 329, y, 293, 34)).tapped.connect(func(): _take(x))
		return
	add(Tap.new("Keep a copy", "go").at(box.position.x + 18, y, 190, 34)).tapped.connect(func():
		if not Backup.can() or not Backup.send(g.c, func(word): g.say(word)):
			g.say("This phone has no window for files that the game can use"))
	add(Tap.new("Fetch a copy", "blue").at(box.position.x + 216, y, 190, 34)).tapped.connect(func():
		var me: Game = g
		if not Backup.can() or not Backup.fetch(func(found):
				if found is Dictionary:
					me.close_sheets()
					me.sheet(BackupSheet.new().about(found))
				else:
					me.say(found)):
			g.say("This phone has no window for files that the game can use"))
	if FileAccess.file_exists(Backup.LAST):
		add(Tap.new("The one before", "blue").at(box.position.x + 414, y, 190, 34)).tapped.connect(func():
			var found = Backup.open(FileAccess.get_file_as_bytes(Backup.LAST))
			if found is Dictionary:
				instead(BackupSheet.new().about(found))
			else:
				g.say(found))


func _take(found: Dictionary) -> void:
	if not Backup.put(found, g.c):
		g.say("There is no room on the phone. Nothing was changed")
		return
	var me := g
	me.close_sheets()
	if me.load_game():
		me.go("office")
		me.say("%s, %s" % [me.c.club.name, Day.long(me.c.w.day)])


func _side(at: float, head: String, i: Dictionary) -> void:
	var r := Rect2(at, box.position.y + 52, 293, 184)
	Look.fade(self, r, Look.hue(Color("#334553"), Color("#383b40")), Look.hue(Color("#1e2a34"), Color("#232528")), 7)
	Look.ring(self, r, Look.EDGE, 7, 1.2)
	Look.put(self, head, r.position.x + 14, r.position.y + 20, 12, Look.HAZE)
	Look.put(self, i.club, r.position.x + 14, r.position.y + 45, 18, Look.CHALK, Look.head(), 0, r.size.x - 28)
	var made := Time.get_datetime_dict_from_unix_time(int(i.at) + int(Time.get_time_zone_from_system().bias) * 60)
	var rows := [["Date in the game", Day.long(i.day).get_slice(" ", 1) + " " + Day.long(i.day).get_slice(" ", 2) + " " + Day.long(i.day).get_slice(" ", 3)], [i.league, Look.nth(i.place)], ["Trophies", str(i.won)], ["Difficulty", i.level], ["Saved on", "%d %s, %02d:%02d" % [made.day, ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][made.month], made.hour, made.minute]]]
	for k in rows.size():
		var y := r.position.y + 76 + k * 22
		Look.put(self, rows[k][0], r.position.x + 14, y, 12, Look.HAZE, null, 0, 150)
		Look.put(self, rows[k][1], r.end.x - 14, y, 12.4, Look.CHALK, Look.semi(), 2)


func draw_inside() -> void:
	if g.c:
		_side(box.position.x + 18, "On this phone", Backup.info(g.c))
	else:
		Look.put(self, "No career on this phone yet", box.position.x + 164, box.position.y + 140, 13, Look.HAZE, null, 1)
	if not x.is_empty():
		_side(box.position.x + 329, "In the file", x.what)
		return
	var at := box.position.x + 333
	var y := box.position.y + 66
	for q: Array in [["Keep a copy", "One file with your career and your pictures. Your phone asks where it should go: a folder, a memory card, or a cloud app that you have, like Google Drive."], ["Fetch a copy", "On this phone or on a new one. You see both careers first, and the one that was here is kept."]]:
		Look.put(self, q[0], at, y, 13, Look.CHALK, Look.semi())
		y += 18 + Look.lines(self, q[1], at, y + 19, 286, 11.6, Look.HAZE) + 20
