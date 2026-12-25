class_name PlaySheet extends Sheet
## How the team should play: five sliders, or one of six ways that are known to work together.
const WAYS := [["Balanced", [.5, .5, .5, .5, .5]], ["High press", [.62, .80, .58, .50, .66]], ["Counter-attack", [.36, .42, .74, .56, .34]], ["Keep the ball", [.55, .58, .28, .46, .58]], ["Down the wings", [.60, .50, .58, .82, .52]], ["Sit deep", [.20, .35, .42, .40, .20]]]
var page: Page
var sliders: Array[Slide] = []
var ways: Array[Tap] = []
var was := PackedFloat32Array()
var calls := Calls.new()


func about(p: Page) -> PlaySheet:
	page = p
	return self


func build() -> void:
	title = "Style of play"
	centre(560, 356)
	was = page.numbers()
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	var x := box.position.x + 18
	for w: Array in WAYS:
		var t := add(Tap.new(w[0], "line", 11.5)) as Tap
		t.pad = 8
		t.at(x, box.position.y + 44, t.wide(), 28)
		x += t.wide() + 6
		t.tapped.connect(func():
			for k in 5:
				page.plan().v[k] = w[1][k]
			_moved())
		ways.append(t)
	for k in 5:
		var s := add(Slide.new(page.plan().v[k])) as Slide
		s.at(box.position.x + 190, box.position.y + 96 + k * 29, 220, 29)
		s.reach = 0
		s.moved.connect(func(v: float):
			page.plan().v[k] = v
			_moved())
		sliders.append(s)
	calls.plan = page.plan()
	calls.position = Vector2(box.position.x + 18, box.position.y + 250)
	calls.size = Vector2(box.size.x - 36, 46)
	add(calls)
	calls.chosen.connect(func(k: int, way: int):
		page.plan().calls[k] = way
		calls.queue_redraw()
		_moved())
	_moved()


func _moved() -> void:
	var v: PackedFloat32Array = page.plan().v
	for k in 5:
		sliders[k].put_value(v[k])
	for i in WAYS.size():
		var same := true
		for k in 5:
			same = same and absf(v[k] - WAYS[i][1][k]) < .02
		ways[i].kind = "full" if same else "line"
		ways[i].queue_redraw()
	page.changed()
	queue_redraw()


func draw_inside() -> void:
	var x := box.position.x
	for k in 5:
		var y := box.position.y + 96 + k * 29
		Look.put(self, Plan.SLIDERS[k][0], x + 18, y, 13, Look.CHALK, Look.semi())
		Look.put(self, Plan.SLIDERS[k][1], x + 180, y, 11.5, Look.HAZE, null, 2)
		Look.put(self, Plan.SLIDERS[k][2], x + 420, y, 11.5, Look.HAZE)
	var now: PackedFloat32Array = page.numbers()
	var w := (box.size.x - 36 - 24) / 4.0
	for i in 4:
		var k: int = [0, 1, 2, 5][i]
		var b := Rect2(x + 18 + i * (w + 8), box.end.y - 46, w, 32)
		Look.box(self, b, Color(Look.CHALK, .08), 5)
		Look.put(self, ["Attack", "Midfield", "Defence", "Energy used"][i], b.position.x + 10, b.get_center().y, 11.5, Look.HAZE)
		var d := roundi(now[k]) - roundi(was[k])
		Look.put(self, str(roundi(now[k])), b.end.x - 10, b.get_center().y, 18, Look.CHALK if d == 0 else Look.FIT if (d > 0) != (i == 3) else Look.FLARE, Look.head(), 2)
