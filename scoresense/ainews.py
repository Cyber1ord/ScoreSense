"""A free AI model's read of the news before a game. With the person's own free Gemini key (Google AI Studio) the model, allowed to search the web,
lists who is out or doubtful for each side and how many first-team players that is. The answer is saved, shown on the game as an unverified note,
and the difference (away minus home key players missing) is logged as the 'ai_diff' feature. It is graded forward: the correction only uses it after
MIN_FEAT games with the feature have finished AND the walk-forward test shows a real gain over the market (see residual.py). Nothing here changes a
chance until then."""
import json
import re

from scoresense import kickoff, residual

SCHEMA = """
CREATE TABLE IF NOT EXISTS ai_news (
    day TEXT, home TEXT, away TEXT, home_out TEXT, away_out TEXT, home_n INTEGER, away_n INTEGER, note TEXT, fetched TEXT,
    UNIQUE(day, home, away)
);
"""
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODELS = ("gemini-3.8-flash", "gemini-flash-latest", "gemini-3.5-flash", "gemini-2.5-flash")
PROMPT = ("Football match: {home} (home) v {away} (away), {league}, on {day}. Search the web for the latest team news. "
          "List only players who are OUT or doubtful for this game (injury, suspension, illness) and how many of them are regular first-team starters. "
          "Do not guess; if you find nothing reliable say so. Reply with JSON only: "
          '{{"home_out": ["name (reason)"], "away_out": ["name (reason)"], "home_key": 0, "away_key": 0, "note": "one short sentence", "found": true}}')


BB_PROMPT = ("Basketball game: {home} (home) v {away} (away), {league}, on {day}. Search the web for the latest injury report and team news. "
             "List only players who are OUT or doubtful for this game (injury, rest, suspension, illness) and how many of them are regular rotation players "
             "(starters or the top eight in minutes). Do not guess; if you find nothing reliable say so. Reply with JSON only: "
             '{{"home_out": ["name (reason)"], "away_out": ["name (reason)"], "home_key": 0, "away_key": 0, "note": "one short sentence", "found": true}}')


def _prompt(fx):
    return (BB_PROMPT if fx.get("sport") == "basketball" else PROMPT).format(**fx)


class RateLimited(Exception):
    """Gemini said 'too many requests' on every model."""


# The free plans allow only a few dozen searches a day, so the news is read for the biggest competitions only:
# the top 11 European leagues and the two UEFA cups.
PRIORITY = ("E0", "SP1", "D1", "I1", "F1", "N1", "P1", "B1", "SC0", "T1", "G1", "OA:UEFA Champions League", "OA:UEFA Europa League")
PACE = 7.0           # seconds between questions: the free plan allows only a handful a minute
WAIT_AFTER_LIMIT = 25.0


def ensure(conn):
    conn.executescript(SCHEMA)


def parse(text):
    """The JSON object in a model reply (it may come wrapped in a code fence or with a sentence around it). Raises ValueError when there is none."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON in the reply")
    d = json.loads(m.group(0))
    return {"home_out": [str(x)[:60] for x in (d.get("home_out") or [])][:6], "away_out": [str(x)[:60] for x in (d.get("away_out") or [])][:6],
            "home_key": max(0, min(11, int(d.get("home_key") or 0))), "away_key": max(0, min(11, int(d.get("away_key") or 0))),
            "note": str(d.get("note") or "")[:200], "found": bool(d.get("found", True))}


def ask_gemini(fx, key, post):
    """One game through Gemini (with Google Search switched on). post(url, headers, body) -> reply text."""
    body = json.dumps({"contents": [{"parts": [{"text": _prompt(fx)}]}], "tools": [{"google_search": {}}],
                       "generationConfig": {"temperature": 0.0}}).encode()
    last, limited, missing = None, False, 0
    for model in MODELS:
        try:
            reply = json.loads(post(URL.format(model=model), {"x-goog-api-key": key, "Content-Type": "application/json"}, body))
            parts = reply["candidates"][0]["content"]["parts"]
            return parse("".join(p.get("text", "") for p in parts))
        except (KeyError, IndexError, ValueError) as e:
            last = e
            if "404" in str(last) or "not found" in str(last).lower():
                missing += 1
                continue
            break
        except Exception as e:      # network or quota
            last = e
            if "429" in str(e):
                limited = True
            if "404" in str(e):
                missing += 1
            if "404" in str(e) or "429" in str(e):      # not found, or this model's free limit is used up: each model has its own allowance, so try the next
                continue
            raise
    if limited:      # one model out of quota is the real story, even when a later, retired model answered 404
        raise RateLimited("Gemini's free limit is used up for now")
    if missing >= len(MODELS):
        raise ValueError("Gemini says none of the model names the app tries exist any more (404). The app needs an update.")
    raise ValueError(f"unreadable answer ({last})")


UA = {"User-Agent": "ProofPick/0.8", "Content-Type": "application/json"}      # some hosts refuse the default Python agent
TAVILY_URL = "https://api.tavily.com/search"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
LIMIT_CODES = ("429", "432", "433")      # too many requests / plan credits used up (Tavily uses 432 and 433)
SEARCH_NOTE = ("You cannot browse. Use ONLY the search results below; if they do not clearly name players who are out or doubtful, "
               "say so and set found to false. Never invent names.\n\nSearch results:\n{results}")


def norm(key):
    """A plain Gemini key (older callers) or a dict of keys -> {"gemini":..., "tavily":..., "groq":..., "serper":..., "openrouter":...} with empty ones left out."""
    d = {"gemini": key} if isinstance(key, str) else dict(key or {})
    return {k: v.strip() for k, v in d.items() if isinstance(v, str) and v.strip()}


def keys_from(conn):
    from scoresense.sources import get_setting
    return norm({k: get_setting(conn, f"{k}_key") for k in ("gemini", "tavily", "groq", "serper", "openrouter")})


SERPER_URL = "https://google.serper.dev/search"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODELS = ("openrouter/free", "openai/gpt-oss-120b:free", "meta-llama/llama-3.3-70b-instruct:free")      # free models come and go: try the router first, then two named ones
MIN_ITEMS = 3          # fewer articles than this from one search engine and the other is asked too (a second index to cross-check)


def _query(fx):
    return f"{fx['home']} vs {fx['away']} {fx['league']} {'basketball injury report' if fx.get('sport') == 'basketball' else 'team news injuries suspensions'} {fx['day']}"


def _tavily(fx, keys, post):
    try:
        found = json.loads(post(TAVILY_URL, dict(UA, Authorization="Bearer " + keys["tavily"]),
                                json.dumps({"query": _query(fx), "search_depth": "basic", "max_results": 6}).encode()))
    except Exception as e:
        if any(c in str(e) for c in LIMIT_CODES):
            raise RateLimited("Tavily's free credits are used up for now")
        raise
    return [(str(x.get("title", "")), str(x.get("content", ""))) for x in (found.get("results") or []) if x.get("content")]


def _serper(fx, keys, post):
    try:
        found = json.loads(post(SERPER_URL, dict(UA, **{"X-API-KEY": keys["serper"]}), json.dumps({"q": _query(fx), "num": 6}).encode()))
    except Exception as e:
        if any(c in str(e) for c in ("429", "402", "403")):      # too many requests / out of credits
            raise RateLimited("Serper's free credits are used up for now")
        raise
    return [(str(x.get("title", "")), str(x.get("snippet", ""))) for x in (found.get("organic") or []) if x.get("snippet")]


def _gather(fx, keys, post):
    """Articles from the search engines that have a key. A second engine is asked only when the first found little. Raises RateLimited when every engine is used up."""
    items, limited, tried = [], 0, 0
    for name, fn in (("tavily", _tavily), ("serper", _serper)):
        if not keys.get(name):
            continue
        tried += 1
        if items and len(items) >= MIN_ITEMS:
            break
        try:
            more = fn(fx, keys, post)
        except RateLimited:
            limited += 1
            continue
        seen = {t for t, _ in items}
        items += [(t, c) for t, c in more if t not in seen]
    if not items and tried and limited == tried:
        raise RateLimited("The free search credits are used up for now")
    return items


def _read_groq(prompt, keys, post):
    last, limited = None, False
    for model in GROQ_MODELS:
        try:
            body = json.dumps({"model": model, "temperature": 0, "messages": [{"role": "user", "content": prompt}]}).encode()
            reply = json.loads(post(GROQ_URL, dict(UA, Authorization="Bearer " + keys["groq"]), body))
            return parse(reply["choices"][0]["message"]["content"])
        except (KeyError, IndexError, ValueError) as e:
            last = e
            break
        except Exception as e:
            last = e
            if "429" in str(e):
                limited = True
                continue
            if "404" in str(e):
                continue
            raise
    if limited:
        raise RateLimited("Groq's free limit is used up for now")
    raise ValueError(f"unreadable answer from Groq ({last})")


def _read_openrouter(prompt, keys, post):
    last, limited = None, False
    for model in OPENROUTER_MODELS:
        try:
            body = json.dumps({"model": model, "temperature": 0, "messages": [{"role": "user", "content": prompt}]}).encode()
            reply = json.loads(post(OPENROUTER_URL, dict(UA, Authorization="Bearer " + keys["openrouter"]), body))
            return parse(reply["choices"][0]["message"]["content"])
        except (KeyError, IndexError, ValueError, TypeError) as e:
            last = e          # a free model that answered badly or is retired: the next one may do better
            continue
        except Exception as e:
            last = e
            if "429" in str(e) or "402" in str(e):
                limited = True
                continue
            if "404" in str(e) or "400" in str(e):
                continue
            raise
    if limited:
        raise RateLimited("OpenRouter's free limit is used up for now")
    raise ValueError(f"unreadable answer from OpenRouter ({last})")


def ask_search(fx, keys, post):
    """Tavily and/or Serper find the articles, a free Groq or OpenRouter model reads them. Raises RateLimited when every free plan in the chain is used up."""
    items = _gather(fx, keys, post)
    if not items:
        return {"home_out": [], "away_out": [], "home_key": 0, "away_key": 0, "note": "no news found", "found": False}
    results = "\n".join(f"- {t[:120]}: {c[:500]}" for t, c in items[:8])
    prompt = _prompt(fx) + "\n\n" + SEARCH_NOTE.format(results=results)
    limited, last = False, None
    for name, fn in (("groq", _read_groq), ("openrouter", _read_openrouter)):
        if not keys.get(name):
            continue
        try:
            return fn(prompt, keys, post)
        except RateLimited:
            limited = True
        except Exception as e:
            last = e
    if limited and not last:
        raise RateLimited("The free reading models are used up for now")
    raise last or ValueError("needs a free reading model key: Groq or OpenRouter (Settings)")


def ask(fx, key, post):
    """One game: a search key (Tavily or Serper) with a reading key (Groq or OpenRouter) first, Gemini otherwise or when those are out of free allowance."""
    keys = norm(key)
    limited, last = False, None
    if (keys.get("tavily") or keys.get("serper")) and (keys.get("groq") or keys.get("openrouter")):
        try:
            return ask_search(fx, keys, post)
        except RateLimited:
            limited = True
        except Exception as e:
            last = e
    if keys.get("gemini"):
        try:
            return ask_gemini(fx, keys["gemini"], post)
        except RateLimited:
            limited = True
        except Exception as e:
            last = e
    if limited:
        raise RateLimited("The free limit is used up on every provider with a key")
    if last:
        raise last
    raise ValueError("needs a free key: a search key (Tavily or Serper) with a reading key (Groq or OpenRouter), or Gemini (Settings)")


def run(conn, post, today, key, days=2, limit=14, now=None):
    """Read the news for the next few days' games that have not been read yet. Returns (games saved, status, errors)."""
    ensure(conn)
    if not norm(key):
        return 0, "needs a free key (Settings): Tavily or Serper with Groq or OpenRouter, or Gemini", []
    marks = ",".join("?" * len(PRIORITY))
    fixtures = conn.execute("SELECT date, league, home, away FROM fixtures WHERE date BETWEEN ? AND date(?, '+%d day') AND league IN (%s) "
                            "ORDER BY date, time" % (days, marks), (today, today, *PRIORITY)).fetchall()
    done, errs, saved = 0, [], 0
    for f in fixtures:
        if kickoff.started(conn, f["date"], f["home"], f["away"], kickoff.clock(today, now)):
            continue                      # news read after kick-off is not pre-match news: never ask, never save
        if conn.execute("SELECT 1 FROM ai_news WHERE day=? AND home=? AND away=? AND fetched=?", (f["date"], f["home"], f["away"], today)).fetchone():
            continue
        if done >= limit:
            break
        done += 1
        try:
            r = ask({"home": f["home"], "away": f["away"], "league": f["league"], "day": f["date"]}, key, post)
        except Exception as e:
            errs.append(f"{f['home']} v {f['away']}: {e}")
            if len(errs) >= 3:
                break
            continue
        conn.execute("INSERT OR REPLACE INTO ai_news VALUES (?,?,?,?,?,?,?,?,?)",
                     (f["date"], f["home"], f["away"], json.dumps(r["home_out"]), json.dumps(r["away_out"]), r["home_key"], r["away_key"], r["note"], today))
        if r["found"]:
            residual.log_signal(conn, f["date"], f["home"], f["away"], "ai_diff", r["away_key"] - r["home_key"])
        saved += 1
    conn.commit()
    return saved, f"{saved} games' news read by the AI ({done} asked)", errs[:3]


BB_LEAGUES = ("NBA", "WNBA", "EuroLeague", "EuroCup", "NCAA")
BB_LIMIT = 8                 # basketball questions per refresh: the free plans are shared with football


def run_basketball(conn, post, today, key, days=1, limit=BB_LIMIT):
    """Read the injury news for today's and tomorrow's basketball games. Returns (games saved, status, errors)."""
    ensure(conn)
    if not norm(key):
        return 0, "needs a free key (Settings): Tavily or Serper with Groq or OpenRouter, or Gemini", []
    games = []
    for tbl in ("viti_bb", "bb_odds"):
        try:
            games += [tuple(r) for r in conn.execute(f"SELECT date, league, home, away FROM {tbl} WHERE date BETWEEN ? AND date(?, '+{days} day') ORDER BY date", (today, today)).fetchall()]
        except Exception:
            pass
    seen, done, errs, saved = set(), 0, [], 0
    for d, league, h, a in games:
        if (d, h, a) in seen or league not in BB_LEAGUES:
            continue
        seen.add((d, h, a))
        if conn.execute("SELECT 1 FROM ai_news WHERE day=? AND home=? AND away=? AND fetched=?", (d, h, a, today)).fetchone():
            continue
        if done >= limit:
            break
        done += 1
        try:
            r = ask({"sport": "basketball", "home": h, "away": a, "league": league, "day": d}, key, post)
        except Exception as e:
            errs.append(f"{h} v {a}: {e}")
            if len(errs) >= 3:
                break
            continue
        conn.execute("INSERT OR REPLACE INTO ai_news VALUES (?,?,?,?,?,?,?,?,?)",
                     (d, h, a, json.dumps(r["home_out"]), json.dumps(r["away_out"]), r["home_key"], r["away_key"], r["note"], today))
        saved += 1
    conn.commit()
    return saved, f"{saved} basketball games' news read by the AI ({done} asked)", errs[:3]


# A key rotation player out lowers his team's expected points by about this much (the other side gains a little). A sensible prior, NOT fitted:
# the forecast ledger keeps the app's line both with and without the news, so it can be tested once enough games have finished.
BB_PER_PLAYER = 1.8
BB_OPP_GAIN = 0.4
BB_MAX_COUNT = 3


def point_shifts(home_out, away_out):
    """(home points shift, away points shift) from how many key rotation players each side is missing."""
    ho, ao = min(max(home_out, 0), BB_MAX_COUNT), min(max(away_out, 0), BB_MAX_COUNT)
    return -BB_PER_PLAYER * ho + BB_OPP_GAIN * ao, -BB_PER_PLAYER * ao + BB_OPP_GAIN * ho


def for_game(conn, day, home, away):
    """The team news for a game: the AI read when it found something, else the injury list saved from API-Football (counted only for regular starters)."""
    try:
        r = conn.execute("SELECT * FROM ai_news WHERE day=? AND home=? AND away=?", (day, home, away)).fetchone()
    except Exception:
        r = None
    ai = ({"home_out": json.loads(r["home_out"] or "[]"), "away_out": json.loads(r["away_out"] or "[]"), "home_n": r["home_n"], "away_n": r["away_n"], "note": r["note"]}
          if r else None)
    if ai and (ai["home_n"] or ai["away_n"] or ai["home_out"] or ai["away_out"]):
        return ai
    try:
        from scoresense import apifootball
        saved = apifootball.news_for(conn, day, home, away)
    except Exception:
        saved = None
    return saved or ai


PER_PLAYER = 0.025      # a starter missing cuts his team's expected goals by about this much; the other side gains a fraction of it
OPP_GAIN = 0.01
MAX_COUNT = 4


def goal_factors(home_out, away_out):
    """(home scale, away scale) for expected goals from how many key players each side is missing. These sizes are a sensible prior, NOT fitted:
    the Model report grades the games these were used on, and a proven version of this correction replaces the prior as results come in."""
    ho, ao = min(max(home_out, 0), MAX_COUNT), min(max(away_out, 0), MAX_COUNT)
    return (1 - PER_PLAYER * ho) * (1 + OPP_GAIN * ao), (1 - PER_PLAYER * ao) * (1 + OPP_GAIN * ho)


# ---- Test on games that are already finished (a backtest of the news check) ----
BT_SCHEMA = """
CREATE TABLE IF NOT EXISTS ai_bt (
    day TEXT, home TEXT, away TEXT, home_n INTEGER, away_n INTEGER, note TEXT, found INTEGER, usable INTEGER, why TEXT, fetched TEXT,
    UNIQUE(day, home, away)
);
"""
BT_PROMPT = ("Football match: {home} (home) v {away} (away), {league}, played on {day}. Pretend it is the MORNING of {day}, before kick-off. "
             "Search for the team news that was published BEFORE {day}: who was out or doubtful (injury, suspension, illness) and how many of them were regular first-team starters. "
             "Do NOT use match reports, the score, the result or anything published on or after {day}; if all you can find is after the game, answer found=false. "
             "Reply with JSON only: "
             '{{"home_out": ["name (reason)"], "away_out": ["name (reason)"], "home_key": 0, "away_key": 0, "note": "one short sentence", "found": true}}')
# an answer that mentions a score or what happened in the game has seen the result: it cannot be used
LEAK = re.compile(r"\b\d{1,2}\s*[-–:]\s*\d{1,2}\b|\b(won|win|wins|lost|loss|beat|beaten|defeat|defeated|drew|draw|victory|thrash\w*|scored|scorer|goals?|full[- ]time|final score|result|hat[- ]trick)\b", re.I)
BT_MIN = 60      # games with a difference in missing key players before the test gives a verdict


def leaked(r):
    text = " ".join([r.get("note", "")] + list(r.get("home_out", [])) + list(r.get("away_out", [])))
    return bool(LEAK.search(text))


BT = {"running": False, "stop": False, "asked": 0, "usable": 0, "total": 0, "msg": ""}      # live state of the background news test (one at a time)


def backfill(conn, post, key, today, limit=8, days=75, sleep=None, progress=None, stop=None):
    """Ask the news question, pre-match wording, for finished games that have a bookmaker price and have not been asked yet. Returns (asked, usable, errors).
    limit=None asks every such game inside `days`, newest first, until the free limits run out. progress(asked, usable, total) is called after each answer; stop() ends it early."""
    conn.executescript(BT_SCHEMA)
    if not norm(key):
        return 0, 0, ["needs a free key (Settings): Tavily + Groq, or Gemini"]
    games = conn.execute("SELECT date, league, home, away FROM matches WHERE hg IS NOT NULL AND odds_h IS NOT NULL AND league NOT LIKE 'EX:%' "
                         "AND date >= date(?, ?) AND date < ? AND NOT EXISTS (SELECT 1 FROM ai_bt b WHERE b.day=matches.date AND b.home=matches.home AND b.away=matches.away) "
                         "ORDER BY date DESC LIMIT ?", (today, f"-{days} day", today, -1 if limit is None else limit)).fetchall()
    import time
    sleep = sleep or time.sleep
    asked = usable = 0
    errs = []
    for i, g in enumerate(games):
        if stop and stop():
            break
        if i:
            sleep(PACE)                                   # slow down so the free limit is not hit
        fx = {"home": g["home"], "away": g["away"], "league": g["league"], "day": g["date"]}
        try:
            try:
                r = ask_bt(fx, key, post)
            except RateLimited:
                sleep(WAIT_AFTER_LIMIT)                   # one patient retry
                r = ask_bt(fx, key, post)
        except RateLimited:
            errs.append("The free limit is used up for now on every provider you added a key for. Wait a few minutes (or until tomorrow) and press the button again: what was saved is kept.")
            break
        except Exception as e:
            errs.append(f"{g['home']} v {g['away']}: {e}")
            if len(errs) >= 3:
                break
            continue
        asked += 1
        bad = leaked(r)
        ok = int(r["found"] and not bad)
        why = "leaked the result" if bad else "nothing found before the game" if not r["found"] else ""
        usable += ok
        conn.execute("INSERT OR REPLACE INTO ai_bt VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (g["date"], g["home"], g["away"], r["home_key"], r["away_key"], r["note"], int(r["found"]), ok, why, today))
        conn.commit()                                     # every answer is kept at once, so a stop or a crash loses nothing
        if progress:
            progress(asked, usable, len(games))
    conn.commit()
    return asked, usable, errs[:3]


def ask_bt(fx, key, post):
    global PROMPT
    keep = PROMPT
    PROMPT = BT_PROMPT
    try:
        return ask(fx, key, post)
    finally:
        PROMPT = keep


def backtest(conn):
    """Where one side had fewer key players missing, did that side avoid defeat more often than the bookmaker's price said it would?"""
    import math
    from scoresense.backtest import shin
    conn.executescript(BT_SCHEMA)
    tot = conn.execute("SELECT COUNT(*), SUM(usable) FROM ai_bt").fetchone()
    rows = conn.execute("SELECT b.home_n, b.away_n, m.hg, m.ag, m.odds_h, m.odds_d, m.odds_a FROM ai_bt b JOIN matches m ON m.date=b.day AND m.home=b.home AND m.away=b.away "
                        "WHERE b.usable=1 AND m.hg IS NOT NULL AND m.odds_h IS NOT NULL AND b.home_n != b.away_n").fetchall()
    d = []
    for r in rows:
        ph, pd_, pa = shin(r["odds_h"], r["odds_d"], r["odds_a"])
        home_better = r["home_n"] < r["away_n"]       # fewer of his key players missing
        p_ok = (ph + pd_) if home_better else (pa + pd_)
        a_ok = (r["hg"] >= r["ag"]) if home_better else (r["ag"] >= r["hg"])
        d.append(float(a_ok) - p_ok)
    n = len(d)
    out = {"asked": tot[0] or 0, "usable": int(tot[1] or 0), "n": n}
    if n:
        m = sum(d) / n
        sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1)) if n > 1 else 0.0
        out.update({"edge": m, "ci": 1.96 * sd / math.sqrt(n)})
    return out
