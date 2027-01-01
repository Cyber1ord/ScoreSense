class_name Looks
## Which stock figure stands for a player: a head, a skin and a hair colour that suit him. No likeness of anybody is meant.
const TONES := [Vector3(1.20, 1.24, 1.21), Vector3(1.04, 1.06, 1.01), Vector3(.93, .90, .83), Vector3(.75, .71, .60), Vector3(.52, .485, .41), Vector3(.405, .365, .31), Vector3(.325, .285, .24)]
const HAIRS := {"b": Color("#a8824e"), "l": Color("#6e4e30"), "n": Color("#3d281a"), "k": Color("#17110d"), "r": Color("#86401d")}
const LIGHT := {"pale": 0, "light": 1, "olive": 2, "tan": 3, "brown": 4, "dark": 5, "deep": 6}
## how often a skin is seen among the footballers of a country, from the palest to the darkest
const NORTH := [.22, .66, .02, .03, .04, .02, .01]
const EAST := [.06, .60, .31, .03, .0, .0, .0]
const AFRICA := [.0, .0, .0, .02, .15, .45, .38]
const MAGHREB := [.0, .08, .42, .34, .11, .05, .0]
const GULF := [.0, .05, .25, .36, .18, .12, .04]
const CARIB := [.0, .0, .02, .10, .30, .40, .18]
const ANDES := [.0, .05, .20, .36, .19, .15, .05]
const MEXICO := [.0, .12, .36, .43, .07, .02, .0]
const SOUTH := [.0, .0, .06, .34, .46, .14, .0]
const LANDS := {
	"England": [.08, .52, .03, .10, .12, .11, .04], "France": [.02, .28, .15, .12, .15, .18, .10], "Netherlands": [.08, .47, .07, .13, .12, .09, .04], "Belgium": [.05, .45, .08, .10, .12, .13, .07],
	"Germany": [.07, .58, .10, .07, .09, .07, .02], "Switzerland": [.05, .50, .15, .07, .08, .10, .05], "Austria": [.07, .62, .12, .06, .06, .05, .02], "Sweden": [.25, .50, .07, .05, .06, .05, .02], "Denmark": [.24, .54, .06, .05, .05, .04, .02], "Norway": [.27, .52, .06, .05, .05, .04, .01],
	"Portugal": [.02, .45, .22, .10, .09, .09, .03], "Spain": [.02, .55, .28, .06, .04, .04, .01], "Italy": [.03, .58, .28, .03, .03, .04, .01], "United States": [.08, .45, .10, .12, .11, .10, .04], "USA": [.08, .45, .10, .12, .11, .10, .04], "Canada": [.08, .42, .10, .12, .12, .11, .05],
	"Brazil": [.01, .25, .22, .22, .15, .10, .05], "Argentina": [.02, .46, .41, .09, .02, .0, .0], "Uruguay": [.02, .46, .38, .09, .04, .01, .0], "South Africa": [.01, .02, .02, .08, .31, .41, .15], "Australia": [.12, .66, .08, .05, .04, .03, .02], "New Zealand": [.12, .60, .06, .10, .07, .03, .02],
	"Scotland": NORTH, "Wales": NORTH, "Northern Ireland": NORTH, "Republic of Ireland": [.26, .56, .02, .03, .06, .05, .02], "Ireland": NORTH, "Iceland": [.45, .52, .02, .01, .0, .0, .0], "Finland": [.40, .50, .03, .02, .02, .02, .01], "Poland": [.20, .76, .03, .0, .0, .01, .0], "Czechia": [.18, .78, .04, .0, .0, .0, .0], "Slovakia": [.16, .78, .06, .0, .0, .0, .0], "Ukraine": [.18, .78, .04, .0, .0, .0, .0], "Russia": [.20, .74, .06, .0, .0, .0, .0],
	"Morocco": MAGHREB, "Algeria": MAGHREB, "Tunisia": MAGHREB, "Egypt": MAGHREB, "Libya": MAGHREB, "Türkiye": [.02, .42, .46, .10, .0, .0, .0], "Turkey": [.02, .42, .46, .10, .0, .0, .0], "Iran": [.0, .25, .55, .20, .0, .0, .0], "Iraq": [.0, .10, .50, .40, .0, .0, .0], "Syria": [.0, .25, .55, .20, .0, .0, .0], "Jordan": [.0, .15, .50, .35, .0, .0, .0], "Lebanon": [.0, .30, .50, .20, .0, .0, .0], "Israel": [.02, .40, .38, .14, .04, .02, .0], "Palestine": [.0, .2, .5, .3, .0, .0, .0],
	"Saudi Arabia": GULF, "Qatar": GULF, "United Arab Emirates": GULF, "Oman": GULF, "Kuwait": GULF, "Bahrain": GULF, "Yemen": GULF, "Colombia": ANDES, "Ecuador": ANDES, "Venezuela": ANDES, "Panama": ANDES, "Mexico": MEXICO, "Peru": MEXICO, "Chile": MEXICO, "Paraguay": MEXICO, "Bolivia": MEXICO, "Guatemala": MEXICO, "El Salvador": MEXICO, "Costa Rica": [.0, .15, .30, .35, .12, .06, .02], "Honduras": [.0, .04, .16, .38, .20, .16, .06], "Dominican Republic": ANDES,
	"India": SOUTH, "Bangladesh": SOUTH, "Sri Lanka": SOUTH, "Nepal": SOUTH, "Pakistan": SOUTH, "Indonesia": SOUTH, "Malaysia": SOUTH, "Thailand": [.0, .05, .40, .45, .10, .0, .0], "Philippines": [.0, .1, .35, .45, .1, .0, .0], "Vietnam": [.0, .15, .55, .3, .0, .0, .0],
	"Jamaica": CARIB, "Haiti": CARIB, "Trinidad and Tobago": CARIB, "Curaçao": CARIB, "Suriname": CARIB, "Guadeloupe": CARIB, "Martinique": CARIB, "French Guiana": CARIB, "Cuba": ANDES, "Bermuda": CARIB, "Grenada": CARIB, "Guyana": CARIB, "Puerto Rico": ANDES, "Afghanistan": [.0, .2, .5, .3, .0, .0, .0], "Barbados": CARIB, "Antigua and Barbuda": CARIB, "St Kitts and Nevis": CARIB, "St Lucia": CARIB, "Montserrat": CARIB, "Comoros Islands": [.0, .0, .02, .14, .40, .36, .08], "Cape Verde Islands": [.0, .0, .04, .22, .36, .30, .08], "Madagascar": [.0, .0, .04, .2, .4, .3, .06], "Comoros": [.0, .0, .02, .14, .40, .36, .08], "Mauritania": AFRICA, "Sudan": AFRICA, "Ethiopia": [.0, .0, .02, .1, .45, .38, .05]}
const FAR_EAST := ["Japan", "South Korea", "Korea Republic", "China", "China PR", "North Korea", "Hong Kong", "Chinese Taipei", "Taiwan", "Mongolia"]
const EUROPE := ["Croatia", "Serbia", "Bosnia and Herzegovina", "Bosnia-Herzegovina", "Slovenia", "Montenegro", "North Macedonia", "Albania", "Kosovo", "Greece", "Cyprus", "Romania", "Bulgaria", "Hungary", "Moldova", "Belarus", "Lithuania", "Latvia", "Estonia", "Luxembourg", "Georgia", "Armenia", "Azerbaijan", "Malta", "Andorra", "Liechtenstein", "Faroe Islands", "Gibraltar", "Kazakhstan", "Uzbekistan", "Kyrgyzstan", "Tajikistan", "Turkmenistan"]
## heads that go with a skin and a hair colour: the hair in the photographs may be made darker, never much lighter
const HEADS := [
	{"b": [6, 10, 6, 16], "l": [10, 0, 4, 0], "r": [16, 17, 16], "n": [0, 20, 11, 17], "k": [18, 20]},
	{"b": [6, 10, 10, 4], "l": [10, 4, 0, 0, 11], "r": [16, 17], "n": [0, 11, 20, 17, 5, 9, 18], "k": [18, 9, 19, 20]},
	{"b": [10, 5], "l": [10, 4, 5], "r": [17], "n": [9, 5, 11, 15, 19, 20], "k": [19, 9, 18, 15, 19, 7]},
	{"b": [14], "l": [14, 5], "r": [14], "n": [7, 14, 5, 15], "k": [7, 19, 15, 1, 7, 9]},
	{"b": [14], "l": [14], "r": [14], "n": [7, 14], "k": [13, 3, 7, 14, 2, 1, 15, 7, 13, 3]},
	{"b": [14], "l": [14], "r": [14], "n": [7], "k": [3, 13, 7, 14, 3, 13, 7, 2, 1]},
	{"b": [14], "l": [14], "r": [14], "n": [7], "k": [3, 13, 7, 14, 13, 3, 15, 2]}]


## what he can set for a man himself: [name, what there is]. Kept behind the letters of his looks as numbers: "1n|5,1,2,…"
const FIVE := ["Slim", "Narrow", "Normal", "Broad", "Heavy"]
const PARTS := [["Face and hair", ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39", "40", "41", "42", "43", "44", "45", "46", "47", "48", "49", "50", "51", "52", "53", "54"]],
	["Skin", ["Palest", "Light", "Olive", "Tan", "Brown", "Dark", "Darkest"]], ["Hair colour", ["Blond", "Light", "Brown", "Black", "Red"]],
	["Beard", ["None", "Stubble", "Short", "Full", "Chin", "Moustache"]], ["Jaw", FIVE], ["Nose", ["Small", "Short", "Normal", "Long", "Large"]],
	["Chin", ["Soft", "Short", "Normal", "Strong", "Square"]], ["Brow", ["Flat", "Soft", "Normal", "Strong", "Heavy"]], ["Length of face", ["Round", "Short", "Normal", "Long", "Longest"]],
	["Height", ["170 cm", "173 cm", "176 cm", "179 cm", "182 cm", "185 cm", "188 cm", "191 cm", "194 cm", "197 cm"]], ["Build", ["Thin", "Slim", "Normal", "Strong", "Heavy"]],
	["Boots", ["White", "Black", "Lime", "Orange", "Blue", "Silver", "Pink", "Yellow"]],
	["Haircut", ["As it grows", "Short sides", "Crop", "Bleached top", "High top", "Bun"]], ["Hair volume", ["Flat", "Normal", "Full", "Big", "Huge"]],
	["Wears", ["Nothing more", "Long sleeves", "Sleeves, gloves", "Headband", "Wrist tape", "Sleeves, tape", "Band, black", "Tape, black", "Gloves, black"]]]
const FULL := [-.004, 0.0, .010, .020, .033]                                 # metres
const WEARS := [0, 1, 3, 4, 8, 9, 20, 24, 19]                                # see extras() in shaders/crew.gdshaderinc
const KEEPER := 33                                                           # every keeper: long sleeves and gloves
const HAIR_KEYS := ["b", "l", "n", "k", "r"]
const BOOTS := ["#ffffff", "#161616", "#d8ff3e", "#ff5a1f", "#19c3ff", "#c9d0d8", "#ff2d6f", "#ffd21f"]
const BEARDS := [[0, 0.0], [1, .22], [1, .58], [1, .80], [2, .62], [3, .70]]  # [where, how much]
static var _seen := {}
static var _book := {}                                                      # tools/looks.txt: how well-known men look, by their number


## he looks different from now on: everything drawn of him is thrown away
static func forget(p: Footballer) -> void:
	_seen.erase(p.id)
	for k: String in Studio._have.keys():
		if k.substr(1).get_slice(" ", 0) == str(p.id) and k[0] != "k":
			Studio._have.erase(k)


## the numbers for PARTS that come closest to how he looks now
static func parts(p: Footballer, w: World) -> Array:
	if "|" in p.looks:
		var v := Array(p.looks.get_slice("|", 1).split(",")).map(func(x): return int(x))
		if v.size() == 12:                                                   # set before there were haircuts
			v.append_array([0, 1, 0])
		return v
	var o := of(p, w)
	var five := func(x: float) -> int: return clampi(roundi(x * 2.2) + 2, 0, 4)
	var s: Array = o.shape
	return [o.head, o.skin, HAIR_KEYS.find(o.key), o.beards, five.call(s[0]), five.call(s[2]), five.call(s[3]), five.call(s[4]), five.call(s[1]), clampi(roundi(((p.cm if p.cm > 0 else 183) - 170) / 3.0), 0, 9), clampi(roundi((o.broad - 1.0) / .022) + 2, 0, 4), maxi(0, BOOTS.find("#" + (o.boot as Color).to_html(false))), o.cut, FULL.find(o.full), maxi(0, WEARS.find(o.extra))]


static func _his(p: Footballer, w: World, out: Dictionary) -> void:
	var v := parts(p, w)
	if v.size() != PARTS.size():
		return
	for k in v.size():
		v[k] = clampi(v[k], 0, PARTS[k][1].size() - 1)
	out.head = v[0]
	out.skin = v[1]
	out.tone = TONES[v[1]]
	out.key = HAIR_KEYS[v[2]]
	out.dye = HAIRS[out.key]
	out.beards = v[3]
	out.beard = BEARDS[v[3]][0]
	out.thick = BEARDS[v[3]][1]
	var by := func(k: int) -> float: return (v[k] - 2) * .5
	var s: Array = out.shape.duplicate()
	s[0] = by.call(4)
	s[1] = by.call(8)
	s[2] = by.call(5)
	s[3] = by.call(6)
	s[4] = by.call(7)
	s[6] = by.call(5) * .7
	out.shape = s
	out.tall = _tall(170 + v[9] * 3)
	out.broad = 1.0 + (v[10] - 2) * .022
	out.boot = Color(BOOTS[v[11]])
	out.cut = v[12]
	out.full = FULL[v[13]]
	out.extra = KEEPER if p.pos == 0 else WEARS[v[14]]


## how thick he is at chest, belly and hips, arms, thighs and calves. A centre back is no winger: strength makes chest and arms, speed makes thighs, height makes him lean
static func build(p: Footballer, w: World, broad := 1.0) -> PackedFloat32Array:
	var e := RandomNumberGenerator.new()
	e.seed = hash(p.id * 13 + 3)
	var cm := float(p.cm if p.cm > 0 else 183)
	var strong := clampf((p.s[Footballer.STR] - p.rating) / 14.0 + (p.s[Footballer.STR] - 66) / 40.0, -1, 1)
	var fast := clampf((p.s[Footballer.PACE] - p.rating) / 14.0, -1, 1)
	var lean: float = clampf((cm - 183) / 14.0, -1, 1) * .5 + [.10, 0, -.35, 0, -.25, 0, .15, .30, .30, -.15][p.pos]
	var age := p.years(w.day)
	var boy := clampf((21 - age) / 4.0, 0, 1)
	var old := clampf((age - 31) / 6.0, 0, 1)
	var own := e.randfn(0, .4)                                               # and some are just made like that
	var x: float = strong * .8 - lean + own * .6 - boy * .5
	var wide := broad - 1.0
	return PackedFloat32Array([
		clampf(1.06 + .075 * x + wide, .95, 1.20),
		clampf(1.02 + .045 * x + .06 * old + .03 * own + wide, .93, 1.16),
		clampf(1.17 + .13 * x + wide, .98, 1.35),
		clampf(1.12 + .06 * x + .05 * fast + wide, 1.0, 1.28),
		clampf(1.08 + .05 * x + .04 * fast, .98, 1.22)])


static func _tall(cm: float) -> float:
	return clampf(1.0 + (cm - 183) * .0052, .92, 1.09)


## what is known about how he looks: skin, hair, a style, and how his beard is; "" = nothing
static func known(p: Footballer) -> String:
	if _book.is_empty():
		_book = JSON.parse_string(FileAccess.get_file_as_string("res://data/looks.json"))
	return _book.get(str(p.id), p.looks.get_slice("|", 0))


## which of sixteen looks a man has got. The looks have been dealt out so that no two in a team look alike (tools/deal_looks.gd); who is born later takes the first one
static var _dealt := {}


static func dealt(id: int) -> int:
	if _dealt.is_empty():
		_dealt[-1] = 0
		var f := FileAccess.open("res://data/dealt.bin", FileAccess.READ)
		if f:
			var n := f.get_32()
			var ids := f.get_buffer(n * 4).to_int32_array()
			var k := f.get_buffer(n)
			for i in n:
				_dealt[ids[i]] = k[i]
	return _dealt.get(id, 0)


## head, cut, how full, what he wears: one throw of the dice
## the newer faces that wear the skin and the hair of this photographed head
static var _newer := {}
static func faces(head: int) -> Array:
	if _newer.is_empty():
		var all := Crew.heads()
		for k in all.size():
			if all[k].has("pic"):
				_newer.get_or_add(int(all[k].pic), []).append(k)
	return _newer.get(head, [])


static func _style(d: RandomNumberGenerator, from: Array, tone: int, far: bool, extra: String, age: float, set_ := false) -> Array:
	var head: int = from[d.randi_range(0, from.size() - 1)]
	if far:
		head = [8, 21, 8, 21, 0, 11][d.randi_range(0, 5)]
	head = {"d": 1, "s": 23, "x": 22}.get(extra, head)
	if age > 31 and extra == "" and d.randf() < .10:
		head = 22
	var dark := tone >= 3
	var x := d.randf()
	var cut := 0
	if extra == "" and head != 22 and head != 1:
		cut = 1 if x < .36 else 2 if x < (.54 if dark else .43) else 3 if x < (.59 if dark else .455) else 4 if x < (.67 if dark else .475) else 5 if x < (.70 if dark else .52) else 0
	x = d.randf()
	var full := 0 if x < .15 else 1 if x < .52 else 2 if x < .80 else 3 if x < (.94 if dark else .985) else 4
	if set_:                                                                 # how he wears his hair is known: only the plain cuts
		cut = [0, 1, 1, 2, 2, 0][cut]
		full = clampi(full, 1, 2)
	if cut == 2 or head == 22:
		full = mini(full, 1)
	elif cut == 1 or cut == 3:
		full = mini(full, 3)
	if extra == "a":
		cut = 0
		full = 3 + int(d.randf() < .6)
	x = d.randf()
	var wears := 0
	var long := head in [1, 23] or full >= 3 or cut == 5
	if long and x < .16 and not set_:
		wears = 3 if d.randf() < .5 else 6
	elif x > .80:
		wears = 1
	elif x > .73:
		wears = [4, 5, 7][d.randi_range(0, 2)]
	elif x > .70:
		wears = [2, 8][d.randi_range(0, 1)]
	return [head, cut, full, wears]


static func of(p: Footballer, w: World, deal := -1) -> Dictionary:
	if deal < 0 and _seen.has(p.id):
		return _seen[p.id]
	var d := RandomNumberGenerator.new()
	d.seed = hash(p.id * 7 + 13)
	var land := w.nations[p.nation]
	var far: bool = land in FAR_EAST
	var tone := 1
	var hair := ""
	var extra := ""
	var set_ := known(p)                                                     # what is known about him; behind the line stands what the manager has set
	var face := set_.split(",")                                              # of the best known a head and the shape of the face as well
	set_ = face[0]
	if set_ != "":
		tone = int(set_[0])
		hair = set_[1]
		extra = set_.substr(2, 1) if set_.length() > 2 and not set_[2].is_valid_int() else ""
	else:
		var share: Array = LANDS.get(land, EAST if land in EUROPE else AFRICA if not far else [.05, .50, .45, .0, .0, .0, .0])
		var x := d.randf()
		for k in 7:
			x -= share[k]
			if x <= 0 and share[k] > 0:
				tone = k
				break
	if hair == "":
		var x := d.randf()
		if tone >= 4 or far:
			hair = "k" if x < .97 else "b"
		elif tone == 3:
			hair = "k" if x < .75 else "n"
		elif tone == 2:
			hair = "k" if x < .42 else "n" if x < .93 else "l"
		elif tone == 1:
			hair = "n" if x < .46 else "l" if x < .72 else "k" if x < .82 else "b" if x < .95 else "r"
		else:
			hair = "b" if x < .36 else "l" if x < .62 else "r" if x < .78 else "n"
	var from: Array = HEADS[tone][hair]
	if set_ != "":                                                           # heads with a style of their own only for men who have it
		from = from.filter(func(x): return not x in [1, 2, 22, 23, 16])
	var own := RandomNumberGenerator.new()
	own.seed = hash(p.id * 97 + 1009 * (deal if deal >= 0 else dealt(p.id)))
	var style := _style(own, from, tone, far, extra, p.years(w.first_day) if set_ == "" else 20.0, set_ != "")
	var head: int = style[0]
	if face.size() == 7:
		head = int(face[1])
	var all: Array = [head] + faces(head)                                    # the photographed man and the newer faces that wear his skin and hair
	head = all[own.randi_range(0, all.size() - 1)]
	var t: Vector3 = TONES[tone].lerp(TONES[clampi(tone + (1 if d.randf() < .5 else -1), 0, 6)], d.randf() * .35)
	var c: Color = HAIRS[hair]
	c = c.darkened(d.randf() * .25)
	var out := {"head": head, "tone": t, "dye": c, "boot": Color(BOOTS[d.randi_range(0, 7)]), "tall": _tall(p.cm) if p.cm > 0 else 1.0, "skin": tone, "key": hair, "cut": style[1], "full": FULL[style[2]], "extra": KEEPER if p.pos == 0 else WEARS[style[3]], "broad": clampf(1.0 + (p.s[5] - 68) * .0014, .96, 1.05)}
	# a face of his own: the same head never looks the same twice. Its own dice, so that everything above stays as it was
	var e := RandomNumberGenerator.new()
	e.seed = hash(p.id * 31 + 5)
	var shape := []
	for k in 10:
		shape.append(clampf(e.randfn(0, .52), -1, 1))
	if face.size() == 7:                                                     # jaw, nose, chin, brow, length
		var by := func(k: int) -> float: return (int(face[k]) - 2) * .5
		for q: Array in [[0, 2], [2, 3], [3, 4], [4, 5], [1, 6]]:
			shape[q[0]] = by.call(q[1])
		for k in range(5, 10):
			shape[k] *= .4
		out["light"] = hair
		out["dye"] = HAIRS[hair]
		out["tone"] = TONES[tone]
	out["shape"] = shape
	var x_ := e.randf() + (.10 if p.years(w.first_day) > 26 else -.16 if p.years(w.first_day) < 21 else 0.0)
	var b := 0 if x_ < .46 or far and x_ < .85 else 1 if x_ < .72 else 2 if x_ < .88 else 3 if x_ < .93 else 4 if x_ < 1.085 else 5
	if set_.length() > 2 and set_[-1].is_valid_int():
		b = int(set_[-1])
	out["beards"] = b
	out["beard"] = BEARDS[b][0]
	out["thick"] = BEARDS[b][1] * e.randf_range(.8, 1.05)
	if "|" in p.looks:
		_his(p, w, out)
	out["build"] = build(p, w, float(out.broad))
	if deal < 0:
		_seen[p.id] = out
	return out


## a club's kit as the shaders want it. list: see tools/world.py, dressed()
static func kit(k: Array) -> Dictionary:
	return {"shirt": cloth(k[0]), "sleeve": cloth(k[1]), "shorts": cloth(k[2]), "socks": cloth(k[3]), "trim": cloth(k[4]), "second": cloth(k[5]), "ink": Color(k[6]), "low": Color(k[7]), "edge": Color(k[8]) if k[8] else Color.WHITE, "edged": k[8] != "", "look": int(k[9]), "weave": int(k[10])}


## no cloth is as black as a hole: some light always comes back, or there are no folds
static func cloth(c: String) -> Color:
	var x := Color(c)
	var much := maxf(x.r, maxf(x.g, x.b))
	return x if much >= .145 else x.lerp(Color(.150, .156, .170), 1.0 - much / .145)
