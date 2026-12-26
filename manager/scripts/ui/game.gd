class_name Game extends Control
## The shell around all pages: the picture behind, the rail on the left, the strip on top, the big button in the corner, sheets and short messages.
const RAIL := ["office", "squad", "tactics", "training", "transfers", "club", "tables"]
const SAVE := "user://career.sav"

var c: Career
var pages := {}
var now := ""
var back := Ground.new()
var studio := Studio.new()
var shade := Veil.new()
var stage := Control.new()
var rail := RailBar.new()
var strip := Strip.new()
var arc := Arc.new()
var sheets := Control.new()
var toast := Toast.new()
var music := Music.new()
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


class RailBar extends Control:
	var g: Game
	func _draw() -> void:
		draw_rect(Rect2(-60, 0, size.x + 60, size.y), Color(.031, .059, .11, .82))
		draw_line(Vector2(size.x, 0), Vector2(size.x, size.y), Look.LINE, 1.5)
		var h := (size.y - 8) / 7.0
		for i in 7:
			var on: bool = RAIL[i] == g.now or g.now == "bid" and RAIL[i] == "transfers"
			var y := 4 + h * i
			var ink := Color.WHITE if on else Look.HAZE
			if on:
				Look.box(self, Rect2(-4, y + 7, 8, h - 14), Skinned.main, 3)
			draw_texture_rect(Look.icon(RAIL[i]), Rect2(size.x * .5 - 10.5, y + h * .5 - 18, 21, 21), false, ink)
			Look.put(self, {"office": "Home", "tactics": "Line-up"}.get(RAIL[i], RAIL[i].capitalize()), size.x * .5, y + h * .5 + 11, 10.5, ink, Look.semi() if on else Look.slim(), 1)
			if RAIL[i] == "office" and g.c and g.c.desk.any(func(m): return not m.seen):
				draw_circle(Vector2(size.x * .5 + 12, y + h * .5 - 16), 3.2, Look.LAMP, true, -1, true)
	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			accept_event()
			g.go(RAIL[clampi(int((e.position.y - 4) / ((size.y - 8) / 7.0)), 0, 6)])


class Strip extends Control:
	var g: Game
	var care := Rect2()                                                      # points and packs: a press opens the page for energy
	func _draw() -> void:
		if g.c == null:
			return
		var y := size.y * .5
		if g.now == "office":
			draw_rect(Rect2(0, 0, size.x + 60, size.y), Color(.047, .086, .153, .66))
		draw_line(Vector2(0, size.y), Vector2(size.x, size.y), Look.LINE, 1.5)
		draw_texture_rect(Look.icon("kit"), Rect2(14, y - 11, 22, 22), false, Color(g.c.club.home_kit[0]))
		draw_texture_rect(Look.icon("kit_edge"), Rect2(14, y - 11, 22, 22), false, Color.WHITE)
		Look.put(self, g.c.club.short if g.c.club.name.length() > 18 else g.c.club.name, 44, y, 18, Look.CHALK, Look.head())
		var x := size.x - 16
		Look.bar(self, Rect2(x - 54, y - 3, 54, 6), g.c.trust / 100.0, Look.FIT if g.c.trust >= 45 else Look.LAMP if g.c.trust >= 25 else Look.FLARE)
		x -= 60
		x -= Look.put(self, "Board", x, y, 11.5, Look.HAZE, null, 2) + 22
		var end := x
		x -= Look.put(self, str(g.c.packs), x, y, 14, Look.CHALK, Look.semi(), 2) + 4
		draw_texture_rect(Look.icon("pack"), Rect2(x - 15, y - 7.5, 15, 15), false, Look.LAMP)
		x -= 15 + 12
		x -= Look.put(self, "points", x, y, 11.5, Look.HAZE, null, 2) + 5
		x -= Look.put(self, str(g.c.stars), x, y, 14, Look.CHALK, Look.semi(), 2) + 5
		draw_texture_rect(Look.icon("points"), Rect2(x - 15, y - 8, 15, 15), false, Look.LAMP)
		x -= 15
		care = Rect2(x - 8, 3, end - x + 16, size.y - 6)
		Look.ring(self, care, Color(Look.CHALK, .22), 6, 1.2)
		x -= 22
		x -= Look.put(self, "to spend", x, y, 11.5, Look.HAZE, null, 2) + 6
		x -= Look.put(self, Look.money(g.c.club.cash), x, y, 14, Look.CHALK if g.c.club.cash >= 0 else Look.FLARE, Look.semi(), 2) + 22
		Look.put(self, Day.long(g.c.w.day), x, y, 12.5, Look.CHALK, null, 2)
	func _gui_input(e: InputEvent) -> void:
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			if e.position.x < 220:
				accept_event()
				g.go("club")
			elif care.grow(6).has_point(e.position):
				accept_event()
				g.sheet(CareSheet.new())


class Arc extends Control:
	var g: Game
	var words := ["", ""]
	var _down := false
	var _held := 0.0
	var _ran := false                                                        # the days have run on under the finger
	var R := 116.0                                                           # smaller during a match
	func _draw() -> void:
		var o := size
		draw_circle(o, R + 3, Color(0.933, 0.945, 0.918, .9), true, -1, true)
		draw_circle(o, R, Skinned.main.darkened(.18) if _down or g.busy else Skinned.main, true, -1, true)
		var two: bool = words[1] != ""
		Look.put(self, words[0], o.x - 13, o.y - (34 if two else 24), 19 if Look.width(words[0], 19, Look.head()) < 95 else 16, Skinned.ink, Look.head(), 2)
		if two:
			Look.put(self, words[1], o.x - 13, o.y - 16.5, 11, Color(Skinned.ink, .92), Look.text_font(), 2, 92)
	func _has_point(p: Vector2) -> bool:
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
	for x: Control in [back, shade, stage, rail, strip, arc, sheets, toast]:
		add_child(x)
		x.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for x: Control in [back, shade, toast]:
		x.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for x: Control in [rail, strip, arc]:
		x.g = self
		x.mouse_filter = Control.MOUSE_FILTER_STOP
	resized.connect(_place)
	_place()
	Engine.max_fps = 60
	add_child(music)
	music.turned.connect(keep_settings)
	get_tree().set_auto_accept_quit(false)
	get_tree().quit_on_go_back = false
	read_settings()
	if opt.has("club"):
		var w := World.fresh(int(opt.get("seed", "3")))
		for k in w.clubs:
			if k.short == opt.club or k.name == opt.club:
				begin(w, k.i)
		if opt.has("scout"):                                                 # a picture with a scout on the road
			c.send_scout(0)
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
		if opt.has("look"):
			load("res://scripts/ui/match.gd").look_ = int(opt.look)
		go(opt.get("page", "office"), opt.get("arg"))
	elif Keep.there(SAVE) and not opt.has("start"):
		if load_game():
			go("office")
		else:
			go("start")
	else:
		go("start")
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
		var t := 0.0
		var sign_: String = opt.get("until", "")
		while t < until and not (sign_ and (p.said and p.said.title.begins_with(sign_) or sign_ == "card" and p.card.visible or sign_ == "half" and p.break_ or sign_ == "end" and p.live.over or sign_ == "goal" and p.goal.visible or sign_.begins_with("view") and int(p.view.st.get("view", 0)) == int(sign_.substr(4)))):
			p.live.step(1 / 30.0)
			var st: Dictionary = p.live.core.state()
			if st.film:
				p.live.core.film_over()
			p.live.look(st)
			p.view.st = st
			if st.snap:
				p.view._snap = true
			p._news()
			while p.break_ and not opt.has("half"):
				p.arc_tapped()
			if p.goal.visible and sign_ != "goal":
				p.goal.away(false)
			if int(p.live.clock) != p.minute:
				p.minute = int(p.live.clock)
				p._legs()
			t += 1 / 30.0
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
		p.view.far = float(opt.get("far", "0"))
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
		l = clampf(s.position.x * k, 0, 40)
		r = clampf((w.x - s.end.x) * k, 0, 40)
	stage.position = Vector2(l, 0)
	stage.size = Vector2(size.x - l - r, size.y)
	rail.position = Vector2(l, 0)
	rail.size = Vector2(64, size.y)
	strip.position = Vector2(l + 64, 0)
	strip.size = Vector2(size.x - l - r - 64, 38)
	arc.position = Vector2(size.x - 120, size.y - 120)
	arc.size = Vector2(120, 120)
	sheets.position = Vector2(l, 0)
	sheets.size = stage.size
	for p: Control in stage.get_children() + sheets.get_children():
		p.position = Vector2.ZERO
		p.size = stage.size


func begin(w: World, club: int) -> void:
	c = Career.take(w, club)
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
		stage.add_child(p)
	return pages[name]


func go(name: String, what = null) -> void:
	close_sheets()
	if name == now and what == null:
		pages[now].fresh()
		return
	var p := page(name)
	for k: String in pages:
		pages[k].visible = k == name
	now = name
	music.wanted = name != "match"
	var plain := name in ["start", "before", "after", "match", "season"]
	rail.visible = not plain
	strip.visible = not plain
	back.visible = name != "match"
	shade.visible = name != "match"
	back.soft = p.soft()
	shade.v = p.veil()
	shade.queue_redraw()
	p.open(what)
	fresh()


## everything shows the state of today
func fresh() -> void:
	if now != "":
		pages[now].fresh()
		shade.v = pages[now].veil()
		shade.queue_redraw()
	fresh_arc()
	rail.queue_redraw()
	strip.queue_redraw()


func fresh_arc() -> void:
	if now != "":
		arc.words = pages[now].arc()
		arc.visible = arc.words[0] != ""
		arc.R = 88.0 if now == "match" and pages[now].get("board") == null and pages[now].get("live") != null else 116.0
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
		return ["New club", "The board has let you go"]
	var m := c.match_today()
	if not m.is_empty():
		return ["To the match", "%s %s" % [other(m).short, "at home" if m[1] == c.club.i else "away"]]
	return ["Next day", Day.brief(c.w.day + 1)]


func day_tapped() -> void:
	if c.sacked:
		go("start")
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
	c.next_day()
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
	c.next_day()
	days_since_save += 1
	fresh()
	if not c.gala.is_empty():
		go("season")
		return false
	if c.sacked or not c.match_today().is_empty():
		return false
	for m in c.desk:
		if not before.has(m) and m.kind in ["offer", "contract", "ending", "mood", "hurt", "board", "season", "money", "boys", "title"]:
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
		elif now == "bid":
			go("transfers", pages[now].who)
		elif now != "office" and c != null and now != "start":
			go("office")
		else:
			save_game()
			get_tree().quit()
	elif what in [NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_WM_CLOSE_REQUEST]:
		if now == "match" and pages[now].live and not pages[now].live.over:
			pages[now].paused = true
			fresh_arc()
		save_game()
		if what == NOTIFICATION_WM_CLOSE_REQUEST:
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
	f.set_value("match", "look", load("res://scripts/ui/match.gd").look_)
	f.set_value("match", "quality", Quality.level)
	f.set_value("match", "build", _build())
	f.save("user://settings.cfg")


func read_settings() -> void:
	var f := ConfigFile.new()
	if f.load("user://settings.cfg") == OK:
		MatchSound.on = bool(f.get_value("match", "sound", true))
		Talk.on = bool(f.get_value("match", "talk", true))
		Music.on = bool(f.get_value("music", "on", true))
		Music.next = posmod(int(f.get_value("music", "next", 0)), Music.SONGS.size())
		load("res://scripts/ui/match.gd").look_ = clampi(int(f.get_value("match", "look", 0)), 0, 2)
		Quality.level = int(f.get_value("match", "quality", 0)) if f.get_value("match", "build", "") == _build() else 0  # a new version tries the best picture again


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
	return true
