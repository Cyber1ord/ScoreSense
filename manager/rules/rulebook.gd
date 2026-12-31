class_name Rulebook
## The rules of a match in words, taken from what the game really does. [[heading, sentence], ...]


static func of(c: Career, m: PackedInt32Array) -> Array:
	var out := []
	var w := c.w
	var l := c.league()
	if m.size() > 5:
		var cup := c.cup_of(m)
		var r := cup.round_() if cup.rounds.is_empty() == false else {}
		var leg: int = m[Cup.LEG]
		if r.get("table", false) or r.has("groups"):
			out.append(["If it is level", "Both clubs take a point. A win brings three."])
			out.append(["Who goes on", _table(cup, r)])
		elif leg == 1:
			out.append(["If it is level", "It stays level. The goals of both matches are added up after the second one. Goals away count like all others."])
		else:
			var end := "half an hour more, then penalties." if cup.longer(m) else "penalties at once, without extra time."
			out.append(["If it is level", "If both matches together are level: " + end if leg == 2 else end[0].to_upper() + end.substr(1)])
			out.append(["Who goes on", "The winner lifts the cup." if r.get("left", 0) == 2 else "The winner reaches the next round. The loser is out."])
		out.append(["Changes", "Five men at three stops. Changes at half time cost no stop. In extra time one man and one stop more."])
		if cup.rank in Cup.ABROAD:
			out.append(["Money", "Every round you reach brings prize money from the cup."])
	else:
		out.append(["Points", "Three for a win, one for a draw. Level on points: goal difference counts, then goals scored."])
		out.append(["Changes", "Five men at three stops. Changes at half time cost no stop."])
		out.append(["The season", ladder(l)])
	out.append(["Squad", "Eleven men and up to nine on the bench. Injured and banned men cannot play."])
	out.append(["Cards", "Two yellow cards in a match are a red one. The fifth yellow card, and every fifth after it, means a ban for one match. A red card after a second yellow: one match. A straight red card: two or three."])
	var o := World.window(w.day)
	out.append(["Transfers", "The window is open until %s." % Day.date(o) if o else "The window is closed until %s." % Day.date(World.opens(w.day))])
	return out


static func _table(cup: Cup, r: Dictionary) -> String:
	if r.has("groups"):
		return "The first two of every group go on."
	return "The first eight of the table go straight on. Places 9 to 24 play for the other eight. The rest are out."


static func ladder(l: League) -> String:
	var out := []
	var p := Cup.play_places(l)
	if l.up > 0:
		if p.is_empty():
			out.append("The first %d go up." % l.up if l.up > 1 else "The champion goes up.")
		else:
			out.append("%s straight up, places %d to %d play for one more place." % ["The first %d go" % p[0] if p[0] > 1 else "The champion goes", p[0] + 1, p[1]])
	if l.down > 0:
		out.append("The last %d go down." % l.down if l.down > 1 else "The last one goes down.")
	var e: Array = Cup.PLACES.get(l.land, []) if l.level == 1 else []
	if e.size() >= 3:
		out.append("The best places lead to the Champions League, the Europa League and the Conference League.")
	return " ".join(out) if not out.is_empty() else "The first of the table is the champion."
