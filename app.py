"""ScoreSense (working name): football predictions. Run with:  streamlit run app.py"""
import os
import signal
from datetime import date

import pandas as pd
import streamlit as st

from scoresense.db import connect, init_schema
from scoresense.context import team_profile
from scoresense.fixtures import fixture_rows, sort_rows, team_form
from scoresense.loader import refresh

LEAGUES = {"E0": "England · Premier League", "SP1": "Spain · La Liga",
           "D1": "Germany · Bundesliga", "I1": "Italy · Serie A"}
DISCLAIMER = "Predictions are statistical estimates, never guarantees. Adults 18+. Please gamble responsibly."
DB_PATH = os.environ.get("SCORESENSE_DB", "scoresense.db")

st.set_page_config(page_title="ScoreSense", layout="wide")
st.markdown("""<style>
.bar{display:flex;height:22px;border-radius:5px;overflow:hidden;font-size:11px;font-weight:700}
.bar div{display:flex;align-items:center;justify-content:center;color:#141414}
.h{background:#ffd400}.d{background:#8c8c8c}.a{background:#e6e6e6}
.mut{color:#a0a0a0;font-size:12px}.pos{color:#ffd400;font-weight:700}.neg{color:#c8c8c8;font-weight:700}
.mt{width:100%;border-collapse:collapse;font-size:13px}
.mt th{color:#a0a0a0;font-weight:600;text-align:center;padding:4px 6px;border-bottom:1px solid #3a3a3a}
.mt td{text-align:center;padding:6px;border-bottom:1px solid #2a2a2a;vertical-align:middle}
.mt td:nth-child(2),.mt th:nth-child(2){text-align:left}
.mt td.top{background:#ffd400;color:#141414;font-weight:700;border-radius:4px}
.chip{display:inline-block;width:22px;height:22px;border-radius:5px;text-align:center;line-height:22px;
 font-weight:700;font-size:11px;margin-right:3px;color:#141414}
.W{background:#ffd400}.D{background:#8c8c8c}.L{background:#e5534b}
</style>""", unsafe_allow_html=True)


def pct(x):
    return "–" if x is None else f"{x * 100:.0f}%"


def bar(p_h, p_d, p_a):
    if p_h is None:
        return '<span class="mut">No model data yet. Press Refresh data.</span>'
    return (f'<div class="bar"><div class="h" style="width:{p_h * 100:.0f}%">{pct(p_h)}</div>'
            f'<div class="d" style="width:{p_d * 100:.0f}%">{pct(p_d)}</div>'
            f'<div class="a" style="width:{p_a * 100:.0f}%">{pct(p_a)}</div></div>')


def gap_text(gap):
    if gap is None:
        return '<span class="mut">no market odds</span>'
    return f'<span class="{"pos" if gap >= 0 else "neg"}">{gap:+.0f} pts vs market</span>'


def tag(pos, rest):
    """Small note beside a team name: table position and days of rest."""
    bits = ([f"#{pos}"] if pos else []) + ([f"{rest}d rest"] if rest is not None else [])
    return " · ".join(bits)


def chips(form):
    return "".join(f'<span class="chip {c}">{c}</span>' for c in form) or '<span class="mut">no games</span>'


conn = connect(DB_PATH)
init_schema(conn)
today = date.today().isoformat()

left, mid, right = st.columns([6, 1, 1])
left.markdown("## Score**Sense** <span class='mut'>working name</span>", unsafe_allow_html=True)
if mid.button("Quit"):  # stops the app's background server, so it can be closed like any Mac app
    st.write("ScoreSense stopped. You can close this tab.")
    os.kill(os.getpid(), signal.SIGTERM)
if right.button("Refresh data ⟳"):
    with st.spinner("Downloading..."):
        report = refresh(conn)
    st.session_state.pop("rows", None)
    st.success(f"Refresh done. {report.rows_added} new rows.")
    if report.unknown_names:
        st.warning("Team names not matched with any past match: " + ", ".join(report.unknown_names))
    for err in report.errors:
        st.error(err)

if "rows" not in st.session_state:
    st.session_state.rows = fixture_rows(conn, today)
rows = st.session_state.rows

if not rows:
    st.info("No upcoming fixtures yet. Press Refresh data (needs internet).")

COLS = [("1", "h"), ("X", "d"), ("2", "a"), ("1X", "dc_1x"), ("12", "dc_12"), ("X2", "dc_x2"),
        ("DNB 1", "dnb_h"), ("DNB 2", "dnb_a"), ("O2.5", "over25"), ("BTTS", "btts")]


def match_row(r):
    """One table row: time, teams, every market chance, and the gap on the model's top pick."""
    mk = r["markets"]
    warn = " ⚠" if r["unseen"] else ""
    teams = (f"<b>{r['home']}</b>{warn} <span class='mut'>{tag(r['pos_h'], r['rest_h'])}</span><br>"
             f"<b>{r['away']}</b> <span class='mut'>{tag(r['pos_a'], r['rest_a'])}</span>")
    cells = f"<td class='mut'>{r['date'][5:]}<br>{r['time']}<br>{r['league']}</td><td>{teams}</td>"
    if mk is None:
        return f"<tr>{cells}<td colspan='{len(COLS) + 1}' class='mut'>No model data yet. Press Refresh data.</td></tr>"
    best = r["top"]  # the model's top of 1 / X / 2
    for label, key in COLS:
        cells += f"<td class='{'top' if key == best else ''}'>{pct(mk[key])}</td>"
    gap = r["gap_top"]
    cells += f"<td>{'<span class=mut>no odds</span>' if gap is None else gap_text(gap)}</td>"
    return f"<tr>{cells}</tr>"


SORTS = {"Kick-off time": "time", "Top pick chance": "top", "Top pick vs market": "gap",
         "Home win": "h", "Draw": "d", "Away win": "a", "Over 2.5 goals": "over25", "Both teams score": "btts"}
c1, c2 = st.columns([2, 2])
sort_by = SORTS[c1.selectbox("Sort by (biggest first)", list(SORTS))]
grouped = c2.toggle("Group by league", value=True)


def show(title, league_rows):
    st.subheader(title)
    head = "".join(f"<th>{label}</th>" for label, _ in COLS)
    st.markdown(f"<table class='mt'><tr><th>When</th><th>Match</th>{head}<th>Top pick vs market</th></tr>"
                + "".join(match_row(r) for r in league_rows) + "</table>", unsafe_allow_html=True)
    if any(r["unseen"] for r in league_rows):
        st.caption("⚠ No history for a team in that match: starting estimate only. Check the spelling or press Refresh data.")


if grouped:
    for code in LEAGUES:
        league_rows = sort_rows([r for r in rows if r["league"] == code], sort_by)
        if league_rows:
            show(LEAGUES[code], league_rows)
elif rows:
    show("All leagues", sort_rows(rows, sort_by))

st.caption("1 home win · X draw · 2 away win · 1X home or draw · 12 either wins · X2 draw or away · "
           "DNB = draw no bet (stake back on a draw) · O2.5 over 2.5 goals · BTTS both teams score. "
           "Yellow = the model's top pick of 1 / X / 2. The gap compares that pick with the bookmaker (margin removed); "
           "the model never sees the odds.")

st.divider()
st.markdown("### Team profile")
names = [r[0] for r in conn.execute("SELECT DISTINCT home FROM matches ORDER BY home")]
if not names:
    st.info("No teams yet. Press Refresh data.")
else:
    start = names.index(rows[0]["home"]) if rows and rows[0]["home"] in names else 0
    team = st.selectbox("Team", names, index=start)
    p = team_profile(conn, team, today)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("League position", f"#{p['pos']}" if p["pos"] else "–")
    k2.metric("Points / played", f"{p['pts']} / {p['played']}" if p["pos"] else "–")
    k3.metric("Goal difference", f"{p['gd']:+d}" if p["gd"] is not None else "–")
    k4.metric("Days since last game", p["rest_days"] if p["rest_days"] is not None else "–")
    st.markdown(f"Last 5: {chips(p['form'])}", unsafe_allow_html=True)
    split = pd.DataFrame([{"": s.title(), "W": p[s]["w"], "D": p[s]["d"], "L": p[s]["l"],
                           "Goals for": p[s]["gf"], "Goals against": p[s]["ga"]} for s in ("home", "away")]).set_index("")
    st.dataframe(split, width="stretch")
    if p["next"]:
        st.markdown("**Next games**")
        for g in p["next"]:
            st.markdown(f"{g['date']} {g['time']} · {'vs' if g['home'] else 'at'} {g['opponent']}")
    else:
        st.caption("No upcoming games in the data we hold. Injuries, lineups and news arrive in the next step.")

st.divider()
st.caption(DISCLAIMER)
