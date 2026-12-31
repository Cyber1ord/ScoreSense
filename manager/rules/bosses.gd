class_name Bosses
## The managers of the other clubs. Their names are invented: no real person is meant. When a club changes its manager, it also changes how it plays.


static func name_(c: Club, w: World, turn: int) -> String:
	var d := RandomNumberGenerator.new()
	d.seed = hash([c.id, "boss", turn])
	var own := -1
	var land: String = w.leagues[c.league].land
	for k: int in w.names:
		if w.nations[k] == land:
			own = k
	var n: Array = w.names.get(own if own >= 0 and d.randf() < .7 else w.names.keys()[d.randi_range(0, w.names.size() - 1)])
	return "%s %s" % [n[0][d.randi_range(0, n[0].size() - 1)], n[1][d.randi_range(0, n[1].size() - 1)]]


## the new man has an idea of his own: never the one that was there
static func comes(c: Club, w: World, turn: int) -> int:
	var was := Manner.of(c, w)
	var d := RandomNumberGenerator.new()
	d.seed = hash([c.id, "way", turn])
	c.manner = posmod(was + d.randi_range(1, Manner.ALL.size() - 1), Manner.ALL.size())
	return c.manner
