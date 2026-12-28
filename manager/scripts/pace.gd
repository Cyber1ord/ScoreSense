class_name Pace
## The time from one picture to the next, as the screen shows it. The engine measures when it wakes up, and that wobbles by some
## thousandths of a second; the screen itself beats evenly. Whoever moves things by the wobbling time sees them stumble.
var beat := 60.0                                                             # pictures a second of the screen
var _owed := 0.0


func _init() -> void:
	var r := DisplayServer.screen_get_refresh_rate()
	beat = r if is_finite(r) and r > 29 and r < 241 else 60.0


func even(dt: float) -> float:
	if dt > .12:                                                             # something else held it up
		_owed = 0
		return dt
	var all := dt + _owed
	var n := maxf(1, roundf(all * beat))
	_owed = clampf((all - n / beat) * .97, -.6 / beat, .6 / beat)            # what is left over is forgotten slowly: never a whole picture at once
	return n / beat
