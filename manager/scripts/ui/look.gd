class_name Look
## The colours, letters and small signs of all screens. Measures are those of the drawings: a phone held sideways is 850 wide and 392 high.
static var NIGHT: Color:
	get: return hue(Color("#151d25"), Color("#212427"))
static var STAND: Color:
	get: return hue(Color("#212d37"), Color("#25272b"))
const CHALK := Color("#eef1ea")
const HAZE := Color("#a9b8cb")
const LAMP := Color("#ffce54")
const FLARE := Color("#ff6f4e")
const FIT := Color("#62c863")
const LINE := Color(0.933, 0.945, 0.918, 0.2)
const THIN := Color(0.933, 0.945, 0.918, 0.12)
const PAPER := Color("#eef1ea")
static var INK: Color:
	get: return hue(Color("#19252e"), Color("#1f2124"))

## two dresses for the menus, chosen in the settings: steel and emerald, or charcoal and gold
static var gold := false


## the first colour in steel, the second in gold
static func hue(steel: Color, golden: Color, al := 1.0) -> Color:
	var c := golden if gold else steel
	return Color(c, c.a * al)


## letters on the big button
static func go_ink() -> Color:
	return hue(Color.WHITE, Color("#1c1608"))


static var _f := {}


static func font(name: String) -> Font:
	if not _f.has(name):
		var v := FontVariation.new()
		v.base_font = load("res://ui/Archivo-%s.ttf" % name)
		v.opentype_features = {"tnum": 1}
		_f[name] = v
	return _f[name]


static func text_font() -> Font: return font("Regular")
static func semi() -> Font: return font("Semi")
static func bold() -> Font: return font("Bold")
static func head() -> Font: return font("Head")
static func heavy() -> Font: return font("Heavy")
static func slim() -> Font: return font("Slim")


## letters whose middle is at height y. align: 0 from x to the right, 1 around x, 2 ends at x. wide: longer ones are cut with dots
static func put(c: CanvasItem, s: String, x: float, y: float, size: float, color := CHALK, f: Font = null, align := 0, wide := 0.0) -> float:
	if f == null:
		f = text_font()
	# letters are drawn four times as large as asked and made smaller again, so half sizes like 11.5 are possible
	var k := 4.0
	var z := int(roundf(size * k))
	var w := f.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, z).x / k
	if wide > 0 and w > wide:
		while s.length() > 1 and f.get_string_size(s + "…", HORIZONTAL_ALIGNMENT_LEFT, -1, z).x / k > wide:
			s = s.left(-1)
		s = s.strip_edges() + "…"
		w = f.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, z).x / k
	var at := Vector2(x - (w * .5 if align == 1 else w if align == 2 else 0.0), y + size * .343)
	c.draw_set_transform(at, 0, Vector2.ONE / k)
	c.draw_string(f, Vector2.ZERO, s, HORIZONTAL_ALIGNMENT_LEFT, -1, z, color)
	c.draw_set_transform(Vector2.ZERO)
	return w


static func width(s: String, size: float, f: Font = null) -> float:
	return (f if f else text_font()).get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, int(size * 4)).x / 4.0


## several lines, broken at words. y = the middle of the first line. Gives the height used
static func lines(c: CanvasItem, s: String, x: float, y: float, wide: float, size: float, color := CHALK, f: Font = null, high := 1.3) -> float:
	var now := ""
	var at := y
	for w in s.split(" ", false):
		var more := w if now == "" else now + " " + w
		if now != "" and width(more, size, f) > wide:
			put(c, now, x, at, size, color, f)
			at += size * high
			now = w
		else:
			now = more
	if now != "":
		put(c, now, x, at, size, color, f)
		at += size * high
	return at - y


## one line in several colours: [[words, colour, font], …]. align 0: from x to the right, 2: ends at x
static func parts(c: CanvasItem, list: Array, x: float, y: float, size: float, align := 0) -> void:
	var w := PackedFloat32Array()
	var sum := 0.0
	for q: Array in list:
		w.append(width(q[0], size, q[2] if q.size() > 2 else null))
		sum += w[-1]
	if align == 2:
		x -= sum
	for k in list.size():
		put(c, list[k][0], x, y, size, list[k][1], list[k][2] if list[k].size() > 2 else null)
		x += w[k]


static func far(a: Color, b: Color) -> float:
	var m := (a.r + b.r) / 2
	return sqrt((2 + m) * pow(a.r - b.r, 2) + 4 * pow(a.g - b.g, 2) + (3 - m) * pow(a.b - b.b, 2))


static func ink_on(c: Color) -> Color:
	return Color.WHITE if far(Color.WHITE, c) > far(hue(Color("#111416"), Color("#161718")), c) * .9 else hue(Color("#111416"), Color("#161718"))


## a man: his number on his shirt's colour, and his energy as the ring around it
static func disc(c: CanvasItem, at: Vector2, r: float, number: int, energy: float, shirt: Color, ink: Color, pale := 1.0) -> void:
	c.draw_arc(at, r * .875, 0, TAU, 48, Color(0.933, 0.945, 0.918, 0.22 * pale), r * .25, true)
	c.draw_arc(at, r * .875, -PI / 2, -PI / 2 + TAU * clampf(energy, 0, 100) / 100.0, 48, level(energy) * Color(1, 1, 1, pale), r * .25, true)
	c.draw_circle(at, r * .75, shirt * Color(1, 1, 1, pale), true, -1, true)
	put(c, str(number), at.x, at.y, r * .81, ink * Color(1, 1, 1, pale), heavy(), 1)


static func level(e: float) -> Color:
	return FLARE if e < 55 else LAMP if e < 75 else FIT


static func bar(c: CanvasItem, r: Rect2, share: float, color := CHALK) -> void:
	pill(c, r, Color(0.933, 0.945, 0.918, 0.18))
	if share > .01:
		pill(c, Rect2(r.position, Vector2(maxf(r.size.y, r.size.x * clampf(share, 0, 1)), r.size.y)), color)


static var _box := {}


static func box(c: CanvasItem, r: Rect2, color: Color, radius := 5.0, edge := Color(0, 0, 0, 0), thick := 0.0) -> void:
	var k := [color, radius, edge, thick]
	if _box.size() > 700:                                                    # colours that fade in and out leave one behind for every picture
		_box.clear()
	if not _box.has(k):
		var b := StyleBoxFlat.new()
		b.bg_color = color
		b.set_corner_radius_all(int(ceilf(radius)))
		b.corner_detail = 6
		b.anti_aliasing = true
		b.anti_aliasing_size = .5
		if thick > 0:
			b.border_color = edge
			b.set_border_width_all(int(ceilf(thick)))
		_box[k] = b
	c.draw_style_box(_box[k], r)


static func pill(c: CanvasItem, r: Rect2, color: Color) -> void:
	box(c, r, color, r.size.y * .5)


static var _icons := {}                                                       # a drawing only remembers a number: the picture itself must stay alive


static func icon(name: String) -> Texture2D:
	if not _icons.has(name):
		_icons[name] = load("res://ui/icons/%s.svg" % name)
	return _icons[name]


static func money(x: float) -> String:
	return Money.text(x)


# ---------------------------------------------------------------- cards, pictures, small signs
static var CARD: Color:
	get: return hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .88)
const EDGE := Color(0.933, 0.945, 0.918, .26)
static var TONE: Array: ## keeper, defence, midfield, attack
	get: return [Color("#e5b826"), Color("#6598c1"), Color("#3fa653"), Color("#e8453c")]
const ALL := 15 ## which corners are round: 1 top left, 2 top right, 4 bottom right, 8 bottom left


## the outline of a box with round corners. No two points on one spot: the engine cannot fill such a shape
static func rounded(r: Rect2, radius := 6.0, corners := ALL) -> PackedVector2Array:
	var out := PackedVector2Array()
	radius = minf(radius, minf(r.size.x, r.size.y) * .5 - .02)
	for k in 4:
		var c := Vector2(r.end.x if k in [1, 2] else r.position.x, r.end.y if k > 1 else r.position.y)
		if corners & (1 << k) == 0 or radius < .3:
			out.append(c)
			continue
		var m := c + Vector2(-1 if k in [1, 2] else 1, -1 if k > 1 else 1) * radius
		for j in 7:
			out.append(m + Vector2.from_angle(PI + PI * .5 * (k + j / 6.0)) * radius)
	return out


## a filled shape in one colour
static func fill(c: CanvasItem, r: Rect2, color: Color, radius := 6.0, corners := ALL) -> void:
	if r.size.x > .1 and r.size.y > .1:
		c.draw_colored_polygon(rounded(r, radius, corners), color)


## a box that goes from one colour to another, from top to bottom or from left to right
static func fade(c: CanvasItem, r: Rect2, a: Color, b: Color, radius := 0.0, sideways := false, corners := ALL) -> void:
	if r.size.x < .1 or r.size.y < .1:
		return
	var p := rounded(r, radius, corners)
	var ink := PackedColorArray()
	for q in p:
		ink.append(a.lerp(b, (q.x - r.position.x) / r.size.x if sideways else (q.y - r.position.y) / r.size.y))
	c.draw_polygon(p, ink)


## a picture in a box with round corners. from: the part of the picture that is shown, 0 to 1
static func picture(c: CanvasItem, t: Texture2D, r: Rect2, radius := 0.0, from := Rect2(0, 0, 1, 1), tint := Color.WHITE, corners := ALL) -> void:
	if t == null or r.size.x < .1 or r.size.y < .1:
		return
	var p := rounded(r, radius, corners)
	var uv := PackedVector2Array()
	for q in p:
		uv.append(from.position + (q - r.position) / r.size * from.size)
	c.draw_colored_polygon(p, tint, uv, t)


## the part of a picture that fills a box of this shape. at: where its middle lies; near: 1 = as much as possible, 2 = half of that
static func crop(t: Texture2D, box: Vector2, at := Vector2(.5, .5), near := 1.0) -> Rect2:
	var s := t.get_size()
	var k := minf(s.x / box.x, s.y / box.y) / near
	var z := box * k / s
	return Rect2((at - z * .5).clamp(Vector2.ZERO, Vector2.ONE - z), z)


static var _dark: GradientTexture2D


## a dark breath behind words, so that they can be read on any picture
static func breath(c: CanvasItem, r: Rect2, much := .6) -> void:
	if _dark == null:
		_dark = GradientTexture2D.new()
		_dark.fill = GradientTexture2D.FILL_RADIAL
		_dark.fill_from = Vector2(.5, .5)
		_dark.fill_to = Vector2(1, .5)
		_dark.width = 128
		_dark.height = 128
		_dark.gradient = Gradient.new()
		_dark.gradient.offsets = PackedFloat32Array([0, .3, .6, .82, 1])
		_dark.gradient.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, .84), Color(1, 1, 1, .42), Color(1, 1, 1, .12), Color(1, 1, 1, 0)])
	c.draw_texture_rect(_dark, r, false, hue(Color(0.046, 0.063, 0.082), Color(0.073, 0.079, 0.087), much))


## a soft spot of light
static func glow(c: CanvasItem, r: Rect2, color: Color) -> void:
	if _dark == null:
		breath(c, Rect2(-9, -9, 1, 1), 0)
	c.draw_texture_rect(_dark, r, false, color)


## 1st, 2nd, 3rd, 4th
static func nth(n: int) -> String:
	var k := n % 100
	return str(n) + ("th" if k > 10 and k < 14 else ["th", "st", "nd", "rd", "th", "th", "th", "th", "th", "th"][n % 10])


const _COUNT := ["Nobody", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven"]


static func count(n: int) -> String:
	return _COUNT[n] if n < _COUNT.size() else str(n)


## a button as it shines: green to go on, blue for everything else
static var GO: Array:
	get: return [hue(Color("#2f8f57"), Color("#ffe08a")), hue(Color("#125f34"), Color("#f0b429")), hue(Color("#0a3f22"), Color("#c98a10")), hue(Color("#7cc79a"), Color("#fff0c0"))]
static var BLUE: Array:
	get: return [hue(Color("#5f8fb5"), Color("#5a6270")), hue(Color("#2b587f"), Color("#363c47")), hue(Color("#1a3a59"), Color("#22262e")), hue(Color("#a9c6dd"), Color("#8c95a3"))]
static func gloss(c: CanvasItem, r: Rect2, tone_: Array, down := false, radius := 5.0) -> void:
	var k := .82 if down else 1.0
	var t: Array = tone_.map(func(q): return Color(q.r * k, q.g * k, q.b * k))
	var h := r.size.y * .5
	box(c, r.grow(1.6), Color("#0a0e14"), radius + 1.4)
	fade(c, Rect2(r.position, Vector2(r.size.x, h)), t[0], t[1].lerp(t[0], .35), radius, false, 3)
	fade(c, Rect2(r.position.x, r.position.y + h - .2, r.size.x, r.size.y - h + .2), t[1], t[2], radius, false, 12)
	c.draw_line(r.position + Vector2(radius, .8), r.position + Vector2(r.size.x - radius, .8), Color(t[3], .95), 1.3)
	ring(c, r, Color(t[3], .45), radius, .9)
	sheen(c, r)


## light that falls slanting on glass
static func sheen(c: CanvasItem, r: Rect2, strong := .10) -> void:
	var w := minf(r.size.x * .42, r.size.y * 2.2)
	var x := r.position.x + r.size.x * .56
	c.draw_polygon(PackedVector2Array([Vector2(x, r.position.y + 1), Vector2(minf(x + w, r.end.x - 3), r.position.y + 1), Vector2(minf(x + w * .55, r.end.x - 3), r.end.y - 1), Vector2(x - w * .45, r.end.y - 1)]), PackedColorArray([Color(1, 1, 1, strong), Color(1, 1, 1, strong * .2), Color(1, 1, 1, 0), Color(1, 1, 1, strong * .5)]))


## the blue ground of lists and pages, the stadium shines through a little
static func ground(c: CanvasItem, r: Rect2) -> void:
	fade(c, r, hue(Color(0.138, 0.238, 0.320), Color(0.201, 0.220, 0.248), .90), hue(Color(0.068, 0.107, 0.148), Color(0.127, 0.139, 0.157), .97))


## rating and position in one circle
static func badge(c: CanvasItem, at: Vector2, r: float, value: float, pos: int) -> void:
	var t := tone(pos)
	c.draw_circle(at, r, Color.WHITE, true, -1, true)
	c.draw_circle(at, r * .89, t.darkened(.42), true, -1, true)
	c.draw_circle(at + Vector2(0, -r * .10), r * .77, t.darkened(.22), true, -1, true)
	put(c, Footballer.POS[pos], at.x, at.y - r * .42, r * .42, Color.WHITE, bold(), 1)
	put(c, str(roundi(value)), at.x, at.y + r * .22, r * .80, Color.WHITE, head(), 1)


static func ring(c: CanvasItem, r: Rect2, color := EDGE, radius := 6.0, thick := 1.2) -> void:
	box(c, r, Color(0, 0, 0, 0), radius, color, thick)


## the colour of a man's line: keeper, defence, midfield, attack
static func tone(pos: int) -> Color:
	return TONE[0 if pos == 0 else 1 if pos <= 3 else 2 if pos <= 6 else 3]


## his rating on the colour of his line
static func rate(c: CanvasItem, r: Rect2, value: float, pos: int, size := 12.0, radius := 4.0, corners := ALL) -> void:
	fill(c, r, tone(pos), radius, corners)
	put(c, str(roundi(value)), r.get_center().x, r.get_center().y, size, Color("#221800") if pos == 0 else Color.WHITE, head(), 1)


## up to five stars from x to the right; half ones too. Gives the width
static func stars(c: CanvasItem, x: float, y: float, n: float, size := 11.0, align := 0) -> float:
	var step := size * 1.08
	var w := step * 5 - size * .08
	x -= w * .5 if align == 1 else w if align == 2 else 0.0
	var t := icon("star")
	var z := t.get_size()
	for k in 5:
		var r := Rect2(x + k * step, y - size * .5, size, size)
		var much := clampf(n - k, 0, 1)
		if much < 1:
			c.draw_texture_rect(t, r, false, Color(CHALK, .2))
		if much > 0:
			much = 1.0 if much > .99 else .5
			c.draw_texture_rect_region(t, Rect2(r.position, Vector2(size * much, size)), Rect2(0, 0, z.x * much, z.y), LAMP)
	return w


static func club_stars(level: float) -> float:
	return clampf(roundf((level - 61) / 5.0 * 2) / 2, .5, 5)


static func man_stars(rating: float) -> float:
	return clampf(roundf((rating - 60) / 6.0 * 2) / 2, .5, 5)


## how he is in form: up green, level yellow, down red
static func form(c: CanvasItem, at: Vector2, f: float, size := 9.0, pale := 1.0) -> void:
	var k := 0 if f > .75 else 1 if f > .25 else 2 if f > -.25 else 3 if f > -.75 else 4
	c.draw_set_transform(at, PI * .25 * k)
	c.draw_texture_rect(icon("arrow"), Rect2(-size * .5, -size * .5, size, size), false, Color([FIT, Color("#a8d84a"), LAMP, Color("#ff9a3e"), FLARE][k], pale))
	c.draw_set_transform(Vector2.ZERO)


static var _flags := {}


static func flag(c: CanvasItem, land: String, x: float, y: float, w := 16.0) -> void:
	if _flags.is_empty():
		_flags = JSON.parse_string(FileAccess.get_file_as_string("res://data/flags.json"))
		_flags.sheet = load("res://ui/flags.webp")
	var k: int = _flags.at.get(land, -1)
	if k < 0:
		return
	var z := Vector2(_flags.w, _flags.h)
	var n := int(_flags.cols)
	@warning_ignore("integer_division")
	var from := Rect2(Vector2(k % n, k / n) * z + Vector2(.5, .5), z - Vector2.ONE)
	var r := Rect2(x, y - w * .375, w, w * .75)
	var s: Vector2 = _flags.sheet.get_size()
	picture(c, _flags.sheet, r, w * .1, Rect2(from.position / s, from.size / s))


## a man's face on a card. While the photograph is not there yet: the shape of a head
static func face(c: CanvasItem, r: Rect2, p: Footballer, back := Color(0.470, 0.550, 0.670, .35), radius := 4.0, corners := ALL) -> void:
	if back.a > 0:
		fade(c, r, back, Color(back.darkened(.55), back.a * 1.4), radius, false, corners)
	var t := Studio.face(p)
	if t:
		picture(c, t, r, radius, Rect2(0, 0, 1, 1), Color.WHITE, corners)
	else:
		picture(c, icon("head"), r.grow(-r.size.x * .1), 0, Rect2(0, 0, 1, 1), Color(CHALK, .12))


## a small shirt in the colours of the club
static func shirt(c: CanvasItem, club: Club, at: Vector2, size: float, _away := false) -> void:
	Crest.paint(c, club, at, size * 1.18)


## his whole name, or "C. Kostoulas" where there is no room for it
static func called(p: Footballer, wide: float, size: float, f: Font = null) -> String:
	if width(p.name, size, f) <= wide or not p.name.contains(" "):
		return p.name
	return "%s. %s" % [p.name.left(1), p.last()]


static func nation(w: World, p: Footballer) -> String:
	return w.nations[p.nation]


const _ODD := "àáâãäåāăąçćčďđèéêëēėęěğìíîïīįıķłñńňòóôõöøōőŕřśšşșťţțùúûüūůűųýÿźżžßæœðþ"
const _EVEN := ["a", "a", "a", "a", "a", "a", "a", "a", "a", "c", "c", "c", "d", "d", "e", "e", "e", "e", "e", "e", "e", "e", "g", "i", "i", "i", "i", "i", "i", "i", "k", "l", "n", "n", "n", "o", "o", "o", "o", "o", "o", "o", "o", "r", "r", "s", "s", "s", "s", "t", "t", "t", "u", "u", "u", "u", "u", "u", "u", "u", "y", "y", "z", "z", "z", "ss", "ae", "oe", "d", "th"]
static var _plain := {}


## how a name sounds more than how it is written: Christiano, Kristiano and Cristiano are one man, Mohammed and Muhamed as well
static func bare(s: String) -> String:
	var t := plain(s.strip_edges())
	for q in [["ch", "k"], ["ck", "k"], ["ph", "f"], ["th", "t"], ["gh", "g"], ["c", "k"], ["q", "k"], ["y", "i"], ["z", "s"], ["w", "v"], ["ou", "u"], ["oo", "u"], ["ee", "i"], ["j", "i"], ["h", ""], ["-", " "], ["'", ""], [".", " "]]:
		t = t.replace(q[0], q[1])
	var out := ""
	for ch in t:
		if out == "" or out[-1] != ch:                                       # double letters count once
			out += ch
	return out


static var _bares := {}


## every word he has written is the beginning of a word of the name, in any order; from five letters on one letter may be wrong
static func found(name_: String, words: String) -> bool:
	if not _bares.has(name_):
		_bares[name_] = bare(name_).split(" ", false)
	var parts: PackedStringArray = _bares[name_]
	if words.length() > 4 and "".join(parts).contains(words.replace(" ", "")):  # written in one word: debruyne
		return true
	for w in words.split(" ", false):
		var ok := false
		for p in parts:
			if p.begins_with(w) or w.length() > 3 and p.contains(w) or w.length() > 4 and absi(p.length() - w.length()) < 2 and _nearly(p, w):
				ok = true
				break
		if not ok:
			return false
	return true


static func _nearly(a: String, b: String) -> bool:
	var i := 0
	while i < mini(a.length(), b.length()) and a[i] == b[i]:
		i += 1
	return a.substr(i + 1) == b.substr(i + 1) or a.substr(i) == b.substr(i + 1) or a.substr(i + 1) == b.substr(i)


## small letters without signs: Ødegaard is found with odegaard
static func plain(s: String) -> String:
	if _plain.has(s):
		return _plain[s]
	var t := s.to_lower()
	for i in t.length():
		if t.unicode_at(i) > 127:
			var out := ""
			for ch in t:
				var k := _ODD.find(ch)
				out += _EVEN[k] if k >= 0 else ch
			t = out
			break
	_plain[s] = t
	return t
