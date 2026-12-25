class_name Day
## A day is one whole number: days since 1 January 1970.
const MONTHS := ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
const WEEK := ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


static func of(y: int, m: int, d: int) -> int:
	@warning_ignore("integer_division")
	return Time.get_unix_time_from_datetime_dict({"year": y, "month": m, "day": d, "hour": 0, "minute": 0, "second": 0}) / 86400


## [year, month, day]
static func parts(n: int) -> PackedInt32Array:
	var d := Time.get_date_dict_from_unix_time(n * 86400)
	return PackedInt32Array([d.year, d.month, d.day])


## 0 = Monday
static func week(n: int) -> int:
	return posmod(n + 3, 7)


static func year(n: int) -> int:
	return parts(n)[0]


static func age(born: int, today: int) -> int:
	var a := parts(born)
	var b := parts(today)
	return b[0] - a[0] - (1 if b[1] * 32 + b[2] < a[1] * 32 + a[2] else 0)


## Thu 24 December 2026
static func long(n: int) -> String:
	var p := parts(n)
	return "%s %d %s %d" % [WEEK[week(n)].left(3), p[2], MONTHS[p[1] - 1], p[0]]


## Fri 25 Dec
static func brief(n: int) -> String:
	var p := parts(n)
	return "%s %d %s" % [WEEK[week(n)].left(3), p[2], MONTHS[p[1] - 1].left(3)]


## Sunday 27 December
static func full(n: int) -> String:
	var p := parts(n)
	return "%s %d %s" % [WEEK[week(n)], p[2], MONTHS[p[1] - 1]]


## 27 December
static func date(n: int) -> String:
	var p := parts(n)
	return "%d %s" % [p[2], MONTHS[p[1] - 1]]


## the next day with this month and day, today or later
static func next(m: int, d: int, today: int) -> int:
	var y := year(today)
	var n := of(y, m, d)
	return n if n >= today else of(y + 1, m, d)
