class_name Ground extends Control
## The stadium behind the menus, in the colours of a club: the whole page or a small picture with round corners.
static var _m := []                                                          # sharp, and far out of focus
static var pics := []
var radius := 0.0
var at_ := Vector2(.5, .5)                                                   # the middle of what is shown
var near := 1.0
var soft := false:
	set(v):
		if v != soft:
			soft = v
			material = _m[1 if soft else 0]
			queue_redraw()


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	if _m.is_empty():
		for name_: String in ["ground", "ground_soft"]:
			pics.append(load("res://ui/%s.webp" % name_))
			var plan := Image.new()
			plan.load_webp_from_buffer(FileAccess.get_file_as_bytes("res://data/%s.bin" % name_))
			plan.convert(Image.FORMAT_L8)
			var m := ShaderMaterial.new()
			m.shader = load("res://shaders/paint.gdshader")
			m.set_shader_parameter("plan", ImageTexture.create_from_image(plan))
			_m.append(m)
	material = _m[0]
	resized.connect(queue_redraw)


static func dress(c: Club) -> void:
	var k := c.home_kit
	var two: String = k[5] if Color(k[5]) != Color(k[0]) else k[1] if Color(k[1]) != Color(k[0]) else k[4]
	for x: Array in [["first", Color(k[0])], ["second", Color(two)]]:
		for m: ShaderMaterial in _m:
			m.set_shader_parameter(x[0], Vector3(x[1].r, x[1].g, x[1].b))


func _draw() -> void:
	var pic: Texture2D = pics[1 if soft else 0]
	Look.picture(self, pic, Rect2(Vector2.ZERO, size), radius, Look.crop(pic, size, at_, near))
