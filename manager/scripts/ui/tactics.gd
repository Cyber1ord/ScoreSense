extends Page
## The line-up: the eleven as round badges on the pitch, the bench and everybody else beside it, the tools on the left. Everybody can be taken with the finger.
var top := PitchBoard.new()
var field := Field.new()
var seats := Seats.new()
var above := Above.new()
var chips: Array[Tap] = []
var more := Tap.new("Strategies", "full", 12.5)                              # opens the menu above it
var menu := Strategies.new()
var style := Tap.new("Style of play")
var dead := Tap.new("Set pieces")
var best := Tap.new("Best eleven")
var rail := Rail.new()
var undo := Tap.new("Undo", "bare", 11.5)
var order := Tap.new("Orders", "blue", 11.5)                                 # what one man is asked to do
var soon := Tap.new("Changes", "blue", 11.5)                                 # planned changes
var live: LiveMatch                                                          # during a match: the men on the pitch and the bench instead of the plan for the next one
var now_: Plan
signal used
var was := PackedFloat32Array()                                              # attack, midfield, defence, teamwork and energy when he came to this page
var kept := {}
var on_day := 0
const CARD := Vector2(94, 52)
const GAP := 3.0
const NUMBERS := ["Attack", "Midfield", "Defence", "Teamwork", "Energy"]


## the men who do not play, as cards that can be pushed up and down
class Seats extends Control:
	var page: Page
	func _init() -> void:
		clip_contents = true
		mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		page.field.draw_seats(self)


## the tools on the left edge, and while a man hangs on the finger what he would be worth in every place
class Rail extends Control:
	var page: Page
	var _down := -1
	const TOOLS := [["pack", "Condition"], ["ways", "Best"], ["aim", "Set piece"], ["shape", "Style"], ["counter", "Changes"], ["squad", ""], ["tactics", "Saved"]]
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
	func some() -> Array:
		return [0, 1, 2, 3, 6, 4, 5] if page.live == null else [2, 3, 6, 4]
	func box_(k: int) -> Rect2:
		var h := (size.y + 5) / 7.0
		return Rect2(0, k * h, size.x, h - 5)
	func _draw() -> void:
		var f = page.field
		var p: Footballer = f.man(f.grab) if f.drag else null
		if p and p.pos:
			var z := 9
			var h := (size.y + 2) / float(z)
			var now := -1
			if not f.goal.is_empty() and not f.goal[0]:
				now = f.plan().places()[f.goal[1]][0]
			elif not f.grab[0] and f.on_grass(f.grass()):
				var v: Vector2 = f.grass()
				now = Plan.zone(clampf(v.x, 12, 92), clampf(v.y, 6, 94))
			for k in z:
				var r := Rect2(0, k * h, size.x, h - 2)
				var w := p.at(k + 1)
				var good := w >= p.rating - 3
				Look.box(self, r, Look.tone(k + 1) if now == k + 1 else Color(Look.tone(k + 1), .42) if good else Color(.05, .07, .10, .8), 3, Color.WHITE if now == k + 1 else Color(0, 0, 0, 0), 1.4)
				Look.put(self, Footballer.POS[k + 1], 5, r.get_center().y, 10, Color.WHITE, Look.bold())
				Look.put(self, str(roundi(w)), size.x - 5, r.get_center().y, 11.5, Color.WHITE if good else Look.HAZE, Look.head(), 2)
			return
		for i in some().size():
			var k: int = some()[i]
			var r := box_(i)
			var on: bool = k == 5 and page.g.c.eleven == 1
			Look.gloss(self, r, Look.GO if on else Look.BLUE, _down == i, 5)
			if k == 5:
				Look.put(self, "2nd" if on else "1st", r.get_center().x, r.get_center().y - 5, 15, Look.go_ink() if on else Look.CHALK, Look.head(), 1)
				Look.put(self, "eleven", r.get_center().x, r.end.y - 9, 8.6, Look.go_ink() if on else Look.CHALK, Look.semi(), 1)
				continue
			draw_texture_rect(Look.icon(TOOLS[k][0]), Rect2(r.get_center().x - 9, r.get_center().y - 15, 18, 18), false, Look.CHALK)
			Look.put(self, TOOLS[k][1], r.get_center().x, r.end.y - 9, 8.6, Look.CHALK, Look.semi(), 1)
	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			accept_event()
			var at := -1
			for i in some().size():
				if box_(i).grow(2).has_point(e.position):
					at = i
			if e.pressed:
				_down = at
			else:
				if at >= 0 and at == _down:
					Beep.play("switch" if some()[at] == 5 else "tap")
					page.tool(some()[at])
				_down = -1
			queue_redraw()


## what is under the finger, above everything else
class Above extends Control:
	var page: Page
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		page.field.draw_above(self)


class Field extends Control:
	var page: Page
	var sel := []                                                            # [beside the pitch?, which]
	var grab := []
	var from := Vector2.ZERO
	var at := Vector2.ZERO
	var goal := []                                                           # where he would land now
	var drag := false
	var roll := false
	var scroll := 0.0
	var start := 0.0
	var speed := 0.0
	var _since := 0                                                          # when the finger went down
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
		page.seats.queue_redraw()
		page.above.queue_redraw()

	func most() -> float:
		return maxf(0, maxf(seat(spare.size() - 1).end.y, seat(maxi(0, spare.size() - 2)).end.y) + scroll + 6 - page.seats.size.y) if not spare.is_empty() else 0.0

	## where a place is, moved a little by the sliders: percent of the pitch
	func place(i: int) -> Vector2:
		var q: Array = plan().places()[i]
		var x: float = q[1]
		var y: float = q[2]
		if i > 0:
			x += plan().t(4) * (3.0 if q[0] <= 3 else 1.6) + (plan().t(0) * 2.0 if q[0] != 2 else 0.0)
			y = clampf(50 + (y - 50) * (1 + plan().t(3) * .10), 9, 87)
		return Vector2(x, y)

	func spot(i: int) -> Vector2:
		return page.top.spot(place(i)) - position

	## a badge beside the pitch: two rows, the second half a step lower. Below the bench everybody else
	func seat(k: int) -> Rect2:
		var n := plan().bench.size()
		var y := -scroll
		if k >= n:
			@warning_ignore("integer_division")
			y += ((n + 1) / 2) * (page.CARD.y + page.GAP) + (24 if n % 2 == 0 else 6) + 24
			k -= n
		@warning_ignore("integer_division")
		y += (k / 2) * (page.CARD.y + page.GAP) + (24 if k % 2 else 0)
		var w: float = (page.seats.size.x - page.GAP) * .5
		return Rect2((k % 2) * (w + page.GAP), y, w, page.CARD.y)

	func man(slot: Array) -> Footballer:
		if slot.is_empty():
			return null
		if slot[0]:
			return spare[slot[1]] if slot[1] < spare.size() else null
		return plan().xi[slot[1]]

	func find(p: Vector2, wide_ := 34.0) -> Array:
		var s: Vector2 = p + position - page.seats.position
		if Rect2(Vector2(-6, 0), page.seats.size + Vector2(12, 0)).has_point(s):
			for k in spare.size():
				if seat(k).grow(page.GAP * .5).has_point(s):
					return [true, k]
			return []
		var out := []
		var near := wide_
		for i in 11:
			var q := spot(i)
			var d := q.distance_to(p)
			if d < near:
				near = d
				out = [false, i]
		return out

	## a man as a round badge: his place above on its colour, what he is worth there below on black, his form, his name, his energy
	func plate(on: CanvasItem, p: Footballer, at_: Vector2, here: int, value: float, strong := false, al := 1.0) -> void:
		var worse := p.rating - p.at(here)
		var ink := Look.CHALK
		if worse > 9 or not p.can_play(page.g.c.w.day):
			ink = Look.FLARE
		elif worse > 3:
			ink = Look.LAMP
		var o := at_ - Vector2(0, 8)
		var z := 17.0
		if strong:
			on.draw_circle(o, z + 4.5, Color(1, 1, 1, al), true, -1, true)
		on.draw_circle(o + Vector2(0, 1.6), z + 1.6, Color(0, 0, 0, .35 * al), true, -1, true)
		var col := Look.tone(here)
		on.draw_circle(o, z + 1, Color(col.lightened(.28), al), true, -1, true)
		on.draw_circle(o, z - .6, Color(col, al), true, -1, true)
		var low := PackedVector2Array()
		for k in 17:
			low.append(o + Vector2.from_angle(PI * k / 16.0) * (z - 2.2))
		on.draw_colored_polygon(low, Color(.055, .065, .08, al))
		var dark := Color(.13, .09, 0, al) if here == 0 else Color(1, 1, 1, al)
		Look.put(on, Footballer.POS[here], o.x, o.y - 7.6, 9.4, dark, Look.bold(), 1)
		Look.put(on, str(roundi(value)), o.x, o.y + 6.6, 13.4, Color(1, 1, 1, al), Look.head(), 1)
		on.draw_circle(o + Vector2(z - .5, z - 6), 6.0, Color(0, 0, 0, .75 * al), true, -1, true)
		Look.form(on, o + Vector2(z - .5, z - 6), p.form, 8.4, al)
		var name_ := p.last()
		var w := minf(Look.width(name_, 10.4, Look.semi()), 84)
		for d: Vector2 in [Vector2(.8, .9), Vector2(-.8, .5), Vector2(0, 1.3)]:
			Look.put(on, name_, o.x + d.x, o.y + z + 8.5 + d.y, 10.4, Color(0, 0, 0, .72 * al), Look.semi(), 1, 84)
		Look.put(on, name_, o.x, o.y + z + 8.5, 10.4, Color(ink, al), Look.semi(), 1, 84)
		if plan().job(p):                                                    # a sign for what he has been asked to do
			var b := Rect2(o.x - z - 5, o.y + z - 13, 14, 14)
			Look.box(on, b, Look.LAMP, 4)
			on.draw_texture_rect(Look.icon(Plan.JOBS[plan().job(p)][1]), b.grow(-2), false, Color("#221800"))
		if plan().taker(5, plan().xi) == p:                                  # the captain
			var b := Rect2(o.x + z - 8, o.y + z - 11, 13, 13)
			Look.box(on, b, Color.WHITE, 3)
			Look.put(on, "C", b.get_center().x, b.get_center().y - .3, 9.6, Color("#15181c"), Look.bold(), 1)
		if not p.knacks().is_empty():                                        # small yellow points: his special skills
			for k in p.knacks().size():
				on.draw_circle(o + Vector2(-z - 1.0, -7.5 + k * 5.4), 2.0, Color(Look.LAMP, al), true, -1, true)
		var e := Rect2(o.x - 21, o.y + z + 15.5, 42, 3)
		Look.box(on, e, Color(0, 0, 0, .7 * al), 1.5)
		Look.pill(on, Rect2(e.position, Vector2(maxf(3, e.size.x * p.energy * .01), e.size.y)), Color(Look.level(p.energy), al))

	func _draw() -> void:
		var chosen := man(sel) if not drag else man(grab)
		var order := range(11)
		order.sort_custom(func(a, b): return place(a).y < place(b).y)
		if sel.is_empty() and not drag:
			_runs()
		for i: int in order:
			var p := plan().xi[i]
			var q := spot(i)
			if drag and grab == [false, i]:
				if goal.is_empty() and i:
					_where()
				continue
			var here: int = plan().places()[i][0]
			if p == null:
				Look.box(self, Rect2(q.x - 26, q.y, 52, 16), Look.hue(Color(0.054, 0.075, 0.098), Color(0.087, 0.094, 0.104), .8), 4)
				Look.put(self, "Nobody", q.x, q.y + 8, 10.8, Look.FLARE, Look.semi(), 1)
				continue
			var on := sel == [false, i] or drag and goal == [false, i]
			if chosen and chosen != p and (chosen.pos == 0) == (here == 0):  # what would the chosen man be worth in this place?
				plate(self, p, q, here, chosen.at(here), on)
			else:
				plate(self, p, q, here, p.at(here), on)

	## the grass under the finger, as a place of the plan
	func grass() -> Vector2:
		var v: Vector3 = page.top.under(at + position + Vector2(0, 10))
		var x := (v.x / PitchBoard.L + .5) * 100
		var y := (v.z / PitchBoard.B + .5) * 100
		for turn in 2:                                                       # the sliders move everybody a little: what he sees is what he gets
			var z := Plan.zone(clampf(x, 12, 92), clampf(y, 6, 94))
			var back_ := plan().t(4) * (3.0 if z <= 3 else 1.6) + (plan().t(0) * 2.0 if z != 2 else 0.0)
			if turn:
				return Vector2(x - back_, 50 + (y - 50) / (1 + plan().t(3) * .10))
		return Vector2(x, y)

	func on_grass(v: Vector2) -> bool:
		return v.x > 4 and v.x < 100 and v.y > -2 and v.y < 102

	## a dashed ring on the grass where he would stand, and the part of the pitch that belongs to the position
	func _where() -> void:
		var v := grass()
		if not on_grass(v):
			page.top.hot = Rect2()
			return
		v = v.clamp(Vector2(12, 6), Vector2(92, 94))
		var z := Plan.zone(v.x, v.y)
		page.top.hot = PitchBoard.ZONES[z]
		page.top.queue_redraw()
		var o: Vector2 = page.top.spot(v) - position
		for k in 12:
			draw_arc(o, 25, TAU * k / 12, TAU * (k + .6) / 12, 6, Color(1, .92, .55), 3.2, true)

	## arrows on the grass for the runs that the sliders ask for
	func _runs() -> void:
		var t0 := plan().t(0)
		var wide_ := plan().t(3)
		for i in range(1, 11):
			var q: Array = plan().places()[i]
			var a := place(i)
			var side := 1.0 if q[2] > 50 else -1.0
			if q[0] in [1, 3] and t0 > .12 and (side < 0 or t0 > .45):       # full backs go forward: one of them, or both
				_run(a + Vector2(5, 0), a + Vector2(17 + 20 * t0, side), 3 * side)
			elif q[0] in [7, 8] and wide_ < .55:                             # wingers come inside
				_run(a + Vector2(3.4, -2 * side), a + Vector2(8, -20 * side), 3)
			elif q[0] in [7, 8]:                                             # or go down the line
				_run(a + Vector2(4, 0), a + Vector2(15, 3 * side), side)

	func _run(a: Vector2, b: Vector2, bend: float) -> void:
		b = b.clamp(Vector2(3, 4), Vector2(97, 95))
		var mid := (a + b) * .5 + (b - a).orthogonal().normalized() * -bend
		var pts := PackedVector2Array()
		for k in 15:
			var t := k / 14.0
			pts.append(page.top.spot(a.lerp(mid, t).lerp(mid.lerp(b, t), t)) - position)
		for k in range(0, 14, 2):
			draw_line(pts[k], pts[k + 1], Color(Look.LAMP, .9), 1.7, true)
		var d := (pts[14] - pts[12]).normalized()
		draw_polyline(PackedVector2Array([pts[14] - d.rotated(.5) * 8, pts[14], pts[14] - d.rotated(-.5) * 8]), Color(Look.LAMP, .9), 1.7, true)

	func draw_seats(on: Control) -> void:
		var here := -1
		if not sel.is_empty() and not sel[0]:
			here = plan().places()[sel[1]][0]
		var n := plan().bench.size()
		var day: int = page.g.c.w.day
		for k in spare.size():
			var r := seat(k)
			if k == n:
				Look.put(on, "Not on the bench", 1, r.position.y - 9, 10.8, Look.HAZE)
				on.draw_line(Vector2(96, r.position.y - 9), Vector2(on.size.x - 6, r.position.y - 9), Color(Look.HAZE, .35), 1)
			if r.end.y < 0 or r.position.y > on.size.y:
				continue
			var p := spare[k]
			if drag and grab == [true, k]:
				on.draw_arc(Vector2(r.get_center().x, r.position.y + 19), 17, 0, TAU, 40, Color(Look.CHALK, .3), 1.4, true)
				continue
			card(on, r, p, sel == [true, k] or drag and goal == [true, k], p.can_play(day), here)
		if most() > 0:
			var h := on.size.y * on.size.y / (on.size.y + most())
			Look.pill(on, Rect2(on.size.x - 2, scroll / most() * (on.size.y - h), 2, h), Color(Look.CHALK, .28))

	func card(on: CanvasItem, r: Rect2, p: Footballer, strong: bool, ready: bool, here := -1) -> void:
		var at_ := here if here >= 0 and (p.pos == 0) == (here == 0) else p.pos
		plate(on, p, Vector2(r.get_center().x, r.position.y + 27), at_, p.at(at_), strong, 1.0 if ready else .5)
		if not ready:
			Look.box(on, Rect2(r.get_center().x - 21, r.position.y + 12, 42, 14), Look.FLARE, 3)
			Look.put(on, "Hurt" if p.hurt > page.g.c.w.day else "Banned", r.get_center().x, r.position.y + 19, 9.4, Color.WHITE, Look.bold(), 1)

	func draw_above(on: Control) -> void:
		if not drag:
			return
		var p := man(grab)
		if p == null:
			return
		var q := at + position - on.position
		var here := -1
		if not goal.is_empty() and not goal[0]:
			here = plan().places()[goal[1]][0]
		if grab[0]:
			card(on, Rect2(q - Vector2(47, 50), page.CARD), p, true, true, here)
		elif goal.is_empty() and grab[1] and on_grass(grass()):
			var v := grass()
			var z := Plan.zone(clampf(v.x, 12, 92), clampf(v.y, 6, 94))
			plate(on, p, q - Vector2(0, 14), z, p.at(z), true)
			var what: String = Footballer.PLACE[z]
			var wd := Look.width(what, 11, Look.semi()) + 16
			Look.box(on, Rect2(q.x - wd * .5, q.y - 67, wd, 19), Look.CHALK, 5)
			Look.put(on, what, q.x, q.y - 57.5, 11, Look.INK, Look.semi(), 1)
		else:
			plate(on, p, q - Vector2(0, 14), here if here >= 0 and (p.pos == 0) == (here == 0) else p.pos, p.at(here) if here >= 0 and (p.pos == 0) == (here == 0) else p.rating, true)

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
				_since = Time.get_ticks_msec()
				if not grab.is_empty() and man(grab) == null:
					grab = []
				if grab.is_empty() and e.position.x + position.x > page.seats.position.x - 6:
					roll = true
			else:
				page.top.held = -1
				page.top.hot = Rect2()
				page.top.queue_redraw()
				if drag:
					Beep.play("drop")
					if not goal.is_empty() and goal != grab:
						change(grab, goal)
					elif not grab[0] and grab[1] == 0:
						page.g.say("The keeper stays in goal")
					elif not grab[0] and goal.is_empty() and on_grass(grass()) and from.distance_to(at) > 12:
						var v := grass()                                     # a place of his own
						plan().put(grab[1], v.x, v.y)
						page.changed()
					elif grab[0] and at.x + position.x < page.seats.position.x - 10:
						page.g.say("Drop him on the man he shall replace")
				elif not roll and not grab.is_empty():
					if sel.is_empty() and not grab[0] and page.live == null:  # a man on the pitch: his card
						page.card.call_deferred(grab[1])
					elif sel.is_empty():
						sel = grab
					elif sel == grab:
						sel = []
					elif sel[0] and grab[0] and (sel[1] < plan().bench.size()) == (grab[1] < plan().bench.size()):
						sel = grab
					else:
						var one := sel
						sel = []
						change(one, grab)
				elif not roll:
					sel = []
				drag = false
				goal = []
				grab = []
				page.top.marked = sel[1] if not sel.is_empty() and not sel[0] else -1
				page.fresh()
		elif e is InputEventMouseMotion and (not grab.is_empty() or roll):
			accept_event()
			var d: Vector2 = e.position - from
			if not drag and not roll and d.length() > 7:
				if grab[0] and absf(d.y) > absf(d.x) * 1.4 and Time.get_ticks_msec() - _since < 190:   # a quick wipe moves the list; who rests on a man for a moment takes him, whichever way he goes
					roll = true
				else:
					Beep.play("pick")
					drag = true
					sel = []
					page.top.marked = -1
			at = e.position
			if roll:
				scroll = clampf(start - d.y, 0, most())
				speed = lerpf(speed, -e.velocity.y, .4)
			elif drag:
				goal = find(at, 400 if grab[0] else 21)                      # from the bench: always the nearest man
				if goal == grab:
					goal = []
				page.top.hot = Rect2()
				page.top.queue_redraw()
				if not grab[0]:                                              # he hangs on the finger
					page.top.held = grab[1]
					page.top.held_at = page.top.under(at + position + Vector2(0, 10))
				page.queue_redraw()
			all()

	func _process(dt: float) -> void:
		if grab.is_empty() and absf(speed) > 5:
			scroll = clampf(scroll + speed * dt, 0, most())
			speed *= exp(-dt * 3.4)
			page.seats.queue_redraw()

	## two men beside the pitch change places: on the bench only the order changes, otherwise one comes to the bench and the other leaves it
	func seats_change(a: int, b: int) -> void:
		var n := plan().bench.size()
		if page.live or a >= n and b >= n:
			return
		var one := spare[a]
		var two := spare[b]
		if a >= n or b >= n:
			var comes := one if a >= n else two
			if not comes.can_play(page.g.c.w.day):
				page.g.say("%s cannot play now" % comes.last())
				return
			var goes := two if a >= n else one
			if goes.pos == 0 and comes.pos != 0 and plan().bench.filter(func(q): return q.pos == 0).size() == 1:
				page.g.say("Keep one keeper on the bench")
				return
		if a < n:
			plan().bench[a] = two
		if b < n:
			plan().bench[b] = one
		page.changed()

	## two men change places
	func change(a: Array, b: Array) -> void:
		if a[0] and b[0]:
			seats_change(a[1], b[1])
			return
		if a[0]:
			var x := a
			a = b
			b = x
		var one := man(a)                                                    # he is on the pitch
		var two := man(b)
		var day: int = page.g.c.w.day
		var here: int = plan().places()[a[1]][0]
		if two and not two.can_play(day) and b[0]:
			page.g.say("%s is hurt until %s" % [two.last(), Day.date(two.hurt)] if two.hurt > day else "%s is banned" % two.last())
			return
		if b[0] and (two.pos == 0) != (here == 0):
			page.g.say("Only a keeper goes in goal" if here == 0 else "%s is a keeper" % two.last())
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
	for x in [field, seats, above]:
		x.page = self
	add(top)
	add(field)
	add(seats)
	for s: String in Plan.NAMES + [Plan.OWN]:
		var t := add(Tap.new(s, "line", 11.5)) as Tap
		t.pad = 8
		t.tapped.connect(func(): _shape(s))
		chips.append(t)
	add(rail)
	rail.page = self
	for t: Tap in [style, dead, best, undo, order, soon]:
		t.size_ = 11.5
		add(t)
	style.pad = 9
	dead.pad = 9
	style.tapped.connect(func(): g.sheet(PlaySheet.new().about(self)))
	dead.tapped.connect(func(): g.sheet(TakersSheet.new().about(plan(), func():
		if live:
			live.corner_men()
		changed())))
	add(more)
	more.tapped.connect(func():
		menu.visible = not menu.visible
		fresh())
	add(above)
	above.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add(menu)
	menu.chosen.connect(strategy)
	best.tapped.connect(func():
		plan().pick(g.c.club.men, g.c.w.day)
		field.sel = []
		top.marked = -1
		changed())
	undo.tapped.connect(_undo)
	soon.tapped.connect(func(): g.sheet(LaterSheet.new().about(plan())))
	order.tapped.connect(func():
		var p := field.man(field.sel)
		if p == null or field.sel[0] or p.pos == 0:
			g.say("Touch a man on the pitch first")
			return
		g.sheet(OrderSheet.new().about(p, plan(), _them(), func():
			if live:
				live.orders()
			changed())))


func tool(k: int) -> void:
	match k:
		0: g.sheet(CareSheet.new())
		1: best.tapped.emit()
		2: dead.tapped.emit()
		3: style.tapped.emit()
		4: soon.tapped.emit()
		6: g.sheet(SavedSheet.new().about(self))
		5:
			g.c.switch_eleven(1 - g.c.eleven)
			field.sel = []
			top.marked = -1
			open()
			changed()
			g.say("%s plays" % Career.TWO[g.c.eleven])


## the four of the menu
func strategy(k: int) -> void:
	menu.visible = false
	fresh()
	match k:
		0: g.sheet(OptionsSheet.new().about(plan(), changed))
		1: dead.tapped.emit()
		2: g.sheet(ShapeSheet.new().about(self))
		3: g.sheet(MarkSheet.new().about(plan(), _them(), func():
			if live:
				live.orders()
			changed()))


## one of the saved strategies
func use(d: Dictionary) -> void:
	var p := plan()
	var men := p.shape
	if live:
		p.back_to(d)
		p.shape = men
		_reshape(d.shape)
	else:
		p.back_to(d)
		p.reshape(d.shape, g.c.w.day)
		p.repair(g.c.club.men, g.c.w.day)
	field.sel = []
	top.marked = -1
	changed()


func plan() -> Plan:
	return now_ if live else g.c.club.plan


## the card of one man: position, task, somebody from the bench for him
func card(j: int) -> void:
	if plan().xi[j] == null:
		field.sel = [false, j]
		top.marked = j
		fresh()
		return
	Beep.play("tap")
	g.sheet(RoleSheet.new().about(self, j, field.get_global_transform() * (field.spot(j) - Vector2(0, 8)), _them()))


## from his card: now he chooses who comes in for him
func bench_for(j: int) -> void:
	field.sel = [false, j]
	top.marked = j
	fresh()
	g.say("Now touch the man who comes in for %s" % plan().xi[j].last())


## the eleven of the opponent: those on the pitch, or those of the next match
func _them() -> Array:
	if live:
		return live.c.sides[1 - live.mine].on
	var m := g.c.next_match()
	if m.is_empty():
		return []
	var it := g.other(m)
	if it.plan.xi.size() != 11:
		it.look(g.c.w.day)
	return it.plan.xi


func numbers() -> PackedFloat32Array:
	var p := plan()
	var n := p.shown()
	var e := 0.0
	var k := 0
	for q in p.xi:
		if q:
			e += q.energy
			k += 1
	return PackedFloat32Array([n[0], n[1], n[2], p.unity(), e / maxi(1, k), n[3]])


func open(_what = null) -> void:
	if live:
		var m := live.me()
		now_ = Plan.new()
		now_.shape = m.plan.shape
		now_.own = m.plan.own.duplicate(true)
		now_.v = m.plan.v.duplicate()
		now_.known = m.plan.known
		now_.takes = m.plan.takes
		now_.jobs = m.plan.jobs
		now_.later = m.plan.later
		now_.calls = m.plan.calls.duplicate()
		now_.xi.assign(m.on)
		now_.bench.assign(m.bench)
	else:
		plan().repair(g.c.club.men, g.c.w.day)
	var p := plan()
	field.sel = []
	field.scroll = 0
	top.marked = -1
	was = numbers()
	kept = {"shape": p.shape, "own": p.own.duplicate(true), "v": p.v.duplicate(), "calls": p.calls.duplicate(), "xi": p.xi.duplicate(), "bench": p.bench.duplicate(), "jobs": p.jobs.duplicate(true)}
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
	if n >= live.changes():
		g.say(live.no_change() if n == 0 else "No changes left")
		return false
	return true


func changes_left() -> int:
	var n := live.changes()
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
	live.arrange(now_.shape, now_.xi, now_.own)
	m.plan.v = now_.v.duplicate()
	m.plan.calls = now_.calls.duplicate()
	live.sliders()


func _undo() -> void:
	var p := plan()
	p.shape = kept.shape
	p.own = kept.own.duplicate(true)
	p.v = kept.v.duplicate()
	p.calls = kept.calls.duplicate()
	p.xi.assign(kept.xi)
	p.bench.assign(kept.bench)
	if live == null:
		p.jobs = kept.jobs.duplicate(true)
	field.sel = []
	top.marked = -1
	changed()


func _same() -> bool:
	var p := plan()
	return p.shape == kept.shape and (p.shape != Plan.OWN or p.own == kept.own) and p.v == kept.v and p.calls == kept.calls and p.xi == kept.xi and p.bench == kept.bench and (live != null or p.jobs == kept.jobs)


func _shape(s: String) -> void:
	var p := plan()
	if s == Plan.OWN and p.own.is_empty():
		g.say("Drag a man to any place on the grass: that is your own formation")
		return
	if p.shape != s:
		if live:
			_reshape(s)
		else:
			p.reshape(s, g.c.w.day)
			p.repair(g.c.club.men, g.c.w.day)
		field.sel = []
		top.marked = -1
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
	if live == null:
		plan().fitting()
	fresh()
	g.fresh_arc()


## the left edge of the cards beside the pitch
func side() -> float:
	return wide() - 204


func fresh() -> void:
	if on_day != g.c.w.day:
		open()
	var h := high()
	var w := wide()
	var p := plan()
	var x0 := 98.0 if live == null else 66.0
	var room := side() - 14 - x0
	var tall := minf(room * .66, h - 126)
	rail.position = Vector2(x0 - 52, 78)
	rail.size = Vector2(44, h - 78 - 8)
	rail.queue_redraw()
	top.at(x0, 78, room, tall)
	field.position = Vector2(x0 - 10, 40)
	field.size = Vector2(w - x0 + 10, h - 40)
	seats.position = Vector2(side(), 68)
	seats.size = Vector2(194, h - 68 - 92)
	top.show_men(p.xi, PackedVector2Array(range(11).map(func(i): return field.place(i))), [g.c.club.home_kit, Kits.keeper(g.c.club.home_kit, g.c.club.away_kit, 0)], g.c.w)
	field.look()
	var x := x0 + 2
	for k in chips.size():
		var t := chips[k]
		if k == chips.size() - 1:
			t.text = p.label() if p.shape == Plan.OWN else "Own"
		t.at(x, 45, t.wide(), 26)
		t.kind = "full" if (k == chips.size() - 1 if p.shape == Plan.OWN else t.text == p.shape) else "line"
		t.queue_redraw()
		x += t.wide() + 5
	more.at(top.position.x + top.size.x - 112, h - 40, 112, 30)
	more.text = "Close" if menu.visible else "Strategies"
	more.queue_redraw()
	menu.position = Vector2(top.position.x + top.size.x - menu.size.x, h - 48 - menu.size.y)
	style.visible = false
	dead.visible = false
	best.visible = false
	soon.visible = false
	undo.at(side() - 66, 45, 52, 26)
	undo.visible = not _same()
	var he := field.man(field.sel)
	var on: bool = he != null and not field.sel[0] and he.pos != 0
	order.text = "Orders: %s" % he.last() if on else "Orders"
	order.kind = "full" if on else "blue"
	order.at(x + 6, 45, order.wide(), 26)
	order.visible = live != null                                             # before a match that is on his card
	order.queue_redraw()
	seats.size.y = h - 68 - (56 if live == null else 92)
	super()


func veil() -> Array:
	return [.97, .97, .97]


func arc() -> Array:
	if live:
		return ["Use this", "now"]
	var m := g.c.next_match()
	if m.is_empty():
		return ["Use this", ""]
	if m[0] <= g.c.w.day:
		return ["Use this", "for today"]
	return ["Use this", "for %s" % (Day.WEEK[Day.week(m[0])] if m[0] - g.c.w.day < 7 else Day.date(m[0]))]


func arc_tapped() -> void:
	if live:
		_to_the_pitch()
		used.emit()
		return
	if not g.c.match_today().is_empty():
		g.go("before")
		return
	g.go("office")
	g.say("The team is set")


func _draw() -> void:
	var p := plan()
	var w := wide()
	var h := high()
	if live:
		draw_rect(Rect2(-60, 0, w + 120, h), Look.NIGHT)
	Look.breath(self, Rect2(top.position.x - 60, 10, top.size.x + 120, h + 40), 0.0)
	Look.ground(self, Rect2(-60, 38 if live == null else 0, w + 160, h))
	if live:
		var c := live.c
		Look.put(self, "%s %d – %d %s, minute %d" % [c.sides[0].club.short, live.score.x, live.score.y, c.sides[1].club.short, int(live.clock)], 22, 24, 16, Look.CHALK, Look.head())
		var n := changes_left()
		Look.put(self, "%d change%s left" % [n, "" if n == 1 else "s"], w - 12, 24, 12.5, Look.HAZE, null, 2)
	Look.put(self, "Bench", side(), 56, 15.5, Look.CHALK, Look.head())
	Look.put(self, "Hold a man and pull him", w - 10, 56, 10.6, Look.HAZE, null, 2)
	_foot(p, Rect2(top.position.x, h - 42, top.size.x - more.size.x - 8, 34))


## under the pitch: the five numbers of the team, or what the chosen man can do
func _foot(p: Plan, r: Rect2) -> void:
	var q := field.man(field.sel) if not field.drag else field.man(field.grab)
	if q == null:
		var now := numbers()
		var w := (r.size.x - 32) / 5.0
		for k in 5:
			var b := Rect2(r.position.x + k * (w + 8), r.position.y + 2, w, 30)
			Look.box(self, b, Look.CARD, 5)
			Look.put(self, NUMBERS[k], b.position.x + 6, b.get_center().y, 9.2, Look.HAZE)
			var d := roundi(now[k]) - roundi(was[k])
			var x := b.end.x - 5
			x -= Look.put(self, str(roundi(now[k])), x, b.get_center().y, 16, Look.CHALK if d == 0 else Look.FIT if d > 0 else Look.FLARE, Look.head(), 2)
		return
	var c := g.c
	Look.box(self, r.grow_individual(0, 3, 0, 1), Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .96), 5)
	Look.face(self, Rect2(r.position.x + 3, r.position.y, 32, 32), q)
	var x := r.position.x + 43
	Look.put(self, q.name, x, r.position.y + 10, 12.2, Look.CHALK, Look.bold(), 0, 124)
	var t := "%s, %d" % [Footballer.PLACE[q.pos], q.age(c.w.day)]
	if q.hurt > c.w.day:
		t = "hurt, back on %s" % Day.date(q.hurt)
	elif not q.also.is_empty():
		t = "%s, %d, also %s" % [Footballer.POS[q.pos], q.age(c.w.day), " and ".join(Array(q.also).slice(0, 2).map(func(k): return Footballer.POS[k]))]
	Look.put(self, t, x, r.position.y + 25, 10.8, Look.HAZE if q.hurt <= c.w.day else Look.FLARE, null, 0, 126)
	var list := [0, 1, 2, 3, 4, 5, 6, 8] if q.pos else [7, 0, 2, 5, 8]
	x = r.position.x + 176
	var step := (r.end.x - x - 4) / 8.0
	for k: int in list:
		Look.put(self, ["Pace", "Shot", "Pass", "Touch", "Defend", "Power", "Air", "Keep", "Legs"][k], x + step * .5, r.position.y + 8, 9.8, Look.HAZE, null, 1)
		var v := q.s[k]
		Look.put(self, str(roundi(v)), x + step * .5, r.position.y + 23, 15, Look.FIT if v >= 85 else Look.CHALK if v >= 60 else Look.HAZE, Look.head(), 1)
		x += step
