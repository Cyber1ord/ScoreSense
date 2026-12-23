"""One small file with everything a lost phone would take with it, and the way back.

Save: one CSV per table in a zip, without keys, tokens, the PIN and the app's own temporary copies. The same file is the one to share for analysis.
Load: the file goes into a side database first, where the app's own start-up fixes bring it up to date. Then the rows this phone is missing are added, in one
step that either finishes or changes nothing. Names of tables and columns always come from the app, never from the file."""
import csv
import io
import os
import re
import zipfile
import zlib
from datetime import date, datetime
from html import escape

from scoresense import housekeeping, shipped, version
from scoresense.db import connect, init_schema
from scoresense.sources import get_setting

LAST = "backup_last"                       # when the last backup was saved
REMIND_DAYS = 7
MAX_FILE, MAX_OPEN = 200_000_000, 600_000_000     # bytes: the zip, and what is inside it once opened
SECRET = re.compile(r"key|token|pin|secret|passw|salt|hash|auth|cookie", re.I)
EMPTY = "\\e"                              # an empty text; an empty cell means "no value"
CACHE = {"snapshots"}                      # finished pages kept as pickles: rebuilt in seconds, and a pickle from outside must never be opened
NOT_COPIED = {("pred_rev", "snap")}        # a copy of a whole game card: the same
NOT_LOADED = CACHE | {"sources", "fpl_news"}      # in the file for analysis only: built into the app, and replaced at every Refresh
# When two rows are the same thing, where the table's own key does not say it: one forecast a game; a game's history comes from one phone, whole; a price line that was only seen again
SAME = {"predictions": ["fixture_date", "home", "away"], "pred_rev": ["date", "home", "away"], "line_hist": ["source", "date", "home", "away", "p_h", "p_d", "p_a", "fetched", "ts"]}
IN_ORDER = {"prediction_ledger": "created_at", "odds_snapshots": "observed_at", "line_hist": "COALESCE(ts, fetched)"}      # read back in the order they were saved
WHAT = (("Slip picks", ("my_picks",)), ("Stakes", ("ticket_stakes",)), ("Saved predictions", ("prediction_ledger",)), ("Shuffle sets", ("shuffle_log",)),
        ("Single picks", ("single_pick",)), ("SportyBet picks", ("sporty_picks",)), ("Past results", ("matches", "bb_games", "cup_games")), ("Name fixes", ("aliases",)))
ONE = {"Name fixes": "name fix"}           # the others only lose their s
REST = "Prices, logs, settings"


DAMAGED = "That file is damaged. Save a new backup, or pick another file."


class NotABackup(ValueError):
    """The file cannot be used; the text says why, in words for the screen."""


def make_tables(conn):
    """Most tables are made the first time a feature is used, so a new phone does not have them yet. A backup needs them all."""
    from scoresense import apifootball, bbinjuries, buzz, extlines, gradelog, onepick, pricelog, residual, shufflelog, smallleagues, sporty
    init_schema(conn)
    for part in (apifootball, bbinjuries, buzz, extlines, gradelog, onepick, pricelog, residual, shufflelog, sporty):
        part.ensure(conn)
    conn.executescript(smallleagues.SCHEMA)
    conn.commit()


def ready(conn, today):
    """The app's own tables and clean-up, done before its rows meet those of a file. A fix that is still due must run on this phone's own rows only."""
    make_tables(conn)
    housekeeping.run(conn, today)


def _tables(conn):
    """{table: (its columns, the columns that tell two rows apart)}: the table's own key when it has one, else the whole row."""
    out = {}
    for (t,) in conn.execute("SELECT name FROM main.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall():
        info = conn.execute(f'PRAGMA main.table_info("{t}")').fetchall()
        key = SAME.get(t) or [r[1] for r in info if r[5]]
        if not key:
            only = [i[1] for i in conn.execute(f'PRAGMA main.index_list("{t}")') if i[2]]
            key = [r[2] for r in conn.execute(f'PRAGMA main.index_info("{only[0]}")')] if only else []
        out[t] = ([r[1] for r in info], key or [r[1] for r in info])
    return out


# ------------------------------------------------------------------ save
def save(conn, out, now=None):
    """Writes the backup to `out`, a path or an open file."""
    now = now or datetime.now()
    notes = ["ProofPick backup", f"Saved {now:%Y-%m-%d %H:%M}", version.label(), "",
             "One CSV per table. An empty cell means no value; \\e means an empty text. Keys, tokens and the PIN are left out, and so is the part of a source's web address after the question mark.", ""]
    conn.execute("BEGIN")                  # one moment in time for the whole file, even while a Refresh is saving
    try:
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for t, (cols, _) in _tables(conn).items():
                if t in CACHE:
                    continue
                cols = [c for c in cols if (t, c) not in NOT_COPIED]
                n, url = 0, cols.index("url") if t == "sources" else None
                with z.open(t + ".csv", "w") as raw, io.TextIOWrapper(raw, "utf-8", newline="") as text:
                    w = csv.writer(text)
                    w.writerow(cols)
                    for row in conn.execute("SELECT {} FROM \"{}\" ORDER BY rowid".format(", ".join(f'"{c}"' for c in cols), t)):
                        row = [EMPTY if v == "" else v for v in row]
                        if t == "settings" and SECRET.search(str(row[0])):
                            continue
                        if url is not None:
                            row[url] = str(row[url] or "").split("?")[0]
                        w.writerow(row)
                        n += 1
                notes.append(f"{t}: {n} rows")
            z.writestr("README.txt", "\n".join(notes) + "\n")
    finally:
        conn.rollback()


# ------------------------------------------------------------------ load
def forget(side):
    """Removes the side database."""
    for x in ("", "-wal", "-shm", "-journal"):
        if os.path.exists(side + x):
            os.remove(side + x)


def _start(z):
    """The first lines of README.txt, or NotABackup."""
    try:
        head = z.open("README.txt").read(2000).decode("utf-8", "replace")
    except KeyError:
        head = ""
    if not head.startswith("ProofPick"):
        raise NotABackup("That file is not a ProofPick backup.")
    at = re.search(r"^Saved (\S+ \S+)$", head, re.M)
    try:
        return f"{datetime.strptime(at[1], '%Y-%m-%d %H:%M') if at else datetime(*z.getinfo('README.txt').date_time[:5]):%Y-%m-%d %H:%M}"      # an older export does not say
    except ValueError:
        raise NotABackup(DAMAGED) from None


def read(src, side, today):
    """Puts the file into the side database and brings it up to date there; the app itself is not touched. Returns {"side", "saved", "today"}. Raises NotABackup."""
    forget(side)
    try:
        with zipfile.ZipFile(src) as z:
            saved, conn = _start(z), connect(side)
            try:
                make_tables(conn)
                _fill(conn, z)
                ready(conn, today)         # the fixes an older file still needs
            finally:
                conn.close()
    except NotABackup:
        forget(side)
        raise
    except (zipfile.BadZipFile, zlib.error, csv.Error, UnicodeError, EOFError, NotImplementedError, RuntimeError) as e:
        forget(side)
        known = isinstance(e, zipfile.BadZipFile) and "not a zip" in str(e).lower()
        raise NotABackup("That file is not a ProofPick backup." if known else DAMAGED) from e
    return {"side": side, "saved": saved, "today": today}


def _fill(conn, z):
    there = {i.filename: i for i in z.infolist()}
    take = {t: v for t, v in _tables(conn).items() if t + ".csv" in there and t not in NOT_LOADED}
    if sum(there[t + ".csv"].file_size for t in take) > MAX_OPEN:
        raise NotABackup("That file is too big to be a ProofPick backup.")
    for t in _tables(conn):
        conn.execute(f'DELETE FROM "{t}"')               # what every new app starts with is not part of the file
    limit = csv.field_size_limit(50_000_000)
    try:
        for t, (cols, key) in take.items():
            with io.TextIOWrapper(z.open(t + ".csv"), "utf-8", newline="") as text:
                rows = csv.reader(text)
                head = next(rows, [])
                use = [(head.index(c), c) for c in cols if c in head and (t, c) not in NOT_COPIED]
                if not use or (key != cols and not set(key) <= {c for _, c in use}):
                    continue
                conn.executemany('INSERT OR IGNORE INTO "{}" ({}) VALUES ({})'.format(t, ", ".join(f'"{c}"' for _, c in use), ", ".join("?" * len(use))),
                                 ([None if r[i] == "" else "" if r[i] == EMPTY else r[i] for i, _ in use] for r in rows if len(r) == len(head)))
    finally:
        csv.field_size_limit(limit)
    for (k,) in conn.execute("SELECT key FROM settings").fetchall():
        if SECRET.search(str(k)):
            conn.execute("DELETE FROM settings WHERE key=?", (k,))
    shipped.had(conn)                  # the history inside the app is not part of the file either
    conn.commit()


def _shared(conn):
    """{table: (columns to add, the columns that tell two rows apart, every column here)} for what this phone and the file both have: a phone that has had
    many updates still holds tables and columns of features that are gone."""
    out = {}
    for t, (cols, key) in _tables(conn).items():
        there = {r[1] for r in conn.execute(f'PRAGMA side.table_info("{t}")')}
        use = [c for c in cols if c in there]
        if use and t not in NOT_LOADED:
            out[t] = (use, use if key == cols else key, cols)
    return out


def _same(key, a, b):
    return " AND ".join(f'{a}."{k}" IS {b}."{k}"' for k in key)


def _missing(t, key):
    return f'FROM side."{t}" s WHERE NOT EXISTS (SELECT 1 FROM main."{t}" m WHERE {_same(key, "m", "s")})'


def _group(counts):
    """{table: something} -> [(what it is called on screen, sum)], in a fixed order."""
    named = [(what, [counts[t] for t in ts if t in counts]) for what, ts in WHAT]
    return named + [(REST, [v for t, v in counts.items() if not any(t in ts for _, ts in WHAT)])]


class _Side:
    """The side database, attached to the app's own for as long as the block runs."""
    def __init__(self, conn, side):
        self.conn, self.side = conn, side

    def __enter__(self):
        self.conn.commit()
        self.conn.execute("ATTACH DATABASE ? AS side", (self.side,))

    def __exit__(self, *_):
        self.conn.rollback()
        self.conn.execute("DETACH DATABASE side")


def compare(conn, info):
    """[(what, rows in the file, of those already here, rows it would add)] for what the file has any of. Adds nothing."""
    ready(conn, info["today"])
    with _Side(conn, info["side"]):
        n = {t: (conn.execute(f'SELECT COUNT(*) FROM side."{t}"').fetchone()[0], conn.execute(f"SELECT COUNT(*) {_missing(t, key)}").fetchone()[0])
             for t, (_, key, _) in _shared(conn).items()}
    out = [(what, sum(a for a, _ in v), sum(b for _, b in v)) for what, v in _group(n)]
    return [(what, total, total - new, new) for what, total, new in out if total]


def _put_in_order(conn, t, cols, by):
    c = ", ".join(f'"{x}"' for x in cols)
    conn.execute(f'CREATE TEMP TABLE in_order AS SELECT {c} FROM main."{t}" ORDER BY {by}, rowid')
    conn.execute(f'DELETE FROM main."{t}"')
    conn.execute(f'INSERT INTO main."{t}" ({c}) SELECT {c} FROM temp.in_order ORDER BY rowid')
    conn.execute("DROP TABLE temp.in_order")


def load(conn, info):
    """Adds what this phone is missing, all or nothing. Returns ({what: rows added}, finished games that got a price they did not have)."""
    ready(conn, info["today"])
    with _Side(conn, info["side"]):
        conn.execute("BEGIN IMMEDIATE")
        added = {}
        for t, (cols, key, all_cols) in _shared(conn).items():
            mine, theirs = ", ".join(f'"{c}"' for c in cols), ", ".join(f's."{c}"' for c in cols)
            added[t] = conn.execute(f'INSERT OR IGNORE INTO main."{t}" ({mine}) SELECT {theirs} {_missing(t, key)} ORDER BY s.rowid').rowcount
            if added[t] and t in IN_ORDER:
                _put_in_order(conn, t, all_cols, IN_ORDER[t])
            elif added[t] and t == "my_picks":           # no time of their own: the file's slips are older than those only this phone has
                _put_in_order(conn, t, all_cols, f'NOT EXISTS (SELECT 1 FROM side."{t}" s WHERE {_same(key, "s", t)})')
        filled = conn.execute("UPDATE main.matches AS m SET odds_h=s.odds_h, odds_d=s.odds_d, odds_a=s.odds_a, odds_src=s.odds_src FROM side.matches s "
                              "WHERE m.date=s.date AND m.home=s.home AND m.away=s.away AND m.odds_h IS NULL AND s.odds_h IS NOT NULL").rowcount
        conn.execute("INSERT OR IGNORE INTO main.settings (key, value) VALUES (?, ?)", (LAST, info["saved"]))
        conn.commit()
    return {what: sum(v) for what, v in _group(added)}, filled


# ------------------------------------------------------------------ the screens
def _count(n, what):
    """1 slip pick; 2 SportyBet picks."""
    what = ONE.get(what, what[:-1]) if n == 1 else what
    return f"{n:,} {what if what.startswith('SportyBet') else what[0].lower() + what[1:]}"


def said(added, filled):
    """What a load did, in one sentence."""
    parts = [_count(n, what) for what, n in added.items() if n and what != REST]
    if added.get(REST):
        parts.append(f"{added[REST]:,} saved prices, log lines and settings")
    if not parts:
        return "This phone already had everything in that file."
    text = "Added " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]) + "."
    return text + (f" {filled:,} finished game{'s' if filled != 1 else ''} got a price {'they' if filled != 1 else 'it'} did not have." if filled else "")


WIDE = "style='width:100%;padding:13px 8px;font-weight:700'"
TYPE_AGAIN = ("<div class='card' style='margin:10px 0'><h3>Two things to type again</h3><p style='margin:6px 0 0'>1. Your keys, and any source you added yourself, under <b>Data sources</b> and "
              "<b>Slip readers and data keys</b>.</p><p style='margin:6px 0 0'>2. Your PIN, under <b>App lock</b>.</p></div>")
# On the phone the app itself calls backupSaved(), once the file is really in Downloads; a browser on a computer does its own saving
SAVE_JS = """<script>function backupSave(){location.href='/backup.zip';if(!window.AndroidLock)setTimeout(backupSaved,1500);}
function backupSaved(){fetch('/backup/saved',{method:'POST'}).then(function(){var r=document.getElementById('bkr'),t=document.getElementById('bkt');
if(r)r.remove();if(t){t.textContent='today';t.style.color='';}});}</script>"""
PICK_JS = """<script>(function(){var f=document.getElementById('bkf'),b=document.getElementById('bkl'),m=document.getElementById('bkm');
b.onclick=function(){f.value='';f.click();};
f.onchange=function(){var x=f.files[0];if(!x)return;b.disabled=true;m.textContent='Reading '+x.name+'...';
function no(t){b.disabled=false;m.textContent=t;}
fetch('/backup/check?name='+encodeURIComponent(x.name),{method:'POST',body:x}).then(function(r){return r.json();})
.then(function(j){if(j.ok)location.href='/backup';else no(j.error);}).catch(function(){no('That file could not be read. Try again.');});};})();</script>"""


def card(conn, today):
    """The Backup group in Settings."""
    days, last = age(conn, today), get_setting(conn, LAST, "") or ""
    when = "never" if days is None else datetime.strptime(last[:10], "%Y-%m-%d").strftime("%d %b %Y").lstrip("0") + {0: ", today", 1: ", yesterday"}.get(days, f", {days} days ago")
    late = " style='color:#e0a030'" if days is None or days > REMIND_DAYS else ""
    return (f"<div class='card' style='margin:10px 0'><h3>Backup</h3><p class='mut' style='margin:2px 0 8px'>Last saved: <b id='bkt'{late}>{when}</b></p>"
            "<p style='margin:0 0 4px'>One small file with everything you would lose with this phone: slips, stakes, saved picks, past results, name fixes and settings.</p>"
            f"<div style='display:grid;gap:8px;margin-top:12px'><button type='button' class='go' {WIDE} onclick='backupSave()'>Save backup</button>"
            f"<button type='button' id='bkl' {WIDE}>Load backup</button></div><input type='file' id='bkf' accept='.zip,application/zip' style='display:none'>"
            "<p id='bkm' role='status' style='margin:10px 0 0;font-weight:700'></p>"
            "<p class='mut' style='margin:2px 0 0'>After saving, your phone asks where to send the file. Send it to yourself: a file that stays on this phone is lost with the phone.</p>"
            "<p class='mut' style='margin:8px 0 0'>Your keys and PIN are never in the file, but anyone who has it can read your slips and stakes. It is also the file to share for analysis.</p></div>" + SAVE_JS + PICK_JS)


def page(waiting):
    """What the chosen file would add. waiting = {"name", "info", "rows"} or None."""
    if waiting is None:
        return ("<h1><i>Backup</i></h1><div class='msg'>No file is waiting. Choose one with <b>Load backup</b> in <a href='/settings?open=backup'>Settings</a>.</div>")
    at, new = datetime.strptime(waiting["info"]["saved"], "%Y-%m-%d %H:%M"), any(r[3] for r in waiting["rows"])
    td = "style='padding:9px 4px;border-top:1px solid var(--line);text-align:right;font-variant-numeric:tabular-nums'"
    th = "class='mut' style='padding:6px 4px;text-align:right;font-weight:400'"
    trs = "".join(f"<tr><td style='padding:9px 4px 9px 0;border-top:1px solid var(--line)'>{what}</td><td {td}>{total:,}</td><td {td}>{here:,}</td>"
                  f"<td {td}>{f'<b style=color:var(--acc)>+{add:,}</b>' if add else '0'}</td></tr>" for what, total, here, add in waiting["rows"])
    button = lambda path, label, cls="": f"<form method='post' action='{path}' onsubmit=\"this.querySelector('button').disabled=true\"><button class='{cls}' {WIDE}>{label}</button></form>"
    return (f"<h1>Load this <i>backup?</i></h1><p class='sub'>{escape(waiting['name'])}<br>Saved {at:%d %b %Y, %H:%M}</p>"
            f"<div class='card' style='margin:10px 0'><table style='width:100%;border-collapse:collapse;font-size:14px'><tr><th></th><th {th}>In the file</th><th {th}>Already here</th>"
            f"<th {th}>Will add</th></tr>{trs}</table></div>"
            + ("<div class='msg'>It only adds what is missing. Nothing on this phone is deleted or changed. Something you deleted after this backup comes back.</div>"
               if new else "<div class='msg'>This phone already has everything in this file.</div>")
            + "<div style='display:grid;gap:8px;margin-top:12px'>" + (button("/backup/load", "Load it", "go") + button("/backup/cancel", "Cancel") if new else button("/backup/cancel", "Back to Settings")) + "</div>")


# ------------------------------------------------------------------ the reminder
def _days(since, today):
    """Whole days from a saved date to today, or None when it is no date. A clock that was ahead counts as today."""
    try:
        return max(0, (date.fromisoformat(today) - date.fromisoformat(str(since)[:10])).days)
    except ValueError:
        return None


def age(conn, today):
    """Days since the last backup, or None when there was none."""
    return _days(get_setting(conn, LAST, ""), today)


def reminder(conn, today):
    """The line on My model once the last backup is more than a week old, or there is none and the record is."""
    days = age(conn, today)
    if days is None:
        first = conn.execute("SELECT created_at FROM prediction_ledger ORDER BY rowid LIMIT 1").fetchone()
        if not first or (_days(first[0], today) or 0) <= REMIND_DAYS:
            return ""
        text = "You have <b>no backup yet</b>"
    elif days > REMIND_DAYS:
        text = f"Last backup: <b>{days} days ago</b>"
    else:
        return ""
    return (f"<div class='msg' id='bkr' style='display:flex;align-items:center;gap:10px;justify-content:space-between'><span>{text}</span>"
            "<button type='button' class='go' style='padding:8px 14px;font-weight:700;white-space:nowrap' onclick='backupSave()'>Save now</button></div>" + SAVE_JS)
