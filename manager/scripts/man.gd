class_name Man
extends Node3D
## One footballer: body, head, hair, boots and kit on one skeleton

var bones: Skeleton3D
var face: MeshInstance3D
var arms: MeshInstance3D
var hair: MeshInstance3D
var cloth: ShaderMaterial
var size := Vector3.ONE
var close := true ## near enough for hair and a living face
var near: Array[MeshInstance3D] = [] ## the full parts, and the simple ones for a man who is small in the picture
var simple: Array[MeshInstance3D] = []
var speed := Vector2.ZERO
var _was := Vector3.ZERO

static var _pics := {}
static var _shaders := {}
static var _heads := []


static func pic(name: String) -> Texture2D:
	if not _pics.has(name):
		_pics[name] = load("res://people/" + name + ".webp")
	return _pics[name]


static func look(shader: String, values := {}) -> ShaderMaterial:
	if not _shaders.has(shader):
		_shaders[shader] = load("res://shaders/" + shader + ".gdshader")
	var m := ShaderMaterial.new()
	m.shader = _shaders[shader]
	for k in values:
		m.set_shader_parameter(k, values[k])
	return m


static func heads() -> Array:
	if _heads.is_empty():
		_heads = JSON.parse_string(FileAccess.get_file_as_string("res://people/heads.json"))
	return _heads


func _part(mesh: String, skin: Skin) -> MeshInstance3D:
	var o := MeshInstance3D.new()
	o.mesh = People.mesh(mesh)
	o.skin = skin
	o.layers = 3
	bones.add_child(o)
	o.skeleton = NodePath("..")
	return o


## head: 0 to 23. kit: the numbers of the kit shader. opt: tone = the skin (as in Looks), dye = the colour of the hair, boot
func build(head: int, kit: Dictionary, opt := {}) -> Man:
	var h := "%02d" % head
	var facts: Dictionary = heads()[head]
	bones = People.skeleton()
	add_child(bones)
	var skin := People.skin()
	cloth = look("kit", {"relief": pic("kit_n"), "digits": pic("digits"), "sponsor": pic("sponsor")})
	for k in kit:
		cloth.set_shader_parameter(k, kit[k])
	near.append(_part("kit", skin))
	near[0].material_override = cloth
	arms = _part("skin", skin)
	# another skin or hair than in the photograph: the picture is made lighter or darker by the difference
	var own := Vector3(facts.tone[0], facts.tone[1], facts.tone[2])
	var tone: Vector3 = opt.get("tone", own)
	var hue := Vector3.ONE
	if opt.has("dye"):
		var a: Color = opt.dye.srgb_to_linear()
		var b := Color8(int(facts.hair[0]), int(facts.hair[1]), int(facts.hair[2])).srgb_to_linear()
		hue = Vector3(a.r / maxf(b.r, .004), a.g / maxf(b.g, .003), a.b / maxf(b.b, .002))
		var most := maxf(hue.x, maxf(hue.y, hue.z))                          # darker is fine, lighter looks dyed
		if most > 1.25:
			hue *= 1.25 / most
		hue = hue.lerp(Vector3.ONE * (hue.x + hue.y + hue.z) / 3.0, .45).clamp(Vector3.ONE * .10, Vector3.ONE * 1.4)
	arms.material_override = look("skin", {"colour": pic("skin_c"), "relief": pic("skin_n"), "tone": tone})
	var boots := _part("boots", skin)
	boots.material_override = look("boots", {"colour": pic("boots_c"), "relief": pic("boots_n"), "boot": opt.get("boot", Color.WHITE)})
	face = _part("head" + h, skin)
	face.set_surface_override_material(0, look("skin", {"colour": pic("h%s_c" % h), "relief": pic("h%s_n" % h), "tone": tone / own, "hair": hue, "hairy": 1.0}))
	if face.mesh.get_surface_count() > 1:
		face.set_surface_override_material(1, look("tufts", {"colour": pic("h%s_o" % h), "dye": hue * .74}))
	near.append_array([arms, boots, face])
	for k in 4:
		var o := _part(["kit", "skin", "boots", "head" + h][k] + "_far", skin)
		o.material_override = near[k].material_override if k < 3 else face.get_surface_override_material(0)
		o.visible = false
		simple.append(o)
	if opt.get("hair", true) and ResourceLoader.exists("res://people/hair%s.res" % h):
		hair = _part("hair" + h, skin)
		hair.material_override = look("hair", {"colour": pic("h%s_c" % h), "curl": opt.get("curl", 0.0), "dye": hue})
	return self


func feel(what: String, much: float) -> void:
	if face.mesh.get_blend_shape_count():
		face.set_blend_shape_value(People.LOOKS.find(what), much)


## the hands: -1 wide open, 0 hanging loose, 1 closed
func hold(much: float) -> void:
	if arms.mesh.get_blend_shape_count() == 0:
		return
	arms.set_blend_shape_value(0, maxf(much, 0.0))
	arms.set_blend_shape_value(1, maxf(-much, 0.0))


## px = how tall he stands in the picture. Far away the hair painted on the head is enough, and nobody sees him blink
func detail(px: float) -> void:
	var c := px > 230
	if hair:
		hair.visible = px > 330
	if c != close:
		close = c
		for k in 4:
			near[k].visible = c
			simple[k].visible = not c
		if not c and face.mesh.get_blend_shape_count():
			for i in People.LOOKS.size():
				face.set_blend_shape_value(i, 0.0)


func _process(dt: float) -> void:
	if dt > 0:
		speed = Vector2(position.x - _was.x, position.z - _was.z) / dt
	_was = position
