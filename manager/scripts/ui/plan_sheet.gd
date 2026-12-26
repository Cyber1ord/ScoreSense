class_name PlanSheet extends Sheet
## Plan against plan during a match: who has the better answer now, why, and what the other manager has changed.
var live: LiveMatch
var some: Array = []


func about(l: LiveMatch) -> PlanSheet:
	live = l
	return self


func build() -> void:
	some = live.c.reasons(live.mine).slice(0, 5)
	centre(560, 190 + maxi(1, some.size()) * 25)
	title = "Your plan against theirs"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)


static func word(v: float) -> String:
	return "far ahead" if v > .45 else "ahead" if v > .12 else "level" if v > -.12 else "behind" if v > -.45 else "far behind"


func draw_inside() -> void:
	var x := box.position.x + 18
	var y := box.position.y + 62
	var w := box.size.x - 36
	var v := live.c.balance(live.mine)
	var r := Rect2(x, y, w, 9)
	Look.fade(self, Rect2(r.position, Vector2(w * .5, 9)), Look.FLARE, Look.LAMP, 4, true, 9)
	Look.fade(self, Rect2(r.position + Vector2(w * .5, 0), Vector2(w * .5, 9)), Look.LAMP, Look.FIT, 4, true, 6)
	draw_circle(Vector2(x + w * (.5 + v * .5), y + 4.5), 9, Look.CHALK, true, -1, true)
	Look.put(self, "Theirs is better", x, y + 24, 11, Look.HAZE)
	Look.put(self, "Your plan is %s" % PlanSheet.word(v), x + w * .5, y + 24, 12.6, Look.CHALK, Look.bold(), 1)
	Look.put(self, "Yours is better", x + w, y + 24, 11, Look.HAZE, null, 2)
	y += 54
	if some.is_empty():
		Look.put(self, "Neither plan hurts the other. Only the men decide.", x, y, 12.6)
	for q: Array in some:
		var good: bool = q[0] > 0
		draw_circle(Vector2(x + 8, y), 8, Look.FIT if good else Look.FLARE, true, -1, true)
		Look.put(self, "+" if good else "–", x + 8, y - .5, 13, Color.WHITE, Look.bold(), 1)
		Look.put(self, q[1], x + 26, y, 12.6, Look.CHALK, Look.semi(), 0, w - 30)
		y += 25
	Look.put(self, "They play: %s" % live.c.sides[1 - live.mine].plan.words(), x, box.end.y - 38, 12, Look.LAMP, Look.semi(), 0, w)
	Look.put(self, "Five buttons and three sliders change yours: at the lower edge and under Line-up, Style", x, box.end.y - 18, 11, Look.HAZE, null, 0, w)
