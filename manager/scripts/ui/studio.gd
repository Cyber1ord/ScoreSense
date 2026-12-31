class_name Studio extends SubViewport
## Takes the pictures for cards and tiles, unseen: faces, kits without a man, men in the middle of a movement. Up to six stand beside each other (men in a movement: two, they need a lot of memory),
## one photograph is taken of them all and cut into pieces. Every picture is taken once and kept for a while.
signal taken
## metres: how broad, how high, where the middle is, from man to man; then dots for a metre, how many pictures are kept, and how many are taken at once
const SORTS := {"face": [.47, .47, 0.0, .84, 360.0, 170, 6], "kit": [.74, 1.10, 1.035, .86, 470.0, 54, 4], "act": [2.0, 2.5, 1.12, 2.3, 270.0, 14, 2]}
static var world: World
static var _have := {}                                                       # name of the picture: [picture, when somebody last looked at it]
static var _want: Array = []                                                 # [name, sort, player, kit, pose, turned]
static var _blank: ImageTexture
var cam := Camera3D.new()
var crew := Crew.new()
var busy := false
var off := false


func _ready() -> void:
	transparent_bg = true
	own_world_3d = true
	msaa_3d = Viewport.MSAA_4X
	render_target_update_mode = SubViewport.UPDATE_DISABLED
	size = Vector2i(64, 64)
	add_child(cam)
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.cull_mask = 1
	cam.near = 1
	cam.far = 80
	crew.dress([Looks.kit(["#7f8894", "#7f8894", "#7f8894", "#7f8894", "#ffffff", "#7f8894", "#ffffff", "#ffffff", "", 0, 0])])
	add_child(crew)
	off = DisplayServer.get_name() == "headless"


## the face of a player in his club's shirt
static func face(p: Footballer) -> Texture2D:
	var own := Photo.of(p)
	return own if own else _find("f%d %d" % [p.id, p.club], "face", p, [], "")


## 0 = home, 1 = away
static func kit(c: Club, away := false) -> Texture2D:
	return _find("k%d %s" % [c.id, away], "kit", null, c.away_kit if away else c.home_kit, "")


## a player held still in the middle of a movement: one of data/poses.json
static func act(p: Footballer, pose: String, turned := .8) -> Texture2D:
	return _find("a%d %d %s" % [p.id, p.club, pose], "act", p, [], pose, turned)


static func _find(name_: String, sort: String, p: Footballer, kit_: Array, pose: String, turned := 0.0) -> Texture2D:
	var h = _have.get(name_)
	if h:
		h[1] = Engine.get_process_frames()
		return h[0]
	for q: Array in _want:
		if q[0] == name_:
			return null
	_want.append([name_, sort, p, kit_, pose, turned])
	if _want.size() > 60:                                                    # rows that ran past long ago
		_want.pop_front()
	return null


## another world: other men have the same names
static func forget() -> void:
	_have.clear()
	_want.clear()


static func worn(p: Footballer) -> Array:
	if world and p.club == Youth.HERE:
		return world.clubs[world.me].home_kit if p.pos else Kits.keeper(world.clubs[world.me].home_kit, world.clubs[world.me].away_kit, 0)
	if world == null or p.club < 0:
		return ["#59636f", "#59636f", "#59636f", "#59636f", "#dfe4ea", "#59636f", "#ffffff", "#ffffff", "", 0, 0]
	var c := world.clubs[p.club]
	return c.home_kit if p.pos else Kits.keeper(c.home_kit, c.away_kit, 0)


func _process(_dt: float) -> void:
	if busy or _want.is_empty():
		return
	if off:                                                                  # tests without a screen
		if _blank == null:
			_blank = ImageTexture.create_from_image(Image.create_empty(4, 4, false, Image.FORMAT_RGBA8))
		for q: Array in _want:
			_have[q[0]] = [_blank, 0]
		_want.clear()
		taken.emit()
		return
	busy = true
	await _shoot()
	busy = false


func _shoot() -> void:
	var sort: String = _want[-1][1]
	var some := []
	var suits := []
	var room: int = SORTS[sort][6]
	for k in range(_want.size() - 1, -1, -1):                                # what was asked for last is seen now
		var q: Array = _want[k]
		if q[1] != sort:
			continue
		var kit_: Array = q[3] if q[3] else Studio.worn(q[2])
		var s := suits.find(kit_)
		if s < 0:
			if suits.size() >= 6:
				continue
			s = suits.size()
			suits.append(kit_)
		some.append([q, s])
		_want.remove_at(k)
		if some.size() >= room:
			break
	var z: Array = SORTS[sort]
	crew.only_cloth = sort == "kit"
	crew.dress(suits.map(Looks.kit))
	var turns: Array[Quaternion] = []
	for i in some.size():
		var q: Array = some[i][0]
		var p: Footballer = q[2]
		var who := {"head": 0, "number": -1}
		if p:
			who = Looks.of(p, world).duplicate()
			who["number"] = p.num if sort == "act" else -1
		if i < crew.men.size():
			crew.change(i, who, some[i][1])
		else:
			crew.add(who, some[i][1])
		var m := crew.men[i]
		m.visible = true
		m.px = 1000
		m.position = Vector3((i - (room - 1) * .5) * z[3], 0, 0)
		m.yaw = 0.0
		for f in 12:
			m.face[f] = 0
		var hips: Vector3
		match sort:
			"face":
				m.position.y = -1.665 * m.size.y
				m.yaw = .22 if p.id % 2 else -.22
				m.feel("happy", .22)
				m.feel("raise", .10)
				hips = People.idle(turns, "stand", float(absi(p.id) % 90) * .1)
			"kit":
				hips = People.idle(turns, "stand", 1.0)
			"act":
				m.yaw = q[5]
				m.feel("effort", .45)
				if "@" in q[4]:                                              # out of a calm movement: "stretch@2.1", at so many seconds
					m.feel("effort", 0.0)
					m.feel("happy", .2)
					hips = People.idle(turns, q[4].get_slice("@", 0), float(q[4].get_slice("@", 1)))
				else:
					hips = People.still(turns, q[4])
		crew.pose(m, hips, turns, 0.0, i == some.size() - 1)
	for i in range(some.size(), crew.men.size()):
		crew.men[i].visible = false
	crew._shown.clear()
	crew.sort_men()
	var dots: float = z[4]
	var want := Vector2i(roundi(room * z[3] * dots), roundi(z[1] * dots))
	if size != want:
		size = want
	cam.size = z[1]
	cam.position = Vector3(0, z[2], 40)
	render_target_update_mode = SubViewport.UPDATE_ONCE
	await RenderingServer.frame_post_draw
	var img := get_texture().get_image()
	if img == null or img.is_empty():
		return
	var w := roundi(z[0] * dots)
	for i in some.size():
		var x := roundi((i + .5) * z[3] * dots - w * .5)
		var piece := img.get_region(Rect2i(x, 0, w, want.y))
		piece.generate_mipmaps()
		_have[some[i][0][0]] = [ImageTexture.create_from_image(piece), Engine.get_process_frames()]
	_tidy(sort[0], z[5])
	taken.emit()


## the pictures nobody has looked at for the longest time go
static func _tidy(letter: String, most: int) -> void:
	var all := _have.keys().filter(func(k): return k.begins_with(letter))
	if all.size() <= most:
		return
	all.sort_custom(func(a, b): return _have[a][1] < _have[b][1])
	for k: String in all.slice(0, all.size() - most * 4 / 5):
		_have.erase(k)
