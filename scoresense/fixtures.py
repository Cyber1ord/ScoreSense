"""Turns upcoming fixtures into rows the screen can show: model chance beside market odds."""
from collections import Counter
from datetime import datetime

import pandas as pd

from scoresense.backtest import shin
from scoresense.context import league_table, rest_days, spellings, team_form  # noqa: F401 (team_form is re-exported)
from scoresense import cupline, divisions, housekeeping, kickoff, switches, apifootball, dataquality, matchintel, lock, stack, elo as elomod, extlines, feedback, fpl as fplmod, mymodel, residual, risk, signals, trained, vitibet
from scoresense.form import Form
from scoresense.model import DixonColes, explain, markets, top_scores
from scoresense.outlook import half_share

LOOKAHEAD_DAYS = 31        # games further off have no price and squads will change: working them out only made every rebuild slow (2,042 games -> about 800)
MODEL_VERSION = "dc-v3"   # v3: Dixon-Coles corrected by the trained goal model, which also reads the closing prices of past games (trained.py)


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
    last = (pd.Timestamp(today) + pd.Timedelta(days=LOOKAHEAD_DAYS)).date().isoformat()
    fixtures = conn.execute("SELECT * FROM fixtures WHERE date BETWEEN ? AND ? ORDER BY date, time, league", (today, last)).fetchall()
    models = {}
    hl = feedback.half_life(conn)
    histories = {}
    # a cup's own few results say little about its clubs, so a tie is forecast from the closing prices of all their past games
    cups = cupline.build(conn, today) if any(divisions.is_cup(f["league"]) for f in fixtures) else None
    ties = {(f["date"], f["home"], f["away"]): cups.predict(f["league"], f["home"], f["away"]) for f in fixtures if divisions.is_cup(f["league"])}
    own = {f["league"] for f in fixtures if not ties.get((f["date"], f["home"], f["away"]))}      # the leagues that need a model of their own
    for league in {f["league"] for f in fixtures}:
        history = histories[league] = _history(conn, league, today)
        models[league] = DixonColes().fit(history, as_of=pd.Timestamp(today), half_life_days=hl, ridge=ridge_for(len(history))) if league in own and len(history) else None

    dq_ctx = dataquality.context(conn, today)
    league_n = matchintel.league_history(conn)
    recent = {}
    for league in models:
        h = histories[league]
        cut = pd.Timestamp(today) - pd.Timedelta(days=365)
        h = h[h["date"] >= cut]
        recent[league] = pd.concat([h["home"], h["away"]]).value_counts().to_dict()
    tables = {lg: league_table(conn, lg, today) for lg in models}
    tables = {lg: {} if divisions.is_cup(lg) and max((x["played"] for x in t), default=0) < 3 else {x["team"]: x["pos"] for x in t} for lg, t in tables.items()}      # a knockout round has no table
    same, year_ago = spellings(conn), (pd.Timestamp(today) - pd.Timedelta(days=365)).date().isoformat()
    games_of = Counter(t for r in conn.execute("SELECT home, away FROM matches WHERE date>=? AND date<?", (year_ago, today)) for t in r) if cups else {}      # for the cup ties: league and cup games
    sig = {}     # per league: every game's facts for cards and corners, and the form the trained goal model reads (built once)
    for league in models:
        full = pd.read_sql_query("SELECT * FROM matches WHERE league = ? AND date < ?", conn, params=(league, today), parse_dates=["date"])
        sig[league] = (signals.Logs(full), Form(full)) if len(full) else None
    rows = []
    extlines.ensure(conn)
    ext_w = extlines.scoreboard(conn)     # outside sources only count once their own record has earned it
    share, levels = half_share(conn), signals.corner_levels(conn, today)
    elo_state = None   # club Elo ratings, built only if a game has no model (European cup nights)
    mode = _my_mode(conn)
    w_mkt = MODE_W[mode]
    clock = kickoff.clock(today)
    sw_anchor, sw_out = (switches.on(conn, k) for k in ("goalanchor", "outside"))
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
            w_mkt = 1.0 - stack.app_weight_for(divisions.CUPS if divisions.is_cup(f["league"]) else f["league"], lw, gw0)
        row = {k: f[k] for k in ("date", "time", "league", "home", "away")}
        tie = ties.get((f["date"], f["home"], f["away"]))
        model = None if tie else models[f["league"]]
        grid, kh, ka = (model.score_grid(f["home"], f["away"]) if model else None), 1.0, 1.0
        ai_news = apifootball.news_for(conn, f["date"], f["home"], f["away"])      # saved injury lists: shown and used for risk, never moves the chances
        row["signals"] = None
        row["cards_mean"] = None
        cards = cards_team = corners_team = logs = None
        if (model or tie) and sig.get(f["league"]):
            logs, form = sig[f["league"]]
            when = pd.Timestamp(f["date"])
            if model:
                grid, kh, ka = trained.forecast(model, form, when, f["home"], f["away"])
                row["signals"] = {"scale_h": kh, "scale_a": ka}
            cards = signals.cards_mean(logs, f["home"], f["away"], when)
            cards_team = signals.cards_team_means(logs, f["home"], f["away"], when)
            row["cards_mean"] = cards
        row["xdiv"] = None
        if tie:
            grid = cupline.grid(tie)
            row["xdiv"] = {"label": divisions.label(tie["leagues"]), "leagues": tie["leagues"], "home": tie["home"], "away": tie["away"], "scores": top_scores(grid)}
        mk = markets(grid) if (model or tie) else None
        row["markets"] = mk
        row["elo"] = None
        if mk is None:
            if elo_state is None:
                elo_state = elomod.ratings(conn, today)
            rat, names = elo_state
            eh, ea = names.canon(f["home"]), names.canon(f["away"])
            if eh in rat and ea in rat:
                ph, pdr, pa = elomod.outcome_probs(rat[eh], rat[ea])
                row["elo"] = {"h": ph, "d": pdr, "a": pa}
        row["explain"] = explain(model, f["home"], f["away"], kh, ka, grid) if model else None
        row["recent_h"], row["recent_a"] = (sum(games_of[n] for n in same.get(t, (t,))) if tie else recent.get(f["league"], {}).get(t, 0) for t in (f["home"], f["away"]))   # games in the last year
        row["rest_h"], row["rest_a"] = rest_days(conn, f["home"], f["date"], same), rest_days(conn, f["away"], f["date"], same)
        row["pos_h"], row["pos_a"] = tables[f["league"]].get(f["home"]), tables[f["league"]].get(f["away"])
        row["pos_n"] = len(tables[f["league"]])      # teams in that table, so the app can mark the bottom three
        # teams the model has never seen get a starting estimate; a misspelt name looks the same
        row["unseen"] = tie["new"] if tie else [t for t in (f["home"], f["away"]) if t not in model.index] if model else []
        row["p_h"], row["p_d"], row["p_a"] = (mk["h"], mk["d"], mk["a"]) if mk else (None, None, None)
        row["odds"] = ({"h": f["odds_h"], "d": f["odds_d"], "a": f["odds_a"]}
                       if all(f[k] is not None for k in ("odds_h", "odds_d", "odds_a")) else None)
        fb = conn.execute("SELECT b.* FROM fixture_best b LEFT JOIN fixture_best_seen s ON s.date=b.date AND s.home=b.home AND s.away=b.away WHERE b.date=? AND b.home=? AND b.away=? "
                          "AND s.seen >= ?", (f["date"], f["home"], f["away"], (pd.Timestamp(today) - pd.Timedelta(days=1)).date().isoformat())).fetchone()      # an old best price is not an offer
        bk = (fb["best_bk"] or "").split("|") if fb else []
        row["best"] = {k: (fb[f"best_{k}"], bk[i] if i < len(bk) else "") for i, k in enumerate("hda") if fb[f"best_{k}"]} if fb else {}
        row["market_src"] = "Bookmaker"
        row["m_pure"] = None
        if row["odds"]:
            row["m_h"], row["m_d"], row["m_a"] = shin(f["odds_h"], f["odds_d"], f["odds_a"])   # Shin: fairer to long shots than even scaling
            row["m_pure"] = (row["m_h"], row["m_d"], row["m_a"])        # the plain bookmaker line: this is what the saved Market benchmark records
            pin = extlines.sharp(conn, f["date"], f["home"], f["away"], row["m_pure"], today) if sw_out else None         # Pinnacle is the sharpest price: it leads when we have it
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
        ou = conn.execute("SELECT over_odds, under_odds FROM fixture_ou WHERE date=? AND home=? AND away=?", (f["date"], f["home"], f["away"])).fetchone()
        row["over25_mkt"] = mymodel.over_chance(ou["over_odds"], ou["under_odds"]) if ou else None
        ou_in = row["over25_mkt"] if (w_row > 0 and sw_anchor) else None      # "own" mode: the app does not borrow the bookmaker's goals line either
        row["mine"] = mymodel.options(grid, share, base_mkt if has_mkt else None, ou_in, w_row)   # his kinds of pick, with chances
        row["blend"], row["blend_w"] = mymodel.blend_hda(grid, base_mkt if has_mkt else None, w_row)   # the chances My model really uses
        goals = mymodel.goal_means(grid, base_mkt if has_mkt else None, ou_in, w_row)
        if logs:                                                            # who should be ahead, and by how much, says as much about corners as the clubs' own past
            corners_team = signals.corners_team_means(logs, f["home"], f["away"], when, levels.get(f["league"]), goals)
        row["breakdown"] = mymodel.breakdown(grid, share, base_mkt if has_mkt else None, ou_in, cards, w_row, cards_team, corners_team, trained=True)   # the expanded My model view
        row["means"] = {"goals": goals, "corners": corners_team, "cards": cards_team}       # what that view is made of: the simulator plays these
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
        elif mk and not row["unseen"] and housekeeping.recordable(f["date"], today):   # no unknown teams, near enough to grade, and nothing is saved after kick-off
            _save_prediction_once(conn, row, again=feedback.first_price(conn, row))
            feedback.save_market(conn, row)
            feedback.save_goals(conn, row, grid)
            lock.apply(conn, row)       # keep the first prediction, add a revision only when something real changed
        else:
            row["rev"] = None
        rows.append(row)
    conn.commit()
    return rows


MODE_W = {"learned": None, "market": 1.0}      # learned: weight comes from stack.model_weight      # how much My model leans on the bookmaker's price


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


def _save_prediction_once(conn, row: dict, again=False) -> None:
    """Keep a record made BEFORE kickoff, so the track record can be honest later. again=True: the bookmaker price has just appeared for a game that
    was recorded without one, so both lines are recorded together, as they stand at the same moment."""
    if again:
        conn.execute("DELETE FROM predictions WHERE fixture_date=? AND home=? AND away=?", (row["date"], row["home"], row["away"]))
    seen = conn.execute("SELECT 1 FROM predictions WHERE fixture_date=? AND home=? AND away=?",
                        (row["date"], row["home"], row["away"])).fetchone()       # any version: a game is graded once, on the first forecast it was given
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
           "lines": None, "move": None, "ai": None, "rev": None, "means": {"goals": None, "corners": None, "cards": None}}
    history = _history(conn, lg, day) if lg else None
    model = None
    if history is not None and len(history) and seen[home] and seen[away]:
        model = DixonColes().fit(history, as_of=pd.Timestamp(day), half_life_days=feedback.half_life(conn), ridge=ridge_for(len(history)))
        if home not in model.index or away not in model.index:
            model = None
    tie = None
    if seen[home] and seen[away] and (not model or divisions.is_cup(lg)):       # clubs that share no league: the scale the cup ties use
        tie = cupline.build(conn, day).predict(lg if divisions.is_cup(lg) else cupline.FRIENDLY, home, away)
        if tie:
            model = None
            notes.append("These two are not in one league, so both are weighed on one scale: the closing prices of their past games."
                         + (f" There are none for {' and '.join(tie['new'])} yet, so treat this as a rough guess." if tie["new"] else ""))
        elif not model:
            notes.append("The model has not seen one of these teams in that league yet, so there is no app estimate.")
    full = pd.read_sql_query("SELECT * FROM matches WHERE league = ? AND date < ?", conn, params=(lg, day), parse_dates=["date"]) if model else None
    grid = None
    if model:
        grid = trained.forecast(model, Form(full), pd.Timestamp(day), home, away)[0]
    elif tie:
        grid = cupline.grid(tie)
    mk = markets(grid) if grid is not None else None
    if mk:
        row["p_h"], row["p_d"], row["p_a"] = mk["h"], mk["d"], mk["a"]
    if odds and all(o and o > 1 for o in odds):
        row["m_h"], row["m_d"], row["m_a"] = shin(*odds)
    cards = cards_team = corners_team = None
    if model:
        logs, when = signals.Logs(full), pd.Timestamp(day)
        cards, cards_team = signals.cards_mean(logs, home, away, when), signals.cards_team_means(logs, home, away, when)
        row["cards_mean"] = cards
    base_mkt = (row["m_h"], row["m_d"], row["m_a"]) if row["m_h"] is not None else None
    ou = mymodel.over_chance(*over_under) if over_under and all(over_under) else None
    if grid is None and base_mkt is None:
        notes.append("Nothing to go on: no past matches for the pair and no odds typed in.")
        return row
    mode = _my_mode(conn)
    w = MODE_W[mode] if MODE_W[mode] is not None else (1.0 if not switches.on(conn, "appweight") else 1.0 - stack.app_weight_for(divisions.CUPS if tie else row.get("league"), stack.league_weights(conn), stack.model_weight(conn)[0]))
    w = w if grid is not None else 1.0
    row["mode"] = "mine" if (grid is not None and base_mkt is not None) else "market" if base_mkt is not None else "app"
    ou = ou if w > 0 and switches.on(conn, "goalanchor") else None
    goals = mymodel.goal_means(grid, base_mkt, ou, w)
    if model:
        corners_team = signals.corners_team_means(logs, home, away, when, signals.corner_levels(conn, day).get(lg), goals)
    row["breakdown"] = mymodel.breakdown(grid, half_share(conn), base_mkt, ou, cards, w, cards_team, corners_team, trained=True)
    row["means"] = {"goals": goals, "corners": corners_team, "cards": cards_team}
    return row
