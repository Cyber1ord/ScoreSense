class_name HalfBoard extends Control
## Half time in the dressing room: the score, the numbers, and what he tells them. Then the second half.
var p: Page                                                                  # the match page
var pic := Ground.new()
var front := Control.new()
var tools: Array[Tap] = []
var said_ := -1
var came := 0.0
var drunk := false
const X := 566.0


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	pic.soft = true
	add_child(pic)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add_child(front)
	for t: String in ["Change a man", "Line-up", "All numbers", "Drinks: +10 energy", "Highlights"]:
		var q := Tap.new(t, "dark", 12)
		add_child(q)
		tools.append(q)


func of(page: Page) -> HalfBoard:
	p = page
	tools[0].tapped.connect(func(): p.g.sheet(MenSheet.new().about(p.live, p.g.fresh_arc)))
	tools[1].tapped.connect(p.show_board)
	tools[2].tapped.connect(func(): p.g.sheet(StatsSheet.new().about(p.live.c.sides[0].club, p.live.c.sides[1].club, p.live.numbers())))
	tools[4].sign_ = "ball"
	tools[4].tapped.connect(p.watch)
	tools[3].sign_ = "pack"
	tools[3].tapped.connect(func():
		var why := p.g.c.drink(p.live.c, p.live.mine)
		p.g.say(why if why else "They drink and catch their breath")
		if why == "":
			drunk = true
			p.live.legs()
		fresh())
	return self


func fresh() -> void:
	size = p.size
	pic.position = Vector2(-60, 0)
	pic.size = Vector2(size.x + 120, size.y)
	pic.modulate = Color(0.270, 0.290, 0.350)
	front.size = size
	var x := 26.0
	tools[4].visible = not p.clips.is_empty()
	for t in tools:
		t.pad = 10
		if not t.visible:
			continue
		t.at(x, size.y - 46, t.wide(), 32)
		x += t.wide() + 8
	tools[3].off = drunk or p.g.c.stars < Career.CARE.drink[0]
	front.queue_redraw()


func _process(dt: float) -> void:
	if visible and came < 2:
		came += dt
		front.queue_redraw()


func spot(k: int) -> Rect2:
	return Rect2(X, 66 + k * 66, size.x - X - 16, 60)


func _gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
		accept_event()
		for k in 3:
			if said_ < 0 and spot(k).has_point(e.position):
				said_ = k
				p.g.say(p.g.c.half_words(k, p.live.c, p.live.mine))
				front.queue_redraw()


func _front() -> void:
	var l: LiveMatch = p.live
	var s := {"home": l.c.sides[0].club, "away": l.c.sides[1].club, "score": [l.score.x, l.score.y], "goals": p.goals_, "stats": l.numbers()}
	front.draw_rect(Rect2(-60, 0, size.x + 120, size.y), Color(Look.NIGHT, .52))
	var mid := 284.0
	var t := clampf(came / .35, 0, 1)
	var late := l.c.normal > 0
	Look.put(front, "%s, %s" % ["After 90 minutes" if late else "Half time", p.where_], mid, 27, 12.4, Look.CHALK, Look.semi(), 1)
	var low := Result.board(front, s, mid, 46, 520, 1 - pow(1 - t, 3))
	Result.numbers(front, s, mid, maxf(low + 14, size.y - 186), came - .25, 166, 25)
	Look.put(front, "Costs %d points. You have %d" % [Career.CARE.drink[0], p.g.c.stars] if not drunk else "Your eleven has 10 more energy", tools[3].position.x, size.y - 56, 11, Look.HAZE)
	Look.put(front, "What do you tell them?", X, 44, 19, Look.CHALK, Look.head())
	var d: int = l.score.x - l.score.y if l.mine == 0 else l.score.y - l.score.x
	for k in 3:
		var r := spot(k)
		var on := said_ == k
		var al := 1.0 if said_ < 0 or on else .38
		Look.fade(front, r, Color(Skinned.main, al) if on else Look.hue(Color(0.200, 0.270, 0.326), Color(0.220, 0.233, 0.253), .96 * al), Color(Skinned.main.darkened(.35), al) if on else Look.hue(Color(0.117, 0.165, 0.204), Color(0.136, 0.145, 0.158), .96 * al), 7)
		Look.ring(front, r, Look.CHALK if on else Color(Look.CHALK, .20 * al), 7, 2.4 if on else 1.2)
		var ink := Skinned.ink if on else Look.CHALK
		Look.put(front, Career.HALF[k][0], r.position.x + 13, r.position.y + 17, 14.5, Color(ink, al), Look.head())
		Look.lines(front, Career.half_effect(k, d), r.position.x + 13, r.position.y + 35, r.size.x - 22, 10.8, Color(ink, .85 * al))
