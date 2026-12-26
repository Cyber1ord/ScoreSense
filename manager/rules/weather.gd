class_name Weather
## The sky over a ground on a day: the country, the month and a throw of the dice that always falls the same way, so that the forecast is right.
const KINDS := ["sun", "clouds", "rain", "snow", "fog", "heat"]
const WORDS := {"sun": "Sunny", "clouds": "Cloudy", "rain": "Rain", "snow": "Snow", "fog": "Fog", "heat": "Hot"}
const NIGHT := {"sun": "Clear night", "heat": "Hot night"}
## what it does to the match, in one line
const DOES := {"sun": "", "clouds": "", "rain": "Wet grass: the ball runs fast. Long balls and shots pay, short passes slip away.", "snow": "Snow on the pitch: the ball is slow and legs get tired. Go long.", "fog": "Fog: long balls find nobody. Keep it short.", "heat": "Heat: everybody gets tired sooner. Press less, change early."}
## how often out of a hundred: winter, spring, summer, autumn. sun, clouds, rain, snow, fog, heat
const CLIMATE := {
	"north": [[18, 34, 24, 16, 8, 0], [36, 36, 26, 1, 1, 0], [52, 28, 18, 0, 0, 2], [28, 34, 30, 0, 8, 0]],
	"cold": [[22, 28, 6, 38, 6, 0], [38, 34, 20, 6, 2, 0], [54, 26, 18, 0, 0, 2], [26, 36, 26, 6, 6, 0]],
	"south": [[42, 30, 22, 1, 5, 0], [54, 26, 18, 0, 1, 1], [62, 8, 4, 0, 0, 26], [48, 28, 22, 0, 2, 0]],
	"tropic": [[44, 22, 10, 0, 0, 24], [34, 22, 26, 0, 0, 18], [22, 28, 40, 0, 0, 10], [32, 24, 28, 0, 0, 16]],
	"desert": [[72, 16, 4, 0, 4, 4], [62, 8, 2, 0, 0, 28], [30, 2, 0, 0, 0, 68], [60, 6, 2, 0, 0, 32]]}
const LANDS := {"cold": ["Russia", "Norway", "Sweden", "Finland", "Switzerland", "Austria", "Czechia", "Slovakia", "Poland"], "south": ["Spain", "Italy", "Portugal", "Greece", "Turkey", "Cyprus", "Israel", "South Africa", "Australia", "Argentina", "Uruguay", "Chile", "Mexico", "Japan", "United States"],
	"tropic": ["Nigeria", "Brazil", "Colombia", "Ecuador", "Paraguay", "Peru", "India"], "desert": ["Saudi Arabia"]}
const BELOW := ["Brazil", "Argentina", "Uruguay", "Chile", "Paraguay", "Peru", "South Africa", "Australia"]                  # their summer is in January


static func climate(land: String) -> String:
	for k: String in LANDS:
		if LANDS[k].has(land):
			return k
	return "north"


static var always := ""                                                      # for pictures


static func over(land: String, day: int, place: int) -> String:
	if always:
		return always
	var m := (Day.parts(day)[1] % 12) / 3                                    # 0 = December to February
	if BELOW.has(land):
		m = (m + 2) % 4
	var row: Array = CLIMATE[climate(land)][m]
	var x := absi(hash("%d %d %s" % [day, place * 7919, land])) % 100
	for i in 6:
		x -= row[i]
		if x < 0:
			return KINDS[i]
	return "clouds"


static func degrees(land: String, day: int, place: int, late: bool) -> int:
	var w := over(land, day, place)
	var base: Array = {"north": [11, 7], "cold": [6, 11], "south": [18, 8], "tropic": [28, 2], "desert": [29, 9]}[climate(land)]
	var turn := cos((Day.parts(day)[1] - 7 + Day.parts(day)[2] / 30.0) / 12.0 * TAU) * (-1 if BELOW.has(land) else 1)
	var t: float = base[0] + base[1] * turn + absi(hash("t%d %d" % [day, place])) % 7 - 3 - (4 if late else 0) + {"heat": 5, "rain": -2, "snow": -6, "fog": -2}.get(w, 0)
	if w == "snow":
		t = minf(t, 1)
	elif w == "heat":
		t = maxf(t, 29)
	elif w == "rain":
		t = maxf(t, 3)
	return roundi(t)


static func word(kind: String, late := false) -> String:
	return NIGHT.get(kind, WORDS[kind]) if late else WORDS[kind]
