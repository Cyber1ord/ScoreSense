class_name Weather
## The sky over a ground on a day: the country, the month and a throw of the dice that always falls the same way, so that the forecast is right.
const KINDS := ["sun", "clouds", "rain", "heat"]
const WORDS := {"sun": "Sunny", "clouds": "Cloudy", "rain": "Rain", "heat": "Hot"}
const NIGHT := {"sun": "Clear night", "heat": "Hot night"}
## what it does to the match, in one line
const DOES := {"sun": "", "clouds": "", "rain": "Wet grass: the ball runs fast. Long balls and shots pay, short passes slip away.", "heat": "Heat: everybody gets tired sooner. Press less, change early."}
## how often out of a hundred: winter, spring, summer, autumn. sun, clouds, rain, heat. Snow and fog are left out on purpose: one saw too little of the match
const CLIMATE := {
	"north": [[26, 50, 24, 0], [36, 38, 26, 0], [52, 28, 18, 2], [28, 42, 30, 0]],
	"cold": [[41, 53, 6, 0], [41, 39, 20, 0], [54, 26, 18, 2], [29, 45, 26, 0]],
	"south": [[42, 36, 22, 0], [54, 27, 18, 1], [62, 8, 4, 26], [48, 30, 22, 0]],
	"tropic": [[44, 22, 10, 24], [34, 22, 26, 18], [22, 28, 40, 10], [32, 24, 28, 16]],
	"desert": [[72, 20, 4, 4], [62, 8, 2, 28], [30, 2, 0, 68], [60, 6, 2, 32]]}
const LANDS := {"cold": ["Russia", "Norway", "Sweden", "Finland", "Switzerland", "Austria", "Czechia", "Slovakia", "Poland"], "south": ["Spain", "Italy", "Portugal", "Greece", "Turkey", "Cyprus", "Israel", "South Africa", "Australia", "Argentina", "Uruguay", "Chile", "Mexico", "Japan", "United States", "Morocco", "Algeria", "Tunisia", "Bolivia"],
	"tropic": ["Nigeria", "Brazil", "Colombia", "Ecuador", "Paraguay", "Peru", "India", "Venezuela", "Tanzania", "Angola", "Congo DR", "Ivory Coast", "Guinea", "Zambia", "Cameroon", "Mozambique", "Mali", "Togo", "Rwanda"], "desert": ["Saudi Arabia", "Egypt", "Libya", "Sudan", "Mauritania"]}
const BELOW := ["Brazil", "Argentina", "Uruguay", "Chile", "Paraguay", "Peru", "South Africa", "Australia", "Bolivia", "Angola", "Zambia", "Mozambique"]                  # their summer is in January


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
	for i in 4:
		x -= row[i]
		if x < 0:
			return KINDS[i]
	return "clouds"


static func degrees(land: String, day: int, place: int, late: bool) -> int:
	var w := over(land, day, place)
	var base: Array = {"north": [11, 7], "cold": [6, 11], "south": [18, 8], "tropic": [28, 2], "desert": [29, 9]}[climate(land)]
	var turn := cos((Day.parts(day)[1] - 7 + Day.parts(day)[2] / 30.0) / 12.0 * TAU) * (-1 if BELOW.has(land) else 1)
	var t: float = base[0] + base[1] * turn + absi(hash("t%d %d" % [day, place])) % 7 - 3 - (4 if late else 0) + {"heat": 5, "rain": -2}.get(w, 0)
	if w == "heat":
		t = maxf(t, 29)
	elif w == "rain":
		t = maxf(t, 3)
	return roundi(t)


static func word(kind: String, late := false) -> String:
	return NIGHT.get(kind, WORDS[kind]) if late else WORDS[kind]
