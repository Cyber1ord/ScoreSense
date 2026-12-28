extends Page
## The season is over: what it was for his club, who was the best of the league, and the eleven of the season.
var step_ := 0
var front := Control.new()
var cup := Trophy.new()
var man := Figure.new()
var paper := Confetti.new()
var back := Tap.new("", "bare")
var came := 0.0
const TITLES := [["best", "Player of the season", "dribble"], ["scorer", "Golden Boot", "shot"], ["maker", "Playmaker", "run"], ["young", "Best young player", "run"], ["keeper", "Golden Glove", "leap"]]


func _ready() -> void:
	add(cup)
	add(man)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)
	add(paper)
	add(back)
	back.sign_ = "back"
	back.tapped.connect(func():
		step_ = maxi(0, step_ - 1)
		came = 0
		g.fresh())


func soft() -> bool:
	return true


func veil() -> Array:
	return [.62, .42, .50] if step_ == 0 else [.84, .84, .84]


func open(_what = null) -> void:
	step_ = 0
	came = 0
	var s: Dictionary = g.c.gala
	if s.is_empty():
		return
	var kit: Array = g.c.club.home_kit
	var won: bool = s.what == "title"
	var two := [kit[0], kit[1] if Look.far(Color(kit[0]), Color(kit[1])) > .3 else "#ffffff"]
	if s.what == "cup":
		won = true
		cup.of("europe" if s.rank == 8 or s.rank in Cup.ABROAD else "cup", s.rank in [0, 3, 6, 7, 12, 14], two)
	elif won:
		cup.of("league", s.level > 1, two)
	if won or s.what == "up":
		paper.rain([Color(kit[0]), Color(kit[1]), Color("#f2f4ee")] if s.what == "up" else [Color(kit[0]), Color("#f0c84a"), Color("#f2f4ee")])
	if s.mine:
		man.wear(s.mine, g.c.w, kit if s.mine.pos else Kits.keeper(kit, g.c.club.away_kit, 0))
		man.clip = "joy" if won or s.what == "up" else "stand"
		man.smile = .95 if won or s.what == "up" else .0 if s.what == "down" else .4
		man.turn = -.8
		man.turn_to = -.2


func fresh() -> void:
	var h := high()
	var w := wide()
	var s: Dictionary = g.c.gala
	front.size = size
	paper.size = size
	var won: bool = s.get("what", "") in ["title", "cup"]
	cup.visible = step_ == 0 and won
	man.visible = step_ == 0 and s.get("mine") != null
	paper.modulate.a = 1.0 if step_ == 0 else 0.0
	cup.at(w - 398, 34, 190, h - 74)
	man.at(w - 236 if won else w - 330, 16, 240, h - 16)
	man.frame = Vector2(2.12 - (h - 16) / 200.0 * 1.06, 2.12)
	back.visible = step_ > 0
	back.at(16, 12, 40, 30)
	front.queue_redraw()
	super()


func _process(dt: float) -> void:
	if is_visible_in_tree() and came < 2.5:
		came += dt
		front.queue_redraw()


func arc() -> Array:
	if g.c.gala.get("what", "") == "cup":
		return ["Go on", Day.brief(g.c.w.day)]
	return [["Go on", "The awards"], ["Go on", "The eleven"], ["Go on", "Next season"]][step_]


func arc_tapped() -> void:
	if step_ < 2 and g.c.gala.get("what", "") != "cup":
		step_ += 1
		came = 0
		g.fresh()
		return
	g.c.gala = {}
	paper.visible = false
	g.save_game()
	g.go("office")


func _in(after: float) -> float:
	var t := clampf((came - after) / .4, 0, 1)
	return 1 - pow(1 - t, 3)


func _front() -> void:
	var s: Dictionary = g.c.gala
	if s.is_empty():
		return
	if s.what == "cup":
		_cup(s)
		return
	[_season, _best, _eleven][step_].call(s)
	for k in 3:
		var x := size.x * .5 - 23 + k * 14 + (10 if k > step_ else 0)
		Look.pill(front, Rect2(x, high() - 14, 18 if k == step_ else 8, 5), Look.CHALK if k == step_ else Color(Look.CHALK, .35))


func _name(s: Dictionary) -> String:
	var y := Day.year(s.day)
	return "Season %d/%02d" % [y - 1, y % 100] if Day.parts(s.day)[1] < 8 else "Season %d" % y


## "the Premier League", but "La Liga" and "Ligue 1"
static func the(name_: String) -> String:
	return name_ if name_.get_slice(" ", 0) in ["La", "LaLiga", "Ligue", "Serie", "Segunda", "Eliteserien", "Allsvenskan", "Superettan"] else "the " + name_


## a final has been won
func _cup(s: Dictionary) -> void:
	var h := high()
	var x := 34.0
	Look.fade(front, Rect2(-60, 0, 620, h), Color(Look.NIGHT, .82), Color(Look.NIGHT, 0), 0, true)
	Look.fade(front, Rect2(-60, h - 118, size.x + 120, 119), Color(Look.NIGHT, 0), Color(Look.NIGHT, .82))
	Look.put(front, "%s, %s" % [s.ground, Day.full(s.day)], x, 60, 13, Look.HAZE, Look.semi())
	var e := _in(.1)
	Look.put(front, "You go up!" if s.rank == 6 else "Winners!", x - 2, 106, 58, Color(Look.CHALK, e), Look.heavy())
	Look.lines(front, "%s win the %s%s" % [g.c.club.name, s.cup, " and play in %s next season" % the(s.to) if s.to else ""], x, 150, 400, 15.5, Color(Look.CHALK, e), Look.semi())
	var t := _in(.35)
	Look.put(front, "%d–%d" % s.score, x, 218, 34, Color(Look.LAMP, t), Look.head())
	Look.put(front, "against %s%s" % [s.other, ", %d–%d on penalties" % s.pens if s.how == 2 else ", after extra time" if s.how == 1 else ""], x + 78, 220, 13.5, Color(Look.CHALK, t))
	Look.put(front, "%s for the club, 150 points for you" % Money.text(s.money), x, 252, 13.4, Color(Look.LAMP, _in(.55)), Look.semi())
	if s.mine:
		var at := Vector2(size.x - 236, h - 62)
		Look.put(front, "Man of the final", at.x, at.y - 6, 11.6, Color(Look.HAZE, t), Look.semi())
		Look.put(front, s.mine.last(), at.x, at.y + 14, 19, Color(Look.CHALK, t), Look.head(), 0, 104)


func _season(s: Dictionary) -> void:
	var h := high()
	var x := 34.0
	Look.fade(front, Rect2(-60, 0, 620, h), Color(Look.NIGHT, .82), Color(Look.NIGHT, 0), 0, true)
	Look.fade(front, Rect2(-60, h - 118, size.x + 120, 119), Color(Look.NIGHT, 0), Color(Look.NIGHT, .82))
	Look.put(front, "%s, %s" % [_name(s), s.league], x, 33, 13, Look.HAZE, Look.semi())
	var big: String = {"title": "Champions!", "up": "You go up!", "play": "Play-offs!", "down": "You go down", "stay": "Place %d" % s.at}[s.what]
	var e := _in(.1)
	Look.put(front, big, x - 2, 78, 58, Color(Look.CHALK if s.what != "down" else Look.FLARE, e), Look.heavy())
	var line := ""
	match s.what:
		"title": line = "%s win %s%s" % [g.c.club.name, the(s.league), ", and go up to %s" % the(s.to) if s.to else ""]
		"play": line = "Place %d. Four clubs play for one more place in %s: two matches first, then the final" % [s.at, the(s.to) if s.to else "the league above"]
		"up": line = "Place %d: next season in %s" % [s.at, the(s.to) if s.to else "the league above"]
		"down": line = "Place %d of %d: next season in %s" % [s.at, s.of, the(s.to) if s.to else "the league below"]
		"stay":
			var f: Club = g.c.w.clubs[s.first[0][0]]
			line = "of %d. %s are champions with %d points" % [s.of, f.name, s.first[0][1]]
	Look.lines(front, line, x, 122, 430, 14.5, Color(Look.CHALK, e), Look.semi())
	var boxes := [["Won", s.row[1]], ["Drawn", s.row[2]], ["Lost", s.row[3]], ["Goals", "%d:%d" % [s.row[4], s.row[5]]], ["Points", s.row[6]]]
	for k in 5:
		var t := _in(.25 + k * .07)
		var r := Rect2(x + k * 86, 154, 80, 62)
		Look.box(front, r, Look.hue(Color(0.167, 0.273, 0.360), Color(0.229, 0.249, 0.279), .92 * t) if k < 4 else Color(Skinned.main, t), 7)
		var ink := Look.CHALK if k < 4 else Skinned.ink
		Look.put(front, str(boxes[k][1]), r.get_center().x, r.position.y + 25, 25, Color(ink, t), Look.head(), 1)
		Look.put(front, boxes[k][0], r.get_center().x, r.end.y - 13, 11, Color(ink, .8 * t), null, 1)
	Look.put(front, "What the board wanted", x, 243, 15.5, Look.CHALK, Look.head())
	var y := 266.0
	for a: Array in s.aims:
		front.draw_circle(Vector2(x + 6, y), 5.2, Look.FIT if a[1] else Look.FLARE, true, -1, true)
		Look.put(front, a[0], x + 20, y, 12.6, Look.CHALK, null, 0, 230)
		Look.put(front, "reached" if a[1] else "missed", x + 262, y, 12, Look.FIT if a[1] else Look.FLARE, Look.semi())
		y += 21
	Look.put(front, "%s for place %d" % [Money.text(s.money), s.at], x, y + 12, 13.4, Look.LAMP, Look.semi())
	if s.mine:
		var p: Footballer = s.mine
		var t := _in(.6)
		var at := Vector2(size.x - 236 if s.what == "title" else size.x - 318, h - 62)
		Look.put(front, "Your best player", at.x, at.y - 6, 11.6, Color(Look.HAZE, t), Look.semi())
		Look.put(front, p.last(), at.x, at.y + 14, 19, Color(Look.CHALK, t), Look.head(), 0, 104)
		Look.put(front, "%.1f on average" % p.mark(), at.x, at.y + 34, 11.6, Color(Look.HAZE, t))


func _best(s: Dictionary) -> void:
	var h := high()
	Look.put(front, "The best of %s" % the(s.league), 60, 27, 20, Look.CHALK, Look.head())
	var wide_ := (size.x - 28 - 32) / 5.0
	for k in 5:
		var p: Footballer = s.get(TITLES[k][0])
		if p == null:
			continue
		var t := _in(.06 + k * .12)
		var r := Rect2(14 + k * (wide_ + 8), 52 + (1 - t) * 24, wide_, h - 80)
		if k == 4:
			r.size.y -= 78                                                   # the big button stands in this corner
		var mine: bool = p.club == g.c.club.i
		var c: Club = g.c.w.clubs[p.club] if p.club >= 0 else g.c.club
		var tone := Color(c.home_kit[0])
		if tone.get_luminance() > .6:
			tone = tone.darkened(.45)
		Look.fade(front, r, Color(tone.darkened(.22), t), Color(tone.darkened(.82).lerp(Look.NIGHT, .5), t), 8)
		var pic := Studio.act(p, TITLES[k][2])
		if pic:
			var z := minf(r.size.x * 1.12, r.size.y - 78)
			Look.picture(front, pic, Rect2(r.get_center().x - z * .4, r.position.y + 26, z * .8, z), 0, Rect2(0, 0, 1, 1), Color(1, 1, 1, t))
		if mine:
			Look.ring(front, r, Color("#f0c84a", t), 8, 2.4)
		Look.put(front, TITLES[k][1], r.position.x + 11, r.position.y + 19, 13.6, Color(1, 1, 1, t), Look.head(), 0, r.size.x - 20)
		var low := Rect2(r.position.x, r.end.y - 72, r.size.x, 72)
		Look.fill(front, low, Look.hue(Color(0.054, 0.075, 0.098), Color(0.087, 0.094, 0.104), .90 * t), 8, 12)
		Look.put(front, p.last(), low.position.x + 13, low.position.y + 19, 18, Color(Look.CHALK, t), Look.head(), 0, r.size.x - 24)
		Look.shirt(front, c, Vector2(low.position.x + 21, low.position.y + 42), 17)
		Look.put(front, c.short, low.position.x + 35, low.position.y + 42, 11.8, Color(Look.HAZE, t), null, 0, r.size.x - 46)
		var what: String = ["%.1f on average" % p.mark(), "%d goals" % p.goals, "%d assists" % p.helps, "%d years, %.1f" % [p.age(s.day), p.mark()], "%d without a goal" % s.get("clean", 0) if s.has("clean") else "%d against in %d" % [c.row[5], c.row[0]]][k]
		Look.put(front, what, low.position.x + 13, low.position.y + 60, 11.8, Color(Look.LAMP, t), Look.semi(), 0, r.size.x - 20)


func _eleven(s: Dictionary) -> void:
	var h := high()
	Look.put(front, "The eleven of the season", 60, 27, 20, Look.CHALK, Look.head())
	var r := Rect2(20, 48, 560, h - 78)
	Look.fill(front, r, Color("#1f5a2a"), 8)
	for k in 8:
		if k % 2 == 0:
			front.draw_rect(Rect2(r.position.x + r.size.x * k / 8.0, r.position.y, r.size.x / 8.0, r.size.y), Color(1, 1, 1, .035))
	var c := Color(Look.CHALK, .4)
	var q := r.grow(-8)
	front.draw_rect(q, c, false, 1.2)
	front.draw_line(Vector2(q.position.x + q.size.x * .56, q.position.y), Vector2(q.position.x + q.size.x * .56, q.end.y), c, 1.2)
	front.draw_rect(Rect2(q.position.x, q.get_center().y - q.size.y * .3, q.size.x * .15, q.size.y * .6), c, false, 1.2)
	front.draw_arc(Vector2(q.position.x + q.size.x * .56, q.get_center().y), q.size.y * .17, 0, TAU, 40, c, 1.2, true)
	const AT := [[.055, .5], [.24, .87], [.20, .62], [.20, .38], [.24, .13], [.43, .5], [.56, .76], [.60, .24], [.80, .85], [.88, .5], [.80, .15]]
	for k in 11:
		var p: Footballer = s.xi[k]
		if p == null:
			continue
		var t := _in(.05 * k)
		var o := Vector2(q.position.x + q.size.x * AT[k][0], q.position.y + (q.size.y - 34) * AT[k][1] + 10)
		var mine: bool = p.club == g.c.club.i
		var z := 46.0 * (.6 + .4 * t)
		var f := Rect2(o.x - z * .5, o.y - z * .5, z, z)
		front.draw_circle(o, z * .53, Color("#f0c84a", t) if mine else Color(Look.CHALK, .75 * t), true, -1, true)
		front.draw_circle(o, z * .49, Color(Look.tone(p.pos).darkened(.45), t), true, -1, true)
		var pic := Studio.face(p)
		if pic:
			Look.picture(front, pic, f, z * .5, Rect2(0, 0, 1, 1), Color(1, 1, 1, t))
		var n := p.last()
		var wd := Look.width(n, 11, Look.bold()) + 12
		Look.box(front, Rect2(o.x - wd * .5, o.y + z * .5 - 4, wd, 16), Look.hue(Color(0.054, 0.075, 0.098), Color(0.087, 0.094, 0.104), .9 * t), 3)
		Look.put(front, n, o.x, o.y + z * .5 + 4, 11, Color(Look.LAMP if mine else Look.CHALK, t), Look.bold(), 1)
	# who has won the other leagues
	var x := 604.0
	Look.put(front, "Champions elsewhere", x, 60, 15.5, Look.CHALK, Look.head())
	var y := 84.0
	for l in g.c.w.leagues:
		if l.level != 1 or l.i == g.c.club.league or not l.over or l.years.is_empty() or y > h - 140:
			continue
		var w: Club = g.c.w.clubs[l.years[-1][1]]
		Look.shirt(front, w, Vector2(x + 9, y), 17)
		Look.put(front, w.short, x + 25, y, 12.4, Look.CHALK, Look.semi(), 0, 100)
		Look.put(front, l.land, size.x - 20, y, 11.4, Look.HAZE, null, 2, 96)
		y += 21
