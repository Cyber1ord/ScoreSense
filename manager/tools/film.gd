extends "res://tools/lineup.gd"
## The first film: the team before kick-off, then a goal. godot --path . --write-movie DIR/f.png --fixed-fps 30 res://tools/film.tscn -- from=0 to=14

const TEAM := [22, 0, 3, 4, 9, 6, 1, 10, 8, 2, 13]
const CLIPS := ["m_idle_neutral_01", "m_idle_neutral_02", "m_idle_breathe_01", "m_idle_neutral_01", "m_idle_look_around_01", "m_idle_neutral_02", "m_idle_breathe_01", "m_idle_neutral_01", "m_idle_neutral_02", "m_claphands_01", "m_idle_neutral_01"]
const CHEER := ["m_cheer_03", "m_cheer_04", "m_cheer_05", "m_cheer_02"]
var time := 0.0
var dice := []


func _ready() -> void:
	opt = {"heads": ",".join(TEAM.map(func(x): return str(x))), "blur": "2.0", "exp": "0.95", "who": "0"}
	super._ready()
	time = float(opt.get("from", "0"))
	var r := RandomNumberGenerator.new()
	r.seed = 5
	for m in men:
		dice.append([r.randf() * 9.0, r.randf_range(2.4, 5.0), r.randf() * 6.28, r.randf_range(0.0, 1.0)])
	_process(0.0)


func _bump(t: float, a: float, b: float, c: float, d: float) -> float:
	return smoothstep(a, b, t) * (1.0 - smoothstep(c, d, t))


## what a face does while its owner waits: blinks, breathes, looks here and there
func _live(m: Man, i: int, t: float) -> void:
	var d: Array = dice[i]
	var b := fposmod(t + d[0], d[1])
	var blink := _bump(b, 0.0, 0.07, 0.09, 0.20)
	var g := sin(t * 0.7 + d[2]) * 0.6 + sin(t * 1.9 + d[2] * 3.0) * 0.25
	m.feel("shut", maxf(0.13, blink))
	m.feel("effort", 0.12 + 0.10 * d[3])
	m.feel("breathe", 0.15 + 0.15 * sin(t * 1.6 + d[2]))
	m.feel("left", clampf(g, 0.0, 0.45))
	m.feel("right", clampf(-g, 0.0, 0.45))


func _process(delta: float) -> void:
	time += delta
	var t := time
	if opt.has("to") and t > float(opt.to):
		get_tree().quit()
	if t < 13.0:
		for i in men.size():
			var m := men[i]
			m.visible = true
			m.position = Vector3((i - 5) * 0.74, 0, 0.03 * sin(i * 2.1))
			m.rotation.y = 0.06 * sin(i * 1.7)
			People.pose(m.bones, CLIPS[i], t + i * 1.3, true, deg_to_rad(7.0) if i != 9 else 0.0)
			m.hold(0.0 if i != 9 else -0.6)
			_live(m, i, t)
		var x := lerpf(-4.3, 4.1, smoothstep(-0.12, 1.12, t / 13.0))
		cam.fov = 21.5
		cam.look_at_from_position(Vector3(x - 0.75, 1.71, 1.75), Vector3(x + 0.12, 1.615, 0.0))
		shade.aim(Vector3(x, 1.1, 0.0), 3.2)
	else:
		var u := t - 13.0
		var at := [Vector3(0.05, 0, 0), Vector3(-0.80, 0, -0.50), Vector3(0.88, 0, -0.35), Vector3(-0.38, 0, -1.25)]
		var who := [4, 2, 6, 5]
		for i in men.size():
			men[i].visible = i in who
		for k in 4:
			var m := men[who[k]]
			m.position = at[k]
			m.rotation.y = [0.0, 0.35, -0.35, 0.0][k]
			People.pose(m.bones, CHEER[k], 0.6 + u + k * 0.3, true)
			m.hold(0.9 if k != 1 else -0.4)
			for f in ["left", "right", "effort", "breathe", "sad"]:
				m.feel(f, 0.0)
			var roar := 0.55 + 0.45 * sin(u * 2.1 + k * 1.7)
			m.feel("bold", roar)
			m.feel("happy", 0.75 * (1.0 - roar * 0.6))
			m.feel("raise", 0.35)
			m.feel("shut", maxf(0.22, _bump(fposmod(u + k * 0.9, 2.7), 0.0, 0.1, 0.5, 0.7) * 0.85))
		cam.fov = 33.0
		cam.look_at_from_position(Vector3(0.9 - u * 0.16, 1.22 + u * 0.03, 2.85 - u * 0.12), Vector3(0.02, 1.52, -0.3))
		shade.aim(Vector3(0, 1.2, -0.4), 4.2)
