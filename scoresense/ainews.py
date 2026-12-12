"""A free AI model's read of the news before a game. With the person's own free Gemini key (Google AI Studio) the model, allowed to search the web,
lists who is out or doubtful for each side and how many first-team players that is. The answer is saved, shown on the game as an unverified note,
and the difference (away minus home key players missing) is logged as the 'ai_diff' feature. It is graded forward: the correction only uses it after
MIN_FEAT games with the feature have finished AND the walk-forward test shows a real gain over the market (see residual.py). Nothing here changes a
chance until then."""
import json
import re

from scoresense import residual

SCHEMA = """
CREATE TABLE IF NOT EXISTS ai_news (
    day TEXT, home TEXT, away TEXT, home_out TEXT, away_out TEXT, home_n INTEGER, away_n INTEGER, note TEXT, fetched TEXT,
    UNIQUE(day, home, away)
);
"""
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODELS = ("gemini-3.8-flash", "gemini-flash-latest", "gemini-2.5-flash")
PROMPT = ("Football match: {home} (home) v {away} (away), {league}, on {day}. Search the web for the latest team news. "
          "List only players who are OUT or doubtful for this game (injury, suspension, illness) and how many of them are regular first-team starters. "
          "Do not guess; if you find nothing reliable say so. Reply with JSON only: "
          '{{"home_out": ["name (reason)"], "away_out": ["name (reason)"], "home_key": 0, "away_key": 0, "note": "one short sentence", "found": true}}')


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


def ask(fx, key, post):
    """One game through Gemini (with Google Search switched on). post(url, headers, body) -> reply text."""
    body = json.dumps({"contents": [{"parts": [{"text": PROMPT.format(**fx)}]}], "tools": [{"google_search": {}}],
                       "generationConfig": {"temperature": 0.0}}).encode()
    last = None
    for model in MODELS:
        try:
            reply = json.loads(post(URL.format(model=model), {"x-goog-api-key": key, "Content-Type": "application/json"}, body))
            parts = reply["candidates"][0]["content"]["parts"]
            return parse("".join(p.get("text", "") for p in parts))
        except (KeyError, IndexError, ValueError) as e:
            last = e
            if "404" in str(last) or "not found" in str(last).lower():
                continue
            break
        except Exception as e:      # network or quota
            last = e
            if "404" in str(e):
                continue
            raise
    raise ValueError(f"unreadable answer ({last})")


def run(conn, post, today, key, days=2, limit=14):
    """Read the news for the next few days' games that have not been read yet. Returns (games saved, status, errors)."""
    ensure(conn)
    if not key:
        return 0, "needs a free Gemini key (Settings)", []
    fixtures = conn.execute("SELECT date, league, home, away FROM fixtures WHERE date BETWEEN ? AND date(?, '+%d day') ORDER BY date, time" % days, (today, today)).fetchall()
    done, errs, saved = 0, [], 0
    for f in fixtures:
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


def for_game(conn, day, home, away):
    try:
        r = conn.execute("SELECT * FROM ai_news WHERE day=? AND home=? AND away=?", (day, home, away)).fetchone()
    except Exception:
        return None
    if not r:
        return None
    return {"home_out": json.loads(r["home_out"] or "[]"), "away_out": json.loads(r["away_out"] or "[]"), "home_n": r["home_n"], "away_n": r["away_n"], "note": r["note"]}


PER_PLAYER = 0.025      # a starter missing cuts his team's expected goals by about this much; the other side gains a fraction of it
OPP_GAIN = 0.01
MAX_COUNT = 4


def goal_factors(home_out, away_out):
    """(home scale, away scale) for expected goals from how many key players each side is missing. These sizes are a sensible prior, NOT fitted:
    the Model report grades the games these were used on, and a proven version of this correction replaces the prior as results come in."""
    ho, ao = min(max(home_out, 0), MAX_COUNT), min(max(away_out, 0), MAX_COUNT)
    return (1 - PER_PLAYER * ho) * (1 + OPP_GAIN * ao), (1 - PER_PLAYER * ao) * (1 + OPP_GAIN * ho)
