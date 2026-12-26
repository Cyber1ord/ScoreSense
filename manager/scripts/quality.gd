class_name Quality
## How finely the 3D match is drawn. 0 is the best; a slow phone goes down by itself while the match runs.
## The first one is for quick phones: 60 pictures a second, a little less sharp. All others keep an even 30.
const LEVELS := [
	{"fps": 60, "msaa": Viewport.MSAA_2X, "shadow": 1024, "scale": .75, "thin": false},
	{"fps": 30, "msaa": Viewport.MSAA_2X, "shadow": 1536, "scale": 1.0, "thin": false},
	{"fps": 30, "msaa": Viewport.MSAA_2X, "shadow": 1024, "scale": .80, "thin": false},
	{"fps": 30, "msaa": Viewport.MSAA_2X, "shadow": 1024, "scale": .72, "thin": false},
	{"fps": 30, "msaa": Viewport.MSAA_DISABLED, "shadow": 1024, "scale": .72, "thin": true},
	{"fps": 30, "msaa": Viewport.MSAA_DISABLED, "shadow": 768, "scale": .60, "thin": true}]
static var level := 0
static var _slow := 0
static var _seen := 0
static var _sum := 0.0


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


## called for every picture of the match. True = it has just gone down a step
static func watch(dt: float, view: MatchView) -> bool:
	if dt > .5:                                                              # he was in another app
		return false
	_seen += 1
	var quick: bool = LEVELS[level].fps == 60
	_sum += dt
	if dt > (.0235 if quick else .043):                                      # this one came late
		_slow += 1
	if _seen < (180 if quick else 120):
		return false
	# late ones make it stumble; and if all are a little late together, it is slow without a single one standing out
	var bad := _slow > (45 if quick else 10) or _sum / _seen > (.0195 if quick else .0352)
	var mid := _sum / _seen
	_slow = 0
	_seen = 0
	_sum = 0.0
	if bad and level < LEVELS.size() - 1:
		apply(view, 2 if quick and mid > .0215 else level + 1)               # full sharpness costs nearly twice as much: no use trying it
		Engine.max_fps = pace()
		return true
	return false


static func pace() -> int:
	return LEVELS[level].fps
