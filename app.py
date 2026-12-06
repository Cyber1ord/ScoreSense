"""ScoreSense (working name): football predictions. Run with:  streamlit run app.py"""
import os
from datetime import date

import pandas as pd
import streamlit as st

from scoresense.db import connect, init_schema
from scoresense.context import team_profile
from scoresense.fixtures import fixture_rows, team_form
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

left, right = st.columns([5, 1])
left.markdown("## Score**Sense** <span class='mut'>working name</span>", unsafe_allow_html=True)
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

for code in LEAGUES:
    league_rows = [r for r in rows if r["league"] == code]
    if not league_rows:
        continue
    st.subheader(LEAGUES[code])
    for r in league_rows:
        c_time, c_match, c_bar, c_mkt = st.columns([1.2, 3, 4, 3])
        c_time.markdown(f"<span class='mut'>{r['date']}<br>{r['time']}</span>", unsafe_allow_html=True)
        c_match.markdown(f"**{r['home']}** <span class='mut'>{tag(r['pos_h'], r['rest_h'])}</span>"
                         f"<br>**{r['away']}** <span class='mut'>{tag(r['pos_a'], r['rest_a'])}</span>",
                         unsafe_allow_html=True)
        note = (f"<br><span class='neg'>No history for {', '.join(r['unseen'])}: starting estimate. "
                f"Check the spelling or press Refresh data.</span>") if r["unseen"] else ""
        c_bar.markdown(bar(r["p_h"], r["p_d"], r["p_a"]) + note, unsafe_allow_html=True)
        if r["m_h"] is None:
            c_mkt.markdown("<span class='mut'>no market odds</span>", unsafe_allow_html=True)
        else:  # no gap when the league has no model data yet
            c_mkt.markdown(f"<span class='mut'>Market: {pct(r['m_h'])} home</span><br>"
                           f"{gap_text(r['gap_h']) if r['gap_h'] is not None else ''}", unsafe_allow_html=True)

if rows:
    st.divider()
    pick = st.selectbox("Open a match", range(len(rows)),
                        format_func=lambda i: f"{rows[i]['home']} v {rows[i]['away']}  ({rows[i]['date']})")
    r = rows[pick]
    st.markdown(f"### {r['home']} vs {r['away']}")
    if r["markets"] is None:
        st.info("No history for this league yet. Press Refresh data.")
    else:
        mk = r["markets"]
        have = r["m_h"] is not None
        mh, md, ma = (r["m_h"], r["m_d"], r["m_a"]) if have else (None, None, None)
        table = [  # label, model, market (market only exists for the 1X2 family)
            ("Home win", mk["h"], mh), ("Draw", mk["d"], md), ("Away win", mk["a"], ma),
            ("Home or draw", mk["dc_1x"], mh + md if have else None),
            ("Draw or away", mk["dc_x2"], md + ma if have else None),
            ("Either team wins", mk["dc_12"], mh + ma if have else None),
            ("Draw no bet · home", mk["dnb_h"], mh / (mh + ma) if have else None),
            ("Draw no bet · away", mk["dnb_a"], ma / (mh + ma) if have else None),
            ("Over 2.5 goals", mk["over25"], None), ("Both teams score", mk["btts"], None),
        ]
        st.dataframe(pd.DataFrame(
            [{"Market": n, "Model": pct(m), "Bookmaker": pct(b),
              "Gap (pts)": "–" if b is None else f"{(m - b) * 100:+.0f}"} for n, m, b in table]).set_index("Market"),
            width="stretch")
        st.caption("Bookmaker chances have their margin removed. They sit beside the model and are never used by it.")
    f1, f2 = st.columns(2)
    f1.markdown(f"**{r['home']}** last 5<br>{chips(team_form(conn, r['home'], today))}", unsafe_allow_html=True)
    f2.markdown(f"**{r['away']}** last 5<br>{chips(team_form(conn, r['away'], today))}", unsafe_allow_html=True)

st.divider()
st.markdown("### Team profile")
names = [r[0] for r in conn.execute("SELECT DISTINCT home FROM matches ORDER BY home")]
if not names:
    st.info("No teams yet. Press Refresh data.")
else:
    start = names.index(rows[pick]["home"]) if rows and rows[pick]["home"] in names else 0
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
