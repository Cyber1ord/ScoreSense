extends Page
## Who plays, where, and how.
const B := Rect2(76, 48, 462, 286)
var field := Field.new()
var row := Row.new()
var above := Above.new()
var chips: Array[Tap] = []
var sliders: Array[Slide] = []
var best := Tap.new("Best eleven")
var undo := Tap.new("Undo", "bare", 11.5)
var dead := Tap.new("Set pieces")
var live: LiveMatch                                                          # during a match: the men on the pitch and the bench instead of the plan for the next one
var now_: Plan
signal used
var was := PackedFloat32Array()                                              # attack, midfield, defence and energy when he came to this page
var kept := {}
var on_day := 0


## the men who do not play, in a row that can be pushed to the side
class Row extends Control:
	var page: Page
	func _init() -> void:
		clip_contents = true
		mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		page.field.draw_row(self)


## what is under the finger, above everything else
class Above extends Control:
	var page: Page
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		page.field.draw_above(self)


class Field extends Control:
	const STEP := 45.0
	var page: Page
	var sel := []                                                            # [in the row?, which]
	var grab := []
	var from := Vector2.ZERO
	var at := Vector2.ZERO
	var drag := false
	var roll := false
	var scroll := 0.0
	var start := 0.0
	var speed := 0.0
	var spare: Array[Footballer] = []                                        # the bench and behind it everybody else

	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP

	func plan() -> Plan:
		return page.plan()

	func look() -> void:
		spare.assign(plan().bench)
		if page.live == null:
			var rest := page.g.c.club.men.filter(func(p): return not plan().xi.has(p) and not plan().bench.has(p))
			rest.sort_custom(func(a, b): return a.pos < b.pos if a.pos != b.pos else a.rating > b.rating)
			spare.append_array(rest)
		scroll = clampf(scroll, 0, most())
		all()

	func all() -> void:
		queue_redraw()
		page.row.queue_redraw()
		page.above.queue_redraw()

	func most() -> float:
		return maxf(0, spare.size() * STEP + 14 - page.row.size.x)

	## where a place is, moved a little by the sliders
	func spot(i: int) -> Vector2:
		var q: Array = plan().places()[i]
		var x: float = q[1]
		var y: float = q[2]
		if i > 0:
			x += plan().t(4) * (3.0 if q[0] <= 3 else 1.6) + (plan().t(0) * 2.0 if q[0] != 2 else 0.0)
			y = clampf(50 + (y - 50) * (1 + plan().t(3) * .10), 9, 87)
		return page.B.position - position + Vector2(x, y) * .01 * page.B.size

	func seat(k: int) -> Vector2:
		return page.row.position - position + Vector2(20 + k * STEP - scroll, 17)

	func man(slot: Array) -> Footballer:
		if slot.is_empty():
			return null
		if slot[0]:
			return spare[slot[1]] if slot[1] < spare.size() else null
		return plan().xi[slot[1]]

	func find(p: Vector2, wide_ := 25.0) -> Array:
		var out := []
		var near := wide_
		for i in 11:
			var d := (spot(i) + Vector2(0, 4)).distance_to(p)
			if d < near:
				near = d
				out = [false, i]
		if p.y > page.row.position.y - position.y - 4:
			for k in spare.size():
				var d := (seat(k) + Vector2(0, 5)).distance_to(p)
				if d < near:
					near = d
					out = [true, k]
		return out

	func colours(p: Footballer) -> Array:
		return Skinned.disc(page.g.c.club, p)

	func name_under(on: CanvasItem, s: String, p: Vector2, size_: float, color: Color, wide_ := 0.0) -> void:
		Look.put(on, s, p.x + .5, p.y + .9, size_, Color(.03, .12, .05, .75), Look.semi(), 1, wide_)
		Look.put(on, s, p.x, p.y, size_, color, Look.semi(), 1, wide_)

	func _draw() -> void:
		var b: Rect2 = page.B
		b.position -= position
		Look.box(self, b, Color("#3f8c3c"), 4)
		for k in range(1, 11, 2):
			draw_rect(Rect2(b.position.x + b.size.x / 11.0 * k, b.position.y, b.size.x / 11.0, b.size.y), Color("#397f37"))
		var c := Color(Look.CHALK, .85)
		var m := b.size.x / 105.0
		for r: Rect2 in [Rect2(2, 2, 101, 61), Rect2(2, 13.5, 15.5, 38), Rect2(87.5, 13.5, 15.5, 38), Rect2(2, 23.8, 5.2, 17.4), Rect2(97.8, 23.8, 5.2, 17.4)]:
			draw_rect(Rect2(b.position + r.position * m, r.size * m), c, false, 1.7, true)
		draw_line(b.position + Vector2(52.5, 2) * m, b.position + Vector2(52.5, 63) * m, c, 1.7, true)
		draw_arc(b.position + Vector2(52.5, 32.5) * m, 8.6 * m, 0, TAU, 60, c, 1.7, true)
		if sel.is_empty() and not drag:
			_runs()
		var place := -1
		if not sel.is_empty() and not sel[0]:
			place = plan().places()[sel[1]][0]
		var chosen := man(sel)
		for i in 11:
			var p := plan().xi[i]
			var q := spot(i)
			if p == null:
				draw_arc(q, 14, 0, TAU, 40, Color(Look.CHALK, .5), 1.5, true)
				continue
			if drag and grab == [false, i]:
				draw_arc(q, 14, 0, TAU, 40, Color(Look.CHALK, .5), 1.5, true)
				continue
			var s := colours(p)
			if sel == [false, i]:
				draw_circle(q, 20, Color(Look.CHALK, .9), true, -1, true)
			Look.disc(self, q, 16, p.num, p.energy, s[0], s[1])
			var here: int = plan().places()[i][0]
			var worse := p.rating - p.at(here)
			var ink := Look.FLARE if worse > 9 or not p.can_play(page.g.c.w.day) else Look.LAMP if worse > 3 else Look.CHALK
			if chosen and chosen != p:                                       # what would the chosen man be worth in this place?
				name_under(self, "%d here" % roundi(chosen.at(here)), q + Vector2(0, 23.5), 10.5, Look.CHALK)
			else:
				name_under(self, p.last(), q + Vector2(0, 23.5), 11, ink, 78)

	## arrows for the runs that the sliders ask for
	func _runs() -> void:
		var t0 := plan().t(0)
		var wide_ := plan().t(3)
		for i in range(1, 11):
			var q: Array = plan().places()[i]
			var a := spot(i)
			var side := 1.0 if q[2] > 50 else -1.0
			if q[0] in [1, 3] and t0 > .12 and (side < 0 or t0 > .45):       # full backs go forward: one of them, or both
				_run(a + Vector2(19, -4 * side), a + Vector2(80 + 90 * t0, 4 * side), 14 * side)
			elif q[0] in [7, 8] and wide_ < .55:                             # wingers come inside
				_run(a + Vector2(6, -19 * side), a + Vector2(26, -62 * side), 8)
			elif q[0] in [7, 8]:                                             # or go down the line
				_run(a + Vector2(18, 4 * side), a + Vector2(64, 8 * side), 4 * side)

	func _run(a: Vector2, b: Vector2, bend: float) -> void:
		b = b.clamp(page.B.position - position + Vector2(12, 12), page.B.end - position - Vector2(12, 12))
		var mid := (a + b) * .5 + (b - a).orthogonal().normalized() * -bend
		var last := a
		var n := int(a.distance_to(b) / 4.5)
		for k in range(1, n + 1):
			var t := float(k) / n
			var p := a.lerp(mid, t).lerp(mid.lerp(b, t), t)
			if k % 2:
				draw_line(last, p, Look.LAMP, 1.5, true)
			last = p
		var d := (b - mid).normalized()
		draw_polyline(PackedVector2Array([b - d.rotated(.5) * 9, b, b - d.rotated(-.5) * 9]), Look.LAMP, 1.5, true)

	func draw_row(on: Control) -> void:
		var place := -1
		if not sel.is_empty() and not sel[0]:
			place = plan().places()[sel[1]][0]
		var n := plan().bench.size()
		var day: int = page.g.c.w.day
		for k in spare.size():
			var q := seat(k) + position - on.position
			if q.x < -24 or q.x > on.size.x + 24:
				continue
			var p := spare[k]
			if k == n:
				on.draw_line(Vector2(q.x - STEP * .5, 2), Vector2(q.x - STEP * .5, 38), Look.LINE, 1.2)
			if drag and grab == [true, k]:
				on.draw_arc(q, 12, 0, TAU, 40, Color(Look.CHALK, .5), 1.5, true)
				continue
			var s := colours(p)
			if sel == [true, k]:
				on.draw_circle(q, 16.5, Look.CHALK, true, -1, true)
			var ready := p.can_play(day)
			Look.disc(on, q, 13.5, p.num, p.energy, s[0], s[1], 1.0 if ready else .45)
			var under := p.last()
			var ink := Look.CHALK
			if not ready:
				under = "hurt" if p.hurt > day else "banned"
				ink = Look.FLARE
			elif place >= 0:
				under = "%d here" % roundi(p.at(place))
				ink = Look.CHALK if (p.pos == 0) == (place == 0) else Color(Look.HAZE, .5)
			Look.put(on, under, q.x, q.y + 21, 10.5, ink, Look.slim(), 1, STEP - 1)

	func draw_above(on: Control) -> void:
		if drag:
			var p := man(grab)
			var s := colours(p)
			var q := at + position - on.position
			on.draw_circle(q + Vector2(1.5, 3), 19, Color(0, 0, 0, .35), true, -1, true)
			Look.disc(on, q, 19, p.num, p.energy, s[0], s[1])
		elif man(sel):
			var p := man(sel)
			var day: int = page.g.c.w.day
			var t := "%s, %s, rating %d, energy %d" % [p.name, Footballer.PLACE[p.pos].to_lower(), roundi(p.rating), roundi(p.energy)]
			if not p.also.is_empty():
				t += ", also %s" % " and ".join(Array(p.also).slice(0, 2).map(func(k): return Footballer.POS[k]))
			if p.hurt > day:
				t += ", back on %s" % Day.date(p.hurt)
			var w := minf(Look.width(t, 11.5, Look.semi()) + 20, 440)
			var x: float = page.B.get_center().x
			Look.box(on, Rect2(x - w * .5, page.B.position.y - 6, w, 22), Color(.03, .055, .094, .92), 5)
			Look.put(on, t, x, page.B.position.y + 5, 11.5, Look.CHALK, Look.semi(), 1, w - 16)

	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			accept_event()
			if e.pressed:
				grab = find(e.position)
				from = e.position
				at = e.position
				drag = false
				roll = false
				start = scroll
				speed = 0
				if not grab.is_empty() and man(grab) == null:
					grab = []
				if e.position.y > page.row.position.y - position.y - 6 and grab.is_empty():
					roll = true
			else:
				if drag:
					var to := find(at, 34)
					if not to.is_empty() and to != grab:
						change(grab, to)
				elif not roll and not grab.is_empty():
					if sel.is_empty():
						sel = grab
					elif sel == grab:
						sel = []
					elif sel[0] and grab[0]:
						sel = grab
					else:
						var one := sel
						sel = []
						change(one, grab)
				elif not roll:
					sel = []
				drag = false
				grab = []
				all()
		elif e is InputEventMouseMotion and (not grab.is_empty() or roll):
			accept_event()
			var d: Vector2 = e.position - from
			if not drag and not roll and d.length() > 7:
				if grab[0] and absf(d.x) > absf(d.y) * 1.1:
					roll = true
				else:
					drag = true
					sel = []
			if roll:
				scroll = clampf(start - d.x, 0, most())
				speed = lerpf(speed, -e.velocity.x, .4)
			at = e.position
			all()

	func _process(dt: float) -> void:
		if grab.is_empty() and absf(speed) > 5:
			scroll = clampf(scroll + speed * dt, 0, most())
			speed *= exp(-dt * 3.4)
			page.row.queue_redraw()

	## two men change places
	func change(a: Array, b: Array) -> void:
		if a[0] and b[0]:
			return
		if a[0]:
			var x := a
			a = b
			b = x
		var one := man(a)                                                    # he is on the pitch
		var two := man(b)
		var day: int = page.g.c.w.day
		var place: int = plan().places()[a[1]][0]
		if two and not two.can_play(day) and b[0]:
			page.g.say("%s is hurt until %s" % [two.last(), Day.date(two.hurt)] if two.hurt > day else "%s is banned" % two.last())
			return
		if b[0] and (two.pos == 0) != (place == 0):
			page.g.say("Only a keeper goes in goal" if place == 0 else "%s is a keeper" % two.last())
			return
		if not b[0] and (a[1] == 0 or b[1] == 0):
			page.g.say("The keeper stays in goal")
			return
		if page.live:
			if b[0] and not page.may_come(two, one):
				return
			plan().xi[a[1]] = two
			if b[0]:
				plan().bench.erase(two)
				if one:
					plan().bench.append(one)
			else:
				plan().xi[b[1]] = one
			page.changed()
			return
		if b[0]:
			plan().xi[a[1]] = two
			var k := plan().bench.find(two)
			if k >= 0:
				if one and one.can_play(day):
					plan().bench[k] = one
				else:
					plan().bench.remove_at(k)
			elif one and one.can_play(day) and plan().bench.size() < 9:
				plan().bench.append(one)
		else:
			plan().xi[a[1]] = two
			plan().xi[b[1]] = one
		plan().repair(page.g.c.club.men, day)
		page.changed()


func _ready() -> void:
	field.page = self
	row.page = self
	above.page = self
	add(field)
	add(row)
	for s: String in Plan.NAMES:
		var t := add(Tap.new(s)) as Tap
		t.pad = 9
		t.tapped.connect(func(): _shape(s))
		chips.append(t)
	for k in 5:
		var s := add(Slide.new()) as Slide
		s.reach = 0
		s.moved.connect(func(v: float):
			plan().v[k] = v
			changed())
		sliders.append(s)
	add(best)
	add(dead)
	dead.tapped.connect(func(): g.sheet(TakersSheet.new().about(plan(), func():
		if live:
			live.corner_men()
		changed())))
	add(undo)
	add(above)
	above.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	best.tapped.connect(func():
		plan().pick(g.c.club.men, g.c.w.day)
		field.sel = []
		changed())
	undo.tapped.connect(_undo)


func plan() -> Plan:
	return now_ if live else g.c.club.plan


func open(_what = null) -> void:
	if live:
		var m := live.me()
		now_ = Plan.new()
		now_.shape = m.plan.shape
		now_.v = m.plan.v.duplicate()
		now_.known = m.plan.known
		now_.takes = m.plan.takes
		now_.xi.assign(m.on)
		now_.bench.assign(m.bench)
	else:
		plan().repair(g.c.club.men, g.c.w.day)
	var p := plan()
	field.sel = []
	field.scroll = 0
	was = p.shown()
	kept = {"shape": p.shape, "v": p.v.duplicate(), "xi": p.xi.duplicate(), "bench": p.bench.duplicate()}
	on_day = g.c.w.day


## during a match: is there a change left for him?
func may_come(p: Footballer, out: Footballer) -> bool:
	var m := live.me()
	if m.on.has(p):
		return true
	if out == null:
		g.say("A man sent off cannot be replaced")
		return false
	var n := 0
	for q in now_.xi:
		if q and not m.on.has(q):
			n += 1
	if not m.on.has(out):                                                    # he was only just put there
		n -= 1
	if n >= m.changes:
		g.say("No changes left")
		return false
	return true


func changes_left() -> int:
	var n := live.me().changes
	for q in now_.xi:
		if q and not live.me().on.has(q):
			n -= 1
	return n


## the board as it is now goes to the pitch
func _to_the_pitch() -> void:
	var m := live.me()
	var gone := m.on.filter(func(p): return p != null and not now_.xi.has(p))
	for j in 11:
		var p := now_.xi[j]
		if p and not m.on.has(p):
			var out: Footballer = m.on[j] if gone.has(m.on[j]) else gone[0]
			gone.erase(out)
			live.swap(m.on.find(out), p)
	live.arrange(now_.shape, now_.xi)
	m.plan.v = now_.v.duplicate()
	live.sliders()


func _undo() -> void:
	var p := plan()
	p.shape = kept.shape
	p.v = kept.v.duplicate()
	p.xi.assign(kept.xi)
	p.bench.assign(kept.bench)
	field.sel = []
	changed()


func _same() -> bool:
	var p := plan()
	return p.shape == kept.shape and p.v == kept.v and p.xi == kept.xi and p.bench == kept.bench


func _shape(s: String) -> void:
	var p := plan()
	if p.shape != s:
		if live:
			_reshape(s)
		else:
			p.reshape(s, g.c.w.day)
			p.repair(g.c.club.men, g.c.w.day)
		field.sel = []
		changed()


## another formation during a match: the same men, everybody where he is best; the gap of a man sent off is in attack
func _reshape(s: String) -> void:
	var men: Array[Footballer] = []
	for q in now_.xi:
		if q:
			men.append(q)
	var spare := now_.bench.duplicate()
	now_.shape = s
	now_.pick(men, -1000000, 0.0)
	now_.bench.assign(spare)


func changed() -> void:
	fresh()
	g.fresh_arc()


func fresh() -> void:
	if on_day != g.c.w.day:
		open()
	var h := high()
	var w := wide()
	var p := plan()
	field.position = Vector2(66, 40)
	field.size = Vector2(480, h - 40)
	row.position = Vector2(120, h - 47)
	row.size = Vector2(418, 44)
	field.look()
	var x := 552.0
	var y := 47.0
	for t in chips:
		var wd := t.wide()
		if x + wd > w - 8:
			x = 552
			y += 33
		t.at(x, y, wd, 28)
		t.kind = "full" if t.text == p.shape else "line"
		t.queue_redraw()
		x += wd + 5
	undo.at(w - 58, 80, 50, 28)
	undo.visible = not _same()
	for k in 5:
		sliders[k].at(668, 125 + k * 23.5, w - 52 - 7 - 668, 23.5)
		sliders[k].put_value(p.v[k])
	best.at(w - 100, 247, 92, 28)
	best.visible = live == null
	dead.at(552, h - 56, 92, 30)
	super()


func veil() -> Array:
	return [.93, .93, .93]


func arc() -> Array:
	if live:
		return ["Use this", "now"]
	var m := g.c.next_match()
	if m.is_empty():
		return ["Use this", ""]
	if m[0] <= g.c.w.day:
		return g.day_button()
	return ["Use this", "for %s" % (Day.WEEK[Day.week(m[0])] if m[0] - g.c.w.day < 7 else Day.date(m[0]))]


func arc_tapped() -> void:
	if live:
		_to_the_pitch()
		used.emit()
		return
	if not g.c.match_today().is_empty():
		g.day_tapped()
		return
	g.go("office")
	g.say("The team is set")


func _draw() -> void:
	var p := plan()
	var w := wide()
	var h := high()
	if live:
		draw_rect(Rect2(-60, 0, w + 120, h), Color(Look.NIGHT, .94))
		var c := live.c
		Look.put(self, "%s %d – %d %s, minute %d" % [c.sides[0].club.short, live.score.x, live.score.y, c.sides[1].club.short, int(live.clock)], 76, 24, 16, Look.CHALK, Look.head())
		var n := changes_left()
		Look.put(self, "%d change%s left" % [n, "" if n == 1 else "s"], w - 12, 24, 12.5, Look.HAZE, null, 2)
	Look.put(self, "Bench", 76, h - 30, 12.5, Look.HAZE)
	var last := chips[-1]
	Look.put(self, "The team knows it: %d%%" % roundi(p.known.get(p.shape, 0.0)), last.position.x + last.size.x + 10, last.position.y + 14, 11.5, Look.HAZE)
	for k in 5:
		var y := 125 + k * 23.5
		Look.put(self, Plan.SLIDERS[k][0], 552, y, 12.5, Look.CHALK, Look.semi())
		Look.put(self, Plan.SLIDERS[k][1], 661, y, 11, Look.HAZE, null, 2)
		Look.put(self, Plan.SLIDERS[k][2], w - 52, y, 11, Look.HAZE)
	var now := p.shown()
	for k in 4:
		var y := 252 + k * 21.5
		if k:
			draw_line(Vector2(552, y - 10.7), Vector2(730, y - 10.7), Look.THIN, 1)
		var d := roundi(now[k]) - roundi(was[k])
		var ink := Look.CHALK if d == 0 else Look.FIT if (d > 0) != (k == 3) else Look.FLARE
		Look.put(self, ["Attack", "Midfield", "Defence", "Energy used"][k], 552, y, 12.5)
		Look.put(self, str(roundi(was[k])), 688, y, 12.5, Look.HAZE, null, 2)
		Look.put(self, str(roundi(now[k])), 726, y, 14.5, ink, Look.head(), 2)
