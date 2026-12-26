class_name Sheet extends Control
## Something that lies on top of the page: a question, an offer, a list. A press beside it puts it away.
var g: Game
var box := Rect2(200, 60, 450, 260)
var paper := false                                                           # chalk with dark letters, or the night with chalk letters
var title := ""


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP


## children are put here
func build() -> void:
	pass


func centre(w: float, h: float) -> void:
	box = Rect2((size.x - w) * .5, maxf(8, (size.y - h) * .5), w, h)


func ink() -> Color:
	return Look.INK if paper else Look.CHALK


func pale() -> Color:
	return Color(Look.INK, .68) if paper else Look.HAZE


func add(c: Control) -> Control:
	add_child(c)
	return c


func close() -> void:
	queue_free()
	g.fresh()


## another sheet in place of this one
func instead(s: Sheet) -> void:
	queue_free()
	g.sheet(s)


func _draw() -> void:
	draw_rect(Rect2(-60, 0, size.x + 120, size.y), Look.hue(Color(0.030, 0.040, 0.052), Color(0.047, 0.050, 0.055), .62))
	draw_box()
	if title:
		Look.put(self, title, box.position.x + 18, box.position.y + 24, 19, ink(), Look.head(), 0, box.size.x - 60)
	draw_inside()


func draw_box() -> void:
	if paper:
		Look.box(self, box, Look.PAPER, 7)
		return
	Look.fade(self, box, Look.hue(Color("#2f4d66"), Color("#41464f")), Look.hue(Color("#192a39"), Color("#24272c")), 7)
	Look.ring(self, box, Look.hue(Color("#7398b5"), Color("#828994")), 7, 1.2)


func draw_inside() -> void:
	pass


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT and not box.grow(6).has_point(e.position):
		accept_event()
		close()
