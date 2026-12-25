extends Page
## The match in 3D, and what the manager can do from the bench.
const MOODS := [["Hold it", [.2, .35, .35, -1.0, .35]], ["Balanced", []], ["Attack", [.76, .62, .6, -1.0, .6]], ["All out", [1.0, .85, .8, -1.0, .75]]]
var live: LiveMatch
var view: MatchView
var noise: MatchSound
var over := Over.new()
var blink := ColorRect.new()                                                 # a short dark moment when the picture jumps to another place
var card := Card.new()
var board: Page                                                              # the tactics page as it is during a match
var tools: Array[Tap] = []
var speed := 1.0
var paused := false
var break_ := false                                                          # half time
var mood := 1
var own := PackedFloat32Array()                                              # his sliders before the match
var shape := ""
var clubs := []
var asked := {}
var said := {}                                                               # what the caption says: {title, text, side, left}
var minute := -1
var ended := 0.0
var loading := ""


## everything that is only drawn: score, the list of the men, captions
class Over extends Control:
	var p: Page
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func words(s: String, x: float, y: float, z: float, c: Color, f: Font, align := 0, wide_ := 0.0) -> void:
		Look.put(self, s, x + .6, y + 1.0, z, Color(.01, .03, .05, .8 * c.a), f, align, wide_)
		Look.put(self, s, x, y, z, c, f, align, wide_)

	func _draw() -> void:
		if p.live == null:
			if p.loading:
				draw_rect(Rect2(-60, 0, size.x + 120, size.y), Look.NIGHT)
				Look.put(self, p.loading.get_slice("|", 0), size.x * .5, size.y * .5 - 14, 30, Look.CHALK, Look.head(), 1)
				Look.put(self, p.loading.get_slice("|", 1), size.x * .5, size.y * .5 + 18, 12.5, Look.HAZE, null, 1)
			return
		var l: LiveMatch = p.live
		var c := l.c
		for k in 24:
			draw_rect(Rect2(-60 if k == 0 else k * 8.0, 0, 68 if k == 0 else 8, size.y), Color(.035, .067, .12, .70 * (1 - k / 24.0)))
		# the score
		var x := 12.0
		var y := 10.0
		var a := c.sides[0].club
		var b := c.sides[1].club
		var t := "FT" if l.over else "HT" if p.break_ else "90+" if l.clock >= 90 else "%d'" % int(l.clock)
		var w0 := Look.width(a.code, 12.5, Look.semi()) + 22
		var w1 := Look.width(b.code, 12.5, Look.semi()) + 22
		var s := "%d – %d" % [l.score.x, l.score.y]
		var ws := Look.width(s, 12.5, Look.bold()) + 20
		var wt := 40.0
		Look.box(self, Rect2(x, y, w0 + ws + w1 + wt, 28), Color(.03, .055, .094, .88), 6)
		draw_rect(Rect2(x + 3, y + 5, 4, 18), Color(p.clubs[0].crowd[0]))
		Look.put(self, a.code, x + 13, y + 14, 12.5, Look.CHALK, Look.semi())
		draw_rect(Rect2(x + w0, y, ws, 28), Look.CHALK)
		Look.put(self, s, x + w0 + ws * .5, y + 14, 12.5, Look.NIGHT, Look.bold(), 1)
		draw_rect(Rect2(x + w0 + ws + 3, y + 5, 4, 18), Color(p.clubs[1].crowd[0]))
		Look.put(self, b.code, x + w0 + ws + 13, y + 14, 12.5, Look.CHALK, Look.semi())
		Look.put(self, t, x + w0 + ws + w1 + wt * .5 - 2, y + 14, 12.5, Look.HAZE, Look.semi(), 1)
		# his men
		var m := l.me()
		var kit: Array = p.clubs[l.mine].raw
		var step: float = p.step()
		for j in 11:
			var q := m.on[j]
			var yy: float = p.first() + j * step
			if q == null:
				draw_arc(Vector2(25, yy), 11, 0, TAU, 40, Color(Look.CHALK, .35), 1.2, true)
				draw_rect(Rect2(22, yy - 5, 7, 10), Color("#d8232a"))
				continue
			Look.disc(self, Vector2(25, yy), 12.5, q.num, m.energy[j], Color(kit[0]) if q.pos else Color(p.clubs[l.mine].goal[0]), Color(kit[6]) if q.pos else Color("#14181f"))
			var low: bool = m.energy[j] < 45
			words(q.last(), 45, yy, 12, Look.CHALK, Look.semi() if not low else Look.bold(), 0, 78)
			if m.yellow.has(q):
				draw_rect(Rect2(33, yy - 14, 5.5, 8), Look.LAMP)
		# what has just happened
		if p.said and p.said.left > 0:
			var q: Dictionary = p.said
			var al := clampf(q.left * 3, 0, 1)
			var wd := maxf(Look.width(q.title, 21, Look.head()), Look.width(q.text, 12.5)) + 34
			var r := Rect2(size.x * .5 - wd * .5 - 40, size.y - 126, wd, 54)
			Look.box(self, r, Color(Look.PAPER, .96 * al), 5)
			draw_rect(Rect2(r.position.x, r.position.y + 5, 5, 44), Color(Color(p.clubs[q.side].crowd[0]), al))
			Look.put(self, q.title, r.position.x + 17, r.position.y + 19, 21, Color(Look.INK, al), Look.head())
			Look.put(self, q.text, r.position.x + 17, r.position.y + 40, 12.5, Color(Look.INK, .8 * al))
		if p.view and p.view.st.get("film", false):
			Look.box(self, Rect2(size.x * .5 - 42, 12, 84, 24), Color(.03, .055, .094, .8), 5)
			Look.put(self, "Replay", size.x * .5, 24, 12.5, Look.CHALK, Look.semi(), 1)


## a note from the bench with two answers
class Card extends Control:
	var title := ""
	var text := ""
	var yes := Tap.new("", "ink")
	var no := Tap.new("", "inkline")
	var left := 0.0
	var _yes := Callable()
	var _no := Callable()
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		visible = false
		add_child(yes)
		add_child(no)
		yes.tapped.connect(func(): put_away(); _yes.call())
		no.tapped.connect(func(): put_away(); if _no.is_valid(): _no.call())
	func ask(t: String, s: String, y: String, n: String, on_yes: Callable, on_no := Callable(), seconds := 16.0) -> void:
		title = t
		text = s
		yes.text = y
		no.text = n
		_yes = on_yes
		_no = on_no
		left = seconds
		size = Vector2(maxf(224, minf(290, Look.width(t, 13, Look.bold()) + 26)), 100)
		yes.at(11, 62, yes.wide(), 30)
		no.at(18 + yes.size.x, 62, no.wide(), 30)
		size.x = maxf(size.x, no.position.x + no.size.x + 11)
		visible = true
		queue_redraw()
	func put_away() -> void:
		visible = false
		left = 0
	func _draw() -> void:
		Look.box(self, Rect2(2, 5, size.x, size.y), Color(0, 0, 0, .3), 7)
		Look.box(self, Rect2(Vector2.ZERO, size), Look.PAPER, 6)
		Look.put(self, title, 12, 17, 13, Look.INK, Look.bold(), 0, size.x - 20)
		Look.lines(self, text, 12, 35, size.x - 22, 12, Color(Look.INK, .85))
	func _process(dt: float) -> void:
		if visible and left > 0:
			left -= dt
			if left <= 0:
				put_away()


## how the team should play now: four words
class Moods extends Control:
	var p: Page
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
	func _draw() -> void:
		Look.box(self, Rect2(Vector2.ZERO, size), Color(.03, .055, .094, .82), 6)
		var w := size.x / 4.0
		for k in 4:
			if k == p.mood:
				Look.box(self, Rect2(k * w, 0, w, size.y), Look.CHALK, 6)
			Look.put(self, p.MOODS[k][0], (k + .5) * w, size.y * .5, 12.5, Look.NIGHT if k == p.mood else Look.CHALK, Look.semi(), 1)
	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			accept_event()
			p.set_mood(clampi(int(e.position.x / size.x * 4), 0, 3))


var moods := Moods.new()


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	over.p = self
	moods.p = self
	blink.color = Color(.01, .02, .04, 0)
	blink.mouse_filter = Control.MOUSE_FILTER_IGNORE
	blink.visible = false
	add(blink)
	add(over)
	for t: String in ["Tactics", "Numbers", "2×"]:
		tools.append(add(Tap.new(t, "dark")) as Tap)
	tools[0].tapped.connect(show_board)
	tools[1].tapped.connect(func(): g.sheet(StatsSheet.new().about(live.c.sides[0].club, live.c.sides[1].club, live.numbers())))
	tools[2].tapped.connect(func():
		speed = 2.0 if speed == 1.0 else 1.0
		tools[2].kind = "full" if speed == 2.0 else "dark"
		tools[2].queue_redraw())
	add(moods)
	add(card)


func first() -> float: return 62.0 if high() < 420 else 70.0
func step() -> float: return (high() - first() - 14) / 10.4


func veil() -> Array:
	return [0, 0, 0]


func open(_what = null) -> void:
	_clear()
	var c := g.c
	var m := c.match_today()
	var h := c.w.clubs[m[1]]
	var a := c.w.clubs[m[2]]
	loading = "%s v %s|%s" % [h.name, a.name, h.ground]
	fresh()
	for k in 3:
		await get_tree().process_frame
	own = c.club.plan.v.duplicate()
	shape = c.club.plan.shape
	var contest := c.kick_off(true)
	MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin"))
	clubs = [_dress(contest.sides[0], h.home_kit, a, 0), _dress(contest.sides[1], Kits.away(h, a), h, 1)]
	for k in 2:
		var goal := Kits.keeper(clubs[0].raw, clubs[1].raw, k)
		clubs[k]["goal"] = goal
		clubs[k]["keeper"] = Looks.kit(goal)
	var l := LiveMatch.of(contest, 0 if h == c.club else 1)
	view = MatchView.new()
	g.add_child(view)
	g.move_child(view, 0)
	view.build(clubs, 1536)
	Quality.apply(view)
	view.start(l.core)
	noise = MatchSound.new()
	add_child(noise)
	Engine.max_fps = 30
	live = l
	loading = ""
	fresh()
	g.fresh_arc()


func _dress(s: Contest.Eleven, kit: Array, _other: Club, _k: int) -> Dictionary:
	var c := s.club
	var men := []
	for j in 11:
		men.append(_man(s.on[j]))
	var second: String = kit[5] if Color(kit[5]) != Color(kit[0]) else kit[1] if Color(kit[1]) != Color(kit[0]) else kit[4]
	return {"name": c.name, "short": c.short, "crowd": [kit[0], second], "kit": Looks.kit(kit), "raw": kit, "men": men}


func _man(p: Footballer) -> Dictionary:
	if p == null:
		return {"head": 6, "number": 0}
	var l := Looks.of(p, g.c.w).duplicate()
	l["number"] = p.num
	return l


func _clear() -> void:
	if view:
		view.queue_free()
	view = null
	if noise:
		noise.queue_free()
	noise = null
	live = null
	board = null
	for x in get_children():
		if x is Page:
			x.queue_free()
	paused = false
	break_ = false
	mood = 1
	speed = 1.0
	tools[2].kind = "dark"
	asked = {}
	said = {}
	minute = -1
	ended = 0
	blink.color.a = 0
	blink.visible = false
	card.put_away()


func fresh() -> void:
	var w := wide()
	var h := high()
	var on := live != null and board == null
	over.visible = board == null
	over.position = Vector2.ZERO
	over.size = size
	blink.position = Vector2(-80, 0)
	blink.size = Vector2(size.x + 160, size.y)
	var x := w - 12
	for k in [2, 1, 0]:
		var t := tools[k]
		x -= t.wide()
		t.at(x, 10, t.wide(), 34)
		t.visible = on
		t.queue_redraw()
		x -= 7
	moods.size = Vector2(316, 38)
	moods.position = Vector2((w - 316) * .5 - 30, h - 50)
	moods.visible = on and not live.over
	moods.queue_redraw()
	card.position = Vector2(134, minf(150, h - 250))
	over.queue_redraw()
	if board:
		board.size = size
		board.fresh()


func arc() -> Array:
	if live == null:
		return ["", ""]
	if board:
		return board.arc()
	var n := live.me().changes
	var left := "%d change%s left" % [n, "" if n == 1 else "s"]
	if live.over:
		return ["Go on", "Full time"]
	if break_:
		return ["Go on", "Second half"]
	return ["Go on" if paused else "Pause", left]


func arc_tapped() -> void:
	if live == null:
		return
	if board:
		board.arc_tapped()
	elif live.over:
		finish()
	elif break_:
		break_ = false
		paused = false
		card.put_away()
		live.second_half()
	else:
		paused = not paused
	g.fresh_arc()


func back() -> void:
	if live == null:
		return
	if board:
		_board_away()
	elif live.over:
		finish()
	else:
		paused = true
		g.fresh_arc()
		card.ask("Leave the match?", "Your assistant plays it to the end.", "Only the result", "Stay", func():
			live.skip()
			finish(), func():
			paused = false
			g.fresh_arc(), 0)


func show_board() -> void:
	board = load("res://scripts/ui/tactics.gd").new()
	board.g = g
	board.live = live
	board.size = size
	add(board)
	board.open()
	board.fresh()
	board.used.connect(func():
		mood = -1 if live.me().plan.v != own else 1
		_board_away())
	fresh()
	g.fresh_arc()


func _board_away() -> void:
	if board:
		board.queue_free()
		board = null
	fresh()
	g.fresh_arc()


func set_mood(k: int) -> void:
	mood = k
	var v := live.me().plan.v
	for i in 5:
		v[i] = own[i] if k == 1 or MOODS[k][1][i] < 0 else MOODS[k][1][i]
	live.me().plan.v = v
	live.sliders()
	moods.queue_redraw()
	g.say(["The team sits deep and saves its legs", "Back to your plan", "The team pushes forward", "Everybody forward. The back is open"][k])


func finish() -> void:
	var c := g.c
	live.c.sides[live.mine].plan.v = own
	c.club.plan.shape = shape
	c.full_time(live.c)
	Quality.rest(get_viewport())
	g.keep_settings()
	_clear()
	Engine.max_fps = 60
	Figure.calm_light()
	g.go("after")
	g.save_game()


func _process(dt: float) -> void:
	if live == null or view == null:
		return
	var stop := paused or board != null or g.sheets.get_child_count() > 0
	noise.hush(stop)
	var b: Vector3 = view.st.get("ball", Vector3.ZERO)
	noise.breathe(dt, smoothstep(18, 47, absf(b.x)), int(view.st.get("own", 0)) == 0)
	if not stop:
		Quality.watch(dt, view)
		var d := minf(dt, .05) * speed
		if not break_:
			live.step(d)
		view.show_match(d)
		var dark: bool = view.st.get("fade", 0) > 0
		blink.color.a = move_toward(blink.color.a, 1.0 if dark else 0.0, d * (9.0 if dark else 4.0))
		blink.visible = blink.color.a > .004
		live.look(view.st)
		_news()
		if int(live.clock) != minute:
			minute = int(live.clock)
			view.stadium.write("%d - %d" % [live.score.x, live.score.y], "%d'" % minute)
			_legs()
	if said and said.left > 0:
		said.left -= dt
	if live.over:
		ended += dt
	over.queue_redraw()


func caption(side: int, title_: String, text: String, seconds := 4.0) -> void:
	said = {"side": side, "title": title_, "text": text, "left": seconds}


func _news() -> void:
	for q in live.news:
		match q.k:
			"sound":
				if q.what != "goal":
					noise.hear(q.what, int(view.st.get("own", 0)) == 0)
			"goal":
				var s := "%d'" % q.minute
				if q.how:
					s += ", from the penalty spot" if q.how == Contest.PENALTY else ", straight from the free kick"
				elif q.help:
					s += ", pass by %s" % q.help.last()
				caption(q.side, "Goal! %s" % q.man.last(), s, 7.5)
				view.stadium.cheer(1.0, q.side)
				noise.hear("goal", q.side == 0)
				view.stadium.write("%d - %d" % [live.score.x, live.score.y], "%d'" % int(live.clock))
			"penalty":
				caption(q.side, "Penalty!", "for %s" % clubs[q.side].short, 5.0)
				noise.hear("ooh", q.side == 0)
			"missed":
				caption(1 - q.side if q.saved else q.side, "Penalty saved" if q.saved else "Penalty missed", "%s, %s" % [q.man.last(), clubs[q.side].short], 5.0)
				view.stadium.cheer(.8, 1 - q.side)
			"card":
				caption(q.side, "Yellow card", "%s, %s" % [q.man.last(), clubs[q.side].short])
			"red":
				caption(q.side, "Red card", "%s, %s" % [q.man.last(), "his second yellow" if q.second else clubs[q.side].short], 5.0)
				if q.side == live.mine:
					g.fresh_arc()
			"in":
				var side := 0 if q.i < 11 else 1
				view.redress(q.i, _man(q["in"]), q["in"].pos == 0)
				if q.out and not live.c.sides[side].on.has(q.out):
					caption(side, "%s comes on" % q["in"].last(), "for %s" % q.out.last(), 3.5)
			"hurt":
				_offer(q.man, q.place, "%s is hurt" % q.man.last(), true)
			"half":
				break_ = true
				g.fresh_arc()
				_talk()
			"end":
				g.fresh_arc()
				moods.visible = false
				card.put_away()
				var d := live.score.x - live.score.y
				if live.mine == 1:
					d = -d
				view.stadium.cheer(1.0, 0 if live.score.x > live.score.y else 1 if live.score.y > live.score.x else -1)
				caption(live.mine, "You have won" if d > 0 else "A draw" if d == 0 else "You have lost", "%d – %d" % [live.score.x, live.score.y], 60)
	live.news.clear()


## tired men: the bench asks once for each of them
func _legs() -> void:
	if card.visible or live.over or break_ or live.clock < 46:
		return
	var m := live.me()
	if m.changes <= 0:
		return
	var worst := -1
	for j in range(1, 11):
		if m.on[j] and m.energy[j] < 46 and not asked.has(m.on[j]) and (worst < 0 or m.energy[j] < m.energy[worst]):
			worst = j
	if worst >= 0:
		asked[m.on[worst]] = true
		_offer(m.on[worst], worst, "%s is running on empty" % m.on[worst].last(), false)


func _offer(p: Footballer, _place: int, title_: String, hurt: bool) -> void:
	var m := live.me()
	var j := m.on.find(p)
	if j < 0:
		return
	var q := live.c.reserve(m, j)
	if q == null or m.changes <= 0:
		if hurt:
			card.ask(title_, "%s. No change left: he limps on." % (p.what.left(1).to_upper() + p.what.substr(1)), "All right", "Tactics", func(): pass, show_board)
		return
	var place: int = m.plan.places()[j][0]
	var better := q.at(place) * q.fresh() > p.at(place) * Footballer.tired(m.energy[j]) - 2.0
	if not hurt and not better:
		return
	var s := "%s is fresh and plays there too." % q.last() if q.at(place) >= q.rating - 2 else "%s is fresh, but it is not his place." % q.last()
	card.ask(title_, s if not hurt else "%s. %s" % [p.what.left(1).to_upper() + p.what.substr(1), s], "%s comes on" % q.last(), "He stays on" if not hurt else "Somebody else", func():
		var at := live.me().on.find(p)
		if at >= 0 and live.swap(at, q):
			g.fresh_arc(), func():
		if hurt and live.me().on.has(p):
			g.sheet(ChangeSheet.new().about(live, live.me().on.find(p), g.fresh_arc)), 18.0 if not hurt else 40.0)


## half time: one thought from the assistant
func _talk() -> void:
	var n := live.numbers()
	var a: Array = n[live.mine]
	var b: Array = n[1 - live.mine]
	var d: int = a[0] - b[0]
	var s := "We have %d%% of the ball and %d shots, they have %d." % [a[3], a[1], b[1]]
	if d < 0:
		card.ask("Half time: we are behind", s, "Attack", "As it is", func(): set_mood(2), Callable(), 0)
	elif d > 0:
		card.ask("Half time: we are ahead", s, "Hold it", "As it is", func(): set_mood(0), Callable(), 0)
	else:
		card.ask("Half time: all level", s, "Attack", "As it is", func(): set_mood(2), Callable(), 0)


func _gui_input(e: InputEvent) -> void:
	if not (e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT) or live == null or board:
		return
	accept_event()
	if view.st.get("film", false):
		view.skip_film()
		return
	if e.position.x < 126 and e.position.y > 46 and not live.over:
		var j := roundi((e.position.y - first()) / step())
		if j >= 0 and j < 11 and live.me().on[j]:
			g.sheet(ChangeSheet.new().about(live, j, g.fresh_arc))
		return
	view.near = not view.near
	view._snap = true
