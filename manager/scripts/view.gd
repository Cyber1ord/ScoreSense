class_name MatchView
extends Node3D
## What the viewer sees of a match: the men, the ball, the cameras, the replays. The match itself runs in MatchCore.

const DOWN := 3.6
const UP := 5.0
const WAIT := 1.2 ## seconds: from under the roof to its place, back up after the final whistle, and the wait before that

var stage: Stage                                                             # the picture it is drawn into
var core: MatchCore
var stadium := Stadium.new()
var shade: Shade
var crew := Crew.new()
var men: Array[Man] = crew.men
var ball := MeshInstance3D.new()
var cam := Camera3D.new()
var ring := MeshInstance3D.new()
var card := MeshInstance3D.new()
var st := {} ## the state of the match in this picture
const SMALL := 1.24 ## how much more of the pitch the picture shows: the men are smaller by as much
const CAMERAS := [["Sideline", true, .74], ["Close", true, 1.0], ["Middle", false, .80], ["Wide", false, 1.0], ["Widest", false, 1.22]] ## his five cameras: name, the low one?, how much of the pitch
static var camera := 3
var calm := false ## no flight at the end
var far := 1.0 ## 1 under the roof, 0 at the camera's own place
var rest := false ## nobody looks at it: no picture for the shadows either
var walk := 0.0 ## how far the camera has come along the two teams, 1 = to the last man
var lod := 0
var _replays := 0                                                            # the cameras take turns
var _wait := 0.0
var _grass := false                                                          # the camera lies on the grass: a dark stand behind them, a bright edge around them
var _b := Vector3(0, 0.112, 0)
var _p := Vector3(0, 18, 66)
var _t := Vector3(0, 1, 0)
var _f := 16.0
var _last := ""
var _snap := true
var _rests := false
var _rest := 0.0
var _clock := 0.0
var _pd := 0.0
var _turn := 0.0
var _side := 0.0
var _spot := Vector3.ZERO ## a penalty or a free kick: where the ball lies, and which goal it is
var _to := 1.0
var _goal := 0.0
var _film := {}
var _lines: Array[MeshInstance3D] = [] ## the offside lines
var prize: Node3D = null ## the cup of a final, in the hands of the man in the middle
var _feast := 0.0
var _way := -1.0
var net_hit := 0.0 ## how hard the ball has just gone into a net, metres a second
const STILL := 3.4
var _mood := [] ## for every man: shout, smile, sad, effort
var _colours := []
var _dice := RandomNumberGenerator.new()


## clubs = two times {name, short, crowd, kit, keeper, men: [{head, number, name, tall, boot} x 11]}
func build(clubs: Array, shadow := 2048, place := {}) -> void:
	add_child(stadium)
	stadium.build(clubs, place)
	shade = Shade.new(shadow)
	add_child(shade)
	cam.cull_mask = 1
	cam.near = 0.3
	cam.far = 330
	add_child(cam)
	var s := SphereMesh.new()
	s.radius = 0.112
	s.height = 0.224
	s.radial_segments = 24
	s.rings = 12
	ball.mesh = s
	ball.material_override = Crew.look("ball", {"pic": load("res://ground/ball.png")})
	ball.layers = 3
	add_child(ball)
	var t := TorusMesh.new()
	t.inner_radius = 0.42
	t.outer_radius = 0.50
	t.rings = 36
	t.ring_segments = 4
	ring.mesh = t
	ring.scale.y = 0.08
	var rm := StandardMaterial3D.new()
	rm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	rm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ring.material_override = rm
	ring.visible = false
	add_child(ring)
	var q := QuadMesh.new()
	q.size = Vector2(0.085, 0.12)
	card.mesh = q
	var cm := StandardMaterial3D.new()
	cm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	cm.cull_mode = BaseMaterial3D.CULL_DISABLED
	card.material_override = cm
	card.visible = false
	add_child(card)
	add_child(crew)
	for side in 2:
		var c: Dictionary = clubs[side]
		_colours.append(c.get("ring", Color(c.crowd[0])))
		for i in 11:
			crew.add(c.men[i], side + (2 if i == 0 else 0))
	var black := {"shirt": Color("#1b1c1f"), "sleeve": Color("#1b1c1f"), "shorts": Color("#1b1c1f"), "socks": Color("#1b1c1f"), "trim": Color("#d9e021"), "ink": Color("#1b1c1f"), "low": Color("#1b1c1f"), "weave": 9}
	crew.dress([clubs[0].kit, clubs[1].kit, clubs[0].keeper, clubs[1].keeper, black])
	crew.add({"head": 22, "boot": Color("#151515")}, 4)
	for i in 23:
		_mood.append([0.0, 0.0, 0.0, 0.0, 0.0])


func _body(m: Man) -> void:
	core.build(m.i, m.size.x, m.size.y)
	core.shape(m.i, m.who.get("build", PackedFloat32Array([1.06, 1.02, 1.17, 1.12, 1.08])))


## somebody else plays as number i from now on
func redress(i: int, who: Dictionary, keeper: bool) -> void:
	crew.change(i, who, (0 if i < 11 else 1) + (2 if keeper else 0))
	_body(men[i])


func start(c: MatchCore) -> void:
	core = c
	for m in men:
		_body(m)
	_snap = true
	_rest = 0


## called once for every picture, after the match has made its steps
func show_match(dt: float) -> void:
	st = core.state()
	if st.snap:
		_snap = true
	if st.film or _film.has("clip"):
		_play_film(dt)
	elif not _film.is_empty() and st.fade > 0:
		pass # the last picture stays until everybody stands at his place again
	else:
		if not _film.is_empty():
			_snap = true
		_film = {}
		core.place(dt)
		_roll(st.ball)
	var spots := core.spots()
	for m in men:
		var at := Vector3(spots[m.i * 4], 0, spots[m.i * 4 + 1])
		m.speed = Vector2(at.x - m.position.x, at.z - m.position.z) / maxf(dt, .001)
		m.position = at
		m.yaw = spots[m.i * 4 + 2]
		m.visible = spots[m.i * 4 + 3] > 0
		stadium.under(m.i, at.x, at.z, m.visible)
	stadium.under_ball(_b)
	net_hit = stadium.netting(_b, dt if _film.is_empty() else dt * .55)
	if prize:
		_carry()
	card.visible = st.card != 0
	if card.visible:
		var r := men[22]
		var h := core.joint(22, 13, Vector3.ZERO)
		(card.material_override as StandardMaterial3D).albedo_color = Color("#d8232a") if st.card == 64 else Color("#f5d21c")
		card.position = h + Vector3(0, 0.14, 0)
		card.rotation.y = wrapf(r.yaw, -PI, PI) * 0.45 # half to the man, half to the camera
	if rest != _rests:
		_rests = rest
		shade.render_target_update_mode = SubViewport.UPDATE_DISABLED if rest else SubViewport.UPDATE_ALWAYS
	if rest:
		return
	_feel(dt)
	_shoot(dt)
	crew.sort_men()
	crew.show_sheet(core.sheet(crew.faces()))
	stadium.step(dt)


func _roll(p: Vector3) -> void: # it rolls as far as it moves
	var d := Vector2(p.x - _b.x, p.z - _b.z)
	var l := d.length()
	if l > 1e-5 and l < 3:
		ball.transform.basis = Basis(Vector3(d.y / l, 0, -d.x / l), minf(l / 0.112, 1.2)) * ball.transform.basis.orthonormalized()
	_b = p
	ball.position = p


## a scene for the highlights: the last seconds around the shot
func keep_clip() -> Dictionary:
	var s: Vector4 = st.shot
	var span := core.film_span()
	if s.w < span.x or s.w > span.y + .1:
		return {}
	var to := minf(span.y, s.w + 1.9)
	return {"film": core.keep_film(s.w - 2.7, to), "shot": s, "from": maxf(span.x, s.w - 2.7), "to": to}


func play_clip(c: Dictionary) -> void:
	core.load_film(c.film)
	_film = {"t": c.from, "end": c.to, "shot": c.shot, "cam": ["side", "behind", "low"][int(c.shot.w) % 3], "clip": true}
	_snap = true


func clip_plays() -> bool:
	return _film.has("clip")


func stop_clip() -> void:
	core.film_over()
	_film = {}
	_snap = true


func _play_film(dt: float) -> void:
	if _film.has("off") or _film.is_empty() and st.has("off"):
		_play_offside(dt)
		return
	if _film.is_empty():
		var s: Vector4 = st.shot
		_film = {"t": s.w - 1.9, "end": s.w + 1.75, "shot": s, "cam": ["behind", "side", "low"][_replays % 3]}
		_replays += 1
		_snap = true
	_film.t += dt * (0.62 if _film.has("clip") else 0.52)
	var span := core.film_span()
	_roll(core.place_film(clampf(_film.t, span.x, span.y), dt))
	if _film.t >= _film.end:
		if _film.has("clip"):
			stop_clip()
		else:
			skip_film()


## how far forward a man is with a part he may score with: head, shoulders, knees, feet. a = the way of the attack. Returns that point
func _foremost(n: int, a: float) -> Vector3:
	var best := Vector3(-99 * a, 0, 0)
	for j: int in [5, 7, 11, 15, 16, 17, 19, 20, 21]:
		var q := core.joint(n, j, Vector3.ZERO)
		q.x += a * (.10 if j == 5 or j == 17 or j == 21 else .06)
		if q.x * a > best.x * a:
			best = q
	return best


## offside, as the screens show it: the pass is played again, the picture stands still when the foot meets the ball, and two lines are drawn
func _play_offside(dt: float) -> void:
	var span := core.film_span()
	if _film.is_empty():
		var o: Vector3 = st.off
		var at := clampf(o.x, span.x, span.y)
		_roll(core.place_film(at, 0))
		var q := int(o.z)
		var he := _foremost(q, o.y)
		var them: Array[Vector3] = []
		for n in range(11, 22) if q < 11 else range(0, 11):
			if men[n].visible:
				them.append(_foremost(n, o.y))
		them.sort_custom(func(c, d): return c.x * o.y > d.x * o.y)
		var last: Vector3 = them[1] if them.size() > 1 else Vector3(52.5 * o.y, 0, 0)
		if _b.x * o.y > last.x * o.y:
			last = _b
		var by := (he.x - last.x) * o.y
		if by < .06:                                                         # too close to draw: the flag stays, the film does not come
			skip_film()
			return
		_film = {"off": true, "t": maxf(span.x, at - 1.3), "at": at, "end": minf(span.y, at + .7), "still": 0.0, "he": he, "last": last, "man": q, "by": by, "way": o.y, "cam": "line", "shot": Vector4.ZERO}
		_snap = true
	var before: bool = _film.t < _film.at
	if before or _film.still >= STILL:
		_film.t += dt * .6
		if before and _film.t >= _film.at:
			_film.t = _film.at
	else:
		_film.still += dt
	_roll(core.place_film(clampf(_film.t, span.x, span.y), dt if before or _film.still >= STILL else 0.0))
	_draw_lines(_film.still if _film.still < STILL else maxf(0.0, 1.0 - (_film.t - _film.at) * 3.0))
	if _film.t >= _film.end:
		skip_film()


## the lines grow across the pitch, first the defender's, then the attacker's, each with a plumb line down from the part that counts
func _draw_lines(t: float) -> void:
	if _lines.is_empty():
		for k in 5:
			var o := MeshInstance3D.new()
			o.mesh = BoxMesh.new() if k > 0 else PlaneMesh.new()
			var m := StandardMaterial3D.new()
			m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			m.albedo_color = [Color(.93, .20, .20, .17), Color("#3fa9ff"), Color("#ff4a3d"), Color("#3fa9ff"), Color("#ff4a3d")][k]
			if k == 0:
				m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			o.material_override = m
			add_child(o)
			_lines.append(o)
	var a := clampf(t / .5, 0, 1)
	var b := clampf((t - .7) / .5, 0, 1)
	var from: Vector3 = _film.last
	var to: Vector3 = _film.he
	for k in 2:
		var e := smoothstep(0.0, 1.0, a if k == 0 else b)
		var x := (from if k == 0 else to).x
		_lines[1 + k].visible = e > 0
		(_lines[1 + k].mesh as BoxMesh).size = Vector3(.07, .012, 68 * maxf(e, .001))
		_lines[1 + k].position = Vector3(x, .02, -34 + 34 * e)
		var h := (from if k == 0 else to).y
		_lines[3 + k].visible = e >= 1 and h > .25
		(_lines[3 + k].mesh as BoxMesh).size = Vector3(.025, maxf(h, .01), .025)
		_lines[3 + k].position = Vector3(x, h / 2, (from if k == 0 else to).z)
	_lines[0].visible = b > 0
	(_lines[0].mesh as PlaneMesh).size = Vector2(maxf(.01, absf(to.x - from.x)), 68)
	_lines[0].position = Vector3((from.x + to.x) / 2, .015, 0)
	(_lines[0].material_override as StandardMaterial3D).albedo_color.a = .30 * b


## what the picture of an offside says: {} or the man and by how many metres
func offside() -> Dictionary:
	return {"man": _film.man, "by": _film.by} if _film.has("off") and _film.still > .7 else {}


## a cup for the winners. t is only the workshop: what it has made is taken out
func set_prize(t: Trophy) -> void:
	prize = t.stand
	t.port.remove_child(prize)
	t.free()
	prize.visible = false
	add_child(prize)


## it stands on nothing but two hands
func _carry() -> void:
	prize.visible = st.view == 9 and int(st.star) >= 0
	if not prize.visible:
		return
	var n := int(st.star)
	var a := core.joint(n, 9, Vector3.ZERO)
	var b := core.joint(n, 13, Vector3.ZERO)
	var up := smoothstep(1.5, 2.0, (a.y + b.y) / 2)
	prize.position = (a + b) / 2 + Vector3(0, lerpf(-.20, -.10, up), lerpf(.10, .02, up))
	prize.rotation.y = men[n].yaw


func skip_film() -> void:
	core.film_over()
	for o in _lines:
		o.visible = false


## what the faces show
func _feel(dt: float) -> void:
	_clock += dt
	var star := int(st.star)
	var party: bool = _film.is_empty() and star >= 0 and (st.view == 3 or st.view == 4 or st.view == 10)
	var glad := -1
	if party:
		glad = 0 if star < 11 else 1
	elif st.done and st.score.x != st.score.y:                               # after the last whistle
		glad = 0 if st.score.x > st.score.y else 1
	var w := 1.0 - exp(-dt * 7)
	for n in 23:
		var m := men[n]
		if not m.visible or not m.close:
			continue
		var own := fmod(n * 0.618, 1.0)
		var wave := sin(_clock * (2.1 + own * 1.3) + own * 40)
		var want := [0.0, 0.05, 0.0, 0.0, 0.12]                                # laugh, smile, sad, out of breath, strain
		var side := -1 if n == 22 else (0 if n < 11 else 1)
		if side >= 0 and glad == side:
			var b := clampf((0.62 if party else 0.2) + 0.38 * wave, 0.0, 1.0)  # a laugh comes and goes, the smile stays: together they make one face, never two on top of each other
			want = [b, 0.95 - b, 0.0, 0.0, 0.0]
		elif st.view >= 5 and st.view < 9 and n == star:
			want = [0.0, 0.0, 0.10, 0.30, 0.30 + 0.12 * wave]
		elif (side >= 0 and glad >= 0) or (st.view == 1 and n == star):
			want = [0.0, 0.0, 0.95, 0.15, 0.0]
		else:
			var v: Vector2 = m.speed
			if not _film.is_empty() or v.length() > 5:
				want = [0.0, 0.0, 0.0, 0.60 + 0.25 * wave, 0.35]
			elif v.length() > 2:
				want = [0.0, 0.0, 0.0, 0.35 + 0.15 * wave, 0.10]
		var f: Array = _mood[n]
		for k in 5:
			f[k] += (want[k] - f[k]) * w
		for k in 5:
			m.feel(["bold", "happy", "sad", "breathe", "effort"][k], f[k])
		m.feel("shut", 1.0 if fmod(_clock * 0.27 + own, 1.0) > 0.968 else 0.05)
		m.feel("raise", 0.14 + 0.10 * f[0])


## ---- cameras. Each says where it stands, where it looks and how many metres the picture shows from left to right
func _shoot(dt: float) -> void:
	var size := stage.seen() if stage else get_viewport().get_visible_rect().size
	var a := size.x / maxf(1, size.y)
	var film := not _film.is_empty()
	var star := int(st.star)
	var eye := Vector2(_b.x, _b.z)
	if st.has("look") and not film:
		eye = st.look
	var ahead := func(t: float) -> float: return eye.x + (clampf(st.speed.x * t, -6, 6) if st.owner < 0 and not film and not st.has("look") else 0.0)
	var m := "tv"
	if film:
		m = "film"
	elif st.view == 7:
		m = "row"
	elif st.view == 8 and star >= 0:
		m = "off"
	elif st.view == 9 and star >= 0:
		m = "feast"
	elif st.view == 10 and star >= 0:
		m = "pile"
	elif star >= 0 and st.view >= 2:
		m = ["", "", "corner", "party", "hero", "spot", "face"][st.view]
	elif st.view == 1 and star >= 0:
		m = "man"
	elif CAMERAS[camera][1]:
		m = "close"
	# before a free kick: from the grass over the ball into the face of the man who takes it, then from behind him
	if m != "spot":
		_wait = 0.0
	elif not st.play and _wait < 1.4 and Vector2(52.5 - absf(_b.x), _b.z).length() > 13.5:
		_wait += dt
		m = "kneel"
	else:
		_wait = 9.0
	_grass = m == "kneel"
	var p := Vector3.ZERO
	var l := Vector3.ZERO
	var wide := 10.0
	var slow := 2.4
	var fast := 2.6
	var z := eye.y
	match m:
		"tv":
			# from a place high in the main stand it turns with the ball, so near a goal it looks into it from the side.
			# The lower fifth of the picture belongs to the buttons: the ball is kept above the middle
			var n := clampf((absf(eye.x) - 20) / 20, 0, 1)
			var at := clampf(ahead.call(0.34), -47, 47)
			p = Vector3(at * 0.62, 25.0, 52 + z * 0.35)
			l = Vector3(at - signf(at) * n * 1.2, 0.2 + _b.y * 0.12, z * 0.86 + 1.2 if z > 0 else maxf(z * 0.72 + 1.2, -20))
			wide = (8.5 + 15.0 * minf(a, 1.9)) * (maxf(a, 1.9) / 1.9) * SMALL * CAMERAS[camera][2]
			slow = 2.8
			fast = 3.2
		"close":
			var at := clampf(ahead.call(0.3), -49, 49)
			p = Vector3(at * 0.93, 9.6, z * 0.82 + 33)
			l = Vector3(at, 0.9 + _b.y * 0.15, clampf(z - 2.2, -26, 27.5))
			wide = (7 + 9.4 * minf(a, 1.9)) * SMALL * CAMERAS[camera][2]
		"man": # one man, for a card or an injury. The lens closes in on him and the referee when the card goes up
			var f := men[star].position
			if st.card == 0:
				p = Vector3(f.x * 0.94 + 2, 3.4, f.z + 15)
				l = Vector3(f.x, 1, f.z)
				wide = 3.4 + 3.4 * a
			else:
				p = Vector3(f.x * 0.94 + 2, 2.6, f.z + 13)
				l = Vector3(f.x + (men[22].position.x - f.x) * 0.45, 1.3, f.z)
				wide = 1.6 + 1.9 * a
		"party": # the scorer from close to the ground, the stands and the lights behind him
			var g := men[star]
			var v: Vector2 = g.speed
			var d := atan2(v.x, v.y) if v.length() > 2.4 else g.yaw
			_pd = d if _last != "party" or _snap else _pd + wrapf(d - _pd, -PI, PI) * minf(1, dt * 1.2)
			var e := _pd + 0.42
			p = Vector3(clampf(g.position.x + sin(e) * 6.4, -56.4, 56.4), 1.15, clampf(g.position.z + cos(e) * 6.4, -37.6, 60))
			if absf(p.z) < 6.5 and absf(p.x) > 51.4: # not from behind the net
				p.x = signf(p.x) * 51.4
			var top_: float = core.joint(star, 5, Vector3.ZERO).y                  # his face, whether he runs or slides on his knees
			l = Vector3(g.position.x, clampf(top_ - .52, .55, 1.2), g.position.z)
			wide = 1.7 + 2.0 * a
			slow = 3.2
			fast = 4.0
		"pile": # all of them on top of him: low from the pitch, the boards and the stand behind them
			var g := men[star].position
			if _last != "pile" or _snap:
				_way = -_way
				_turn = men[star].yaw + _way * .42                                    # from before him: the others come from behind
			_turn += dt * .05 * _way
			p = Vector3(clampf(g.x + sin(_turn) * 5.6, -56.4, 56.4), .80, clampf(g.z + cos(_turn) * 5.6, -37.6, 60))
			l = Vector3(g.x, .98, g.z)
			wide = 1.6 + 2.1 * a
			slow = 5.0
			fast = 5.0
		"row": # both teams stand in a row: the camera comes down from under the roof and goes along them, face by face
			if _last != "row":
				walk = 0.0
			if far < .3:
				walk = minf(1, walk + dt / 7.4)
			var e := walk * walk * (3 - 2 * walk) * .35 + walk * .65
			var x := lerpf(-10.6, 10.6, e)
			p = Vector3(x, 1.62, 13.9)
			l = Vector3(x + .5 * cos(walk * PI), 1.36, 9)
			wide = 2.1 + 1.45 * a
			slow = 9.0
			fast = 9.0
		"off": # they walk off the pitch: two side by side, or one alone. The camera goes back before them
			var g := men[star].position
			var with := int(st.get("pal", -1))
			if with >= 0:
				g = (g + men[with].position) * 0.5
				p = Vector3(g.x + 1.15, 1.42, g.z + 3.9)
				l = Vector3(g.x + 0.02, 1.02, g.z)
				wide = 1.5 + 1.2 * a
			else:
				p = Vector3(g.x - 0.9, 1.5, g.z + 2.7)
				l = Vector3(g.x + 0.16, 1.24, g.z)
				wide = 0.9 + 0.85 * a
			slow = 14.0
			fast = 14.0
		"feast": # the cup: from low in front of them, slowly around and closer, and up with the arms
			if _last != "feast" or _snap:
				_feast = 0.0
				_way = -_way
			_feast += dt
			var g := men[star].position
			var e := smoothstep(0.0, 1.0, minf(1, _feast / 8.0))
			var k := _way * lerpf(.50, -.22, e)
			var back := lerpf(8.6, 6.3, e)
			p = Vector3(g.x + sin(k) * back, lerpf(1.75, 1.05, e), g.z + cos(k) * back)
			l = Vector3(g.x, lerpf(1.30, 1.62, e), g.z - .3)
			wide = lerpf(3.0 + 2.9 * a, 2.0 + 2.35 * a, e)
			slow = 9.0
			fast = 9.0
		"spot": # behind a ball that lies there for a penalty or a free kick: the taker, the wall, the keeper, the goal
			if _last != "spot" or _snap:
				_spot = Vector3(_b.x, 0, _b.z)
				_to = st.attack * (1 if st.own == 0 else -1)
			var way := Vector3(_to * 52.5, 0, 0) - _spot
			var far_ := way.length()
			way /= maxf(1, far_)
			var aside := Vector3(-way.z, 0, way.x) * (-signf(_spot.z) if absf(_spot.z) > 2 else 1.0)
			var back := 9.0 if far_ < 13 else 11.0
			var high := 3.2 if far_ < 13 else 4.2
			p = _spot - way * back + aside * (2.0 if far_ < 13 else 1.7) + Vector3(0, high, 0)
			# the ball a fifth above the lower edge, the bar a fifth below the upper one
			var low := atan(high / back)
			var bar := atan((high - 2.44) / (back + far_))
			var tall := (low - bar) / 0.6
			var mid := low - tall * 0.3
			var on := _spot + way * far_ * 0.8 + (Vector3(_b.x, 0, _b.z) - _spot).limit_length(12) * 0.12 - p
			on.y = 0
			on = on.normalized()
			l = p + (on * cos(mid) + Vector3.DOWN * sin(mid)) * 20
			wide = 40 * a * tan(tall / 2)
			slow = 3.0
			fast = 4.0
		"kneel":
			var way := (Vector3(st.attack * (1 if st.own == 0 else -1) * 52.5, 0, 0) - Vector3(_b.x, 0, _b.z)).normalized()
			var aside := Vector3(-way.z, 0, way.x) * (-signf(_b.z) if absf(_b.z) > 2 else 1.0)
			var he := men[star].position if star >= 0 else Vector3(_b.x, 0, _b.z) - way * 3.2
			p = Vector3(_b.x, .40, _b.z) + way * 3.0 + aside * .9
			l = (he + Vector3(_b.x, 0, _b.z)) * .5 + Vector3(0, .74, 0)
			wide = 1.5 + 1.25 * a
			slow = 9.0
			fast = 9.0
		"hero", "face": # a cut to his face while he cheers, or before a penalty, on a side where nobody stands in the way
			var g := men[star]
			var h := core.joint(star, 5, Vector3(0, 0.08, 0.02))
			var far_ := 2.5
			if _last != m:
				_turn = g.yaw
			var free := func(k: float) -> bool:
				var dx := sin(_turn + k)
				var dz := cos(_turn + k)
				for n in 23:
					if n == star or not men[n].visible:
						continue
					var px := men[n].position.x - h.x
					var pz := men[n].position.z - h.z
					var along := px * dx + pz * dz
					if along > 0 and along < far_ + 0.6 and absf(px * dz - pz * dx) < 0.5:
						return false
				return true
			if _last != m or not free.call(_goal):
				_goal = 0.35
				for k in [0.35, 0.0, 0.7, -0.35, 1.1, -0.7, -1.1]:
					if free.call(k):
						_goal = k
						break
			_side = _goal if _last != m else _side + (_goal - _side) * (1 - exp(-dt * 3))
			var e := _turn + _side + sin(_clock * 0.5) * 0.07
			p = Vector3(h.x + sin(e) * far_, h.y - 0.06, h.z + cos(e) * far_)
			l = Vector3(h.x, h.y - 0.17, h.z)
			wide = 0.45 + a
			slow = 7.0
			fast = 7.0
		"corner": # low behind the flag, just inside the light boards: the taker near, the box in front of him
			var s: float = st.attack * (1 if st.own == 0 else -1)
			var g := signf(men[star].position.z)
			p = Vector3(s * 56.35, 1.9, g * 38.2)
			l = Vector3(s * 43.8, -2.8, g * 8)
			wide = 22 + 11 * a
		"film":
			var s: Vector4 = _film.shot
			var g := s.z * 52.5
			var away := absf(g - _b.x)
			var c := signf(s.y if s.y else 1.0)
			if _film.cam == "line":                                           # from the stand, looking along the line
				var x: float = (_film.last.x + _film.he.x) / 2
				var near := maxf(_film.last.z, _film.he.z)
				var mid := clampf((_film.last.z + _film.he.z) / 2, -24, 24)
				var u := smoothstep(0.0, 1.0, clampf(_film.still / 1.2, 0, 1))
				p = Vector3(x - _film.way * lerpf(7, 2.2, u), lerpf(12, 7.5, u), near + lerpf(27, 17, u))
				l = Vector3(x - _film.way * lerpf(4, .4, u), .8, mid)
				wide = lerpf(16 + 7 * a, 5 + 5.5 * a, u)
			elif _film.cam == "low":                                          # on the grass beside the one who shoots. It stays there and looks after the ball
				var from := Vector3(s.x, 0, s.y)
				var on := signf(s.y) if absf(s.y) > 9 else 1.0
				p = Vector3(clampf(s.x - s.z * 2.4, -51, 51), .55, clampf(s.y + on * 6.2, -36, 36.5))
				var gone := Vector2(_b.x - from.x, _b.z - from.z).length()
				var off_ := smoothstep(1.5, 12.0, gone)
				l = Vector3(_b.x, lerpf(.95, maxf(.8, _b.y * .7), off_), _b.z)
				wide = lerpf(4.6, 7.5, off_) * maxf(1, p.distance_to(l) / 9.0)
				_grass = true
			elif _film.cam == "behind":
				p = Vector3(s.z * 58.1, 3.5, -c * 6.8)
				l = Vector3(g - s.z * clampf(away * 0.75, 0, 18), 0.9 + _b.y * 0.25, clampf(_b.z * 0.8, -10, 10))
				wide = 8 + 7 * a
			else:
				p = Vector3(s.z * 55.2, 5.2, -c * 15.5)
				l = Vector3(g - s.z * clampf(away * 0.62, 0, 13), 0.7 + _b.y * 0.2, clampf(_b.z * 0.72 - c * 0.6, -7.5, 7.5))
				wide = 7 + 6.5 * a
			fast = 6.0
	ball.scale = Vector3.ONE * (1.08 if m == "tv" else 1.0)
	var f := minf(66, rad_to_deg(atan(wide / a / 2 / p.distance_to(l)) * 2))
	var hard := ["party", "hero", "face", "spot", "corner", "man", "film", "row", "off", "feast", "pile", "kneel"]
	if _snap or (_last != "" and _last != m and (m in hard or _last in hard)):
		_p = p
		_t = l
		_f = f
		_snap = false
	else:
		var u := 1 - exp(-dt * slow)
		_p += (p - _p) * u
		_t += (l - _t) * (1 - exp(-dt * fast))
		_f += (f - _f) * u
	_last = m
	p = _p
	l = _t
	f = _f
	# the flight over the whole ground: before the first whistle and after the last
	if st.done and st.view != 8 and st.view != 9 and (_rest > 0 or st.get("left", false)):
		_rest += dt
	far = minf(1, far + dt / UP) if _rest > WAIT and not calm else maxf(0, far - dt / DOWN)
	if far > 0:
		var e := 1 - far * far * (3 - 2 * far)
		p = Vector3(lerpf(47, p.x, e), lerpf(27, p.y, e) - sin(e * PI) * 5, lerpf(30, p.z, e))
		l = Vector3(lerpf(-24, l.x, e), lerpf(12, l.y, e), lerpf(-30, l.z, e))
		f = lerpf(44, f, e)
	_grass = _grass and far <= 0
	stadium.out_of_focus(1.7 if _grass or m == "hero" or m == "face" else 1.45 if m == "party" or m == "pile" else 0.55 * (1 - far) if m == "row" else 0.5 if m == "off" else 0.0)
	cam.look_at_from_position(p, l)
	cam.fov = f
	stadium.seen_from(p, l, f)
	var half := p.distance_to(l) * tan(deg_to_rad(f) / 2) * a
	var r := clampf(half * 1.2 + 3, 3.4 if m == "hero" or m == "face" else 5.0 if _grass else 9.0, 30)
	var step := 2 * r / shade.size.x
	shade.aim(Vector3(snappedf(l.x, step), 0.9, snappedf(l.z - (2 if m == "tv" else 0), step)), 2 * r)
	# how tall everybody stands in the picture. Who is not in it is not drawn; if his shadow could be, the simplest figure is enough
	var px := size.y / (2 * tan(deg_to_rad(f) / 2))
	var ahead_ := (l - p).normalized()
	var beside := ahead_.cross(Vector3.UP).normalized()
	for q in men:
		var to := q.position + Vector3(0, 0.9, 0) - p
		var deep := to.dot(ahead_)
		if m == "film" and _film.get("cam", "") == "low" and to.length() < 3.6:       # who runs past close to the glass would fill the whole picture
			q.px = 0.0
			continue
		var out := deep < -1.5 or absf(to.dot(beside)) > maxf(deep, 0) * tan(deg_to_rad(f) / 2) * a + 1.6
		q.px = px * 1.8 / maxf(0.5, to.length()) if not out else 1.0 if Vector2(q.position.x - l.x, q.position.z - l.z).length() < r * 1.5 + 2 else 0.0
	var man := int(st.owner)
	var on: bool = not film and st.view == 0 and st.play and man >= 0 and man < 22 and far == 0
	var rm := ring.material_override as StandardMaterial3D
	if on:
		ring.position = Vector3(men[man].position.x, 0.02, men[man].position.z)
		var c: Color = _colours[0 if man < 11 else 1]
		rm.albedo_color = Color(c.r, c.g, c.b, rm.albedo_color.a)
	rm.albedo_color.a += ((0.85 if on else 0.0) - rm.albedo_color.a) * minf(1, dt * 10)
	ring.visible = rm.albedo_color.a > 0.03
