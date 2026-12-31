class_name MenSheet extends Sheet
## During a match: one man goes, one comes. On the left who is on the pitch, on the right the bench.
var live: LiveMatch
var done := Callable()
var on := Rows.new()
var bench := Rows.new()
var out := -1
var men: Array[Footballer] = []
var go := Tap.new("Change", "club")


func about(l: LiveMatch, then: Callable) -> MenSheet:
	live = l
	done = then
	return self


func build() -> void:
	centre(620, minf(size.y - 16, 376))
	title = "Change a man"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	var y := box.position.y + 64
	add(on.at(box.position.x + 14, y, 290, box.end.y - y - 10))
	add(bench.at(box.position.x + 318, y, 288, box.end.y - y - 54))
	on.high = maxf(27, (on.size.y - 1) / 11.0)
	bench.high = 30
	on.draw_row = _on
	bench.draw_row = _bench
	on.fill(11)
	on.picked.connect(func(i):
		if live.me().on[i]:
			out = i
			on.chosen = i
			_look())
	bench.picked.connect(func(i):
		bench.chosen = i
		_look())
	on.chosen = out                                                          # the man on whose card he pressed "Take him off"
	add(go)
	go.tapped.connect(_go)
	_look()


func close() -> void:
	queue_free()


## who could come on for him: the best ones first
func _look() -> void:
	var keep: Footballer = men[bench.chosen] if bench.chosen >= 0 and bench.chosen < men.size() else null
	men.assign(live.me().bench)
	if out >= 0:
		var place: int = live.me().plan.places()[out][0]
		men = men.filter(func(p): return (p.pos == 0) == (place == 0))
		men.sort_custom(func(a, b): return a.at(place) * a.fresh() > b.at(place) * b.fresh())
	else:
		men.sort_custom(func(a, b): return a.pos < b.pos if a.pos != b.pos else a.rating > b.rating)
	bench.fill(men.size(), true)
	bench.chosen = men.find(keep) if keep else -1
	var ready := out >= 0 and bench.chosen >= 0 and live.changes() > 0
	go.off = not ready
	go.text = "%s off, %s on" % [live.me().on[out].last(), men[bench.chosen].last()] if ready else "Change"
	go.at(box.end.x - 14 - go.wide(), box.end.y - 46, go.wide(), 34)
	go.queue_redraw()
	on.queue_redraw()
	queue_redraw()


func _go() -> void:
	var p := men[bench.chosen]
	if live.swap(out, p):
		g.say("%s comes on at the next break" % p.last())
		close()
		done.call()


func draw_inside() -> void:
	var y := box.position.y + 52
	var n := live.changes()
	Look.put(self, "Who goes off?", box.position.x + 18, y, 12.5, Look.HAZE)
	Look.put(self, "Who comes on?", box.position.x + 322, y, 12.5, Look.HAZE)
	Look.put(self, "%d change%s left" % [n, "" if n == 1 else "s"] if n > 0 or live.me().changes <= 0 else "Three stops used", box.position.x + 322, box.end.y - 29, 12.5, Look.CHALK if n > 0 else Look.FLARE, Look.semi())


func _line(on_: CanvasItem, p: Footballer, r: Rect2, energy: float, place: int, note: String) -> void:
	var y := r.get_center().y
	var z := r.size.y - 4
	Look.face(on_, Rect2(3, y - z * .5, z, z), p, Color(0.470, 0.550, 0.670, .35), 3)
	Look.rate(on_, Rect2(z + 9, y - 8.5, 23, 17), p.at(place) if place >= 0 else p.rating, p.pos, 12.5)
	Look.put(on_, p.last(), z + 39, y, 12.5, Look.CHALK, Look.semi(), 0, 108)
	Look.put(on_, note, r.size.x - 78, y, 12, Look.HAZE, null, 2)
	Look.bar(on_, Rect2(r.size.x - 68, y - 2.5, 40, 5), energy / 100.0, Look.level(energy))
	Look.put(on_, str(roundi(energy)), r.size.x - 6, y, 12, Look.level(energy), Look.semi(), 2)


func _on(on_: CanvasItem, i: int, r: Rect2) -> void:
	var m := live.me()
	var p := m.on[i]
	if p == null:
		Look.put(on_, "Sent off", 40, r.get_center().y, 12.5, Look.FLARE)
		return
	_line(on_, p, r, m.energy[i], m.plan.places()[i][0], "%.1f" % m.marks.get(p, 6.0))
	if m.yellow.has(p):
		on_.draw_rect(Rect2(r.size.x - 74, r.get_center().y - 5, 3.5, 10) if false else Rect2(r.size.y + 24, r.position.y + 2, 5, 7), Look.LAMP)


func _bench(on_: CanvasItem, i: int, r: Rect2) -> void:
	_line(on_, men[i], r, men[i].energy, live.me().plan.places()[out][0] if out >= 0 else -1, Footballer.POS[men[i].pos])
