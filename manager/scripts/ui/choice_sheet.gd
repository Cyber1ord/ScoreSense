class_name ChoiceSheet extends Sheet
## One of several short answers.
var words: Array = []
var now := 0
var cols := 3
var then := Callable()


func about(t: String, w: Array, chosen: int, f: Callable, columns := 3) -> ChoiceSheet:
	title = t
	words = w
	now = chosen
	then = f
	cols = columns
	return self


func build() -> void:
	@warning_ignore("integer_division")
	var rows := (words.size() + cols - 1) / cols
	var w := 28.0 + cols * 128
	var step := 40.0 if rows <= 7 else 36.0
	centre(w, 54 + rows * step)
	for k in words.size():
		@warning_ignore("integer_division")
		var t := add(Tap.new(words[k], "full" if k == now else "line").at(box.position.x + 18 + (k % cols) * 128, box.position.y + 44 + (k / cols) * step, 120, 33 if step == 40 else 31)) as Tap
		t.tapped.connect(func():
			close()
			then.call(k))
