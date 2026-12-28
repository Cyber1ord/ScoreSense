class_name MatchSound extends Node
## What a match sounds like: the crowd that never stops, and everything that happens on top of it.
static var on := true
var crowd := AudioStreamPlayer.new()
var drops: AudioStreamPlayer                                                 # rain on the roof
var pool: Array[AudioStreamPlayer] = []
var glad := 0.0                                                              # how loud the crowd is above its usual murmur, 0 to 1
var _next := 0
var _claps := 25.0
var _song := 14.0                                                             # until the fans sing again
var soft: Array[AudioStreamPlayer] = []                                      # a song far away and the drums: they come and go below everything else
var _all := 0.0                                                              # everything fades in at the start and out at the end
var _want := 1.0
static var _files := {}


static func file(name_: String) -> AudioStream:
	if not _files.has(name_):
		_files[name_] = load("res://sound/%s.ogg" % name_)
	return _files[name_]


## the crowd without its rumble: a phone cannot play it, and it covers the voices
static func _bus() -> StringName:
	if AudioServer.get_bus_index(&"Crowd") < 0:
		var k := AudioServer.bus_count
		AudioServer.add_bus(k)
		AudioServer.set_bus_name(k, &"Crowd")
		var f := AudioEffectHighPassFilter.new()
		f.cutoff_hz = 240
		f.db = AudioEffectFilter.FILTER_12DB
		AudioServer.add_bus_effect(k, f)
	return &"Crowd"


func _ready() -> void:
	crowd.bus = MatchSound._bus()
	var s := MatchSound.file("crowd").duplicate() as AudioStreamOggVorbis
	s.loop = true
	crowd.stream = s
	crowd.volume_db = -80
	add_child(crowd)
	crowd.play(randf() * 15)
	for k in 8:
		var p := AudioStreamPlayer.new()
		add_child(p)
		pool.append(p)


## the home fans sing or drum for a while, softly, and stop again
func sing(db := -21.0) -> void:
	if soft.is_empty():
		for n: String in ["chant", "drums"]:
			var p := AudioStreamPlayer.new()
			p.stream = MatchSound.file(n)
			add_child(p)
			soft.append(p)
	var k := randi() % 3                                                     # the song, the drums, or both
	for j in 2:
		if k == j or k == 2:
			soft[j].volume_db = (db if j == 0 else db - 2) + linear_to_db(maxf(.02, _all))
			soft[j].pitch_scale = randf_range(.985, 1.015)
			soft[j].play()


func rain() -> void:
	var s := MatchSound.file("rain").duplicate() as AudioStreamOggVorbis
	s.loop = true
	drops = AudioStreamPlayer.new()
	drops.stream = s
	drops.volume_db = -80
	add_child(drops)
	drops.play()


func play(name_: String, db := 0.0, pitch := 1.0, after := 0.0) -> void:
	if not on:
		return
	if after > 0:
		get_tree().create_timer(after).timeout.connect(play.bind(name_, db, pitch))
		return
	var p := pool[_next]
	_next = (_next + 1) % pool.size()
	p.stream = MatchSound.file(name_)
	p.volume_db = db + linear_to_db(maxf(.02, _all))
	p.pitch_scale = pitch
	p.play()


## a word from the match. home = does it please the home crowd?
func hear(what: String, home := true) -> void:
	match what:
		"kick": play("kick", -15 + randf_range(-3, 2), randf_range(.9, 1.15))
		"shot": play("shot", -7, randf_range(.92, 1.08))
		"whistle": play("whistle", -11, 1.32)
		"net": play("net", -13, randf_range(.92, 1.08))
		"post":
			play("post", -5, randf_range(.97, 1.03))
			play("ooh", -4 if home else -10, 1.0, .12)
			glad = maxf(glad, .7)
		"end":
			play("whistle", -10, 1.32)
			play("whistle", -10, 1.32, .55)
			play("whistle_long", -10, 1.32, 1.1)
		"ooh":
			play("ooh", -5 if home else -13, randf_range(.95, 1.05))
			glad = maxf(glad, .6)
		"goal":
			if home:
				play("goal", 2.5, 1.0, .06)
				play("ooh", -8, 1.12, .0)
				glad = 1.0
			else:
				play("goal", -15, 1.03, .15)
				play("boo", -9, 1.0, .5)
				glad = .1


func hush(yes: bool) -> void:
	_want = .22 if yes else 1.0


## tension: how close the ball is to a goal, 0 to 1
func breathe(dt: float, tension: float, home_ball: bool, voice := 0.0) -> void:
	_all = move_toward(_all, _want, dt * .8)
	glad = maxf(0, glad - dt * (.07 if glad > .5 else .11))
	var x := maxf(glad, tension * (.55 if home_ball else .3))
	crowd.volume_db = lerpf(crowd.volume_db if crowd.volume_db > -60 else -40.0, -15.5 + 12 * x - 3.5 * voice + linear_to_db(maxf(.001, _all)) if on else -80.0, 1 - exp(-dt * 2.2))
	crowd.pitch_scale = 1.0 + .05 * x
	if drops:
		drops.volume_db = -21 + linear_to_db(maxf(.001, _all)) - 2.0 * voice if on else -80.0
	_song -= dt
	if _song < 0:
		_song = randf_range(22, 48)
		if on and _want > .9:
			sing(-24.0 + (4.0 if home_ball else 0.0))
	_claps -= dt
	if _claps < 0:
		_claps = randf_range(35, 90)
		if home_ball and glad < .3:
			play("claps", -13, randf_range(.96, 1.05))
			play("claps", -14, crowd.pitch_scale, 3.7)
