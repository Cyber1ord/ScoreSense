extends Page
## The first page: the next match, the desk and the table.
var a := Figure.new()                                                        # home
var b := Figure.new()                                                        # away
var pick := Tap.new("Pick the team", "full")
var study := Tap.new("Study them")
var more := Tap.new("", "bare", 11.5)
var desk := Rows.new()
var odds := PackedFloat32Array([0, 0, 0])
var m := PackedInt32Array()
var shown := ""


func _ready() -> void:
	add(a)
	add(b)
	add(pick)
	add(study)
	add(desk)
	desk.high = 37
	desk.draw_row = _message
	desk.picked.connect(func(i): _open(g.c.desk[i]))
	pick.tapped.connect(func(): g.go("tactics"))
	study.tapped.connect(func(): g.sheet(StudySheet.new()))


func veil() -> Array:
	return [.30, .30, .95]


func fresh() -> void:
	var c := g.c
	m = c.next_match()
	odds = c.odds(m)
	var h := high()
	desk.at(545, 68, wide() - 545 - 14, minf(5 * 37, 4 * 37 + maxf(0, h - 392)))
	desk.fill(c.desk.size(), true)
	var y := 262.0
	pick.at(196, y, 106)
	study.at(309, y, 106)
	study.visible = not m.is_empty()
	var key := "%s %s" % [c.club.i, m.slice(0, 3)]
	if key != shown:
		shown = key
		if m.is_empty():
			a.wear(_star(c.club), c.w, c.club.home_kit)
			b.visible = false
		else:
			var x := c.w.clubs[m[1]]
			var z := c.w.clubs[m[2]]
			a.wear(_star(x), c.w, x.home_kit)
			b.wear(_star(z), c.w, Kits.away(x, z))
			b.visible = true
			study.say("Study %s" % g.other(m).short if g.other(m).short.length() < 11 else "Study them")
	a.at(60, h - 298, 178, 298)
	b.at(374, h - 298, 178, 298)
	for f: Figure in [a, b]:
		f.frame = Vector2(.60, 1.97)
	a.turn_to = .32
	b.turn_to = -.32
	super()


## the man on the poster: the best field player who can play
func _star(c: Club) -> Footballer:
	var best: Footballer = null
	for p in c.men:
		if p.pos != 0 and p.hurt <= g.c.w.day and (best == null or p.rating > best.rating):
			best = p
	return best


func _draw() -> void:
	var c := g.c
	var h := high()
	var x := 305.0
	draw_line(Vector2(536, 38), Vector2(536, h), Look.LINE, 1.5)
	if m.is_empty():
		Look.put(self, "No match in the list", x, 72, 12.5, Look.CHALK, null, 1)
		Look.put(self, "The season is over", x, 100, 30, Look.CHALK, Look.head(), 1)
		Look.put(self, "New matches come on %s" % Day.date(Day.next(c.league().start[0] - (1 if c.league().start[0] > 1 else 0), 1, c.w.day)), x, 128, 12.5, Look.HAZE, null, 1)
	else:
		var home := c.w.clubs[m[1]]
		var away := c.w.clubs[m[2]]
		var mine := m[1] == c.club.i
		var days := m[0] - c.w.day
		_glow(x, 118)
		Look.put(self, "%s, %s" % ["Today" if days == 0 else "Tomorrow" if days == 1 else Day.full(m[0]), "at home" if mine else "away"], x, 71, 12.5, Look.CHALK, null, 1)
		for k in 2:
			var club: Club = away if k else home
			var s := ("v " if k else "") + club.name
			if Look.width(s, 25, Look.head()) > 226:
				s = ("v " if k else "") + club.short
			var z := 33.0
			while Look.width(s, z, Look.head()) > 226 and z > 18:
				z -= 1
			Look.put(self, s, x, 103 + 34 * k, z, Look.CHALK, Look.head(), 1)
		var r := Rect2(199, 163, 212, 9)
		var p := [odds[0], odds[1], odds[2]] if mine else [odds[2], odds[1], odds[0]]
		var at := r.position.x
		for k in 3:
			var col: Color = [Color(home.home_kit[0]), Color("#9fb0c4"), Color(Kits.away(home, away)[0])][k]
			if k != 1 and Look.far(col, Color("#9fb0c4")) < .45:
				col = Color(home.home_kit[4]) if k == 0 else Color(away.home_kit[4])
			draw_rect(Rect2(at, r.position.y, r.size.x * p[k], r.size.y), col)
			at += r.size.x * p[k]
		Look.put(self, "My model gives you %d%% to win" % roundi(odds[0] * 100), x, 187, 12.5, Look.CHALK, null, 1)
		var e := c.eleven_energy()
		var w := Look.width("Energy of your eleven  00", 12.5) * .5
		Look.put(self, "Energy of your eleven", x - w, 207, 12.5, Look.HAZE)
		Look.put(self, str(roundi(e)), x + w, 207, 12.5, Look.level(e), Look.semi(), 2)
		if c.club.last:
			Look.put(self, "Last five", x - w, 227, 12.5, Look.HAZE)
		var z := x + w
		for k in range(c.club.last.length() - 1, -1, -1):
			var q := c.club.last[k]
			z -= Look.put(self, q, z, 227, 12.5, Look.FIT if q == "W" else Look.LAMP if q == "D" else Look.FLARE, Look.semi(), 2) + 6
	Look.put(self, "On your desk", 551, 57, 16, Look.CHALK, Look.head())
	if c.desk.is_empty():
		Look.put(self, "Nothing. Have a quiet day.", 551, 84, 12.5, Look.HAZE)
	var y := desk.position.y + desk.size.y + 20
	Look.put(self, c.league().name if c.league().land in ["England", "Spain", "Germany", "Italy", "France"] else "%s, %s" % [c.league().land, c.league().name], 551, y, 16, Look.CHALK, Look.head(), 0, 180)
	var t := c.league().table(c.w)
	var me := t.find(c.club)
	var from := clampi(me - 1, 0, maxi(0, t.size() - 4)) if me > 2 else 0
	for k in 4:
		if from + k >= t.size():
			break
		var q := t[from + k]
		var yy := y + 21 + k * 21
		var f := Look.bold() if q == c.club else Look.text_font()
		if k:
			draw_line(Vector2(551, yy - 10.5), Vector2(727, yy - 10.5), Look.THIN, 1)
		Look.put(self, str(from + k + 1), 563, yy, 12.5, Look.CHALK, f, 1)
		Look.put(self, q.short, 581, yy, 12.5, Look.CHALK, f, 0, 94)
		Look.put(self, str(q.row[0]), 694, yy, 12.5, Look.HAZE, null, 2)
		Look.put(self, str(q.row[6]), 725, yy, 12.5, Look.CHALK, f, 2)


## a dark breath behind the words, so that they can be read on any picture
func _glow(x: float, y: float) -> void:
	for k in 6:
		draw_circle(Vector2(x, y), 190 - k * 22, Color(.02, .04, .08, .055), true, -1, true)


func _message(on: CanvasItem, i: int, r: Rect2) -> void:
	var c := g.c
	var q := c.desk[i]
	var mid := Vector2(r.position.x + 19, r.position.y + r.size.y * .5)
	if q.man and q.man.club == c.club.i:
		var s := Skinned.disc(c.club, q.man)
		Look.disc(on, mid, 13, q.man.num, q.man.energy, s[0], s[1])
	else:
		on.draw_circle(mid, 13, Color(0.933, 0.945, 0.918, .14), true, -1, true)
		on.draw_texture_rect(Look.icon({"window": "transfers", "built": "club", "sponsor": "club", "money": "club", "title": "cup", "news": "transfers", "gone": "squad", "boys": "squad", "ending": "squad", "season": "tables"}.get(q.kind, "office")), Rect2(mid - Vector2(8, 8), Vector2(16, 16)), false, Look.CHALK)
	Look.put(on, q.title, r.position.x + 44, r.position.y + 12.5, 12.5, Look.CHALK, Look.bold() if not q.seen else Look.semi(), 0, r.size.x - 50)
	Look.put(on, q.text, r.position.x + 44, r.position.y + 27.5, 11.5, Look.HAZE, null, 0, r.size.x - 50)


func _open(q: Dictionary) -> void:
	q.seen = true
	var c := g.c
	match q.kind:
		"offer":
			for x in c.bids:
				if x.man == q.man:
					g.sheet(OfferSheet.new().about(x))
					return
			g.say("This offer is no longer open")
		"contract", "mood":
			g.sheet(TalkSheet.new().about(q.man))
		"ending":
			g.go("squad", "Until")
		"tired":
			g.sheet(TiredSheet.new().about(q.man))
		"window", "news":
			g.go("transfers", q.man)
		"built", "sponsor", "money", "board":
			g.go("club")
		"title", "season":
			g.go("tables")
		_:
			if q.man and q.man.club == c.club.i:
				g.go("squad", q.man)
	g.fresh()
