"""Model test: replay finished games and score every prediction model on the same games.
Each game is predicted using only what was known before it was played (walk forward), then scored against what happened."""
import json
import math
from html import escape

import numpy as np
import pandas as pd

from scoresense.sources import get_setting, set_setting

LAST_KEY = "modeltest_last"
STEP_DAYS = 14                      # how often the models are refitted while replaying (kept coarse so a phone can finish)
SIZES = (("500", 500), ("2000", 2000), ("all", 10 ** 9))
FOOTBALL = (
    ("market", "Market price"),
    ("app", "App model"),
    ("learned", "Learned blend"),
    ("learned_ai", "Learned blend + AI news"),
    ("own", "Own model + AI"),
    ("balanced", "Balanced"),
    ("elo", "Rating only (Elo)"),
    ("viti", "ViTiBet"),
    ("dyn", "Drifting strengths"),
    ("pi", "Pi-ratings"),
    ("adapt", "App model, adaptive shrinkage"),
    ("bivar", "App model, shared goals (bivariate)"),
    ("stack", "App + Elo stack"),
    ("combo", "App + Elo + Market combined"),
)
BASKET = (
    ("market", "Market price"),
    ("bball", "Basketball model"),
)
MODELS = {"football": FOOTBALL, "basketball": BASKET}


def default_keys(sport):
    return [k for k, _ in MODELS[sport]]


def _norm(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, None)
    return p / p.sum()


def score(rows, sport):
    """rows: list of (chance tuple, outcome index, market chance tuple or None). Returns the numbers for one model."""
    n = len(rows)
    if not n:
        return {"n": 0}
    lls, brs, hits, gaps = [], [], [], []
    for p, y, m in rows:
        p = _norm(p)
        lls.append(-math.log(max(p[y], 1e-9)))
        onehot = np.zeros(len(p))
        onehot[y] = 1.0
        brs.append(float(((p - onehot) ** 2).sum()))
        hits.append(int(p.argmax() == y))
        if m is not None:
            m = _norm(m)
            gaps.append(lls[-1] + math.log(max(m[y], 1e-9)))          # this model's log-loss minus the market's, same game
    out = {"n": n, "ll": float(np.mean(lls)), "brier": float(np.mean(brs)), "right": float(np.mean(hits))}
    if len(gaps) > 1:
        g = np.array(gaps)
        out.update({"gap": float(g.mean()), "ci": float(1.96 * g.std(ddof=1) / math.sqrt(len(g))), "gap_n": len(g)})
    return out


def verdict(res):
    by = {r["key"]: r for r in res if r.get("n")}
    mk = by.get("market")
    notes = []
    top_n = max((r["n"] for r in by.values()), default=0)
    comparable = [r for r in by.values() if r["n"] >= 0.8 * top_n]       # a row scored on far fewer games is not comparable with the rest
    best = min(comparable, key=lambda r: r["ll"]) if comparable else None
    if best:
        notes.append(f"Lowest log-loss: {best['label']} ({best['ll']:.4f}).")
    for r in by.values():
        if r["n"] < 0.8 * top_n:
            notes.append(f"{r['label']} was scored on only {r['n']:,} games against {top_n:,}, so its log-loss ({r['ll']:.4f}) cannot be compared with the others.")
    for r in res:
        if r["key"] == "market" or not r.get("n") or r.get("gap") is None:
            continue
        if abs(r["gap"]) <= r["ci"]:
            notes.append(f"{r['label']}: no clear difference from the market (gap {r['gap']:+.4f} ±{r['ci']:.4f}).")
        elif r["gap"] > 0:
            notes.append(f"{r['label']}: clearly WORSE than the market by {r['gap']:.4f}.")
        else:
            notes.append(f"{r['label']}: clearly BETTER than the market by {-r['gap']:.4f}.")
    if not mk:
        notes.append("No bookmaker prices were found for these games, so nothing could be compared with the market.")
    return notes


# ---------------------------------------------------------------- football
def _news_lookup(conn):
    """(date, home, away) -> (home_n, away_n) from the saved news (live checks and the backfill of finished games)."""
    out = {}
    for sql in ("SELECT day, home, away, home_n, away_n FROM ai_bt WHERE usable=1", "SELECT day, home, away, home_n, away_n FROM ai_news"):
        try:
            for r in conn.execute(sql):
                out[(r[0], r[1], r[2])] = (r[3] or 0, r[4] or 0)
        except Exception:
            pass
    try:
        from scoresense import apifootball
        for k, v in apifootball.news_table(conn).items():      # the injury lists saved from API-Football, replayed as of each game's own day
            out.setdefault(k, v)
    except Exception:
        pass
    return out


def football(conn, n, keys, progress=None):
    from scoresense import altmodels, divisions, elo as elomod, stack, feedback, ainews
    from scoresense.backtest import shin
    from scoresense.fixtures import ridge_for
    from scoresense.model import DixonColes, markets

    df = pd.read_sql_query("SELECT * FROM matches WHERE hg IS NOT NULL", conn, parse_dates=["date"])
    if df.empty:
        return {"error": "No finished football games are stored yet. Press Refresh data first."}
    test = df[df["odds_h"].notna() & df["odds_d"].notna() & df["odds_a"].notna()].sort_values("date").tail(n)
    if test.empty:
        return {"error": "No finished games with bookmaker prices are stored yet."}
    gw = stack.model_weight(conn)[0]
    proven = {}                                      # per-league own-model shares proven on EARLIER games of this test only (walk-forward, no peeking)
    wm = 1.0 - gw
    news = _news_lookup(conn) if ("learned_ai" in keys or "own" in keys) else {}
    elo_probs = {}
    if "elo" in keys or "stack" in keys or "combo" in keys:
        games, names = elomod.load_games(conn)
        _, log = elomod.replay(games)
        for g, (p, _) in zip(games, log):
            elo_probs[(g[0], g[1], g[2])] = p
        canon = names.canon
    viti = {}
    if "viti" in keys:
        try:
            for r in conn.execute("SELECT date, home, away, p1, px, p2 FROM viti WHERE p1 IS NOT NULL"):
                viti[(r[0], r[1], r[2])] = (r[3 - 0], r[4], r[5])
        except Exception:
            pass
    hl = feedback.half_life(conn)
    test = test.assign(day=test["date"].dt.strftime("%Y-%m-%d"))
    start = test["date"].min()
    end = test["date"].max()
    windows = []
    t = start
    while t <= end:
        windows.append((t, t + pd.Timedelta(days=STEP_DAYS)))
        t += pd.Timedelta(days=STEP_DAYS)
    rows = {k: [] for k in keys}
    combo_past = []                                   # (app, elo, market, outcome): the three-way mix is learned from these only
    stack_past = []                                   # (app, elo, outcome) of earlier games: the App + Elo mix is learned from these only
    alt_fail = {}
    skipped = 0
    lg_rows = {}
    for wi, (t0, t1) in enumerate(windows):
        if progress:
            progress(wi, len(windows))
        part = test[(test["date"] >= t0) & (test["date"] < t1)]
        for lg, g in part.groupby("league"):
            w_lg = stack.prove_league(lg_rows[lg])[0] if lg in lg_rows else 0.0
            proven[lg] = {"w": w_lg} if w_lg > 0 else None       # shares come only from games before this window
            hist = df[(df["league"] == lg) & (df["date"] < t0)]
            model = None
            if len(hist) >= 30:
                try:
                    model = DixonColes().fit(hist, as_of=t0, half_life_days=hl, ridge=ridge_for(len(hist)))
                except Exception:
                    model = None
            alts = {}
            if len(hist) >= 30:
                for key, build in (("dyn", lambda: altmodels.fit_dyn(hist)), ("pi", lambda: altmodels.fit_pi(hist)),
                                   ("adapt", lambda: altmodels.fit_adapt(hist, t0, hl, ridge_for(len(hist)))[0])):
                    if key in rows:
                        try:
                            alts[key] = build()
                        except Exception:
                            alt_fail[key] = alt_fail.get(key, 0) + 1
                if "bivar" in rows and model is not None:
                    try:
                        alts["bivar"] = altmodels.estimate_cov(model, hist)
                    except Exception:
                        alt_fail["bivar"] = alt_fail.get("bivar", 0) + 1
            mix_w = altmodels.best_stack_weight(stack_past) if "stack" in rows else 0.5
            combo_w = altmodels.best_combo(combo_past) if "combo" in rows else (0.0, 0.0)
            for r in g.itertuples():
                y = 0 if r.hg > r.ag else 1 if r.hg == r.ag else 2
                m = shin(r.odds_h, r.odds_d, r.odds_a)
                key3 = (r.day, r.home, r.away)
                if "market" in rows:
                    rows["market"].append((m, y, None))
                app = app_news = None
                if model is not None:
                    try:
                        mk = markets(model.score_grid(r.home, r.away))
                        app = (mk["h"], mk["d"], mk["a"])
                        app_news = app
                        nw = news.get(key3)
                        if nw:
                            fh, fa = ainews.goal_factors(nw[0], nw[1])
                            mk2 = markets(model.score_grid(r.home, r.away, scale_h=fh, scale_a=fa))
                            app_news = (mk2["h"], mk2["d"], mk2["a"])
                    except Exception:
                        app = app_news = None
                if app is None:
                    skipped += 1
                else:
                    if "app" in rows:
                        rows["app"].append((app, y, m))
                    if "own" in rows:
                        rows["own"].append((app_news, y, m))
                    lg_rows.setdefault(lg, []).append((app, m, y))
                    wm_g = 1.0 - stack.app_weight_for(lg, {k: v for k, v in proven.items() if v}, gw)
                    mixed = [(1 - wm_g) * a + wm_g * b for a, b in zip(app, m)]
                    if "learned" in rows:
                        rows["learned"].append((mixed, y, m))
                    if "learned_ai" in rows:
                        shifted = [max(0.001, x + (an - a)) for x, a, an in zip(mixed, app, app_news)]     # the full news effect, as the live mode applies it
                        rows["learned_ai"].append((shifted, y, m))
                    if "balanced" in rows:
                        rows["balanced"].append(([0.5 * a + 0.5 * b for a, b in zip(app, m)], y, m))
                pe = elo_probs.get((r.day, canon(r.home), canon(r.away))) if elo_probs else None
                if "elo" in rows and pe:
                    rows["elo"].append((pe, y, m))
                for key in ("dyn", "pi", "adapt"):
                    if key in alts:
                        try:
                            pr = (altmodels.dyn_chances(alts[key], r.home, r.away) if key == "dyn" else alts[key].chances(r.home, r.away) if key == "pi"
                                  else altmodels.chances(alts[key].score_grid(r.home, r.away)))
                            rows[key].append((pr, y, m))
                        except Exception:
                            alt_fail[key] = alt_fail.get(key, 0) + 1
                if "bivar" in alts and model is not None and app is not None:
                    try:
                        rows["bivar"].append((altmodels.bivar_chances(model, r.home, r.away, alts["bivar"]), y, m))
                    except Exception:
                        alt_fail["bivar"] = alt_fail.get("bivar", 0) + 1
                if "stack" in rows and app is not None and pe:
                    rows["stack"].append((altmodels.stack_mix(app, pe, mix_w), y, m))
                    stack_past.append((app, pe, y))
                if "combo" in rows and app is not None and pe:
                    rows["combo"].append((altmodels.combo_mix(app, pe, m, *combo_w), y, m))
                    combo_past.append((app, pe, m, y))
                if "viti" in rows:
                    v = viti.get(key3)
                    if v:
                        rows["viti"].append((v, y, m))
    label = dict(FOOTBALL)
    res = []
    for k in keys:
        s = score(rows[k], "football")
        s.update({"key": k, "label": label[k]})
        res.append(s)
    news_games = sum(1 for r in test.itertuples() if (r.day, r.home, r.away) in news)
    league_table, adopted = [], {}
    for lg, lr in lg_rows.items():
        w_, n_, gain, ci = stack.prove_league(lr)
        gap_all = [(-math.log(max(_norm(a)[y], 1e-9)) + math.log(max(_norm(m)[y], 1e-9))) for a, m, y in lr]
        mean_all = float(np.mean(gap_all))
        ci_all = float(1.96 * np.std(gap_all, ddof=1) / math.sqrt(len(gap_all))) if len(gap_all) > 1 else 0.0
        league_table.append({"league": lg, "n": n_, "gap": mean_all, "ci": ci_all, "w": w_})
        if w_ > 0:
            adopted[lg] = {"w": w_, "n": n_, "gain": gain, "ci": ci}
    league_table.sort(key=lambda r: -r["n"])
    if "app" in keys:
        stack.save_league_weights(conn, adopted)       # Learned blend gives the app model a share only in these leagues
    xd = None
    try:
        xd = divisions.evaluate(conn)
        if xd["n"] and "app" in keys:
            divisions.save_weight(conn, xd["weight"], {"n": xd.get("prove", {}).get("n"), "gain": xd.get("prove", {}).get("gain")})   # Learned blend uses it only if proven
    except Exception as e:      # the cup-tie check must never stop the main test
        xd = {"error": str(e)[:120]}
    n_proven = sum(1 for v in proven.values() if v)
    notes = [f"Learned blend gives the app model a share only in leagues where it had already beaten the market on EARLIER games of this test ({n_proven} league(s) by the end); everywhere else it uses {wm * 100:.0f}% market. "
             "At 0% own share it is the market row by construction, so a tie with the market is expected, not a finding. Live, it uses prices from before the close, which score about 0.0025 worse than closing prices.",
             "The App model row here is the plain fitted model. The live App model also uses the small form signals (thin leagues) and, when the AI news switch is on, saved team news.",
             "Models are refitted every 14 days while replaying, per league."]
    notes.append("Drifting strengths, Pi-ratings, adaptive shrinkage, shared goals and App + Elo stack are test-only rows: they are replayed the same way, with their small settings "
                 "(learning speed, shrinkage, mix) chosen only from games before each one. None of them changes the live app until it beats the market on earlier games.")
    if alt_fail:
        notes.append("Some alternative models could not be fitted on a few league windows: " + ", ".join(f"{k} {v}" for k, v in alt_fail.items()) + ".")
    if skipped:
        notes.append(f"{skipped} games could not be scored by the app model (the fit failed): they are left out of the app-model rows. Games with a team the model had not seen yet are scored with a rough starting estimate for that team.")
    if ("learned_ai" in keys or "own" in keys):
        notes.append(f"Saved team news exists for {news_games} of these games. Where there is none, the AI rows equal their plain versions."
                     if news_games else "No saved team news exists for these games yet, so the AI rows equal their plain versions. Use the AI news backfill in Settings to build it.")
    return {"sport": "football", "games": len(test), "from": start.strftime("%Y-%m-%d"), "to": end.strftime("%Y-%m-%d"), "rows": res, "notes": notes, "leagues": league_table[:25], "adopted": adopted, "xdiv": xd}


# -------------------------------------------------------------- basketball
def basketball(conn, n, keys, progress=None):
    from scoresense.backtest import shin
    from scoresense import bball
    g = pd.read_sql_query("SELECT date, league, home, away, hp, ap FROM bb_games", conn, parse_dates=["date"])
    if g.empty:
        return {"error": "No finished basketball games are stored yet. Press Refresh data in Basketball first."}
    odds = {}
    try:
        for r in conn.execute("SELECT date, home, away, odds_h, odds_a FROM bb_odds WHERE odds_h IS NOT NULL AND odds_a IS NOT NULL"):
            odds[(r[0], r[1], r[2])] = (r[3], r[4])
    except Exception:
        pass
    g = bball.add_rest(g)
    g = g.sort_values("date").reset_index(drop=True)
    test = g.tail(n)
    start, end = test["date"].min(), test["date"].max()
    rows = {k: [] for k in keys}
    t = start
    wins = []
    while t <= end:
        wins.append(t)
        t += pd.Timedelta(days=STEP_DAYS)
    for wi, t0 in enumerate(wins):
        if progress:
            progress(wi, len(wins))
        part = test[(test["date"] >= t0) & (test["date"] < t0 + pd.Timedelta(days=STEP_DAYS))]
        for fam, gg in part.groupby("league"):
            hist = g[(g["league"] == fam) & (g["date"] < t0)]
            if len(hist) < 60:
                continue
            hl, rd = bball.FAMILY_PARAMS.get(fam, (150.0, 8.0))
            model = bball.BasketModel(hl, rd, p_scale=bball.FAMILY_SCALE.get(fam, 1.0)).fit(g[g["league"] == fam], as_of=t0)
            for r in gg.itertuples():
                if r.hp == r.ap:
                    continue
                y = 0 if r.hp > r.ap else 1                     # 0 = home win, 1 = away win
                o = odds.get((r.date.strftime("%Y-%m-%d"), r.home, r.away))
                m = None
                if o:
                    qh, qa = 1 / o[0], 1 / o[1]
                    m = (qh / (qh + qa), qa / (qh + qa))
                try:
                    p = model.predict(r.home, r.away, None if pd.isna(r.rest_h) else r.rest_h, None if pd.isna(r.rest_a) else r.rest_a)["p_home"]
                except Exception:
                    continue
                p = min(max(p, 1e-6), 1 - 1e-6)
                if "bball" in rows:
                    rows["bball"].append(((p, 1 - p), y, m))
                if "market" in rows and m:
                    rows["market"].append((m, y, None))
    label = dict(BASKET)
    res = []
    for k in keys:
        s = score(rows[k], "basketball")
        s.update({"key": k, "label": label[k]})
        res.append(s)
    note = ["Basketball chances are home win / away win. The market row only covers games that have saved bookmaker odds, so it may have fewer games.",
            "Basketball AI news is not in this test: team news is only saved for upcoming games, so there is no past record to replay."]
    return {"sport": "basketball", "games": len(test), "from": start.strftime("%Y-%m-%d"), "to": end.strftime("%Y-%m-%d"), "rows": res, "notes": note}


def run(conn, sport, size, keys, progress=None):
    n = dict(SIZES).get(size, 2000)
    keys = [k for k in keys if k in dict(MODELS[sport])] or default_keys(sport)
    out = football(conn, n, keys, progress) if sport == "football" else basketball(conn, n, keys, progress)
    if "rows" in out:
        out["verdict"] = verdict(out["rows"])
        out["size"] = size
    return out


def save(conn, result):
    set_setting(conn, LAST_KEY, json.dumps(result))
    conn.commit()


def last(conn):
    try:
        return json.loads(get_setting(conn, LAST_KEY, "") or "null")
    except Exception:
        return None


# -------------------------------------------------------------------- page
def _xdiv_card(xd):
    """The cross-division check: cup games between clubs of different leagues, with and without the learned division strengths."""
    if not xd or xd.get("error") or not xd.get("n"):
        return ("<div class='card'><h3>Cross-division games</h3><p class='mut'>No cup games between clubs of different leagues with league records yet. They build up as cup results are collected.</p></div>"
                "<div style='height:14px'></div>") if xd is not None and not xd.get("error") else ""
    trs = "".join(f"<tr><td>{escape(r['label'])}</td><td align=right>{r['n']:,}</td><td align=right><b>{r['ll']:.4f}</b></td><td align=right>{r['right'] * 100:.1f}%</td></tr>" for r in xd["rows"])
    w = xd.get("weight") or 0.0
    gap = xd.get("gap")
    verdict = (f"Learned blend takes {w * 100:.0f}% of its cross-division chances from the division model (proven on earlier games)." if w > 0
               else "Not proven against the market yet, so Learned blend keeps the market for these games until it is.")
    offs = "".join(f"<tr><td>{escape(o['league'])}</td><td align=right>{o['start']:+d}</td><td align=right><b>{o['learned']:+d}</b></td></tr>" for o in xd.get("offsets", [])[:14])
    return ("<div class='card'><h3>Cross-division games</h3><p class='mut'>Cup ties between clubs of different leagues, replayed oldest to newest. "
            "Each club is rated only on its own league's games, and each league's strength is learned from how its clubs did in these ties (a lower-division win lifts its league).</p>"
            "<table style='width:100%;border-collapse:collapse;font-size:13px'><tr class='mut'><td>Model</td><td align=right>Games</td><td align=right>Log-loss</td><td align=right>Right</td></tr>" + trs + "</table>"
            + (f"<p class='mut' style='font-size:12px'>Division model vs market on the same games: {gap:+.4f} ±{xd.get('ci', 0):.4f} (plus = worse).</p>" if gap is not None else "")
            + f"<p>{escape(verdict)}</p>"
            + ("<p class='mut' style='font-size:12px'>League strength (rating points, 0 = top flight of the start): starting guess then learned.</p>"
               "<table style='width:100%;border-collapse:collapse;font-size:13px'><tr class='mut'><td>League</td><td align=right>Start</td><td align=right>Learned</td></tr>" + offs + "</table>" if offs else "")
            + "</div><div style='height:14px'></div>")



def render(conn, state):
    """state: {"running": bool, "progress": (done, total) or None, "error": str or None}"""
    sport = (state.get("sport") or "football")
    size = state.get("size") or "2000"
    keys = state.get("keys") or default_keys(sport)
    running = state.get("running")

    def chip(url_sport, label, on):
        st = "display:inline-block;padding:7px 14px;border-radius:9px;margin-right:6px;text-decoration:none;" + ("background:var(--acc);color:var(--on);font-weight:700" if on else "background:var(--chip);color:inherit")
        return f"<a style='{st}' href='/modeltest?sport={url_sport}'>{label}</a>"

    sizes = "".join(f"<label style='margin-right:12px'><input type='radio' name='size' value='{v}'{' checked' if v == size else ''}> {'Last ' + v if v != 'all' else 'All'}</label>" for v, _ in SIZES)
    boxes = "".join(f"<label style='display:block;margin:6px 0'><input type='checkbox' name='m' value='{k}'{' checked' if k in keys else ''}> {escape(t)}</label>" for k, t in MODELS[sport])
    form = ("<div class='card'><h3>🧪 Model test</h3><p class='mut'>Replays finished games in this app's data. Each model only sees what was known before each game, then is scored on what happened. "
            "Lower log-loss is better.</p>"
            f"<div style='margin:8px 0'>{chip('football', '⚽ Football', sport == 'football')} {chip('basketball', '🏀 Basketball', sport == 'basketball')}</div>"
            f"<form method='post' action='/modeltest/run'><input type='hidden' name='sport' value='{sport}'>"
            f"<p><b>Games to replay</b><br>{sizes}</p><p><b>Models</b>{boxes}</p>"
            f"<button class='go'{' disabled' if running else ''}>{'Running…' if running else '▶ Run test'}</button>"
            "<p class='mut' style='font-size:12px'>Runs in the background. A few minutes on a phone for 2,000 games; this page updates by itself.</p></form></div><div style='height:14px'></div>")
    body = form
    if running:
        d, t = state.get("progress") or (0, 0)
        pct = int(100 * d / t) if t else 0
        body += (f"<div class='card'><b>Running…</b> {pct}% (step {d} of {t})<div style='background:#22302a;border-radius:6px;height:10px;margin-top:8px'>"
                 f"<div style='background:#1f8a4c;height:10px;border-radius:6px;width:{pct}%'></div></div></div><meta http-equiv='refresh' content='4'>")
    if state.get("error"):
        body += f"<div class='card'><b>The test stopped.</b> {escape(str(state['error']))}</div>"
    res = last(conn)
    if res and "error" in res:
        body += f"<div class='card'><b>Last test:</b> {escape(res['error'])}</div>"
    elif res and res.get("rows"):
        trs = ""
        for r in res["rows"]:
            if not r.get("n"):
                trs += f"<tr><td>{escape(r['label'])}</td><td colspan=4 class='mut'>no games</td></tr>"
                continue
            gap = "–" if r["key"] == "market" or r.get("gap") is None else f"{r['gap']:+.4f}<br><span class='mut' style='font-size:11px'>±{r['ci']:.4f}</span>"
            trs += (f"<tr><td>{escape(r['label'])}</td><td align=right>{r['n']:,}</td><td align=right><b>{r['ll']:.4f}</b></td>"
                    f"<td align=right>{r['right'] * 100:.1f}%</td><td align=right>{gap}</td></tr>")
        lg_html = ""
        if res.get("leagues"):
            lrows = "".join(f"<tr><td>{escape(r['league'])}</td><td align=right>{r['n']:,}</td><td align=right>{r['gap']:+.4f}<br><span class='mut' style='font-size:11px'>±{r['ci']:.4f}</span></td>"
                            f"<td align=right>{'<b>' + format(r['w'] * 100, '.0f') + '% app</b>' if r['w'] > 0 else 'market'}</td></tr>" for r in res["leagues"])
            adopted = res.get("adopted") or {}
            lg_html = ("<div class='card'><h3>Where the App model can beat the market</h3><p class='mut'>Per league: the app model's log-loss minus the market's (plus = worse). "
                       "Learned blend gives the app model a share of a league's win/draw/loss chances only when a share picked on the older 60% of that league's games also beats the market on the newest 40% (at least 200 games, 95% bar). "
                       + (f"Proven in {len(adopted)} league(s) this run: {escape(', '.join(adopted))}." if adopted else "Proven in no league this run, so Learned blend stays with the market everywhere.")
                       + "</p><table style='width:100%;border-collapse:collapse;font-size:13px'><tr class='mut'><td>League</td><td align=right>Games</td><td align=right>App vs market</td><td align=right>Learned blend uses</td></tr>"
                       + lrows + "</table></div><div style='height:14px'></div>")
        xd_html = _xdiv_card(res.get("xdiv")) if res["sport"] == "football" else ""
        coin = "1.0986" if res["sport"] == "football" else "0.6931"
        body += (f"<div class='card'><h3>Results · {res['games']:,} {res['sport']} games, {escape(res['from'])} to {escape(res['to'])}</h3>"
                 "<table style='width:100%;border-collapse:collapse;font-size:13px'><tr class='mut'><td>Model</td><td align=right>Games</td><td align=right>Log-loss</td><td align=right>Right</td><td align=right>vs Market</td></tr>"
                 + trs + f"</table><p class='mut' style='font-size:12px'>Random guessing scores {coin}. “vs Market” is the log-loss gap on the same games (plus means worse than the market); a gap smaller than its ± is no real difference.</p>"
                 + "".join(f"<p>{escape(v)}</p>" for v in res.get("verdict", []))
                 + "".join(f"<p class='mut' style='font-size:12px'>{escape(x)}</p>" for x in res.get("notes", [])) + "</div><div style='height:14px'></div>" + lg_html + xd_html)
    return body
