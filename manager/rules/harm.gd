class_name Harm
## Injuries: what it is, how many days, how often.
const KINDS := [["a knock", 2, 5, 34], ["a thigh strain", 8, 21, 20], ["a pulled hamstring", 14, 35, 14], ["a twisted ankle", 7, 24, 13], ["a groin strain", 9, 24, 8], ["a calf strain", 8, 22, 7], ["a broken toe", 25, 45, 1.5], ["a torn meniscus", 40, 80, 1.3], ["a cruciate tear", 170, 260, .8]]


static func happens(p: Footballer, today: int, dice: RandomNumberGenerator, quicker := 0.0) -> void:
	var sum := 0.0
	for k: Array in KINDS:
		sum += k[3]
	var x := dice.randf() * sum
	for k: Array in KINDS:
		x -= k[3]
		if x <= 0:
			p.what = k[0]
			p.hurt = today + maxi(2, roundi(dice.randi_range(k[1], k[2]) * (1.0 - quicker)))
			return
