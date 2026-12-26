class_name Beep extends Node
## The small sounds of the pages: a tap, a page that opens, yes and no, a man picked up and put down.
static var one: Beep
static var _last := {}
var pool: Array[AudioStreamPlayer] = []
var _next := 0


func _ready() -> void:
	one = self
	for k in 5:
		var p := AudioStreamPlayer.new()
		add_child(p)
		pool.append(p)


static func play(name_: String, db := 0.0, pitch := 1.0) -> void:
	if one == null or not MatchSound.on or DisplayServer.get_name() == "headless":
		return
	var now := Time.get_ticks_msec()
	if now - int(_last.get(name_, -999)) < 45:                               # one tap, one sound
		return
	_last[name_] = now
	var p := one.pool[one._next]
	one._next = (one._next + 1) % one.pool.size()
	p.stream = MatchSound.file("ui_" + name_)
	p.volume_db = -13.0 + db
	p.pitch_scale = pitch
	p.play()
