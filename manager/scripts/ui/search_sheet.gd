class_name SearchSheet extends Sheet
## One search for everything: players, clubs, nations and leagues, while he writes. Or only for one kind, to set a filter.
var page: Page
var kind := ""                                                               # "" everything, or nation, club, league
var line := LineEdit.new()
var places := Rows.new()
var men := Rows.new()
var some := []                                                               # [kind, index, players]
var found: Array[Footballer] = []
var words := ""
var at := -1                                                                 # how far the men have been looked through; -1 = done
static var _heads := {}                                                      # men by nation, counted once for each day
static var _day := -1


func about(p: Page, what := "") -> SearchSheet:
	page = p
	kind = what
	return self


func build() -> void:
	box = Rect2(24, 8, size.x - 48, size.y - 16)
	title = {"": "Search", "nation": "Which nation?", "club": "Which club?", "league": "Which league?"}[kind]
	line.placeholder_text = "A player, a club or a nation" if kind == "" else "The first letters"
	var a := Look.width(title, 19, Look.head()) + 32
	line.position = box.position + Vector2(a, 8)
	line.size = Vector2(box.size.x - a - 84, 34)
	FindSheet.dress(line)
	add(line)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 9, 62, 32)).tapped.connect(close)
	var w := g.c.w
	if _day != w.day:
		_day = w.day
		_heads.clear()
		for p in w.men:
			_heads[p.nation] = _heads.get(p.nation, 0) + 1
	var top := box.position.y + (50 if kind else 68)
	var high_ := box.end.y - top - 8
	add(places.at(box.position.x + 12, top, box.size.x - 24 if kind else 262.0, high_))
	places.columns = 3 if kind else 1
	places.high = 32
	places.draw_row = _place
	places.picked.connect(func(i):
		var q: Array = some[i]
		close()
		if q[0] == "club" and q[1] == g.c.club.i:
			g.go("squad")
		else:
			page.only(q[0], q[1]))
	add(men.at(box.position.x + 288, top, box.size.x - 300, high_))
	men.visible = kind == ""
	men.high = 36
	men.draw_row = _man
	men.picked.connect(func(i):
		var p := found[i]
		var s := line.text.strip_edges()
		if p.club == g.c.club.i or p.club < -1:                              # one of his own: his page, there is nothing to buy
			instead(PlayerSheet.new().about(p))
			return
		close()
		page.pick_man(p, s if s else p.name))
	line.text_changed.connect(func(_t): _look())
	line.text_submitted.connect(func(_t):
		if kind == "" and not some.is_empty() and Look.bare(g.c.w.nations[some[0][1]] if some[0][0] == "nation" else "") == words:
			places.picked.emit(0)
		elif not found.is_empty():
			men.picked.emit(0)
		elif not some.is_empty():
			places.picked.emit(0))
	line.grab_focus.call_deferred()
	_look()


func _look() -> void:
	var w := g.c.w
	words = Look.bare(line.text)
	some.clear()
	var none := words == ""
	if kind in ["", "nation"] and (not none or kind):
		var out := []
		for i in w.nations.size():
			if _heads.get(i, 0) > 0 and (none or Look.found(w.nations[i], words)):
				out.append(["nation", i, _heads[i]])
		out.sort_custom(func(a, b): return a[2] > b[2])
		some.append_array(out)
	if kind in ["", "club"]:
		var out := []
		for c: Club in w.clubs:
			if c.men.size() > 0 and (none or Look.found(c.name, words) or Look.found(c.short, words)):
				out.append(["club", c.i, c.men.size()])
		out.sort_custom(func(a, b): return w.clubs[a[1]].level > w.clubs[b[1]].level)
		some.append_array(out.slice(0, 60 if none else 40))
	if kind in ["", "league"] and (not none or kind):
		var out := []
		for i in w.leagues.size():
			var l: League = w.leagues[i]
			if l.level < 9 and (none or Look.found(l.name, words) or Look.found(l.land, words)):
				out.append(["league", i, 0])
		out.sort_custom(func(a, b): return w.leagues[a[1]].rich > w.leagues[b[1]].rich)
		some.append_array(out)
	places.fill(some.size())
	found.clear()
	men.fill(0)
	at = 0 if kind == "" and words.length() > 1 else -1
	queue_redraw()


## the men, a part of them in every picture: nobody waits while he writes
func _process(_dt: float) -> void:
	if at < 0:
		return
	var all := g.c.w.men
	var t := Time.get_ticks_usec()
	while at < all.size() and Time.get_ticks_usec() - t < 7000:
		for k in range(at, mini(at + 40, all.size())):
			if all[k].club > -2 and Look.found(all[k].name, words):
				found.append(all[k])
		at += 40
	if at >= all.size():
		at = -1
		found.sort_custom(func(a, b): return a.rating > b.rating)
		found = found.slice(0, 60)
		men.fill(found.size())
		queue_redraw()


func draw_inside() -> void:
	var y := box.position.y + 57
	if kind == "":
		Look.put(self, "Best clubs" if words == "" else "Nations, clubs, leagues", box.position.x + 14, y, 11.5, Look.LAMP, Look.semi())
		Look.put(self, "Players", box.position.x + 290, y, 11.5, Look.LAMP, Look.semi())
		if at >= 0:
			Look.put(self, "Looking…", box.position.x + 290, y + 28, 12.5, Look.HAZE)
		elif found.is_empty():
			Look.put(self, "Write two letters or more. Spelling mistakes do not matter." if words.length() < 2 else "No player has this name", box.position.x + 290, y + 28, 12.5, Look.HAZE)
	if some.is_empty():
		Look.put(self, "None", box.position.x + 14, y + 28, 12.5, Look.HAZE)


func _place(on: Rows, i: int, r: Rect2) -> void:
	var w := g.c.w
	var q: Array = some[i]
	var b := Rect2(r.position + Vector2(1, 1.5), r.size - Vector2(5 if kind else 2, 3))
	Look.box(on, b, Look.hue(Color(0.189, 0.305, 0.400), Color(0.255, 0.277, 0.310), .9), 5)
	var y := b.get_center().y
	var x := b.position.x
	var says := ""
	var name_ := ""
	match q[0]:
		"nation":
			name_ = w.nations[q[1]]
			Look.flag(on, name_, x + 9, y, 18)
			says = "%d players" % q[2]
		"club":
			var c := w.clubs[q[1]]
			name_ = c.name
			Look.shirt(on, c, Vector2(x + 18, y), 19)
			says = w.leagues[c.league].land if not kind else ""
		"league":
			name_ = w.leagues[q[1]].name
			Look.flag(on, w.leagues[q[1]].land, x + 9, y, 18)
			says = w.leagues[q[1]].land if not kind else ""
	var wd := Look.width(says, 10.4)
	Look.put(on, name_, x + 35, y, 12, Look.CHALK, Look.semi(), 0, b.size.x - 46 - wd)
	Look.put(on, says, b.end.x - 8, y, 10.4, Look.HAZE, null, 2)


func _man(on: Rows, i: int, r: Rect2) -> void:
	var w := g.c.w
	var p := found[i]
	var b := Rect2(r.position + Vector2(1, 1.5), r.size - Vector2(2, 3))
	Look.box(on, b, Look.hue(Color(0.189, 0.305, 0.400), Color(0.255, 0.277, 0.310), .9), 5)
	var y := b.get_center().y
	Look.rate(on, Rect2(b.position, Vector2(34, b.size.y)), p.rating, p.pos, 13, 5, 9)
	Look.face(on, Rect2(b.position.x + 37, b.position.y, b.size.y, b.size.y), p, Color(0.470, 0.550, 0.670, .30), 0)
	Look.put(on, p.name, 80, y, 12.4, Look.CHALK, Look.semi(), 0, 170)
	Look.flag(on, Look.nation(w, p), 256, y, 16)
	Look.put(on, "%s, %d" % [Footballer.POS[p.pos], p.age(w.day)], 280, y, 11, Look.HAZE)
	Look.put(on, w.clubs[p.club].short if p.club >= 0 else "No club", b.end.x - 9, y, 11.4, Look.CHALK, null, 2, 130)
