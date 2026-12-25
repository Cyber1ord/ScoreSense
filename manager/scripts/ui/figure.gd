class_name Figure extends TextureRect
## A player in full, standing in a menu: he breathes, blinks and looks around.
var port := SubViewport.new()
var cam := Camera3D.new()
var crew: Crew
var man: Man
var turns: Array[Quaternion] = []
var who: Footballer
var clip := "stand"
var smile := .3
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
	crew.pose(man, People.idle(turns, clip, t + own, .05, palms), turns, dt)
	var h := frame.y - frame.x
	var far := 5.2
	cam.fov = rad_to_deg(2 * atan(h * .5 / far))
	cam.position = Vector3(off, (frame.x + frame.y) * .5, far)
