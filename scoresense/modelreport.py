"""The Model report page: the App model against the Market, your slips against what the app expected, and the goals markets. Data plus small SVG charts."""
import re
import math
from scoresense.feedback import _ll
from html import escape

from scoresense import feedback, learn, gradelog, shufflelog, pricelog, buzz

COIN = math.log(3)      # log-loss of saying 1/3 for everything


def versus(conn):
    """Games with both a saved APP line and a saved bookmaker line: scores, reliability bins and a league table for each."""
    items = [t for t in feedback.graded_predictions(conn) if t["m_h"] is not None]
    out = {"n": len(items), "app_ll": None, "mkt_ll": None, "bins": [], "leagues": []}
    if not items:
        return out
    A = lambda t: (t["p_h"], t["p_d"], t["p_a"])
    M = lambda t: (t["m_h"], t["m_d"], t["m_a"])
    mean = lambda xs: sum(xs) / len(xs)
    out["app_ll"] = mean([_ll(A(t), t["res"]) for t in items])
    out["mkt_ll"] = mean([_ll(M(t), t["res"]) for t in items])
    out["app_hit"] = mean([max(range(3), key=lambda k: A(t)[k]) == t["res"] for t in items])
    out["mkt_hit"] = mean([max(range(3), key=lambda k: M(t)[k]) == t["res"] for t in items])
    nb = 8
    for key, f in (("app", A), ("mkt", M)):
        acc = [[0, 0.0, 0] for _ in range(nb)]
        for t in items:
            for k, p in enumerate(f(t)):
                b = min(int(p * nb), nb - 1)
                acc[b][0] += 1; acc[b][1] += p; acc[b][2] += t["res"] == k
        out[key + "_bins"] = [(s / n, h / n, n) for n, s, h in acc if n >= 5]
    by = {}
    for t in items:
        by.setdefault(t["league"], []).append(t)
    for lg, ts in by.items():
        a, m = mean([_ll(A(t), t["res"]) for t in ts]), mean([_ll(M(t), t["res"]) for t in ts])
        out["leagues"].append({"league": lg, "n": len(ts), "app": a, "mkt": m, "best": "Market" if m < a - 0.003 else "App model" if a < m - 0.003 else "Tie"})
    out["leagues"].sort(key=lambda r: -r["n"])
    return out


def _day_time(kick):
    """'12/12 20:45' -> ('12/12', '20:45'); '12/12' -> ('12/12', ''); anything else -> ('', '')."""
    k = (kick or "").strip()
    iso = re.match(r"^\d{4}-(\d{2})-(\d{2})(?:[ T](\d{1,2}):(\d{2}))?", k)
    m = re.match(r"^(\d{1,2})/(\d{1,2})(?:\s+(\d{1,2}):(\d{2}))?$", k)
    if iso:
        m = re.match(r"^(\d{2})/(\d{2})(?:\s+(\d{1,2}):(\d{2}))?$", f"{iso.group(2)}/{iso.group(1)}" + (f" {iso.group(3)}:{iso.group(4)}" if iso.group(3) else ""))
    if not m:
        return "", ""
    return f"{int(m.group(1)):02d}/{int(m.group(2)):02d}", (f"{int(m.group(3)):02d}:{m.group(4)}" if m.group(3) else "")


def _legs_by_day(legs, pc):
    """Legs grouped by kick-off day (newest first, only the newest open) and, inside a day, by kick-off time, one compact row per leg."""
    days = {}
    for l in legs:
        d, t = _day_time(l.get("kick"))
        days.setdefault(d, {}).setdefault(t, []).append(l)
    order = sorted(days, key=lambda d: (int(d[3:5]), int(d[:2])) if d else (0, 0), reverse=True)
    html = ""
    for n, d in enumerate(order):
        allx = [l for ts in days[d].values() for l in ts]
        won, lost = sum(l["res"] == "Won" for l in allx), sum(l["res"] == "Lost" for l in allx)
        head = f"{escape(d) if d else 'No date'} · {len(allx)} leg{'s' if len(allx) != 1 else ''} · {won} won" + (f" · {lost} lost" if lost else "")
        body = ""
        for t in sorted(days[d], key=lambda x: (x == "", x)):
            for k, l in enumerate(days[d][t]):
                cls = "g" if l["res"] == "Won" else "o" if l["res"] == "Lost" else "mut"
                mark = "✓ Won" if l["res"] == "Won" else "✗ Lost" if l["res"] == "Lost" else escape(l["res"])
                body += (f"<tr><td class='mut' style='text-align:left;width:46px'>{t if k == 0 and t else ('' if k else '?')}</td>"
                         f"<td style='text-align:left'>{escape(l['leg'])}</td><td>{pc(l['p'])}</td><td class='{cls}'>{mark}</td></tr>")
        html += (f"<details{' open' if n == 0 else ''} style='margin:6px 0'><summary><b>{head}</b></summary>"
                 f"<table class='pt'><tr><th style='text-align:left'>Time</th><th style='text-align:left'>Leg</th><th>App</th><th></th></tr>{body}</table></details>")
    return html


def slips(conn):
    """Settled legs against what the app expected (its saved chance, else the leg's own odds less margin), per kind, plus the newest slip."""
    kinds = [r for r in learn.report(conn, odds_fallback=True) if r["n"]]      # display only: how the picks did against the app's saved chance or the odds
    tot_n = sum(r["n"] for r in kinds)
    won = sum(r["rate"] * r["n"] for r in kinds)
    exp = sum(r["model"] * r["n"] for r in kinds)
    last = conn.execute("SELECT ticket FROM my_picks WHERE result IN ('Won','Lost') ORDER BY rowid DESC LIMIT 1").fetchone()
    legs = []
    if last:
        for r in conn.execute("SELECT home, away, market, pick, odds, result, model_p, kick FROM my_picks WHERE ticket=? ORDER BY rowid", (last["ticket"],)):
            ref = r["model_p"] if r["model_p"] is not None else (min(.99, 1 / r["odds"] / 1.05) if r["odds"] and r["odds"] > 1 else None)
            legs.append({"leg": f"{r['home']} v {r['away']}: {r['pick']}", "p": ref, "res": r["result"], "kick": r["kick"] or ""})
    return {"n": tot_n, "won": won / tot_n if tot_n else None, "exp": exp / tot_n if tot_n else None, "kinds": kinds, "legs": legs}


def goals(conn):
    rows = conn.execute("SELECT g.over25, g.btts, x.hg, x.ag FROM pred_goals g JOIN matches x ON x.home=g.home AND x.away=g.away "
                        "AND x.date BETWEEN date(g.date,'-1 day') AND date(g.date,'+1 day') WHERE x.hg IS NOT NULL").fetchall()
    if not rows:
        return None
    n = len(rows)
    return {"n": n, "o25": (sum(r[0] for r in rows) / n, sum(r[2] + r[3] >= 3 for r in rows) / n),
            "btts": (sum(r[1] for r in rows) / n, sum(r[2] > 0 and r[3] > 0 for r in rows) / n)}


def _bar_chart(items, width=340):
    """items: (label, value, colour). Bars scaled from 0 to the largest value."""
    top = max(v for _, v, _ in items) or 1
    out = f"<svg width='100%' viewBox='0 0 {width} {len(items) * 32 + 4}'>"
    for i, (lab, v, col) in enumerate(items):
        y = i * 32 + 4
        w = max(2, (width - 130) * v / top)
        out += (f"<text x='0' y='{y + 14}' fill='#a8a8a8' font-size='12'>{escape(lab)}</text><rect x='78' y='{y}' width='{w:.0f}' height='18' rx='4' fill='{col}'/>"
                f"<text x='{82 + w:.0f}' y='{y + 14}' fill='#eee' font-size='12'>{v:.3f}</text>")
    return out + "</svg>"


def _calib_chart(app, mkt):
    x = lambda p: 30 + p * 300
    y = lambda p: 165 - p * 160
    out = "<svg width='100%' viewBox='0 0 350 195'><rect x='30' y='5' width='300' height='160' fill='none' stroke='#303030'/>"
    out += f"<line x1='{x(0)}' y1='{y(0)}' x2='{x(1)}' y2='{y(1)}' stroke='#666' stroke-dasharray='4'/>"
    for pts, col in ((mkt, "#4ade80"), (app, "#ffd400")):
        if pts:
            out += f"<polyline fill='none' stroke='{col}' stroke-width='2.5' points='{' '.join(f'{x(s):.0f},{y(h):.0f}' for s, h, _ in pts)}'/>"
            out += "".join(f"<circle cx='{x(s):.0f}' cy='{y(h):.0f}' r='3.5' fill='{col}'/>" for s, h, _ in pts)
    out += ("<text x='30' y='185' fill='#a8a8a8' font-size='11'>0%</text><text x='120' y='185' fill='#a8a8a8' font-size='11'>chance the line gave</text>"
            "<text x='318' y='185' fill='#a8a8a8' font-size='11'>100%</text><text x='36' y='18' fill='#ffd400' font-size='11'>● App model</text>"
            "<text x='110' y='18' fill='#4ade80' font-size='11'>● Market</text><text x='170' y='18' fill='#888' font-size='11'>- - perfect</text></svg>")
    return out


def _paired_bars(rows):
    """rows: (label, expected, real). Grey = what the app expected, green = what really happened."""
    out = f"<svg width='100%' viewBox='0 0 350 {len(rows) * 40 + 4}'>"
    for i, (lab, e, r) in enumerate(rows):
        y = i * 40 + 4
        out += (f"<text x='0' y='{y + 12}' fill='#a8a8a8' font-size='11'>{escape(lab)}</text>"
                f"<rect x='105' y='{y}' width='{200 * e:.0f}' height='10' rx='3' fill='#666'/><text x='{109 + 200 * e:.0f}' y='{y + 9}' fill='#aaa' font-size='10'>{e * 100:.0f}%</text>"
                f"<rect x='105' y='{y + 14}' width='{200 * r:.0f}' height='10' rx='3' fill='#4ade80'/><text x='{109 + 200 * r:.0f}' y='{y + 23}' fill='#eee' font-size='10'>{r * 100:.0f}%</text>")
    return out + "</svg>"


def _sources_card(conn):
    from scoresense import extlines
    sb = extlines.scoreboard(conn)
    if not sb:
        return ("<div class='card'><h3>Outside market lines</h3><p class='mut'>Sofascore odds are saved for upcoming games when you press Refresh. "
                f"A source joins the final market line only after {extlines.MIN_GAMES} finished games show it is accurate.</p></div>")
    trs = "".join(f"<tr><td style='text-align:left'>{escape(k)}</td><td>{v['n']}</td><td>{v['ll']:.3f}</td><td>{'-' if v['main_ll'] is None else format(v['main_ll'], '.3f')}</td>"
                  f"<td>{'waiting' if v['n'] < extlines.MIN_GAMES else format(v['weight'], '.2f')}</td></tr>" for k, v in sb.items())
    return ("<div class='card'><h3>Outside market lines</h3><table class='pt'><tr><th style='text-align:left'>Source</th><th>Games</th><th>Its score</th><th>Main line</th><th>Weight</th></tr>"
            + trs + "</table><p class='mut'>Lower score is better. The weight is its say in the final market line (0 to 1); it needs "
            f"{extlines.MIN_GAMES} finished games first.</p></div>")


# Earlier offline test (2,858 finished games): model log-loss minus Market log-loss per league, with the 95% interval. Negative = model better.
WEAK_OFFLINE = [("Paraguay Primera", 89, -0.0146, 0.0506), ("Ecuador Serie A", 142, -0.0090, 0.0400), ("Uruguay Primera", 120, -0.0068, 0.0449),
                ("Argentina Primera Nacional", 486, -0.0009, 0.0200), ("Colombia Primera A", 173, -0.0003, 0.0365)]


AI_MIN = 100      # flagged games needed before the card gives a verdict


SIGNAL_NAMES = {"rest": "Rest days", "fpl_diff": "Premier League absentees", "ai_diff": "AI news check", "af_out_diff": "Players out (API-Football)",
                "af_rot_diff": "Lineup changes (API-Football)", "move_diff": "Price movement since the first price"}


def _signals_table(ev):
    """One row per signal: games it has, its walk-forward gain over the market, and whether it is admitted to My model."""
    sig = ev.get("signals") or {}
    if not sig:
        return ""
    trs = "".join(f"<tr><td style='text-align:left'>{escape(SIGNAL_NAMES.get(k, k))}</td><td>{v['games']}</td><td>{v['n']}</td>"
                  f"<td>{v['gain']:+.4f} ±{v['ci']:.4f}</td><td>{'<b>in</b>' if v['live'] else 'out'}</td></tr>" for k, v in sig.items())
    return ("<table class='pt'><tr><th style='text-align:left'>Signal</th><th>Games</th><th>Scored</th><th>Gain vs market</th><th>My model</th></tr>" + trs + "</table>"
            "<p class='mut'>Each signal is tested alone against the market on games it never trained on. It joins My model only when the low end of its 95% range is above zero; "
            "until then the market's own chances are used.</p>")


def _ai_card(conn):
    """Does the AI news make the app model better than it was without it, and than the market? Only games where the news changed the numbers count."""
    e = feedback.ai_effect(conn)
    head = "<div class='card'><h3>Is the AI news helping the app model?</h3>"
    if not e["n"]:
        return head + ("<p class='mut'>No finished game yet where the AI news changed the app model's numbers. For each such game the app now keeps two lines "
                       "(with the AI news and without it) and the market's line, so this card can compare them. It needs a free key (Tavily + Groq, or Gemini) and the AI news source turned on.</p></div>")
    m, ci = e["d_ai_no"]
    rows = [("App model with AI news", e["ai"], e["ai_hit"]), ("App model without AI news", e["no"], e["no_hit"])]
    if e["n_mkt"]:
        rows.append((f"Market (on the {e['n_mkt']} games that have a price)", e["mkt"], e["mkt_hit"]))
    trs = "".join(f"<tr><td style='text-align:left'>{n}</td><td>{l:.4f}</td><td>{h * 100:.1f}%</td></tr>" for n, l, h in rows)
    if e["n"] < AI_MIN:
        verdict = f"Too early: {e['n']} finished games so far, a verdict needs {AI_MIN}."
    elif m + ci < 0:
        verdict = "The AI news is HELPING the app model: it scores better with it than without it."
    elif m - ci > 0:
        verdict = "The AI news is HURTING the app model: it scores worse with it. Consider the Settings mode that ignores it."
    else:
        verdict = "No clear effect yet: with and without the AI news are too close to tell apart."
    line = f"<p class='mut'>With AI minus without AI: <b>{m:+.4f}</b> ±{ci:.4f} log-loss (negative = the AI helped). "
    if e["n_mkt"]:
        m2, c2 = e["d_ai_mkt"]
        line += f"With AI minus market: <b>{m2:+.4f}</b> ±{c2:.4f} (negative = the app beat the market on these games)."
    return (head + f"<p><b>{verdict}</b></p><table class='pt'><tr><th style='text-align:left'>{e['n']} finished games the news changed</th><th>Log-loss</th><th>Right</th></tr>"
            + trs + "</table>" + line + "</p></div>")


def _bt_card(conn):
    """The AI news tried on finished games (pre-match wording, answers that leak the result thrown out)."""
    from scoresense import ainews
    t = ainews.backtest(conn)
    head = "<div class='card'><h3>News test on finished games</h3>"
    st = ainews.BT
    if st["running"]:
        btn = (f"<p><b>Running:</b> {st['asked']} of {st['total'] or '…'} finished games asked, {st['usable']} usable so far. It stops by itself when your free limits run out. "
               "This page refreshes every few seconds.</p><form method='post' action='/ainews/backtest/stop'><button>Stop</button></form>"
               "<script>setTimeout(function(){location.reload();},6000);</script>")
    else:
        btn = ("<form method='post' action='/ainews/backtest'><button class='go'>Test the AI news on every finished game it can reach</button></form>")
        if st["msg"]:
            btn += f"<p class='mut'>{escape(st['msg'])}</p>"
    btn += ("<p class='mut'>Uses your free keys (Tavily + Groq first, then Gemini): asks for the news as it stood before each game, drops any answer that mentions the result, "
           "and checks whether the side with fewer key players missing did better than the bookmaker's price expected.</p>")
    if not t["asked"]:
        try:
            last = conn.execute("SELECT value FROM settings WHERE key='bt_last'").fetchone()
        except Exception:
            last = None
        what = (f"<p class='mut'>No game has been read yet. Last try at {escape(last[0])}</p>" if last else "<p class='mut'>Not run yet.</p>")
        return head + what + btn + "</div>"
    line = f"<p class='mut'>{t['asked']} games asked, {t['usable']} usable (the rest found nothing before the game, or leaked the result). {t['n']} of those had one side missing more key players.</p>"
    if not t["n"]:
        return head + line + btn + "</div>"
    if t["n"] < ainews.BT_MIN:
        verdict = f"Too early: {t['n']} games with a difference, a verdict needs {ainews.BT_MIN}."
    elif t["edge"] - t["ci"] > 0:
        verdict = "The news is finding something the price missed."
    elif t["edge"] + t["ci"] < 0:
        verdict = "The news points the wrong way: no use."
    else:
        verdict = "No clear edge: the price already knew what the news says."
    return (head + f"<p><b>{verdict}</b></p><p>The side with fewer key players missing did <b>{t['edge'] * 100:+.1f}</b> points (±{t['ci'] * 100:.1f}) better "
            f"at not losing than the bookmaker expected.</p>" + line + btn + "</div>")


def _tune_card(conn):
    """Tuning of the app model: report only. A version is only called worth a look when it gains enough in total and in most of the leagues tested."""
    from scoresense import tuner
    st = tuner.state(conn)
    head = "<div class='card'><h3>Tuning the app model (report only)</h3>"
    btn = ("<form method='post' action='/tuning/run'><button class='go'>Run the tuning test</button></form>"
           "<p class='mut'>Replays the last 120 days game by game on the busiest leagues, changing one setting at a time. It runs in the background and can take several minutes on the phone: "
           "leave the app open, then come back to this page. Nothing changes unless you press a button below a result.</p>")
    if st.startswith("running"):
        return head + f"<p><b>Running… {escape(st[8:])}</b></p><p class='mut'>Open this page again in a minute to see how far it got. If it says this for a long time, the app was probably closed meanwhile: press the button to start again.</p>" + btn + "</div>"
    t = tuner.latest(conn)
    tail = f"<p class='mut'>{escape(st)}</p>" if st and not t else ""
    if not t:
        return head + "<p class='mut'>Not run yet.</p>" + tail + btn + "</div>"
    base = next(r for r in t["rows"] if r["is_base"])
    trs = ""
    for r in t["rows"]:
        gain = base["ll"] - r["ll"]
        if r["is_base"]:
            trs += f"<tr><td style='text-align:left'><b>{escape(tuner.label('now', 0))}</b></td><td>{r['ll']:.4f}</td><td>-</td><td></td></tr>"
            continue
        ok = tuner.worth(gain, r["better"], r["leagues"])
        use = ("<form method='post' action='/tuning/apply'><input type='hidden' name='half_life' value='%g'><button>Use this</button></form>" % r["value"]
               if ok and r["param"] == "half_life_days" else "")
        trs += (f"<tr><td style='text-align:left'>{escape(tuner.label(r['param'], r['value']))}</td><td>{r['ll']:.4f}</td><td class='{'g' if gain > 0 else 'o'}'>{-gain:+.4f}</td>"
                f"<td>{'worth a look' if ok else 'no clear gain'}<br><span class='mut'>better in {r['better']} of {r['leagues']}</span>{use}</td></tr>")
    hl = next((r for r in t["rows"] if r["is_base"]), None)
    return (head + f"<p class='mut'>Run {escape(t['run'][:16].replace('T', ' '))}: {base['n']} games replayed in {base['leagues']} leagues. Log loss: lower is better; the change is against today's settings.</p>"
            "<div style='overflow-x:auto'><table class='pt' style='font-size:13px'><tr><th style='text-align:left'>Version</th><th>Log loss</th><th>Change</th><th>Verdict</th></tr>" + trs + "</table></div>"
            f"<p class='mut'>'Worth a look' needs a gain of at least {tuner.MIN_GAIN} and a win in most leagues. Smaller gaps are noise at this size. Only the fade speed can be switched here; the other two settings are for you and me to decide together.</p>"
            + tail + btn + "</div>")


def _rev_card(conn):
    """When a prediction was revised before kickoff, did the revision score better than the first one?"""
    from scoresense import lock
    e = lock.effect(conn)
    head = "<div class='card'><h3>Did revising predictions help?</h3>"
    if not e["n"]:
        return head + ("<p class='mut'>The first prediction for each game is locked and graded. When news or prices change it enough, a revision is added and both are kept. "
                       "No revised game has finished yet.</p></div>")
    verdict = ("Too early to say." if e["n"] < AI_MIN else "Revising HELPED." if e["diff"] + e["ci"] < 0 else "Revising HURT." if e["diff"] - e["ci"] > 0
               else "No clear difference between the first and the revised line.")
    return (head + f"<p><b>{verdict}</b></p><p class='mut'>{e['n']} finished games that were revised. Log-loss of the first line <b>{e['first']:.4f}</b>, of the last line <b>{e['last']:.4f}</b> "
            f"(last minus first {e['diff']:+.4f} ±{e['ci']:.4f}; negative = the revision was better). The graded record stays the first prediction.</p></div>")


def _edge_cards(conn, v, league_name):
    """Extra signals, line movement and where the market is weakest. Each says plainly whether it has earned a say."""
    from scoresense import extlines, residual
    out = ""
    ov = extlines.open_vs_close(conn)
    if ov:
        out += ("<div class='card'><h3>Opening line or closing line?</h3>"
                + _bar_chart([("Closing", ov["close"], "#4ade80"), ("Opening", ov["open"], "#ffd400"), ("Middle", ov["mid"], "#7aa2ff")])
                + f"<p class='mut'>{ov['n']} finished games with both bookmaker prices (lower is better). The closing price is normally the sharper one; "
                "the app saves every price a source shows so the same test runs on its other lines too.</p></div>")
    else:
        out += ("<div class='card'><h3>Opening line or closing line?</h3><p class='mut'>Needs finished games that have both the opening and the closing bookmaker price "
                "(football-data leagues). It fills in after Refresh data. The app now keeps every price each source shows, so movement is tracked from today.</p></div>")
    cv = extlines.clv(conn)
    if cv and cv["n"] >= 5:
        sure = cv["mean"] - cv["ci"] > 0
        word = ("The market moved toward the App model more often than away: a sign it sees something early." if sure else
                "The market moved against the App model" if cv["mean"] + cv["ci"] < 0 else "No clear sign yet either way.")
        out += ("<div class='card'><h3>Closing line value (does the market move toward the App model?)</h3>"
                f"<p><b>{word}</b></p><p class='mut'>{cv['n']} finished games where the App model disagreed with the market at prediction time. "
                f"Average move toward the App model by the close <b>{cv['mean'] * 100:+.2f}</b> points ±{cv['ci'] * 100:.2f}; the market moved toward it in {cv['hit'] * 100:.0f}% of games. "
                "A check on the model, not a bet signal; it needs a few hundred games to mean much.</p></div>")
    else:
        out += ("<div class='card'><h3>Closing line value (does the market move toward the App model?)</h3><p class='mut'>Needs finished games where the price at prediction time "
                f"and the closing price are both saved ({cv['n'] if cv else 0} so far). It fills in as games finish.</p></div>")
    from scoresense import stack
    wm, wn, how = stack.model_weight(conn)
    out += (f"<div class='card'><h3>How My model weighs its sources (learned blend)</h3><p class='mut'>Market price <b>{(1 - wm) * 100:.0f}%</b> · own model with AI news and your slips <b>{wm * 100:.0f}%</b>. "
            f"Source of the weights: {how}. They move toward whichever did better on finished games; Settings has fixed modes if you prefer one.</p></div>")
    ev, _, _ = residual.state(conn)
    try:
        ai_n = conn.execute("SELECT COUNT(*) FROM sig_log s JOIN matches m ON m.home=s.home AND m.away=s.away AND m.date=s.day WHERE s.feat='ai_diff' AND m.hg IS NOT NULL").fetchone()[0]
        ai_all = conn.execute("SELECT COUNT(*) FROM sig_log WHERE feat='ai_diff'").fetchone()[0]
    except Exception:
        ai_n = ai_all = 0
    status = "ON: it beat the market in the walk-forward test" if ev["live"] else "OFF: it has not yet beaten the market, so it does not touch the percentages"
    out += ("<div class='card'><h3>Extra signals on top of the market</h3>"
            f"<p class='mut'>Rest days, absentees, lineup changes, price movement and the AI news check, each tested as a correction to the market line (My model only; the market line itself never changes). Status: <b>{status}</b>.</p>"
            + (f"<p class='mut'>Walk-forward test on {ev['n']} games: {ev['gain']:+.4f} ±{ev['ci']:.4f} log-loss against the market "
               f"(needs {residual.MIN_TEST} games and the low end above zero).</p>" if ev["n"] else
               f"<p class='mut'>Needs about 400 finished games with bookmaker prices before the test can run ({ev.get('games', 0)} so far).</p>")
            + _signals_table(ev)
            + f"<p class='mut'>AI news check: {ai_all} games read, {ai_n} finished and graded (it joins the test after {residual.MIN_FEAT} graded games). "
            "Meanwhile it shows on the game card and feeds the risk rating.</p></div>")
    out += _ai_card(conn)
    out += _bt_card(conn)
    out += _rev_card(conn)
    out += shufflelog.card(conn) + pricelog.card(conn) + buzz.card(conn) + gradelog.card(conn) + "<div style='height:14px'></div>"
    rows = sorted([r for r in v["leagues"] if r["n"] >= 30], key=lambda r: r["app"] - r["mkt"])[:5]
    if rows:
        trs = "".join(f"<tr><td style='text-align:left'>{escape(league_name(r['league']))}</td><td>{r['n']}</td><td>{r['app'] - r['mkt']:+.3f}</td></tr>" for r in rows)
        out += ("<div class='card'><h3>Where the market is weakest (live)</h3><table class='pt'><tr><th style='text-align:left'>League</th><th>Games</th><th>Model minus Market</th></tr>"
                + trs + "</table><p class='mut'>Negative means the App model scored better than the market there.</p></div>")
    trs = "".join(f"<tr><td style='text-align:left'>{n}</td><td>{g}</td><td>{d:+.3f}</td><td>±{c:.3f}</td></tr>" for n, g, d, c in WEAK_OFFLINE)
    out += ("<div class='card'><h3>Where the market looked weakest (earlier test)</h3><table class='pt'><tr><th style='text-align:left'>League</th><th>Games</th><th>Model minus Market</th><th>95%</th></tr>"
            + trs + "</table><p class='mut'>In these five smaller leagues the model was level with the market, but the range always includes zero, so it is not proven better anywhere. "
            "It never beat the market clearly in any league.</p></div>")
    return out


DRAW_CUTS = (0.22, 0.27)      # the three groups of the Draws card: under 22%, 22 to 27%, 27% and over


def draws(conn):
    """Do the draw chances come true? Graded games grouped by the draw chance of the App model and of the Market; and the games Draw watch would have flagged."""
    items = [t for t in feedback.graded_predictions(conn) if t["p_d"] is not None]
    out = {"n": len(items), "app": [], "market": [], "watch": None}
    names = [f"Under {DRAW_CUTS[0] * 100:.0f}%", f"{DRAW_CUTS[0] * 100:.0f} to {DRAW_CUTS[1] * 100:.0f}%", f"{DRAW_CUTS[1] * 100:.0f}% and over"]
    group = lambda p: 0 if p < DRAW_CUTS[0] else 1 if p < DRAW_CUTS[1] else 2
    for key, src in (("app", "p_d"), ("market", "m_d")):
        pool = [t for t in items if t[src] is not None]
        for gi, name in enumerate(names):
            g = [t for t in pool if group(t[src]) == gi]
            if g:
                out[key].append(dict(name=name, n=len(g), app=sum(t["p_d"] for t in g) / len(g),
                                     market=(sum(t["m_d"] for t in g if t["m_d"] is not None) / max(1, sum(1 for t in g if t["m_d"] is not None)) if any(t["m_d"] is not None for t in g) else None),
                                     drew=sum(t["res"] == 1 for t in g) / len(g)))
    from scoresense import agree
    flagged = [t for t in items if t["p_d"] >= agree.DRAW_HIGH or (t["m_d"] is not None and t["p_d"] - t["m_d"] >= agree.DRAW_GAP)]
    if flagged:
        out["watch"] = dict(n=len(flagged), drew=sum(t["res"] == 1 for t in flagged), said=sum(t["p_d"] for t in flagged) / len(flagged))
    return out


def _draws_card(conn):
    d = draws(conn)
    if not d["n"]:
        return ""
    pc = lambda a: "-" if a is None else f"{a * 100:.0f}%"
    def table(rows, head):
        trs = "".join(f"<tr><td style='text-align:left'>{r['name']}</td><td>{r['n']}</td><td>{pc(r['app'])}</td><td>{pc(r['market'])}</td><td>{pc(r['drew'])}</td></tr>" for r in rows)
        return f"<h4 style='margin:10px 0 2px'>{head}</h4><table class='pt'><tr><th style='text-align:left'></th><th>Games</th><th>App said</th><th>Market said</th><th>Drew</th></tr>{trs}</table>" if rows else ""
    w = d["watch"]
    wl = (f"<p class='mut'>Draw watch games only: {w['n']} games, {w['drew']} drew ({w['drew'] * 100 // w['n']}%) against {pc(w['said'])} the App said.</p>" if w else
          "<p class='mut'>No game has been flagged by Draw watch yet.</p>")
    return ("<div class='card'><h3>Draws: do the chances come true?</h3>" + table(d["app"], "Grouped by the App's draw chance") + table(d["market"], "Grouped by the Market's draw chance") + wl
            + "<p class='mut'>If the Drew column sits near the said columns, the draw chances can be trusted. A draw is the hardest result to call, so small groups move a lot.</p></div>")


CAL_BANDS = [("Under 50%", 0.0, 0.50), ("50 to 65%", 0.50, 0.65), ("65 to 80%", 0.65, 0.80), ("80% and over", 0.80, 1.01)]


def calibration(conn):
    """Your settled legs grouped by the chance My model gave them, with sample sizes: said vs really won. Draw-exposed legs
    (a result leg that loses if the game is drawn: Home win, Away win, Win with 1UP) are shown separately."""
    legs = conn.execute("SELECT market, pick, odds, result, model_p FROM my_picks WHERE result IN ('Won','Lost')").fetchall()
    known = [r for r in legs if r["model_p"] is not None]
    bands = []
    for name, lo, hi in CAL_BANDS:
        g = [r for r in known if lo <= r["model_p"] < hi]
        if g:
            bands.append(dict(name=name, n=len(g), said=sum(r["model_p"] for r in g) / len(g), won=sum(r["result"] == "Won" for r in g) / len(g)))
    exposed = [r for r in known if r["market"] in ("Win/Draw/Win", "Win with 1UP", "Win with 2UP")]
    dr = None
    if exposed:
        dr = dict(n=len(exposed), said=sum(r["model_p"] for r in exposed) / len(exposed), won=sum(r["result"] == "Won" for r in exposed) / len(exposed))
    def count(table):
        try:
            return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except Exception:
            return 0
    ledger_n, odds_n = count("prediction_ledger"), count("odds_snapshots")
    return {"n": len(legs), "known": len(known), "bands": bands, "draw_exposed": dr, "ledger": ledger_n, "odds_rows": odds_n}


def _calib_tab(conn):
    c = calibration(conn)
    pc = lambda a: "-" if a is None else f"{a * 100:.0f}%"
    if not c["known"]:
        body = "<p class='mut'>No settled legs with a saved My model chance yet. Add slips with won/lost marks and this fills in.</p>"
    else:
        trs = "".join(f"<tr><td style='text-align:left'>{b['name']}</td><td>{b['n']}</td><td>{pc(b['said'])}</td><td>{pc(b['won'])}</td></tr>" for b in c["bands"])
        body = (f"<table class='pt'><tr><th style='text-align:left'>My model said</th><th>Legs</th><th>Said</th><th>Really won</th></tr>{trs}</table>"
                f"<p class='mut'>{c['known']} of {c['n']} settled legs had a saved chance. Groups with fewer than 30 legs move a lot, so do not act on them yet.</p>")
        d = c["draw_exposed"]
        if d:
            body += (f"<h4 style='margin:10px 0 2px'>Legs that lose on a draw</h4><p class='mut'>{d['n']} legs (Home win, Away win, 1UP/2UP). My model said {pc(d['said'])}, they won {pc(d['won'])}. "
                     "If they win clearly less often than said, draws are being under-counted.</p>")
    return ("<div class='card'><h3>Calibration: said vs really won</h3>" + body + "</div>"
            f"<div class='card'><h3>Measurement data being kept</h3><p class='mut'>Prediction ledger: {c['ledger']} saved forecasts. Odds history: {c['odds_rows']} saved prices. "
            "Both only grow; nothing in them is changed afterwards, so a later test can use the price and forecast as they really were.</p></div>")


def _health_card(rows):
    """Data Health: how many upcoming games pass the free data check, and what is found most often."""
    if not rows:
        return ""
    from scoresense import dataquality
    sm = dataquality.summary(rows)
    avg = sum((r.get("mi") or {}).get("score", 0) for r in rows) / len(rows)
    why = "".join(f"<li>{escape(t)}: {n} game(s)</li>" for t, n in sm["why"][:8]) or "<li>nothing found</li>"
    return (f"<div class='card'><h3>Data health</h3><div class='grid'><div><span class='mut'>Pass</span><br><b style='font-size:24px;color:var(--ok)'>{sm['pass']}</b></div>"
            f"<div><span class='mut'>Check</span><br><b style='font-size:24px'>{sm['warn']}</b></div><div><span class='mut'>Blocked</span><br><b style='font-size:24px'>{sm['block']}</b></div></div>"
            f"<ul style='margin:8px 0 0 18px'>{why}</ul><p class='mut'>{sm['games']} upcoming games checked by fixed rules (no AI, no cost). Average Match Intelligence score {avg:.0f}/100. "
            "That score is about how reliable the information is, not the chance of a result.</p></div>")


def _extras(conn):
    """From the old Report page: how the App model did by risk level, the size of its misses, and the self-check history."""
    pc = lambda a: f"{a * 100:.0f}%"
    f3 = lambda a: "-" if a is None else f"{a:.3f}"
    out = ""
    ev = feedback.evaluate(conn)
    rk = "".join(f"<tr><td>{k}</td><td>{h}/{n}</td><td>{h * 100 // n}%</td></tr>" for k, (h, n) in (ev.get("by_risk") or {}).items() if n)
    if rk:
        out += ("<div class='card'><h3>App model's top pick by risk level</h3><table class='pt'><tr><th>Risk</th><th>Right</th><th>%</th></tr>" + rk +
                "</table><p class='mut'>If the risk labels work, Low should do better than High.</p></div>")
    cal = feedback.calibration(conn)
    if cal["n"]:
        rows = [("App model", cal["app"])]
        if cal["market"]:
            rows += [("Market", cal["market"]), ("App model (same games)", cal["app_same"])]
        trs = "".join(f"<tr><td style='text-align:left'>{k}</td><td>{v['n']}</td><td>{f3(v['brier'])}</td><td>{f3(v['rps'])}</td><td>{f3(v['ll'])}</td></tr>" for k, v in rows)
        out += ("<div class='card'><h3>Size of the misses (lower is better)</h3><table class='pt'><tr><th style='text-align:left'></th><th>Games</th><th>Brier</th><th>RPS</th><th>Penalty</th></tr>"
                + trs + "</table><p class='mut'>Brier: squared miss over home / draw / away. RPS: same, but a miss by a whole result counts more than a miss by one step. "
                "Penalty: the log-loss used everywhere else.</p></div>")
    out += _draws_card(conn)
    hist = feedback.history(conn)
    if hist:
        trs = "".join(f"<tr><td>{escape(h['made_at'][:10])}</td><td>{h['n']}</td><td>{f3(h['app_ll'])}</td><td>{f3(h['market_ll'])}</td><td>{h['half_life']:.0f}</td>"
                      f"<td style='text-align:left'>{escape(h['note'] or '')}</td></tr>" for h in hist)
        out += ("<div class='card'><h3>Self-check history</h3><table class='pt'><tr><th>Date</th><th>Games</th><th>App</th><th>Market</th><th>Fade days</th><th>Note</th></tr>"
                + trs + "</table><p class='mut'>A weekly check. Fade speed only changes when you press Use this in the tuning test below.</p></div>")
    return out


def render(conn, tab, league_name=lambda s: s, rows=None):
    pc = lambda a: "-" if a is None else f"{a * 100:.0f}%"
    tabs = "".join(f"<a href='/modelreport?tab={k}' class='chipb{' on' if tab == k else ''}' style='flex:1;text-align:center'>{t}</a>"
                   for k, t in (("vs", "Model vs Market"), ("slips", "My slips"), ("goals", "Markets"), ("calib", "Calibration")))
    out = ("<h1><i>Model</i> report</h1><p class='sub'>How My model, the Market and your own picks really did. Only predictions saved before kick-off count.</p>"
           f"<div style='display:flex;gap:6px;margin:10px 0'>{tabs}</div>"
           "<p><button onclick='window.print()'>Print / save as PDF</button> <a href='/report.csv'>Download the graded games (CSV)</a></p>")
    if tab == "calib":
        return out + _calib_tab(conn) + _health_card(rows)
    if tab == "slips":
        s = slips(conn)
        if not s["n"]:
            return out + "<div class='card'><p class='mut'>No settled legs yet. Add a slip with its won/lost marks (or a Ticket Details screenshot) and this page fills in.</p></div>"
        gap = (s["won"] - s["exp"]) * 100
        out += (f"<div class='card'><div class='grid'><div><span class='mut'>Your legs won</span><br><b style='font-size:26px;color:var(--ok)'>{pc(s['won'])}</b></div>"
                f"<div><span class='mut'>App expected</span><br><b style='font-size:26px'>{pc(s['exp'])}</b></div></div>"
                f"<p class='mut'>{s['n']} settled legs. You beat the app's expectation by {gap:+.0f} points. Where a leg has no saved chance, the leg's own odds (less about 5% margin) stand in.</p>"
                + _paired_bars([(r["kind"], r["model"], r["rate"]) for r in s["kinds"]])
                + "<p class='mut'>Grey: chance the app gave · Green: what really happened.</p></div>")
        if s["legs"]:
            out += ("<div class='card'><h3>Latest slip, leg by leg</h3>" + _legs_by_day(s["legs"], pc) +
                    "<p class='mut'>Grouped by day and kick-off time; tap a day to open or close it. The app learns from every won or lost leg you add.</p></div>")
        return out
    if tab == "goals":
        g = goals(conn)
        if not g:
            return out + "<div class='card'><p class='mut'>Goal-market tracking has started. Results appear after the next games are played and you press Refresh data.</p></div>"
        def row(name, e, r):
            d = r - e
            verdict = "good" if abs(d) < .03 else "too low" if d > 0 else "too high"
            return f"<tr><td style='text-align:left'>{name}</td><td>{pc(e)}</td><td>{pc(r)}</td><td class='{'g' if verdict == 'good' else 'o'}'>{verdict}</td></tr>"
        return out + (f"<div class='card'><h3>Goals markets ({g['n']} games)</h3><table class='pt'><tr><th style='text-align:left'>Market</th><th>App said</th><th>Really</th><th>Verdict</th></tr>"
                      + row("Over 2.5 goals", *g["o25"]) + row("Both teams score", *g["btts"]) + "</table>"
                      "<p class='mut'>These are the raw model lines. The My model page anchors goal lines to the bookmaker's over/under price when one exists.</p></div>")
    v = versus(conn)
    from scoresense import edgecheck
    out += edgecheck.audit_card(conn)
    out += _sources_card(conn)
    edge = _edge_cards(conn, v, league_name)
    if not v["n"]:
        return out + edge + _extras(conn) + _tune_card(conn) + ("<div class='card'><p class='mut'>Tracking began on 11 December. Every game the app predicts is saved with the bookmaker's odds, and it is graded here once played "
                      "(press Refresh data after games finish). The first results arrive within a few days.</p></div>"
                      "<div class='card'><h3>Earlier offline test</h3><p class='mut'>2,858 finished games in 15 leagues, Market odds against the raw model, same games:</p>"
                      + _bar_chart([("Market", 1.0234, "#4ade80"), ("App model", 1.0637, "#ffd400"), ("Coin toss", COIN, "#555")])
                      + "<p class='mut'>The Market won in 13 of 15 leagues, and mixing in model numbers did not help. That is why My model leans on market prices whenever they exist.</p></div>")
    better = "Market" if v["mkt_ll"] < v["app_ll"] else "App model"
    out += (f"<div class='card'><div class='grid'><div><span class='mut'>Games graded</span><br><b style='font-size:26px'>{v['n']}</b></div>"
            f"<div><span class='mut'>Better at results</span><br><b style='font-size:26px;color:var(--ok)'>{better}</b></div></div></div>"
            "<div class='card'><h3>Result accuracy (lower is better)</h3><p class='mut'>Log-loss on home / draw / away, same games for both.</p>"
            + _bar_chart([("Market", v["mkt_ll"], "#4ade80"), ("App model", v["app_ll"], "#ffd400"), ("Coin toss", COIN, "#555")])
            + f"<p class='mut'>Picked the right result: Market {pc(v['mkt_hit'])}, App model {pc(v['app_hit'])}. My model leans on market prices whenever they exist, so it should sit closer to the Market line.</p></div>"
            "<div class='card'><h3>Does a stated chance come true?</h3><p class='mut'>If a line says 70%, about 70 in 100 should happen. The closer to the dashed diagonal, the more honest.</p>"
            + _calib_chart(v["app_bins"], v["mkt_bins"]) + "</div>")
    trs = "".join(f"<tr><td style='text-align:left'>{escape(league_name(r['league']))}</td><td>{r['n']}</td><td>{r['app']:.3f}</td><td>{r['mkt']:.3f}</td><td>{r['best']}</td></tr>" for r in v["leagues"])
    out += ("<div class='card'><h3>By league</h3><table class='pt'><tr><th style='text-align:left'>League</th><th>Games</th><th>Model</th><th>Market</th><th>Best</th></tr>" + trs + "</table></div>")
    return out + edge + _extras(conn) + _tune_card(conn)
