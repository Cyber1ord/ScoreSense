class_name FindSheet extends Sheet
## Looks for a player by his name.
var page: Page
var line := LineEdit.new()


func about(p: Page) -> FindSheet:
	page = p
	return self


func build() -> void:
	box = Rect2((size.x - 420) * .5, 22, 420, 104)                           # high up: the keyboard needs the lower half
	title = "Search for a name"
	line.placeholder_text = "Part of the name"
	line.text = page.letters
	line.position = box.position + Vector2(18, 48)
	line.size = Vector2(284, 38)
	FindSheet.dress(line)
	add(line)
	add(Tap.new("Search", "club").at(box.end.x - 106, box.position.y + 48, 88, 38)).tapped.connect(_go)
	if page.letters:
		add(Tap.new("Show all", "bare").at(box.end.x - 96, box.position.y + 8, 84, 32)).tapped.connect(func():
			line.text = ""
			_go())
	line.text_submitted.connect(func(_t): _go())
	line.grab_focus.call_deferred()


func _go() -> void:
	page.letters = Look.plain(line.text.strip_edges())
	close()
	page.search()


## a line to write in: dark letters on chalk
static func dress(l: LineEdit) -> void:
	l.add_theme_font_override("font", Look.semi())
	l.add_theme_font_size_override("font_size", 15)
	l.add_theme_color_override("font_color", Look.INK)
	l.add_theme_color_override("font_placeholder_color", Color(Look.INK, .45))
	l.add_theme_color_override("caret_color", Look.INK)
	for k in ["normal", "focus"]:
		var b := StyleBoxFlat.new()
		b.bg_color = Look.CHALK
		b.set_corner_radius_all(5)
		b.content_margin_left = 12
		l.add_theme_stylebox_override(k, b)
