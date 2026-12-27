class_name RoleSheet extends Sheet
## A press on one of his men in the line-up: another position, another task, or somebody from the bench for him.
const SPOTS := {1: [[26, 86], [48, 88]], 2: [[22, 63], [22, 37], [20, 50], [23, 74], [23, 26]], 3: [[26, 14], [48, 12]], 4: [[44, 50], [43, 64], [43, 36]],
	5: [[57, 72], [59, 29], [55, 50]], 6: [[65, 50], [66, 68], [66, 32]], 7: [[78, 85]], 8: [[78, 15]], 9: [[86, 50], [84, 64], [84, 36]]}   # where a man could stand who changes his position alone
var page: Page                                                               # the line-up
var j := -1                                                                  # his number in the eleven
var man := Vector2.ZERO                                                      # where he is in the picture: he stays free
var rows: Array = []                                                         # [position, what is said about it]
var pick := 0
var swap := true
var partner := -1
var task := 0
var prey := -1
var them: Array = []
var chips: Array = []                                                        # [task, box]
var go := Tap.new("Do it", "go", 13)
var off := Tap.new("Swap with bench", "dark", 10.6)
var shut := Tap.new("", "bare")


func about(page_: Page, j_: int, at: Vector2, them_: Array) -> RoleSheet:
	page = page_
	them = them_
	j = j_
	man = at
	return self


func who() -> Footballer:
	return plan().xi[j]


func plan() -> Plan:
	return page.plan()


func here() -> int:
	return plan().places()[j][0]


func build() -> void:
	var p := who()
	man = get_global_transform().affine_inverse() * man                      # it came as a point of the screen
	box = Rect2(0, 0, 386, 318)
	box.position.x = clampf(man.x + 44, 12, size.x - box.size.x - 12) if man.x < size.x * .5 else clampf(man.x - 44 - box.size.x, 12, size.x - box.size.x - 12)
	box.position.y = clampf((size.y - box.size.y) * .5, 6, 44)
	rows = RoleSheet.choices(p, here())
	task = plan().job(p)
	prey = plan().jobs[p.id][1] if task == Plan.MARK else -1
	them = them.filter(func(q): return q != null and q.pos != 0)
	them.sort_custom(func(a, b): return a.rating + (4 if a.pos >= 5 else 0) > b.rating + (4 if b.pos >= 5 else 0))
	shut.sign_ = "close"
	shut.pad = 8
	add(shut.at(box.end.x - 38, box.position.y + 6, 30, 28)).tapped.connect(close)
	add(off).tapped.connect(_off)
	add(go).tapped.connect(_go)
	_look()


## the positions on the card: where he plays now, those he has learnt, and the best of the others
static func choices(p: Footballer, now_: int) -> Array:
	if p.pos == 0 or now_ == 0:
		return []
	var out := [[now_, "He plays here now"]]
	for q: int in [p.pos] + Array(p.also):
		if q != now_ and q != 0 and out.size() < 4 and not out.any(func(x): return x[0] == q):
			out.append([q, "Knows this position"])
	var rest := range(1, 10).filter(func(q): return not out.any(func(x): return x[0] == q))
	rest.sort_custom(func(a, b): return p.at(a) > p.at(b))
	for q: int in rest:
		if out.size() < 4:
			out.append([q, "Not his position, he can fill in"])
	return out


## who plays where he is to go, and loses least by taking his place. -1: nobody
static func other(s: Plan, j_: int, to: int) -> int:
	var spots := s.places()
	var best := -1
	var top := -999.0
	for k in range(1, 11):
		if k == j_ or s.xi[k] == null or spots[k][0] != to:
			continue
		var q: Footballer = s.xi[k]
		var x := q.at(spots[j_][0]) - q.at(to)
		if x > top:
			top = x
			best = k
	return best


## what is chosen goes into the plan. Two who swap keep the formation: only the men change. One who moves alone makes it an own one
static func apply(s: Plan, j_: int, to: int, with: int, task_: int, prey_: int) -> void:
	var p := s.xi[j_]
	if s.places()[j_][0] != to:
		if with >= 0:
			var mate := s.xi[with]
			s.xi[with] = p
			s.xi[j_] = mate
			if not Plan.JOBS[s.job(mate)][3].has(s.places()[j_][0]):         # a task his new place does not know
				s.give(mate, Plan.PLACE)
		else:
			var now_ := RoleSheet.after(s, j_, to, -1)
			s.known[Plan.OWN] = maxf(s.known.get(Plan.OWN, 0.0), s.known.get(s.shape, 0.0) * .8)
			s.own = now_
			s.shape = Plan.OWN
	s.give(p, task_, prey_ if task_ == Plan.MARK else -1)


## the eleven places after the change
static func after(s: Plan, j_: int, to: int, with: int) -> Array:
	var now_ := s.places().map(func(q): return [q[0], float(q[1]), float(q[2])])
	if with >= 0:
		var x: Array = now_[j_]
		now_[j_] = now_[with]
		now_[with] = x
		return now_
	var best: Array = SPOTS[to][0]
	var top := -1.0
	for q: Array in SPOTS[to]:                                               # where he has most room beside his mates
		var room := 999.0
		for k in range(1, 11):
			if k != j_ and s.xi[k]:
				room = minf(room, Vector2(now_[k][1] - q[0], (now_[k][2] - q[1]) * .65).length())
		if room > top + .5:
			top = room
			best = q
	now_[j_] = [to, float(best[0]), float(best[1])]
	return now_


func _to() -> int:
	return rows[pick][0] if not rows.is_empty() else here()


func _look() -> void:
	partner = RoleSheet.other(plan(), j, _to()) if pick else -1
	if not Plan.JOBS[task][3].has(_to()):
		task = Plan.PLACE
	var x := box.position.x + 13
	var y := box.position.y + 209
	chips.clear()
	for k in Plan.JOBS.size():
		if not Plan.JOBS[k][3].has(_to()):
			continue
		var w := Look.width(_word(k), 10.6, Look.bold()) + 15
		if x + w > box.end.x - 11:
			x = box.position.x + 13
			y += 26
		chips.append([k, Rect2(x, y, w, 22)])
		x += w + 5
	go.at(box.end.x - 91, box.end.y - 38, 78, 27)
	off.at(box.end.x - 200, box.end.y - 38, 103, 27)
	go.off = not _new()
	go.queue_redraw()
	off.queue_redraw()
	queue_redraw()


func _word(k: int) -> String:
	if k == Plan.PLACE:
		return "Plays his place"
	if k == Plan.MARK and task == Plan.MARK:
		var q := them.filter(func(t): return t.id == prey)
		if not q.is_empty():
			return "Marks %s, %d%%" % [q[0].last(), roundi(Contest.grip(who(), q[0]) * 100)]
	return Plan.JOBS[k][0]


func _new() -> bool:
	return pick > 0 or task != plan().job(who()) or task == Plan.MARK and prey != plan().jobs[who().id][1]


func row(k: int) -> Rect2:
	return Rect2(box.position.x + 13, box.position.y + 55 + k * 33, 198, 30)


func pitch() -> Rect2:
	return Rect2(box.position.x + 223, box.position.y + 55, 150, 95)


func half(k: int) -> Rect2:
	return Rect2(box.position.x + 223 + k * 76, box.position.y + 156, 74, 23)


func close() -> void:
	queue_free()


func _off() -> void:
	close()
	page.bench_for(j)


func _go() -> void:
	var p := who()
	var to := _to()
	var with := partner if swap and pick else -1
	var mate: Footballer = plan().xi[with] if with >= 0 else null
	var was := plan().job(p)
	var words: Array[String] = []
	if pick:
		words.append("%s: %s" % [p.last(), Footballer.PLACE[to].to_lower()])
	if mate:
		words.append("%s takes his place" % mate.last())
	if task != was or task == Plan.MARK:
		words.append(_word(task).get_slice(",", 0) if pick else "%s: %s" % [p.last(), _word(task).get_slice(",", 0).to_lower() if task != Plan.MARK else _word(task).get_slice(",", 0)])
	RoleSheet.apply(plan(), j, to, with, task, prey)
	close()
	g.say(". ".join(words))
	page.changed()


func _draw() -> void:
	draw_rect(Rect2(-60, 0, size.x + 120, size.y), Look.hue(Color(0.030, 0.040, 0.052), Color(0.047, 0.050, 0.055), .22))
	# the man himself: a ring and his name
	draw_arc(man, 24, 0, TAU, 48, Look.LAMP, 2.2, true)
	Look.box(self, box, Look.hue(Color(.075, .105, .135), Color(.125, .137, .153)), 7, Look.hue(Color("#58728a"), Color("#5b5f64")), 1.1)
	draw_inside()


func draw_inside() -> void:
	var p := who()
	var x := box.position.x + 13
	var y := box.position.y
	var e: float = p.energy
	var wide := Look.put(self, p.last(), x, y + 20, 18, Look.CHALK, Look.head())
	Look.put(self, "%s %d" % [Footballer.PLACE[here()], roundi(p.at(here()))], x + wide + 10, y + 21, 10.8, Look.HAZE, Look.semi())
	Look.put(self, "Energy %d" % roundi(e), box.end.x - 92, y + 20, 10.2, Look.HAZE, Look.semi(), 2)
	Look.bar(self, Rect2(box.end.x - 87, y + 17, 46, 5), e / 100.0, Look.FIT if e > 60 else Look.LAMP if e > 40 else Look.FLARE)
	Look.put(self, "Position", x, y + 45, 10.6, Look.LAMP, Look.bold())
	if rows.is_empty():
		Look.lines(self, "A keeper stays in goal.", x, y + 70, 198, 11.5, Look.HAZE)
	var line := Look.hue(Color("#58728a"), Color("#5b5f64"))
	var dark := Look.hue(Color("#111a23"), Color("#181b1f"))
	for k in rows.size():
		var r := row(k)
		var on := k == pick
		Look.box(self, r, Look.CHALK if on else dark, 5, line, 0.0 if on else .8)
		var ink := Look.INK if on else Look.CHALK
		Look.put(self, Footballer.PLACE[rows[k][0]], r.position.x + 9, r.position.y + 10.5, 11.4, ink, Look.head())
		Look.put(self, rows[k][1], r.position.x + 9, r.position.y + 22, 8.8, Color(ink, .72), Look.semi())
		Look.put(self, str(roundi(p.at(rows[k][0]))), r.end.x - 9, r.position.y + 15.5, 14.5, ink, Look.head(), 2)
	_board()
	Look.put(self, "Task", x, y + 198, 10.6, Look.LAMP, Look.bold())
	for q: Array in chips:
		var on: bool = q[0] == task
		Look.box(self, q[1], Look.CHALK if on else dark, 5, line, 0.0 if on else .8)
		Look.put(self, _word(q[0]), q[1].get_center().x, q[1].get_center().y, 10.6, Look.INK if on else Look.CHALK, Look.bold(), 1)
	Look.put(self, "Stays so for every match" if task != Plan.MARK else "For the next match. Press for another", x, box.end.y - 24, 9.6, Look.HAZE, Look.semi())


## the small pitch: everybody where he stands afterwards
func _board() -> void:
	var r := pitch()
	var c := Color(.67, .75, .69)
	Look.box(self, r, Color("#246230"), 5, c, 1.0)
	draw_line(Vector2(r.get_center().x, r.position.y), Vector2(r.get_center().x, r.end.y), c, 1.0)
	draw_arc(r.get_center(), 13, 0, TAU, 32, c, 1.0, true)
	var s := plan()
	var tint := Color(g.c.club.home_kit[0])
	if Look.far(tint, Color("#246230")) < .9:
		tint = Look.CHALK
	var with := partner if swap else -1
	var was := s.places()
	var now_ := RoleSheet.after(s, j, _to(), with) if pick else was
	var spot := func(q: Array) -> Vector2: return r.position + Vector2(r.size.x * float(q[1]) / 100.0, r.size.y * float(q[2]) / 100.0)
	for k in 11:
		if k != j and k != with and s.xi[k]:
			draw_circle(spot.call(now_[k]), 3.6, tint, true, -1, true)
	if pick:
		draw_dashed_line(spot.call(was[j]), spot.call(now_[j]), Color.WHITE, 1.4, 3.0)
	for k: int in [with, j]:
		if k < 0:
			continue
		var o: Vector2 = spot.call(now_[k])
		draw_circle(o, 6.4, Color.WHITE, true, -1, true)
		draw_circle(o, 5.2, Look.LAMP if k == j else tint, true, -1, true)
		var left := o.x > r.get_center().x                                   # the name stands beside him, towards the middle
		Look.put(self, s.xi[k].last(), o.x + (-10 if left else 10), o.y, 8.6, Look.CHALK, Look.bold(), 2 if left else 0)
	var line := Look.hue(Color("#58728a"), Color("#5b5f64"))
	var dark := Look.hue(Color("#111a23"), Color("#181b1f"))
	if pick == 0:
		Look.lines(self, "Choose where he should play." if not rows.is_empty() else "", r.position.x, r.end.y + 17, r.size.x, 9.8, Look.HAZE)
		return
	for k in 2:
		var on := (k == 0) == (swap and partner >= 0)
		var b := half(k)
		Look.box(self, b, Look.CHALK if on else dark, 5, line, 0.0 if on else .8)
		Look.put(self, ["Swap places", "Only he moves"][k], b.get_center().x, b.get_center().y, 9.6, Look.INK if on else Color(Look.CHALK, .4 if k == 0 and partner < 0 else 1.0), Look.bold(), 1)
	var words := "Nobody covers the gap he leaves"
	if with >= 0:
		words = "%s takes his place at %d" % [s.xi[with].last(), roundi(s.xi[with].at(was[j][0]))]
	Look.put(self, words, r.position.x, half(0).end.y + 11, 8.8, Look.HAZE, Look.semi(), 0, r.size.x)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
		for k in rows.size():
			if row(k).grow(1).has_point(e.position):
				accept_event()
				Beep.play("tap")
				pick = k
				_look()
				return
		for k in 2:
			if pick and half(k).grow(4).has_point(e.position):
				accept_event()
				if k == 1 or partner >= 0:
					Beep.play("tap")
					swap = k == 0
				_look()
				return
		for q: Array in chips:
			if (q[1] as Rect2).grow(3).has_point(e.position):
				accept_event()
				Beep.play("tap")
				if q[0] == Plan.MARK and not them.is_empty():                # the most dangerous one first, then the next
					var n := -1
					for k in them.size():
						if them[k].id == prey:
							n = k
					prey = them[(n + 1) % them.size() if task == Plan.MARK else maxi(n, 0)].id
				if q[0] != Plan.MARK or not them.is_empty():
					task = q[0]
				else:
					g.say("The next opponent is not known yet")
				_look()
				return
	super(e)
