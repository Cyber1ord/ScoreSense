"""Past basketball scores for the model: ESPN public score feeds (NBA, WNBA, US college) and the EuroLeague / EuroCup feed.
Fetched only when you press Refresh."""
import json
from datetime import datetime, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS bb_games (
    date TEXT, league TEXT, home TEXT, away TEXT, hp INTEGER, ap INTEGER,
    UNIQUE(date, home, away)
);
"""
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball"
ESPN_LEAGUES = {"NBA": "nba", "WNBA": "wnba"}
EURO = "https://api-live.euroleague.net/v2/competitions/{code}/seasons/{code}{year}/games"
EURO_LEAGUES = {"EuroLeague": "E", "EuroCup": "U"}
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 12) ScoreSense/1.0"}   # ESPN refuses unusual long agent strings


# Clubs change their sponsor names from season to season: fold the old names into the current one so a team keeps its history.
BB_ALIASES = {
    "EA7 Emporio Armani Milan": "Armani Olimpia Milan", "Fenerbahce Beko Istanbul": "Fenerbahce Tarfin Istanbul",
    "Kosner Baskonia Vitoria-Gasteiz": "Baskonia Vitoria-Gasteiz", "Maccabi Playtika Tel Aviv": "Maccabi Rapyd Tel Aviv",
    "Virtus Segafredo Bologna": "Virtus Bologna", "Aris Midea Thessaloniki": "Aris Thessaloniki", "Aris Thessaloniki Betsson": "Aris Thessaloniki",
    "Besiktas Fibabanka Istanbul": "Besiktas Fuzul Istanbul", "Besiktas GAIN Istanbul": "Besiktas Fuzul Istanbul",
    "Hapoel Bank Yahav Jerusalem": "Hapoel Midtown Jerusalem", "Hapoel Shlomo Tel Aviv": "Hapoel IBI Tel Aviv",
    "7Bet-Lietkabelis Panevezys": "Lietkabelis Panevezys", "BAXI Manresa": "Kids&Us Manresa", "ratiopharm Ulm": "ratiopharm ulm"}


def _pts(x):
    v = x.get("value") if isinstance(x, dict) else x
    return None if v is None else int(round(float(v)))


def parse_espn(events, league):
    """Finished games only. The date is the US evening date (UTC minus 6 hours)."""
    out = []
    for e in events:
        c = (e.get("competitions") or [{}])[0]
        if not c.get("status", {}).get("type", {}).get("completed"):
            continue
        side = {x["homeAway"]: x for x in c.get("competitors", [])}
        if "home" not in side or "away" not in side:
            continue
        hp, ap = _pts(side["home"].get("score")), _pts(side["away"].get("score"))
        if hp is None or ap is None or (hp == 0 and ap == 0):
            continue
        when = datetime.strptime(e["date"][:16], "%Y-%m-%dT%H:%M") - timedelta(hours=6)
        out.append({"date": when.date().isoformat(), "league": league, "home": side["home"]["team"]["displayName"],
                    "away": side["away"]["team"]["displayName"], "hp": hp, "ap": ap})
    return out


def parse_euro(data, league):
    out = []
    for g in data:
        if not g.get("played"):
            continue
        hp, ap = g["local"]["score"], g["road"]["score"]
        if not hp and not ap:
            continue
        out.append({"date": g["utcDate"][:10], "league": league, "home": BB_ALIASES.get(g["local"]["club"]["name"], g["local"]["club"]["name"]),
                    "away": BB_ALIASES.get(g["road"]["club"]["name"], g["road"]["club"]["name"]), "hp": int(hp), "ap": int(ap)})
    return out


def _season_years(today, n):
    y = int(today[:4]) if int(today[5:7]) >= 8 else int(today[:4]) - 1   # a season starts in autumn
    return [y - i for i in range(n)]


def run_bball(conn, fetch, today, seasons=2, leagues=("NBA", "WNBA", "EuroLeague", "EuroCup")):
    """Download past games. Returns (rows, status, errors); the caller saves them."""
    rows, errs, parts = [], [], []
    for lg in leagues:
        got = 0
        try:
            if lg in ESPN_LEAGUES:
                sport = ESPN_LEAGUES[lg]
                teams = json.loads(fetch(f"{ESPN}/{sport}/teams?limit=50", headers=UA))["sports"][0]["leagues"][0]["teams"]
                seen = set()
                for y in _season_years(today, seasons):
                    for t in teams:
                        try:
                            ev = json.loads(fetch(f"{ESPN}/{sport}/teams/{t['team']['id']}/schedule?season={y + 1}", headers=UA))["events"]
                        except Exception as err:
                            errs.append(f"{lg} team {t['team']['id']}: {err}")
                            continue
                        for r in parse_espn(ev, lg):
                            k = (r["date"], r["home"], r["away"])
                            if k not in seen:
                                seen.add(k)
                                rows.append(r)
                                got += 1
            else:
                code = EURO_LEAGUES[lg]
                for y in _season_years(today, seasons):
                    try:
                        data = json.loads(fetch(EURO.format(code=code, year=y + 1), headers=UA))["data"]
                    except Exception as err:
                        errs.append(f"{lg} {y + 1}: {err}")
                        continue
                    part = parse_euro(data, lg)
                    rows += part
                    got += len(part)
        except Exception as err:
            errs.append(f"{lg}: {err}")
        parts.append(f"{lg} {got}")
    return rows, "basketball games read: " + ", ".join(parts), errs


def save(conn, rows):
    n = 0
    for r in rows:
        n += conn.execute("INSERT OR IGNORE INTO bb_games (date,league,home,away,hp,ap) VALUES (?,?,?,?,?,?)",
                          (r["date"], r["league"], r["home"], r["away"], r["hp"], r["ap"])).rowcount
    conn.commit()
    return n
