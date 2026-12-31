class_name DeskSheet extends Sheet
## Everything that lies on his desk.
var list := Rows.new()


func build() -> void:
	centre(470, minf(size.y - 30, 58 + g.c.desk.size() * 40 + 12))
	title = "Your desk"
	add(Tap.new("Close", "bare").at(box.end.x - 74, box.position.y + 8, 60, 32)).tapped.connect(close)
	add(list.at(box.position.x + 14, box.position.y + 46, box.size.x - 28, box.size.y - 56))
	list.high = 40
	var there: Array = g.c.desk.duplicate()                                    # the desk may change while the page is still open
	list.draw_row = func(on: CanvasItem, i: int, r: Rect2): DeskSheet.draw_message(on, there[i], r, g.c)
	list.fill(there.size())
	list.picked.connect(func(i):
		var q: Dictionary = there[i]
		if not g.c.desk.has(q):
			close()
			return
		var game := g
		close()
		DeskSheet.open_(game, q))


## one message: a face or a sign, what has happened, what to do
static func draw_message(on: CanvasItem, q: Dictionary, r: Rect2, c: Career, small := false) -> void:
	var z := 28.0 if small else 32.0
	var y := r.get_center().y
	var x := r.position.x + 4
	var b := Rect2(x, y - z * .5, z, z)
	if q.man:
		Look.face(on, b, q.man)
	else:
		Look.box(on, b, Color(0.933, 0.945, 0.918, .12), 4)
		on.draw_texture_rect(Look.icon({"window": "transfers", "gift": "cup", "youth": "squad", "loan": "transfers", "built": "club", "sponsor": "club", "money": "club", "title": "cup", "news": "transfers", "gone": "squad", "boys": "squad", "ending": "squad", "season": "tables", "scout": "scout", "job": "office", "draw": "cup", "award": "star", "press": "mail", "boss": "squad"}.get(q.kind, "mail")), b.grow(-z * .22), false, Look.CHALK)
	if not q.seen and not small:
		on.draw_circle(b.position + Vector2(z, 0), 3.2, Look.LAMP, true, -1, true)
	x += z + 9
	Look.put(on, q.title, x, y - (7 if small else 8), 12.2 if small else 13.0, Look.CHALK, Look.bold() if not q.seen else Look.semi(), 0, r.end.x - x - 4)
	Look.put(on, q.text, x, y + (8 if small else 9), 11 if small else 11.5, Look.HAZE, null, 0, r.end.x - x - 4)


## what happens when he reads it
static func open_(g: Game, q: Dictionary) -> void:
	q.seen = true
	var c := g.c
	match q.kind:
		"offer":
			for x in c.bids:
				if x.man == q.man:
					g.sheet(OfferSheet.new().about(x))
					return
			g.say("This offer is no longer open")
		"gift":
			var n := 0
			for k in c.gifts.size():
				if q.text.contains(c.gifts[k][0]):
					n = k
			g.sheet(GiftSheet.new().about(n))
		"youth":
			g.go("youth")
		"loan":
			g.sheet(LoanSheet.new())
		"contract", "mood":
			g.sheet(TalkSheet.new().about(q.man))
		"ending":
			g.go("squad", "Until")
		"tired":
			g.sheet(TiredSheet.new().about(q.man))
		"hurt":
			g.sheet(KitSheet.new().about(q.man) if q.man.hurt > c.w.day else CareSheet.new().about(q.man))
		"window", "news", "scout":
			g.go("transfers", q.man)
		"built", "sponsor", "money", "board":
			g.go("club")
		"award":
			g.go("tables", 3)
		"title", "season":
			g.go("tables")
		"job":
			g.go("start", "jobs")
		"press":
			if c.press.has("now"):
				g.sheet(PressSheet.new())
		"boss":
			g.go("tables")
		"draw":
			g.go("cups", q.data.get("cup", 0))
			g.sheet(CupSheet.new().about(c.w.cups[q.data.cup], q.data.round, true))
		_:
			if q.man and q.man.club == c.club.i:
				g.go("squad", q.man)
	g.fresh()
