extends Page
## One player: what he can do, and the talks with his club and with him.
var man := Figure.new()
var front := Control.new()
var back := Tap.new("Back", "bare", 12)
var loan := Tap.new("Borrow him")
var fee := Slide.new(.6)
var wage := Slide.new(.5)
var years := Slide.new(.75)
var bonus := Slide.new(.3)
var who: Footballer
var says := ""
var top_fee := 1.0
var lends := ""                                                              # what his club says about a loan
var top_wage := 1.0


func _ready() -> void:
	add(man)
	front.mouse_filter = Control.MOUSE_FILTER_IGNORE
	front.draw.connect(_front)
	add(front)
	for s: Slide in [fee, wage, years, bonus]:
		add(s)
		s.reach = 1
		s.moved.connect(func(_v):
			front.queue_redraw()
			g.fresh_arc())
	years.step = .25
	add(loan)
	loan.tapped.connect(func():
		var no := g.c.loans.borrow(g.c, who)
		if no:
			g.say(no)
			return
		Beep.play("level")
		g.say("%s is with you until %s" % [who.last(), Day.date(Loans.end(g.c))])
		var p := who
		who = null
		g.go("squad", p))
	add(back)
	back.sign_ = "back"
	back.pad = 6
	back.tapped.connect(func(): g.go("transfers", who))


func veil() -> Array:
	return [.97, .97, .97]


func open(what = null) -> void:
	if what is Footballer:
		who = what
		says = ""
		var c := g.c
		var ask := Market.ask(who, c.w) if who.club >= 0 else 0.0
		top_fee = maxf(1, ask * 1.6)
		fee.put_value(ask / top_fee)
		top_wage = Market.wish(who, c.club, c.w) * 2.0
		wage.put_value(.525)
		years.put_value(.75 if who.years(c.w.day) < 29 else .25)
		bonus.put_value(.3)
		man.wear(who, c.w, Studio.worn(who))
		man.turn = -.7
		man.turn_to = .22


func _fee() -> float: return Market.tidy(fee.value * top_fee) if who.club >= 0 else 0.0
func _wage() -> float: return Market.tidy(wage.value * top_wage)
func _years() -> int: return 1 + roundi(years.value * 4)
func _bonus() -> float: return Market.tidy(bonus.value * _wage() * .25)


func fresh() -> void:
	var h := high()
	var w := wide()
	front.size = size
	man.at(64, 44, 226, h - 44)
	man.frame = Vector2(1.985 - (h - 44) / 200.0, 1.985)
	var free := who != null and who.club < 0
	for k in 4:
		var s: Slide = [fee, wage, years, bonus][k]
		s.at(410, 96 + k * 31, w - 262 - 86 - 410, 30)
		s.visible = who != null and not (free and k == 0)
	back.at(72, 44, back.wide(), 28)
	loan.visible = who != null and who.club >= 0 and who.club != g.c.club.i
	if loan.visible:
		var a := g.c.loans.ask(g.c, who)
		lends = a[1]
		loan.off = not a[0]
		loan.text = "Borrow him, %s" % Money.text(a[2]) if a[0] else "Borrow him"
		loan.at(w + 18 - 158, h - 98, 158, 30)
		loan.queue_redraw()
	front.queue_redraw()
	super()


func arc() -> Array:
	if who == null:
		return ["", ""]
	if who.club >= 0 and World.window(g.c.w.day) == 0:
		return ["Make offer", "from %s" % Day.date(World.opens(g.c.w.day))]
	return ["Make offer", Money.text(_fee()) if who.club >= 0 else Money.text(_wage()) + " a week"]


func arc_tapped() -> void:
	var r := g.c.bid(who, _fee(), _wage(), _years(), _bonus())
	says = r.says
	if r.man:
		g.say("%s is yours" % who.last())
		var p := who
		who = null
		g.go("squad", p)
		return
	if r.has("price"):
		fee.put_value(clampf(r.price / top_fee, 0, 1))
	g.fresh()


func _draw() -> void:
	var h := high()
	Look.ground(self, Rect2(-60, 38, wide() + 160, high()))
	Look.glow(self, Rect2(40, 20, 290, h * 1.05), Look.hue(Color(0.242, 0.329, 0.400), Color(0.269, 0.285, 0.310), .62))


func _front() -> void:
	if who == null:
		return
	var c := g.c
	var h := high()
	var w := wide()
	Look.fade(front, Rect2(64, h - 96, 260, 97), Color(Look.NIGHT, 0), Color(Look.NIGHT, .97))
	var from: Club = c.w.clubs[who.club] if who.club >= 0 else null
	var z := 25.0
	while Look.width(who.name, z, Look.head()) > 222 and z > 15:
		z -= .5
	Look.put(front, who.name, 78, h - 42, z, Look.CHALK, Look.head())
	Look.flag(front, Look.nation(c.w, who), 78, h - 19, 17)
	Look.put(front, "%d, %s, %s" % [who.age(c.w.day), from.short if from else "no club", Footballer.PLACE[who.pos].to_lower()], 102, h - 19, 12, Look.CHALK, null, 0, 196)
	# the talks
	var l := 306.0
	var r := w - 262
	Look.put(front, "Your offer to %s" % from.short if from else "Your offer to him", l, 62, 17.5, Look.CHALK, Look.head(), 0, r - l)
	var rows := [["Fee", Money.text(_fee())], ["Wage a week", Money.text(_wage(), false)], ["Years", str(_years())], ["Bonus for a win", Money.text(_bonus(), false)]]
	for k in 4:
		if k == 0 and from == null:
			continue
		var y := 96 + k * 31.0
		Look.put(front, rows[k][0], l, y, 12.4, Look.HAZE)
		Look.put(front, rows[k][1], r, y, 14.5, Look.CHALK, Look.head(), 2)
	front.draw_line(Vector2(l, 212), Vector2(r, 212), Look.LINE, 1)
	var y := 231.0
	if from:
		var s := Market.club_says(who, _fee(), c.w)
		Look.parts(front, [["%s accept: " % from.short, Look.CHALK], ["%d%%" % roundi(s * 100), Look.FIT if s > .66 else Look.LAMP if s > .33 else Look.FLARE, Look.bold()]], l, y, 12.6)
		y += 21
	var q := Market.he_says(who, c.club, _wage(), _years(), _bonus(), c.w)
	Look.parts(front, [["He wants to come: ", Look.CHALK], ["Yes" if q > .25 else "Perhaps" if q > -.15 else "No", Look.FIT if q > .25 else Look.LAMP if q > -.15 else Look.FLARE, Look.bold()]], l, y, 12.6)
	y += 21
	if from:
		var left := c.club.cash - _fee()
		Look.put(front, "Left to spend: %s" % Money.text(left), l, y, 12.2, Look.HAZE if left >= 0 else Look.FLARE)
		y += 20
		var o := World.window(c.w.day)
		Look.put(front, "The window closes on %s" % Day.date(o) if o else "The window opens on %s" % Day.date(World.opens(c.w.day)), l, y, 12.2, Look.HAZE)
		y += 20
	# what somebody says about it
	var talk := says.begins_with("“")
	var words := says
	if says == "":
		var good := roundi(who.rating - c.club.level)
		words = "“He would be one of your best.”" if good >= 3 else "“He could start for you.”" if good >= -2 else "“Good for the bench.”" if good >= -7 else "“He is not good enough yet.”" if who.age(c.w.day) < 22 else "“He is not good enough.”"
	var name_: String = c.scouts[0].name if says == "" else who.last() if talk and (says.contains("a week") or says.contains("I ")) else from.short if from and talk else ""
	var b := Rect2(l, y + 1, r - l, h - y - 14)
	b.size.y = minf(b.size.y, 58)
	Look.box(front, b, Look.CHALK, 6)
	if name_:
		Look.put(front, "%s:" % name_, b.position.x + 12, b.position.y + 14, 11, Color(Look.INK, .62), Look.semi())
	Look.lines(front, words, b.position.x + 12, b.position.y + (31 if name_ else 20), b.size.x - 22, 12.4, Look.INK, Look.semi(), 1.2)
	# what he can do
	var x := w - 230
	Look.rate(front, Rect2(x, 49, 46, 40), who.rating, who.pos, 25, 5)
	Look.put(front, "Could reach", x + 58, 57, 11, Look.HAZE)
	var t := c.could_reach(who)
	var wd := Look.put(front, str(t.x) if t.y - t.x < 2 else "%d–%d" % [t.x, t.y], x + 58, 77, 17, Look.CHALK, Look.head())
	Look.stars(front, x + 66 + wd, 77, Look.man_stars((t.x + t.y) * .5), 10.5)
	Look.form(front, Vector2(w - 22, 57), who.form, 13)
	var order_ := [0, 1, 2, 3, 4, 5, 6, 8] if who.pos else [7, 0, 2, 5, 8]
	for k in order_.size():
		var i: int = order_[k]
		var yy := 108 + k * 20.5
		var v := who.s[i]
		Look.put(front, Footballer.SKILLS[i], x, yy, 12, Look.HAZE)
		Look.bar(front, Rect2(x + 74, yy - 2.8, 104, 5.6), v / 100.0, Look.FIT if v >= 85 else Look.CHALK)
		Look.put(front, str(roundi(v)), w - 14, yy, 14, Look.CHALK, Look.head(), 2)
	var yy := 108 + order_.size() * 20.5 + 4
	Look.put(front, "%d %s, %d %s, %d %s" % [who.apps, "match" if who.apps == 1 else "matches", who.goals, "goal" if who.goals == 1 else "goals", who.helps, "assist" if who.helps == 1 else "assists"], x, yy, 11.4, Look.HAZE)
	if who.club >= 0:
		Look.put(front, lends, w + 18, h - 108, 10.4, Look.HAZE, null, 2, 230)
	if who.pos == 0:
		Look.put(front, "Worth %s" % Money.text(Market.worth(who, c.w.day)), x, yy + 20, 11.4, Look.HAZE)
