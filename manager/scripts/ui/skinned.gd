class_name Skinned
## The colours of the club he manages: the whole app wears them.
static var main := Color("#db0007")
static var ink := Color.WHITE
static var ring := Color.WHITE


static func wear(c: Club) -> void:
	var k := c.home_kit
	main = Color(k[0])
	if main.get_luminance() > .72 or Look.far(main, Look.NIGHT) < .35:       # white or nearly black shirts do not make a button: take their second colour
		for o: int in [4, 2, 1, 5]:
			var x := Color(k[o])
			if x.get_luminance() < .72 and Look.far(x, Look.NIGHT) > .35:
				main = x
				break
	if main.get_luminance() > .72:
		main = Look.hue(Color("#577d9d"), Color("#6c747f"))
	ink = Look.ink_on(main)


## shirt and number colour of a disc
static func disc(c: Club, p: Footballer) -> Array:
	if p and p.pos == 0:
		return [Color("#e8c62e"), Look.hue(Color("#131619"), Color("#18191a"))]
	return [Color(c.home_kit[0]), Color(c.home_kit[6])]
