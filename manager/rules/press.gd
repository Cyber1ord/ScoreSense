class_name Press
## Questions of the newspapers, and what an answer does. Every answer has two sides; nothing is only good.
## [the occasion, the question, three answers: [what he says, the mood of his men, the trust of the board, spirit of his men, spirit of the others, what is written about it]]
const ALL := [
	["derby", "%s, against %s. Is this the match of the season?", [
		["We will win it", 3, 0, .020, .020, "Big words. Your men love them, and so do theirs"],
		["Three points like any other day", 0, 1, 0.0, 0.0, "The board likes a cool head. The supporters wanted more"],
		["They are the favourites", -2, -1, -.010, -.025, "They read it and take it easier. Your men did not like it"]]],
	["big", "%s are stronger on paper. How do you stop them?", [
		["We attack them", 3, 0, .015, .010, "Your men walk taller. The others have read it too"],
		["Eleven men behind the ball", -1, 1, 0.0, -.012, "Nobody cheers, but everybody understands"],
		["Ask me after the match", 0, -1, 0.0, 0.0, "They write what they like. The board wanted an answer"]]],
	["bad", "%d matches without a win. Is your job in danger?", [
		["It is my fault, not the players'", 5, -2, .015, 0.0, "Your men stand behind you. The board has heard it as well"],
		["Some of them have to do more", -4, 2, .010, 0.0, "The board agrees. The dressing room is quiet"],
		["We play well, the goals will come", 1, -1, 0.0, 0.0, "Your men nod. Not everybody believes it"]]],
	["good", "%d wins in a row. Are you the best team now?", [
		["Yes, and we stay there", 3, 1, .010, .025, "Everybody is happy, and the next ones want to be the first to beat you"],
		["We have won nothing yet", -1, 2, 0.0, 0.0, "The board likes it. Your men wanted to hear more"],
		["Praise the men, not me", 3, 0, 0.0, .010, "They have cut it out and hung it up"]]],
	["final", "The final of the %s. What have you told your men?", [
		["Enjoy it", 3, 0, .012, 0.0, "They laugh in training"],
		["Second place is nothing", -2, 1, .025, 0.0, "Nobody laughs in training. They are ready"],
		["That stays between us", 1, 0, 0.0, 0.0, "The papers have nothing to write"]]],
	["new", "%s was expensive. Is he worth it?", [
		["He will show you", 2, 0, 0.0, 0.0, "He has read it and wants to repay you"],
		["Give him time", 1, -1, 0.0, 0.0, "He is grateful. The board would like it faster"],
		["At that price he has to", -3, 2, .005, 0.0, "The board is glad to hear it. He is not"]]]]
const REST := 9                                                              # so many days without questions afterwards


## what they would ask today: [number in ALL, the question, a man or null], or nothing
static func occasion(c: Career) -> Array:
	var m := c.next_match()
	if m.is_empty() or m[0] - c.w.day > 2 or c.sacked:
		return []
	var it: Club = c.w.clubs[m[2] if m[1] == c.club.i else m[1]]
	if m.size() > 5 and c.cup_of(m).rounds[m[Cup.ROUND]].left == 2:
		return [4, ALL[4][1] % c.cup_of(m).name, null]
	var r := Rivals.of(c.club, it)
	if r[0] >= 2:
		return [0, ALL[0][1] % [r[1] if r[1] else "The old rivals", it.short], null]
	var last := c.club.last
	var dry := 0
	while dry < last.length() and last[-1 - dry] != "W":
		dry += 1
	if dry >= 4:
		return [2, ALL[2][1] % dry, null]
	if c.running >= 4:
		return [3, ALL[3][1] % c.running, null]
	if it.level - c.club.level > 3.5:
		return [1, ALL[1][1] % it.short, null]
	var bought: Array = c.press.get("new", [])
	if not bought.is_empty() and c.w.day - int(bought[1]) < 14 and not c.press.get("asked", []).has(bought[0]):
		for p in c.club.men:
			if p.id == bought[0]:
				return [5, ALL[5][1] % p.last(), p]
	return []


## he has spoken. What is written about it
static func answer(c: Career, k: int) -> String:
	var q: Array = c.press.now
	var a: Array = ALL[q[0]][2][k]
	var one: Footballer = null
	for p in c.club.men:
		if p.id == q[2]:
			one = p
	for p in c.club.men:
		if q[2] < 0 or p == one:
			p.mood = clampf(p.mood + a[1] * (2.0 if one else 1.0), 5, 100)
	c.trust = clampf(c.trust + a[2], 10, 100)                                # words alone cost nobody his job
	c.press.words = [c.w.day, a[3], a[4]]                                    # it lasts until the next match
	c.press.erase("now")
	c.press.day = c.w.day
	if one:
		c.press.asked = c.press.get("asked", []) + [one.id]
	return a[5]
