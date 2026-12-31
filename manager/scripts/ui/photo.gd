class_name Photo
## Pictures he has chosen himself for his men. They stay on his phone, beside the career, and are shown in the menus only.
const DIR := "user://faces"
const SIDE := 320                                                            # so many points wide and high
static var _have := {}                                                       # picture or null, by the name of the file


static func path(p: Footballer) -> String:
	return "%s/%d_%x.webp" % [DIR, p.id, hash(p.name) & 0xffffff]


## a name that path() could have made: numbers, a line, six letters at the most
static func good_name(n: String) -> bool:
	var r := RegEx.create_from_string("^-?[0-9]{1,12}_[0-9a-f]{1,6}\\.webp$")
	return r.search(n) != null


static func of(p: Footballer) -> Texture2D:
	var f := path(p)
	if not _have.has(f):
		var im: Image = null
		if FileAccess.file_exists(f):
			im = read(FileAccess.get_file_as_bytes(f))
		_have[f] = ImageTexture.create_from_image(im) if im else null
	return _have[f]


static func keep(p: Footballer, im: Image) -> bool:
	DirAccess.make_dir_recursive_absolute(DIR)
	_have.erase(path(p))
	return im.save_webp(path(p), true, .88) == OK


static func drop(p: Footballer) -> void:
	_have.erase(path(p))
	if FileAccess.file_exists(path(p)):
		DirAccess.remove_absolute(path(p))


## the phone's own window for choosing a file. then is called with a picture, or with a word for him about what went wrong
static func choose(then: Callable) -> bool:
	if not DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG_FILE):
		return false
	return DisplayServer.file_dialog_show("Choose a picture", "", "", false, DisplayServer.FILE_DIALOG_MODE_OPEN_FILE, ["*.jpg, *.jpeg, *.png, *.webp;Pictures;image/jpeg, image/png, image/webp"], func(ok: bool, files: PackedStringArray, _k: int):
		if ok and not files.is_empty():
			then.call_deferred(load_(files[0]))) == OK


static func load_(from: String):
	var f := FileAccess.open(from, FileAccess.READ)
	if f == null:
		return "This picture cannot be opened"
	if f.get_length() > 40 << 20:
		return "This picture is too large"
	var im := read(f.get_buffer(f.get_length()))
	return im if im else "This is not a JPG, PNG or WebP picture"


## what it is stands in its first letters, not in its name
static func read(b: PackedByteArray) -> Image:
	if b.size() < 16:
		return null
	var im := Image.new()
	var e := ERR_FILE_UNRECOGNIZED
	if b[0] == 0xff and b[1] == 0xd8:
		e = im.load_jpg_from_buffer(b)
		if e == OK:
			var way := turned(b)
			if way == 3:
				im.rotate_180()
			elif way == 6:
				im.rotate_90(CLOCKWISE)
			elif way == 8:
				im.rotate_90(COUNTERCLOCKWISE)
	elif b[0] == 0x89 and b[1] == 0x50:
		e = im.load_png_from_buffer(b)
	elif b.slice(0, 4).get_string_from_ascii() == "RIFF":
		e = im.load_webp_from_buffer(b)
	return im if e == OK and im.get_width() > 0 and im.get_height() > 0 else null


## a phone lays its pictures on their side and writes down how to hold them: 1 upright, 3 upside down, 6 and 8 a quarter turn
static func turned(b: PackedByteArray) -> int:
	var at := 2
	while at + 12 < b.size() and b[at] == 0xff:
		var long := b[at + 2] << 8 | b[at + 3]
		if b[at + 1] == 0xe1 and b.slice(at + 4, at + 8).get_string_from_ascii() == "Exif":
			var t := at + 10
			if t + 10 > b.size():
				return 1
			var small := b[t] == 0x49                                            # the low byte first
			var two := func(k: int) -> int: return (b[k] | b[k + 1] << 8 if small else b[k] << 8 | b[k + 1]) if k + 1 < b.size() else 0
			var first: int = t + (two.call(t + 4) if small else two.call(t + 6))
			for k in mini(two.call(first), 64):
				if two.call(first + 2 + k * 12) == 0x112:
					return two.call(first + 2 + k * 12 + 8)
			return 1
		if b[at + 1] == 0xda or long < 2:
			return 1
		at += 2 + long
	return 1


## the square of it that he wants: at = its middle, 0 to 1 in both ways, near = 1 as much as fits, 4 the closest
static func cut(im: Image, at: Vector2, near: float) -> Image:
	var r := square(im, at, near)
	var out := im.get_region(r)
	if out.is_compressed():
		out.decompress()
	out.resize(SIDE, SIDE, Image.INTERPOLATE_LANCZOS if r.size.x > SIDE else Image.INTERPOLATE_CUBIC)
	out.convert(Image.FORMAT_RGB8)
	return out


static func square(im: Image, at: Vector2, near: float) -> Rect2i:
	var all := Vector2(im.get_size())
	var s := maxf(8, minf(all.x, all.y) / near)
	s = minf(s, minf(all.x, all.y))
	var p := (at * all - Vector2(s, s) * .5).clamp(Vector2.ZERO, all - Vector2(s, s))
	return Rect2i(Vector2i(p), Vector2i(int(s), int(s)))
