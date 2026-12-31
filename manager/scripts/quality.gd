class_name Quality
## How finely the 3D match is drawn. 0 is the best; a slow phone goes down by itself while the match runs, and up again when it has been quick for a while.
## Sixty pictures a second matter more than sharpness: only when nothing else helps it is an even 30.
const LEVELS := [
	{"fps": 60, "msaa": Viewport.MSAA_2X, "shadow": 1024, "scale": .75, "thin": false},
	{"fps": 60, "msaa": Viewport.MSAA_2X, "shadow": 768, "scale": .66, "thin": true},
	{"fps": 60, "msaa": Viewport.MSAA_2X, "shadow": 768, "scale": .56, "thin": true},
	{"fps": 60, "msaa": Viewport.MSAA_DISABLED, "shadow": 768, "scale": .52, "thin": true},
	{"fps": 30, "msaa": Viewport.MSAA_2X, "shadow": 1024, "scale": .75, "thin": false}]
const COOL := 2                                                              # from this heat on it draws less before the phone slows down by itself
static var saver := false                                                    # 30 pictures a second: his choice in the settings
static var _began := -1                                                      # the battery at the kick-off
static var _hot := 0                                                         # the hottest it has been
static var _cooled := 0                                                      # when it last went down because of the heat
const FIRST := 1                                                             # a phone that is not known yet starts here
static var level := FIRST
static var _slow := 0
static var _seen := 0
static var _sum := 0.0
static var _again := false                                                   # the stretch before was slow already
static var _good := 0.0                                                      # so many seconds without a stumble
static var _wait := 40.0                                                     # so long it must run well before it tries something finer
static var _tried := false                                                   # it has just gone up
static var _before := 0.0                                                    # how long a picture took before the last step down
static var _vain := false                                                    # going down does not help this phone
static var _parts := [0, 0.0, 0.0, 0.0]                                      # pictures counted, and what they cost: the match, the drawing, the graphics chip
static var _times := []                                                      # [minute, a picture, match, drawing, chip], every three seconds
static var story := ""                                                       # for the speed test: what happened in the last match


static func apply(view: MatchView, k := -1) -> void:
	if k >= 0:
		level = clampi(k, 0, LEVELS.size() - 1)
	var l: Dictionary = LEVELS[level]
	view.stage.port.msaa_3d = l.msaa if not plain else Viewport.MSAA_DISABLED
	view.stage.fit(l.scale)
	view.shade.size = Vector2i(l.shadow, l.shadow)
	view.stadium.thin(l.thin)
	_slow = 0
	_seen = 0
	_sum = 0.0


## the menus have no 3D of their own in the big picture
static func rest(v: Viewport) -> void:
	v.msaa_3d = Viewport.MSAA_DISABLED
	v.scaling_3d_scale = 1.0                                                 # never anything else: see stage.gd


## called for every picture of open play. at = the minute of the match. True = it has just changed a step
static func watch(dt: float, view: MatchView, at := 0) -> bool:
	if dt > .25:                                                             # he was in another app, or something was loaded
		return false
	_seen += 1
	var quick: bool = LEVELS[level].fps == 60 and not saver
	_sum += dt
	if dt > (.0235 if quick else .055):                                      # this one came late
		_slow += 1
	if _seen < (180 if quick else 120):
		return false
	_guard(view, int(MatchCore.memory()[0]), at)
	Phone.look(FileAccess.get_file_as_string("res://data/build.txt") if FileAccess.file_exists("res://data/build.txt") else "")
	if _began < 0:
		_began = Phone.battery()
	_hot = maxi(_hot, Phone.heat())
	if _parts[0] > 0:
		_times.append([at, _sum / _seen * 1000, _parts[1] / _parts[0], _parts[2] / _parts[0], _parts[3] / _parts[0]])
		_parts = [0, 0.0, 0.0, 0.0]
	if cools(Phone.heat(), Time.get_ticks_msec()):                           # before it stumbles: a cooler phone stays quick
		_slow = 0
		_seen = 0
		_sum = 0.0
		story += "%d' warm. " % at
		_step(level + 1, view, at, .0167)
		return true
	# late ones make it stumble; and if all are a little late together, it is slow without a single one standing out
	var mid := _sum / _seen
	var bad := _slow > (27 if quick else 20) or mid > (.0195 if quick else .041)
	_good = 0.0 if bad else _good + _sum
	_slow = 0
	_seen = 0
	_sum = 0.0
	if bad and not _again:                                                   # one stumble, while something loads or a message comes in, is no reason yet
		_again = true
		return false
	_again = bad
	if bad and _before > 0 and mid > _before * .93 and level < 3:            # fewer dots have not helped: they are not the reason, so he may have them back
		_vain = true
		_before = 0
		_step(maxi(0, level - 1), view, at, mid)
		return true
	if bad and _vain:
		return false
	if bad and level < LEVELS.size() - 1:
		_before = mid
		if _tried:                                                           # that was too much for it: next time it waits longer
			_wait = minf(_wait * 2, 400)
		_step(level + 1, view, at, mid)
		return true
	if not bad and level > 0 and Phone.heat() < COOL and _good > (_wait if level < 4 else minf(_wait, 25)):
		_step(level - 1, view, at, mid)
		_tried = true
		return true
	if _good > 20:
		_tried = false
	return false


static func _step(k: int, view: MatchView, at: int, mid: float) -> void:
	if k < level:
		_before = 0
	story += "%d' %s to %d%% at %d (%.1f). " % [at, "down" if k > level else "up", roundi(100 * float(LEVELS[k].scale)), LEVELS[k].fps, mid * 1000]
	if story.length() > 150:
		story = story.right(150)
	_again = false
	_good = 0
	_tried = false
	apply(view, k)
	Engine.max_fps = pace()


## should it draw less because the phone is hot? One step in two minutes, and never down to 30 for that alone unless it is really hot
static func cools(heat: int, now: int) -> bool:
	if heat < COOL or level >= (3 if heat > COOL else 2) or _cooled and now - _cooled < 120000:
		return false
	_cooled = now
	return true


## a new match tries a better step than the last one ended with: a phone that was warm then may be cool now
static func better() -> void:
	_vain = false
	_began = -1
	_hot = 0
	_cooled = 0
	_before = 0
	_times = []
	_parts = [0, 0.0, 0.0, 0.0]
	level = clampi(level - 1, 0, 2) if level > 2 else level
	story = ""
	_wait = 40
	_good = 0
	_tried = false
	_again = false


## 0 = as the screen beats. A limit of 60 on a screen of 60 gets in its way, and now and then a picture is lost
static func pace() -> int:
	if LEVELS[level].fps == 30 or saver:
		return 30
	var r := DisplayServer.screen_get_refresh_rate()
	return 60 if is_finite(r) and r > 62 else 64                             # a phone that would draw more pictures than it can show only gets hot


## while a match runs: do not wait for the beat of the screen. A picture that is a little late would else wait a whole beat more, and with it everything behind it.
## Android shows only whole pictures anyway
static func unbound(on: bool, view: MatchView = null) -> void:
	if OS.has_feature("android"):
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED if on else DisplayServer.VSYNC_ENABLED)
	_ports = [(Engine.get_main_loop() as SceneTree).root.get_viewport_rid()]
	if view:
		_ports.append(view.stage.port.get_viewport_rid())
	for v in _ports:
		RenderingServer.viewport_set_measure_render_time(v, on)
	if on:
		_held = MatchCore.memory()[0]
	elif _times.size():
		story = "%s%+d MB. %s%s" % [summary(), int(MatchCore.memory()[0]) - _held, felt(), story]
		_ports = []


## what the last picture has cost: ms = the match itself
static func spent(ms: float) -> void:
	_parts[0] += 1
	_parts[1] += ms
	_parts[2] += RenderingServer.get_frame_setup_time_cpu()
	for v in _ports:
		_parts[2] += RenderingServer.viewport_get_measured_render_time_cpu(v)
		_parts[3] += RenderingServer.viewport_get_measured_render_time_gpu(v)


static var _ports: Array[RID] = []
static var _held := 0                                                        # what the app held in memory at the kick-off: it may not grow much


static var plain := false                                                    # smooth edges are off until the game is opened again: they ate memory
const MUCH := 700                                                            # MB more than at the kick-off: no match needs that


## a net under it all: should the app still grow and grow, the smooth edges go, which is what ate the memory in 0.51
static func _guard(view: MatchView, mb: int, at: int) -> void:
	if plain or _held <= 0 or mb - _held < MUCH:
		return
	plain = true
	view.stage.port.msaa_3d = Viewport.MSAA_DISABLED
	story += "%d' smooth edges off: %+d MB. " % [at, mb - _held]


## how much battery it took and how hot it was, if the phone tells
static func felt() -> String:
	var out := ""
	if _began >= 0 and Phone.battery() >= 0:
		out += "Battery %d to %d%%. " % [_began, Phone.battery()]
	if Phone.heat() >= 0:
		out += "Heat %d. " % _hot
	return out


## the match in four parts: how long a picture took, and of that the match, the drawing and the graphics chip
static func summary() -> String:
	var out := ""
	for k in 4:
		var some := _times.filter(func(q): return q[0] >= k * 23 and q[0] < (k + 1) * 23 or k == 3 and q[0] >= 92)
		if some.is_empty():
			continue
		var x := [0.0, 0.0, 0.0, 0.0]
		for q: Array in some:
			for i in 4:
				x[i] += q[1 + i] / some.size()
		out += "%d' %.0f (%.0f %.0f %.0f)  " % [k * 23, x[0], x[1], x[2], x[3]]
	return out
