class_name Trail
## Where the game is just now, written down at once. If the phone closes the game or it breaks, the next start knows what was on the screen,
## and if it broke, core/src/fault.h has written down which part of it.
const FILE := "user://trail.txt"
const FAULT := "user://fault.txt"
static var _last: PackedStringArray = []
static var _since := 0
static var off := false


## read at the start: "" when all was well, else what is known about it, a line for each thing
static func broken() -> String:
	off = DisplayServer.get_name() == "headless" and not OS.get_cmdline_user_args().has("trail")
	if off:
		return ""
	var l := FileAccess.get_file_as_string(FILE).strip_edges().split("\n", false) if FileAccess.file_exists(FILE) else PackedStringArray()
	var how := FileAccess.get_file_as_string(FAULT).strip_edges() if FileAccess.file_exists(FAULT) else ""
	if how:
		DirAccess.remove_absolute(ProjectSettings.globalize_path(FAULT))
	MatchCore.watch(ProjectSettings.globalize_path(FAULT))
	if l.is_empty() or l[-1].begins_with("ok") and how == "":
		return ""
	return "\n".join(l.slice(-3)) + "\n" + (how if how else "No fault was caught: the phone closed it")


static func mark(where: String) -> void:
	if off:
		return
	var m := MatchCore.memory()
	var t := Time.get_ticks_msec()
	_last.append("%s, after %.1f s, pictures %d MB, app %d MB, phone has %d MB free" % [where, (t - _since) / 1000.0, Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1e6, m[0], m[1]])
	_since = t
	_write()


## it was closed, or put aside: whatever comes now is no fault
static func ok() -> void:
	if not off:
		_last.append("ok")
		_write()


static func _write() -> void:
	if _last.size() > 12:
		_last = _last.slice(-12)
	var f := FileAccess.open(FILE, FileAccess.WRITE)
	if f:
		f.store_string("\n".join(_last))
		f.close()
