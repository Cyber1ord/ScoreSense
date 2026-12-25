class_name MatchChoice extends Sheet
## Match day: watch it or only read the result.
func build() -> void:
	centre(410, 200)
	var c := g.c
	var m := c.match_today()
	title = "%s v %s" % [c.w.clubs[m[1]].short, c.w.clubs[m[2]].short]
	var x := box.position.x + 18
	var y := box.end.y - 50
	add(Tap.new("Watch it", "club").at(x, y, 104, 36)).tapped.connect(func():
		g.save_game()
		g.go("match"))
	add(Tap.new("Only the result").at(x + 114, y, 122, 36)).tapped.connect(func():
		close_quiet()
		g.quick_result())
	add(Tap.new("Pick the team").at(x + 246, y, 116, 36)).tapped.connect(func(): g.go("tactics"))


func close_quiet() -> void:
	visible = false
	queue_free()


func draw_inside() -> void:
	var c := g.c
	var x := box.position.x + 18
	var y := box.position.y
	var o := c.odds(c.match_today())
	Look.put(self, "You win %d%%, draw %d%%, they win %d%%." % [roundi(o[0] * 100), roundi(o[1] * 100), roundi(o[2] * 100)], x, y + 52, 12.5, Look.HAZE)
	var tired := c.club.plan.xi.filter(func(p): return p.energy < 68)
	var t := "Everybody is fresh enough."
	if not tired.is_empty():
		t = "%s %s tired." % [", ".join(tired.slice(0, 3).map(func(p): return p.last())), "is" if tired.size() == 1 else "are"]
	Look.put(self, t, x, y + 76, 12.5, Look.LAMP if not tired.is_empty() else Look.HAZE, null, 0, box.size.x - 36)
	Look.put(self, "If you only want the result, your assistant makes the changes.", x, y + 100, 11.5, Look.HAZE, null, 0, box.size.x - 36)
