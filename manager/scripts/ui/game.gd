class_name Game extends Control
## The shell around all pages: the picture behind, the rail on the left, the strip on top, the big button in the corner, sheets and short messages.
const HEADS := {"youth": "Youth team", "staff": "Coaches", "hall": "Hall of Fame", "squad": "Players", "tactics": "Line-up", "training": "Training", "transfers": "Transfers", "club": "My club", "tables": "League tables", "ladder": "The way up", "cups": "Cups", "bid": "An offer", "folder": "Star scout"}
const OLD := ["tactics", "training", "transfers", "tables", "bid"]  # drawn for a rail of 64 on their left: they stand half of it further to the left
const SAVE := "user://career.sav"

var c: Career
var pages := {}
var now := ""
var back := Ground.new()
var studio := Studio.new()
var shade := Veil.new()
var stage := Control.new()
var strip := Strip.new()
var arc := Arc.new()
var sheets := Control.new()
var toast := Toast.new()
var music := Music.new()
var beep := Beep.new()
var opt := {}
var busy := false
var _still := 0.0                                                            # seconds since the last touch
var days_since_save := 0
var _told_hold := false


class Veil extends Control:
	var v := [.93, .93, .93]
	func _draw() -> void:
		var w := size.x
		for k in 2:
			var a := Color(Look.NIGHT, v[k])
			var b := Color(Look.NIGHT, v[k + 1])
			var x0: float = w * [0.0, .56][k]
			var x1: float = w * [.56, .62][k]
			draw_polygon(PackedVector2Array([Vector2(x0, 0), Vector2(x1, 0), Vector2(x1, size.y), Vector2(x0, size.y)]), PackedColorArray([a, b, b, a]))
		draw_rect(Rect2(w * .62, 0, w, size.y), Color(Look.NIGHT, v[2]))


## the head of every page: back, what page it is, the day, energy packs, money, points, home
class Strip extends Control:
	var g: Game
	var care := []                                                           # packs and points: a press opens the page for energy
	var _down := 0
	func _draw() -> void:
		if g.c == null:
			return
		var w := size.x
		var h := size.y
		var y := h * .5
		var home: bool = g.now == "office"
		Look.fade(self, Rect2(-60, 0, w + 120, h), Look.hue(Color("#325470"), Color("#474d57")), Look.hue(Color("#1c3244"), Color("#2a2f35")))
		draw_line(Vector2(-60, h), Vector2(w + 60, h), Look.hue(Color("#6a92b3"), Color("#7e8692")), 1.5)
		var x := w - 48.0
		var spots := []
		care = []
		var from := x
		for k: Array in [["points", str(g.c.stars), true], ["", Look.money(g.c.club.cash), false], ["pack", str(g.c.packs), true]]:
			var n := 11.0 + (17 if k[0] else 0) + Look.width(k[1], 12.8, Look.semi()) + (28 if k[2] else 11)
			from -= n
			spots.append([Rect2(from, y - 10.5, n, 21), k])
			from -= 8
		var day := Day.brief(g.c.w.day)
		var left := from - Look.width(day, 11, Look.semi()) - 34
		draw_polygon(PackedVector2Array([Vector2(left + 15, 0), Vector2(w + 60, 0), Vector2(w + 60, h - .8), Vector2(left, h - .8)]), PackedColorArray([Look.hue(Color("#151d26"), Color("#222529")), Look.hue(Color("#151d26"), Color("#222529")), Look.hue(Color("#0b1016"), Color("#131417")), Look.hue(Color("#0b1016"), Color("#131417"))]))
		Look.put(self, day, from - 5, y, 11, Look.HAZE, Look.semi(), 2)
		for q: Array in spots:
			var b: Rect2 = q[0]
			Look.box(self, b, Look.hue(Color("#06090c"), Color("#0a0b0d")), 3, Look.hue(Color("#3c5162"), Color("#42464c")), 1.0)
			var at := b.position.x + 8
			if q[1][0]:
				draw_texture_rect(Look.icon(q[1][0]), Rect2(at, y - 7, 14, 14), false, Look.LAMP)
				at += 18
			Look.put(self, q[1][1], at, y, 12.8, Look.CHALK if q[1][0] or g.c.club.cash >= 0 else Look.FLARE, Look.semi())
			if q[1][2]:
				var p := Rect2(b.end.x - 19, b.position.y + 1, 18, 19)
				Look.fade(self, p, Look.GO[0], Look.GO[2], 2)
				Look.put(self, "+", p.get_center().x, y - .5, 15, Color.WHITE, Look.bold(), 1)
				care.append(b)
		if home:
			draw_texture_rect(Look.icon("cog"), Rect2(w - 36, y - 11, 22, 22), false, Look.CHALK)
			Look.shirt(self, g.c.club, Vector2(27, y), 22)
			Look.put(self, g.c.club.name, 46, y, 17, Look.CHALK, Look.head(), 0, left - 50)
		else:
			_metal([Vector2(-60, 0), Vector2(42, 0), Vector2(32, h - .8), Vector2(-60, h - .8)], _down == 1)
			draw_texture_rect(Look.icon("back"), Rect2(9, y - 9, 18, 18), false, Look.INK)
			Look.put(self, g.pages[g.now].head() if g.pages[g.now].head() else HEADS.get(g.now, ""), 54, y, 17, Look.CHALK, Look.head(), 0, left - 58)
			_metal([Vector2(w - 34, 0), Vector2(w + 60, 0), Vector2(w + 60, h - .8), Vector2(w - 43, h - .8)], _down == 2)
			draw_texture_rect(Look.icon("office"), Rect2(w - 28, y - 9.5, 19, 19), false, Look.INK)
	func _metal(p: Array, down: bool) -> void:
		var k := .8 if down else 1.0
		var top := Color("#f4f7fa") * Color(k, k, k)
		var low := Color("#8d99a6") * Color(k, k, k)
		draw_polygon(PackedVector2Array(p), PackedColorArray([top, top, low, low]))
		var m0: Vector2 = p[0].lerp(p[3], .5)
		var m1: Vector2 = p[1].lerp(p[2], .5)
		draw_polygon(PackedVector2Array([m0, m1, p[2], p[3]]), PackedColorArray([Color("#a9b4c0") * Color(k, k, k), Color("#a9b4c0") * Color(k, k, k), Color("#dfe5eb") * Color(k, k, k), Color("#dfe5eb") * Color(k, k, k)]))
		draw_line(p[1], p[2], Color("#10161e"), 1.6)
		draw_line(p[0], p[3], Color("#10161e"), 1.6)
	func _gui_input(e: InputEvent) -> void:
		if not (e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT) or g.c == null:
			return
		accept_event()
		var at := 0
		if g.now == "office":
			at = 3 if e.position.x > size.x - 46 else 4 if e.position.x < 220 else 0
		else:
			at = 1 if e.position.x < 50 else 2 if e.position.x > size.x - 48 else 0
		if care.any(func(r): return r.grow(5).has_point(e.position)):
			at = 5
		if e.pressed:
			_down = at
		elif _down == at and at:
			_down = 0
			Beep.play("back" if at in [1, 2] else "tap")
			match at:
				1: g.step_back()
				2: g.go("office")
				3: g.sheet(SettingsSheet.new())
				4: g.go("club")
				5: g.sheet(CareSheet.new())
		else:
			_down = 0
		queue_redraw()


class Arc extends Control:
	var g: Game
	var words := ["", ""]
	var _down := false
	var _held := 0.0
	var _ran := false                                                        # the days have run on under the finger
	var R := 116.0                                                           # smaller during a match
	func _draw() -> void:
		var o := size
		if g.now != "match":                                                 # on the pages: a broad green button
			var r := Rect2(Vector2.ZERO, size)
			Look.gloss(self, r, Look.GO, _down or g.busy, 6)
			var low: bool = words[1] != ""
			var z := 19.0
			while Look.width(words[0], z, Look.head()) > size.x - 20 and z > 10:
				z -= .5
			Look.put(self, words[0], size.x * .5, size.y * (.36 if low else .5), z, Look.go_ink(), Look.head(), 1)
			if low:
				Look.put(self, words[1], size.x * .5, size.y * .76, 10.6, Look.go_ink(), Look.semi(), 1, size.x - 14)
			return
		draw_circle(o, R + 3, Color(0.933, 0.945, 0.918, .9), true, -1, true)
		draw_circle(o, R, Skinned.main.darkened(.18) if _down or g.busy else Skinned.main, true, -1, true)
		var two: bool = words[1] != ""
		Look.put(self, words[0], o.x - 13, o.y - (34 if two else 24), 19 if Look.width(words[0], 19, Look.head()) < 95 else 16, Skinned.ink, Look.head(), 2)
		if two:
			Look.put(self, words[1], o.x - 13, o.y - 16.5, 11, Color(Skinned.ink, .92), Look.text_font(), 2, 92)
	func _has_point(p: Vector2) -> bool:
		if g.now != "match":
			return Rect2(Vector2(-4, -4), size + Vector2(8, 8)).has_point(p)
		return p.distance_to(size) < R + 3 and p.x <= size.x and p.y <= size.y
	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			accept_event()
			if e.pressed:
				_down = true
				_held = 0
				_ran = false
			elif _down:
				_down = false
				if _has_point(e.position) and not g.busy and not _ran:
					Beep.play("yes" if g.now != "match" else "tap")
					g.pages[g.now].arc_tapped()
			queue_redraw()
	func _process(dt: float) -> void:                                        # held down: day after day, until something needs him
		if not _down or g.busy or g.c == null or g.sheets.get_child_count() > 0 or words[0] != "Next day":
			return
		_held += dt
		if _held > .5:
			_ran = true
			if not g.quiet_day():
				_down = false
				queue_redraw()


class Toast extends Control:
	var words := ""
	var up := false                                                          # above the panels of a match
	var left := 0.0
	func _draw() -> void:
		if left <= 0:
			return
		var a := clampf(left * 3, 0, 1)
		var w := Look.width(words, 12.5, Look.semi()) + 30
		var y := size.y - (112 if up else 58)
		Look.box(self, Rect2(size.x * .5 - w * .5, y, w, 34), Color(Look.CHALK, a), 6)
		Look.put(self, words, size.x * .5, y + 17, 12.5, Color(Look.INK, a), Look.semi(), 1)
	func _process(dt: float) -> void:
		if left > 0:
			left -= dt
			queue_redraw()


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		var k := a.split("=", true, 1)
		opt[k[0]] = k[1] if k.size() > 1 else "1"
	LiveMatch.row = not opt.has("norow")
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	Figure.calm_light()
	Talk.prepare()
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	add_child(studio)
	studio.taken.connect(func():                                             # new pictures are there: whoever waits for them draws again
		if now != "":
			pages[now].propagate_call("queue_redraw")
		sheets.propagate_call("queue_redraw"))
	for x: Control in [back, shade, stage, strip, arc, sheets, toast]:
		add_child(x)
		x.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for x: Control in [back, shade, toast]:
		x.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for x: Control in [strip, arc]:
		x.g = self
		x.mouse_filter = Control.MOUSE_FILTER_STOP
	if OS.has_feature("ios") or opt.has("inset"):                            # its island takes some width on both sides: everything a little finer, so the pages fit
		get_tree().root.content_scale_size = Vector2i(850, 424)
	resized.connect(_place)
	_place()
	if OS.has_feature("ios"):                                                # it says where its island is only after the first pictures
		for t in [.5, 2.0]:
			get_tree().create_timer(t).timeout.connect(_place)
	Engine.max_fps = 60
	add_child(music)
	add_child(beep)
	music.turned.connect(keep_settings)
	get_tree().set_auto_accept_quit(false)
	_broke = Trail.broken()                                                  # last time it closed by itself: the office shows where
	var pulse := Timer.new()
	pulse.wait_time = 6
	pulse.timeout.connect(func():
		if now == "match" and pages[now].live:
			Trail.mark("Match, minute %d" % int(pages[now].live.clock))
		elif now != "":
			Trail.mark("Still on page %s" % now))
	add_child(pulse)
	pulse.start()
	get_tree().quit_on_go_back = false
	read_settings()
	if opt.has("gold"):
		Look.gold = true
	if opt.has("club"):
		var w := World.fresh(int(opt.get("seed", "3")))
		for k in w.clubs:
			if k.short == opt.club or k.name == opt.club:
				begin(w, k.i)
		if opt.has("scout"):                                                 # a picture with a scout on the road
			c.send_scout(0)
		if opt.has("star"):                                                  # for pictures: the folder is there
			c.stars = 5000
			c.send_star()
		for d in int(opt.get("days", "0")):
			if opt.get("page", "") == "season" and not c.gala.is_empty():
				break
			if not c.match_today().is_empty():
				var m := c.kick_off(false)
				m.finish()
				c.full_time(m)
			c.next_day()
		if opt.has("gala"):                                                  # a picture of another end of the season: title, up, down
			c.gala.what = opt.gala
			c.gala.at = {"title": 1, "up": 2, "down": 19}[opt.gala]
			c.gala.to = "Championship"
		if opt.has("light"):                                                 # pictures of any light and weather
			load("res://scripts/ui/match.gd").opt_light = opt.light
		if opt.has("sky"):
			Weather.always = opt.sky
		if opt.has("look"):
			load("res://scripts/ui/match.gd").look_ = int(opt.look)
		go(opt.get("page", "office"), opt.get("arg"))
	elif Keep.there(SAVE) and not opt.has("start"):
		if load_game():
			go("opening")
		else:
			go("start")
	else:
		go("start" if opt.has("start") else "opening")
	if opt.has("skip"):                                                      # for a film: so many seconds of the match have already gone by
		var p := pages[now] as Page
		while p.live == null:
			await get_tree().process_frame
		p.set_process(false)
		for k in int(float(opt.skip) * 30):
			p.live.step(1 / 30.0)
			var st: Dictionary = p.live.core.state()
			if st.film:
				p.live.core.film_over()
			p.live.look(st)
			p.view.st = st
			p._news()
			while p.break_:
				p.arc_tapped()
		p.view.far = 0
		p.view._snap = true
		p.goal.visible = false
		p.said = {}
		p.fresh()
		p.talk._until = 0
		p.talk._wait.clear()
		p.set_process(true)
	if opt.has("gift"):                                                      # for a picture of the prize
		c.gift("Premier League", 10)
		sheet(GiftSheet.new())
	if opt.has("sheet"):                                                     # pictures of what else lies on top
		match opt.sheet:
			"loans", "lend":
				var n := 0
				for p in c.club.men.duplicate():
					if n < 3 and c.loans.stays(c, p) == "" and not c.club.plan.xi.has(p) and p.years(c.w.day) < 26:
						var o := c.loans.wants(c, p)
						if o.is_empty():
							continue
						if opt.sheet == "lend":
							sheet(LendSheet.new().about(p, o))
							break
						c.loans.send(c, p, o[0])
						n += 1
				if opt.sheet == "loans":
					sheet(LoanSheet.new())
			"takers": sheet(TakersSheet.new().about(c.club.plan))
			"care": sheet(CareSheet.new())
			"saved":
				c.saved[0] = c.club.plan.kept("Normal")
				c.club.plan.calls = PackedInt32Array([2, 0, 2, 2, 0])
				c.saved[1] = c.club.plan.kept("Protect the lead")
				sheet(SavedSheet.new().about(pages[now]))
			"bid":
				for p in c.w.men:
					if c.loans.ask(c, p)[0]:
						go("bid", p)
						break
	if opt.has("do"):
		await get_tree().process_frame
		for step: String in opt["do"].split("+"):
			var a := step.get_slice("/", 0)
			var b := step.get_slice("/", 1) if "/" in step else a
			await press(Vector2(float(a.get_slice(",", 0)), float(a.get_slice(",", 1))), Vector2(float(b.get_slice(",", 0)), float(b.get_slice(",", 1))), not step.ends_with("~"))
	if opt.has("at"):                                                        # a picture of the match at this second
		var p := pages[now] as Page
		while p.live == null:
			await get_tree().process_frame
		var until := float(opt["at"])
		p.set_process(false)
		if not opt.has("show"):                                              # no row of men before the kick-off
			for k in 2:
				p.live.step(1 / 30.0)
			p.live.core.end_show()
		p.skills.begin()
		var t := 0.0
		var sign_: String = opt.get("until", "")
		while t < until and not (sign_ and (sign_ == p.live.word or p.said and p.said.title.begins_with(sign_) or sign_ == "card" and p.card.visible or sign_ == "half" and p.break_ or sign_ == "end" and p.live.over or sign_ == "goal" and p.goal.visible or sign_ == "pens" and p.live.shoot.size() >= int(opt.get("many", "0")) and p.live.pens or sign_.begins_with("view") and int(p.view.st.get("view", 0)) == int(sign_.substr(4)))):
			if opt.has("level") and p.live.clock > 88 and (p.live.c.normal == 0 or p.live.clock > 118):   # for a picture of the penalties
				p.live.c.lead = [-p.live.c.sides[0].goals, -p.live.c.sides[1].goals]
			p.live.step(1 / 30.0)
			var st: Dictionary = p.live.core.state()
			if st.film:
				p.view.st = st
				if opt.has("scene") and not p.goals_.is_empty():
					p._take(p.goals_[-1][1], p.goals_[-1][3], "Goal", p.goals_[-1][0])
				p.live.core.film_over()
			p.live.look(st)
			p.view.st = st
			if st.snap:
				p.view._snap = true
			p._news()
			p.skills.tick(1 / 30.0)
			if sign_ == "skill" and p.skills.rows[p.live.mine].size() > 1 and p.skills.rows[p.live.mine][-1].t > .5:
				break
			while p.break_ and not opt.has("half"):
				p.arc_tapped()
			if p.goal.visible and sign_ != "goal":
				p.goal.away(false)
			if int(p.live.clock) != p.minute:
				p.minute = int(p.live.clock)
				p._legs()
			t += 1 / 30.0
		if sign_ == p.live.word:
			print("moment ", snappedf(t, .01), " minute ", p.live.clock)
		for k in int(opt.get("more", "20")):
			p.live.step(1 / 30.0)
			p.view.show_match(1 / 30.0)
			p.live.look(p.view.st)
			p._news()
		if int(p.view.st.get("view", 0)) in [2, 3, 4, 5, 6, 8]:
			p.scene = 1.0
			p._step_aside()
		if opt.has("room"):                                                  # the dressing room
			p.show_half()
			p.half_.came = 2
			p.view.visible = false
		if opt.has("scene"):                                                 # one of the highlights, so many seconds into it
			print("clips ", p.clips.map(func(q): return [q.name, q.minute, q.film.size() * 4 / 1000]))
			p.watch()
			for k in int(float(opt.scene) * 30):
				p.view.show_match(1 / 30.0)
			fresh_arc()
		p.view.far = float(opt.get("far", "0"))
		if opt.has("lens"):                                                  # one of the five cameras
			MatchView.camera = int(opt.lens)
			p.lens_t = 2.0
			p.view._snap = true
		p.view.show_match(.001)
		p.minute = int(p.live.clock)
		p.over.queue_redraw()
		fresh_arc()
	if opt.has("then"):
		for step: String in opt["then"].split("+"):
			await press(Vector2(float(step.get_slice(",", 0)), float(step.get_slice(",", 1))), Vector2(float(step.get_slice(",", 0)), float(step.get_slice(",", 1))))
	if opt.has("out"):
		for i in int(opt.get("wait", "8")):
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(opt.out)
		get_tree().quit()


## for the pictures of the screens: a finger goes down at one place and up at another. "x,y" or "x,y/x2,y2"; a ~ at the end leaves it down
func press(a: Vector2, b: Vector2, let_go := true) -> void:
	var t := get_viewport().get_screen_transform()
	for k in 9:
		var p := a.lerp(b, clampf((k - 1) / 6.0, 0, 1))
		if k == 0 or k == 8:
			if k == 8 and not let_go:
				return
			var e := InputEventMouseButton.new()
			e.button_index = MOUSE_BUTTON_LEFT
			e.pressed = k == 0
			e.position = t * (a if k == 0 else b)
			e.global_position = e.position
			Input.parse_input_event(e)
		elif a != b:
			var e := InputEventMouseMotion.new()
			e.button_mask = MOUSE_BUTTON_MASK_LEFT
			e.position = t * p
			e.global_position = e.position
			e.relative = t.basis_xform((b - a) / 6.0)
			Input.parse_input_event(e)
		await get_tree().process_frame
	for k in 2:
		await get_tree().process_frame


func _place() -> void:
	var l := 0.0
	var r := 0.0
	if OS.has_feature("mobile"):                                             # the camera's hole and round corners
		var s := DisplayServer.get_display_safe_area()
		var w := DisplayServer.window_get_size()
		var k := size.x / maxf(1, w.x)
		var most := 60.0 if OS.has_feature("ios") else 40.0                  # the iPhone's island reaches further in; the pages paint 60 beyond their edge
		l = clampf(s.position.x * k, 0, most)
		r = clampf((w.x - s.end.x) * k, 0, most)
	elif opt.has("inset"):                                                  # to see on this machine how it looks beside an iPhone's island
		l = float(opt.inset)
		r = l
	stage.position = Vector2(l, 0)
	stage.size = Vector2(size.x - l - r, size.y)
	strip.position = Vector2(l, 0)
	strip.size = Vector2(size.x - l - r, 38)
	sheets.position = Vector2(l, 0)
	sheets.size = stage.size
	for p: Control in stage.get_children() + sheets.get_children():
		p.position = Vector2.ZERO
		p.size = stage.size
	for k: String in OLD:
		if pages.has(k):
			pages[k].position.x = -32
	fresh_arc()


func begin(w: World, club: int) -> void:
	c = Career.take(w, club)
	c.present()
	_dress()


func _dress() -> void:
	Skinned.wear(c.club)
	Ground.dress(c.club)
	Studio.world = c.w
	Studio.forget()
	for k: String in pages.keys():                                           # pages of the club before are thrown away
		if k != "start":
			pages[k].queue_free()
			pages.erase(k)
	now = "" if now != "start" else now


func page(name: String) -> Page:
	if not pages.has(name):
		var p: Page = load("res://scripts/ui/%s.gd" % name).new()
		p.g = self
		pages[name] = p
		p.size = stage.size
		p.position.x = -32 if name in OLD else 0
		p.visible = name == now                                              # a page that is only asked something stays behind
		stage.add_child(p)
	return pages[name]


var _broke := ""


func go(name: String, what = null) -> void:
	close_sheets()
	if name == now and what == null:
		pages[now].fresh()
		return
	Trail.mark("Page %s" % name)
	var p := page(name)
	var from := now
	for k: String in pages:
		pages[k].visible = k == name
	now = name
	music.wanted = name != "match"
	var plain := name in ["opening", "start", "before", "after", "match", "season"]
	strip.visible = not plain
	back.visible = name != "match"
	shade.visible = name != "match"
	back.soft = p.soft()
	shade.v = p.veil()
	shade.queue_redraw()
	p.open(what)
	fresh()
	if name == "office" and _broke != "":
		sheet(FaultSheet.new().about(_broke))
		_broke = ""
	if from != "" and from != name and not opt.has("out") and name != "match":  # the new page comes in from the side
		Beep.play("page", -3.0)
		var home := -32.0 if name in OLD else 0.0
		p.modulate.a = 0
		p.position.x = home + (-26.0 if name == "office" else 26.0)
		var t := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		t.tween_property(p, "modulate:a", 1.0, .16)
		t.tween_property(p, "position:x", home, .22)


## everything shows the state of today
func fresh() -> void:
	if now != "":
		pages[now].fresh()
		shade.v = pages[now].veil()
		shade.queue_redraw()
	fresh_arc()
	strip.queue_redraw()


## one page back
func step_back() -> void:
	if now == "bid":
		go("transfers", pages[now].who)
	elif now == "player":
		go("squad")
	else:
		go("office")


func fresh_arc() -> void:
	if now != "":
		arc.words = pages[now].arc()
		arc.visible = arc.words[0] != ""
		arc.R = 88.0 if now == "match" and pages[now].get("board") == null and pages[now].get("live") != null else 116.0
		var b: Rect2 = pages[now].go_box()
		if now == "match":
			arc.position = Vector2(size.x - 120, size.y - 120)
			arc.size = Vector2(120, 120)
		else:
			arc.position = b.position + Vector2(stage.position.x, 0)
			arc.size = b.size
			arc.visible = arc.visible and b.size.x > 0
	arc.queue_redraw()


func say(s: String) -> void:
	toast.up = now == "match"
	toast.words = s
	toast.left = 1.4 + s.length() * .045
	toast.queue_redraw()


# ---------------------------------------------------------------- the day
func other(m: PackedInt32Array) -> Club:
	return c.w.clubs[m[2] if m[1] == c.club.i else m[1]]


func day_button() -> Array:
	if c == null:
		return ["", ""]
	if c.sacked:
		return ["Find a club", "The board has let you go"]
	var m := c.match_today()
	if not m.is_empty():
		return ["To the match", "%s %s" % [other(m).short, "at home" if m[1] == c.club.i else "away"]]
	return ["Next day", Day.brief(c.w.day + 1)]


func day_tapped() -> void:
	if c.sacked:
		go("start", "jobs")
		return
	if not c.match_today().is_empty():
		c.club.plan.repair(c.club.men, c.w.day)
		go("before")
		return
	next_day()


func next_day() -> void:
	if busy:
		return
	busy = true
	arc.queue_redraw()
	await get_tree().process_frame
	await get_tree().process_frame
	Trail.mark("The day after %s begins" % Day.brief(c.w.day))
	c.next_day()
	Trail.mark("It is over, page %s" % now)
	busy = false
	days_since_save += 1
	if days_since_save >= 5:
		save_game()
	if not _told_hold and c.match_today().is_empty() and (c.next_match().is_empty() or c.next_match()[0] - c.w.day > 1):
		_told_hold = true
		say("Hold the button down and the days run on by themselves")
	if c.sacked:
		say("The board has let you go")
	if not c.gala.is_empty():
		go("season")
		return
	fresh()


## one day of several in a row. False = here he has to look himself
func quiet_day() -> bool:
	if not c.match_today().is_empty() or c.sacked:
		return false
	var before := c.desk.duplicate()
	Trail.mark("Days run on, page %s" % now)
	c.next_day()
	days_since_save += 1
	fresh()
	if not c.gala.is_empty():
		go("season")
		return false
	if c.sacked or not c.match_today().is_empty():
		return false
	for m in c.desk:
		if not before.has(m) and m.kind in ["offer", "contract", "ending", "mood", "hurt", "board", "season", "money", "boys", "title", "draw", "job"]:
			say(m.title)
			return false
	return true


func quick_result() -> void:
	var m := c.kick_off(false)
	m.finish()
	c.full_time(m)
	save_game()
	go("after")


# ---------------------------------------------------------------- sheets
func sheet(s: Sheet) -> Sheet:
	Trail.mark("Sheet %s on page %s" % [s.get_script().resource_path.get_file().get_basename(), now])
	s.g = self
	s.size = sheets.size
	sheets.add_child(s)
	s.build()
	return s


func close_sheets() -> void:
	for s in sheets.get_children():
		s.queue_free()


## a finger on the glass: 60 pictures a second. After that 30 are enough, and the battery lasts longer. The match has its own pace
func _input(e: InputEvent) -> void:
	if e is InputEventMouse or e is InputEventScreenTouch or e is InputEventScreenDrag:
		_still = 0.0
		if now != "match" and Engine.max_fps == 30:
			Engine.max_fps = 60


func _process(dt: float) -> void:
	_still += dt
	if now != "match" and Engine.max_fps == 60 and _still > 2.5:
		Engine.max_fps = 30


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST:
		var open_ := sheets.get_children().filter(func(s): return not s.is_queued_for_deletion())
		if not open_.is_empty():
			open_[-1].queue_free()
		elif now == "match":
			pages[now].back()
		elif now != "office" and c != null and now != "start":
			step_back()
		else:
			save_game()
			Trail.ok()
			MatchCore.leave()
			get_tree().quit()
	elif what == NOTIFICATION_APPLICATION_RESUMED:
		if now != "":
			Trail.mark("Back again on page %s" % now)
	elif what in [NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_WM_CLOSE_REQUEST]:
		if now == "match" and pages[now].live and not pages[now].live.over:
			pages[now].paused = true
			fresh_arc()
		Trail.mark("Put aside, saving")
		save_game()
		Trail.ok()
		if what == NOTIFICATION_WM_CLOSE_REQUEST:
			MatchCore.leave()
			get_tree().quit()


# ---------------------------------------------------------------- saving
func keep_settings() -> void:
	if opt.has("club"):
		return
	var f := ConfigFile.new()
	f.set_value("match", "sound", MatchSound.on)
	f.set_value("match", "talk", Talk.on)
	f.set_value("music", "on", Music.on)
	f.set_value("music", "next", Music.next)
	f.set_value("match", "camera", MatchView.camera)
	f.set_value("match", "look", load("res://scripts/ui/match.gd").look_)
	f.set_value("match", "quality", Quality.level)
	f.set_value("match", "saver", Quality.saver)
	f.set_value("match", "story", Quality.story)
	f.set_value("menus", "gold", Look.gold)
	f.set_value("match", "build", _build())
	f.save("user://settings.cfg")


func read_settings() -> void:
	var f := ConfigFile.new()
	if f.load("user://settings.cfg") == OK:
		MatchSound.on = bool(f.get_value("match", "sound", true))
		MatchView.camera = clampi(int(f.get_value("match", "camera", 3)), 0, 4)
		Talk.on = bool(f.get_value("match", "talk", true))
		Look.gold = bool(f.get_value("menus", "gold", false))
		Music.on = bool(f.get_value("music", "on", true))
		Music.next = posmod(int(f.get_value("music", "next", 0)), Music.SONGS.size())
		Quality.saver = bool(f.get_value("match", "saver", false))
		Quality.story = str(f.get_value("match", "story", ""))
		load("res://scripts/ui/match.gd").look_ = clampi(int(f.get_value("match", "look", 0)), 0, 2)
		Quality.level = int(f.get_value("match", "quality", 0)) if f.get_value("match", "build", "") == _build() else Quality.FIRST  # a new version tries the best picture again


func _build() -> String:
	return FileAccess.get_file_as_string("res://data/build.txt").strip_edges() if FileAccess.file_exists("res://data/build.txt") else ""


func save_game() -> void:
	days_since_save = 0
	if c == null or opt.has("club") or now == "match":
		return
	Keep.save(SAVE, c)


func load_game() -> bool:
	var k := Keep.read(SAVE)
	if k == null:
		return false
	c = k
	_dress()
	if c.present() > 0:
		save_game()
	return true


## the list of the commentary is read beside the game: closing waits for it, otherwise the engine falls over its own reader
func _exit_tree() -> void:
	Talk.ready_()
