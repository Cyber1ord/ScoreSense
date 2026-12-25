class_name Kits
## Who wears what: the away side changes when its shirt looks like the other one's.


static func away(home: Club, off: Club) -> Array:
	var h := Color(home.home_kit[0])
	var a := Color(off.home_kit[0])
	if not alike(h, a) and not (home.home_kit[9] in [1, 2, 3, 7] and alike(Color(home.home_kit[5]), a)):
		return off.home_kit
	if not alike(h, Color(off.away_kit[0])):
		return off.away_kit
	for s: String in ["#f1f1f1", "#1b2236", "#f0c832", "#3c8fd6", "#c8202c"]:
		if not alike(h, Color(s)):
			var ink := "#ffffff" if Look.ink_on(Color(s)) == Color.WHITE else "#12161c"
			return [s, s, s, s, ink, s, ink, ink, "", 0, 2]
	return off.away_kit


static func alike(a: Color, b: Color) -> bool:
	var turn := minf(absf(a.h - b.h), 1 - absf(a.h - b.h)) * 360
	if minf(a.s, b.s) > .45 and turn > 60:
		return Look.far(a, b) <= .59
	return Look.far(a, b) <= .78 or (minf(a.s, b.s) > .45 and turn < 30 and absf(a.get_luminance() - b.get_luminance()) < .35)


## a keeper wears what nobody else on the pitch wears
static func keeper(one: Array, two: Array, which: int) -> Array:
	var best := ""
	var most := -INF
	var list := ["#2f9e57", "#e2812a", "#e8c62e", "#8a4fd0", "#17b3ad", "#d84f9a", "#b6e02c", "#9aa3ad"]
	var order := []
	for s: String in list:
		var x := minf(Look.far(Color(s), Color(one[0])), Look.far(Color(s), Color(two[0])))
		order.append([x, s])
	order.sort_custom(func(a, b): return a[0] > b[0])
	best = order[which][1]
	most = order[which][0]
	var ink := "#ffffff" if Look.ink_on(Color(best)) == Color.WHITE else "#12161c"
	return [best, best, best, best, "#1c1c1c", best, ink, ink, "", 0, 3 + which]
