class_name Quality
## How finely the 3D match is drawn. 0 is the best; a slow phone goes down by itself while the match runs.
const LEVELS := [
	{"msaa": Viewport.MSAA_2X, "shadow": 1536, "scale": 1.0, "thin": false},
	{"msaa": Viewport.MSAA_2X, "shadow": 1536, "scale": .84, "thin": false},
	{"msaa": Viewport.MSAA_2X, "shadow": 1024, "scale": .72, "thin": false},
	{"msaa": Viewport.MSAA_DISABLED, "shadow": 1024, "scale": .72, "thin": true},
	{"msaa": Viewport.MSAA_DISABLED, "shadow": 768, "scale": .60, "thin": true}]
static var level := 0
static var fps := 60                                                         # pictures a second: 60 as long as the phone keeps up, otherwise 30
static var _slow := 0
static var _seen := 0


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


## the menus have no 3D of their own in the big picture
static func rest(v: Viewport) -> void:
	v.msaa_3d = Viewport.MSAA_DISABLED
	v.scaling_3d_scale = 1.0


## called for every picture of the match. True = it has just gone down a step
static func watch(dt: float, view: MatchView) -> bool:
	if dt > .5:                                                              # he was in another app
		return false
	_seen += 1
	if dt > (.043 if fps == 30 else .0235):                                  # this one came late
		_slow += 1
	if _seen < (150 if fps == 30 else 240):
		return false
	var bad := _slow > (13 if fps == 30 else 60)
	_slow = 0
	_seen = 0
	if bad and fps == 60:                                                    # rather an even 30 than an uneven 45
		fps = 30
		Engine.max_fps = 30
		return true
	if bad and level < LEVELS.size() - 1:
		apply(view, level + 1)
		return true
	return false
