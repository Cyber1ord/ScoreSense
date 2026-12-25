class_name ChangeSheet extends Sheet
## During a match: who comes on for him?
var live: LiveMatch
var j := 0
var men: Array[Footballer] = []
var list := Rows.new()
var done := Callable()


func about(l: LiveMatch, place: int, then: Callable) -> ChangeSheet:
	live = l
	j = place
	done = then
	return self


func build() -> void:
	centre(420, 316)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	var out := live.me().on[j]
	title = out.name
	var place: int = live.me().plan.places()[j][0]
	men.assign(live.me().bench)
	men = men.filter(func(p): return (p.pos == 0) == (place == 0))
	men.sort_custom(func(a, b): return a.at(place) * a.fresh() > b.at(place) * b.fresh())
	add(list.at(box.position.x + 14, box.position.y + 88, box.size.x - 28, box.size.y - 98))
	list.high = 32
	list.draw_row = _row
	list.fill(men.size())
	list.picked.connect(func(i):
		if live.me().changes <= 0:
			g.say("No changes left")
			return
		var p := men[i]
		live.swap(j, p)
		g.say("%s comes on at the next break" % p.last())
		close()
		done.call())


func close() -> void:
	queue_free()


func draw_inside() -> void:
	var m := live.me()
	var out := m.on[j]
	if out == null:
		return
	var place: int = m.plan.places()[j][0]
	var x := box.position.x + 18
	var y := box.position.y
	Look.parts(self, [["%s, energy " % Footballer.PLACE[out.pos], Look.HAZE], [str(roundi(m.energy[j])), Look.level(m.energy[j]), Look.semi()], [", mark %.1f%s" % [m.marks.get(out, 6.0), ", yellow card" if m.yellow.has(out) else ""], Look.HAZE]], x, y + 47, 12.5)
	Look.put(self, "Who comes on?" if m.changes > 0 else "No changes left", x, y + 74, 12.5, Look.CHALK, Look.semi())
	Look.put(self, "Here", box.end.x - 76, y + 74, 11.5, Look.HAZE, null, 2)
	Look.put(self, "Energy", box.end.x - 24, y + 74, 11.5, Look.HAZE, null, 2)
	if place == 0 and men.is_empty():
		Look.put(self, "There is no second keeper", x, y + 104, 12.5, Look.HAZE)


func _row(on: CanvasItem, i: int, r: Rect2) -> void:
	var p := men[i]
	var place: int = live.me().plan.places()[j][0]
	var s := Skinned.disc(live.me().club, p)
	var y := r.get_center().y
	Look.disc(on, Vector2(18, y), 12.5, p.num, p.energy, s[0], s[1])
	Look.put(on, p.name, 42, y, 12.5, Look.CHALK, Look.semi(), 0, 170)
	Look.put(on, Footballer.POS[p.pos], 226, y, 12.5, Look.HAZE)
	Look.put(on, str(p.age(g.c.w.day)), 270, y, 12.5, Look.HAZE)
	Look.put(on, str(roundi(p.at(place))), r.size.x - 62, y, 14.5, Look.CHALK, Look.head(), 2)
	Look.put(on, str(roundi(p.energy)), r.size.x - 10, y, 12.5, Look.level(p.energy), null, 2)
