class_name Club extends RefCounted
var i := 0                                                                   # place in World.clubs
var id := 0
var name := ""
var short := ""
var code := ""
var league := 0
var seats := 9000
var ground := ""
var home_kit := []                                                           # colours, see tools/world.py
var away_kit := []
var men: Array[Footballer] = []
var fame := 60.0                                                             # how good people think the club is: follows its strength slowly
var fans := 9000.0                                                           # how many would come to a match
var cash := 0.0                                                              # what it can spend on players
var plan := Plan.new()
var power := PackedFloat32Array([60, 60, 60, 60])                            # attack, midfield, defence, goal of the best eleven
var level := 60.0                                                            # one number for all that
var due := 0                                                                 # when its best eleven is looked for again
var row := PackedInt32Array([0, 0, 0, 0, 0, 0, 0])                           # played, won, drawn, lost, goals for, against, points
var last := ""                                                               # the last results: WWDLW
var manner := -1                                                             # how its manager plays, a number of Manner; -1 = not looked at yet
var titles := []                                                             # years


func played(gf: int, ga: int) -> void:
	row[0] += 1
	row[4] += gf
	row[5] += ga
	if gf > ga:
		row[1] += 1
		row[6] += 3
	elif gf == ga:
		row[2] += 1
		row[6] += 1
	else:
		row[3] += 1
	last = (last + ("W" if gf > ga else "D" if gf == ga else "L")).right(5)


func clear_row() -> void:
	row = PackedInt32Array([0, 0, 0, 0, 0, 0, 0])
	last = ""


## looks for the best eleven again
func look(today: int) -> void:
	plan.pick(men, today)
	power = plan.numbers()
	level = Plan.one(power)
	due = today + 18 + i % 7


func wages() -> float:
	var w := 0.0
	for p in men:
		w += p.wage
	return w
