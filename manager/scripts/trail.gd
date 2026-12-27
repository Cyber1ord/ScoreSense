class_name Trail
## Where the game is just now, written down at once. If the phone closes the game or it breaks, the next start knows what was on the screen.
const FILE := "user://trail.txt"
static var _last: PackedStringArray = []
static var off := false


## read at the start: "" when all was well, else where it broke off
static func broken() -> String:
	off = DisplayServer.get_name() == "headless" and not OS.get_cmdline_user_args().has("trail")
	if off or not FileAccess.file_exists(FILE):
		return ""
	var l := FileAccess.get_file_as_string(FILE).strip_edges().split("\n", false)
	return "" if l.is_empty() or l[-1].begins_with("ok") else l[-1]


static func mark(where: String) -> void:
	if off:
		return
	var free_ := int(OS.get_memory_info().get("available", 0) / 1e6)
	_last.append("%s, pictures %d MB, rest %d MB, phone has %d MB free" % [where, Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1e6, OS.get_static_memory_usage() / 1e6, free_])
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
