class_name Crew
extends Node3D
## Everybody on the pitch, or one man in a menu. One picture says where every joint of every man is, a second what he wears;
## our own shader bends the figures with it (shaders/crew.gdshaderinc). Bodies are drawn all at once, only the heads one by one.

const WIDE := 72 ## points of the picture for one man
const ROWS := 32
const TINY := 165.0 ## as in the TV picture: a figure of a thousand triangles, and half of that for the shadow
const SMALL := 230.0 ## less tall than this in the picture: the simplest figure is enough
const LARGE := 560.0 ## taller than this: every triangle
const COLOURS := ["shirt", "sleeve", "shorts", "socks", "trim", "second", "ink", "low", "edge"]

var men: Array[Man] = []
var sheet := ImageTexture.new()
var wear := ImageTexture.new()
var parts := {} ## name: MultiMeshInstance3D
var _image := Image.new()
var _wear := PackedFloat32Array()
var _suits := [] ## six kits
var _cloth: Array[ShaderMaterial] = []
var _shown := {}
var _faces := PackedFloat32Array()
var _rows := PackedFloat32Array() ## the picture as numbers, for the men in the menus
var only_cloth := false ## kits without a man, for a picture of them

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


## suits: up to six kits (the numbers of shaders/cloth.gdshaderinc as colours)
func dress(suits: Array) -> void:
	_suits = suits
	for m in _cloth:
		_colour(m)


func _colour(m: ShaderMaterial) -> void:
	for k: String in COLOURS:
		var a := PackedVector3Array()
		for s in 6:
			var d: Dictionary = _suits[mini(s, _suits.size() - 1)]
			var c: Color = Color(d.get(k, d.get("shirt", Color.WHITE) if k != "edge" else Color.BLACK))
			a.append(Vector3(c.r, c.g, c.b))
		m.set_shader_parameter(k, a)
	for k: String in ["look", "weave", "edged"]:
		var a := PackedInt32Array()
		for s in 6:
			a.append(int(_suits[mini(s, _suits.size() - 1)].get(k, 0)))
		m.set_shader_parameter(k, a)


func _ready() -> void:
	if _wear.is_empty():
		_prepare()


func _prepare() -> void:
	_wear.resize(8 * ROWS * 4)
	_faces.resize(ROWS * 12)
	_image = Image.create_empty(WIDE, ROWS, false, Image.FORMAT_RGBAF)
	sheet.set_image(_image)
	wear.set_image(Image.create_from_data(8, ROWS, false, Image.FORMAT_RGBAF, _wear.to_byte_array()))
	var both := {"crew": sheet, "wear": wear}
	var cloth := look("kit", both.merged({"relief": pic("kit_n"), "digits": pic("digits"), "sponsor": pic("sponsor")}))
	var far := look("far", both.merged({"relief": pic("kit_n"), "digits": pic("digits"), "sponsor": pic("sponsor"), "bare": pic("skin_c")}))
	var s := People.shapes("skin")
	var skin := look("skin", both.merged({"colour": pic("skin_c"), "relief": pic("skin_n"), "shapes": s, "moving": s.get_meta("moving"), "kinds": s.get_meta("kinds"), "first": 10}))
	_cloth = [cloth, far, skin]                                              # long sleeves are as the shirt is
	if not _suits.is_empty():
		dress(_suits)
	var boots := look("boots", both)
	var cast := look("cast", both)
	for x in [["kit", cloth, "kit"], ["skin", skin, "skin"], ["boots", boots, "boots"], ["kit_mid", cloth, "kit_mid"], ["skin_mid", skin, "skin_mid"], ["boots_mid", boots, "boots_mid"], ["far", far, "body_seen"], ["tiny", far, "body_tiny"], ["cast", cast, "cast_far"], ["cast_near", cast, "cast_near"]]:
		var o := MultiMeshInstance3D.new()
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_custom_data = true
		mm.use_colors = true                                                  # not used, but without it the engine blackens the colours of the points
		mm.mesh = People.mesh(x[2])
		mm.instance_count = ROWS
		mm.visible_instance_count = 0
		for i in ROWS:
			mm.set_instance_transform(i, Transform3D())
			mm.set_instance_color(i, Color.WHITE)
		mm.custom_aabb = AABB(Vector3(-90, -3, -80), Vector3(180, 12, 160))
		o.multimesh = mm
		o.material_override = x[1]
		o.layers = 2 if x[1] == cast else 3 if x[0] in ["kit", "skin", "boots"] else 1  # only who fills the picture throws the shadow of every fold
		o.visible = false
		add_child(o)
		parts[x[0]] = o


## who: head (0 to 23), number, tone, dye, boot, curl, tall, broad (see looks.gd). number below zero: nothing on his shirt
func add(who: Dictionary, suit: int) -> Man:
	if _wear.is_empty():
		_prepare()
	var m := Man.new()
	m.i = men.size()
	men.append(m)
	_make(m, who, suit)
	return m


## the names on the backs: one picture with a line for every man, written by the engine
var _lines := PackedStringArray()
var _names: SubViewport


func _name(i: int, what: String) -> void:
	if _names == null:
		_lines.resize(ROWS)
		_names = SubViewport.new()
		_names.size = Vector2i(512, ROWS * 32)
		_names.disable_3d = true
		_names.transparent_bg = false
		_names.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
		var on := Control.new()
		on.draw.connect(func():
			on.draw_rect(Rect2(0, 0, 512, ROWS * 32), Color.BLACK)
			for k in ROWS:
				if _lines[k] != "":
					var f := Look.head()
					var wide := f.get_string_size(_lines[k], HORIZONTAL_ALIGNMENT_LEFT, -1, 31).x
					var fit := minf(1.12, 500.0 / wide)
					on.draw_set_transform(Vector2(256 - wide * fit * .5, k * 32 + 27), 0, Vector2(fit, 1))
					on.draw_string(f, Vector2.ZERO, _lines[k], HORIZONTAL_ALIGNMENT_LEFT, -1, 31, Color.WHITE))
		_names.add_child(on)
		add_child(_names)
		for m in _cloth:
			m.set_shader_parameter("names", _names.get_texture())
	_lines[i] = what.to_upper()
	(_names.get_child(0) as Control).queue_redraw()
	_names.render_target_update_mode = SubViewport.UPDATE_ONCE


## somebody else takes this place
func change(i: int, who: Dictionary, suit: int) -> void:
	for x: Node in [men[i].head, men[i].small, men[i].tiny, men[i].tufts, men[i].hair]:
		if x:
			x.queue_free()
	_make(men[i], who, suit)


func _make(m: Man, who: Dictionary, suit: int) -> void:
	m.who = who
	m.suit = suit
	var tall := float(who.get("tall", 1.0))
	m.size = Vector2(tall * float(who.get("broad", 1.0)), tall)
	var n := int(who.get("head", 0))
	var h := "%02d" % n
	var facts: Dictionary = heads()[n]
	# another skin or hair than in the photograph: the picture is made lighter or darker by the difference
	var own := Vector3(facts.tone[0], facts.tone[1], facts.tone[2])
	var tone: Vector3 = who.get("tone", own)
	var hue := Vector3.ONE
	if who.has("dye"):
		var a: Color = who.dye.srgb_to_linear()
		var b := Color8(int(facts.hair[0]), int(facts.hair[1]), int(facts.hair[2])).srgb_to_linear()
		hue = Vector3(a.r / maxf(b.r, .004), a.g / maxf(b.g, .003), a.b / maxf(b.b, .002))
		var most := maxf(hue.x, maxf(hue.y, hue.z))                          # darker is fine, lighter looks dyed
		var cap: float = {"b": 3.9, "r": 2.5, "l": 1.9}.get(who.get("light", ""), 1.25)                   # a fair man under dark hair: there it has to be
		if most > cap:
			hue *= cap / most
		if maxf(hue.x, maxf(hue.y, hue.z)) > 1.0:                             # brown made fair turns to brass: less colour and no green in it
			hue = hue.lerp(Vector3.ONE * (hue.x + hue.y + hue.z) / 3.0, .30) * Vector3(1.0, .93, 1.06)
		hue = hue.lerp(Vector3.ONE * (hue.x + hue.y + hue.z) / 3.0, .45 if cap < 2.0 else .28).clamp(Vector3.ONE * .10, Vector3.ONE * maxf(1.4, cap))
	var boot := Color(who.get("boot", Color.WHITE))
	var f := tone / own
	var at := m.i * 32
	var s_: Array = who.get("shape", [0, 0, 0, 0, 0, 0, 0, 0, 0, 0])          # jaw, length, nose, chin, brow, breadth, nose's breadth, ears, cheeks, lips
	var hair_ := Color8(int(facts.hair[0]), int(facts.hair[1]), int(facts.hair[2])).srgb_to_linear()
	var b_ := Color(hair_.r * hue.x, hair_.g * hue.y, hair_.b * hue.z)
	for k in 32:
		_wear[at + k] = [tone.x, tone.y, tone.z, suit, boot.r, boot.g, boot.b, int(who.get("number", -1)), hue.x, hue.y, hue.z, float(who.get("curl", 0.0)), f.x, f.y, f.z, float(int(who.get("cut", 0)) + 8 * int(who.get("extra", 0))), s_[0], s_[1], s_[2], s_[3], s_[4], s_[5], float(who.get("beard", 0)), float(who.get("full", 0.0)), s_[6], s_[7], s_[8], s_[9], b_.r, b_.g, b_.b, float(who.get("thick", 0.0)) if int(who.get("beard", 0)) else 0.0][k]
	wear.update(Image.create_from_data(8, ROWS, false, Image.FORMAT_RGBAF, _wear.to_byte_array()))
	if who.has("name"):
		_name(m.i, who.name)
	var both := {"crew": sheet, "wear": wear, "man": m.i}
	var photo := "%02d" % int(facts.get("pic", n))                               # a newer face wears the skin and the hair of a photographed one
	var s := People.shapes("head" + h)
	var skin := look("skin", both.merged({"colour": pic("h%s_c" % photo), "relief": pic("h%s_n" % photo), "hairy": 1.0, "shapes": s, "moving": s.get_meta("moving"), "kinds": s.get_meta("kinds")}))
	m.head = _own("head" + h, skin, 3)
	var plain := look("skin", both.merged({"colour": pic("h%s_c" % photo), "relief": pic("h%s_n" % photo), "hairy": 1.0, "shapes": s, "moving": 0, "kinds": 0}))  # nobody sees from the stand that he smiles
	m.small = _own("head" + h + "_far", plain, 1)
	m.tiny = _own("head" + h + "_tiny", plain, 1)
	m.tufts = _own("head" + h + "_tufts", look("tufts", both.merged({"colour": pic("h%s_o" % photo)})), 3) if not int(who.get("cut", 0)) in [1, 2, 3] and ResourceLoader.exists("res://people/head" + h + "_tufts.res") else null
	m.hair = _own("hair" + h, look("hair", both.merged({"colour": pic("h%s_c" % photo)})), 3) if who.get("hair", true) and not int(who.get("cut", 0)) in [1, 2, 3] and ResourceLoader.exists("res://people/hair%s.res" % h) else null
	_shown = {}


func _own(mesh: String, m: ShaderMaterial, layers: int) -> MeshInstance3D:
	var o := MeshInstance3D.new()
	o.mesh = People.mesh(mesh)
	o.material_override = m
	o.layers = layers
	o.visible = false
	add_child(o)
	return o


## the picture for the shader as the match core has written it
func show_sheet(b: PackedByteArray) -> void:
	_image.set_data(WIDE, ROWS, false, Image.FORMAT_RGBAF, b)
	sheet.update(_image)


func faces() -> PackedFloat32Array:
	for m in men:
		for k in 12:
			_faces[m.i * 12 + k] = m.face[k]
	return _faces


## who is drawn how finely. Call it when men[..].px is known
func sort_men() -> void:
	var l := {"full": PackedInt32Array(), "mid": PackedInt32Array(), "far": PackedInt32Array(), "tiny": PackedInt32Array(), "cast": PackedInt32Array(), "cast_near": PackedInt32Array()}
	for m in men:
		var k := "" if not m.visible or m.px <= 0 else "out" if m.px <= 1 else "tiny" if m.px < TINY else "far" if m.px < SMALL else "mid" if m.px < LARGE else "full"
		m.close = k == "mid" or k == "full"
		m.head.visible = m.close and not only_cloth
		m.small.visible = k == "far"
		m.tiny.visible = k == "tiny"
		var on := 3 if k == "full" else 1
		if m.head.layers != on:
			for x: MeshInstance3D in [m.head, m.tufts, m.hair]:
				if x:
					x.layers = on
		if m.tufts:
			m.tufts.visible = m.close and not only_cloth
		if m.hair:
			m.hair.visible = m.close and m.px > 330 and not only_cloth
		if k != "":
			if k != "out":                                                   # beside the picture: only his shadow could come in
				l[k].append(m.i)
			if k != "full":
				l["cast_near" if k == "mid" else "cast"].append(m.i)
	for k: String in l:
		if _shown.get(k) == l[k]:
			continue
		_shown[k] = l[k]
		for p: String in {"full": ["kit", "skin", "boots"], "mid": ["kit_mid", "skin_mid", "boots_mid"], "far": ["far"], "tiny": ["tiny"], "cast": ["cast"], "cast_near": ["cast_near"]}[k]:
			var o: MultiMeshInstance3D = parts[p]
			o.visible = not l[k].is_empty() and (not only_cloth or p.begins_with("kit"))
			for i in l[k].size():
				o.multimesh.set_instance_custom_data(i, Color(l[k][i], 0, 0, 0))
			o.multimesh.visible_instance_count = l[k].size()


## one man in a menu: where his joints are is worked out here. h = the hips, q = 22 turns from joint to joint. send_ = false: more men follow, send() comes after the last one
func pose(m: Man, h: Vector3, q: Array[Quaternion], dt := 0.0, send_ := true) -> void:
	if _rows.is_empty():
		_rows.resize(WIDE * ROWS * 4)
	var up := People.parents()
	var bind := People.places()
	var g: Array[Transform3D] = []
	g.resize(22)
	var stand := Transform3D(Basis(Vector3.UP, m.yaw).scaled_local(Vector3(m.size.x, m.size.y, m.size.x)), m.position)
	var o := m.i * WIDE * 4
	for k in 22:
		var p := up[k]
		g[k] = Transform3D(Basis(q[k]), h) if p < 0 else g[p] * Transform3D(Basis(q[k]), bind[k] - bind[p])
		var t := stand * g[k]
		var x := t.basis.x
		var y := t.basis.y
		var z := t.basis.z
		var at := t * -bind[k]
		var e := o + k * 12
		_rows[e] = x.x
		_rows[e + 1] = y.x
		_rows[e + 2] = z.x
		_rows[e + 3] = at.x
		_rows[e + 4] = x.y
		_rows[e + 5] = y.y
		_rows[e + 6] = z.y
		_rows[e + 7] = at.y
		_rows[e + 8] = x.z
		_rows[e + 9] = y.z
		_rows[e + 10] = z.z
		_rows[e + 11] = at.z
	for k in 12:
		_rows[o + 264 + k] = m.face[k]
	m.clock = fmod(m.clock + dt, 600.0)
	_rows[o + 279] = m.clock
	if send_:
		send()


func send() -> void:
	show_sheet(_rows.to_byte_array())
