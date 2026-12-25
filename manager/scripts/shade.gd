class_name Shade
extends SubViewport
## The picture for the shadows: everything on layer 2 as the brightest mast sees it, around one place on the pitch

static var light := Vector3(-0.3540, 0.8142, 0.4602)
const HIGH := 4.0 ## metres above the grass that fit into the picture. On the way of the light the higher thing always comes first, so its height is all we need to keep
var eye := Camera3D.new()


func _init(size_px := 2048) -> void:
	size = Vector2i(size_px, size_px)
	render_target_update_mode = SubViewport.UPDATE_ALWAYS
	use_hdr_2d = true
	msaa_3d = Viewport.MSAA_DISABLED
	positional_shadow_atlas_size = 0
	eye.projection = Camera3D.PROJECTION_ORTHOGONAL
	eye.cull_mask = 2
	eye.near = 0.1
	eye.far = 160.0
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color.BLACK
	env.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED
	eye.environment = env
	add_child(eye)


## looks at a square of `wide` metres around `middle`
func aim(middle: Vector3, wide: float) -> void:
	eye.size = wide
	eye.look_at_from_position(middle + light * 70.0, middle, Vector3.UP)
	var b := eye.basis
	var s := 1.0 / wide
	var m := Projection(
		Vector4(b.x.x * s, -b.y.x * s, 0, 0),
		Vector4(b.x.y * s, -b.y.y * s, 1.0 / HIGH, 0),
		Vector4(b.x.z * s, -b.y.z * s, 0, 0),
		Vector4(0.5 - b.x.dot(middle) * s, 0.5 + b.y.dot(middle) * s, 0, 1))
	RenderingServer.global_shader_parameter_set("shade_from", m)
	RenderingServer.global_shader_parameter_set("shade_map", get_texture())
