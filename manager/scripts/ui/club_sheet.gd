class_name ClubSheet extends Sheet
## Looks for a club by its name, in all leagues.
var page: Page
var line := LineEdit.new()
var list := Rows.new()
var found: Array[Club] = []


func about(p: Page) -> ClubSheet:
	page = p
	return self


func build() -> void:
	box = Rect2((size.x - 420) * .5, 12, 420, 178)                           # high up: the keyboard needs the lower half
	title = "Search for a club"
	line.placeholder_text = "Part of the name"
	line.position = box.position + Vector2(18, 44)
	line.size = Vector2(384, 36)
	FindSheet.dress(line)
	add(line)
	add(list.at(box.position.x + 12, box.position.y + 86, 396, 84))
	list.high = 28
	list.draw_row = _row
	list.picked.connect(func(i):
		var c := found[i]
		close()
		page.show_club(c))
	line.text_changed.connect(func(_t): _look())
	line.text_submitted.connect(func(_t):
		if not found.is_empty():
			list.picked.emit(0))
	line.grab_focus.call_deferred()


func _look() -> void:
	found.clear()
	var s := Look.plain(line.text.strip_edges())
	if s.length() > 1:
		for c: Club in page.w.clubs:
			if Look.plain(c.name).contains(s) or Look.plain(c.short).contains(s):
				found.append(c)
		found.sort_custom(func(a, b): return a.level > b.level)
	list.fill(found.size())
	queue_redraw()


func draw_inside() -> void:
	if found.is_empty():
		Look.put(self, "Two letters are enough" if line.text.strip_edges().length() < 2 else "No club has this name", box.position.x + 20, box.position.y + 102, 12.5, Look.HAZE)


func _row(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := found[i]
	var y := r.get_center().y
	on.draw_texture_rect(Look.icon("kit"), Rect2(6, y - 9, 18, 18), false, Color(c.home_kit[0]))
	on.draw_texture_rect(Look.icon("kit_edge"), Rect2(6, y - 9, 18, 18), false, Color(1, 1, 1, .8))
	Look.put(on, c.name, 32, y, 12.5, Look.CHALK, Look.semi(), 0, 180)
	var l: League = page.w.leagues[c.league]
	Look.flag(on, l.land, 222, y, 15)
	Look.put(on, l.name, 244, y, 12, Look.HAZE, null, 0, 110)
	Look.stars(on, r.size.x - 8, y, Look.club_stars(c.level), 9, 2)
