class_name Look
## The colours, letters and small signs of all screens. Measures are those of the drawings: a phone held sideways is 850 wide and 392 high.
const NIGHT := Color("#0e1a2e")
const STAND := Color("#1b2b45")
const CHALK := Color("#eef1ea")
const HAZE := Color("#a9b8cb")
const LAMP := Color("#ffce54")
const FLARE := Color("#ff6f4e")
const FIT := Color("#62c863")
const LINE := Color(0.933, 0.945, 0.918, 0.2)
const THIN := Color(0.933, 0.945, 0.918, 0.12)
const PAPER := Color("#eef1ea")
const INK := Color("#12203a")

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
	return Color.WHITE if far(Color.WHITE, c) > far(Color("#12161c"), c) * .9 else Color("#12161c")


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


static func nation(w: World, p: Footballer) -> String:
	return w.nations[p.nation]


const _ODD := "àáâãäåāăąçćčďđèéêëēėęěğìíîïīįıķłñńňòóôõöøōőŕřśšşșťţțùúûüūůűųýÿźżžßæœðþ"
const _EVEN := ["a", "a", "a", "a", "a", "a", "a", "a", "a", "c", "c", "c", "d", "d", "e", "e", "e", "e", "e", "e", "e", "e", "g", "i", "i", "i", "i", "i", "i", "i", "k", "l", "n", "n", "n", "o", "o", "o", "o", "o", "o", "o", "o", "r", "r", "s", "s", "s", "s", "t", "t", "t", "u", "u", "u", "u", "u", "u", "u", "u", "y", "y", "z", "z", "z", "ss", "ae", "oe", "d", "th"]
static var _plain := {}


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
