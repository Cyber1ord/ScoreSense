class_name MovesBoard extends Control
## A small pitch that shows what a tactical option does: yellow men are his own, red ones the others. They run there, wait a moment and start again.
const OWN := Color("#ffd84a")
const THEM := Color("#e2574f")
const L := 105.0
const B := 68.0
const RUN := 1.5                                                             # seconds of running, then they stand still for a while
const LOOP := 3.4
## keeper, right back, two centre backs, left back, the man in front of them, two in midfield, right wing, striker, left wing
const UP0 := [[8, 34], [38, 60], [30, 43], [30, 25], [38, 8], [44, 34], [52, 48], [52, 20], [68, 60], [73, 36], [68, 8]]
const UP1 := [[14, 34], [60, 62], [46, 43], [46, 25], [60, 6], [58, 34], [72, 47], [72, 21], [88, 56], [91, 37], [88, 12]]
const WALL := [[101, 34], [82, 55], [84, 42], [84, 27], [82, 13], [74, 46], [72, 34], [74, 22], [55, 52], [50, 34], [55, 16]]
const BACK := [[5, 34], [23, 53], [21, 41], [21, 27], [23, 15], [31, 34], [35, 46], [35, 22], [46, 55], [50, 34], [46, 13]]
const COME := [[99, 34], [66, 60], [76, 43], [76, 25], [66, 8], [60, 34], [52, 48], [50, 21], [34, 60], [30, 35], [34, 8]]
var kind := 0
var way := 0
var t := 0.0
var own := []                                                                # [from, to] for each man
var them := []
var ball := []                                                               # where it goes: points
var zone := Rect2()
var line := []                                                               # the offside line: from, to


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func show_(k: int, w: int) -> void:
	kind = k
	way = w
	t = 0
	_lay()
	queue_redraw()


func _pairs(a: Array, b: Array) -> Array:
	return range(11).map(func(i): return [Vector2(a[i][0], a[i][1]), Vector2(b[i][0], b[i][1])])


func _lay() -> void:
	zone = Rect2()
	line = []
	own = _pairs(UP0, UP1)
	them = _pairs(WALL, WALL)
	ball = [Vector2(46, 34), Vector2(60, 34)]
	match kind:
		Plan.FREEDOM:
			if way == 1:                                                     # the winger goes inside, the man from midfield takes his place
				own[8][1] = Vector2(74, 42)
				own[6][1] = Vector2(89, 60)
				own[9][1] = Vector2(86, 14)
				own[10][1] = Vector2(90, 34)
		Plan.RANGE:
			own[5] = [Vector2(48, 34), Vector2(50, 34)]
			ball = [Vector2(51, 34), Vector2(52, 34)]
			var r: float = [14.0, 8.5, 22.0][way]
			var g := [[6, .75], [7, -.75], [1, 1.75], [4, -1.75]]
			for q: Array in g:
				own[q[0]][1] = Vector2(51, 34) + Vector2.from_angle(q[1]) * r
			zone = Rect2(51 - r, 34 - r, r * 2, r * 2)
		Plan.FORWARDS:
			var stay: Array = [[5, 1], [1, 4, 5, 6, 7], []][way]
			for i: int in stay:
				own[i][1] = own[i][0] + Vector2(3, 0)
			if way == 0:
				own[4][1] = Vector2(46, 9)
			if way == 2:
				own[5][1] = Vector2(68, 34)
				own[1][1] = Vector2(80, 63)
				own[4][1] = Vector2(80, 5)
				zone = Rect2(50, 12, 16, 44)
			elif way == 1:
				zone = Rect2(76, 20, 24, 30)
			ball = [Vector2(53, 22), Vector2(84, 57)]
		Plan.CORNERS:
			own = _pairs([[8, 34], [56, 50], [94, 38], [93, 27], [58, 20], [80, 34], [90, 17], [84, 27], [104, 1], [97, 33], [92, 44]], [[8, 34], [56, 50], [99, 39], [98, 31], [58, 20], [80, 34], [90, 17], [88, 29], [104, 1], [100, 34], [97, 44]])
			them = _pairs([[104, 34], [96, 40], [95, 29], [97, 35], [94, 45], [91, 32], [87, 26], [101, 27], [90, 22], [84, 38], [60, 34]], [[104, 34], [99, 41], [98, 33], [99, 36], [97, 46], [94, 32], [89, 25], [101, 27], [92, 20], [84, 38], [60, 34]])
			if way == 0:
				ball = [Vector2(105, 0), Vector2(99, 34)]
				own[6][1] = Vector2(94, 25)
			else:
				own[6] = [Vector2(94, 14), Vector2(95, 11)]
				own[8][1] = Vector2(100, 8)
				ball = [Vector2(105, 0), Vector2(95, 11), Vector2(98, 32)]
		_:
			own = _pairs(BACK, BACK)
			them = _pairs(COME, COME)
			ball = [Vector2(60, 34), Vector2(60, 34)]
	match kind:
		Plan.WIN:
			if way == 1:
				zone = Rect2(26, 20, 34, 28)
				ball = [Vector2(48, 9), Vector2(47, 33)]
				for i in range(1, 11):
					own[i][1].y = lerpf(34, own[i][0].y, .70)
				own[5][1] = Vector2(42, 34)
				own[7][1] = Vector2(43, 28)
			elif way == 2:
				ball = [Vector2(47, 34), Vector2(44, 60)]
				zone = Rect2(26, 52, 34, 15)
				for i in range(1, 11):
					own[i][1].y = clampf(lerpf(34, own[i][0].y, 1.16) + 3, 3, 65)
				own[1][1] = Vector2(37, 61)
				own[8][1] = Vector2(47, 63)
				own[6][1] = Vector2(40, 54)
			else:
				own[9][1] = Vector2(55, 34)
		-1:                                                                  # the back line
			var to: float = [13.0, 23.0, 36.0][way]
			for i in range(1, 11):
				own[i][0].x += 0
				own[i][1].x = own[i][0].x + (to - 22) * (1.0 if i < 5 else .55)
			for i in [8, 9, 10]:
				them[i][1].x = to + (8 if i != 9 else 2)
			line = [22.0, to - 1.6]
			if way == 2:
				zone = Rect2(14, 14, 19, 40)
			elif way == 0:
				zone = Rect2(16, 18, 17, 32)
		Plan.TIGHT:
			var k: float = [1.0, .66, 1.42][way]
			for i in range(1, 11):
				own[i][1] = Vector2(22 + (own[i][0].x - 22) * k, 34 + (own[i][0].y - 34) * (1 + (k - 1) * .75))
			var x := 22 + 30 * k
			zone = Rect2(19, 34 - 23 * (1 + (k - 1) * .75), x - 17, 46 * (1 + (k - 1) * .75))
		Plan.BACKS:
			ball = [Vector2(58, 21), Vector2(38, 21)]
			them[7] = [Vector2(59, 21), Vector2(39, 21)]
			own[8][1] = [Vector2(40, 54), Vector2(60, 57), Vector2(29, 50)][way]
			own[10][1] = [Vector2(40, 14), Vector2(60, 11), Vector2(29, 14)][way]
			own[9][1] = [Vector2(48, 34), Vector2(66, 34), Vector2(36, 34)][way]
			zone = Rect2(12, 8, 27, 52) if way == 2 else Rect2(38, 8, 20, 52) if way == 1 else Rect2()
		Plan.TRAP:
			ball = [Vector2(56, 34), Vector2(56, 34), Vector2(24, 36)]
			them[5] = [Vector2(58, 34), Vector2(58, 34)]
			them[9] = [Vector2(28, 38), Vector2(18, 37)]
			var to := 30.0 if way == 1 else 15.0
			for i in range(1, 5):
				own[i][0].x = 24
				own[i][1].x = to
			line = [22.4, to - 1.6]


func _process(dt: float) -> void:
	if is_visible_in_tree():
		t = fmod(t + dt, LOOP)
		queue_redraw()


func _spot(v: Vector2) -> Vector2:
	return Vector2(8 + v.x / L * (size.x - 16), 6 + v.y / B * (size.y - 12))


func _draw() -> void:
	for k in 10:
		draw_rect(Rect2(size.x * k / 10.0, 0, size.x / 10.0 + .5, size.y), Color("#4a9843") if k % 2 == 0 else Color("#3f8a3b"))
	if zone.size.x > 0:
		var a := _spot(zone.position)
		var b := _spot(zone.end)
		Look.box(self, Rect2(a, b - a), Color(OWN, .20) if kind != Plan.FORWARDS or way == 1 else Color(THEM, .26), 5)
	var ink := Color("#dfeadb")
	draw_rect(Rect2(_spot(Vector2.ZERO), _spot(Vector2(L, B)) - _spot(Vector2.ZERO)), ink, false, 1.4)
	draw_line(_spot(Vector2(L / 2, 0)), _spot(Vector2(L / 2, B)), ink, 1.4)
	draw_arc(_spot(Vector2(L / 2, B / 2)), 9.15 / L * (size.x - 16), 0, TAU, 48, ink, 1.4, true)
	for x: float in [0.0, L - 16.5]:
		draw_rect(Rect2(_spot(Vector2(x, 13.8)), _spot(Vector2(x + 16.5, 54.2)) - _spot(Vector2(x, 13.8))), ink, false, 1.4)
	var u := clampf(t / RUN, 0, 1)
	u = u * u * (3 - 2 * u)
	for q: Array in own:                                                     # the runs worth looking at
		if q[0].distance_to(q[1]) > 7:
			_arrow(_spot(q[0]), _spot(q[1]))
	if line.size():
		var x: float = lerpf(line[0], line[1], u)
		for k in 17:
			draw_line(_spot(Vector2(x, k * 4)), _spot(Vector2(x, k * 4 + 2.2)), Color.WHITE, 1.8)
	for q: Array in them:
		_man(_spot(q[0].lerp(q[1], u)), THEM if q != them[0] else Color("#c98bff"))
	for i in own.size():
		_man(_spot(own[i][0].lerp(own[i][1], u)), OWN if i else Color("#7fd4ff"))
	var n := ball.size() - 1
	var at := minf(clampf(t / (RUN * (1.0 if n < 2 else 1.25)), 0, 1) * n, n - .0001)
	var here := _spot(ball[int(at)].lerp(ball[int(at) + 1], at - int(at))) + Vector2(4, 4)
	draw_circle(here, 3.6, Color("#10161a"), true, -1, true)
	draw_circle(here, 2.8, Color.WHITE, true, -1, true)


func _man(at: Vector2, c: Color) -> void:
	draw_circle(at + Vector2(0, 1.2), 6.2, Color(0, 0, 0, .28), true, -1, true)
	draw_circle(at, 5.9, Color("#0c1a12"), true, -1, true)
	draw_circle(at, 4.9, c, true, -1, true)


func _arrow(a: Vector2, b: Vector2) -> void:
	var d := (b - a).normalized()
	a += d * 7
	b -= d * 8
	if (b - a).dot(d) < 5:
		return
	draw_line(a, b - d * 3, Color(OWN, .75), 1.8, true)
	draw_colored_polygon(PackedVector2Array([b + d * 2, b - d * 5 + d.orthogonal() * 3.6, b - d * 5 - d.orthogonal() * 3.6]), Color(OWN, .95))
