"""Has a game kicked off yet? Anything learned after kick-off (news, line-ups, a new forecast) must never count as a pre-match fact, so the collectors
and the forecast saver ask here first. Fixture times come from the football-data feed, which uses UK local time; a game without a time is treated as
starting at 12:00 UK time (the middle of the day), so same-day reads for such games stop around midday."""
import datetime as dt

UNKNOWN_TIME = "12:00"


def _last_sunday(year, month):
    d = dt.date(year, month, 31 if month in (3, 10) else 30)
    while d.weekday() != 6:
        d -= dt.timedelta(days=1)
    return d


def uk_offset_hours(day):
    """UK summer time runs from the last Sunday of March to the last Sunday of October (close enough: the changeover hour is ignored)."""
    return 1 if _last_sunday(day.year, 3) <= day < _last_sunday(day.year, 10) else 0


def kickoff_utc(conn, day, home, away):
    """The kick-off as an aware UTC time, from the fixture list; None when the game is not listed."""
    try:
        r = conn.execute("SELECT time FROM fixtures WHERE date=? AND home=? AND away=?", (day, home, away)).fetchone()
    except Exception:
        return None
    if r is None:
        return None
    t = (r[0] or "").strip()
    if len(t) < 4 or ":" not in t:
        t = UNKNOWN_TIME
    try:
        d = dt.date.fromisoformat(day)
        hh, mm = (int(x) for x in t.split(":")[:2])
        return dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=dt.timezone.utc) - dt.timedelta(hours=uk_offset_hours(d))
    except ValueError:
        return None


def aware(value):
    """A timestamp as an aware time: naive values are the phone's local time, which is how the app saves its own timestamps."""
    if isinstance(value, str):
        value = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value if value.tzinfo else value.astimezone()


def started(conn, day, home, away, now=None):
    """True when the game's kick-off has passed. A game that is not listed counts as not started (nothing to compare with)."""
    k = kickoff_utc(conn, day, home, away)
    if k is None:
        return False
    return aware(now or dt.datetime.now(dt.timezone.utc)) >= k


def clock(today, now=None):
    """The time to compare kick-offs with. Normally the real time; when a caller works as of another day (a replay or a test) the clock is the start of that day."""
    if now is not None:
        return aware(now)
    real = dt.datetime.now(dt.timezone.utc)
    if real.astimezone().date().isoformat() == str(today) or real.date().isoformat() == str(today):
        return real
    return dt.datetime.fromisoformat(str(today)).replace(tzinfo=dt.timezone.utc)
