"""Keeps the saved record honest and small. Runs after every rebuild; safe to run any number of times.

Before Dec 2026 the app saved a forecast (and a full copy of its card, every day) for every listed game, including games five months away:
about 15 MB a day, and the "first" forecast those games would be graded on was made long before anyone knew the squads or had a price.
A forecast is now recorded only inside RECORD_DAYS of the game, so what is too early is cleared here and made again when the game is near."""
from datetime import date, timedelta

RECORD_DAYS = 7          # a forecast is recorded (and later graded) only this close to the game
VACUUM_OVER = 20_000_000 # give space back to the phone once this many bytes are free inside the file


def recordable(day, today):
    """Is this game close enough for its forecast to be put on the record?"""
    return str(day) <= (date.fromisoformat(str(today)) + timedelta(days=RECORD_DAYS)).isoformat()


def run(conn, today):
    """Returns the number of rows cleared or slimmed."""
    edge = (date.fromisoformat(str(today)) + timedelta(days=RECORD_DAYS)).isoformat()
    old = (date.fromisoformat(str(today)) - timedelta(days=2)).isoformat()
    n = 0
    for sql in ("DELETE FROM pred_rev WHERE date>?", "DELETE FROM predictions WHERE fixture_date>?", "DELETE FROM pred_market WHERE date>?",
                "DELETE FROM pred_goals WHERE date>?", "DELETE FROM prediction_ledger WHERE sport='football' AND date>?"):
        n += conn.execute(sql, (edge,)).rowcount
    # the full card copy is only ever shown from the newest entry of a game that is still near; every entry keeps its chances and its reason
    n += conn.execute("UPDATE pred_rev SET snap=NULL WHERE snap IS NOT NULL AND (date<? OR rev < (SELECT MAX(x.rev) FROM pred_rev x "
                      "WHERE x.date=pred_rev.date AND x.home=pred_rev.home AND x.away=pred_rev.away))", (old,)).rowcount
    if not conn.execute("SELECT 1 FROM settings WHERE key='up_chance_v1'").fetchone():
        # 1UP / 2UP legs were saved with the chance of a plain win, though they also pay when the team only leads: learning from them would be wrong
        n += conn.execute("UPDATE my_picks SET model_p=NULL WHERE market LIKE '%UP' AND model_p IS NOT NULL").rowcount
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('up_chance_v1', '1')")
    conn.commit()
    free = conn.execute("PRAGMA freelist_count").fetchone()[0] * conn.execute("PRAGMA page_size").fetchone()[0]
    if free > VACUUM_OVER:
        conn.execute("VACUUM")
    return n
