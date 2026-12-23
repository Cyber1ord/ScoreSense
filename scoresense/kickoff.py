"""Has a game kicked off yet? Anything learned after kick-off (news, line-ups, a new forecast) must never count as a pre-match fact, so the collectors
and the forecast saver ask here first. Every stored fixture time is on the phone's own clock, the one the person (and SportyBet) uses. The sources differ: ESPN and the
odds feeds give a full time that is turned into it, football-data writes UK time and Vitibet Central European time, so those go through to_phone() when they are read.
A game without a time is treated as starting at 12:00 (the middle of the day), so same-day reads for such games stop around midday."""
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


AHEAD = {"uk": 0, "cet": 1}      # hours ahead of UTC in winter; both clocks change on the same nights


def _parts(text):
    try:
        hh, mm = (int(x) for x in (text or "").strip().split(":")[:2])
        return (hh, mm) if 0 <= hh < 24 and 0 <= mm < 60 else None
    except ValueError:
        return None


def utc(day, hhmm):
    """A stored date and time (the phone's clock) as an aware UTC time, or None when there is no time."""
    t = _parts(hhmm)
    try:
        d = dt.date.fromisoformat(str(day))
    except ValueError:
        return None
    return dt.datetime(d.year, d.month, d.day, *t).astimezone(dt.timezone.utc) if t else None


def to_phone(day, hhmm, zone):
    """"15:00" on the UK's or Central Europe's clock as the phone's time. The game keeps the date its source gives it, so one that starts past midnight on the phone
    is stored as 23:59. "" when the source gave no time."""
    t = _parts(hhmm)
    if not t:
        return ""
    d = dt.date.fromisoformat(day)
    when = (dt.datetime(d.year, d.month, d.day, *t, tzinfo=dt.timezone.utc) - dt.timedelta(hours=AHEAD[zone] + uk_offset_hours(d))).astimezone()
    return "23:59" if when.date() > d else "00:00" if when.date() < d else when.strftime("%H:%M")


def kickoff_utc(conn, day, home, away):
    """The kick-off as an aware UTC time, from the fixture list; None when the game is not listed."""
    try:
        r = conn.execute("SELECT time FROM fixtures WHERE date=? AND home=? AND away=?", (day, home, away)).fetchone()
    except Exception:
        return None
    return None if r is None else utc(day, r[0]) or utc(day, UNKNOWN_TIME)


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
