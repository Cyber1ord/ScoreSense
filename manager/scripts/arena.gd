class_name Arena
## What the ground of a club looks like. It is worked out from the club and stays the same all career long: its size, its seats, its roof, how the grass is mown.
## kind: "" the big bowl, "ring" one tier all around, "box" four stands with open corners, "field" low stands
static func of(c: Club, neutral := false) -> Dictionary:
	var h := absi(hash("%s %d" % [c.name, c.id]))
	var kind: String = "" if c.seats >= 45000 else ["ring", "box"][h % 2] if c.seats >= 28000 else "box" if c.seats >= 13000 else "field"
	var a := Color(c.home_kit[0])
	var b := Color(c.home_kit[1])
	if a.s < .12 and a.v > .75:                                              # white clubs sit on the second colour
		var x := a
		a = b
		b = x
	if a.s < .12:
		a = [Color("#5b6675"), Color("#26406b"), Color("#7b1e24")][h % 3]
	if Look.far(a, b) < .3:
		b = Color("#e9ebee") if a.v < .7 else Color("#2b3038")
	var d := {"kind": kind, "seats": a, "seats2": b, "motif": [0, 1, 0, 2, 3][(h >> 3) % 5], "roof": [Color("#c9ced4"), Color("#6c7681"), Color("#eef1f4"), a.lerp(Color("#d5dade"), .35), Color("#3c454f")][(h >> 6) % 5],
		"lawn": (h >> 9) % 6, "green": [Color(1, 1, 1), Color(1.05, 1.0, .88), Color(.90, 1.02, .98), Color(1.02, 1.05, .92)][(h >> 12) % 4], "fill": clampf(.62 + (c.fame - 58) * .018, .55, 1.0)}
	if neutral:                                                              # a final: the national ground, full to the last seat
		d.merge({"kind": "", "seats": Color("#c8202c"), "seats2": Color("#e9ebee"), "motif": 0, "roof": Color("#eef1f4"), "lawn": 1, "green": Color(1, 1, 1), "fill": 1.0}, true)
	return d
