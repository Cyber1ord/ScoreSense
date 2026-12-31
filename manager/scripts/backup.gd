class_name Backup
## A career in one file that he can put wherever he likes: into another folder, on another phone, or into a cloud that shows up in the phone's own file window.
## It is a ZIP with the saved career, the pictures he has chosen and a page that says what it is. No account, no password, nothing is sent by the game itself.
const HERE := "user://career.sav"
const TMP := "user://backup.zip"
const LAST := "user://before_restore.zip"                                    # what was here before he fetched another one
const MOST := 60 << 20


static func info(c: Career) -> Dictionary:
	return {"club": c.club.name, "day": c.w.day, "level": Career.LEVELS[c.level], "won": c.honours.size(), "place": c.league().place(c.w, c.club.i), "league": c.league().name, "at": int(Time.get_unix_time_from_system()), "form": Keep.VERSION}


static func name_(c: Career) -> String:
	var p := Day.parts(c.w.day)
	var s := ""
	for x in c.club.short:
		s += x if x.is_valid_identifier() or x.is_valid_int() or x == " " else ""
	return "ProofPick Manager %s %d-%02d-%02d.zip" % [s.strip_edges(), p[0], p[1], p[2]]


static func pack(c: Career, to := TMP) -> PackedByteArray:
	if not Keep.save("user://backup.sav", c):
		return PackedByteArray()
	var z := ZIPPacker.new()
	if z.open(to) != OK:
		return PackedByteArray()
	var files := {"what.json": JSON.stringify(info(c)).to_utf8_buffer(), "career.sav": FileAccess.get_file_as_bytes("user://backup.sav")}
	for f in DirAccess.get_files_at(Photo.DIR) if DirAccess.dir_exists_absolute(Photo.DIR) else PackedStringArray():
		if f.ends_with(".webp"):
			files["faces/" + f] = FileAccess.get_file_as_bytes(Photo.DIR + "/" + f)
	for f: String in files:
		z.start_file(f)
		z.write_file(files[f])
		z.close_file()
	z.close()
	for end: String in ["", ".old", ".new"]:
		if FileAccess.file_exists("user://backup.sav" + end):
			DirAccess.remove_absolute("user://backup.sav" + end)
	return FileAccess.get_file_as_bytes(to)


## what is in this file: {what, career, faces}, or a word for him about what is wrong with it. Nothing of the career here is touched
static func open(b: PackedByteArray):
	if b.size() < 100 or b.size() > MOST or b[0] != 0x50 or b[1] != 0x4b:
		return "This is not a backup of ProofPick Manager"
	var f := FileAccess.open(TMP, FileAccess.WRITE)
	if f == null:
		return "There is no room on the phone"
	f.store_buffer(b)
	f.close()
	var z := ZIPReader.new()
	if z.open(TMP) != OK:
		return "This file is damaged"
	var out := {"faces": {}}
	var there := z.get_files()
	if not there.has("what.json") or not there.has("career.sav"):
		z.close()
		return "This is not a backup of ProofPick Manager"
	var what = JSON.parse_string(z.read_file("what.json").get_string_from_utf8())
	var sav := z.read_file("career.sav")
	for n in there:                                                          # only pictures with names the game gives itself
		if n.begins_with("faces/") and Photo.good_name(n.get_file()) and n == "faces/" + n.get_file():
			out.faces[n.get_file()] = z.read_file(n)
	z.close()
	if not what is Dictionary or sav.size() < 100:
		return "This file is damaged"
	if int(what.get("form", 0)) > Keep.VERSION:
		return "It was made with a newer version of the game"
	f = FileAccess.open("user://backup.sav", FileAccess.WRITE)
	f.store_buffer(sav)
	f.close()
	var c := Keep.read("user://backup.sav")
	DirAccess.remove_absolute("user://backup.sav")
	if c == null:
		return "This file is damaged"
	out.what = info(c)
	out.what.at = int(what.get("at", 0))
	out.career = c
	return out


## this career takes the place of the one that is here. The one that was here is kept, for one time back
static func put(x: Dictionary, now: Career) -> bool:
	if now:
		pack(now, LAST)
	if not Keep.save(HERE, x.career):
		return false
	DirAccess.make_dir_recursive_absolute(Photo.DIR)
	for n: String in x.faces:
		if Photo.read(x.faces[n]) == null:
			continue
		var f := FileAccess.open(Photo.DIR + "/" + n, FileAccess.WRITE)
		if f:
			f.store_buffer(x.faces[n])
			f.close()
	Photo._have.clear()
	return true


static func can() -> bool:
	return DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG_FILE)


## the phone asks him where the file should go. then(word) says how it went
static func send(c: Career, then: Callable) -> bool:
	var b := pack(c)
	if b.is_empty():
		return false
	return DisplayServer.file_dialog_show("Keep the career", "", name_(c), false, DisplayServer.FILE_DIALOG_MODE_SAVE_FILE, ["*.zip;Backup;application/zip"], func(ok: bool, files: PackedStringArray, _k: int):
		if not ok or files.is_empty():
			return
		var f := FileAccess.open(files[0], FileAccess.WRITE)
		var good := f != null and f.store_buffer(b)
		if f:
			f.close()
		then.call_deferred("Your career is in the file" if good else "The file could not be written")) == OK


## then(x): what open() gives
static func fetch(then: Callable) -> bool:
	return DisplayServer.file_dialog_show("Fetch a career", "", "", false, DisplayServer.FILE_DIALOG_MODE_OPEN_FILE, ["*.zip;Backup;application/zip"], func(ok: bool, files: PackedStringArray, _k: int):
		if ok and not files.is_empty():
			var f := FileAccess.open(files[0], FileAccess.READ)
			then.call_deferred(Backup.open(f.get_buffer(mini(f.get_length(), MOST + 1))) if f else "This file cannot be opened")) == OK
