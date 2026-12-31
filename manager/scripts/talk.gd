class_name Talk extends Node
## The two people at the microphone. One follows the ball, the other explains when there is time.
## Every line is made of recorded pieces: "Played through for" + a name. What they say when stands in data/voice.json.
static var on := true
static var book := {}                                                        # what has been recorded, read once
static var _reading := -1
const NEVER := -999.0

var live: LiveMatch
var home: Club
var away: Club
var night := false
var today := 0
var scored := {}                                                             # his goals in this match
var a := AudioStreamPlayer.new()
var b := AudioStreamPlayer.new()
var said := []                                                               # [when, line], for the tests
var words := ""                                                              # the line that is being spoken
var loud := 0.0                                                              # 1 while somebody speaks: the crowd gives way a little
var now := 0.0
var _dice := RandomNumberGenerator.new()
var _until := 0.0                                                            # so long somebody speaks
var _rank := 0
var _wait: Array[Dictionary] = []                                            # what is to be said next
var _used := {}                                                              # line: when it was said last
var _name: Footballer                                                        # whose name was called last
var _name_at := NEVER
var _b_at := NEVER                                                           # when the second voice spoke last
var _quiet := 0.0                                                            # so long nobody has said anything
var _minute := -1
var _runs := [0.0, 0.0]                                                      # attacks of each side in the last while
var _marks := {}
var _out: Tween
static var _heard := {}                                                      # line: the match in which it was last said. Kept, so that no match sounds like the one before
static var _game := -1
var _passes := [0, 0]                                                        # one after the other, without the other side having the ball
var _with := -1
var _w := 0.0                                                                # where the ball was across the pitch
var _won_at := NEVER
var _won_u := 0.0
var _air := NEVER                                                           # when somebody last hit it out of the air
var _from := Vector2i.ZERO                                                   # how far each side has been behind
var _since := {}                                                             # a kind of remark: when it came last


## reads the list in the background, so that no page has to wait for it
static func prepare() -> void:
	if book.is_empty() and _reading < 0 and FileAccess.file_exists("res://data/voice.json"):
		_reading = WorkerThreadPool.add_task(func(): book = JSON.parse_string(FileAccess.get_file_as_string("res://data/voice.json")))


static func ready_() -> bool:
	if _reading >= 0:
		WorkerThreadPool.wait_for_task_completion(_reading)
		_reading = -1
	return not book.is_empty()


static func of(l: LiveMatch, h: Club, g: Club, evening: bool) -> Talk:
	var t := Talk.new()
	t.live = l
	t.home = h
	t.away = g
	t.night = evening
	return t


func _ready() -> void:
	prepare()
	_dice.randomize()
	if _game < 0:
		var f := ConfigFile.new()
		if f.load("user://talk.cfg") == OK:
			_heard = f.get_value("talk", "heard", {})
			_game = int(f.get_value("talk", "game", 0))
		_game = maxi(0, _game)
	_game += 1
	for p: AudioStreamPlayer in [a, b]:
		add_child(p)
	ready_()


func _exit_tree() -> void:
	_finish(true)
	for j in _old:
		WorkerThreadPool.wait_for_task_completion(j.task)
	_old.clear()
	for k in _heard.keys():
		if _game - _heard[k] > 6:
			_heard.erase(k)
	var f := ConfigFile.new()
	f.set_value("talk", "heard", _heard)
	f.set_value("talk", "game", _game)
	f.save("user://talk.cfg")


# ---------------------------------------------------------------- words
func _club(side: int) -> Club:
	return home if side == 0 else away


## the pieces for one line, or nothing if something in it has not been recorded
func _pieces(e: Array, s: Dictionary) -> Array:
	var out := []
	var parts: Array = e[2]
	var mood := int(e[0])
	var text: String = e[3]
	for i in parts.size():
		var p: Variant = parts[i]
		if p is float or p is int:
			if p < 0:
				return []
			out.append([int(p), 1.0, 1.0])
			continue
		match p:
			"n", "m":
				var man: Footballer = s.get(p)
				if man == null:
					return []
				var last := man.last()
				if mood >= 2 and book.loud.has(last):
					out.append([int(book.loud[last]), 1.0, 1.0])
				elif book.names.has(last):
					out.append([int(book.names[last]), [1.0, 1.05, 1.13, 1.17][mood], [1.0, 1.05, 1.2, 1.4][mood]])
				else:
					return []
				text = text.replace("@" + p, last)
			"c", "o":
				var club: Club = s.get(p)
				if club == null or club.i >= book.clubs.size() or int(book.clubs[club.i][0]) < 0:   # a club nobody has recorded: rather another line
					return []
				out.append([int(book.clubs[club.i][1 if i == parts.size() - 1 else 0]), [1.0, 1.0, 1.09, 1.14][mood], [1.0, 1.0, 1.15, 1.3][mood]])
				text = text.replace("@" + p, club.short)
			"sa", "sb", "sc", "se", "k":
				var key := "%s|%s" % [p, s.get("k") if p == "k" else s.get("s", "")]
				if not book.scores.has(key):
					return []
				out.append([int(book.scores[key]), 1.0, 1.0])
				text = text.replace("@" + p, "[%s]" % key.get_slice("|", 1) if p != "k" else "That's his number %s of the season" % s.get("k"))
	return [out, text, e[1], mood]


## one of the lines for this moment: not the one he said a minute ago
func _pick(when: String, s: Dictionary) -> Array:
	if not book.get("book", {}).has(when):
		return []
	var all: Array = book.book[when]
	var some := []
	for i in all.size():
		if s.has("voice") and all[i][1] != s.voice:
			continue
		var key := "%s|%s" % [when, all[i][3]]
		var ago: int = _game - _heard.get(key, -9)                           # said in one of the last matches: rather another one
		some.append([now - float(_used.get(key, NEVER)) + _dice.randf() * 60 - (0 if ago > 4 else 90 * (5 - ago)), i, key])
	some.sort_custom(func(x, y): return x[0] > y[0])
	for x in some:
		var p := _pieces(all[x[1]], s)
		if not p.is_empty():
			_used[x[2]] = now
			_heard[x[2]] = _game
			return p
	return []


## rank: 0 a remark, 1 a name, 2 a chance, 3 the whistle, 4 a shot, 5 how it ends, 9 a goal. A higher one cuts a lower one off.
## late: after so many seconds it is not worth saying any more. after: a pause before it
func say(when: String, rank: int, s := {}, late := .5, after := 0.0) -> bool:
	if not on or book.is_empty():
		return false
	var free := now >= _until and _wait.is_empty()
	if free and after <= 0:
		return _speak(when, rank, s)
	if rank > _rank and rank > 1 and after <= 0:
		_wait = _wait.filter(func(w): return w.rank >= rank)
		if _wait.is_empty():
			_cut()
			return _speak(when, rank, s)
	_wait.append({"when": when, "rank": rank, "s": s, "late": maxf(now, _until) + after + late, "from": maxf(now, _until) + after})
	return true


## one after the other, with a breath between them
func chain(list: Array, rank: int, s := {}) -> void:
	var first := true
	for x in list:
		say(x[0], rank, s, 9.0, 0.0 if first else x[1])
		first = false


func _speak(when: String, rank: int, s: Dictionary) -> bool:
	var p := _pick(when, s)
	if p.is_empty():
		return false
	var parts := []
	var n: int = p[0].size()
	var long := 0.0                                                          # seconds, known before the sound is there
	for i in n:
		var q: Array = p[0][i]
		var gap := 0.0 if i == 0 else -.004 if p[3] >= 2 else _dice.randf_range(.0, .035)
		parts.append([q[0], gap, q[1] * _dice.randf_range(.985, 1.015), q[2]])
		long = maxf(long, maxf(0.0, long + gap) + float(book.len[int(q[0])]) / 24000.0 / float(parts[-1][2]))
	_finish(true)
	var job := {"parts": parts, "data": PackedByteArray(), "b": p[2] == "b"}
	var at: Array = book.at
	var early := int(book.early)
	job.task = WorkerThreadPool.add_task(func():                             # opening the pieces takes longer than one picture may take: beside the match, not in it
		var file := FileAccess.open("res://data/voice.bin", FileAccess.READ)
		var mouth := Speaker.new()                                           # each line has its own: two can be on their way when one breaks the other off
		mouth.set_early(early)
		for q: Array in parts:
			var k := int(q[0])
			file.seek(int(at[k]))
			q[0] = file.get_buffer(int(at[k + 1]) - int(at[k]))
		job.data = mouth.say(parts))
	_job = job
	_rank = rank
	_until = now + long
	_quiet = 0
	if p[2] == "b":
		_b_at = now
	words = p[1]
	said.append([now, p[1], p[2], long])
	return true


var _job := {}
var _old := []


## the sound is ready: he speaks. drop: something else is more important now
func _finish(drop := false) -> void:
	while not _old.is_empty() and WorkerThreadPool.is_task_completed(_old[0].task):
		WorkerThreadPool.wait_for_task_completion(_old.pop_front().task)
	if _job.is_empty():
		return
	if drop:
		_old.append(_job)
		_job = {}
		return
	if not WorkerThreadPool.is_task_completed(_job.task):
		return
	WorkerThreadPool.wait_for_task_completion(_job.task)
	var job := _job
	_job = {}
	if not is_inside_tree():
		return
	var wave := AudioStreamWAV.new()
	wave.format = AudioStreamWAV.FORMAT_16_BITS
	wave.mix_rate = 24000
	wave.data = job.data
	var who := b if job.b else a
	who.stream = wave
	who.volume_db = -80.0 if not MatchSound.on else .5 if job.b else 1.5     # without sound the words can still be read in the 2D view
	who.play()


## somebody breaks off in the middle of the word
func _cut() -> void:
	_until = now
	_finish(true)
	for p: AudioStreamPlayer in [a, b]:
		if p.playing:
			var old := p.stream
			var t := create_tween()
			t.tween_property(p, "volume_db", -40.0, .05)
			t.tween_callback(func(): if p.stream == old: p.stop())
	# the new line comes from the other end of the pair, so that the old one can fade
	if a.playing:
		var x := a
		a = AudioStreamPlayer.new()
		add_child(a)
		get_tree().create_timer(.2).timeout.connect(x.queue_free)


func busy() -> bool:
	return now < _until or not _wait.is_empty()


func hush(yes: bool) -> void:
	a.stream_paused = yes
	b.stream_paused = yes


## time goes by. quiet: nothing happens that needs words, the ball is far from both goals
func tick(dt: float, quiet: bool) -> void:
	now += dt
	_finish()
	loud = move_toward(loud, 1.0 if now < _until else 0.0, dt * (6 if now < _until else 1.6))
	for k in 2:
		_runs[k] = maxf(0, _runs[k] - dt / 25)
	if now < _until:
		return
	words = ""
	_quiet += dt
	while not _wait.is_empty():
		var w := _wait[0]
		if now > w.late:
			_wait.pop_front()
			continue
		if now < w.from:
			return
		_wait.pop_front()
		if _speak(w.when, w.rank, w.s):
			return
	if quiet and live and not live.over:
		_remark()


# ---------------------------------------------------------------- what happens on the pitch
## a word from the core: what happened, who did it, to whom
func hear(q: Dictionary, st: Dictionary) -> void:
	var p: Footballer = q.a
	var m: Footballer = q.b
	var side: int = q.side
	var s := {"n": p, "m": m, "c": _club(side) if side >= 0 else null, "o": _club(1 - side) if side >= 0 else null}
	var ball: Vector3 = st.get("ball", Vector3.ZERO)
	var to: float = st.get("attack", 1) * (1 if side == 0 else -1)
	var u := ball.x * to + 52.5                                              # metres from their own goal
	var w := ball.z * to                                                     # and to their right
	if q.what in ["to", "cut", "won", "loose", "tackle", "slide"] and side >= 0:
		if side != _with:
			_with = side
			_passes[side] = 0
			_won_at = now
			_won_u = u
			if u > 66 and q.what != "to" and _new("high_win", 40):           # won near their goal
				say("high_win", 2, s, .3)
				if _dice.randf() < .6 and _new("high_win_b", 150):
					say("high_win_b", 1, s, 3.0, .4)
		elif q.what == "to":
			_passes[side] += 1
	match q.what:
		"kickoff":
			if q.x < .5:
				say("kickoff", 3, s, 3.0)
			elif q.x > 44 and q.x < 46:
				say("second", 3, s, 2.0)
			else:
				say("again", 1, s, 1.0)
		"to":
			_has(p, u, w, int(q.x), s)
		"pass":
			if q.x == 2 and _dice.randf() < .5:
				say("ball", 2, {"n": m}, .1)
			elif u < 60 and _quiet > 1.3 and _dice.randf() < .3:
				say("nice" if _dice.randf() < .6 else "patient", 1, s)
		"cut":
			if u < 82:
				say("cut", 1, s, .3)
		"won", "loose":
			_call(p, s)
		"tackle":
			say("won", 1, s, .4)
		"slide":
			say("slide", 2, s, .4)
		"past":
			if q.x == 1 and _new("skill", 14):                               # a step-over or a sharp cut
				say("skill", 3, s, .25)
				if _dice.randf() < .5:
					say("skill_b", 1, s, 3.0, .3)
			else:
				say("past", 2, s, .2)
		"chest":
			if _dice.randf() < .4 and _new("chest", 40):
				say("chest", 1, s, .2)
		"once":
			if _dice.randf() < .25 and _new("once", 25):
				say("once", 1, s, .15)
		"overhead", "volley":
			_runs[side] += 1.5
			_air = now
			say(q.what, 6, s, .02)
		"gathers":
			if _dice.randf() < .5:
				say("keeper", 1, s, .4)
		"clear":
			say("clear", 1, s, .3)
		"head":
			say("head", 1, s, .3)
		"punt":
			if _dice.randf() < .5:
				say("punt", 1, s, .4)
		"cross":
			_runs[side] += 1
			say("cross", 3, s, .1)
		"shoots":
			_runs[side] += 1.5
			say("far" if q.x > 23 else "shoots", 4, s, .05)
		"header":
			_runs[side] += 1.5
			say("header", 4, s, .05)
		"save":
			var how := int(q.x) % 10
			say("over_save" if how == 2 else "great" if q.x >= 10 and _dice.randf() < .7 else "save" if how == 1 or q.x >= 10 else "held", 5, {"n": p, "m": m, "c": s.c}, .3)
			if now - _air < 4:
				say("air_miss_b", 2, s, 3.0, .35)
			elif _dice.randf() < .5:
				say("saved_b", 1, s, 2.5, .35)
		"miss":
			say(["wide", "over", "post"][int(q.x)], 5, s, .3)
			if int(q.x) == 2:
				say("post_b", 1, s, 2.5, .3)
			elif now - _air < 4:
				say("air_miss_b", 2, s, 3.0, .35)
			elif int(q.x) == 1 and _dice.randf() < .4:
				say("high_b", 1, s, 3.0, .4)
			elif _dice.randf() < .5:
				say("missed_b", 1, s, 3.0, .4)
		"block":
			say("block", 4, s, .2)
		"offside":
			say("offside", 3, s, 1.0)
			if _dice.randf() < .4:
				say("offside_b", 1, s, 2.0, .3)
		"foul":
			if q.x != 1:
				say("foul", 3, s, 1.0)
				if p and live.c.sides[side].yellow.has(p) and _new("booked_b", 60):
					say("booked_b", 1, s, 2.0, .3)
				elif _dice.randf() < .35:
					say("foul_b", 1, s, 2.0, .3)
		"corner":
			say("corner", 3, s, 1.0)
		"cornerman":
			if _dice.randf() < .6:
				say("corner_man", 1, s, 2.0, .2)
			elif _dice.randf() < .4:
				say("corner_b", 1, s, 2.0, .2)
		"throw":
			if _dice.randf() < .55:
				say("throw", 1, s, .8)
		"goalkick":
			if _dice.randf() < .5:
				say("goalkick", 1, s, 1.2, .2)
		"spot":
			say("spot", 3, s, 2.5, .5)
		"free":
			say("free" if q.x < 25 else "free_far", 2, s, 2.0, .3)
		"runup":
			if q.x == 1:
				say("runup", 3, s, .6)


## his name, now and then with where he is and what he does
func _has(p: Footballer, u: float, w: float, open: int, s: Dictionary) -> void:
	if p == null:
		return
	var far := absf(w - _w)
	_w = w
	var n: int = _passes[_with] if _with >= 0 else 0
	if open == 2:                                                            # only the keeper is left
		say("through", 3, s, .15)
	elif now - _won_at < 7 and _won_u < 48 and u > 62 and _new("break", 35):
		say("break", 2, s, .2)
		if _dice.randf() < .5:
			say("break_b", 1, s, 5.0, 1.2)
	elif far > 30 and n > 0 and u > 38 and _new("switch", 18):
		say("switch", 1, s, .3)
		if _dice.randf() < .3 and _new("switch_b", 150):
			say("switch_b", 0, s, 2.0, .4)
	elif n in [8, 9, 14, 15] and _new("build", 30):
		say("build", 1, s, .4)
		if _dice.randf() < .6:
			say("build_b", 0, s, 2.5, .4)
	elif u > 58 and u < 80 and absf(w) < 15 and p.pos in [5, 6, 7, 8, 9] and _dice.randf() < .5 and _new("between", 20):
		say("between", 1, s, .2)
		if _dice.randf() < .3 and _new("between_b", 150):
			say("between_b", 0, s, 2.0, .4)
	elif open == 1 and u > 60 and _dice.randf() < .6:
		say("space", 2, s, .15)
	elif u > 89 and absf(w) < 19:
		say("box", 2, s, .15)
	elif u > 74 and absf(w) < 20 and _dice.randf() < .5:
		say("edge", 1, s, .2)
	elif p.pos == 0:
		if _dice.randf() < .5:
			say("keeper", 1, s, .3)
	elif absf(w) > 19 and u > 48 and _dice.randf() < .2:
		say("right" if w > 0 else "left", 1, s, .2)
	elif u > 55 and _dice.randf() < .07:
		say("space", 1, s, .2)
	else:
		_call(p, s)


## not twice within so many seconds
func _new(what: String, pause: float) -> bool:
	if now - _since.get(what, NEVER) < pause:
		return false
	_since[what] = now
	return true


func _call(p: Footballer, s: Dictionary) -> void:
	if p == null or _name == p and now - _name_at < 4 and _dice.randf() < .6:
		return
	if now < _until + .06 or not _wait.is_empty():
		return                                                               # no room: names are never said late
	if say("has" if _dice.randf() < .38 else "name", 1, s, .1):
		_name = p
		_name_at = now


# ---------------------------------------------------------------- what the page knows
func hello(place: int, other: int, many: int, cup := "") -> void:
	var list := [["hello_night" if night else "hello_day" if _dice.randf() < .5 else "hello", 0], ["teams", .25]]
	if cup:
		list.append([cup, .3])
		if cup == "cup" and _dice.randf() < .6:
			list.append(["cup_b", .4])
	elif place > 0 and place <= 4 and other <= 4 and other > 0:
		list.append(["top", .3])
	elif many > 0 and place > many - 5 and other > many - 5:
		list.append(["low", .3])
	elif place > 0 and absi(place - other) == 1:
		list.append(["close", .3])
	chain(list, 2, {"c": home, "o": away})
	# then the other one: how they play, how they have been playing, or whom to watch. Two of the three, never the same way round
	var k := _dice.randi_range(0, 1)
	var c := _club(k)
	var more := [["shape" + String(c.plan.shape).replace("-", ""), {"c": c}]]
	var o := _club(1 - k)
	if o.last.count("W") >= 3 or o.last.count("L") >= 3:
		more.append(["run_good" if o.last.count("W") >= 3 else "run_bad", {"c": o}])
	var best: Footballer = null
	for p in c.plan.xi:
		if p and p.pos >= 5 and (best == null or p.rating + p.form * 2 > best.rating + best.form * 2):
			best = p
	if best:
		more.append(["watch", {"n": best}])
	more.append(["ready", {}])
	more.shuffle()
	for x: Array in more.slice(0, 2):
		say(x[0], 1, x[1], 12.0, .35)


## how: 0 in play, 1 a penalty, 2 a free kick. far: from how far out. nod: with the head
func goal(q: Dictionary, score: Vector2i, count: int, far: float, nod: bool) -> void:
	var side: int = q.side
	var s := {"n": q.man, "m": q.help, "c": _club(side), "o": _club(1 - side), "k": str(count)}
	var mine: int = score[side]
	var theirs: int = score[1 - side]
	var in_match := int(scored.get(q.man, 0)) + 1
	scored[q.man] = in_match
	_wait.clear()
	var first := "goal_spot" if q.how == 1 else "goal_free" if q.how == 2 else "goal_head" if nod else "goal_far" if far > 21 else "goal"
	var list := [["goal" if _dice.randf() < .5 else first, 0], ["scorer", .12]]
	if first != "goal" and list[0][0] == "goal":
		list.append([first, .2])
	list.append(["level" if mine == theirs else "lead" if mine == theirs + 1 else "back" if mine < theirs else "more", .45])
	if q.minute >= 85 and absi(mine - theirs) <= 1:
		list.append(["late", .2])
	chain(list, 9, s)
	var b_ := "spot_b" if q.how == 1 else "free_b" if q.how == 2 else "head_b" if nod else "far_b" if far > 21 else "pass_b" if q.help and _dice.randf() < .4 else "goal_b"
	if now - _air < 5:
		b_ = "air_goal_b"
	chain([[b_, .5]], 2, s)
	# and then what this goal means: the same goal is something else at one-nil and at three-nil
	var lead := mine - theirs
	_from[side] = maxi(_from[side], theirs - mine + 1)
	_from[1 - side] = maxi(_from[1 - side], lead)
	var means := "first_b" if mine == 1 and theirs == 0 else "equal_b" if lead == 0 else "two_up_b" if lead == 2 else "three_up_b" if lead >= 3 else "pulled_b" if lead < 0 else ""
	if means:
		say(means, 2, s, 12.0, .6)
	if in_match in [2, 3, 4]:
		say(["two", "three", "four"][in_match - 2], 2, s, 9.0, .4)
	elif count > 1 and count <= 40:
		say("count", 2, s, 9.0, .4)
	_score(score, .5)


func _score(score: Vector2i, after := 0.0, late := 9.0) -> void:
	var h := maxi(score.x, score.y)
	var l := mini(score.x, score.y)
	if h > 9:
		return
	var s := {"s": "%d-%d" % [h, l], "c": _club(0 if score.x > score.y else 1)}
	say("score" if h == l else "score_to", 1, s, late, after)


func penalty(side: int) -> void:
	chain([["penalty", 0], ["penalty_to", .3], ["penalty_b", .5]], 6, {"c": _club(side)})


func missed(saved: bool) -> void:
	_wait.clear()
	say("pen_saved" if saved else "pen_missed", 8, {}, 1.0)


func extra() -> void:
	_wait.clear()
	chain([["extra", 0], ["extra_b", .4]], 8)


func shootout() -> void:
	_wait.clear()
	chain([["shootout", 0], ["shootout_b", .4]], 8)


## one of the shoot-out. score: with this one
func pen(p: Footballer, side: int, kind: int, score: Vector2i) -> void:
	_wait.clear()
	say({Contest.GOAL: "so_in", Contest.SAVE: "so_saved"}.get(kind, "so_wide"), 8, {"n": p, "c": _club(side)}, 1.0)


func decided(side: int, score: Vector2i, final := false) -> void:
	_wait.clear()
	chain([["so_won", 0], ["cup_through", .5], ["final", .5]] if not final else [["so_won", 0], ["final", .5]], 9, {"c": _club(side)})


func booked(p: Footballer, side: int, red: bool) -> void:
	var s := {"n": p, "c": _club(side), "o": _club(1 - side)}
	if red:
		chain([["red", 0], ["red_name", .2], ["ten", .5], ["red_b", .4]], 7, s)
	else:
		chain([["yellow", 0], ["yellow_b", .3]] if _dice.randf() < .6 else [["yellow", 0]], 3, s)


func change(p: Footballer, off: Footballer, side: int) -> void:
	var s := {"n": p, "m": off, "c": _club(side)}
	chain([["change", 0], ["on", .15], ["change_b", .3]] if _dice.randf() < .5 else [["on", 0]], 2, s)


func hurt(p: Footballer) -> void:
	chain([["hurt", 0], ["hurt_b", .4]], 3, {"n": p})


func half(score: Vector2i) -> void:
	_wait.clear()
	say("half", 7, {}, 2.0)
	if score == Vector2i.ZERO:
		say("noscore", 2, {}, 9.0, .3)
	else:
		_score(score, .3)
	var d := absi(score.x - score.y)
	say("half_big_b" if d >= 2 else "half_narrow_b" if d == 1 else "half_level_b", 1, {}, 12.0, .6)
	say("half_b", 1, {}, 16.0, .5)


## goes_on: the side that is in the next round now; -1 in a league, in a first leg and in a final
func full(score: Vector2i, goes_on := -1) -> void:
	_wait.clear()
	var d := score.x - score.y
	var s := {"c": _club(0 if d > 0 else 1), "s": "%d-%d" % [maxi(score.x, score.y), mini(score.x, score.y)]}
	var list := [["full", 0]]
	list.append(["draw" if d == 0 else "bigwin" if absi(d) >= 3 else "win", .3])
	list.append(["final", .4])
	list.append(["draw_b" if d == 0 else "full_big_b" if absi(d) >= 3 else "full_turn_b" if _from[0 if d > 0 else 1] > 0 else "full_narrow_b" if absi(d) == 1 and _dice.randf() < .7 else "end_b", .6])
	if goes_on >= 0:                                     # only a cup match that sends somebody on
		list.insert(2, ["cup_through", .3])
		s.c = _club(goes_on)
	chain(list, 8, s)


## the manager has called something out
func order(k: int, side: int) -> void:
	if k > 0:
		say("order%d" % k, 2, {"c": _club(side)}, 4.0, .8)


func mood(v: float, side: int) -> void:
	if v > .7:
		say("forward", 2, {"c": _club(side)}, 4.0, .8)
	elif v < .3:
		say("deep", 2, {"c": _club(side)}, 4.0, .8)


# ---------------------------------------------------------------- when nothing happens
func _remark() -> void:
	var minute := int(live.clock)
	if minute != _minute:
		_minute = minute
		for x in [[10, "ten_gone"], [30, "half_hour"], [40, "near_half"], [60, "hour"], [70, "twenty"], [80, "ten_left"], [85, "five_left"], [90, "added"]]:
			if minute >= x[0] and minute < x[0] + 3 and not _marks.has(x[0]):
				_marks[x[0]] = true
				if say(x[1], 1, {}, .5):
					if minute < 90 and _dice.randf() < .8:
						if live.score == Vector2i.ZERO:
							say("noscore", 1, {}, 2.0, .15)
						else:
							_score(live.score, .15, 2.0)
					return
	if _quiet < 1.5:
		return
	if now - _b_at > 10 and _dice.randf() < .05:
		if not _ask():
			_explain()
	elif _quiet > 4 and _dice.randf() < .04:
		var side := 0 if _runs[0] > _runs[1] else 1
		if _runs[side] > 3:
			say("wave", 1, {"c": _club(side)})


## one asks, the other answers: about a man with two goals, about the bench, about who stands out
func _ask() -> bool:
	if _dice.randf() > .35 or not _new("ask", 45):
		return false
	var m := int(live.clock)
	var two: Footballer = null
	for p: Footballer in scored:
		if scored[p] == 2 and live.number.has(p):
			two = p
	var d := live.score.x - live.score.y
	if two and m < 88 and _new("ask_hat", 999):
		return _both("ask_hat", "ans_hat", {"n": two})
	if m > 55 and m < 84 and d != 0 and _new("ask_change", 999):
		return _both("ask_change", "ans_change_ahead" if _dice.randf() < .4 else "ans_change_behind", {})
	if m > 24 and m < 75 and _new("ask_who", 999):
		var best: Footballer = null
		var most := 7.0
		for k in 2:
			for p: Footballer in live.c.sides[k].marks:
				if live.c.sides[k].marks[p] > most and p.pos != 0:
					most = live.c.sides[k].marks[p]
					best = p
		if best:
			return _both("ask_who", "ans_who", {"n": best})
	return false


func _both(ask: String, answer: String, s: Dictionary) -> bool:
	if not book.book.has(ask) or not say(ask, 1, s, .1):
		return false
	say(answer, 1, s, 6.0, .35)
	return true


func _explain() -> void:
	var some: Array[String] = ["quiet", "quiet"]
	var n := live.numbers()
	var ball: int = n[0][3]
	var d := live.score.x - live.score.y
	var m := int(live.clock)
	if m > 12:
		if ball >= 57:
			some.append_array(["home_ball", "home_ball"])
		elif ball <= 43:
			some.append_array(["away_ball", "away_ball"])
		var shots: int = n[0][1] - n[1][1]
		if shots >= 4:
			some.append_array(["home_shots", "home_shots"])
		elif shots <= -4:
			some.append_array(["away_shots", "away_shots"])
		elif absi(shots) <= 1 and d == 0:
			some.append_array(["even", "even"])
	if m > 60:
		some.append("tired")
		if d == -1 or d == -2:
			some.append_array(["need_home", "need_home"])
		elif d == 1 or d == 2:
			some.append_array(["need_away", "need_away"])
	if _name and now - _name_at < 4:                                         # about the man who has just been named
		var mark: float = live.c.sides[0].marks.get(_name, live.c.sides[1].marks.get(_name, 6.5))
		if mark > 7.9 and m > 25:
			some = ["star", "star_n", "star_n"]
		elif mark < 5.4 and m > 40:
			some = ["poor", "poor_n"]
		elif m > 65 and _legs_of(_name) < 45:
			some = ["tired_n"]
		elif _name.age(today) <= 19 and _dice.randf() < .5:
			some = ["young"]
		elif _name.age(today) >= 34 and _dice.randf() < .5:
			some = ["old"]
	if some[0] == "quiet":
		some = _facts(some, m, n)
		some.shuffle()
		for x: String in some:
			var k := x.get_slice("/", 0)
			if k == "quiet" or _new(k, 110):
				var side := int(x.get_slice("/", 1)) if "/" in x else -1
				if say(k, 0, {"c": _club(side) if side >= 0 else null, "n": _name}, .1):
					if said[-1][2] == "a":                                       # he says what he sees, the other one why it is so
						say(k, 0, {"voice": "b"}, 2.5, .4)
					return
		return
	say(some[_dice.randi() % some.size()], 0, {"n": _name}, .1)


## what the model knows about this match: who has the better of whom, and where. "what/side"
func _facts(some: Array[String], m: int, n: Array) -> Array[String]:
	var c := live.c
	var out: Array[String] = some.duplicate()
	for i in 2:
		var me := c.sides[i]
		var it := c.sides[1 - i]
		var d: int = live.score[i] - live.score[1 - i]
		var add := func(yes: bool, what: String, times := 2) -> void:
			if yes:
				for k in times:
					out.append("%s/%d" % [what, i])
		if m > 6:
			add.call(c.flank(i, -1) > 5, "flank_left")
			add.call(c.flank(i, 1) > 5, "flank_right")
			add.call(c.centre(i) > 5, "centre_good")
			add.call(c.air(i) > 5, "air_good", 1)
			add.call(c.speed(i) > 5, "pace_good")
			add.call(me.plan.v[4] > .62, "high_line")
			add.call(me.plan.v[4] < .36 or me.plan.v[0] < .34, "deep_block")
			add.call(me.plan.v[1] > .62 or me.plan.calls[3] == 1, "press_high")
			add.call(me.plan.v[2] < .38, "tempo_low", 1)
			add.call(me.plan.v[2] > .62, "tempo_high", 1)
		var shots: int = n[i][1]
		add.call(shots >= 6 and shots < 9, "shots6")
		add.call(shots >= 10 and shots < 13, "shots10")
		add.call(shots >= 15 and shots < 18, "shots15")
		add.call(shots >= 7 and n[i][2] <= shots * .28, "poor_shots")
		add.call(live.score[i] >= 2 and shots <= 6, "clinical")
		add.call(shots >= 10 and live.score[i] == 0, "wasteful")
		add.call(n[i][4] >= 5, "corners_b", 1)
		add.call(n[i][6] >= 9, "fouls_b", 1)
		add.call(it.red > 0 and m > 10, "ten_b", 1)
		if m > 58:
			var x := 0.0
			for j in 11:
				x += me.energy[j] - it.energy[j]
			add.call(x / 11 > 5, "legs", 3)
			add.call(d == 1, "lead_b")
			add.call(d < 0 and d > -3, "behind_b")
	return out


func _legs_of(p: Footballer) -> float:
	for s in live.c.sides:
		var j := s.on.find(p)
		if j >= 0:
			return s.energy[j]
	return 100.0
