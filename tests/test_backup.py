"""Backup: one file out, and only what is missing back in."""
import csv
import io
import pickle
import re
import zipfile
from datetime import datetime
from pathlib import Path

import pytest

from scoresense import backup
from scoresense.db import connect, init_schema
from scoresense.sources import get_setting, set_setting

TODAY = "2026-12-23"
NOW = datetime(2026, 12, 23, 13, 40)
ROOT = Path(__file__).resolve().parent.parent


def app_db(path):
    c = connect(str(path))
    init_schema(c)
    backup.ready(c, TODAY)
    return c


def record(c):
    """A little of everything, with the values that are easy to get wrong in a text file."""
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES ('2026-12-20','EX:nor.1','2026','Bodø/Glimt','Viking, FK',2,1,1.4,4.75,?,'AvgC')", (0.1 + 0.2 + 7,))
    c.execute("INSERT INTO bb_games (date, league, home, away, hs, as_) VALUES ('2026-12-20','NBA','Lakers','Celtics',101,99)" if "hs" in cols(c, "bb_games") else "INSERT INTO bb_games (date, home, away) VALUES ('2026-12-20','Lakers','Celtics')")
    c.execute("INSERT INTO my_picks (ticket, placed, home, away, market, pick, odds, score, result, partial) VALUES ('T9','20/12','A','B','Win/Draw/Win','Home',1.85,'','Pending',0)")
    c.execute("INSERT INTO ticket_stakes VALUES ('T9', 1500)")
    for at, p in (("2026-12-19T10:00:00", 0.5), ("2026-12-20T10:00:00", 0.55), ("2026-12-20T18:00:00", 0.52)):
        c.execute("INSERT INTO prediction_ledger VALUES (?,'football','2026-12-20','A','B','1x2','home','app',?,'0.7+126','sidecal-1',?)", (at, p, '{"odds": [1.8, 3.5],\n "note": "a ""quoted"" word"}'))
        c.execute("INSERT INTO odds_snapshots VALUES ('football','x','2026-12-20','A','B','1x2','home',NULL,?,?)", (1.8 + p, at))
        c.execute("INSERT INTO line_hist (source, date, home, away, p_h, p_d, p_a, fetched, ts) VALUES ('oddsapi','2026-12-20','A','B',?,0.3,0.2,?,?)", (p, at[:10], at[:16]))
    c.execute("INSERT INTO shuffle_log (key, day, time, why, total, chance, picks) VALUES ('k1','2026-12-20','10:00:00','shuffle',5.2,0.18,'[]')")
    c.execute("INSERT OR REPLACE INTO aliases (alias, canonical) VALUES ('Bodo Glimt','Bodø/Glimt')")
    c.execute("INSERT INTO pred_rev VALUES ('2026-12-24','A','B',1,'2026-12-19T10:00','[0.5,0.3,0.2]','[{\"a\": 1}]','{}','First prediction')")
    set_setting(c, "my_mode", "learned")
    set_setting(c, "empty_text", "")
    c.commit()


def cols(c, t):
    return [r[1] for r in c.execute(f'PRAGMA table_info("{t}")')]


def content(c, skip=()):
    out = {}
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall():
        if t not in skip:
            out[t] = [tuple(r) for r in c.execute(f'SELECT * FROM "{t}" ORDER BY rowid')]
    return out


def saved(c, path, now=NOW):
    backup.save(c, str(path), now)
    return str(path)


def loaded(c, file, tmp_path, today=TODAY):
    info = backup.read(file, str(tmp_path / "side.db"), today)
    return backup.load(c, info)


def rezip(src, dst, change):
    """A copy of a backup with some of its files changed: change = {name: text or None to leave it out}."""
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, "w") as b:
        for n in a.namelist():
            if n not in change:
                b.writestr(n, a.read(n))
        for n, t in change.items():
            if t is not None:
                b.writestr(n, t)
    return str(dst)


# ---- saving
def test_the_file_holds_every_table_and_says_when_it_was_made(tmp_path):
    c = app_db(tmp_path / "a.db"); record(c)
    z = zipfile.ZipFile(saved(c, tmp_path / "b.zip"))
    assert z.read("README.txt").decode().startswith("ProofPick backup\nSaved 2026-12-23 13:40\n")
    assert {"my_picks.csv", "matches.csv", "prediction_ledger.csv", "settings.csv", "shuffle_log.csv"} <= set(z.namelist())


def test_keys_tokens_and_temporary_copies_are_never_in_the_file(tmp_path):
    c = app_db(tmp_path / "a.db"); record(c)
    for k in ("oddsapi_key", "sporty_key", "claude_token", "app_pin"):
        set_setting(c, k, "SECRET123")
    c.execute("INSERT INTO sources (name, kind, url, enabled, builtin) VALUES ('x','csv','http://a.b/c?apikey=SECRET123',1,0)")
    c.execute("CREATE TABLE IF NOT EXISTS snapshots (name TEXT PRIMARY KEY, built_at TEXT, app_ver TEXT, day TEXT, data BLOB)")
    c.execute("INSERT INTO snapshots VALUES ('football','x','x','x',?)", (pickle.dumps("CARDCOPY"),))
    c.execute("UPDATE pred_rev SET snap='CARDCOPY'"); c.commit()
    z = zipfile.ZipFile(saved(c, tmp_path / "b.zip"))
    text = b"".join(z.read(n) for n in z.namelist()).decode()
    assert "SECRET123" not in text and "CARDCOPY" not in text and "snapshots.csv" not in z.namelist() and "http://a.b/c" in text


def test_a_refresh_running_beside_it_cannot_tear_the_file(tmp_path):
    c = app_db(tmp_path / "a.db"); record(c)
    other = connect(str(tmp_path / "a.db"))

    class Out(io.BytesIO):                       # writes a new slip and its stake while the file is being made
        done = False

        def write(self, b):
            if not self.done:
                self.done = True
                other.execute("INSERT INTO ticket_stakes VALUES ('LATE', 1)"); other.execute("INSERT INTO aliases VALUES ('late','Late')"); other.commit()
            return super().write(b)
    out = Out()
    backup.save(c, out, NOW)
    z = zipfile.ZipFile(io.BytesIO(out.getvalue()))
    assert out.done and (b"LATE" in z.read("ticket_stakes.csv")) == (b"late" in z.read("aliases.csv"))


# ---- loading on a new phone
def test_everything_comes_back_exactly_on_a_new_phone(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    b = app_db(tmp_path / "b.db")
    added, _ = loaded(b, saved(a, tmp_path / "x.zip"), tmp_path)
    skip = ("sources", "fpl_news", "snapshots", "settings", "pred_rev", "sqlite_sequence")
    assert content(b, skip) == content(a, skip)                    # same rows, same order, same kinds of value (text, whole number, decimal, nothing)
    assert get_setting(b, "my_mode") == "learned" and b.execute("SELECT value FROM settings WHERE key='empty_text'").fetchone()[0] == ""
    assert b.execute("SELECT res, snap, reason FROM pred_rev").fetchone()[:] == ("[0.5,0.3,0.2]", None, "First prediction")
    assert added["Slip picks"] == 1 and added["Saved predictions"] == 3 and added["Past results"] == 2 and added["Stakes"] == 1
    assert get_setting(b, backup.LAST) == "2026-12-23 13:40"       # the file he just used is his last backup


def test_loading_the_same_file_again_adds_nothing(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    f = saved(a, tmp_path / "x.zip")
    before = content(a)
    added, filled = loaded(a, f, tmp_path)
    assert not any(added.values()) and filled == 0
    after = content(a); before["settings"] = after["settings"] = None
    assert after == before


def test_the_counts_shown_first_are_the_counts_added(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    b = app_db(tmp_path / "b.db")
    b.execute("INSERT INTO ticket_stakes VALUES ('T9', 10)"); b.commit()
    info = backup.read(saved(a, tmp_path / "x.zip"), str(tmp_path / "side.db"), TODAY)
    before = content(b)
    shown = backup.compare(b, info)
    assert content(b) == before and info["saved"] == "2026-12-23 13:40"
    assert ("Stakes", 1, 1, 0) in shown and any(w == "Slip picks" and n == here + new and new == 1 for w, n, here, new in shown)
    added, _ = backup.load(b, info)
    assert {w: new for w, _, _, new in shown if new} == {w: n for w, n in added.items() if n}


# ---- loading beside newer data
def test_what_the_phone_already_has_is_never_changed_or_removed(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    f = saved(a, tmp_path / "x.zip")
    a.execute("UPDATE my_picks SET result='Won', score='2-0' WHERE ticket='T9'")
    a.execute("UPDATE ticket_stakes SET stake=99"); a.execute("INSERT INTO ticket_stakes VALUES ('T10', 5)")
    set_setting(a, "my_mode", "market"); a.commit()
    loaded(a, f, tmp_path)
    assert a.execute("SELECT result, score FROM my_picks WHERE ticket='T9'").fetchall()[0][:] == ("Won", "2-0")
    assert [tuple(r) for r in a.execute("SELECT * FROM ticket_stakes ORDER BY ticket")] == [("T10", 5.0), ("T9", 99.0)] and get_setting(a, "my_mode") == "market"


def test_loaded_rows_go_back_in_the_order_they_were_made(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    b = app_db(tmp_path / "b.db")
    late = "2026-12-22T09:00:00"
    b.execute("INSERT INTO prediction_ledger VALUES (?,'football','2026-12-20','A','B','1x2','home','app',0.6,'0.7+128','sidecal-1','{}')", (late,))
    b.execute("INSERT INTO odds_snapshots VALUES ('football','x','2026-12-20','A','B','1x2','home',NULL,2.9,?)", (late,))
    b.execute("INSERT INTO line_hist (source, date, home, away, p_h, p_d, p_a, fetched, ts) VALUES ('oddsapi','2026-12-20','A','B',0.6,0.3,0.1,'2026-12-22','2026-12-22T09:00')")
    b.execute("INSERT INTO my_picks (ticket, home, away, market, pick, result) VALUES ('NEW','C','D','Win/Draw/Win','Home','Pending')"); b.commit()
    loaded(b, saved(a, tmp_path / "x.zip"), tmp_path)
    for t, when in (("prediction_ledger", "created_at"), ("odds_snapshots", "observed_at"), ("line_hist", "ts")):
        got = [r[0] for r in b.execute(f"SELECT {when} FROM {t} ORDER BY rowid")]
        assert len(got) == 4 and got == sorted(got), t             # "the last one saved" is still the newest
    assert [r[0] for r in b.execute("SELECT ticket FROM my_picks ORDER BY rowid DESC LIMIT 2")] == ["NEW", "T9"]


def test_a_games_prediction_history_is_never_mixed_from_two_phones(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    for rev, home in ((2, "A"), (3, "A"), (1, "C"), (2, "C")):
        a.execute("INSERT INTO pred_rev VALUES ('2026-12-24',?,'B',?,'2026-12-20T10:00','[0.5,0.3,0.2]',NULL,'{}','old phone')", (home, rev))
    a.commit()
    b = app_db(tmp_path / "b.db")
    b.execute("INSERT INTO pred_rev VALUES ('2026-12-24','A','B',1,'2026-12-23T12:00','[0.6,0.2,0.2]',NULL,'{}','this phone')"); b.commit()
    loaded(b, saved(a, tmp_path / "x.zip"), tmp_path)
    assert [tuple(r) for r in b.execute("SELECT home, rev, reason FROM pred_rev ORDER BY home, rev")] == [("A", 1, "this phone"), ("C", 1, "old phone"), ("C", 2, "old phone")]


def test_a_price_line_that_was_only_seen_again_later_is_not_added_twice(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    f = saved(a, tmp_path / "x.zip")
    a.execute("UPDATE line_hist SET seen='2026-12-22T08:00' WHERE ts='2026-12-20T18:00'"); a.commit()
    added, _ = loaded(a, f, tmp_path)
    assert not any(added.values()) and a.execute("SELECT COUNT(*) FROM line_hist").fetchone()[0] == 3


def test_a_game_without_a_price_gets_the_saved_one_and_a_price_stays(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    a.execute("INSERT INTO matches (date, league, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES ('2026-12-21','E0','C','D',0,0,2.0,3.0,4.0,'AvgC')"); a.commit()
    b = app_db(tmp_path / "b.db")
    b.execute("INSERT INTO matches (date, league, home, away, hg, ag) VALUES ('2026-12-20','EX:nor.1','Bodø/Glimt','Viking, FK',2,1)")
    b.execute("INSERT INTO matches (date, league, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES ('2026-12-21','E0','C','D',0,0,9.0,9.0,9.0,'mine')"); b.commit()
    _, filled = loaded(b, saved(a, tmp_path / "x.zip"), tmp_path)
    assert filled == 1 and b.execute("SELECT odds_h, odds_src FROM matches WHERE home='Bodø/Glimt'").fetchone()[:] == (1.4, "AvgC")
    assert b.execute("SELECT odds_h, odds_src FROM matches WHERE home='C'").fetchone()[:] == (9.0, "mine")


# ---- files that should not be trusted
@pytest.mark.parametrize("data", [b"", b"hello", b"PK\x03\x04 broken"])
def test_a_file_that_is_no_zip_is_refused(tmp_path, data):
    (tmp_path / "x.zip").write_bytes(data)
    with pytest.raises(backup.NotABackup, match="not a ProofPick backup"):
        backup.read(str(tmp_path / "x.zip"), str(tmp_path / "side.db"), TODAY)


def test_another_apps_zip_is_refused(tmp_path):
    with zipfile.ZipFile(tmp_path / "x.zip", "w") as z:
        z.writestr("photo.jpg", b"123")
    with zipfile.ZipFile(tmp_path / "y.zip", "w") as z:
        z.writestr("README.txt", "Some other app\n")
    for f in ("x.zip", "y.zip"):
        with pytest.raises(backup.NotABackup, match="not a ProofPick backup"):
            backup.read(str(tmp_path / f), str(tmp_path / "side.db"), TODAY)


def test_a_file_with_an_impossible_date_is_refused(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    f = rezip(saved(a, tmp_path / "x.zip"), tmp_path / "y.zip", {"README.txt": "ProofPick backup\nSaved 2026-99-41 77:00\n"})      # My model would stumble over it at every start
    with pytest.raises(backup.NotABackup, match="damaged"):
        backup.read(f, str(tmp_path / "side.db"), TODAY)


def test_a_damaged_or_far_too_big_file_is_refused(tmp_path, monkeypatch):
    a = app_db(tmp_path / "a.db"); record(a)
    f = saved(a, tmp_path / "x.zip")
    raw = bytearray(Path(f).read_bytes())
    i = zipfile.ZipFile(f).getinfo("my_picks.csv"); at = i.header_offset + 30 + len(i.filename) + i.compress_size // 2
    raw[at:at + 20] = b"\x00" * 20
    (tmp_path / "bad.zip").write_bytes(raw)
    with pytest.raises(backup.NotABackup, match="damaged"):
        backup.read(str(tmp_path / "bad.zip"), str(tmp_path / "side.db"), TODAY)
    monkeypatch.setattr(backup, "MAX_OPEN", 1000)
    with pytest.raises(backup.NotABackup, match="too big"):
        backup.read(f, str(tmp_path / "side.db"), TODAY)


def test_a_made_up_file_cannot_bring_keys_pickles_card_copies_or_tables(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    f = rezip(saved(a, tmp_path / "x.zip"), tmp_path / "y.zip", {
        "settings.csv": "value,key\r\nEVIL,oddsapi_key\r\nEVIL,claude_token\r\nlearned,my_mode\r\n",
        "snapshots.csv": "name,built_at,app_ver,day,data\r\nfootball,x,x,x,EVIL\r\n",
        "pred_rev.csv": "date,home,away,rev,made_at,res,snap,ctx,reason\r\n2026-12-20,A,B,1,x,[],EVIL,{},r\r\n",
        "sources.csv": "id,name,kind,url,enabled,builtin\r\n99,EVIL,csv,http://evil.example,1,0\r\n",
        "evil.csv": "a\r\n1\r\n", 'my_picks"; DROP TABLE matches; --.csv': "a\r\n1\r\n",
        "ticket_stakes.csv": 'ticket,stake,"x) VALUES (1); DROP TABLE matches; --"\r\nT1,5,1\r\n'})
    b = app_db(tmp_path / "b.db")
    loaded(b, f, tmp_path)
    everything = repr(content(b))
    assert "EVIL" not in everything and "evil" not in content(b) and get_setting(b, "my_mode") == "learned"
    assert b.execute("SELECT stake FROM ticket_stakes WHERE ticket='T1'").fetchone()[0] == 5.0 and b.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 1


def test_an_error_half_way_leaves_the_app_as_it_was(tmp_path, monkeypatch):
    a = app_db(tmp_path / "a.db"); record(a)
    b = app_db(tmp_path / "b.db")
    info = backup.read(saved(a, tmp_path / "x.zip"), str(tmp_path / "side.db"), TODAY)
    before = content(b)

    def stop(*_):
        raise RuntimeError("phone is full")
    monkeypatch.setattr(backup, "_put_in_order", stop)
    with pytest.raises(RuntimeError):
        backup.load(b, info)
    assert content(b) == before
    monkeypatch.undo()
    assert backup.load(b, info)[0]["Stakes"] == 1                  # and it can be tried again


def test_an_older_export_is_brought_up_to_date_before_it_is_added(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    a.execute("INSERT INTO ext_lines (source, date, home, away, p_h, p_d, p_a) VALUES ('propline','2026-12-20','A','B',0.4,0.3,0.3)")      # read as decimal odds by mistake
    a.execute("INSERT INTO my_picks (ticket, home, away, market, pick, odds, result, model_p) VALUES ('T8','A','B','Win with 1UP','Home',1.5,'Won',0.6)")
    a.execute("DELETE FROM settings WHERE key IN ('pl_american_v1', 'up_chance_v1')"); a.commit()
    new = saved(a, tmp_path / "x.zip")
    old = rezip(new, tmp_path / "old.zip", {"README.txt": "ProofPick data export\nOne CSV per table. Settings: secrets (keys, tokens, PIN) are left out.\n\n"})
    b = app_db(tmp_path / "b.db")
    b.execute("INSERT INTO ext_lines (source, date, home, away, p_h, p_d, p_a) VALUES ('propline','2026-12-26','C','D',0.5,0.3,0.2)"); b.commit()
    info = backup.read(old, str(tmp_path / "side.db"), TODAY)
    assert re.fullmatch(r"20\d\d-\d\d-\d\d \d\d:\d\d", info["saved"])       # from the file's own date
    backup.load(b, info)
    assert [r[0] for r in b.execute("SELECT home FROM ext_lines")] == ["C"]  # the misread line stays out, this phone's own good one stays in
    assert b.execute("SELECT model_p FROM my_picks WHERE ticket='T8'").fetchone()[0] is None


def test_a_fix_still_due_on_this_phone_runs_on_its_own_rows_only(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    a.execute("INSERT INTO my_picks (ticket, home, away, market, pick, odds, result, model_p) VALUES ('GOOD','A','B','Win with 1UP','Home',1.5,'Won',0.7)"); a.commit()      # saved after the fix
    b = app_db(tmp_path / "b.db")
    b.execute("INSERT INTO my_picks (ticket, home, away, market, pick, odds, result, model_p) VALUES ('WRONG','A','B','Win with 1UP','Home',1.5,'Won',0.6)")                      # saved before it
    b.execute("DELETE FROM settings WHERE key='up_chance_v1'"); b.commit()
    loaded(b, saved(a, tmp_path / "x.zip"), tmp_path)
    assert dict(b.execute("SELECT ticket, model_p FROM my_picks WHERE ticket IN ('GOOD', 'WRONG')").fetchall()) == {"GOOD": 0.7, "WRONG": None}


def test_a_phone_with_leftovers_of_removed_features_can_save_and_load(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    f = saved(a, tmp_path / "x.zip")
    b = app_db(tmp_path / "b.db")
    for c in (a, b):                       # what an app updated many times still carries
        c.execute("CREATE TABLE ai_news (x TEXT)"); c.execute("INSERT INTO ai_news VALUES ('old')")
        c.execute("ALTER TABLE prediction_ledger ADD COLUMN gone TEXT"); c.execute("ALTER TABLE ticket_stakes ADD COLUMN gone TEXT"); c.commit()
    b.execute("INSERT INTO prediction_ledger (created_at, home, gone) VALUES ('2026-12-22T09:00:00','C','keep me')"); b.commit()
    added, _ = loaded(b, f, tmp_path)
    assert added["Saved predictions"] == 3 and added["Stakes"] == 1 and b.execute("SELECT x FROM ai_news").fetchone()[0] == "old"
    assert [r[0] for r in b.execute("SELECT gone FROM prediction_ledger ORDER BY rowid")] == [None, None, None, "keep me"]
    assert not any(loaded(a, saved(a, tmp_path / "y.zip"), tmp_path)[0].values())


def test_every_table_the_app_makes_is_known_here(tmp_path):
    made = set()
    for p in (ROOT / "scoresense").glob("*.py"):
        made |= set(re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", p.read_text()))
    c = app_db(tmp_path / "a.db")
    have = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert made - have <= backup.CACHE, "a new table must be made in backup.make_tables, or its rows would be lost on a new phone"


# ---- the reminder
def test_dates_that_make_no_sense_never_stop_a_page(tmp_path):
    c = app_db(tmp_path / "a.db")
    c.execute("INSERT INTO prediction_ledger (created_at) VALUES (NULL)"); c.commit()
    assert backup.reminder(c, TODAY) == ""
    set_setting(c, backup.LAST, "2026-12-25 10:00")                           # the phone's clock was ahead that day
    assert backup.age(c, TODAY) == 0 and backup.reminder(c, TODAY) == "" and "25 Dec 2026, today" in backup.card(c, TODAY)
    set_setting(c, backup.LAST, "rubbish")
    assert backup.age(c, TODAY) is None and ">never<" in backup.card(c, TODAY)


def test_what_was_added_is_said_in_plain_words():
    assert backup.said({"Slip picks": 1, "SportyBet picks": 2, "Name fixes": 1, "Stakes": 0}, 0) == "Added 1 slip pick, 2 SportyBet picks and 1 name fix."
    assert backup.said({"Past results": 1200, backup.REST: 3}, 1) == "Added 1,200 past results and 3 saved prices, log lines and settings. 1 finished game got a price it did not have."
    assert backup.said({"Slip picks": 0}, 0) == "This phone already had everything in that file."


def test_the_reminder_waits_until_there_is_something_to_lose(tmp_path):
    c = app_db(tmp_path / "a.db")
    assert backup.reminder(c, TODAY) == ""                                    # a new app
    c.execute("INSERT INTO prediction_ledger (created_at) VALUES ('2026-12-18T10:00:00')"); c.commit()
    assert backup.reminder(c, TODAY) == ""                                    # five days old
    assert "no backup yet" in backup.reminder(c, "2026-12-26") and "backupSave()" in backup.reminder(c, "2026-12-26")
    set_setting(c, backup.LAST, "2026-12-23 13:40")
    assert backup.reminder(c, "2026-12-30") == "" and "8 days ago" in backup.reminder(c, "2026-12-31")


# ---- the screens
@pytest.fixture
def served(tmp_path):
    import threading
    from scoresense.loader import RefreshReport
    from scoresense.web import App, make_server
    from tests.test_web import seed
    path = str(tmp_path / "app.db")
    seed(path)
    app = App(path, today_fn=lambda: TODAY, refresh_fn=lambda c: RefreshReport())
    server = make_server(app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield app, server.server_address[1]
    server.shutdown()


def web(port, path):
    from tests.test_web import get
    return get(port, path)


def send(port, path, data=b"", headers=None):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    c.request("POST", path, body=data, headers=headers or {})
    r = c.getresponse()
    return r.status, r.read().decode(), dict(r.getheaders())


def a_backup(tmp_path):
    a = app_db(tmp_path / "a.db"); record(a)
    return Path(saved(a, tmp_path / "x.zip")).read_bytes()


def left_behind(tmp_path):
    return sorted(p.name for p in tmp_path.iterdir() if p.name.startswith("backup-in"))


def test_settings_has_one_backup_card_in_place_of_the_old_export(served):
    _, port = served
    body = web(port, "/settings")[1]
    assert "Save backup" in body and "Load backup" in body and "Last saved" in body and ">never<" in body
    assert "Download all data" not in body and web(port, "/export.zip")[0] == 404 and "anyone who has it can read your slips" in body


def test_saving_gives_a_dated_file_that_counts_once_it_is_stored(served):
    import http.client
    app, port = served
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("GET", "/backup.zip")
    r = c.getresponse(); data = r.read()
    assert r.status == 200 and re.fullmatch(r"attachment; filename=proofpick-backup-\d{4}-\d\d-\d\d\.zip", r.getheader("Content-Disposition"))
    assert "matches.csv" in zipfile.ZipFile(io.BytesIO(data)).namelist()
    assert ">never<" in web(port, "/settings")[1]                              # sent is not stored: the phone may be full
    assert send(port, "/backup/saved")[0] == 200
    body = web(port, "/settings")[1]
    assert ">never<" not in body and "23 Dec 2026, today" in body
    assert send(port, "/backup/saved", b"", {"Origin": "http://evil.example"})[0] == 403


def test_the_page_reports_a_stored_file_by_itself_only_outside_the_phone_app(served):
    body = web(served[1], "/settings")[1]
    assert "function backupSaved()" in body and "if(!window.AndroidLock)setTimeout(backupSaved" in body and body.count("function backupSaved()") == 1


def test_load_shows_what_it_will_add_and_then_adds_it(served, tmp_path):
    app, port = served
    st, text, _ = send(port, "/backup/check?name=proofpick-backup-2026-12-23.zip", a_backup(tmp_path))
    assert (st, text) == (200, '{"ok": true}')
    body = web(port, "/backup")[1]
    assert "proofpick-backup-2026-12-23.zip" in body and "23 Dec 2026, 13:40" in body and "It only adds what is missing" in body
    assert re.search(r"Saved predictions</td>.*?>3</td>.*?>0</td>.*?\+3<", body, re.S) and "Load it" in body and "Cancel" in body
    c = app.conn(); assert c.execute("SELECT COUNT(*) FROM ticket_stakes").fetchone()[0] == 0        # nothing yet
    st, _, hd = send(port, "/backup/load")
    assert st == 303 and hd["Location"].startswith("/settings")
    body = web(port, hd["Location"])[1]
    assert "Backup loaded. Added 1 slip pick, 1 stake, 3 saved predictions, 1 shuffle set, 2 past results" in body
    assert "Two things to type again" in body and "Data sources" in body
    assert c.execute("SELECT stake FROM ticket_stakes").fetchone()[0] == 1500 and left_behind(tmp_path) == []
    assert "Load it" not in web(port, "/backup")[1]


def test_a_file_with_nothing_new_says_so(served, tmp_path):
    app, port = served
    data = a_backup(tmp_path)
    send(port, "/backup/check?name=x.zip", data); send(port, "/backup/load")
    send(port, "/backup/check?name=x.zip", data)
    body = web(port, "/backup")[1]
    assert "already has everything in this file" in body and "Load it" not in body


def test_a_phone_that_has_its_keys_is_not_asked_to_type_them_again(served, tmp_path):
    app, port = served
    c = app.conn(); set_setting(c, "oddsapi_key", "k123"); c.commit()
    send(port, "/backup/check?name=x.zip", a_backup(tmp_path))
    _, _, hd = send(port, "/backup/load")
    assert "Two things to type again" not in web(port, hd["Location"])[1]


def test_a_wrong_file_is_refused_in_plain_words(served, tmp_path):
    app, port = served
    st, text, _ = send(port, "/backup/check?name=photo.jpg", b"not a zip")
    assert st == 200 and "not a ProofPick backup" in text and "ok" not in text and left_behind(tmp_path) == []
    assert "Load it" not in web(port, "/backup")[1]


def test_cancel_forgets_the_file(served, tmp_path):
    app, port = served
    send(port, "/backup/check?name=x.zip", a_backup(tmp_path))
    st, _, hd = send(port, "/backup/cancel")
    assert st == 303 and hd["Location"].startswith("/settings") and left_behind(tmp_path) == [] and "Load it" not in web(port, "/backup")[1]
    assert app.conn().execute("SELECT COUNT(*) FROM ticket_stakes").fetchone()[0] == 0


def test_loading_waits_for_a_running_refresh(served, tmp_path):
    app, port = served
    send(port, "/backup/check?name=x.zip", a_backup(tmp_path))
    app._busy = True
    st, _, hd = send(port, "/backup/load")
    assert (st, hd["Location"]) == (303, "/backup")
    body = web(port, "/backup")[1]
    assert "still working" in body and "Load it" in body and app.conn().execute("SELECT COUNT(*) FROM ticket_stakes").fetchone()[0] == 0
    app._busy = False
    send(port, "/backup/load")
    assert app.conn().execute("SELECT COUNT(*) FROM ticket_stakes").fetchone()[0] == 1


def test_a_failed_load_says_nothing_was_changed(served, tmp_path, monkeypatch):
    app, port = served
    send(port, "/backup/check?name=x.zip", a_backup(tmp_path))

    def stop(*_):
        raise OSError("no space left")
    monkeypatch.setattr(backup, "_put_in_order", stop)
    st, _, hd = send(port, "/backup/load")
    body = web(port, hd["Location"])[1]
    assert "Nothing was changed" in body and "no space left" in body and not app._busy
    assert app.conn().execute("SELECT COUNT(*) FROM ticket_stakes").fetchone()[0] == 0


def test_another_site_cannot_send_a_file_and_a_huge_one_is_not_read(served, tmp_path, monkeypatch):
    _, port = served
    data = a_backup(tmp_path)
    assert send(port, "/backup/check?name=x.zip", data, {"Origin": "http://evil.example"})[0] == 403
    assert send(port, "/backup/load", b"", {"Sec-Fetch-Site": "cross-site"})[0] == 403 and left_behind(tmp_path) == []
    monkeypatch.setattr(backup, "MAX_FILE", 100)
    st, text, _ = send(port, "/backup/check?name=x.zip", data[:101])
    assert "too big" in text and left_behind(tmp_path) == []


def test_the_file_name_is_shown_as_text(served, tmp_path):
    _, port = served
    from urllib.parse import quote
    send(port, "/backup/check?name=" + quote("<img src=x onerror=alert(1)>.zip"), a_backup(tmp_path))
    body = web(port, "/backup")[1]
    assert "<img src=x" not in body and "&lt;img src=x" in body


def test_my_model_reminds_until_a_backup_is_saved(served):
    from tests.test_web import wait_ready
    app, port = served
    c = app.conn(); c.execute("INSERT INTO prediction_ledger (created_at) VALUES ('2026-12-01T10:00:00')"); c.commit()
    app.start_compute(); wait_ready(app)
    for _ in range(2):                                                         # the second answer comes from the 15-second copy of the page
        body = web(port, "/")[1]
        assert "no backup yet" in body and "function backupSaved()" in body and "id='bkr'" in body
    assert "no backup yet" not in web(port, "/fixtures")[1]
    send(port, "/backup/saved")
    assert "no backup yet" not in web(port, "/")[1] and "Last backup" not in web(port, "/")[1]


def test_search_finds_it_by_other_words(served):
    import json
    _, port = served
    for q in ("backup", "restore", "export", "new phone"):
        found = {g["g"]: [(i["t"], i["u"]) for i in g["items"]] for g in json.loads(web(port, "/search?q=" + q.replace(" ", "%20"))[1])["groups"]}
        assert ("Backup", "/settings?open=backup") in found.get("Pages and settings", []), q
    assert "<details class='cg' open><summary><b>Backup</b>" in web(port, "/settings?open=backup")[1]


# ---- the phone's own part
def test_the_phone_offers_every_file_for_a_backup_and_reports_it_only_when_stored():
    kt = (ROOT / "android/app/src/main/java/com/scoresense/app/MainActivity.kt").read_text()
    chooser = kt[kt.index("override fun onShowFileChooser"):][:900]
    assert "acceptTypes" in chooser and '"*/*"' in chooser and '"image/*"' in chooser       # slip pictures still open the pictures
    save = kt[kt.index("private fun saveDownload"):]
    save = save[:save.index("override fun onCreate")]
    assert 'startsWith("proofpick-backup")' in save and save.index("openOutputStream") < save.index("window.backupSaved") < save.index("Download failed")
    assert "ACTION_SEND" in save and "FLAG_GRANT_READ_URI_PERMISSION" in save and "function backupSaved()" in backup.SAVE_JS
    assert "accept='.zip,application/zip'" in (ROOT / "scoresense/backup.py").read_text()      # what the phone looks for to open the files instead of the pictures
