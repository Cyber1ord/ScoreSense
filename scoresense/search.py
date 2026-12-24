"""The search bar at the top of every page: one box that finds teams, games, leagues, pages, settings and saved picks. Pure lookups, nothing is changed."""
import re

# (what it is called, extra words people would type, where it lives)
SETTINGS = [
    ("Theme (yellow or green)", "colour color dark look", "/settings"),
    ("Odds API key", "oddsapi the odds api bookmaker prices key", "/settings"),
    ("PropLine key", "propline pinnacle odds key", "/settings"),
    ("SportyBet price key", "sportybet dino markets prices key", "/settings"),
    ("Gemini key", "google gemini slip reader key", "/settings"),
    ("Claude key", "anthropic claude slip reader key", "/settings"),
    ("API-Football key", "api football api-sports injuries lineups starting eleven saved history key", "/settings"),
    ("Price check", "sportybet price fair value odds check slip good poor cut", "/mypicks"),
    ("Slip reader", "read my slip screenshot reader phone gemini claude auto", "/settings"),
    ("My model mode", "learned own balanced market mode", "/settings"),
    ("Data sources", "sources refresh status test football-data espn vitibet sofascore", "/settings"),
    ("Backup", "back up save restore load export download all data new phone lost", "/settings?open=backup"),
    ("Refresh data", "update reload load games", "/settings"),
    ("Team name aliases", "alias names spelling same team", "/settings"),
    ("Model report", "accuracy calibration clv closing line odds tracker brier", "/modelreport"),
    ("Odds tracker", "line movement odds history closing price clv", "/modelreport"),
]
PAGES = [("My model", "home dashboard picks chances", "/"), ("Matches", "football fixtures games today tomorrow", "/fixtures"),
         ("Tables", "league table standings", "/tables"),
         ("Simulator", "simulate match play two teams 3d emulator game 10000", "/sim"),
         ("Team profile", "team form record rest", "/team"), ("Ask the model", "two teams any match predict", "/ask"),
         ("Basketball", "nba euroleague acb points", "/basketball"), ("Slip builder", "accumulator ticket build my slip", "/slip"),
         ("Single pick", "one game a day best rated 2 odds record won lost", "/single"),
         ("SportyBet prices", "sportybet value edge too high fair price good price", "/sporty"),
         ("Results", "graded finished scores", "/results"),
         ("Model report", "accuracy tests backtest", "/modelreport"), ("Browser", "web sites browse", "/browser"),
         ("My picks", "slips tickets won lost read screenshot", "/mypicks"), ("How it works", "help explain", "/how"), ("Settings", "keys options", "/settings")]
LIMITS = {"Teams": 6, "Games": 6, "Leagues": 4, "Pages and settings": 6, "My picks": 5}


def _words(q):
    return [w for w in re.split(r"\s+", (q or "").strip().lower()) if w]


def _hit(words, *texts):
    blob = " ".join(texts).lower()
    return all(w in blob for w in words)


def search(conn, rows, q, league_names, today=""):
    """[{'g': group, 'items': [{'t': text, 'm': small text, 'u': link}]}] for the words typed. Empty list for fewer than 2 letters."""
    words = _words(q)
    if not words or sum(len(w) for w in words) < 2:
        return []
    from urllib.parse import quote
    out = []

    def add(group, items):
        if items:
            out.append({"g": group, "items": items[:LIMITS[group]]})

    teams = []
    try:
        names = {r[0] for r in conn.execute("SELECT DISTINCT home FROM matches")} | {r[0] for r in conn.execute("SELECT DISTINCT away FROM matches")}
    except Exception:
        names = set()
    names |= {r["home"] for r in rows or []} | {r["away"] for r in rows or []}
    for n in sorted(names, key=lambda n: (not n.lower().startswith(words[0]), len(n), n)):
        if _hit(words, n):
            teams.append({"t": n, "m": "Team profile", "u": "/team?team=" + quote(n)})
    add("Teams", teams)

    games = []
    for r in rows or []:
        if _hit(words, r["home"] + " " + r["away"]):
            games.append({"t": f"{r['home']} v {r['away']}", "m": f"{r['date'][5:]} {r['time'] or ''}".strip(), "u": f"/?from={r['date']}&to={r['date']}"})
    add("Games", games)

    leagues = [{"t": name, "m": "League", "u": "/fixtures?league=" + quote(code)} for code, name in league_names.items() if _hit(words, name)]
    add("Leagues", leagues)

    pages = [{"t": n, "m": "Page" if u != "/settings" else "Settings", "u": u} for n, kw, u in PAGES if _hit(words, n, kw)]
    pages += [{"t": n, "m": "Settings" if u.startswith("/settings") else "Page", "u": u} for n, kw, u in SETTINGS if _hit(words, n, kw)]
    seen, uniq = set(), []
    for it in pages:
        if (it["t"], it["u"]) not in seen:
            seen.add((it["t"], it["u"]))
            uniq.append(it)
    add("Pages and settings", uniq)

    picks = []
    try:
        for p in conn.execute("SELECT home, away, market, pick, result, kick FROM my_picks ORDER BY rowid DESC LIMIT 400"):
            if _hit(words, p["home"] + " " + p["away"] + " " + (p["market"] or "") + " " + (p["pick"] or "")):
                picks.append({"t": f"{p['home']} v {p['away']} · {p['pick']}", "m": p["result"] or "Pending", "u": "/mypicks"})
    except Exception:
        pass
    add("My picks", picks)
    return out
