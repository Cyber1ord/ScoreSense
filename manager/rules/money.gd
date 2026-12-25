class_name Money
## Where a club's money comes from and where it goes. All sums in euros.


static func tv_year(l: League) -> float:
	return 62e6 * pow(l.rich, 1.5) + .9e6 * pow(l.rich, .3)


static func win(l: League) -> float:
	return Market.tidy(1.9e6 * pow(l.rich, 1.5))


static func place(l: League, at: int) -> float:
	var n := maxi(2, l.clubs.size())
	return Market.tidy(38e6 * pow(l.rich, 1.5) * (n - at) / (n - 1.0))


static func price(c: Club, l: League) -> float:
	return 36.0 * pow(l.rich, .12) * exp((c.fame - 75) / 34.0) * (1.0 + .3 * smoothstep(74, 86, c.fame))


## how many come to a match
static func crowd(home: Club, away: Club, l: League, dice: RandomNumberGenerator = null) -> int:
	var x := home.fans * (1.0 + (away.fame - home.fame) * .012) * (1.0 + (home.last.count("W") - home.last.count("L")) * .02)
	if dice:
		x *= dice.randf_range(.95, 1.04)
	return int(clampf(x, home.seats * .12, home.seats * .995))


## the name on the shirt, a year
static func shirt(c: Club, l: League) -> float:
	return Market.tidy(46e6 * pow(l.rich, .9) * exp((c.fame - 87) / 9.0))


## everything else that carries the club's name, a year
static func shop(c: Club, l: League) -> float:
	return Money.shirt(c, l) * 1.25


## staff, lawns, light, buildings: a year
static func upkeep(c: Club, l: League, levels: int) -> float:
	return c.seats * 320.0 * pow(l.rich, .6) + 26e6 * l.rich * exp((c.fame - 80) / 12.0) + levels * .9e6 * pow(l.rich, .8)


static func travel(l: League) -> float:
	return Market.tidy(60000 * pow(l.rich, .5))


## €48.2m, €950,000, €12,500
static func text(x: float, short_ := true) -> String:
	var a := absf(x)
	var sign_ := "−" if x < -.5 else ""
	if a >= 1e9:
		return "%s€%.2fbn" % [sign_, a / 1e9]
	if a >= 999500 and short_:
		var m := a / 1e6
		return "%s€%sm" % [sign_, ("%.1f" % m).trim_suffix(".0") if m < 99.95 else str(roundi(m))]
	return sign_ + "€" + Money.dots(roundi(a))


## for narrow columns: €46m, €150k, €900
static func brief(x: float) -> String:
	if absf(x) >= 999500 or absf(x) < 1000:
		return Money.text(x)
	return "%s€%dk" % ["−" if x < 0 else "", roundi(absf(x) / 1000)]


static func dots(n: int) -> String:
	var s := str(absi(n))
	var out := ""
	while s.length() > 3:
		out = "," + s.right(3) + out
		s = s.left(s.length() - 3)
	return ("-" if n < 0 else "") + s + out
