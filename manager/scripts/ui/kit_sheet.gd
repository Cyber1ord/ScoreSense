class_name KitSheet extends Sheet
## A man is hurt: three grades of treatment kits, how much sooner each brings him back, what lies in the cupboard and what a new one costs.
var p: Footballer
var use: Array[Tap] = []
var buy: Array[Tap] = []
const TONE := [Color("#b87a45"), Color("#b9c4cf"), Color("#efc24a")]


func about(p_: Footballer) -> KitSheet:
	p = p_
	return self


func build() -> void:
	centre(minf(660, size.x - 30), 326)
	title = "%s is hurt" % p.last()
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	for k in 3:
		var u := add(Tap.new("", "go", 12.5)) as Tap
		u.tapped.connect(func(): _use(k))
		use.append(u)
		for m in 2:
			var b := add(Tap.new("", "line", 11)) as Tap
			b.pad = 6
			b.tapped.connect(func(): _buy(k, m == 1))
			buy.append(b)
	_fresh()


func _card(k: int) -> Rect2:
	var w := (box.size.x - 28 - 16) / 3
	return Rect2(box.position.x + 14 + k * (w + 8), box.position.y + 92, w, 222)


func _fresh() -> void:
	for k in 3:
		var r := _card(k)
		var n: int = g.c.kits[k]
		use[k].text = "Use it" if n > 0 else "None left"
		use[k].off = n <= 0 or g.c.kit_used(p, k) or g.c.kit_days(p, k) <= 0
		if g.c.kit_used(p, k):
			use[k].text = "Used"
		use[k].at(r.position.x + 10, r.end.y - 74, r.size.x - 20, 30)
		use[k].queue_redraw()
		for m in 2:
			var b := buy[k * 2 + m]
			var cost := g.c.kit_cost(k, m == 1)
			b.text = "Buy " + (Money.text(cost).replace(",000", "k") if m else "%d pts" % cost)
			b.off = g.c.club.cash < cost if m else g.c.stars < cost
			b.at(r.position.x + 10 + m * (r.size.x - 14) * .5, r.end.y - 37, (r.size.x - 26) * .5, 27)
			b.queue_redraw()
	queue_redraw()


func _use(k: int) -> void:
	var was := p.hurt
	var why := g.c.treat(p, k)
	g.say(why if why else "%s is back %d day%s sooner" % [p.last(), was - p.hurt, "" if was - p.hurt == 1 else "s"])
	_fresh()


func _buy(k: int, money: bool) -> void:
	var why := g.c.buy_kit(k, money)
	g.say(why if why else "%s bought" % Career.KITS[k][0])
	_fresh()


func draw_inside() -> void:
	var c := g.c
	var left := maxi(0, p.hurt - c.w.day)
	var x := box.position.x + 18
	Look.face(self, Rect2(x, box.position.y + 42, 42, 42), p, Color(Look.FLARE, .5), 5)
	Look.put(self, p.what.left(1).to_upper() + p.what.substr(1), x + 52, box.position.y + 54, 14, Look.CHALK, Look.bold())
	Look.put(self, "Back on %s, in %d day%s" % [Day.date(p.hurt), left, "" if left == 1 else "s"] if left else "He is fit again", x + 52, box.position.y + 73, 12, Look.FLARE if left else Look.FIT, Look.semi())
	Look.put(self, "%d points, %s" % [c.stars, Money.text(c.club.cash)], box.end.x - 18, box.position.y + 73, 12, Look.LAMP, Look.semi(), 2)
	for k in 3:
		var r := _card(k)
		Look.fade(self, r, Color(TONE[k].darkened(.55), 1), Color(TONE[k].darkened(.84), 1), 7)
		Look.ring(self, r, Color(TONE[k], .8), 7, 1.4)
		draw_texture_rect(Look.icon("heal"), Rect2(r.position.x + 11, r.position.y + 12, 24, 24), false, TONE[k])
		Look.put(self, Career.KITS[k][0], r.position.x + 43, r.position.y + 24, 15, Look.CHALK, Look.head())
		var d := c.kit_days(p, k)
		Look.put(self, "%d day%s sooner" % [d, "" if d == 1 else "s"] if d else "No use now", r.position.x + 13, r.position.y + 62, 21 if d < 100 else 18, TONE[k].lightened(.25), Look.head())
		Look.put(self, "%d%%, at most %d days" % [roundi((Career.KITS[k][3] + .015 * c.house.medical) * 100), Career.KITS[k][4]], r.position.x + 13, r.position.y + 86, 11, Look.HAZE)
		Look.put(self, "In the cupboard: %d" % c.kits[k], r.position.x + 13, r.position.y + 112, 12.5, Look.CHALK, Look.semi())
