# Backup: save the record, load it back

Approved in chat on 23 Dec 2026 ("Build"), after a mockup of the four screens.

## Why
The app could export all its data but not load it back, and Android's own backup is off on purpose. A lost phone or a removed app would take every saved
prediction, shuffle set, Single pick and SportyBet record with it, and 155 of his 410 slip picks (the other 255 are built into the app).

## What
- **Save backup** (Settings, Backup) makes one zip, about 2 MB: one CSV per table. It replaces "Download all data"; the same file is the one to send for analysis. After saving, the phone's own
  "send to" list opens, because a file that stays on the phone is lost with the phone.
- **Load backup**: pick the file, see what it would add (in the file, already here, will add), press Load it.
- **Reminder** on My model when the last backup is more than 7 days old, or there is none and the record is older than 7 days.

## Rules
- Loading only adds what is missing. A row this phone already has stays as it is. All or nothing: any error leaves the app as it was.
- Never in the file: keys, tokens, the PIN, the app's temporary copies (`snapshots`, `pred_rev.snap`). The same are refused when a file brings them: a snapshot is a pickle, which must never be read from outside.
- Names of tables and columns come from the app, never from the file. `sources` and `fpl_news` are in the file for analysis but not loaded (built in, or replaced at each Refresh).
- The file goes into a side database first, where the app's own start-up fixes bring it up to date, so an older export (21 Dec) loads correctly too.
- Three logs and the slip picks are read in the order they were saved, so they are put back in time order after a load.
- A finished game that has no price here gets the one from the file. That is the only change to an existing row.

## Approaches looked at
1. Add what is missing (chosen): loading an old file by mistake cannot wipe newer picks. Cost: something deleted after the backup comes back.
2. Replace everything, with an undo: simpler to explain, but one wrong tap loses newer picks until the undo is found.
3. A copy of the database file: smallest code, but it would carry pickles and keys, and a damaged or foreign file could break the app.

## Parts
`scoresense/backup.py` (save, read, compare, load, reminder), routes and screens in `web.py`, `MainActivity.kt` (any file type when the page asks for a zip; "send to" list after a backup is saved).
