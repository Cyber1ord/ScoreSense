class_name Figure extends TextureRect
## A player in full, standing in a menu: he breathes, blinks and looks around.
var port := SubViewport.new()
var cam := Camera3D.new()
var crew: Crew
var man: Man
var turns: Array[Quaternion] = []
var who: Footballer
var clip := "stand"
var smile := .12
var t := 0.0
var turn := 0.0                                                              # where he looks: 0 to us, PI shows his back
var turn_to := 0.0
var frame := Vector2(.70, 1.96)                                              # from this height to that one, in metres
var off := 0.0
var own := 0.0
var palms := .45


func _init() -> void:
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	stretch_mode = TextureRect.STRETCH_SCALE
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	port.transparent_bg = true
	port.own_world_3d = true
	port.msaa_3d = Viewport.MSAA_4X
	port.render_target_update_mode = SubViewport.UPDATE_WHEN_PARENT_VISIBLE
	port.add_child(cam)
	cam.cull_mask = 1
	cam.near = .1
	cam.far = 30
	add_child(port)


func at(x: float, y: float, w: float, h: float) -> Figure:
	position = Vector2(x, y)
	size = Vector2(w, h)
	return self


## no match runs: nothing throws a shadow, the light is everywhere
static func calm_light() -> void:
	Light.set_("studio")
	RenderingServer.global_shader_parameter_set("shade_from", Projection(Transform3D(Basis(), Vector3(-900, -900, 0))))
	RenderingServer.global_shader_parameter_set("around", load("res://ground/around.webp"))
	RenderingServer.global_shader_parameter_set("exposure", 1.0)


func wear(p: Footballer, w: World, kit: Array, shown := true) -> void:
	if crew:
		crew.queue_free()
		crew = null
		man = null
	who = p
	visible = p != null
	if p == null:
		return
	var l := Looks.of(p, w).duplicate()
	l["number"] = p.num if shown else -1
	l["name"] = p.last() if shown else ""
	crew = Crew.new()
	crew.dress([Looks.kit(kit)])
	port.add_child(crew)
	man = crew.add(l, 0)
	crew.sort_men()
	own = float(hash(p.id) % 97) / 10.0
	_pose(0)


func _process(dt: float) -> void:
	if man == null or not is_visible_in_tree():
		return
	var s := get_viewport().get_screen_transform().get_scale().x * get_viewport().get_final_transform().get_scale().x if get_viewport() else 1.0
	var want := Vector2i((size * clampf(s, 1, 3.2)).ceil())
	if port.size != want:
		port.size = want
	if texture == null:
		texture = port.get_texture()
	_pose(dt)


func _pose(dt: float) -> void:
	t += dt
	turn = lerp_angle(turn, turn_to, 1 - exp(-dt * 3.4))
	man.yaw = turn
	man.feel("happy", smile)
	man.feel("raise", .12)
	man.hold(-.6 if clip == "joy" else 0.0)
	man.feel("shut", 1.0 if fmod(t * .27 + own, 1.0) > .966 else .04)
	var hips := People.idle(turns, clip, t + own, .05, palms)
	_look()
	crew.pose(man, hips, turns, dt)
	var h := frame.y - frame.x
	var far := 5.2
	cam.fov = rad_to_deg(2 * atan(h * .5 / far))
	cam.position = Vector3(off, (frame.x + frame.y) * .5, far)


## he looks at us: a little with the head, the rest with the eyes. Not while he looks around or cheers
func _look() -> void:
	man.feel("left", 0)
	man.feel("right", 0)
	man.feel("down", 0)
	if clip in ["look", "joy", "cheer"]:
		return
	var up := Quaternion(Vector3.UP, man.yaw)
	for k in [0, 1, 2, 3, 4]:
		up = up * turns[k]
	var face_ := (up * turns[5]) * Vector3.BACK
	if face_.z < .35:                                                        # he shows us his back or his side
		return
	var aside := atan2(face_.x, face_.z)
	var above := asin(clampf(face_.y, -1, 1)) + .02
	var part := .55 * smoothstep(.95, .55, absf(aside))
	turns[5] = up.inverse() * Quaternion(Vector3.UP, -aside * part) * Quaternion(Vector3.RIGHT.rotated(Vector3.UP, aside), above * .7) * up * turns[5]
	var rest := clampf(aside * (1 - part) / .62, -1, 1)
	man.feel("left", maxf(0, -rest))
	man.feel("right", maxf(0, rest))
	man.feel("down", clampf(above * .3 / .5, 0, 1))
