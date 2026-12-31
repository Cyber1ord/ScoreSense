class_name Phone
## What the phone says about itself: how full the battery is and how hot it runs. Only Android tells, and only from version 10 on; everywhere else the answer is -1.
## The first question of every version is asked with a note beside it: should the phone not survive it, it is never asked again.
const NOTE := "user://phone_asked.txt"
static var _may := -1                                                        # -1 not looked at yet, 0 never, 1 yes
static var _power: Object = null
static var _cell: Object = null
static var _next := 0
static var _heat := -1
static var _full := -1


static func _ready_(build: String) -> bool:
	if _may >= 0:
		return _may == 1
	_may = 0
	if not OS.has_feature("android") or not Engine.has_singleton("AndroidRuntime"):
		return false
	var said := FileAccess.get_file_as_string(NOTE) if FileAccess.file_exists(NOTE) else ""
	if said == "asking " + build:                                            # last time the game ended in the middle of the question
		return false
	_note("asking " + build)
	var run := Engine.get_singleton("AndroidRuntime")
	var app = run.getApplicationContext() if run else null
	if app:
		_power = app.getSystemService("power")
		_cell = app.getSystemService("batterymanager")
	_ask()
	_note("fine " + build)
	_may = 1 if _heat >= 0 or _full >= 0 else 0
	return _may == 1


static func _note(s: String) -> void:
	var f := FileAccess.open(NOTE, FileAccess.WRITE)
	if f:
		f.store_string(s)
		f.close()


static func _ask() -> void:
	var h = _power.getCurrentThermalStatus() if _power else null
	var b = _cell.getIntProperty(4) if _cell else null
	_heat = int(h) if h is int and h >= 0 and h <= 6 else -1
	_full = int(b) if b is int and b >= 0 and b <= 100 else -1
	_next = Time.get_ticks_msec() + 15000


static func look(build: String) -> void:
	if _ready_(build) and Time.get_ticks_msec() > _next:
		_ask()


## 0 cool, 1 warm, 2 it slows down a little, 3 and more: it slows down much. -1 = it does not say
static func heat() -> int:
	return _heat


## per cent. -1 = it does not say
static func battery() -> int:
	return _full
