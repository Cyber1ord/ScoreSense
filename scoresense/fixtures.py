"""Turns upcoming fixtures into rows the screen can show: model chance beside market odds."""
from datetime import datetime

import pandas as pd

from scoresense.backtest import shin
from scoresense.context import league_table, rest_days, team_form  # noqa: F401 (team_form is re-exported)
from scoresense import divisions, kickoff, switches, ainews, dataquality, matchintel, lock, stack, elo as elomod, extlines, feedback, fpl as fplmod, mymodel, residual, risk, signals, vitibet
from scoresense.model import DixonColes, explain, markets
from scoresense.outlook import half_share

MODEL_VERSION = "dc-v2"   # v2: tuned fade speed, shots-on-target signal, exact-gradient fit


def _history(conn, league: str, today: str) -> pd.DataFrame:
    return pd.read_sql_query(
        "SELECT date, home, away, hg, ag, sot_h, sot_a FROM matches WHERE league = ? AND date < ?",
        conn, params=(league, today), parse_dates=["date"])


def ridge_for(n_matches):
    """How hard to pull team strengths towards average. Thin leagues (the extra ESPN ones: a few hundred games) did clearly better with a strong pull
    (walk-forward on 2,382 games: log loss 1.0409 -> 1.0330); leagues with years of results keep the small value tuned on them."""
    return 3.0 if n_matches < 1000 else 1e-3


def fixture_rows(conn, today: str) -> list:
    """Upcoming fixtures (today or later), soonest first. Also saves each prediction once."""
    fixtures = conn.execute("SELECT * FROM fixtures WHERE date >= ? ORDER BY date, time, league", (today,)).fetchall()
    models = {}
    hl = feedback.half_life(conn)
    histories = {}
    for league in {f["league"] for f in fixtures}:
        history = histories[league] = _history(conn, league, today)
        models[league] = DixonColes().fit(history, as_of=pd.Timestamp(today), half_life_days=hl, ridge=ridge_for(len(history))) if len(history) else None

    dq_ctx = dataquality.context(conn, today)
    league_n = matchintel.league_history(conn)
    recent = {}
    for league in models:
        h = histories[league]
        cut = pd.Timestamp(today) - pd.Timedelta(days=365)
        h = h[h["date"] >= cut]
        recent[league] = pd.concat([h["home"], h["away"]]).value_counts().to_dict()
    tables = {lg: {t["team"]: t["pos"] for t in league_table(conn, lg, today)} for lg in models}
    sig = {}     # per league: every game's facts for the team signals (built once)
    for league in models:
        full = pd.read_sql_query("SELECT * FROM matches WHERE league = ? AND date < ?", conn, params=(league, today), parse_dates=["date"])
        sig[league] = (signals.Logs(full), signals.league_base(full), len(full)) if len(full) else None
    rows = []
    extlines.ensure(conn)
    ext_w = extlines.scoreboard(conn)     # outside sources only count once their own record has earned it
    share = half_share(conn)
    div_state = None   # division strengths, built only if a cup tie is on the list
    xw = divisions.weight(conn)
    elo_state = None   # club Elo ratings, built only if a game has no model (European cup nights)
    mode = _my_mode(conn)
    w_mkt = MODE_W[mode]
    clock = kickoff.clock(today)
    sw_ai, sw_anchor, sw_out = (switches.on(conn, k) for k in ("ainews", "goalanchor", "outside"))
    res_state = residual.state(conn)        # once for all games (each call counts the whole results table)
    try:
        logged_sig = {(r[0], r[1], r[2], r[3]): r[4] for r in conn.execute("SELECT day, home, away, feat, value FROM sig_log WHERE day>=?", (today,))}
    except Exception:
        logged_sig = {}          # the table exists only after the first signal was saved
    learned = w_mkt is None                 # learned blend: the weights are whatever the results have supported
    if learned:
        gw0 = stack.model_weight(conn)[0] if switches.on(conn, "appweight") else 0.0
        lw = stack.league_weights(conn) if switches.on(conn, "appweight") else {}
    for f in fixtures:
        if learned:                         # the app's own model gets a share only in leagues where the Model test proved it beats the market
            w_mkt = 1.0 - stack.app_weight_for(f["league"], lw, gw0)
            if divisions.is_cup(f["league"]):
                w_mkt = 1.0 - xw        # cup ties between leagues: the division model's own proven share (0 until it has beaten the market on earlier games)
        row = {k: f[k] for k in ("date", "time", "league", "home", "away")}
        model = models[f["league"]]
        kh = ka = 1.0
        ai_news = ainews.for_game(conn, f["date"], f["home"], f["away"])
        row["signals"] = None
        row["cards_mean"] = None
        cards = cards_team = corners_team = None
        if model and sig.get(f["league"]):
            logs, sbase, n_hist = sig[f["league"]]
            when = pd.Timestamp(f["date"])
            if n_hist < signals.THIN_LEAGUE and f["home"] in model.index and f["away"] in model.index:
                kh, ka, sh_, sa_ = signals.goal_scales(logs, f["home"], f["away"], when, sbase)
                row["signals"] = {"scale_h": kh, "scale_a": ka, "form_h": sh_["form_att"], "form_a": sa_["form_att"]}
            cards = signals.cards_mean(logs, f["home"], f["away"], when)
            cards_team = signals.cards_team_means(logs, f["home"], f["away"], when)
            corners_team = signals.corners_team_means(logs, f["home"], f["away"], when)
            row["cards_mean"] = cards
        row["ai_scale"] = None
        kh0, ka0 = kh, ka      # the expected-goals scales before the AI news touched them
        if ai_news and sw_ai and mode != "learned":     # plain Learned blend stays news-free: the news belongs to Learned blend + AI news and My own model
            fh, fa = ainews.goal_factors(ai_news["home_n"], ai_news["away_n"])
            kh, ka = kh * fh, ka * fa
            if fh != 1.0 or fa != 1.0:
                row["ai_scale"] = (fh, fa)
        grid = model.score_grid(f["home"], f["away"], scale_h=kh, scale_a=ka) if model else None
        row["xdiv"] = None
        if divisions.is_cup(f["league"]):         # a cup tie: clubs from different leagues are weighed by their own league's strength, learned from earlier cup results
            if div_state is None:
                div_state = divisions.state(conn, today)
            dp = div_state.predict(div_state.names.canon(f["home"]), div_state.names.canon(f["away"]))
            if dp and dp["cross"]:
                grid = divisions.grid(dp)
                row["xdiv"] = {k: dp[k] for k in ("home_league", "away_league", "tier_h", "tier_a", "gap")}
                row["xdiv"]["label"] = divisions.label(dp)
        mk = markets(grid) if (model or row["xdiv"]) else None
        row["markets"] = mk
        row["noai"] = None     # what the app model would have said without the AI news (only kept when the news changed the numbers)
        if mk and row["ai_scale"]:
            m0 = markets(model.score_grid(f["home"], f["away"], scale_h=kh0, scale_a=ka0))
            row["noai"] = (m0["h"], m0["d"], m0["a"])
        row["elo"] = None
        if mk is None:
            if elo_state is None:
                elo_state = elomod.ratings(conn, today)
            rat, names = elo_state
            eh, ea = names.canon(f["home"]), names.canon(f["away"])
            if eh in rat and ea in rat:
                ph, pdr, pa = elomod.outcome_probs(rat[eh], rat[ea])
                row["elo"] = {"h": ph, "d": pdr, "a": pa}
        row["explain"] = explain(model, f["home"], f["away"]) if model else None
        if row["explain"]:
            row["explain"]["xg_h"] *= kh
            row["explain"]["xg_a"] *= ka
        row["recent_h"], row["recent_a"] = (recent.get(f["league"], {}).get(t, 0) for t in (f["home"], f["away"]))   # games in the last year
        row["rest_h"], row["rest_a"] = rest_days(conn, f["home"], f["date"]), rest_days(conn, f["away"], f["date"])
        row["pos_h"], row["pos_a"] = tables[f["league"]].get(f["home"]), tables[f["league"]].get(f["away"])
        row["pos_n"] = len(tables[f["league"]])      # teams in that table, so the app can mark the bottom three
        # teams the model has never seen get a starting estimate; a misspelt name looks the same
        row["unseen"] = [t for t in (f["home"], f["away"]) if t not in model.index] if model else []
        row["p_h"], row["p_d"], row["p_a"] = (mk["h"], mk["d"], mk["a"]) if mk else (None, None, None)
        row["odds"] = ({"h": f["odds_h"], "d": f["odds_d"], "a": f["odds_a"]}
                       if all(f[k] is not None for k in ("odds_h", "odds_d", "odds_a")) else None)
        fb = conn.execute("SELECT * FROM fixture_best WHERE date=? AND home=? AND away=?", (f["date"], f["home"], f["away"])).fetchone()
        bk = (fb["best_bk"] or "").split("|") if fb else []
        row["best"] = {k: (fb[f"best_{k}"], bk[i] if i < len(bk) else "") for i, k in enumerate("hda") if fb[f"best_{k}"]} if fb else {}
        row["market_src"] = "Bookmaker"
        row["m_pure"] = None
        if row["odds"]:
            row["m_h"], row["m_d"], row["m_a"] = shin(f["odds_h"], f["odds_d"], f["odds_a"])   # Shin: fairer to long shots than even scaling
            row["m_pure"] = (row["m_h"], row["m_d"], row["m_a"])        # the plain bookmaker line: this is what the saved Market benchmark records
            pin = extlines.latest(conn, "pinnacle", f["date"], f["home"], f["away"]) if sw_out else None         # Pinnacle is the sharpest price: it leads when we have it
            if pin:
                row["m_h"], row["m_d"], row["m_a"] = pin
                row["market_src"] = "Pinnacle"
        else:
            row["m_h"] = row["m_d"] = row["m_a"] = None
        fin = None if not sw_out else extlines.pooled(conn, f["date"], f["home"], f["away"], (row["m_h"], row["m_d"], row["m_a"]) if row["odds"] else None, ext_w)
        row["market_pooled"] = bool(fin) and fin != ((row["m_h"], row["m_d"], row["m_a"]) if row["odds"] else None)
        if fin:
            row["m_h"], row["m_d"], row["m_a"] = fin
        has_mkt = bool(row["odds"]) or bool(fin)
        main_line = (row["m_h"], row["m_d"], row["m_a"]) if row["odds"] else None
        row["lines"] = extlines.disagreement(conn, f["date"], f["home"], f["away"], main_line)
        row["split"] = bool(row["lines"] and row["lines"]["split"])
        row["move"] = extlines.movement(conn, f["date"], f["home"], f["away"])
        row["ai"] = ai_news
        extra = {}
        if f["league"] == "E0":
            extra["fpl_diff"] = fplmod.missing_points(conn, f["away"]) - fplmod.missing_points(conn, f["home"])
            if extra["fpl_diff"] and not kickoff.started(conn, f["date"], f["home"], f["away"], clock):     # a value seen after kick-off is not a pre-match fact
                residual.log_signal(conn, f["date"], f["home"], f["away"], "fpl_diff", extra["fpl_diff"])
        if row["ai"]:
            extra["ai_diff"] = row["ai"]["away_n"] - row["ai"]["home_n"]
        for feat in ("af_out_diff", "af_rot_diff", "move_diff"):        # saved before kick-off; used only if that signal has proven itself (residual.evaluate)
            v_ = logged_sig.get((f["date"], f["home"], f["away"], feat))
            if v_ is not None:
                extra[feat] = v_
        # the correction (rest days, absentees, AI news) reaches the percentages only once its own walk-forward test has beaten the market
        base_mkt = residual.adjust(conn, (row["m_h"], row["m_d"], row["m_a"]), row["rest_h"], row["rest_a"], extra, st=res_state) if has_mkt and row["m_h"] is not None else None
        # My model's own view: with a score grid it uses the app's model (plus the AI news) and, in "own" mode, ignores the price; no grid -> the price is all there is
        w_row = w_mkt if grid is not None else 1.0
        row["news_shift"] = None
        if mode == "learned_ai" and base_mkt is not None and row.get("noai") and mk:
            # Learned blend + AI news (its own mode): the app part carries the news with weight (1 - w), the market part gets the same full shift with weight w,
            # so the full news effect (app with news minus app without) lands on the final chances once, and the Model test replays it the same way.
            dlt = [mk[k] - row["noai"][i] for i, k in enumerate("hda")]
            shifted = [max(0.001, b + d_) for b, d_ in zip(base_mkt, dlt)]
            tot = sum(shifted)
            base_mkt = tuple(x / tot for x in shifted)
            row["news_shift"] = tuple(d_ * 100 for d_ in dlt)
        ou = conn.execute("SELECT over_odds, under_odds FROM fixture_ou WHERE date=? AND home=? AND away=?", (f["date"], f["home"], f["away"])).fetchone()
        row["over25_mkt"] = mymodel.over_chance(ou["over_odds"], ou["under_odds"]) if ou else None
        ou_in = row["over25_mkt"] if (w_row > 0 and sw_anchor) else None      # "own" mode: the app does not borrow the bookmaker's goals line either
        row["mine"] = mymodel.options(grid, share, base_mkt if has_mkt else None, ou_in, w_row)   # his kinds of pick, with chances
        row["blend"], row["blend_w"] = mymodel.blend_hda(grid, base_mkt if has_mkt else None, w_row)   # the chances My model really uses
        row["breakdown"] = mymodel.breakdown(grid, share, base_mkt if has_mkt else None, ou_in, cards, w_row, cards_team, corners_team)   # the expanded My model view
        _rating_only_breakdown(row, share)
        v = vitibet.lookup(conn, f["date"], f["home"], f["away"])
        row["viti"] = {"h": v["p1"], "d": v["px"], "a": v["p2"]} if v else None
        if v:
            extlines.record_probs(conn, "vitibet", f["date"], f["home"], f["away"], v["p1"], v["px"], v["p2"])
        # The headline pick is the MARKET's most likely result when there are odds (it beat the model in every test:
        # 5,913 games); the app's own favourite is used when there are no odds.
        row["top"] = (max("hda", key=lambda k: row[f"m_{k}"]) if row["m_h"] is not None else max("hda", key=lambda k: mk[k])) if mk else None
        market_top = {"h": row["m_h"], "d": row["m_d"], "a": row["m_a"]}.get(row["top"])
        row["gap_top"] = (mk[row["top"]] - market_top) * 100 if mk and market_top is not None else None
        row["gap_h"] = (row["p_h"] - row["m_h"]) * 100 if mk and row["m_h"] is not None else None
        row["news_n"] = len(fplmod.team_news(conn, f["home"])) + len(fplmod.team_news(conn, f["away"])) if f["league"] == "E0" else 0
        row["risk"] = risk.assess(row, row["news_n"])
        row["dq"] = dataquality.check_row(row, today, dq_ctx)                  # free rule-based data check
        row["mi"] = matchintel.score(row, league_n, dq_ctx)                    # 0 to 100 review score, not a probability
        began = kickoff.started(conn, f["date"], f["home"], f["away"], clock)
        if mk and not row["unseen"] and began:     # kicked off: show what was kept before, save nothing new
            lock.apply(conn, row, frozen=True)
        elif mk and not row["unseen"]:             # no unknown teams, and nothing is saved after kick-off
            _save_prediction_once(conn, row)
            feedback.save_market(conn, row)
            feedback.save_goals(conn, row, grid)
            feedback.save_noai(conn, row)
            lock.apply(conn, row)       # keep the first prediction, add a revision only when something real changed
        else:
            row["rev"] = None
        rows.append(row)
    conn.commit()
    return rows


MODE_W = {"learned": None, "learned_ai": None, "own": 0.0, "balanced": 0.5, "market": 1.0}      # learned: weight comes from stack.model_weight      # how much My model leans on the bookmaker's price


def _my_mode(conn):
    try:
        r = conn.execute("SELECT value FROM settings WHERE key='my_mode'").fetchone()
        return r[0] if r and r[0] in MODE_W else "learned"
    except Exception:
        return "learned"


def _rating_only_breakdown(row, share):
    """No model, no bookmaker price, but a club rating (cup games): still give the result chances, clearly marked weak."""
    if row.get("breakdown") or not row.get("elo"):
        return
    e = row["elo"]
    groups = mymodel.breakdown(None, share, (e["h"], e["d"], e["a"]), None)
    for g in groups:
        for x in g["rows"]:
            x["src"] = "Rating only (weak)"
    row["breakdown"] = groups


def _save_prediction_once(conn, row: dict) -> None:
    """Keep a record made BEFORE kickoff, so the track record can be honest later."""
    seen = conn.execute("SELECT 1 FROM predictions WHERE fixture_date=? AND home=? AND away=? AND model_version=?",
                        (row["date"], row["home"], row["away"], MODEL_VERSION)).fetchone()
    if not seen:
        conn.execute("INSERT INTO predictions VALUES (?,?,?,?,?,?,?,?,?)",
                     (datetime.now().isoformat(timespec="seconds"), row["date"], row["league"], row["home"],
                      row["away"], row["p_h"], row["p_d"], row["p_a"], MODEL_VERSION))


def _team_league(conn, team):
    """The league a team mostly plays in (its latest games), or None when it has no history."""
    r = conn.execute("SELECT league, COUNT(*) n FROM (SELECT league FROM matches WHERE home=? OR away=? ORDER BY date DESC LIMIT 20) GROUP BY league ORDER BY n DESC LIMIT 1", (team, team)).fetchone()
    return r["league"] if r else None


def ask_row(conn, home, away, day, league=None, odds=None, over_under=None):
    """A one-off look at any two teams for the Ask the model page. Nothing is saved, locked or graded and no odds are ever made up.
    odds = (home, draw, away) decimal prices the person typed (or the game's own prices); over_under = (over 2.5, under 2.5) prices."""
    lg = league or _team_league(conn, home) or _team_league(conn, away)
    notes, seen = [], {}
    for t in (home, away):
        seen[t] = conn.execute("SELECT COUNT(*) FROM matches WHERE home=? OR away=?", (t, t)).fetchone()[0]
        if not seen[t]:
            notes.append(f"No past matches on record for {t}.")
    row = {"date": day, "time": "", "league": lg or "", "home": home, "away": away, "rest_h": None, "rest_a": None, "signals": None, "cards_mean": None,
           "breakdown": [], "mode": "none", "notes": notes, "history": seen, "m_h": None, "m_d": None, "m_a": None, "p_h": None, "p_d": None, "p_a": None,
           "lines": None, "move": None, "ai": None, "rev": None}
    history = _history(conn, lg, day) if lg else None
    model = None
    if history is not None and len(history) and seen[home] and seen[away]:
        model = DixonColes().fit(history, as_of=pd.Timestamp(day), half_life_days=feedback.half_life(conn), ridge=ridge_for(len(history)))
        if home not in model.index or away not in model.index:
            model = None
    if lg and seen[home] and seen[away] and not model:
        notes.append("The model has not seen one of these teams in that league yet, so there is no app estimate.")
    grid = model.score_grid(home, away) if model else None
    mk = markets(grid) if model else None
    if mk:
        row["p_h"], row["p_d"], row["p_a"] = mk["h"], mk["d"], mk["a"]
    if odds and all(o and o > 1 for o in odds):
        row["m_h"], row["m_d"], row["m_a"] = shin(*odds)
    cards = cards_team = corners_team = None
    if lg and seen[home] and seen[away]:
        full = pd.read_sql_query("SELECT * FROM matches WHERE league = ? AND date < ?", conn, params=(lg, day), parse_dates=["date"])
        if len(full):
            logs, when = signals.Logs(full), pd.Timestamp(day)
            cards, cards_team = signals.cards_mean(logs, home, away, when), signals.cards_team_means(logs, home, away, when)
            corners_team = signals.corners_team_means(logs, home, away, when)
            row["cards_mean"] = cards
    base_mkt = (row["m_h"], row["m_d"], row["m_a"]) if row["m_h"] is not None else None
    ou = mymodel.over_chance(*over_under) if over_under and all(over_under) else None
    if grid is None and base_mkt is None:
        notes.append("Nothing to go on: no past matches for the pair and no odds typed in.")
        return row
    mode = _my_mode(conn)
    w = MODE_W[mode] if MODE_W[mode] is not None else (1.0 if not switches.on(conn, "appweight") else 1.0 - stack.app_weight_for(row.get("league"), stack.league_weights(conn), stack.model_weight(conn)[0]))
    w = w if grid is not None else 1.0
    row["mode"] = "mine" if (grid is not None and base_mkt is not None) else "market" if base_mkt is not None else "app"
    row["breakdown"] = mymodel.breakdown(grid, half_share(conn), base_mkt, ou if (w > 0 and switches.on(conn, "goalanchor")) else None, cards, w, cards_team, corners_team)
    return row
