"""PropLine (free key, 1,000 requests a day): a second opinion on the odds. Its replies look like The Odds API's.
For each upcoming game the app keeps the bookmakers' average line as its own source ("propline"), Pinnacle's line separately when the key returns it
("pinnacle"), and the over/under 2.5 prices when no other source gave one. Games PropLine lists that the app does not have yet are added as fixtures (with PropLine's own average prices), unless the same game is already listed under another spelling."""
import json
from datetime import datetime

from scoresense.backtest import shin
from scoresense.sources import get_setting, set_setting

BASE = "https://api.prop-line.com/v1"
REPAIRED = "pl_american_v1"
DAY_CAP = 900          # stay under the free 1,000 a day
MAX_COMPETITIONS = 45  # per refresh (one request each)
FALLBACK = ("soccer_epl", "soccer_la_liga", "soccer_serie_a", "soccer_bundesliga", "soccer_ligue_1", "soccer_eredivisie",
            "soccer_uefa_champs_league", "soccer_uefa_europa_league", "soccer_mls")
MARKET_SETS = ("h2h,totals,both_teams_to_score", "h2h,totals", "h2h")      # richest first; the free key may refuse some


def redact(err, key):
    return str(err).replace(key, "…") if key else str(err)


def _local(commence):
    return datetime.fromisoformat(commence.replace("Z", "+00:00")).astimezone()


# PropLine competition key (the part after "soccer_") -> our league code, where the app has past results to model from
LEAGUE_OF = {"epl": "E0", "england_championship": "E1", "efl_championship": "E1", "championship": "E1", "league_one": "E2", "league_two": "E3",
             "la_liga": "SP1", "spain_la_liga": "SP1", "laliga": "SP1", "la_liga_2": "SP2", "spain_segunda_division": "SP2",
             "bundesliga": "D1", "germany_bundesliga": "D1", "bundesliga_2": "D2", "germany_bundesliga2": "D2",
             "serie_a": "I1", "italy_serie_a": "I1", "serie_b": "I2", "italy_serie_b": "I2",
             "ligue_1": "F1", "france_ligue_one": "F1", "france_ligue_1": "F1", "ligue_2": "F2", "france_ligue_two": "F2",
             "eredivisie": "N1", "netherlands_eredivisie": "N1", "belgium_first_div": "B1", "belgium_pro_league": "B1",
             "portugal_primeira_liga": "P1", "primeira_liga": "P1", "turkey_super_league": "T1", "greece_super_league": "G1",
             "scotland_premiership": "SC0", "spl": "SC0"}


def league_for(sport):
    """Our league code for a PropLine competition key, or 'OA:<name>' (no past results to model from: odds only)."""
    name = (sport or "").replace("soccer_", "", 1)
    if name in LEAGUE_OF:
        return LEAGUE_OF[name]
    if name == "uefa_champs_league":
        return "OA:UEFA Champions League"
    if name == "uefa_europa_league":
        return "OA:UEFA Europa League"
    return "OA:" + (name.replace("_", " ").title() or "Football")


def decimal_prices(raw):
    """One market's prices as decimal odds. PropLine answers in American odds (+275, -150), where every number is 100 or more either side of zero; read as
    decimal, +275 / +210 / +100 made favourites look 4 to 7 points likelier than they were and dropped every game with a favourite under 2.00 (a minus price).
    A list that has any smaller number is decimal already (a 101.0 outsider beside a 1.04 favourite)."""
    vals = [float(x) for x in raw]
    if vals and all(abs(v) >= 100 for v in vals):
        return [1 + v / 100 if v > 0 else 1 + 100 / -v for v in vals]
    return vals


def repair(conn):
    """Once: clears what the misread American prices left behind. The wrong lines cannot be turned back exactly (they were averaged), so they go; the next Refresh
    reads the games again. Games PropLine added get their price converted. Returns True when it ran."""
    if get_setting(conn, REPAIRED):
        return False
    for t in ("ext_lines", "line_hist", "price_log"):
        try:
            if t == "price_log":           # chances logged for a leg or a flag while the wrong line was leading
                conn.execute("DELETE FROM price_log WHERE EXISTS (SELECT 1 FROM ext_lines e WHERE e.source='pinnacle' AND e.date=price_log.date AND e.home=price_log.home AND e.away=price_log.away)")
        except Exception:
            pass                           # the table is made on first use
    for t in ("ext_lines", "line_hist"):
        try:
            conn.execute(f"DELETE FROM {t} WHERE source IN ('propline', 'pinnacle')")
        except Exception:
            pass
    for f in conn.execute("SELECT rowid, odds_h, odds_d, odds_a FROM fixtures WHERE odds_h>=100 AND odds_d>=100 AND odds_a>=100").fetchall():
        conn.execute("UPDATE fixtures SET odds_h=?, odds_d=?, odds_a=? WHERE rowid=?", (*[round(x, 3) for x in decimal_prices(f[1:4])], f[0]))
    for f in conn.execute("SELECT rowid, over_odds, under_odds FROM fixture_ou WHERE over_odds>=100 OR under_odds>=100").fetchall():
        conn.execute("DELETE FROM fixture_ou WHERE rowid=?", (f[0],))
    try:
        conn.execute("DELETE FROM odds_snapshots WHERE sport='football' AND odds>=100")
    except Exception:
        pass
    set_setting(conn, REPAIRED, "1")
    return True


def parse_events(text, sport=None):
    """Games that have not started: average no-margin 1X2 chances over every bookmaker, Pinnacle's own line, the 2.5 goals prices, which markets and books appeared."""
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("events") or data.get("data")
        if data is None:
            raise ValueError("unexpected reply")
    now, out = datetime.now().astimezone(), []
    for e in data:
        when = _local(e["commence_time"])
        if when <= now:
            continue
        home, away = e["home_team"], e["away_team"]
        lines, pin, over, under, books, markets, prices, best = [], None, [], [], [], set(), [], {}
        for b in e.get("bookmakers", []):
            books.append(b.get("title") or b.get("key") or "")
            for m in b.get("markets", []):
                markets.add(m.get("key"))
                if m.get("key") == "h2h":
                    px = {}
                    outs = [o for o in m.get("outcomes", []) if o.get("price") is not None]
                    for o, price in zip(outs, decimal_prices(o["price"] for o in outs)):
                        k = "h" if o["name"] == home else "a" if o["name"] == away else "d" if o["name"] == "Draw" else None
                        if k and price > 1:
                            px[k] = price
                    if len(px) == 3:
                        ch = shin(px["h"], px["d"], px["a"])
                        lines.append(ch)
                        prices.append((px["h"], px["d"], px["a"]))
                        for k, v in px.items():
                            if v > best.get(k, (0, ""))[0]:
                                best[k] = (v, b.get("title") or b.get("key") or "")
                        if (b.get("key") or "").lower() == "pinnacle":
                            pin = ch
                elif m.get("key") == "totals":
                    o_, u_ = None, None
                    outs = [o for o in m.get("outcomes", []) if o.get("price") is not None]
                    for o, price in zip(outs, decimal_prices(o["price"] for o in outs)):
                        if o.get("point") is not None and abs(float(o["point"]) - 2.5) < 1e-9 and price > 1:
                            if o["name"] == "Over":
                                o_ = price
                            elif o["name"] == "Under":
                                u_ = price
                    if o_ and u_:
                        over.append(o_); under.append(u_)
        avg = tuple(sum(l[k] for l in lines) / len(lines) for k in range(3)) if lines else None
        odds = tuple(round(sum(p[k] for p in prices) / len(prices), 3) for k in range(3)) if prices else None
        out.append(dict(date=when.date().isoformat(), time=when.strftime("%H:%M"), home=home, away=away, all=avg, pin=pin, odds=odds, best=best if len(prices) >= 3 else None, sport=sport, books=sorted(set(books)),
                        ou=(round(sum(over) / len(over), 3), round(sum(under) / len(under), 3)) if over and under else None, markets=sorted(m for m in markets if m)))
    return out


def save_best(conn, day, home, away, best):
    """The highest price on each side across PropLine's bookmakers, for the single pick. The Odds API's own best price stays when it is higher."""
    if not best:
        return
    fresh = conn.execute("SELECT 1 FROM fixture_best_seen WHERE date=? AND home=? AND away=? AND seen=?", (day, home, away, datetime.now().date().isoformat())).fetchone()
    old = fresh and conn.execute("SELECT best_h, best_d, best_a, best_bk FROM fixture_best WHERE date=? AND home=? AND away=?", (day, home, away)).fetchone()
    names = (old[3] or "").split("|") if old else []
    out, bks = [], []
    for i, k in enumerate("hda"):
        p, bk = best.get(k) or (None, "")
        if old and old[i] and old[i] >= (p or 0):
            p, bk = old[i], names[i] if i < len(names) else ""
        out.append(p)
        bks.append((bk or "").replace("|", "/"))
    conn.execute("INSERT OR REPLACE INTO fixture_best VALUES (?,?,?,?,?,?,?)", (day, home, away, *out, "|".join(bks)))
    conn.execute("INSERT OR REPLACE INTO fixture_best_seen VALUES (?,?,?,?)", (day, home, away, datetime.now().date().isoformat()))


def soccer_keys(text):
    """Soccer competition keys from the sports list, or None when the reply is not a list of them."""
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("sports") or data.get("data")
    if not isinstance(data, list):
        return None
    keys = [s["key"] for s in data if isinstance(s, dict) and str(s.get("key", "")).startswith("soccer_")]
    return keys or None


def _get(fetch, url, key):
    return fetch(url, headers={"X-API-Key": key, "User-Agent": "ProofPick"})


def run(conn, fetch, today, url=BASE):
    """Download upcoming odds for each soccer competition. Returns (rows, status, errors); the caller matches the rows to the saved games."""
    key = (get_setting(conn, "propline_key") or "").strip()
    if not key:
        return [], "no API key saved yet (Settings, PropLine key)", []
    base = url.rstrip("/")
    ck = f"pl_calls_{today}"
    used = int(get_setting(conn, ck, "0") or 0)
    rows, errs, calls, level = [], [], 0, 0

    def spend():
        nonlocal used, calls
        used, calls = used + 1, calls + 1
        set_setting(conn, ck, str(used))

    keys = None
    if used < DAY_CAP:
        spend()
        try:
            keys = soccer_keys(_get(fetch, f"{base}/sports", key))
        except Exception as err:
            msg = redact(err, key)
            if "401" in msg or "403" in msg or "nauthorized" in msg:
                return [], "the key was refused: check it in Settings", [msg]
    for sport in (keys or FALLBACK)[:MAX_COMPETITIONS]:
        if used >= DAY_CAP:
            errs.append("stopped: daily request limit reached")
            break
        while level < len(MARKET_SETS):
            spend()
            try:
                got = parse_events(_get(fetch, f"{base}/sports/{sport}/odds?markets={MARKET_SETS[level]}", key), sport)
                rows += got
                break
            except Exception as err:
                msg = redact(err, key)
                if "401" in msg or "nauthorized" in msg:
                    return rows, f"{len(rows)} games read; the key was refused", errs + [msg]
                if "429" in msg:
                    errs.append(f"{sport}: too many requests, try again later")
                    break
                if level + 1 < len(MARKET_SETS) and ("400" in msg or "402" in msg or "403" in msg or "422" in msg):
                    level += 1       # this key may not get the richer markets: fall back to fewer and stay there
                    continue
                errs.append(f"{sport}: {msg}")
                break
    withpin = sum(1 for r in rows if r["pin"])
    return rows, (f"{len(rows)} upcoming games, {sum(1 for r in rows if r['all'])} with a 1X2 line, {withpin} with Pinnacle · "
                  f"markets asked: {MARKET_SETS[min(level, len(MARKET_SETS) - 1)]} · {calls} requests now, {used} of 1,000 today (counted by this app)"), errs


def probe(conn, fetch, url=BASE):
    """What does this key return? Costs two requests. Saves nothing."""
    key = (get_setting(conn, "propline_key") or "").strip()
    if not key:
        return "failed: no API key saved yet"
    base = url.rstrip("/")
    try:
        keys = soccer_keys(_get(fetch, f"{base}/sports", key))
    except Exception as err:
        return "failed: " + redact(err, key)
    sport = "soccer_epl" if not keys or "soccer_epl" in keys else keys[0]
    got, used_markets = None, ""
    for ms in MARKET_SETS:
        try:
            got, used_markets = parse_events(_get(fetch, f"{base}/sports/{sport}/odds?markets={ms}", key)), ms
            break
        except Exception as err:
            last = redact(err, key)
    if got is None:
        return f"key accepted, but the {sport} odds call failed: {last}"
    books = sorted({b for g in got for b in g["books"]})
    mk = sorted({m for g in got for m in g["markets"]})
    pin = any(g["pin"] for g in got)
    n_comp = f"{len(keys)} soccer competitions listed" if keys else "competition list not available (using the built-in list)"
    if not got:
        return f"OK: key works, {n_comp}; no upcoming {sport} games right now"
    return (f"OK: key works, {n_comp}. {sport}: {len(got)} upcoming games, {len(books)} bookmakers ({', '.join(books[:8])}{'…' if len(books) > 8 else ''}); "
            f"markets returned: {', '.join(mk)}; Pinnacle: {'yes' if pin else 'not on this key'}")
