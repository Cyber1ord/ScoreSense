class_name Quality
## How finely the 3D match is drawn. 0 is the best; a slow phone goes down by itself while the match runs, and up again when it has been quick for a while.
## Sixty pictures a second matter more than sharpness: only when nothing else helps it is an even 30.
const LEVELS := [
	{"fps": 60, "msaa": Viewport.MSAA_2X, "shadow": 1024, "scale": .75, "thin": false},
	{"fps": 60, "msaa": Viewport.MSAA_2X, "shadow": 768, "scale": .66, "thin": true},
	{"fps": 60, "msaa": Viewport.MSAA_2X, "shadow": 768, "scale": .56, "thin": true},
	{"fps": 60, "msaa": Viewport.MSAA_DISABLED, "shadow": 768, "scale": .52, "thin": true},
	{"fps": 30, "msaa": Viewport.MSAA_2X, "shadow": 1024, "scale": .75, "thin": false}]
const FIRST := 1                                                             # a phone that is not known yet starts here
static var level := FIRST
static var _slow := 0
static var _seen := 0
static var _sum := 0.0
static var _again := false                                                   # the stretch before was slow already
static var _good := 0.0                                                      # so many seconds without a stumble
static var _wait := 40.0                                                     # so long it must run well before it tries something finer
static var _tried := false                                                   # it has just gone up
static var story := ""                                                       # for the speed test: what happened in the last match


static func apply(view: MatchView, k := -1) -> void:
	if k >= 0:
		level = clampi(k, 0, LEVELS.size() - 1)
	var l: Dictionary = LEVELS[level]
	var v := view.get_viewport()
	v.msaa_3d = l.msaa
	v.scaling_3d_scale = l.scale
	view.shade.size = Vector2i(l.shadow, l.shadow)
	view.stadium.thin(l.thin)
	_slow = 0
	_seen = 0
	_sum = 0.0


## the menus have no 3D of their own in the big picture
static func rest(v: Viewport) -> void:
	v.msaa_3d = Viewport.MSAA_DISABLED
	v.scaling_3d_scale = 1.0


## called for every picture of open play. at = the minute of the match. True = it has just changed a step
static func watch(dt: float, view: MatchView, at := 0) -> bool:
	if dt > .25:                                                             # he was in another app, or something was loaded
		return false
	_seen += 1
	var quick: bool = LEVELS[level].fps == 60
	_sum += dt
	if dt > (.0235 if quick else .055):                                      # this one came late
		_slow += 1
	if _seen < (180 if quick else 120):
		return false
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
	if bad and level < LEVELS.size() - 1:
		if _tried:                                                           # that was too much for it: next time it waits longer
			_wait = minf(_wait * 2, 400)
		_step(level + 1, view, at, mid)
		return true
	if not bad and level > 0 and _good > (_wait if level < 4 else minf(_wait, 25)):
		_step(level - 1, view, at, mid)
		_tried = true
		return true
	if _good > 20:
		_tried = false
	return false


static func _step(k: int, view: MatchView, at: int, mid: float) -> void:
	story += "%d' %s to %d%% at %d (%.1f). " % [at, "down" if k > level else "up", roundi(100 * float(LEVELS[k].scale)), LEVELS[k].fps, mid * 1000]
	if story.length() > 150:
		story = story.right(150)
	_again = false
	_good = 0
	_tried = false
	apply(view, k)
	Engine.max_fps = pace()


## a new match tries a better step than the last one ended with: a phone that was warm then may be cool now
static func better() -> void:
	level = clampi(level - 1, 0, 2) if level > 2 else level
	story = ""
	_wait = 40
	_good = 0
	_tried = false
	_again = false


## 0 = as the screen beats. A limit of 60 on a screen of 60 gets in its way, and now and then a picture is lost
static func pace() -> int:
	if LEVELS[level].fps == 30:
		return 30
	var r := DisplayServer.screen_get_refresh_rate()
	return 60 if is_finite(r) and r > 62 else 0
