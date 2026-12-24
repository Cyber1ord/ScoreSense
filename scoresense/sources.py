"""Where the app gets its data: a list of sources the user can see, switch off, and add to."""
from datetime import date

from scoresense import smallleagues
from scoresense.loader import FIXTURES_URL, OPENFOOTBALL_URL, RESULTS_URL, _http_get, long_season, OPENFOOTBALL_CODE, \
    parse_fixtures_csv, parse_openfootball, parse_results_csv

KINDS = {"oddsapi": "Games and bookmaker odds (The Odds API, needs a free key)", "results_csv": "Past results (football-data CSV)", "fixtures_csv": "Upcoming games (football-data CSV)",
         "openfootball": "Upcoming games (openfootball JSON)", "vitibet": "Vitibet quick tips (its own chances and picks)",
         "basketball": "Past basketball scores (ESPN, EuroLeague)", "cups": "European cup results for the Elo line (ESPN)",
         "fpl": "Premier League team news (Fantasy Premier League)", "espnleagues": "More leagues, games, results and odds (ESPN)",
         "small_csv": "Prices for 15 smaller leagues (football-data country files)",
         "sofascore": "Sofascore odds as another market line (unofficial feed, weighed by its own record)",
         "propline": "A second set of bookmaker odds (PropLine, needs a free key)",
         "sporty": "SportyBet's prices beside the sharp ones, for the SportyBet prices page (dino.markets, needs a free key)",
         "apifootball": "Injuries and starting lineups saved every day (API-Football, needs a free key)",
         "gdelt": "News mood saved before each game, graded later (GDELT, free, no key; changes no chance)"}
BUILTIN = [("football-data.co.uk results", "results_csv", RESULTS_URL),
           ("football-data.co.uk fixtures", "fixtures_csv", FIXTURES_URL),
           ("openfootball fixtures", "openfootball", OPENFOOTBALL_URL),
           ("The Odds API (games + odds, UEFA cups)", "oddsapi", "https://api.the-odds-api.com/v4"),
           ("PropLine odds (free key, second opinion + Pinnacle)", "propline", "https://api.prop-line.com/v1"),
           ("Vitibet tips (third opinion)", "vitibet", "https://www.vitibet.com/index.php?clanek=quicktips&sekce=fotbal&lang=en"),
           ("European cup results (Elo line)", "cups", "https://site.api.espn.com/apis/site/v2/sports/soccer"),
           ("More leagues worldwide (ESPN)", "espnleagues", "https://site.api.espn.com/apis/site/v2/sports/soccer"),
           ("football-data.co.uk smaller leagues (prices)", "small_csv", smallleagues.URL),
           ("SportyBet prices (free key)", "sporty", "https://api.dino.markets/v2"),
           ("Sofascore odds (outside market line)", "sofascore", "https://api.sofascore.com/api/v1"),
           ("API-Football injuries + lineups (free key, saved as history)", "apifootball", "https://v3.football.api-sports.io"),
           ("News mood (GDELT, free)", "gdelt", "https://api.gdeltproject.org/api/v2/doc/doc"),
           ("Premier League team news (FPL)", "fpl", "https://fantasy.premierleague.com/api/bootstrap-static/"),
           ("Basketball scores (NBA, WNBA, NCAA, EuroLeague, EuroCup)", "basketball", "https://site.api.espn.com/apis/site/v2/sports/basketball")]


def seed_builtin(conn):
    from scoresense.oddsapi import ALIASES
    for alias, canonical in ALIASES.items():
        conn.execute("INSERT OR IGNORE INTO aliases (alias, canonical) VALUES (?,?)", (alias, canonical))
    for name, kind, url in BUILTIN:
        conn.execute("INSERT OR IGNORE INTO sources (name, kind, url, enabled, builtin) VALUES (?,?,?,?,1)", (name, kind, url, 0 if kind == "sofascore" else 1))
    if not conn.execute("SELECT 1 FROM settings WHERE key='sofa_off_v1'").fetchone():      # Sofascore refuses the app (403): off until the person turns it on
        conn.execute("UPDATE sources SET enabled=0 WHERE kind='sofascore' AND builtin=1")
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('sofa_off_v1', '1')")


def get_setting(conn, key, default=""):
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def set_setting(conn, key, value):
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value))
    conn.commit()


def load_sources(conn, enabled_only=False):
    q = "SELECT * FROM sources" + (" WHERE enabled=1" if enabled_only else "") + " ORDER BY builtin DESC, id"
    return [dict(r) for r in conn.execute(q) if r["kind"] != "ainews"]      # the AI news source was retired: an old row is ignored


def add_source(conn, name, kind, url):
    name, url = (name or "").strip(), (url or "").strip()
    if kind not in KINDS or not name or not url.startswith(("http://", "https://")):
        raise ValueError("Give a name, a type and a web address starting with http:// or https://")
    try:
        cur = conn.execute("INSERT INTO sources (name, kind, url, enabled, builtin) VALUES (?,?,?,1,0)", (name, kind, url))
    except Exception:
        raise ValueError("A source with that name already exists")
    conn.commit()
    return cur.lastrowid


def set_enabled(conn, sid, on):
    conn.execute("UPDATE sources SET enabled=? WHERE id=?", (1 if on else 0, sid))
    conn.commit()


def delete_source(conn, sid):
    conn.execute("DELETE FROM sources WHERE id=? AND builtin=0", (sid,))  # built-in sources can only be switched off
    conn.commit()


def add_alias(conn, alias, canonical_name):
    alias, canonical_name = (alias or "").strip(), (canonical_name or "").strip()
    if not alias or not canonical_name:
        raise ValueError("Type both names")
    conn.execute("INSERT OR REPLACE INTO aliases (alias, canonical) VALUES (?,?)", (alias, canonical_name))
    from scoresense.names import rename_listed
    rename_listed(conn, alias, canonical_name, date.today().isoformat())
    conn.commit()


def probe(src, leagues=("E0",), fetch=None, fetch_conn=None):
    """Try one download from this source and say what it contains. Saves nothing."""
    fetch = fetch or _http_get
    today = date.today()
    try:
        if src["kind"] == "oddsapi":
            import json
            key = get_setting(fetch_conn, "oddsapi_key") if fetch_conn is not None else ""
            if not key:
                return "failed: no API key saved yet"
            try:   # the sports list costs no credits
                info = json.loads(fetch(src["url"].rstrip("/") + f"/sports?apiKey={key}"))
            except Exception as err:
                return "failed: " + str(err).replace(key, "…")
            if isinstance(info, dict):
                return f"failed: {info.get('message')}"
            return f"OK: key works, {sum(1 for s in info if str(s.get('key', '')).startswith('soccer'))} soccer competitions listed (this check costs no credits)"
        if src["kind"] == "propline":
            from scoresense import propline
            return propline.probe(fetch_conn, fetch, src["url"])
        if src["kind"] == "vitibet":
            from scoresense import vitibet
            rows = vitibet.parse_tips(fetch(src["url"], headers={"User-Agent": "ProofPick (personal use; fetched only when the user presses Refresh)"}))
            return f"OK: {len(rows)} football tips for games still to be played" if rows else "OK but no tips on the page right now"
        if src["kind"] == "basketball":
            import json
            from scoresense import bloader
            teams = json.loads(fetch(f"{bloader.ESPN}/nba/teams?limit=50", headers=bloader.UA))["sports"][0]["leagues"][0]["teams"]
            return f"OK: ESPN answers ({len(teams)} NBA teams listed). Scores are downloaded when you press Refresh"
        if src["kind"] == "cups":
            import json
            from scoresense import elo
            ev = json.loads(fetch(f"{elo.ESPN_SOCCER}/uefa.champions/scoreboard?dates={today.year}{today.month:02d}", headers=elo.UA)).get("events", [])
            return f"OK: ESPN answers ({len(ev)} Champions League games this month). Cup results are downloaded when you press Refresh"
        if src["kind"] == "espnleagues":
            import json
            from scoresense import espnleagues as el
            ev = json.loads(fetch(f"{el.ESPN}/aus.1/scoreboard?dates={today.year}{today.month:02d}", headers=el.UA)).get("events", [])
            return f"OK: ESPN answers ({len(ev)} A-League games this month). {len(el.LEAGUES)} leagues are downloaded when you press Refresh"
        if src["kind"] == "small_csv":
            return smallleagues.probe(fetch)
        if src["kind"] == "sporty":
            from scoresense import sporty
            return sporty.probe(fetch_conn, fetch) if fetch_conn is not None else "failed: no key saved yet"
        if src["kind"] == "sofascore":
            from scoresense import extlines
            ev = extlines.parse_sofa_events(fetch(f"{extlines.SOFA}/sport/football/scheduled-events/{today.isoformat()}", headers=extlines.UA))
            return f"OK: Sofascore answers ({len(ev)} games listed today). Odds are read for games we already list when you press Refresh"
        if src["kind"] == "apifootball":
            from scoresense import apifootball
            return apifootball.probe(fetch_conn, fetch, apifootball.key_from(fetch_conn), today.isoformat()) if fetch_conn is not None else "needs a free API-Football key (Settings)"
        if src["kind"] == "gdelt":
            from scoresense import buzz
            return buzz.probe(fetch)
        if src["kind"] == "fpl":
            from scoresense import fpl
            rows = fpl.parse(fetch(src["url"], headers=fpl.UA))
            return f"OK: {len(rows)} Premier League players currently flagged (injured, doubtful, suspended). Shown as a warning, not used in the prediction"
        if src["kind"] == "results_csv":
            start = today.year if today.month >= 7 else today.year - 1
            season = f"{start % 100:02d}{(start + 1) % 100:02d}"
            rows = parse_results_csv(fetch(src["url"].format(season=season, league=leagues[0])), leagues[0], season)
            return f"OK: {len(rows)} played matches for {leagues[0]} this season, latest {max((r['date'] for r in rows), default='none')}"
        if src["kind"] == "fixtures_csv":
            rows = parse_fixtures_csv(fetch(src["url"]))
        elif src["kind"] == "openfootball":
            rows = parse_openfootball(fetch(src["url"].format(season=long_season(today), code=OPENFOOTBALL_CODE[leagues[0]])), leagues[0])
        else:
            return "failed: unknown source type"
        dates = [r["date"] for r in rows]
        up = [d for d in dates if d >= today.isoformat()]
        return f"OK: {len(rows)} matches, {len(up)} upcoming, dates {min(dates)} to {max(dates)}" if dates else "OK but it holds 0 matches"
    except Exception as err:
        return f"failed: {err}"
