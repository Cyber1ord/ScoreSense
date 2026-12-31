class_name PhotoSheet extends Sheet
## His own picture for a man: he moves it with the finger and makes it larger until the face sits in the square.
var who: Footballer
var im: Image
var shown: ImageTexture
var at := Vector2(.5, .38)
var near := 1.0
var _held := false


func about(p: Footballer, image: Image) -> PhotoSheet:
	who = p
	im = image
	var most := maxi(im.get_width(), im.get_height())
	if most > 1600:                                                          # a camera makes them far larger than a phone can use
		im.resize(maxi(1, im.get_width() * 1600 / most), maxi(1, im.get_height() * 1600 / most), Image.INTERPOLATE_LANCZOS)
	shown = ImageTexture.create_from_image(im)
	return self


func frame() -> Rect2:
	return Rect2(box.position.x + 18, box.position.y + 48, 236, 236)


func build() -> void:
	centre(520, 300)
	title = "Picture of %s" % who.last()
	add(Tap.new("Cancel", "bare").at(box.end.x - 84, box.position.y + 8, 70, 32)).tapped.connect(close)
	var x := frame().end.x + 20
	var y := box.end.y - 46
	add(Tap.new("Smaller", "blue").at(x, y - 44, 104, 34)).tapped.connect(func(): _zoom(1 / 1.18))
	add(Tap.new("Larger", "blue").at(x + 112, y - 44, 104, 34)).tapped.connect(func(): _zoom(1.18))
	add(Tap.new("Keep it", "go", 14).at(x, y, 216, 34)).tapped.connect(func():
		var ok := Photo.keep(who, Photo.cut(im, at, near))
		g.say("%s has your picture now" % who.last() if ok else "The picture could not be saved")
		close())


func _zoom(by: float) -> void:
	near = clampf(near * by, 1, 5)
	_stay()


## the middle never goes so far that something beside the picture is seen
func _stay() -> void:
	var r := Photo.square(im, at, near)
	at = (Vector2(r.position) + Vector2(r.size) * .5) / Vector2(im.get_size())
	queue_redraw()


func draw_inside() -> void:
	var f := frame()
	draw_texture_rect_region(shown, f, Rect2(Photo.square(im, at, near)))
	Look.ring(self, f, Look.CHALK, 4, 1.4)
	var x := f.end.x + 20
	Look.lines(self, "Move it with your finger until the face is in the middle.", x, f.position.y + 12, 214, 12.4, Look.CHALK, Look.semi())
	Look.lines(self, "It stays on this phone and is shown in the menus. On the pitch he keeps the look of the game.", x, f.position.y + 60, 214, 11.4, Look.HAZE)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		if e.pressed and frame().has_point(e.position):
			_held = true
			accept_event()
			return
		if not e.pressed and _held:
			_held = false
			accept_event()
			return
	if e is InputEventMouseMotion and _held:
		at -= e.relative / frame().size * Vector2(Photo.square(im, at, near).size) / Vector2(im.get_size())
		_stay()
		accept_event()
		return
	super(e)
