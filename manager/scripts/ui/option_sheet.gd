class_name OptionSheet extends Sheet
## One tactical option: a moving picture of what it does, and its two or three choices.
var kind := 0                                                                # a group of Plan.CALLS, or -1: the back line
var plan: Plan
var order := []
var board := MovesBoard.new()
var taps: Array[Tap] = []
var done := Callable()


func about(k: int, p: Plan, then := Callable()) -> OptionSheet:
	kind = k
	plan = p
	done = then
	order = OptionsSheet.order(k)
	return self


func build() -> void:
	title = OptionsSheet.name_(kind)
	centre(520, 366)
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	board.position = box.position + Vector2(68, 78)
	board.size = Vector2(384, 234)
	add(board)
	for w: int in order:
		var t := add(Tap.new(OptionsSheet.word(kind, w), "blue", 13)) as Tap
		var wide_ := (box.size.x - 28 - (order.size() - 1) * 8) / order.size()
		t.at(box.position.x + 14 + taps.size() * (wide_ + 8), box.end.y - 46, wide_, 36)
		t.tapped.connect(func(): _take(w))
		taps.append(t)
	_look()


func _take(w: int) -> void:
	if kind < 0:
		plan.v[4] = Plan.LINES[w]
	else:
		plan.calls[kind] = w
	_look()


func _look() -> void:
	var now_ := OptionsSheet.now_(plan, kind)
	for k in taps.size():
		taps[k].kind = "full" if order[k] == now_ else "blue"
		taps[k].queue_redraw()
	board.show_(kind, now_)
	queue_redraw()


func close() -> void:
	super()
	if done.is_valid():
		done.call()


func draw_inside() -> void:
	Look.lines(self, OptionsSheet.WORDS[kind][OptionsSheet.now_(plan, kind)], box.position.x + 18, box.position.y + 46, box.size.x - 36, 12, Look.HAZE, null, 1.25)
