class_name SkillBars extends Control
## Whenever a special skill does something, a bar slides in from the side of that team: who, which skill, its level, how often today.
## At the kick-off both elevens' values stand above them for a while.
var p: Page
var rows := [[], []]                                                         # for each side: {who, skill, n, level, energy, t}
var wait := [[], []]
var worth := [0, 0]
var box_t := -1.0
var fine := [0.0, 0.0]                                                       # a sound now and then, not for every bar
const STAY := 4.2
const MOST := 3
const HIGH := 27.0


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func clear() -> void:
	rows = [[], []]
	wait = [[], []]
	box_t = -1


func begin() -> void:
	for k in 2:
		worth[k] = roundi(Plan.one(p.live.c.sides[k].power))
	box_t = 0


func add_(side: int, who: Footballer, skill: int, n: int, energy: float) -> void:
	for q: Dictionary in rows[side] + wait[side]:                            # the same man and skill again: only the count goes up
		if q.who == who and q.skill == skill:
			q.n = n
			q.t = minf(q.t, .5)
			return
	wait[side].append({"who": who, "skill": skill, "n": n, "level": who.level(skill), "energy": energy, "t": 0.0})
	if wait[side].size() > 6:                                                # too many at once: the oldest are only counted
		wait[side].remove_at(0)


func tick(dt: float) -> void:
	if box_t >= 0:
		box_t += dt
		if box_t > 8:
			box_t = -1
	for k in 2:
		for q: Dictionary in rows[k]:
			q.t += dt * (1.6 if wait[k].size() > 1 else 1.0)
		rows[k] = rows[k].filter(func(q): return q.t < STAY)
		if rows[k].size() < MOST and not wait[k].is_empty() and (rows[k].is_empty() or rows[k][-1].t > .22):
			rows[k].append(wait[k].pop_front())
			if k == p.live.mine:
				Beep.play("skill", -4.0)
	var some_: bool = box_t >= 0 or not rows[0].is_empty() or not rows[1].is_empty()
	if some_ or _drew:                                                       # nothing there: nothing to draw again
		queue_redraw()
	_drew = some_


var _drew := false


func _draw() -> void:
	if p.live == null or p.live.pens:
		return
	for k in 2:
		var left := k == 0
		var y := 46.0
		if box_t >= 0:
			var e := _ease(clampf(box_t / .4, 0, 1)) * clampf((8 - box_t) * 3, 0, 1)
			var r := Rect2(14 if left else size.x - 14 - 62, y, 62, 34)
			r.position.x += (-90 if left else 90) * (1 - e)
			Look.box(self, r, Color(0, 0, 0, .82), 4)
			Look.box(self, Rect2(r.position.x if left else r.end.x - 4, r.position.y, 4, r.size.y), Color(p.clubs[k].crowd[0]), 2)
			Look.put(self, str(worth[k]), r.get_center().x, y + 12.5, 19, Look.CHALK, Look.heavy(), 1)
			Look.put(self, "eleven", r.get_center().x, y + 27, 8.8, Look.HAZE, Look.semi(), 1)
			y += 39
		for q: Dictionary in rows[k]:
			var e := _ease(clampf(q.t / .28, 0, 1)) * clampf((STAY - q.t) * 4, 0, 1)
			var name_: String = "%s, %s" % [q.who.last(), Footballer.KNACKS[q.skill][0].to_lower()]
			var w := minf(Look.width(name_, 11.8, Look.semi()), 190) + 18
			var full := w + 66
			var x0 := 14 - (1 - e) * (full + 40) if left else size.x - 14 - full + (1 - e) * (full + 40)
			var sign_ := Rect2(x0 if left else x0 + full - 30, y, 30, HIGH - 3)
			var bar := Rect2(x0 + 32 if left else x0 + 34, y, w, HIGH - 3)
			var count := Rect2(bar.end.x if left else x0, y, 34, HIGH - 3)
			Look.box(self, bar.merge(count), Color(.02, .03, .045, .80 * e), 3)
			Look.fade(self, sign_, Color("#ffd45e") if q.level >= 5 else Color("#4fb3ea"), Color("#c98a12") if q.level >= 5 else Color("#1c6aa5"), 3)
			var ink := Color("#2a1c00") if q.level >= 5 else Color.WHITE
			Look.put(self, "Lv", sign_.position.x + 9.5, sign_.get_center().y + 1, 7.8, ink, Look.bold(), 1)
			Look.put(self, str(q.level), sign_.position.x + 20.5, sign_.get_center().y, 13.5, ink, Look.head(), 1)
			Look.put(self, name_, bar.position.x + 9, bar.get_center().y - .4, 11.8, Look.CHALK, Look.semi(), 0, w - 12)
			var pop := 1.0 + .5 * maxf(0, 1 - absf(q.t - .45) * 5)
			Look.put(self, "×%d" % q.n, count.get_center().x, count.get_center().y, 13 * pop, Look.LAMP, Look.head(), 1)
			y += HIGH


func _ease(t: float) -> float:
	return 1 - pow(1 - t, 3)
