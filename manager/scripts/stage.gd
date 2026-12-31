class_name Stage extends Control
## The 3D of a match, drawn into a picture of its own that is smaller than the screen and laid over it.
## Why not simply the engine's own scale (scaling_3d_scale)? Godot 4.7 makes a new framebuffer for every picture where that scale and smooth edges (MSAA) come
## together on a phone, and never gives it back: 4 GB after an hour of play, then Android closes the game (godot issues 124258 and 126228, mended in 4.8).
## A SubViewport at its natural size goes another way through the engine, without that.
var port := SubViewport.new()
var view: MatchView
var scale_ := .75
var still := false                                                           # nothing moves: the last picture stays and the graphics chip rests
var _drawn := true


func _init(v: MatchView) -> void:
	view = v
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	port.own_world_3d = true
	port.handle_input_locally = false
	port.gui_disable_input = true
	port.audio_listener_enable_3d = false
	port.positional_shadow_atlas_size = 0
	port.size = Vector2i(800, 376)
	port.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(port)
	port.add_child(view)
	view.stage = self


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	fit()


func _process(_dt: float) -> void:
	var on := is_instance_valid(view) and view.visible
	visible = on
	if (on and not still) != _drawn:
		_drawn = on and not still
		port.render_target_update_mode = SubViewport.UPDATE_ALWAYS if _drawn else SubViewport.UPDATE_DISABLED
	fit()


## k = its dots beside those of the screen, from side to side
func fit(k := scale_) -> void:
	scale_ = k
	if not is_inside_tree():
		return
	var want := dots(get_window().size, k)
	if port.size != want:
		port.size = want
		if still:                                                            # a new size is an empty picture
			port.render_target_update_mode = SubViewport.UPDATE_ONCE
		queue_redraw()


static func dots(window: Vector2, k: float) -> Vector2i:
	return Vector2i((window * k).round()).maxi(16)


## where a point of the ground is on the screen
func at(p: Vector3) -> Vector2:
	return view.cam.unproject_position(p) / Vector2(port.size) * seen()


func seen() -> Vector2:
	return get_viewport().get_visible_rect().size if is_inside_tree() else size


func _draw() -> void:
	draw_texture_rect(port.get_texture(), Rect2(Vector2.ZERO, size), false)


func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED:
		queue_redraw()
