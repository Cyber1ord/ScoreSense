class_name Music extends Node
## Songs for the pages, one after the other. During a 3D match there is silence. The notes are in tools/music/compose.py
const SONGS := [["first_whistle", "First whistle"], ["floodlights", "Floodlights"], ["transfer_window", "Transfer window"]]
const LOUD := -11.0
static var on := true
static var next := 0                                                         # the game begins with another song than last time
var wanted := false                                                          # may be heard on this page
var p := AudioStreamPlayer.new()
var _much := 0.0
var _rest := .6                                                              # a breath between two songs
signal turned
var air := AudioStreamPlayer.new()                                           # the quiet of an empty ground, under the songs and in the breaks between them


func _ready() -> void:
	p.volume_db = -80
	p.finished.connect(func(): _rest = 1.4)
	add_child(p)
	add_child(air)
	air.volume_db = -80


static func title() -> String:
	return SONGS[posmod(next - 1, SONGS.size())][1]


func skip() -> void:
	p.stop()
	_rest = .1


func _process(dt: float) -> void:
	var play := on and wanted
	if air.stream == null and play:
		var s := MatchSound.file("evening").duplicate() as AudioStreamOggVorbis
		s.loop = true
		air.stream = s
		air.play()
	air.volume_db = move_toward(air.volume_db, -19.0 if play else -80.0, dt * 40)
	air.stream_paused = air.volume_db < -70
	_much = move_toward(_much, 1.0 if play else 0.0, dt * (.9 if play else 1.6))
	p.volume_db = LOUD + linear_to_db(maxf(.0005, _much * _much))
	if _much <= 0:
		if p.playing and not p.stream_paused:
			p.stream_paused = true                                           # it goes on where it stopped
		return
	p.stream_paused = false
	if not p.playing:
		_rest -= dt
		if _rest <= 0:
			p.stream = MatchSound.file(SONGS[next % SONGS.size()][0])
			next = (next + 1) % SONGS.size()
			p.play()
			_rest = 1.4
			turned.emit()


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_PAUSED:
		p.stream_paused = true
		set_process(false)
	elif what == NOTIFICATION_APPLICATION_RESUMED:
		set_process(true)
