"""API-Football (free plan, 100 calls a day): fixtures for European games, and their predictions."""
import json
import unicodedata
from datetime import date, datetime, timedelta

from scoresense.sources import get_setting, set_setting

BASE = "https://v3.football.api-sports.io"
EUROPE = {"England", "Scotland", "Wales", "Northern-Ireland", "Ireland", "Spain", "Germany", "Italy", "France", "Netherlands",
          "Belgium", "Portugal", "Turkey", "Greece", "Austria", "Switzerland", "Denmark", "Sweden", "Norway", "Finland",
          "Poland", "Czech-Republic", "Croatia", "Serbia", "Romania", "Bulgaria", "Hungary", "Slovakia", "Slovenia", "Ukraine",
          "Russia", "Israel", "Cyprus", "Iceland", "Bosnia-and-Herzegovina", "Albania", "Montenegro", "Belarus", "Georgia"}
OURS = {("england", n) for n in ("premier league", "championship", "league one", "league two", "national league")} | \
    {("scotland", "premiership"), ("scotland", "championship"), ("spain", "la liga"), ("spain", "segunda division"),
     ("germany", "bundesliga"), ("germany", "2. bundesliga"), ("italy", "serie a"), ("italy", "serie b"),
     ("france", "ligue 1"), ("france", "ligue 2"), ("netherlands", "eredivisie"), ("belgium", "jupiler pro league"),
     ("belgium", "pro league"), ("portugal", "primeira liga"), ("turkey", "super lig"), ("greece", "super league 1"),
     ("greece", "super league")}   # leagues the app already models from football-data
LIMIT = 95   # stay under the free plan's 100 calls a day


def _plain(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower().strip()


def _check(data):
    if data.get("errors"):
        raise ValueError(f"API-Football says: {data['errors']}")
    return data


def headers_for(conn):
    key = get_setting(conn, "apifootball_key")
    return {"x-apisports-key": key} if key else None


def parse_fixtures(text):
    """Games not yet played, in European competitions the app does not already model itself."""
    out = []
    for r in _check(json.loads(text)).get("response", []):
        lg, fx = r["league"], r["fixture"]
        country, name = lg.get("country") or "", lg.get("name") or ""
        uefa = name.startswith("UEFA")
        if fx["status"]["short"] not in ("NS", "TBD") or (not uefa and country not in EUROPE):
            continue
        if (_plain(country), _plain(name)) in OURS:
            continue
        when = datetime.fromisoformat(fx["date"]).astimezone()
        out.append(dict(id=fx["id"], date=when.date().isoformat(), time=when.strftime("%H:%M"),
                        league="AF:" + (name if uefa else f"{country} · {name}"),
                        home=r["teams"]["home"]["name"], away=r["teams"]["away"]["name"]))
    return out


def parse_prediction(text):
    resp = _check(json.loads(text)).get("response") or []
    if not resp:
        return None
    p = resp[0]["predictions"]
    pc = lambda k: float(str(p["percent"][k]).strip("% ")) / 100
    return dict(p_h=pc("home"), p_d=pc("draw"), p_a=pc("away"), advice=p.get("advice") or "",
                over25=str(p.get("under_over") or "").startswith("+"))


def run_apifootball(conn, fetch, today, days=3, max_pred=40, url=BASE):
    headers = headers_for(conn)
    if not headers:
        return "no API key saved yet (Settings, API-Football key)"
    ckey = f"af_calls_{today}"
    calls = int(get_setting(conn, ckey, "0") or 0)

    def get(path):
        nonlocal calls
        calls += 1
        set_setting(conn, ckey, str(calls))
        return fetch(f"{url.rstrip('/')}/{path}", headers=headers)

    saved, preds = 0, 0
    day0 = date.fromisoformat(today)
    for i in range(days):
        if calls >= LIMIT:
            break
        for g in parse_fixtures(get(f"fixtures?date={(day0 + timedelta(i)).isoformat()}")):
            cur = conn.execute("INSERT OR IGNORE INTO fixtures (date,time,league,home,away) VALUES (?,?,?,?,?)",
                               (g["date"], g["time"], g["league"], g["home"], g["away"]))
            saved += cur.rowcount
            conn.execute("INSERT OR REPLACE INTO api_fixtures VALUES (?,?,?,?,?)", (g["id"], g["date"], g["time"], g["home"], g["away"]))
    pending = conn.execute(
        "SELECT * FROM api_fixtures WHERE date >= ? AND date <= ? AND fixture_id NOT IN (SELECT fixture_id FROM api_pred) "
        "ORDER BY date, time", (today, (day0 + timedelta(1)).isoformat())).fetchall()
    for f in pending[:max_pred]:
        if calls >= LIMIT:
            break
        p = parse_prediction(get(f"predictions?fixture={f['fixture_id']}"))
        if p:
            conn.execute("INSERT OR REPLACE INTO api_pred VALUES (?,?,?,?,?,?,?,?,?)",
                         (f["fixture_id"], f["date"], f["home"], f["away"], p["p_h"], p["p_d"], p["p_a"], p["advice"], int(p["over25"])))
            preds += 1
    conn.commit()
    return f"{saved} matches saved, {preds} predictions, {calls} of 100 free calls used today"
