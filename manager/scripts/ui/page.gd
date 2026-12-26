class_name Page extends Control
## What all pages have in common. The shell (Game) shows one at a time.
var g: Game
var title := ""


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## comes to the front; what = anything the page before wants to say
func open(_what = null) -> void:
	pass


## something has changed
func fresh() -> void:
	queue_redraw()


## what the big button in the corner says: [first line, second line]
func arc() -> Array:
	return g.day_button()


func arc_tapped() -> void:
	g.day_tapped()


## where the green button lies, or a box without size: there is none
func go_box() -> Rect2:
	return Rect2(wide() - 14 - 158, high() - 14 - 46, 158, 46)


## the words in the head of the page
func head() -> String:
	return title


## how dark the picture behind is: [left, middle, right]
func veil() -> Array:
	return [.35, .35, .35]


## is the picture behind far out of focus?
func soft() -> bool:
	return false


func add(c: Control) -> Control:
	add_child(c)
	return c


func high() -> float:
	return size.y if size.y > 0 else 392.0


func wide() -> float:
	return size.x if size.x > 0 else 850.0
