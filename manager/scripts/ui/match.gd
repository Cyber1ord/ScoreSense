extends Page
## The match in 3D, and what the manager can do from the bench.
var live: LiveMatch
var view: MatchView
var noise: MatchSound
var talk: Talk
var shot := [0.0, false]                                                     # the last shot: from how far, and was it a header
var over := Over.new()
var paper := Confetti.new()
var plate := Plate.new()
var calls := Calls.new()
var lean := Lean.new()
var chart := Chart.new()
var goal := GoalCard.new()
var blink := ColorRect.new()                                                 # a short dark moment when the picture jumps to another place
var card := Card.new()
var board: Page                                                              # the line-up page as it is during a match
var tools: Array[Tap] = []
var speed := 1.0
var coach := Tap.new("Auto sub", "dark", 10.8)                              # the assistant coach: on or off
var leg := 0                                                                 # 1 or 2: which of two cup matches this is
var pace_ := Pace.new()
var star_ := [null, 0.0, 0]                                                  # the man of the match
var legs_ := PackedFloat32Array()                                            # the energy as the bars show it: it goes down softly
var paused := false
var sky := "sun"
static var opt_light := ""                                                   # for pictures
var head_ := ""                                                              # "FA Cup, third round"
var where_ := ""
var break_ := false                                                          # half time
var mood := .5                                                               # 0 = everybody back, .5 = his plan, 1 = everybody forward
var own := PackedFloat32Array()                                              # his sliders before the match
var kept_v := PackedFloat32Array()                                           # and what they go back to afterwards
var kept_calls := PackedInt32Array()
var shape := ""
var own_ := []
var clubs := []
var asked := {}
var said := {}                                                               # what the caption says: {title, text, side, left}
var scored := {}                                                             # man: goals in this match, as far as it has been seen
var last_goal := {}
var goals_ := []                                                             # [minute, who, pass, side, how]
var feast := {}                                                               # a final: which cup, and what it is called
var lined := false                                                            # the words to the offside line are up
var clips: Array[Dictionary] = []                                            # the scenes of this match: {film, shot, from, to, minute, name, side, score, what}
var showing := -1                                                            # which of them is on
var shown_of := []
var strip_ := ClipBar.new()
var scenes := Tap.new("Highlights", "dark")
var _took := false
var half_: HalfBoard                                                         # the page of the dressing room
var pause_t := -1.0                                                          # seconds since the whistle for half time
var minute := -1
var ended := 0.0
var loading := ""
var flat := Flat.new()
static var look_ := 0                                                        # how he watches: 0 in 3D, 1 from straight above, 2 from above until it gets dangerous
var from_above := false                                                      # the picture is the one from straight above now
var hot := 0.0                                                               # so many seconds more in 3D
var glad := 0                                                                # a goal: 1 the ball is in, 2 they celebrate; until they stand for the kick-off
var fold_ := 0.0                                                             # 1 = the score is folded away
var plate_t := 0.0                                                           # so long his name has been there
var scene := 0.0                                                             # 1 while the picture shows a scene and not the play: the buttons leave it alone
var skills := SkillBars.new()
var ways := Ways.new()                                                        # 2D, 3D or by itself: three buttons on top of each other
var fold := Tap.new("", "dark")                                              # puts the buttons away and brings them back
var folded := false
var leave := Tap.new("Leave the match", "dark", 12)                          # only for a phone without a back button
var strat := Strategies.new(true)                                            # what he can change while the match stands still
var stop_why := ""                                                           # why it stands still, if he has not stopped it himself
var stop_next := ""                                                          # it stops as soon as the scene is over
var stop_t := 0.0
var lens := Tap.new("", "dark")                                              # the next of his five cameras
var lens_t := 0.0                                                            # so long its name stays beside it
var known_ := {}                                                             # how well the team knew its formations before the match
const BRISK := 1.25                                                          # open play beside the true time: the picture shows much of the pitch, so everything in it looks slower than it is
var brisk := 1.0
var edge_ := Ground_.new()
var opening := false                                                         # both teams stand in a row, the match has not begun
var shown_for := 0.0
var time_ := ""


## everything that is only drawn: the names over the men, captions
class Over extends Control:
	var p: Page
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		if p.live == null:
			if p.loading:
				_wait()
			return
		var l: LiveMatch = p.live
		if p.from_above:
			_flat()
			return
		if p.opening:
			_row()
			_title()
			return
		if p.view and p.view.st.get("view", 0) == 8:                         # they walk off the pitch
			Result.band(self, size, {"home": l.c.sides[0].club, "away": l.c.sides[1].club, "score": [l.score.x, l.score.y]}, "Full time" if l.over else "Half time", l.c.sides[0].club.ground, 1.0, 122)
			if l.over:
				_star()
			return
		var film: bool = p.view and p.view.st.get("film", false)
		if not film and p.view and p.view.far == 0 and not l.over:
			_names()
		if false:
			Look.fade(self, Rect2(-60, size.y - 80, size.x + 120, 81), Look.hue(Color(0.054, 0.074, 0.096), Color(0.086, 0.092, 0.102), 0), Look.hue(Color(0.054, 0.074, 0.096), Color(0.086, 0.092, 0.102), .72 * (1 - p.scene)))
		if p.view and p.view.st.get("view", 0) == 9 and p.ended > 9:
			_star(56)
		var see := int(p.view.st.get("view", 0)) if p.view else 0
		if p.glad and see in [3, 4, 10] and not p.goals_.is_empty():
			_scorer()
		elif p.said and p.said.left > 0 and not (p.glad and not p.said.title.begins_with("Goal")):  # what has just happened
			_said(p.said)
		if p.lens.visible and p.lens_t > 0:                                  # which camera it is now
			var al := clampf(p.lens_t * 3, 0, 1)
			var b: Rect2 = Rect2(p.lens.position + Vector2(-89, 4), Vector2(83, 24))
			Look.box(self, b, Look.hue(Color(0.043, 0.059, 0.075), Color(0.068, 0.073, 0.080), .8 * al), 5)
			Look.put(self, MatchView.CAMERAS[MatchView.camera][0], b.get_center().x, b.position.y + 9, 10.4, Color(Look.CHALK, al), Look.bold(), 1)
			for k in 5:
				draw_circle(Vector2(b.get_center().x + (k - 2) * 9, b.position.y + 18.5), 2.1, Color(Look.LAMP if k == MatchView.camera else Color(.5, .53, .56), al), true, -1, true)
		if film:
			Look.box(self, Rect2(size.x * .5 - 42, 12, 84, 24), Look.hue(Color(0.043, 0.059, 0.075), Color(0.068, 0.073, 0.080), .8), 5)
			Look.put(self, "Replay", size.x * .5, 24, 12.5, Look.CHALK, Look.semi(), 1)

	## who has scored: his club's crest, his number and name, and what it means to him. It runs out from the crest
	func _scorer() -> void:
		var q: Array = p.goals_[-1]
		var man: Footballer = q[5]
		var n: int = p.scored.get(man, 1)
		var name_ := "%d  %s" % [int(p.live.core.man(int(p.view.st.get("star", 0))).num), man.last()]
		var under: String = ["", "His first goal of the day", "Two goals today", "Three goals today", "Four goals today"][mini(n, 4)] if n < 5 else "%d goals today" % n
		var c: Contest = p.live.c                                            # counted for this competition alone
		var before: int = man.per.get(c.event_, [0, 0, 0])[1] if c.cup else man.goals
		if before > 0:
			under += ", %d in the %s" % [before + n, c.event_ if c.cup else p.g.c.w.leagues[c.sides[q[3]].club.league].name]
		var wd := maxf(230, maxf(Look.width(name_, 19, Look.head()), Look.width(under, 12)) + 78)
		var out := smoothstep(0.0, 1.0, clampf(p.plate_t / .45, 0, 1))
		var ink := clampf((p.plate_t - .3) * 4, 0, 1)
		var x := size.x * .5 - wd * .5
		var y := size.y - 74
		var edge := x + 22 + (wd - 22) * out
		var top := Look.hue(Color("#3c5f7e"), Color("#565c66"), .97)
		var low := Look.hue(Color("#142435"), Color("#1d2025"), .97)
		draw_polygon(PackedVector2Array([Vector2(x + 22, y), Vector2(edge + 9, y), Vector2(edge, y + 28), Vector2(x + 22, y + 28)]), PackedColorArray([top, top, low, low]))
		if out > .6:
			Look.box(self, Rect2(x + 40, y + 29, (wd - 70) * out, 20), Look.hue(Color(0.043, 0.059, 0.075), Color(0.068, 0.073, 0.080), .82 * ink), 3)
		draw_line(Vector2(x + 30, y + 27.4), Vector2(edge, y + 27.4), Color(p.clubs[q[3]].crowd[0]), 2.0, true)
		Look.put(self, name_, x + 56, y + 14, 19, Color(Look.CHALK, ink), Look.head())
		Look.put(self, under, x + 56, y + 39, 12, Color(Look.CHALK, ink), Look.semi())
		draw_circle(Vector2(x + 24, y + 19), 25, Look.hue(Color("#24394c"), Color("#2c3036")), true, -1, true)
		draw_circle(Vector2(x + 24, y + 19), 25, Look.CHALK, false, 1.6, true)
		Crest.paint(self, p.live.c.sides[q[3]].club, Vector2(x + 24, y + 19), 34)

	func _flat() -> void:
		if p.said and p.said.left > 0:
			_said(p.said)

	## what has just happened
	func _said(q: Dictionary) -> void:
		var al := clampf(q.left * 3, 0, 1)
		var wd := maxf(Look.width(q.title, 21, Look.head()), Look.width(q.text, 12.5)) + 34
		var r := Rect2(size.x * .5 - wd * .5, size.y - lerpf(122 if p.panels() else 78, 78, p.scene), wd, 54)
		Look.box(self, r, Color(Look.PAPER, .96 * al), 5)
		draw_rect(Rect2(r.position.x, r.position.y + 5, 5, 44), Color(Color(p.clubs[q.side].crowd[0]), al))
		Look.put(self, q.title, r.position.x + 17, r.position.y + 19, 21, Color(Look.INK, al), Look.head())
		Look.put(self, q.text, r.position.x + 17, r.position.y + 40, 12.5, Color(Look.INK, .8 * al))

	## the man of the match, on a card in the corner while they walk off
	func _star(high := 14) -> void:
		var he: Footballer = p.star_[0]
		if he == null:
			return
		var al: float = clampf(p.ended * 1.6 - 5.2, 0, 1)
		var r := Rect2(16 - (1 - al) * 40, high, 226, 66)
		Look.fade(self, r, Color(Color("#e2b33c"), al), Color(Color("#7d560d"), al), 7)
		Look.ring(self, r, Color(Color("#ffe7a8"), al), 7, 1.4)
		var pic := Studio.face(he)
		if pic:
			Look.picture(self, pic, Rect2(r.position.x + 5, r.position.y + 4, 58, 58), 5, Rect2(0, 0, 1, 1), Color(1, 1, 1, al))
		Look.put(self, "Man of the match", r.position.x + 72, r.position.y + 15, 11.8, Color(Color("#2b1c00"), al), Look.bold())
		var z := 21.0
		while Look.width(he.last(), z, Look.head()) > 146 and z > 11:
			z -= .5
		Look.put(self, he.last(), r.position.x + 72, r.position.y + 35, z, Color(1, 1, 1, al), Look.head())
		Look.put(self, "%.1f, %s" % [p.star_[1], p.live.c.sides[p.star_[2]].club.short], r.position.x + 72, r.position.y + 54, 11.6, Color(Color("#fff0c8"), al), Look.semi(), 0, 146)

	## before the kick-off: the men in a row, and who they are
	func _row() -> void:
		var cam: Camera3D = p.view.cam
		if p.view.far > .25 or cam.position.is_zero_approx():
			return
		for i in 22:
			var who: Footballer = p.live.shown[i]
			var m: Man = p.view.men[i]
			if who == null or not m.visible:
				continue
			var far: float = absf(m.position.x - cam.position.x)
			if far > 1.75:
				continue
			var al: float = clampf((1.75 - far) * 2.2, 0, 1) * (1 - p.view.far * 4)
			var at: Vector2 = p.view.stage.at(m.position + Vector3.UP * .80) - global_position
			var n := str(who.num)
			var wn := Look.width(n, 15, Look.head()) + 10
			var w := Look.width(who.last(), 13, Look.bold()) + 16 + wn
			var r := Rect2(at.x - w * .5, at.y - 12, w, 24)
			Look.box(self, r, Look.hue(Color(0.054, 0.075, 0.098), Color(0.087, 0.094, 0.104), .86 * al), 4)
			Look.box(self, Rect2(r.position, Vector2(wn, 24)), Color(Look.CHALK, al), 4)
			Look.put(self, n, r.position.x + wn * .5, r.get_center().y, 15, Color(Look.INK, al), Look.head(), 1)
			Look.put(self, who.last(), r.position.x + wn + 8, r.get_center().y - .5, 13, Color(Look.CHALK, al), Look.bold())

	## which match it is
	func _title() -> void:
		var c: Array = p.live.c.sides
		var al: float = clampf(p.shown_for * 2.2 - .6, 0, 1) * clampf(p.view.far * 5 - .6, 0, 1)
		if al <= 0:                                                          # the men are there now: only their names
			return
		Result.band(self, size, {"home": c[0].club, "away": c[1].club}, p.head_, "%s, %s" % [p.where_, p.time_], al, 122)

	## before the picture is there: who plays whom, where
	func _wait() -> void:
		draw_rect(Rect2(-60, 0, size.x + 120, size.y), Color(Look.NIGHT, .55))
		Look.breath(self, Rect2(size.x * .5 - 330, size.y * .5 - 150, 660, 300), .8)
		Look.put(self, p.loading.get_slice("|", 0), size.x * .5, size.y * .5 - 14, 30, Look.CHALK, Look.head(), 1)
		Look.put(self, p.loading.get_slice("|", 1), size.x * .5, size.y * .5 + 18, 12.5, Look.HAZE, null, 1)

	var _last := -1                                                          # who had it last, and how long ago
	var _ago := 9.0

	func _process(dt: float) -> void:
		_ago += dt

	## who has the ball, and who is on him. After a pass his name stays for a moment
	func _names() -> void:
		var st: Dictionary = p.view.st
		if st.get("view", 0) == 0 and not st.get("film", false) and not p.live.over and not p.break_:
			_legs_left()
		if st.get("view", 0) != 0 or not st.get("play", false):
			_ago = 9
			return
		var man := int(st.get("owner", -1))
		if man >= 0 and man < 22:
			_last = man
			_ago = 0
		elif _ago > .7 or _last < 0:
			return
		man = _last
		var he: Man = p.view.men[man]
		var foe := -1
		var near := 7.0
		for i in range(11 if man < 11 else 0, 22 if man < 11 else 11):
			var d: float = p.view.men[i].position.distance_to(he.position)
			if p.view.men[i].visible and d < near:
				near = d
				foe = i
		var here := _name(man, true, Rect2())
		if foe >= 0:
			_name(foe, false, here)

	## a small bar over each of his own men: what they still have in their legs
	func _legs_left() -> void:
		if p.glad or p.blink.color.a > .1:                                      # a goal scene, or the picture is dark between two cameras
			return
		var cam: Camera3D = p.view.cam
		for i in 11:
			var he: Man = p.view.men[p.live.mine * 11 + i]
			if not he.visible or p.live.me().on[i] == null or he.i == _last and _ago < .7 or cam.is_position_behind(he.position):
				continue
			var at: Vector2 = p.view.stage.at(he.position + Vector3.UP * 2.05) - global_position
			if at.y < 44 or at.y > size.y - (66 if p.panels() else 4) or at.x < 10 or at.x > size.x - 10:
				continue
			var e: float = p.shown_energy(i)
			draw_rect(Rect2(at.x - 10.5, at.y - 4, 21, 4.4), Color(0, 0, 0, .55))
			draw_rect(Rect2(at.x - 9.7, at.y - 3.2, 19.4 * e / 100.0, 2.8), Look.FIT if e > 60 else Look.LAMP if e > 40 else Look.FLARE)

	func _name(i: int, big: bool, not_here: Rect2) -> Rect2:
		var who: Footballer = p.live.shown[i]
		var cam: Camera3D = p.view.cam
		if who == null or cam.is_position_behind(p.view.men[i].position + Vector3.UP):
			return Rect2()
		var at: Vector2 = p.view.stage.at(p.view.men[i].position + Vector3.UP * 2.12) - global_position
		var z := 11.6 if big else 10.4
		var f := Look.bold() if big else Look.semi()
		var w := Look.width(who.last(), z, f) + 12
		var mine: bool = big and (0 if i < 11 else 1) == p.live.mine
		var r := Rect2(at.x - w * .5, at.y - (24 if mine else 19), w, 17)
		if not_here.size.x > 0 and r.grow(2).intersects(not_here):           # two names never lie on each other: his goes to the side he comes from
			r.position.x = not_here.position.x - w - 4 if at.x < not_here.get_center().x else not_here.end.x + 4
		if r.position.y < 42 or r.end.y > size.y - (66 if p.panels() else 4) or r.position.x < 2 or r.end.x > size.x - 2:
			return Rect2()
		var dark := Look.hue(Color(0.054, 0.075, 0.098), Color(0.087, 0.094, 0.104), .74 if big else .62)
		draw_rect(Rect2(r.position.x + 1, r.position.y, r.size.x - 2, r.size.y), dark)   # plain rectangles: a round box is a small mesh of its own, new for every picture
		draw_rect(Rect2(r.position.x, r.position.y + 1, 1, r.size.y - 2), dark)
		draw_rect(Rect2(r.end.x - 1, r.position.y + 1, 1, r.size.y - 2), dark)
		draw_rect(Rect2(r.position.x + 1.5, r.end.y - 2, r.size.x - 3, 2), Color(p.clubs[0 if i < 11 else 1].crowd[0]))
		Look.put(self, who.last(), r.get_center().x, r.get_center().y - .6, z, Look.CHALK if big else Color(Look.CHALK, .9), f, 1)
		if mine:                                                             # how much he has left in his legs
			var e: float = p.shown_energy(i % 11)
			draw_rect(Rect2(r.position.x, r.end.y + 1, r.size.x, 5), dark)
			draw_rect(Rect2(r.position.x + 1.5, r.end.y + 2, (r.size.x - 3) * clampf(e / 100.0, .02, 1), 3), Look.FIT if e > 60 else Look.LAMP if e > 40 else Look.FLARE)
		return r


## the dark edge below the buttons. It only changes when they go away
class Ground_ extends Control:
	var p: Page
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		Look.fade(self, Rect2(-60, size.y - 80, size.x + 120, 81), Look.hue(Color(0.054, 0.074, 0.096), Color(0.086, 0.092, 0.102), 0), Look.hue(Color(0.054, 0.074, 0.096), Color(0.086, 0.092, 0.102), .72))


## the time on the score: letters only, so it can change as often as it likes
class Ticks extends Control:
	var text := ""
	var ink := Color.WHITE
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
	func say(t: String, x: float, c: Color) -> void:
		if t != text or c != ink or absf(position.x - x) > .1:
			text = t
			ink = c
			position = Vector2(x, 0)
			queue_redraw()
	func _draw() -> void:
		Look.put(self, text, 0, 14, 15, ink, Look.head(), 2)


## the score and the clock
class Plate extends Control:
	var p: Page
	var ticks := Ticks.new()
	var _was := []
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(ticks)
	func time() -> String:
		var l: LiveMatch = p.live
		return "Penalties %d–%d" % [l.spots().x, l.spots().y] if l.pens else "Full time" if l.over else "Half time" if p.break_ else "%d:%02d" % [int(l.clock), int(fmod(l.clock, 1.0) * 60)]
	## called for every picture: draws the plate again only if something on it is new
	func look() -> void:
		var l: LiveMatch = p.live
		if l == null:
			return
		var c := l.c
		var t := time()
		var more := l.half == 2 and l.clock >= 90 and not l.over and not l.pens
		var now := [l.score, c.sides[0].red, c.sides[1].red, more, l.over, l.pens, p.break_, l.shoot.size(), p.fold_, p.leg, t.length() > 5, Look.CHALK]
		if now != _was:
			_was = now
			queue_redraw()
		ticks.visible = p.fold_ == 0
		if ticks.visible:
			ticks.say(t, size.x - 9, Color.WHITE if more else Color("#1a222b"))
	func _draw() -> void:
		if p.live == null:
			return
		var l: LiveMatch = p.live
		var c := l.c
		var f := Look.head()
		var z := 15.0
		var more := l.half == 2 and l.clock >= 90 and not l.over and not l.pens  # added time: the clock is red, and beside it how much there is
		var t := time()
		var wt := maxf(Look.width("88:88", z, f), Look.width(t, z, f)) + 26
		var s := "%d – %d" % [l.score.x, l.score.y]
		var ws := Look.width(s, z, f) + 26
		var w := [Look.width(c.sides[0].club.code, z, f) + 26 + 9 * c.sides[0].red, Look.width(c.sides[1].club.code, z, f) + 24 + 9 * c.sides[1].red]
		var all: float = w[0] + ws + w[1] + wt
		size = Vector2(all, 28)
		# at a goal the letters go first, then the bar folds away from the right to the left; with the kick-off it comes back
		var ink := clampf(1 - p.fold_ * 3, 0, 1)
		var to := all * (1 - smoothstep(.25, 1.0, p.fold_))
		if to < 2:
			return
		var part := func(a: float, b: float, col: Color, col2: Color) -> void:   # a piece with leaning ends
			a = minf(a, to)
			b = minf(b, to)
			if b - a < 1:
				return
			var la := 0.0 if a == 0 else 9.0
			var lb := 0.0 if b == all else 9.0
			draw_polygon(PackedVector2Array([Vector2(a + la, 0), Vector2(b + lb, 0), Vector2(b, 28), Vector2(a, 28)]), PackedColorArray([col, col, col2, col2]))
		var top := Look.hue(Color("#3c5f7e"), Color("#565c66"), .97)
		var low := Look.hue(Color("#142435"), Color("#1d2025"), .97)
		var x0: float = w[0]
		var x1: float = x0 + ws
		var x2: float = x1 + w[1]
		part.call(0, x2, top, low)
		part.call(x0 - 2, x0 + 5, Color(p.clubs[0].crowd[0]).lightened(.15), Color(p.clubs[0].crowd[0]).darkened(.1))
		part.call(x1 - 2, x1 + 5, Color(p.clubs[1].crowd[0]).lightened(.15), Color(p.clubs[1].crowd[0]).darkened(.1))
		part.call(x2, all, Color("#e2403c") if more else Color("#ffffff"), Color("#b81d1d") if more else Color("#c3cbd3"))
		for k in 2:
			var from: float = 12.0 if k == 0 else x1 + 17
			var e := from + Look.put(self, c.sides[k].club.code, from, 14, z, Color(Look.CHALK, ink), f)
			for j in c.sides[k].red:
				draw_rect(Rect2(e + 4 + j * 9, 9, 6, 9), Color(Color("#e0242b"), ink))
		Look.put(self, s, (x0 + x1) * .5 + 5, 14, z, Color(Look.CHALK, ink), f, 1)
		if p.fold_ > 0:
			Look.put(self, t, all - 9, 14, z, Color(Color.WHITE if more else Color("#1a222b"), ink), f, 2)
		if more and p.fold_ == 0:
			Look.box(self, Rect2(all + 2, 3, 27, 22), Color("#e6eaee"), 3)
			Look.put(self, "+%d" % maxi(1, roundi(l.c.length - 90)), all + 15.5, 14, 13, Color("#1a222b"), f, 1)
		if p.leg and not l.pens:                                             # which of two matches, and how it stands over both
			var both := "First leg" if p.leg == 1 else "Second leg"
			var sum := "" if p.leg == 1 else "%d–%d on aggregate" % [l.score.x + c.lead[0], l.score.y + c.lead[1]]
			var wa := Look.width(both, 11.6, Look.bold()) + 14
			var wb := Look.width(sum, 11.6, Look.semi()) + 16 if sum else 0.0
			Look.box(self, Rect2(0, 31, wa + wb, 19), Look.hue(Color(0.054, 0.075, 0.098), Color(0.087, 0.094, 0.104), .88), 4)
			Look.box(self, Rect2(0, 31, wa, 19), Look.LAMP, 4)
			Look.put(self, both, wa * .5, 41, 11.6, Look.INK, Look.bold(), 1)
			if sum:
				Look.put(self, sum, wa + 8, 41, 11.6, Look.CHALK, Look.semi())
		if l.pens:                                                           # who has scored, who has not: a row of balls for each side
			for k in 2:
				var mine := l.shoot.filter(func(q): return q.side == k)
				var many := maxi(5, maxi(mine.size(), l.shoot.size() - mine.size()))
				var from := maxi(0, many - 7)
				Look.box(self, Rect2(0, 32 + k * 23, 62 + (many - from) * 19, 21), Look.hue(Color(0.054, 0.075, 0.098), Color(0.087, 0.094, 0.104), .90), 5)
				Look.box(self, Rect2(0, 32 + k * 23, 5, 21), Color(p.clubs[k].crowd[0]), 2)
				Look.put(self, c.sides[k].club.code, 13, 42.5 + k * 23, 12.5, Look.CHALK, f)
				for j in range(from, many):
					var at := Vector2(64 + (j - from) * 19, 42.5 + k * 23)
					if j >= mine.size():
						draw_arc(at, 5.5, 0, TAU, 20, Color(Look.CHALK, .4), 1.4, true)
					else:
						draw_circle(at, 6.4, Look.FIT if mine[j].kind == Contest.GOAL else Look.FLARE, true, -1, true)


## while the highlights are on: which scene, and on to the next
class ClipBar extends Control:
	var p: Page
	var next := Tap.new("Next scene", "dark")
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		visible = false
		add_child(next)
	func _draw() -> void:
		if p.showing < 0:
			return
		var q: Dictionary = p.shown_of[p.showing]
		draw_rect(Rect2(-60, 0, size.x + 120, 26), Color(0, 0, 0, .88))
		draw_rect(Rect2(-60, size.y - 26, size.x + 120, 40), Color(0, 0, 0, .88))
		Look.put(self, "Highlights, %d of %d" % [p.showing + 1, p.shown_of.size()], size.x * .5, 13, 12, Look.CHALK, Look.semi(), 1)
		var w := Look.width(q.name, 20, Look.head()) + 150
		var r := Rect2(24, size.y - 86, maxf(w, 230), 48)
		Look.box(self, r, Color(.02, .03, .045, .90), 5)
		Look.box(self, Rect2(r.position, Vector2(6, r.size.y)), Color(p.clubs[q.side].crowd[0]), 2)
		Look.put(self, "%d'" % q.minute, r.position.x + 18, r.get_center().y, 20, Look.LAMP, Look.head())
		Look.put(self, q.name, r.position.x + 62, r.position.y + 17, 18, Look.CHALK, Look.head())
		Look.put(self, q.what, r.position.x + 62, r.position.y + 36, 11.4, Look.HAZE, Look.semi())
		Look.put(self, "%d–%d" % [q.score.x, q.score.y], r.end.x - 14, r.get_center().y, 21, Look.CHALK, Look.heavy(), 2)


## how he watches: three buttons on top of each other
class Ways extends Control:
	var p: Page
	const WORDS := ["3D view", "2D view", "Auto"]
	const ORDER_ := [1, 0, 2]
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		size = Vector2(74, 78)
	func _draw() -> void:
		Look.box(self, Rect2(Vector2.ZERO, size), Look.hue(Color(.035, .05, .07, .84), Color(.07, .075, .083, .86)), 5)
		for k in 3:
			var r := Rect2(0, k * 26, size.x, 26)
			var on: bool = p.look_ == ORDER_[k]
			if on:
				Look.fade(self, r.grow(-1.5), Look.hue(Color("#3a9bd6"), Color("#e9b83c")), Look.hue(Color("#1a5f93"), Color("#a9750e")), 4)
			elif k:
				draw_line(Vector2(6, r.position.y), Vector2(size.x - 6, r.position.y), Color(1, 1, 1, .10), 1)
			Look.put(self, WORDS[ORDER_[k]], size.x * .5, r.get_center().y - .4, 11.4, Look.hue(Look.CHALK, Color("#221800")) if on else Look.CHALK, Look.semi(), 1)
	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			accept_event()
			if not e.pressed:
				Beep.play("switch")
				p.look_as(ORDER_[clampi(int(e.position.y / 26), 0, 2)])
				queue_redraw()


## how far the team goes forward: a slider from blue to red
class Lean extends Control:
	const WORDS := ["Everybody back", "Defend", "Defend a little", "As planned", "Attack a little", "Attack", "Everybody forward"]
	var p: Page
	var held := false
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
	static func word(v: float) -> String:
		return WORDS[0 if v < .10 else 1 if v < .30 else 2 if v < .46 else 3 if v <= .54 else 4 if v < .70 else 5 if v < .90 else 6]
	func _draw() -> void:
		Look.box(self, Rect2(Vector2.ZERO, size), Look.hue(Color(0.090, 0.121, 0.154), Color(0.139, 0.149, 0.163), .88), 6, Color(Look.CHALK, .30), 1.2)
		Look.put(self, "Defend", 13, 11.5, 10.2, Look.HAZE, Look.semi())
		Look.put(self, word(p.mood), size.x * .5, 11.5, 10.6, Look.CHALK, Look.bold(), 1)
		Look.put(self, "Attack", size.x - 13, 11.5, 10.2, Look.HAZE, Look.semi(), 2)
		var r := Rect2(13, 26, size.x - 26, 8)
		var c := [Look.hue(Color("#6598c1"), Color("#848e9d")), Color("#46b259"), Color("#ffce54"), Color("#e8453c")]
		for k in 3:
			var x0: float = r.position.x + r.size.x * [0.0, .38, .66][k]
			var x1: float = r.position.x + r.size.x * [.38, .66, 1.0][k]
			Look.fade(self, Rect2(x0, r.position.y, x1 - x0 + (.3 if k < 2 else 0.0), r.size.y), c[k], c[k + 1], 4.5, true, 9 if k == 0 else 6 if k == 2 else 0)
		draw_line(Vector2(r.get_center().x, r.position.y - 2.5), Vector2(r.get_center().x, r.position.y), Color(Look.CHALK, .7), 1.5)
		var at := Vector2(r.position.x + r.size.x * p.mood, r.get_center().y)
		draw_circle(at + Vector2(0, 1.5), 11, Color(0, 0, 0, .35), true, -1, true)
		draw_circle(at, 11.5 if held else 10.4, Look.CHALK, true, -1, true)
	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			accept_event()
			held = e.pressed
			if held:
				_go(e.position.x)
			else:
				p.lean_done()
			queue_redraw()
		elif e is InputEventMouseMotion and held:
			accept_event()
			_go(e.position.x)
	func _go(x: float) -> void:
		var v := clampf((x - 13) / (size.x - 26), 0, 1)
		p.mood = .5 if absf(v - .5) < .035 else v                            # the middle holds a little
		queue_redraw()
	func _has_point(q: Vector2) -> bool:
		return Rect2(-4, -8, size.x + 8, size.y + 16).has_point(q)


## where everybody is
class Chart extends Control:
	var p: Page
	var _wait := 0.0
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _process(dt: float) -> void:
		_wait += dt
		if _wait > .09 and is_visible_in_tree():
			_wait = 0
			queue_redraw()
	func _draw() -> void:
		if p.view == null or p.view.men.size() < 22:
			return
		Look.box(self, Rect2(Vector2.ZERO, size), Color(0.118, 0.376, 0.165, .88), 5, Color(Look.CHALK, .45), 1.2)
		var c := Color(Look.CHALK, .45)
		var m := size / Vector2(105, 68)
		draw_line(Vector2(size.x * .5, 1), Vector2(size.x * .5, size.y - 1), c, .8, true)
		draw_arc(size * .5, 9.15 * m.x, 0, TAU, 24, c, .8, true)
		draw_polyline(PackedVector2Array([Vector2(1, size.y * .5 - 20 * m.y), Vector2(16.5 * m.x, size.y * .5 - 20 * m.y), Vector2(16.5 * m.x, size.y * .5 + 20 * m.y), Vector2(1, size.y * .5 + 20 * m.y)]), c, .8, true)
		draw_polyline(PackedVector2Array([Vector2(size.x - 1, size.y * .5 - 20 * m.y), Vector2(size.x - 16.5 * m.x, size.y * .5 - 20 * m.y), Vector2(size.x - 16.5 * m.x, size.y * .5 + 20 * m.y), Vector2(size.x - 1, size.y * .5 + 20 * m.y)]), c, .8, true)
		for i in 22:
			var q: Man = p.view.men[i]
			if not q.visible or absf(q.position.x) > 53:
				continue
			draw_circle((Vector2(q.position.x, q.position.z) + Vector2(52.5, 34)) * m, 2.3, p.dots[0 if i < 11 else 1], true, -1, true)
		var b: Vector3 = p.view.st.get("ball", Vector3.ZERO)
		draw_circle((Vector2(b.x, b.z) + Vector2(52.5, 34)).clamp(Vector2.ZERO, Vector2(105, 68)) * m, 1.9, Color.WHITE, true, -1, true)


## goal! The scorer beside the score, on the colour of his club
class GoalCard extends Control:
	var p: Page
	var q := {}
	var t := 0.0
	var stay := 4.6
	var man := Figure.new()
	var pane := Control.new()
	var pic := Ground.new()
	var again := Tap.new("See it again", "full")
	var on_ := Tap.new("Go on", "line")
	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		visible = false
		pic.soft = true
		add_child(pic)
		add_child(man)
		pane.mouse_filter = Control.MOUSE_FILTER_IGNORE
		pane.draw.connect(_pane)
		add_child(pane)
		add_child(on_)
		add_child(again)
		again.tapped.connect(func(): away(true))
		on_.tapped.connect(func(): away(false))
	func show_goal(what: Dictionary, page_: Page) -> void:
		p = page_
		q = what
		t = 0
		stay = 4.6 if q.side == p.live.mine else 3.4
		visible = true
		man.wear(q.man, p.g.c.w, p.clubs[q.side].raw if q.man.pos else p.clubs[q.side].goal)
		man.clip = "joy"
		man.smile = .95
		man.turn = -.7
		man.turn_to = .16
		place()
	func place() -> void:
		var e := 1.0 - pow(1.0 - clampf(t / .38, 0, 1), 3)
		pic.position = Vector2(-60, 0)
		pic.size = Vector2(size.x + 120, size.y)
		pic.modulate = Color(0.620, 0.620, 0.660)
		man.at(size.x * .02 - (1 - e) * 170, -4, size.x * .47, size.y + 4)
		var tall := 1.24
		man.frame = Vector2(2.15 - tall, 2.15)
		pane.position = Vector2((1 - e) * size.x * .62, 0)
		pane.size = size
		again.at(size.x - 20 - again.wide(), size.y - 48, again.wide(), 32)
		on_.at(again.position.x - 10 - on_.wide(), size.y - 48, on_.wide(), 32)
		again.visible = e > .9
		on_.visible = e > .9
		pane.queue_redraw()
	func away(film: bool) -> void:
		visible = false
		man.wear(null, null, [])
		if not film and p.view:
			p.view.skip_film()
		p.fresh()
	func _process(dt: float) -> void:
		if not visible:
			return
		t += dt
		if t < .6:
			place()
		if t > stay:
			away(true)
	func _pane() -> void:
		var w := size.x
		var h := size.y
		var main := Color(p.clubs[q.side].crowd[0])
		var ink := Look.ink_on(main)
		var x := w * .475
		var lean_ := h * .175
		var dark := main.darkened(.30)
		pane.draw_polygon(PackedVector2Array([Vector2(x, 0), Vector2(w * 1.7, 0), Vector2(w * 1.7, h), Vector2(x - lean_, h)]), PackedColorArray([Color(main, .97), Color(dark, .98), Color(dark, .98), Color(main, .97)]))
		var f := Look.heavy()
		Look.put(pane, "GOAL", x - 18, h * .33, 168, Color(ink, .11), f)
		var l := w * .553
		Look.put(pane, "Goal!", l, h * .295, 74, ink, f)
		var name_: String = q.man.name
		var z := 31.0
		while Look.width(name_, z, Look.head()) > w - l - 14 and z > 17:
			z -= 1
		Look.put(pane, name_, l, h * .452, z, ink, Look.head())
		var s := "%d minutes" % q.minute
		if q.how:
			s += ", from the penalty spot" if q.how == Contest.PENALTY else ", straight from the free kick"
		elif q.help:
			s += ", pass by %s" % q.help.last()
		s += ". His %s of the season" % (["", "first", "second", "third"][q.count] if q.count < 4 else Look.nth(q.count))
		Look.put(pane, s, l, h * .530, 13, ink, null, 0, w - l - 12)
		var c: Contest = p.live.c
		var a := c.sides[0].club.code
		var b := c.sides[1].club.code
		var score := "%d – %d" % [q.score.x, q.score.y]
		var wa := Look.width(a, 16, Look.head())
		var ws := Look.width(score, 33, f)
		var wb := Look.width(b, 16, Look.head())
		var r := Rect2(l, h * .598, wa + ws + wb + 58, 46)
		Look.box(pane, r, Look.CHALK, 5)
		Look.put(pane, a, r.position.x + 16, r.get_center().y, 16, Look.INK, Look.head())
		Look.put(pane, score, r.position.x + 29 + wa, r.get_center().y + .5, 33, Look.INK, f)
		Look.put(pane, b, r.end.x - 16, r.get_center().y, 16, Look.INK, Look.head(), 2)
		var m: float = clampf(c.sides[q.side].marks.get(q.man, 7.0), 3, 10)
		Look.put(pane, "His mark today", r.end.x + 17, r.position.y + 10, 11, Color(ink, .85))
		Look.put(pane, "%.1f" % m, r.end.x + 17, r.position.y + 31, 25, ink, f)
	func _gui_input(e: InputEvent) -> void:                                  # a press anywhere: on with it
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			accept_event()
			if t > .5:
				away(true)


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


var dots := [Color.RED, Color.BLUE]


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	for x: Control in [flat, over, plate, lean, chart, goal, skills, ways]:
		x.p = self
	flat.visible = false
	add(flat)
	blink.color = Look.hue(Color(0.017, 0.024, 0.032), Color(0.028, 0.031, 0.034), 0)
	blink.mouse_filter = Control.MOUSE_FILTER_IGNORE
	blink.visible = false
	add(blink)
	add(paper)
	edge_.p = self
	add(edge_)
	add(over)
	add(plate)
	add(skills)
	for t: String in ["Change a man", "Line-up", "Numbers", "Plan: level", "1×"]:
		tools.append(add(Tap.new(t, "dark", 12)) as Tap)
	tools[0].tapped.connect(func(): g.sheet(MenSheet.new().about(live, g.fresh_arc)))
	tools[1].tapped.connect(show_board)
	tools[2].tapped.connect(func(): g.sheet(StatsSheet.new().about(live.c.sides[0].club, live.c.sides[1].club, live.numbers())))
	tools[3].tapped.connect(func(): g.sheet(PlanSheet.new().about(live)))
	tools[4].tapped.connect(func():
		speed = 1.0 if speed > 1 else 1.25
		_tools())
	strip_.p = self
	add(strip_)
	strip_.next.tapped.connect(func(): _next_scene())
	add(scenes)
	scenes.sign_ = "ball"
	scenes.tapped.connect(watch)
	add(ways)
	add(fold)
	fold.sign_ = "back"
	fold.pad = 3
	fold.tapped.connect(func():
		folded = not folded
		fresh())
	add(coach)
	coach.pad = 4
	coach.tapped.connect(func():
		g.c.coach.on = not g.c.coach.on
		if g.c.coach.on:
			live.c.coach_on(live.mine, int(live.clock))
			var some := range(3).filter(func(k): return int(g.c.coach.many[k]) > 0 and int(g.c.coach.at[k]) > live.clock).map(func(k): return "%d'" % int(g.c.coach.at[k]))
			g.say("Your assistant changes players at %s" % ", ".join(some) if not some.is_empty() else "Auto sub is on. No time is left for it in this match")
		else:
			g.say("Auto sub is off: you make the changes")
		_step_aside())
	add(leave)
	leave.tapped.connect(back)
	add(lens)
	lens.sign_ = "camera"
	lens.pad = 11
	lens.tapped.connect(func():
		MatchView.camera = (MatchView.camera + 1) % MatchView.CAMERAS.size()
		lens_t = 2.4
		g.keep_settings()
		view.show_match(0.0) if paused else null)
	add(calls)
	calls.chosen.connect(call_out)
	add(lean)
	add(chart)
	add(strat)
	strat.chosen.connect(strategy)
	add(card)
	add(goal)


func look_as(k: int) -> void:
	look_ = k
	hot = 0
	_tools()
	g.keep_settings()
	if k == 2:
		g.say("From above in midfield, 3D when it gets dangerous")


## are the panels at the lower edge there?
func panels() -> bool:
	return live != null and board == null and not live.over and not goal.visible and not opening and not folded


func veil() -> Array:
	return [0, 0, 0]


func open(_what = null) -> void:
	_clear()
	var c := g.c
	var m := c.match_today()
	var h := c.w.clubs[m[1]]
	var a := c.w.clubs[m[2]]
	head_ = c.title(m)
	where_ = c.ground(m)
	loading = "%s v %s|%s" % [h.name, a.name, where_]
	time_ = "%s, %s" % [Day.WEEK[Day.week(m[0])], League.hour(m)]
	Studio.kit(h)
	Studio.kit(a, Kits.away(h, a) != a.home_kit)
	fresh()
	for k in 3:
		await get_tree().process_frame
	own = c.club.plan.v.duplicate()
	kept_v = own.duplicate()
	kept_calls = c.club.plan.calls.duplicate()
	calls.plan = c.club.plan
	shape = c.club.plan.shape
	own_ = c.club.plan.own.duplicate(true)
	known_ = c.club.plan.known.duplicate()
	var contest := c.kick_off(true)
	MatchCore.load_moves(FileAccess.get_file_as_bytes("res://data/motion.bin"))
	clubs = [_dress(contest.sides[0], h.home_kit, a, 0), _dress(contest.sides[1], Kits.away(h, a), h, 1)]
	for k in 2:
		var goal := Kits.keeper(clubs[0].raw, clubs[1].raw, k)
		clubs[k]["goal"] = goal
		clubs[k]["keeper"] = Looks.kit(goal)
	var l := LiveMatch.of(contest, 0 if h == c.club else 1)
	var land := c.w.leagues[h.league].land
	sky = Weather.over(land, m[0], h.i)
	Light.set_(opt_light if opt_light else Light.at(League.hour(m), Day.parts(m[0])[1], land in Weather.BELOW), sky)
	view = MatchView.new()
	var stage := Stage.new(view)
	g.add_child(stage)
	g.move_child(stage, 0)
	view.build(clubs, 1536, Arena.of(h, c.neutral(m)))
	l.core.set_ground(1 if sky == "rain" else 0)
	Quality.better()
	Quality.apply(view)
	view.start(l.core)
	noise = MatchSound.new()
	add_child(noise)
	if sky == "rain":
		noise.rain()
	talk = Talk.of(l, h, a, League.hour(m) >= "18")
	talk.today = c.w.day
	add_child(talk)
	var rows := c.league().table(c.w)
	leg = m[Cup.LEG] if m.size() > 5 else 0
	var kind := ""                                                           # what a cup match is about
	if m.size() > 5:
		var cup := c.cup_of(m)
		var r: Dictionary = cup.rounds[m[Cup.ROUND]]
		if r.left == 2 and m[Cup.LEG] != 1:
			feast = {"kind": "europe" if cup.rank == 8 or cup.rank in Cup.ABROAD else "cup", "silver": cup.rank in [0, 3, 6, 7, 12, 14], "name": cup.name, "rank": cup.rank}
		kind = "playoff" if cup.rank == 6 else "cup" if cup.rank in [7, 8] else "cup_final" if r.left == 2 and r.legs == 1 else "cup_table" if r.table else ["cup", "cup_first", "cup_second"][m[Cup.LEG]]
	talk.hello(rows.find(h) + 1, rows.find(a) + 1, rows.size(), kind)
	_stood = 0.0
	Engine.max_fps = Quality.pace()
	DisplayServer.screen_set_keep_on(true)
	Quality.unbound(true, view)
	live = l
	loading = ""
	var d0 := Color(clubs[0].crowd[0])
	var d1 := Color(clubs[1].crowd[0])
	dots = [d0.lightened(.15) if d0.get_luminance() < .12 else d0, d1.lightened(.15) if d1.get_luminance() < .12 else d1]
	if Look.far(dots[0], dots[1]) < .5:
		dots[1] = Look.hue(Color("#1d252b"), Color("#1e1f21")) if dots[0].get_luminance() > .4 else Color("#f2f4ee")
	Ground.dress(h)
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
	l["name"] = p.last()
	return l


func _clear() -> void:
	legs_ = PackedFloat32Array()
	star_ = [null, 0.0, 0]
	feast = {}
	paper.visible = false
	if view:
		view.stage.queue_free()
	view = null
	if noise:
		noise.queue_free()
	noise = null
	if talk:
		talk.queue_free()
	talk = null
	live = null
	opening = false
	scene = 0
	shown_for = 0
	board = null
	for x in get_children():
		if x is Page:
			x.queue_free()
	paused = false
	break_ = false
	mood = .5
	speed = 1.0
	_tools()
	skills.clear()
	folded = false
	clips.clear()
	showing = -1
	_took = false
	asked = {}
	said = {}
	glad = 0
	fold_ = 0
	scored = {}
	last_goal = {}
	goals_ = []
	pause_t = -1
	stop_why = ""
	stop_next = ""
	_half_away()
	goal.visible = false
	goal.man.wear(null, null, [])
	minute = -1
	ended = 0
	blink.color.a = 0
	blink.visible = false
	card.put_away()


func fresh() -> void:
	var w := wide()
	var h := high()
	var on := live != null and board == null and not goal.visible and not opening and half_ == null and showing < 0
	over.visible = board == null and not goal.visible and half_ == null and showing < 0
	scenes.visible = on and live.over and not clips.is_empty()
	scenes.at(14, 48, scenes.wide(), 30)
	if half_:
		half_.fresh()
		half_.visible = board == null and showing < 0
	over.position = Vector2.ZERO
	over.size = size
	edge_.size = size
	edge_.queue_redraw()
	plate._was = []
	paper.position = Vector2.ZERO
	paper.size = size
	plate.position = Vector2(14, 10)
	plate.visible = on
	blink.position = Vector2(-80, 0)
	blink.size = Vector2(size.x + 160, size.y)
	goal.position = Vector2.ZERO
	goal.size = size
	var x := w - 14
	for k in [4, 3, 2, 1, 0]:
		var t := tools[k]
		t.pad = 10
		x -= t.wide()
		t.at(x, 10, t.wide(), 28)
		t.visible = on and (k != 0 or not live.over)
		t.queue_redraw()
		x -= 6
	flat.position = Vector2.ZERO
	flat.size = size
	skills.position = Vector2(0, 24 if leg else 0)                               # below "Second leg"
	skills.size = size
	skills.visible = on and not live.over
	calls.size = Vector2(clampf(w * .37, 300, 330), 44)
	chart.size = Vector2(72, 44)
	calls.position.x = 48
	fold.size = Vector2(28, 44)
	fold.position.x = 14
	ways.position.x = 14
	chart.position.x = w - 104 - 72
	lean.position.x = calls.position.x + calls.size.x + 10
	lean.size = Vector2(chart.position.x - 8 - lean.position.x, 44)
	for c: Control in [calls, lean, chart]:
		c.visible = on and not live.over and scene < 1
		c.queue_redraw()
	_step_aside()
	card.position = Vector2(14, 128)
	over.queue_redraw()
	if board:
		board.size = size
		board.fresh()


func _tools() -> void:
	tools[4].text = "1×" if speed == 1 else "1.25×"
	tools[4].kind = "full" if speed > 1 else "dark"
	for k in [3, 4]:
		tools[k].queue_redraw()
	if live:
		fresh()


## in a scene the buttons go down and out of the picture
func _step_aside() -> void:
	var h := high()
	var e := scene * scene * (3 - 2 * scene)
	fold.position.y = h - 54 + e * 66
	fold.visible = live != null and board == null and not live.over and not goal.visible and not opening and scene < 1 and half_ == null
	fold.pivot_offset = fold.size * .5
	fold.rotation = PI if folded else 0.0
	ways.position.y = h - 138 + e * 150
	ways.visible = fold.visible and not folded
	coach.at(14, h - 138 - 34 + e * 184, 74, 29)
	coach.visible = ways.visible
	coach.text = "Auto: on" if g.c and g.c.coach.on else "Auto: off"
	coach.kind = "full" if g.c and g.c.coach.on else "dark"
	coach.queue_redraw()
	lens.at(wide() - 14 - 40, h - 137 + e * 150, 40, 32)
	lens.visible = fold.visible and not from_above
	for c: Control in [calls, lean, chart]:
		c.position.y = h - 54 + e * 66
		c.visible = live != null and panels() and scene < 1 and half_ == null
	for k in tools.size():
		tools[k].position.y = 10 - e * 48
		tools[k].visible = live != null and board == null and not goal.visible and not opening and half_ == null and showing < 0 and scene < 1 and (k != 0 or not live.over)
	over.queue_redraw()


func arc() -> Array:
	if live == null:
		return ["", ""]
	if showing >= 0:
		return ["Skip", "highlights"]
	if board:
		return board.arc()
	if goal.visible:
		return ["", ""]
	if opening:
		return ["Kick off", "now"]
	if live.over:
		return ["Go on", "Full time"]
	if break_:
		return ["Extra time" if live.c.normal else "2nd half", ""] if half_ else ["Go on", "90 minutes" if live.c.normal else "Half time"]
	return ["Go on" if paused else "Pause", ""]


func arc_tapped() -> void:
	if live == null:
		return
	if showing >= 0:
		_scenes_over()
	elif board:
		board.arc_tapped()
	elif opening:
		paused = false                                                       # a call or a look away can have stopped it during the walk-out
		live.core.end_show()
	elif live.over:
		finish()
	elif break_ and half_ == null:
		show_half()
	elif break_:
		_half_away()
		pause_t = -1
		break_ = false
		paused = false
		card.put_away()
		live.second_half()
	else:
		paused = not paused
	g.fresh_arc()


## the match stops by itself at a goal kick, an injury or a red card, if he wants that. dt = seconds of the picture
func _stops(dt: float) -> void:
	if stop_next == "":
		return
	stop_t += dt
	if live.over or break_ or live.pens or opening:
		stop_next = ""
	elif stop_t > .7 and glad == 0 and scene == 0 and int(view.st.get("view", 0)) == 0 and not view.st.get("film", false):
		stop_why = stop_next
		stop_next = ""
		paused = true
		Beep.play("page")
		g.fresh_arc()


func _stop_for(what: String, why: String) -> void:
	if g.c.stops.get(what, false) and not live.over:
		stop_next = why
		stop_t = 0


## the menu of a match that stands still
func strategy(k: int) -> void:
	if k == 4:
		paused = false
		g.fresh_arc()
	elif k == 0:
		g.sheet(OptionsSheet.new().about(live.me().plan, func():
			own[4] = live.me().plan.v[4]
			live.sliders()
			calls.queue_redraw()
			tools[3].say("Plan: %s" % PlanSheet.word(live.c.balance(live.mine)))))
	else:
		show_board()
		board.strategy(k)


## paused: the way out, for a phone without a back button
func _way_out() -> void:
	if not paused:
		stop_why = ""
	strat.title = "Stopped: %s" % stop_why if stop_why else "The match is paused"
	var was_ := strat.visible
	strat.visible = paused and live != null and board == null and not live.over and not break_ and not opening and not goal.visible and (not card.visible or stop_why != "")
	if strat.visible and not was_:
		strat.position = Vector2((wide() - strat.size.x) * .5, 92)
		strat.queue_redraw()
	leave.at((wide() - leave.wide()) * .5, 58)
	leave.visible = paused and tools[1].visible and not live.over and not break_ and not card.visible and not OS.has_feature("android")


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
	board.used.connect(func():                                               # what he has set there is his plan now
		own = live.me().plan.v.duplicate()
		mood = .5
		_board_away())
	fresh()
	g.fresh_arc()


func _board_away() -> void:
	if board:
		board.queue_free()
		board = null
	fresh()
	g.fresh_arc()


## the slider: from his own plan to everybody back or everybody forward
const BACK := [.12, .34, .34, -1.0, .24]
const FORWARD := [1.0, .84, .78, -1.0, .76]


func lean_done() -> void:
	var v := live.me().plan.v
	var to: Array = BACK if mood < .5 else FORWARD
	for i in 5:
		v[i] = own[i] if to[i] < 0 else lerpf(own[i], to[i], absf(mood - .5) * 2)
	live.me().plan.v = v
	live.sliders()
	var what: String = {"Everybody back": "The team sits deep and saves its legs", "As planned": "Back to your plan", "Everybody forward": "Everybody forward. The back is open"}.get(Lean.word(mood), "")
	if what:
		g.say(what)


func set_mood(v: float) -> void:
	mood = v
	lean.queue_redraw()
	lean_done()
	if talk:
		talk.mood(v, live.mine)


const SAID := [["Pass as you see it", "Short passes, keep it on the grass", "Long balls to the front"], ["Attack where there is room", "Everything over the left", "Straight through the middle", "Everything over the right", "Out to both wings"],
	["Play your game", "Keep the ball, make them run", "Win it and go. Forward at once"], ["Back to your shape", "Press them high. It costs energy", "Stand deep and wait for them"], ["Shoot when it is right", "Shoot whenever you see the goal", "Only shoot from a good place"]]
const TOLD := {"0 2": 1, "2 1": 2, "3 1": 3, "1 4": 4, "4 1": 5}                # what the people at the microphone have a line for


func call_out(k: int, way: int) -> void:
	live.call_out(k, way)
	calls.queue_redraw()
	if talk and TOLD.has("%d %d" % [k, way]):
		talk.order(TOLD["%d %d" % [k, way]], live.mine)
	g.say(SAID[k][way])


var _stood := 0.0


## the match is stopped: after half a second the last picture stays, 30 pictures a second are enough for the buttons, and after two minutes the screen may go dark
func _rest(stop: bool, dt: float) -> void:
	var was := _stood
	_stood = _stood + dt if stop else 0.0
	if (_stood > .5) != (was > .5):
		view.stage.still = _stood > .5
		Engine.max_fps = 30 if _stood > .5 else Quality.pace()
	if (_stood > 120) != (was > 120):
		DisplayServer.screen_set_keep_on(_stood <= 120)


func finish() -> void:
	var c := g.c
	live.c.sides[live.mine].plan.v = kept_v
	live.c.sides[live.mine].plan.calls = kept_calls
	c.club.plan.shape = shape
	c.club.plan.own = own_
	c.club.plan.known = known_
	c.full_time(live.c)
	Quality.rest(get_viewport())
	Quality.unbound(false)
	g.keep_settings()
	_clear()
	Engine.max_fps = 60
	DisplayServer.screen_set_keep_on(false)
	Figure.calm_light()
	Ground.dress(c.club)
	g.go("after")
	g.save_game()


func _process(real: float) -> void:
	if live == null or view == null:
		return
	var t0_ := Time.get_ticks_usec()
	_way_out()
	var dt := pace_.even(real)
	if showing >= 0:
		_rest(false, real)
		noise.hush(false)
		view.show_match(minf(dt, .05))
		if not view.clip_plays():
			_next_scene()
		return
	var stop := paused or board != null or g.sheets.get_child_count() > 0 or goal.visible or half_ != null
	_look_from(dt, stop)
	_rest(stop and not goal.visible, real)
	noise.hush(stop and not goal.visible)
	var b: Vector3 = view.st.get("ball", Vector3.ZERO)
	noise.breathe(dt, smoothstep(18, 47, absf(b.x)), int(view.st.get("own", 0)) == 0, talk.loud if talk else 0.0)
	if talk:
		talk.hush(stop and not goal.visible)
		if not stop or goal.visible:
			talk.tick(dt, bool(view.st.get("play", false)) and absf(b.x) < 32 and not goal.visible)
	if not stop:
		var plays: bool = int(view.st.get("view", 0)) == 0 and not view.st.get("film", false) and glad == 0 and not opening and not break_ and not live.over
		if plays:
			Quality.watch(real, view, int(live.clock))
		brisk = move_toward(brisk, BRISK if plays else 1.0, dt * .8)         # open play is quick; a goal, a card and a scene take their time
		var d := minf(dt, .11) * speed * brisk * (1.5 if look_ == 2 and from_above and not break_ else 1.0)  # quick through midfield
		for k in 1 + int(d > .055) + int(d > .11):                           # a late picture is no reason for slow motion: the match takes two steps
			live.step(d / (1 + int(d > .055) + int(d > .11)))
		if break_:                                                           # they walk off; then the dressing room
			pause_t += dt
			if pause_t > (1.6 if flat.visible else 11.6):
				show_half()
				return
		view.show_match(d)
		if view.net_hit > 5:
			noise.hear("net")
		var off := view.offside()
		if off.is_empty():
			lined = false
		elif not lined:
			lined = true
			var one: Footballer = live.man.get(live.core.man(off.man).id)
			caption(0 if off.man < 11 else 1, "Offside", "%s, by %s" % [one.last() if one else "The striker", "%d cm" % roundi(off.by * 100) if off.by < 1 else "%.1f m" % off.by], 4.5)
		if view.st.film and not view.st.has("off") and not _took and not goals_.is_empty():
			var last: Array = goals_[-1]
			_take(last[1], last[3], ["Goal", "Goal from the penalty spot", "Goal from a free kick"][last[4]] + (", pass by %s" % last[2] if last[2] and last[4] == 0 else ""), last[0])
		_took = view.st.film and not view.st.has("off")
		var dark: bool = view.st.get("fade", 0) > 0
		blink.color.a = move_toward(blink.color.a, 1.0 if dark else 0.0, d * (9.0 if dark else 4.0))
		blink.visible = blink.color.a > .004
		live.look(view.st)
		var row: bool = view.st.get("view", 0) == 7
		if row != opening:
			opening = row
			if not row and live.clock < 2:
				skills.begin()
			fresh()
			g.fresh_arc()
		var far := 1.0 if not from_above and (int(view.st.get("view", 0)) in [2, 3, 4, 5, 6, 8, 9, 10] or view.st.get("film", false) or glad > 0) or live.over else 0.0
		var see := int(view.st.get("view", 0))
		if see in [3, 4, 10] and glad == 1:
			glad = 2
		elif glad == 2 and see == 0 and not view.st.get("film", false) and not dark:
			glad = 0
		plate_t = plate_t + dt if glad == 2 else 0.0
		fold_ = move_toward(fold_, 1.0 if glad else 0.0, dt * (2.0 if glad else 5.0))
		if far != scene:
			scene = move_toward(scene, far, dt * 3.2)
			_step_aside()
		if opening:
			shown_for += d
			if view.walk >= 1 and (talk == null or not talk.busy() or shown_for > 16):
				live.core.end_show()
		_news()
		_stops(dt)
		skills.tick(dt)
		if int(live.clock) != minute:
			minute = int(live.clock)
			view.stadium.write("%d - %d" % [live.score.x, live.score.y], "%d'" % minute)
			_legs()
			tools[3].say("Plan: %s" % PlanSheet.word(live.c.balance(live.mine)))
			if minute % 5 == 0:
				fresh()
			if minute == 90 and live.half == 2 and not live.over:            # the fourth man holds up his board
				var more := live.c.length - 90
				caption(live.mine, "+%d" % more, "%d minutes more" % more, 4)
	if said and said.left > 0:
		said.left -= dt
	lens_t = maxf(0, lens_t - dt)
	if live.over:
		ended += dt
	over.queue_redraw()
	plate.look()
	edge_.visible = over.visible and panels() and scene < 1 and not from_above
	edge_.modulate.a = 1 - scene
	Quality.spent((Time.get_ticks_usec() - t0_) / 1000.0)


## from straight above, or in 3D? One picture fades into the other
func _look_from(dt: float, stop: bool) -> void:
	var st: Dictionary = view.st
	var above: bool = look_ == 1 and not st.get("film", false)                    # a goal is shown again in 3D, however he watches
	if look_ == 2 and st.has("ball"):
		var b: Vector3 = st.ball
		var u: float = b.x * st.attack * (1 if st.own == 0 else -1) + 52.5   # metres from the goal of those who have the ball
		if int(st.get("view", 0)) != 0 or st.get("film", false) or u > 73 or not goals_.is_empty() and goals_[-1][0] > live.clock:
			hot = 2.2
		elif not stop and u < 65:
			hot = maxf(0, hot - dt)
		above = hot <= 0
	above = above and not opening and board == null and not live.over and half_ == null and not (break_ and look_ == 2)
	if above != from_above:
		from_above = above
		if not above:
			view._snap = true
		fresh()
	var a := move_toward(flat.modulate.a if flat.visible else 0.0, 1.0 if above else 0.0, dt * 4.5)
	flat.modulate.a = a
	flat.visible = a > 0
	view.rest = a >= 1
	view.visible = not goal.visible and a < 1 and half_ == null              # nobody sees the pitch behind the card


func caption(side: int, title_: String, text: String, seconds := 4.0) -> void:
	said = {"side": side, "title": title_, "text": text, "left": seconds}


func _news() -> void:
	for q in live.news:
		match q.k:
			"talk":
				if q.what == "goalkick":
					_stop_for("goalkick", "goal kick")
				if q.what == "shoots" or q.what == "header":
					shot = [q.x, q.what == "header"]
				if q.what == "goal":
					shot[0] = q.x
				elif talk:
					talk.hear(q, view.st)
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
				scored[q.man] = scored.get(q.man, 0) + 1
				last_goal = q
				glad = 1
				q.count = q.man.goals + q.man.cup_goals + scored[q.man]
				q.score = live.score
				view.stadium.cheer(1.0, q.side)
				goals_.append([q.minute, q.man.last(), q.help.last() if q.help else "", q.side, q.how, q.man])
				noise.hear("goal", q.side == 0)
				view.stadium.write("%d - %d" % [live.score.x, live.score.y], "%d'" % int(live.clock))
				if talk:
					talk.goal(q, live.score, q.count, shot[0], shot[1])
			"replay":                                                        # between the cheering and the film: the card
				if not last_goal.is_empty() and board == null:
					last_goal.score = live.score
					goal.show_goal(last_goal, self)
					last_goal = {}
					said = {}
					fresh()
					g.fresh_arc()
			"penalty":
				caption(q.side, "Penalty!", "for %s" % clubs[q.side].short, 5.0)
				if talk:
					talk.penalty(q.side)
				noise.hear("ooh", q.side == 0)
			"missed":
				caption(1 - q.side if q.saved else q.side, "Penalty saved" if q.saved else "Penalty missed", "%s, %s" % [q.man.last(), clubs[q.side].short], 5.0)
				view.stadium.cheer(.8, 1 - q.side)
				if talk:
					talk.missed(q.saved)
			"card":
				caption(q.side, "Yellow card", "%s, %s" % [q.man.last(), clubs[q.side].short])
				if talk:
					talk.booked(q.man, q.side, false)
			"red":
				caption(q.side, "Red card", "%s, %s" % [q.man.last(), "his second yellow" if q.second else clubs[q.side].short], 5.0)
				if q.side == live.mine:
					g.fresh_arc()
				_stop_for("red", "red card")
				if talk:
					talk.booked(q.man, q.side, true)
			"in":
				var side := 0 if q.i < 11 else 1
				view.redress(q.i, _man(q["in"]), q["in"].pos == 0)
				if q.out and not live.c.sides[side].on.has(q.out):
					caption(side, "%s comes on" % q["in"].last(), "for %s" % q.out.last(), 3.5)
					if talk:
						talk.change(q["in"], q.out, side)
			"woke":
				skills.add_(q.side, q.man, q.skill, q.n, q.energy)
			"save":
				_take(q.man.last(), q.side, "Chance for %s, the keeper holds it" % clubs[q.side].short, int(live.clock) + 1)
			"mind":
				caption(q.side, "%s change their plan" % clubs[q.side].short, q.words, 6.0)
				Beep.play("page")
				tools[3].say("Plan: %s" % PlanSheet.word(live.c.balance(live.mine)))
			"mine":
				caption(live.mine, "%s comes on" % q["in"].last(), "for %s, as you planned" % q.out.last(), 3.5)
				g.fresh_arc()
			"coach":
				caption(live.mine, "%s comes on" % q["in"].last(), "for %s. Your assistant's change" % q.out.last(), 3.5)
				g.fresh_arc()
			"hurt":
				if talk:
					talk.hurt(q.man)
				if g.c.coach.on and _coach_helps(q.man):
					continue
				_offer(q.man, q.place, "%s is hurt" % q.man.last(), true)
				_stop_for("hurt", "injury")
			"half":
				break_ = true
				pause_t = 0
				card.put_away()
				g.fresh_arc()
				if talk:
					talk.half(live.score)
			"extra":                                                         # half an hour more: again the dressing room
				break_ = true
				pause_t = 0
				card.put_away()
				g.fresh_arc()
				caption(live.mine, "Extra time", "Half an hour more has to decide it", 6)
				if talk:
					talk.extra()
			"pens":
				card.put_away()
				g.fresh_arc()
				fresh()
				caption(live.mine, "Penalties", "Five for each side", 5)
				if talk:
					talk.shootout()
			"pen":
				var in_: bool = q.kind == Contest.GOAL
				caption(q.side, "%s scores" % q.man.last() if in_ else "Saved!" if q.kind == Contest.SAVE else "%s misses" % q.man.last(), "%d – %d on penalties" % [live.spots().x, live.spots().y], 3.4)
				view.stadium.cheer(1.0 if in_ == (q.side == 0) else .5, 0 if in_ == (q.side == 0) else 1)
				noise.hear("goal" if in_ else "ooh", q.side == 0)
				if talk:
					talk.pen(q.man, q.side, q.kind, live.spots())
			"lift":
				var s: Contest.Eleven = live.c.sides[q.side]
				view.stadium.cheer(1.0, q.side)
				noise.hear("goal", q.side == 0 or q.side == live.mine)
				if not feast.has("up"):
					feast.up = true
					caption(q.side, "%s %s" % [s.club.short, "go up!" if feast.rank == 6 else "are the winners!"], "%s lifts the cup: %s" % [feast.chief.last() if feast.chief else "The captain", feast.name], 60)
					paper.rain([Color(clubs[q.side].raw[0]), Color(clubs[q.side].crowd[1]), Color("#f3c84b"), Color("#ffffff")], 14.0, 260)
			"end":
				g.fresh_arc()
				skills.visible = false
				card.put_away()
				fresh()
				var d := live.score.x - live.score.y
				if live.mine == 1:
					d = -d
				var w := live.c.winner()
				view.stadium.cheer(1.0, w)
				if talk and live.pens:
					talk.decided(w, live.spots(), not feast.is_empty())
				elif talk:
					talk.full(live.score, w if live.c.ko and feast.is_empty() else -1)
				star_ = live.c.best()
				if not feast.is_empty() and w >= 0:                                # somebody gets a cup
					var s: Contest.Eleven = live.c.sides[w]
					feast.chief = s.plan.taker(5, s.on.filter(func(q): return q != null))
					live.core.crown(w, maxi(0, s.on.find(feast.chief)))
					view.set_prize(Trophy.new().of(feast.kind, feast.silver, [clubs[w].raw[0], clubs[w].crowd[1]]))
					view.prize.scale = Vector3.ONE * (1.35 if feast.kind == "europe" else 1.0)  # a slim one: the hands reach it
				if live.c.ko:
					caption(live.mine, "You are through" if w == live.mine else "You are out", "%d – %d on penalties" % [live.spots().x, live.spots().y] if live.pens else "%d – %d%s" % [live.score.x, live.score.y, " after extra time" if live.c.how == 1 else ""], 60)
				else:
					caption(live.mine, "You have won" if d > 0 else "A draw" if d == 0 else "You have lost", "%d – %d" % [live.score.x, live.score.y], 60)
	live.news.clear()


## the model counts the energy once a minute; on the bars it goes down a little with every picture
func shown_energy(i: int) -> float:
	if legs_.size() != 11:
		legs_.resize(11)
		legs_.fill(-1)
	var want: float = live.me().energy[i]
	legs_[i] = want if legs_[i] < 0 or absf(legs_[i] - want) > 9 else move_toward(legs_[i], want, .004)
	return legs_[i]


## tired men: the bench asks once for each of them
## a man is hurt and the assistant looks after the changes: he sends the best one for his place
func _coach_helps(p: Footballer) -> bool:
	var j := live.me().on.find(p)
	if j < 0 or live.changes() <= 0:
		return false
	var x := live.c.reserve(live.me(), j)
	if x == null or not live.swap(j, x):
		return false
	caption(live.mine, "%s comes on" % x.last(), "%s is hurt" % p.last(), 4)
	g.fresh_arc()
	return true


func _legs() -> void:
	if g.c.coach.on or card.visible or live.over or break_ or live.pens or live.clock < 46:
		return
	var m := live.me()
	if live.changes() <= 0:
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
	if q == null or live.changes() <= 0:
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


## a scene is kept. Goals always, saves as long as there is room
func _take(name_: String, side: int, what: String, at: int) -> void:
	var c: Dictionary = view.keep_clip()
	if c.is_empty() or c.film.is_empty():
		return
	c.merge({"name": name_, "side": side, "what": what, "minute": at, "score": live.score, "goal": what.begins_with("Goal")})
	clips.append(c)
	if clips.size() > 10:
		for k in clips.size():
			if not clips[k].goal or k == clips.size() - 1:
				clips.remove_at(k)
				break


func watch() -> void:
	if clips.is_empty() or showing >= 0:
		return
	shown_of = clips
	showing = -1
	strip_.visible = true
	strip_.position = Vector2.ZERO
	strip_.size = size
	move_child(strip_, -1)
	strip_.next.at(size.x - 258, size.y - 78, 112, 32)
	flat.visible = false
	view.rest = false
	view.visible = true
	scenes.visible = false
	_next_scene()
	fresh()
	g.fresh_arc()


func _next_scene() -> void:
	showing += 1
	if showing >= shown_of.size():
		_scenes_over()
		return
	view.play_clip(shown_of[showing])
	strip_.queue_redraw()


func _scenes_over() -> void:
	showing = -1
	strip_.visible = false
	view.stop_clip()
	fresh()
	g.fresh_arc()


## the dressing room: the score, the numbers, what he tells them
func show_half() -> void:
	if half_ or not break_:
		return
	half_ = HalfBoard.new().of(self)
	add(half_)
	half_.fresh()
	fresh()
	g.fresh_arc()


func _half_away() -> void:
	if half_:
		half_.queue_free()
		half_ = null


func _gui_input(e: InputEvent) -> void:
	if not (e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT) or live == null or board:
		return
	accept_event()
	if opening:
		live.core.end_show()
		return
	if break_:
		show_half()
		return
	if view.st.get("film", false):
		view.skip_film()
		return
