"""ProofPick screen as plain HTML served from this computer only (no browser engine tricks, no Streamlit)."""
import hmac
import inspect
import json
import threading
import time
from datetime import date, datetime, timedelta
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, parse_qsl, urlencode, urlparse

from scoresense import applock, context, logo
from scoresense.context import league_table, team_profile, team_form
from scoresense.db import connect, init_schema
from scoresense.fixtures import fixture_rows, ask_row
from scoresense.loader import LEAGUE_NAMES, _http_get, refresh, run_mood
from scoresense import housekeeping, ticketbook, statusbar, switches, slip as slip_mod, ledger, oddshist, snapshot, bbmarkets, extlines, lock, names as teamnames, version, agree, style, bball, feedback, fpl, learn, modelreport, mymodel, mypicks, slipocr, slipread, track, vitibet
from scoresense.slip import SOURCES, build_slip, PERIODS, period_span, football_candidates, count_build, ICON
import os

from scoresense import apifootball, backup, bbinjuries, dataquality, divisions, pricecheck, confidence, gradelog, onepick, smallleagues, sporty, widgetfeed, pricelog, shufflelog, simpage
from scoresense.sources import get_setting, set_setting, KINDS, add_alias, add_source, delete_source, load_sources, probe, set_enabled

LEAGUES = LEAGUE_NAMES
from scoresense import search as search_mod
DISCLAIMER = "Predictions are statistical estimates, never guarantees. Adults 18+. Please gamble responsibly."
MAX_DAY_TABS = 400


def league_name(code):
    if code.startswith("EX:"):
        from scoresense.espnleagues import league_label
        return league_label(code)
    if code.startswith("VB:"):
        return code[3:].replace(": ", " · ", 1)   # Vitibet writes "Poland: Ekstraklasa"
    return LEAGUES.get(code) or (code[3:] if code.startswith("OA:") else code)


BB_COUNTRY = {"NBA": "USA", "WNBA": "USA", "NCAA": "USA", "EuroLeague": "Europe", "EuroCup": "Europe"}


def country_of(code):
    """The country a league code belongs to, for grouping games. European cups are 'Europe'."""
    if code in BB_COUNTRY:
        return BB_COUNTRY[code]
    if code.startswith("OA:"):
        return "Europe" if "UEFA" in code else code[3:]
    name = league_name(code)
    return name.split(" · ")[0] if " · " in name else "Other"


def bb_country(league):
    if league in BB_COUNTRY:
        return BB_COUNTRY[league]
    for sep in (" · ", ": ", " - "):
        if sep in (league or ""):
            return league.split(sep)[0]
    return league or "Other"


def country_groups(items, inner_of, opened=lambda c, group: False, controls=True):
    """items = [(country, anything)], inner_of(group) -> html. One collapsible block per country, with its game count, alphabetical.
    Also the Expand all / Collapse all buttons."""
    by = {}
    for ctry, it in items:
        by.setdefault(ctry, []).append(it)
    if not by:
        return ""
    ctl = ("<div class='row' style='gap:8px;margin:6px 0'>"
           "<button type='button' onclick=\"document.querySelectorAll('details.cg').forEach(function(d){d.open=true})\">Expand all</button>"
           "<button type='button' onclick=\"document.querySelectorAll('details.cg').forEach(function(d){d.open=false})\">Collapse all</button></div>")
    html = "".join(f"<details class='cg'{' open' if opened(c_, g) else ''}><summary><b>{escape(c_)}</b><span class='mut'> · {len(g)} game{'s' if len(g) != 1 else ''}</span></summary>{inner_of(g)}</details>"
                   for c_, g in sorted(by.items(), key=lambda kv: (kv[0] == "Other", kv[0])))
    return (ctl if controls else "") + html


def finished_scores(conn, rows, day):
    """{(date, home, away): (home goals, away goals)} for the listed games that have a saved result. Only games dated today or earlier can have one."""
    out = {}
    for r in rows:
        if r["date"] > day:
            continue
        m = conn.execute("SELECT hg, ag FROM matches WHERE date=? AND home=? AND away=? AND hg IS NOT NULL", (r["date"], r["home"], r["away"])).fetchone()
        if m:
            out[(r["date"], r["home"], r["away"])] = (m[0], m[1])
    return out


def pick_index(r):
    """The result the page favoured for a game: 0 home, 1 draw, 2 away (the market's when it has odds, else the model's), or None."""
    hda = ([r["m_h"], r["m_d"], r["m_a"]] if r.get("m_h") is not None else [r["p_h"], r["p_d"], r["p_a"]] if r.get("p_h") is not None
           else [r["elo"]["h"], r["elo"]["d"], r["elo"]["a"]] if r.get("elo") else None)
    if not hda or hda[0] is None:
        return None
    return max(range(3), key=lambda i: hda[i])


def result_line(r, score):
    """'Final 2-1 · picked Home win · right' for a finished game."""
    hg, ag = score
    won = 0 if hg > ag else 2 if hg < ag else 1
    k = pick_index(r)
    names = ("Home win", "Draw", "Away win")
    tail = "" if k is None else (f" · picked {names[k]} · <b style='color:var(--ok)'>right</b>" if k == won else f" · picked {names[k]} · <b style='color:var(--no)'>wrong</b>")
    mine = ""
    b = r.get("blend")
    if b:      # My model's own top pick, marked came true or missed
        top = max(range(3), key=lambda i: b[i])
        mine = (f" · My model: {names[top]} " + ("<span class='pill ok'>✓ CAME TRUE</span>" if top == won else "<span class='pill no'>✗ MISSED</span>"))
    return f"<div style='font-size:13px;margin:4px 0'><b>Final {hg}-{ag}</b>{tail}{mine}</div>"


def tally(rows, scores):
    """(right, wrong) over the finished games that had a favoured result."""
    right = wrong = 0
    for r in rows:
        sc = scores.get((r["date"], r["home"], r["away"]))
        k = pick_index(r)
        if sc is None or k is None:
            continue
        won = 0 if sc[0] > sc[1] else 2 if sc[0] < sc[1] else 1
        right += k == won
        wrong += k != won
    return right, wrong


def fav_set(conn):
    """{(date, home, away)} of the games the person starred."""
    try:
        return {(r[0], r[1], r[2]) for r in conn.execute("SELECT date, home, away FROM fav_games")}
    except Exception:
        return set()


def star(favs, r_or_key):
    """The tappable star of one game. r_or_key is a (date, home, away) tuple."""
    d, h, a = r_or_key
    on = (d, h, a) in favs
    return (f"<span class='star{' on' if on else ''}' data-d=\"{escape(d)}\" data-h=\"{escape(h)}\" data-a=\"{escape(a)}\" role='button' aria-label='Favourite'>"
            f"{'★' if on else '☆'}</span>")


def kicked_off(date_, time_, day, now_hm=None):
    """True for a game dated today whose kick-off time has passed (so it is under way or finished, with no result saved yet)."""
    if date_ != day or not time_:
        return False
    return time_[:5] <= (now_hm or datetime.now().strftime("%H:%M"))


SG_JS = ("<script>(function(){if(window.__sg)return;window.__sg=1;"
         "function refresh(w){var fo=w.classList.contains('favonly');w.querySelectorAll('.cgf,details.cg').forEach(function(g){"
         "g.style.display=(!fo||g.querySelector('.isfav'))?'':'none';});}"
         "document.addEventListener('click',function(e){var s=e.target.closest&&e.target.closest('.star');"
         "if(s){e.preventDefault();e.stopPropagation();var on=!s.classList.contains('on');s.classList.toggle('on',on);s.textContent=on?'\u2605':'\u2606';"
         "var g=s.closest('.fgame');if(g)g.classList.toggle('isfav',on);var w=s.closest('.sgw');if(w)refresh(w);"
         "var x=new XMLHttpRequest();x.open('POST','/fav');x.setRequestHeader('Content-Type','application/x-www-form-urlencoded');"
         "x.send('d='+encodeURIComponent(s.dataset.d)+'&h='+encodeURIComponent(s.dataset.h)+'&a='+encodeURIComponent(s.dataset.a)+'&on='+(on?1:0));return;}"
         "var b=e.target.closest&&e.target.closest('.sfb');if(!b)return;var w=b.closest('.sgw');"
         "if(b.dataset.k==='fin'){var f=w.querySelector('.sfin');var open=f.style.display==='none';f.style.display=open?'':'none';"
         "b.firstChild.textContent=(open?'Hide':'Show')+' finished';b.classList.toggle('on',open);}"
         "else{w.classList.toggle('favonly');b.classList.toggle('on');refresh(w);}});})();</script>")


def status_groups(up_html, n_up, fin_html, n_fin, right=0, wrong=0, fin_open=False, aw_html="", n_aw=0):
    """One 'Show finished' bar (finished games open above the rest), a 'Kicked off, awaiting result' group, then the upcoming games, and a Favourites filter."""
    if not (n_up or n_fin or n_aw):
        return ""
    plural = lambda n: f"{n} game{'s' if n != 1 else ''}"
    fbtn = (f"<button type='button' class='sfb{' on' if fin_open else ''}' data-k='fin'><span>{'Hide' if fin_open else 'Show'} finished</span> ({n_fin})</button>" if n_fin else "")
    bar = f"<div class='sfbar'>{fbtn}<button type='button' class='sfb' data-k='fav'><span>★ Favourites</span></button></div>"
    out = f"<div class='sgw'>{bar}"
    if n_fin:
        score = f" · {right} right, {wrong} wrong" if right + wrong else ""
        out += (f"<div class='sfin' style='display:{'' if fin_open else 'none'}'><div class='sgh'><b>Finished</b><span class='mut'> · {plural(n_fin)}{score}</span></div>{fin_html}</div>")
    if n_aw:
        out += f"<div class='sgh'><b>Kicked off, awaiting result</b><span class='mut'> · {plural(n_aw)}</span></div>{aw_html}"
    if n_up:
        out += f"<div class='sgh'><b>Upcoming</b><span class='mut'> · {plural(n_up)}</span></div>{up_html}"
    if n_aw:      # games have kicked off with no score yet: ask the app, quietly, to look for it (the server allows one check per 10 minutes)
        out += ("<script>(function(){function c(){fetch('/recheck',{method:'POST'}).then(function(r){return r.text();}).then(function(t){"
                "if(t==='started'){setTimeout(function(){location.reload();},45000);}}).catch(function(){});}setTimeout(c,3000);setInterval(c,600000);})();</script>")
    return out + "</div>" + SG_JS


def enough_data(r):
    """Enough to decide on: a bookmaker price, or the app's own model knowing both teams."""
    return r.get("m_h") is not None or bool(r.get("markets") and not r.get("unseen"))


def _float(text):
    try:
        return float(str(text).replace(",", "."))
    except ValueError:
        return None


def counter_card(n, groups, extra=""):
    return (f"<div class='card' style='margin:12px 0'><b style='font-size:30px'>{n}</b> <b>game{'s' if n != 1 else ''} predicted</b>"
            f"<div class='mut'>in {groups} {'country' if groups == 1 else 'countries'}{extra}</div></div>")


PICK_NAME = {"h": "Home win", "d": "Draw", "a": "Away win"}
PICK_SHORT = {"h": "Home", "d": "Draw", "a": "Away"}
SOURCE_NAME = SOURCES
# Full menu (desktop side bar and the More page), grouped.
def tpos(pos, n):
    """League table place as a small badge beside a team: green in the top 4, red in the bottom 3 (only in a table of 10+ teams)."""
    if not pos:
        return ""
    cls = " top" if pos <= 4 else " bot" if (n or 0) >= 10 and pos > n - 3 else ""
    return f"<span class='tpos{cls}' title='Place in the league table'>#{pos}</span>"


NAV = [("/", "My model", None), ("/fixtures", "Matches", "Football"), ("/tables", "Tables", None), ("/sim", "Simulator", None),
       ("/basketball", "Basketball", "Basketball"),
       ("/single", "Single pick", "My slips"), ("/slip", "Slip builder", None), ("/results", "Results", None), ("/scorecard", "Scorecard", None), ("/sporty", "SportyBet prices", None), ("/modeltest", "Model test", None),
       ("/modelreport", "Model report", "App"), ("/browser", "Browser", None), ("/mypicks", "My picks", None), ("/tickets", "Ticket totals", None), ("/how", "How it works", None), ("/settings", "Settings", None)]
ICONS = {"/": "🎯", "/fixtures": "⚽", "/tables": "📊", "/sim": "🎮", "/team": "👥", "/ask": "💬", "/basketball": "🏀", "/single": "⭐", "/slip": "🧾", "/results": "✅", "/scorecard": "📋", "/sporty": "💲", "/modeltest": "⚖",
         "/modelreport": "🧪", "/browser": "🌐", "/mypicks": "📌", "/tickets": "💰", "/how": "❓", "/settings": "⚙"}
CSS = """
:root,body.yellow{--bg:#161616;--panel:#1c1c1c;--card:#1f1f1f;--chip:#262626;--line:#303030;--acc:#ffd400;--on:#141414;--mut:#a8a8a8;--accbg:#2b2700;--accbd:#5a4f00;--ok:#4ade80;--okbg:#1d3a28;--no:#fb923c;--nobg:#3d2a17}
body.green{--bg:#0e1a13;--panel:#12221a;--card:#16261c;--chip:#20352a;--line:#254032;--acc:#1fd36e;--on:#07140c;--mut:#9db3a5;--accbg:#12382a;--accbd:#1c6b44;--ok:#5eead4;--okbg:#12383a;--no:#fb923c;--nobg:#3a2a18}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:#eee;font:15px -apple-system,Roboto,Arial,sans-serif}
a{color:var(--acc);text-decoration:none}
.app{display:flex;min-height:100vh}
nav.side{width:230px;flex:none;background:var(--panel);border-right:1px solid var(--line);padding:18px 12px;position:sticky;top:0;height:100vh;overflow:auto}
.logo{font-size:20px;font-weight:800;padding:0 10px 14px}.logo b{color:var(--acc)}
.grp{color:var(--mut);font-size:11px;letter-spacing:.12em;text-transform:uppercase;padding:14px 10px 6px}
nav.side a.item{display:block;padding:10px 12px;border-radius:10px;color:#cfcfcf;margin:2px 0}
nav.side a.item.on{background:var(--accbg);color:var(--acc);border:1px solid var(--accbd)}
.sgh{margin:14px 0 4px;font-size:15px}.sfbar{display:flex;gap:8px;margin:10px 0 2px}.sfb{flex:1;padding:10px 12px;border-radius:10px;background:var(--chip);border:1px solid var(--line);color:#ddd;font-size:14px;font-weight:700;cursor:pointer}.sfb.on{background:var(--acc);color:var(--on)}
.star{font-size:20px;color:var(--mut);cursor:pointer;padding:0 6px 0 2px;user-select:none}.star.on{color:var(--acc)}
.lgh{display:flex;justify-content:space-between;background:var(--chip);color:var(--mut);font-size:12px;padding:5px 10px;border-radius:8px;margin:8px 0 2px}
.crow{display:flex;align-items:center;gap:8px}.crow .ct{width:42px;font-size:12px;color:var(--mut);flex:none}.crow .cteams{flex:1;min-width:0;font-size:14px;line-height:1.35}.crow .cteams b{color:var(--acc)}.crow .cr{text-align:right;flex:none;min-width:70px}
.cchip{display:inline-block;font-size:11.5px;padding:1px 7px;border-radius:5px;background:var(--accbg);color:var(--acc);margin-bottom:2px}.cchip.g{background:var(--chip);color:var(--mut)}
.csc{font-weight:700;font-size:14px}.cok{font-size:11px;padding:1px 6px;border-radius:5px;background:var(--okbg);color:var(--ok)}.cno{font-size:11px;padding:1px 6px;border-radius:5px;background:var(--nobg);color:var(--no)}
.sg{margin-top:12px;border:1px solid var(--line);border-radius:14px;padding:4px 12px;background:var(--card)}.sg>summary{cursor:pointer;padding:10px 0;font-size:17px;color:var(--fg)}.sg[open]>summary{border-bottom:1px solid var(--line);margin-bottom:6px}
.cg{margin-top:10px;border:1px solid var(--line);border-radius:14px;padding:4px 12px;background:var(--card)}.cg>summary{cursor:pointer;padding:10px 0;font-size:16px}.cg[open]>summary{border-bottom:1px solid var(--line);margin-bottom:6px}
.mm{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px;margin-top:12px}.mm summary{list-style:none;cursor:pointer}.mm summary::-webkit-details-marker{display:none}
.fbar{display:flex;gap:6px;overflow-x:auto;margin:8px 0;padding-bottom:2px}.fb{white-space:nowrap;padding:7px 12px;border-radius:18px;background:var(--chip);border:1px solid var(--line);color:#ddd;font-size:13px;cursor:pointer}.fb.on{background:#f2f2f2;color:var(--on);font-weight:700}.fb b{color:var(--acc)}.fb.on b{color:var(--on)}
.ab{font-size:10.5px;padding:2px 8px;border-radius:9px;margin-left:6px;white-space:nowrap}.ab.rev{background:#1f2f4a;color:#7aa2ff}.revline{font-size:12px;color:#9fc0ff;margin:-3px 0 6px}.ab.differ{background:var(--nobg);color:var(--no)}.ab.agree{background:var(--okbg);color:var(--ok)}
.mm{padding:10px 12px;margin-top:8px}.mm .hda{padding:6px 4px;border-radius:10px}.mm .hda b{font-size:17px}.mm .hdarow{gap:6px}
.mtabs{display:flex;gap:4px;overflow-x:auto;margin:10px 0 6px}.mtabs span{white-space:nowrap;padding:6px 11px;border-radius:14px;background:var(--chip);font-size:12.5px;cursor:pointer}.mtabs .on{background:var(--acc);color:var(--on);font-weight:700}
.mpane{display:none}.mpane.on{display:block}
.pt2{width:100%;border-collapse:separate;border-spacing:0 5px;margin-top:6px}.pt2 th{font-size:11px;color:var(--mut);text-align:center;font-weight:600;overflow:hidden;text-overflow:ellipsis;max-width:90px;white-space:nowrap}
.pt2 td{background:var(--chip);padding:7px 4px;font-size:13px;text-align:center}.pt2 td:first-child{text-align:left;border-radius:10px 0 0 10px;font-size:12.5px;width:34%;padding-left:9px}.pt2 td:last-child{border-radius:0 10px 10px 0}
.pt2 b{font-size:15px}.pt2 b.pos{color:var(--acc)}.pt2 .pl{display:block;margin-top:2px}
.pgrid{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:6px}.po{display:flex;justify-content:space-between;align-items:center;gap:6px;background:var(--chip);border-radius:10px;padding:7px 9px;font-size:13px}.po .addb{margin-top:3px}
.gr{display:inline-block;min-width:18px;text-align:center;border-radius:6px;padding:0 5px;margin-left:5px;font-size:11px;font-weight:800}.gA{background:#1f9d55;color:#fff}.gB{background:#7ccf84;color:#06210f}.gC{background:#e0a93a;color:#2a1c00}.gD{background:#d9534f;color:#fff}
.po .pr{text-align:right;white-space:nowrap}
.ab.split{background:#2b2a4a;color:#b9b6ff}.srcbox{background:var(--chip);border-radius:9px;padding:6px 9px;margin-top:7px;font-size:12px;color:var(--mut)}.srcbox b{color:#eee}.srcbox .un{color:#b9b6ff}
.cmpbar{display:flex;gap:6px;margin-top:8px}.cmpbar div{flex:1;background:var(--chip);border-radius:9px;padding:5px 7px;font-size:11px;color:var(--mut)}.cmpbar b{display:block;color:#eee;font-size:12.5px}
.hdarow{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}.hda{border-radius:12px;padding:10px;text-align:center;background:var(--chip)}.hda span{display:block;font-size:12px;opacity:.8}.hda b{font-size:20px}.hda.top{background:#f3f7f4;color:#111}
.safe{position:absolute;bottom:0}.note{color:var(--mut);font-size:12px;padding:16px 10px}
.main{flex:1;min-width:0}
header.topbar{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:14px 22px;border-bottom:1px solid var(--line);background:var(--panel)}
div.sbar{position:sticky;top:0;z-index:40;background:var(--panel);padding:8px 14px;border-bottom:1px solid var(--line)}.sbox{position:relative;min-width:0;max-width:100%}.sin input::-webkit-search-cancel-button{display:none}.sin input[type=search]{-webkit-appearance:none}.sin{display:flex;align-items:center;gap:8px;background:var(--chip);border:1px solid var(--line);border-radius:12px;padding:8px 12px}
.sin input{flex:1;min-width:0;background:transparent;border:0;outline:0;color:#eee;font-size:15px}.sin #sx{cursor:pointer;color:var(--mut);padding:0 4px}
.sres{position:absolute;left:0;right:0;top:100%;margin-top:6px;background:var(--card);border:1px solid var(--line);border-radius:12px;max-height:70vh;overflow:auto;box-shadow:0 10px 28px rgba(0,0,0,.5)}
.sg2{font-size:11px;color:var(--mut);padding:7px 12px 3px;background:var(--panel);letter-spacing:.04em}.sr{display:flex;justify-content:space-between;gap:10px;padding:10px 12px;border-top:1px solid var(--line);color:#eee;font-size:14px}
.sr .sm{color:var(--mut);font-size:12px;white-space:nowrap}.sg2+.sr{border-top:0}.sno{padding:14px 12px;color:var(--mut);font-size:14px}
header.topbar h2{margin:0;font-size:18px}header.topbar .dt{color:var(--mut);margin-left:10px;font-size:13px}
.page{padding:22px;max-width:1100px}
h1{font-size:34px;margin:6px 0 4px}h1 i{color:var(--acc);font-family:Georgia,serif;font-weight:400}
.sub{color:var(--mut);margin:0 0 20px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px}
.card .k{color:var(--mut);font-size:12px;letter-spacing:.08em;text-transform:uppercase}
.card .v{font-size:32px;font-weight:700;margin:6px 0 2px}.card .v.y{color:var(--acc)}
.two{display:grid;grid-template-columns:3fr 2fr;gap:14px}
.card h3{margin:0 0 4px;font-size:16px}.mut{color:var(--mut);font-size:13px}
a.chip{display:inline-block;padding:6px 12px;border-radius:8px;background:var(--chip);color:inherit;text-decoration:none;margin-right:6px}a.chip.on{background:var(--acc);color:var(--on);font-weight:700}
.pos{color:var(--acc);font-weight:700}.neg{color:#c8c8c8;font-weight:700}
select,input,textarea{max-width:100%;box-sizing:border-box}button,select,input{background:var(--chip);color:#eee;border:1px solid #444;border-radius:10px;padding:10px 12px;font-size:15px;font-family:inherit}
button.go{background:var(--acc);color:var(--on);border:0;font-weight:700;cursor:pointer}
label.f{display:block;color:var(--mut);font-size:12px;letter-spacing:.08em;text-transform:uppercase;margin:12px 0 6px}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end}
.msg{background:var(--chip);border-left:4px solid var(--acc);padding:10px 14px;margin:10px 0;border-radius:6px}.err{border-color:#e5534b}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
.chipb{padding:9px 16px;border-radius:12px;background:var(--chip);border:1px solid var(--line);color:#ddd}
.chipb.on{background:#f2f2f2;color:var(--on);font-weight:700}
.match{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin:10px 0}
.match .top{display:flex;justify-content:space-between;color:var(--mut);font-size:12px;margin-bottom:8px}
.match .teams{font-size:16px;line-height:1.5}.match .teams span{color:var(--mut);font-size:12px}
.bar{display:flex;height:26px;border-radius:7px;overflow:hidden;font-size:12px;font-weight:700;margin:10px 0 6px}
.bar div{display:flex;align-items:center;justify-content:center;color:var(--on);min-width:30px}
.h{background:var(--acc)}.d{background:#8c8c8c}.a{background:#e6e6e6}
details summary{cursor:pointer;color:var(--acc);font-size:13px;margin-top:6px}
.mk{display:grid;grid-template-columns:repeat(auto-fill,minmax(68px,1fr));gap:6px;margin-top:8px}
.mk div{background:var(--chip);border-radius:8px;padding:6px;text-align:center;font-size:12px;color:var(--mut)}.mk b{display:block;color:#eee;font-size:15px}
.mk div.top{background:var(--acc);color:var(--on)}.mk div.top b{color:var(--on)}
.tabs{display:flex;gap:6px;overflow-x:auto;padding-bottom:6px;margin:10px 0}
.tab{white-space:nowrap;padding:9px 14px;border-radius:10px;background:var(--chip);border:1px solid var(--line);color:#ddd}.tab.on{background:var(--acc);color:var(--on);font-weight:700}
.lg{background:var(--chip);padding:8px 12px;font-weight:700;border-radius:8px 8px 0 0;margin-top:14px;color:var(--acc)}
.mr{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:11px 12px;border-bottom:1px solid var(--line);background:var(--panel)}
.tt{color:var(--mut);width:46px;flex:none}.tms{flex:1 1 260px;min-width:200px}.tm{font-weight:600}.dash{color:#777;margin:0 8px}
.pr{display:flex;gap:6px;flex-wrap:wrap;align-items:center}.pc{background:var(--chip);border-radius:8px;padding:5px 9px;font-size:13px;color:var(--mut);white-space:nowrap}
.pc b{color:#eee}.pc.top{background:var(--acc);color:var(--on)}.pc.top b{color:var(--on)}.pc.g{background:var(--chip);border:1px solid var(--line)}
.pk{font-size:12px;color:var(--acc);font-weight:700;margin-left:4px;white-space:nowrap}
.ticket{border:1px dashed var(--accbd);background:var(--accbg)}
.drop{border:1.5px dashed var(--accbd);border-radius:12px;padding:18px 12px;text-align:center}
.pickbtn{display:inline-block;background:#2e9e5f;color:#fff;border-radius:10px;padding:12px 22px;font-size:15px;font-weight:500;min-height:20px;cursor:pointer}
.tk{border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin-bottom:8px}
.tk.warn{border-color:#b8860b}
.pick{display:flex;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid var(--line)}
.big{font-size:30px;font-weight:800;color:var(--acc);font-family:ui-monospace,Menlo,monospace}
.chip{display:inline-block;width:22px;height:22px;border-radius:5px;text-align:center;line-height:22px;font-weight:700;font-size:11px;margin-right:3px;color:var(--on)}
.W{background:var(--acc)}.D{background:#8c8c8c}.L{background:#e5534b}
table.sp{border-collapse:collapse;display:block;overflow-x:auto}.sp th,.sp td{padding:4px 12px;text-align:center;border-bottom:1px solid var(--line)}
.mc{display:block;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;margin:10px 0;color:inherit}
.mc.sel{outline:2px solid var(--acc)}.mh{display:flex;justify-content:space-between;align-items:center;gap:8px}.mh b{font-size:15px}
.mh .t{color:var(--mut);font-weight:500;margin-right:8px}.ln{display:flex;align-items:center;gap:6px;margin-top:6px}
.ln .lb{width:62px;white-space:nowrap;flex:none;font-size:10px;letter-spacing:.06em;color:var(--mut);font-weight:700}
.ln .c{flex:1;text-align:center;padding:6px 0;border-radius:6px;background:var(--chip);font-size:12px;color:#ddd}
.ln .c.top{background:var(--acc);color:var(--on);font-weight:700}.ln .p{width:56px;text-align:right;font-size:11px;font-weight:600}
.tpos{font-size:10px;margin-left:4px;padding:1px 5px;border-radius:6px;background:rgba(128,128,128,.18);font-weight:600}.tpos.top{background:rgba(46,160,67,.22);color:#2ea043}.tpos.bot{background:rgba(229,83,75,.22);color:#e5534b}
.pill{font-size:10px;font-weight:700;letter-spacing:.05em;padding:3px 8px;border-radius:99px;white-space:nowrap}
.ok{background:var(--okbg);color:var(--ok)}.no{background:var(--nobg);color:var(--no)}.gl{margin-top:8px;font-size:11px;color:var(--mut)}
.split{display:grid;grid-template-columns:minmax(0,1fr);gap:18px}.back{display:inline-block;margin-bottom:8px}
@media(min-width:1100px){.split.has-sel{grid-template-columns:minmax(0,440px) minmax(0,1fr)}.back{display:none}.page{max-width:1500px}}
@media(max-width:1099px){.has-sel .listcol{display:none}}
table.pt{width:100%;border-collapse:collapse}.pt th{font-size:11px;letter-spacing:.06em;color:var(--mut);padding:6px}.pt td{padding:10px 6px;text-align:center;border-top:1px solid var(--line)}
.pt td:first-child{text-align:left;color:var(--mut);font-size:13px}.pt td.top{color:var(--acc);font-weight:800}
.btns{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}.btns form{flex:1 1 180px}.btns button{width:100%;padding:13px 8px;font-weight:700;cursor:pointer}
.navtog,.scrim,.ic{display:none}
@media(max-width:820px){.app{display:block;padding-left:56px}
nav.side{display:block;position:fixed;left:0;top:0;bottom:0;width:56px;height:100vh;z-index:60;padding:8px 6px;overflow-x:hidden;overflow-y:auto;transition:width .18s ease}
.navtog{display:block;width:100%;font-size:22px;line-height:1;padding:10px 0;margin-bottom:6px;background:var(--chip);border:1px solid var(--line);border-radius:10px;color:var(--acc)}
.ic{display:inline-block;font-size:20px;width:30px;text-align:center}
nav.side .logo,nav.side .note,nav.side .lb{display:none}
nav.side .grp{font-size:0;padding:0;margin:8px 4px;border-top:1px solid var(--line)}
nav.side a.item{padding:9px 0;text-align:center;white-space:nowrap;overflow:hidden}
body.nav-open nav.side{width:236px;padding:10px 12px;box-shadow:6px 0 24px rgba(0,0,0,.6)}
body.nav-open nav.side .logo{display:block}body.nav-open nav.side .note{display:block}body.nav-open nav.side .lb{display:inline}
body.nav-open nav.side .grp{font-size:11px;padding:14px 10px 6px;margin:0;border:0}
body.nav-open nav.side a.item{padding:10px 12px;text-align:left}body.nav-open .ic{margin-right:8px}
body.nav-open .scrim{display:block;position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:55}
.two{grid-template-columns:1fr}.page{padding:14px}h1{font-size:26px}header.topbar{padding:10px 14px}}
""".strip()


def pct(x):
    return "–" if x is None else f"{x * 100:.0f}%"


def chips(form):
    return "".join(f'<span class="chip {escape(c)}">{escape(c)}</span>' for c in form) or '<span class="mut">no games</span>'


def mchances(r):
    """What the bookmakers think (margin removed), or None without odds."""
    return None if r.get("m_h") is None else {"h": r["m_h"], "d": r["m_d"], "a": r["m_a"]}


def ag_attrs(j):
    return f" data-ag=\"{j['status']}\" data-vd=\"{1 if j['viti_differs'] else 0}\" data-sp=\"{1 if j.get('split') else 0}\" data-ms=\"{1 if j.get('miss') else 0}\" data-dw=\"{1 if j.get('dw') else 0}\""


def _when(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%d %b %H:%M")
    except (TypeError, ValueError):
        return str(iso or "")


def _hda(res):
    return " / ".join(f"{n} {p * 100:.0f}%" for n, p in zip(("Home", "Draw", "Away"), res))


def _moved(rv):
    """Did the numbers really change between the first and the latest kept prediction (not just a new daily entry with the same data)?"""
    return lock.changed(rv["first"], rv["latest"])


def rev_badge(r):
    rv = r.get("rev")
    if rv and rv.get("new_today"):
        return "<span class='ab rev'>● new today</span>"
    return "<span class='ab rev'>↻ revised</span>" if rv and rv["n"] > 1 and _moved(rv) else ""


def rev_line(r):
    """A short line under the game name when the prediction really changed: what it was, what it is, and why. Nothing when a refresh gave the same data."""
    rv = r.get("rev")
    if not rv or rv["n"] < 2 or not _moved(rv):
        return ""
    a, b = rv["first"], rv["latest"]
    pick = lambda res: ("Home", "Draw", "Away")[max(range(3), key=lambda i: res[i])]
    move = f"{pick(a)} {max(a) * 100:.0f}% → {pick(b)} {max(b) * 100:.0f}%"
    return f"<div class='revline'>↻ Changed {_when(rv['latest_at'])}: {move}. {escape(rv['reason'])}.</div>"


def rev_box(r):
    """Prediction history: TODAY's entries are what show. Earlier days are kept underneath, closed. A refresh with the same data adds nothing."""
    rv = r.get("rev")
    if not rv:
        return ""
    today = rv["latest_at"][:10]
    row = lambda h: (f"<tr><td style='text-align:left'>{('Daily analysis' if h['kind'] == 'daily' else 'New') if h['rev'] > 1 else 'First prediction'}"
                     f"<div class='mut'>{_when(h['at'])}{' · locked' if rv.get('daily') is h else ''}</div></td>"
                     f"<td>{_hda(h['res'])}</td><td style='text-align:left'>{escape(h['reason'])}</td></tr>")
    now = [h for h in rv["history"] if h["at"][:10] == today]
    old = [h for h in rv["history"] if h["at"][:10] != today]
    earlier = (f"<details style='margin-top:6px'><summary class='mut' style='cursor:pointer'>Earlier days ({len(old)})</summary>"
               f"<table class='pt' style='margin-top:6px'>{''.join(row(h) for h in old)}</table></details>") if old else ""
    note = ("The first look each day is that day's locked prediction. Later ones that day are marked New, and are added only when the favourite changes or a chance moves 5 points or more. "
            "A refresh with the same numbers adds nothing.")
    return (f"<div class='srcbox'><b>Prediction history · today</b><table class='pt' style='margin-top:6px'>{''.join(row(h) for h in now)}</table>"
            f"{earlier}<div class='mut' style='font-size:12px;margin-top:4px'>{note}</div></div>")


def ag_badge(j):
    return {"differ": "<span class='ab differ'>⚡ differ</span>", "agree": "<span class='ab agree'>✓ agree</span>"}.get(j["status"], "") + ("<span class='ab split'>⚖ split</span>" if j.get("split") else "")


FILTER_BAR = ("<div class='fbar' id='fbar'><span class='fb on' data-k='all'>All <b></b></span><span class='fb' data-k='differ'>⚡ Differ <b></b></span>"
              "<span class='fb' data-k='agree'>✓ All agree <b></b></span><span class='fb' data-k='viti'>Vitibet differs <b></b></span><span class='fb' data-k='split'>⚖ Sources split <b></b></span><span class='fb' data-k='miss'>★ Possible misses <b></b></span><span class='fb' data-k='draw'>Draw watch <b></b></span></div>"
              "<div class='mut' style='font-size:12px;margin:-2px 2px 6px'>Differ: My model, the Market or Vitibet back a different result, or the Market and My model are over 8 points apart.</div>")
FILTER_JS = ("<script>(function(){var bar=document.getElementById('fbar');if(!bar)return;"
             "function cards(){return document.querySelectorAll('[data-ag]');}"
             "function ok(e,k){var a=e.dataset.ag;return k==='all'||(k==='differ'&&a==='differ')||(k==='agree'&&a==='agree')||(k==='viti'&&e.dataset.vd==='1')||(k==='split'&&e.dataset.sp==='1')||(k==='miss'&&e.dataset.ms==='1')||(k==='draw'&&e.dataset.dw==='1');}"
             "function count(){bar.querySelectorAll('.fb').forEach(function(b){var n=0;cards().forEach(function(e){if(ok(e,b.dataset.k))n++;});b.querySelector('b').textContent=n;});}"
             "function apply(k){bar.querySelectorAll('.fb').forEach(function(b){b.classList.toggle('on',b.dataset.k===k);});"
             "cards().forEach(function(e){e.style.display=ok(e,k)?'':'none';});"
             "document.querySelectorAll('details.cg,.cgf').forEach(function(g){var any=false;g.querySelectorAll('[data-ag]').forEach(function(e){if(e.style.display!=='none')any=true;});"
             "g.style.display=any?'':'none';if(k!=='all'&&any)g.open=true;});}"
             "bar.addEventListener('click',function(e){var b=e.target.closest('.fb');if(b)apply(b.dataset.k);});count();})();</script>")


def _line(label, ch, note):
    if ch is None:
        return f"<div class='ln'><span class='lb'>{label}</span><span class='mut' style='font-size:12px'>{note}</span></div>"
    top = max("hda", key=ch.get)
    cells = "".join(f"<span class='c{' top' if k == top else ''}'>{lab} {ch[k] * 100:.0f}%</span>" for k, lab in (("h", "1"), ("d", "X"), ("a", "2")))
    return f"<div class='ln'><span class='lb'>{label}</span>{cells}<span class='p'>{PICK_SHORT[top]}</span></div>"


def edge_html(r, names=None):
    """'Vs market': each model's biggest gap above the bookmaker's chance, by team name, with both chances. A gap, not a pick; only a long shot the market may undervalue (★) is highlighted."""
    es = agree.edges(r, {"My model": "App", **(names or {})})
    if not es:
        return ""
    who = {"h": r.get("home", "Home"), "a": r.get("away", "Away"), "d": "Draw"}
    cells = "".join(f"<span class='c{' top' if e['miss'] else ''}' title='{escape(e['model'])} gives {escape(who[e['outcome']])} {e['p'] * 100:.0f}% against the market at {e['market'] * 100:.0f}%. Fair odds {e['fair']:.2f}'>"
                    f"{escape(e['model'])}: {escape(who[e['outcome']])} {e['p'] * 100:.0f}% v market {e['market'] * 100:.0f}% ({e['gap'] * 100:+.0f}){' ★' if e['miss'] else ''}</span>" for e in es)
    return (f"<div class='ln' style='flex-wrap:wrap'><span class='lb'>VS MARKET</span>{cells}</div>"
            "<div class='mut' style='font-size:11px;margin:2px 0 0 68px'>A gap to the bookmaker's price, not a pick.</div>")


def draw_html(r):
    """The Draw watch line of a card: the draw chance, the market's chance, fair odds and why the game is flagged."""
    d = agree.draw_watch(r)
    if not d:
        return ""
    mk = f" · market {d['market'] * 100:.0f}%" if d["market"] is not None else ""
    return (f"<div class='ln'><span class='lb'>DRAW</span><span class='c'>App: Draw {d['p'] * 100:.0f}%{mk} · fair {d['fair']:.2f}</span></div>"
            f"<div class='mut' style='font-size:11.5px;margin:2px 0 4px 52px'>Draw watch: {escape(', '.join(d['reasons']))}</div>")


def sel_key(r):
    return f"{r['date']}|{r['home']}|{r['away']}"


def blend_chances(r):
    b = r.get("blend")
    return {"h": b[0], "d": b[1], "a": b[2]} if b else None


def blend_note(r):
    w = r.get("blend_w")
    if w is None:
        return ""
    return "all market" if w >= 0.995 else "all app" if w <= 0.005 else f"learned blend: {w * 100:.0f}% market, {(1 - w) * 100:.0f}% app"


def gchip(r, p):
    """The A-D confidence chip for one pick of one fixture row (the long-press text says what took points off)."""
    g = confidence.grade(p, (r or {}).get("risk"), ((r or {}).get("mi") or {}).get("score"))
    tip = f"{g['name']}: {g['score']:.0f}/100" + (" · " + "; ".join(g["why"]) if g["why"] else "")
    return f"<span class='gr g{g['letter']}' title='{escape(tip)}'>{g['letter']}</span>"


def add_btn(r, label, inbasket):
    """The + Slip button for one pick of one game (turns into Added ✓ when that pick is on the slip). BASKET_JS makes it work."""
    on = (inbasket or {}).get((r["date"], r["home"], r["away"])) == label
    return (f"<button type='button' class='addb{' done' if on else ''}' data-d=\"{escape(r['date'])}\" data-h=\"{escape(r['home'])}\" data-a=\"{escape(r['away'])}\" "
            f"data-l=\"{escape(label)}\" style='padding:4px 10px;font-size:12px'>{'Added ✓' if on else '+ Slip'}</button>")


def picks_html(r, top=5, inbasket=None):
    """My model's pick options for one game, best chance first, with the fair odds (1 / chance) and a + Slip button on every row the slip accepts.
    Skips near-certain picks that pay nothing."""
    opts = [o for o in (r.get("mine") or []) if o.get("p") is not None and 0.30 <= o["p"] < 0.985]
    if not opts:
        return ""
    opts = sorted(opts, key=lambda o: -o["p"])
    slip_ok = {x["label"] for g in (r.get("breakdown") or []) for x in g["rows"]}      # the slip only takes picks from the game's own list
    rows = "".join(f"<tr><td>{escape(o['label'])}</td><td style='text-align:right;white-space:nowrap'>{o['p'] * 100:.0f}%{gchip(r, o['p'])}</td>"
                   f"<td style='text-align:right' class='mut'>{1 / o['p']:.2f}</td>"
                   f"<td style='text-align:right'>{add_btn(r, o['label'], inbasket) if o['label'] in slip_ok else ''}</td></tr>" for o in opts[:top])
    more = len(r.get("mine") or []) - min(top, len(opts))
    return (f"<div style='border-top:1px solid var(--line);margin-top:6px;padding-top:4px'><div style='font-size:11.5px;color:var(--acc);font-weight:700'>"
            f"MY MODEL PICKS <span class='mut' style='font-weight:400;float:right'>chance · fair odds</span></div>"
            f"<table style='width:100%;font-size:13px;border-collapse:collapse'>{rows}</table>"
            + (f"<div class='mut' style='font-size:11px'>Tap the card for all {len(r.get('mine') or [])} picks.</div>" if more > 0 else "") + "</div>")


def match_row(r, href="#", selected=False, favs=None, inbasket=None):
    """One match card: the bookmakers' chances (MARKET) and the app's own (APP), whether they agree, and the goals line."""
    mk = r["markets"]
    st = agree.football(r)["status"]
    tagh = "" if not st else ("<span class='pill ok'>ALL AGREE</span>" if st == "agree" else "<span class='pill no'>APP DIFFERS</span>")
    rk = (r.get("risk") or {}).get("level")
    if rk:
        tagh += f"<span class='pill {'ok' if rk == 'Low' else 'no'}' title='{escape('; '.join(r['risk']['reasons']) or 'no warning signs')}'>RISK {rk.upper()}</span>"
    mi = r.get("mi")
    if mi:
        why = "; ".join(f"-{p} {w}" for _, p, w in mi["parts"]) or "complete, fresh and consistent data"
        tagh += f"<span class='pill {'ok' if mi['score'] >= 80 else 'no'}' title='{escape(why)}'>REVIEW {mi['score']}</span>"
    goals = ""
    if mk:
        over = ("Over 2.5", mk["over25"]) if mk["over25"] >= 0.5 else ("Under 2.5", 1 - mk["over25"])
        btts = ("Both score", mk["btts"]) if mk["btts"] >= 0.5 else ("Both score: no", 1 - mk["btts"])
        goals = f"<div class='gl'>Goals: {over[0]} {pct(over[1])} · {btts[0]} {pct(btts[1])}</div>"
    key = (r["date"], r["home"], r["away"])
    st = star(favs, key) if favs is not None else ""
    return (f"<a class='mc fgame{' sel' if selected else ''}{' isfav' if favs and key in favs else ''}' href='{escape(href)}'{ag_attrs(agree.football(r))}><div class='mh'><span>{st}<span class='t'>{escape(r['time'] or '')}</span>"
            f"<b>{escape(r['home'])}</b>{tpos(r.get('pos_h'), r.get('pos_n'))}{' ⚠' if r['unseen'] else ''} – <b>{escape(r['away'])}</b>{tpos(r.get('pos_a'), r.get('pos_n'))}</span><span style='display:flex;flex-wrap:wrap;gap:4px;justify-content:flex-end;min-width:0'>{tagh}</span></div>"
            + _line("MARKET", mchances(r), "no odds yet")
            + _line("MY MODEL", blend_chances(r), "no model or price for this game")
            + (f"<div class='mut' style='font-size:11px;margin:-2px 0 3px 84px'>{blend_note(r)}</div>" if blend_note(r) else "")
            + picks_html(r, inbasket=inbasket)
            + (_line("ELO", r["elo"], "") if r.get("elo") else "")
            + (_line("VITIBET", r["viti"], "") if r.get("viti") else "")
            + edge_html(r) + draw_html(r) + goals + "</a>")


def profile_html(p):
    pos = f"#{p['pos']}" if p["pos"] else "–"
    pts = f"{p['pts']} / {p['played']}" if p["pos"] else "–"
    gd = f"{p['gd']:+d}" if p["gd"] is not None else "–"
    rest = p["rest_days"] if p["rest_days"] is not None else "–"
    kp = "".join(f"<div class='card'><div class='k'>{k}</div><div class='v y'>{v}</div></div>" for k, v in
                 [("League position", pos), ("Points / played", pts), ("Goal difference", gd), ("Days since last game", rest)])
    split = "".join(f"<tr><td>{s.title()}</td><td>{p[s]['w']}</td><td>{p[s]['d']}</td><td>{p[s]['l']}</td>"
                    f"<td>{p[s]['gf']}</td><td>{p[s]['ga']}</td></tr>" for s in ("home", "away"))
    nxt = "".join(f"<div>{escape(g['date'])} {escape(g['time'] or '')} · {'vs' if g['home'] else 'at'} {escape(g['opponent'])}</div>"
                  for g in p["next"]) or "<p class='mut'>No upcoming games in the data we hold. Injuries, lineups and news arrive in a later step.</p>"
    return (f"<div class='cards'>{kp}</div><div class='card'><p>Last 5: {chips(p['form'])}</p><table class='sp'><tr><th></th><th>W</th>"
            f"<th>D</th><th>L</th><th>Goals for</th><th>Goals against</th></tr>{split}</table><p><b>Next games</b></p>{nxt}</div>")


def period_chips(code, custom, name="when"):
    """Radio chips for how far ahead to look, plus a box for any number of days. Put them inside a GET form."""
    code = {"today": "1", "week": "7"}.get(code, code)
    chips = "".join(f"<label class='chipb{' on' if k == code and not custom else ''}'><input type='radio' name='{name}' value='{k}' style='display:none'"
                    f"{' checked' if k == code else ''} onchange=\"this.form.days.value='';this.form.submit()\">{t}</label>" for k, t in PERIODS)
    box = (f"<label class='chipb{' on' if custom else ''}'>Next <input name='days' value='{escape(custom)}' size='3' inputmode='numeric' placeholder='__' "
           f"style='width:3.2em;text-align:center' onchange='this.form.submit()'> days</label>")
    return f"<div class='chips'>{chips}{box}</div>"


def refresh_scope(here):
    """Which data the Refresh button of this page updates, and its label: each tab refreshes only its own sport."""
    path = (here or "/").split("?")[0]
    if path in ("/", "/mymodel"):
        return "football", "Refresh My model ⟳"
    if path.startswith("/basketball"):
        return "basketball", "Refresh basketball ⟳"
    if path in ("/fixtures", "/tables", "/team", "/ask", "/slip", "/single", "/sporty"):
        return "football", "Refresh football ⟳"
    return "all", "Refresh data ⟳"


SEARCH_BOX = ("<div class='sbox'><div class='sin'><span aria-hidden='true'>🔍</span><input id='sq' type='search' placeholder='Search teams, games, settings…' autocomplete='off' enterkeyhint='search' aria-label='Search'>"
              "<span id='sx' role='button' aria-label='Clear' style='display:none'>✕</span></div><div id='sres' class='sres' style='display:none'></div></div>"
              "<script>(function(){var q=document.getElementById('sq'),r=document.getElementById('sres'),x=document.getElementById('sx'),t=null,n=0;if(!q)return;"
              "function esc(s){return String(s).replace(/[&<>\"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c];});}"
              "function hide(){r.style.display='none';}"
              "function show(j){var h='';(j.groups||[]).forEach(function(g){h+='<div class=\"sg2\">'+esc(g.g)+'</div>';g.items.forEach(function(i){h+='<a class=\"sr\" href=\"'+esc(i.u)+'\"><span>'+esc(i.t)+'</span><span class=\"sm\">'+esc(i.m)+'</span></a>';});});"
              "r.innerHTML=h||'<div class=\"sno\">Nothing found for \u201c'+esc(j.q)+'\u201d</div>';r.style.display='block';}"
              "function go(){var v=q.value.trim();x.style.display=v?'':'none';if(v.length<2){hide();return;}var k=++n;fetch('/search?q='+encodeURIComponent(v)).then(function(a){return a.json();}).then(function(j){if(k===n)show(j);}).catch(hide);}"
              "q.addEventListener('input',function(){clearTimeout(t);t=setTimeout(go,150);});"
              "q.addEventListener('focus',function(){if(q.value.trim().length>=2)go();});"
              "q.addEventListener('keydown',function(e){if(e.key==='Enter'){var a=r.querySelector('a.sr');if(a){e.preventDefault();location.href=a.getAttribute('href');}}if(e.key==='Escape'){hide();q.blur();}});"
              "x.addEventListener('click',function(){q.value='';x.style.display='none';hide();q.focus();});"
              "document.addEventListener('click',function(e){if(!e.target.closest('.sbox'))hide();});})();</script>")


def shell(title, active, body, show_quit=True, today="", theme="yellow", here="/", strip=""):
    items = ""
    for path, name, group in NAV:
        if group:
            items += f"<div class='grp'>{group}</div>"
        items += f"<a class='item{' on' if path == active else ''}' href='{path}' title='{name}'><span class='ic'>{ICONS.get(path, '•')}</span><span class='lb'>{name}</span></a>"
    try:
        d = date.fromisoformat(today).strftime("%A %d %B")
    except ValueError:
        d = ""
    other = "green" if theme != "green" else "yellow"
    theme_btn = (f"<form method='post' action='/setting' style='display:inline'><input type='hidden' name='theme' value='{other}'>"
                 f"<input type='hidden' name='next' value=\"{escape(here)}\"><button>{other.title()} theme</button></form> ")
    quit_btn = ("<form method='post' action='/quit' style='display:inline' onsubmit=\"fetch('/quit',{method:'POST'});"
                "document.body.innerHTML='<p style=padding:20px>ProofPick stopped. You can close this window.</p>';return false\">"
                "<button>Quit</button></form>" if show_quit else "")
    scope, label = refresh_scope(here)
    refresh_btn = (f"<form method='post' action='/refresh' style='display:inline'><input type='hidden' name='scope' value='{scope}'>"
                   f"<input type='hidden' name='next' value=\"{escape(here)}\"><button class='go'>{label}</button></form>")
    return (f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>ProofPick</title><style>{CSS}</style></head><body class='{'green' if theme == 'green' else 'yellow'}'><div class='app'>"
            f"<div class='scrim' onclick=\"document.body.classList.remove('nav-open')\"></div>"
            f"<nav class='side'><button class='navtog' aria-label='Menu' onclick=\"document.body.classList.toggle('nav-open')\">☰</button><div class='logo'><img src='{logo.SMALL}' width='26' height='26' alt='' style='vertical-align:-6px;margin-right:6px'>Proof<b>Pick</b></div>{items}"
            f"<div class='note'>18+ Play responsibly. Estimates, never guarantees. ProofPick never places bets or holds money.</div></nav>"
            f"<div class='main'>{strip}<div class='sbar'>{SEARCH_BOX}</div><header class='topbar'><div><h2 style='display:inline'>{escape(title)}</h2><span class='dt'>{escape(d)}</span></div>"
            f"<div>{theme_btn}{refresh_btn} {quit_btn}</div></header>"
            f"<div class='page'>{body}<hr style='border-color:#2e2e2e;margin-top:28px'><p class='mut'>{escape(DISCLAIMER)}</p></div></div></div></body></html>")


# Reads slip screenshots in the page. Tall screenshots are NOT shrunk to a small width (text turned unreadable): the phone reader gets the whole picture at up to 1400 px wide;
# the key readers (Claude, Gemini) get it in overlapping slices, each about as tall as 1.5 times its width, and the answers are merged.
PRICE_JS = r"""<script>(function(){var b=document.getElementById('pcgo'),o=document.getElementById('pcout');if(!b)return;
b.onclick=function(){var t=b.form.elements['picks'].value;if(!t.trim()){o.textContent='Type at least one pick first.';return;}o.textContent='Checking...';
fetch('/mypicks/prices',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'picks='+encodeURIComponent(t)}).then(function(r){return r.json();}).then(function(j){
o.innerHTML=j.html;if(!j.legs)o.textContent=j.bad.length?'Could not read: '+j.bad.join('; '):'Nothing to check: those picks are already finished.';}).catch(function(){o.textContent='Could not check the prices.';});};})();</script>"""
READER_JS = r"""<script>(function(){var READER='__READER__';var HASKEY=__HASKEY__;var f=document.getElementById('shots'),m=document.getElementById('shotmsg'),raw=document.getElementById('shotraw'),box=document.getElementById('shotrawbox');if(!f)return;
var pend={};window.__ocrDone=function(id,text,err){var p=pend[id];if(p){delete pend[id];err?p.no(new Error(err)):p.ok(text);}};
function post(path,body){return fetch(path,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:body}).then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error);return j;});});}
function loadImg(file){return new Promise(function(ok,no){var r=new FileReader();r.onload=function(){var i=new Image();i.onload=function(){ok(i);};i.onerror=no;i.src=r.result;};r.onerror=no;r.readAsDataURL(file);});}
function crop(img,sy,sh){var k=Math.min(1,1400/img.width,7000/sh),c=document.createElement('canvas');c.width=Math.round(img.width*k);c.height=Math.round(sh*k);c.getContext('2d').drawImage(img,0,sy,img.width,sh,0,0,c.width,c.height);return c.toDataURL('image/jpeg',0.9);}
function tiles(img){var th=Math.round(img.width*1.5),out=[],y=0;while(true){var h=Math.min(th,img.height-y);out.push(crop(img,y,h));if(y+h>=img.height)break;y+=th-Math.round(img.width*0.1);}return out;}
function phone(d){return new Promise(function(ok,no){var id=String(Date.now()+Math.random());pend[id]={ok:ok,no:no};window.AndroidOCR.read(id,d);});}
function viaKey(img){var all=[],bad=[];return tiles(img).reduce(function(p,d){return p.then(function(){return post('/mypicks/read','img='+encodeURIComponent(d)).then(function(j){
if(j.lines)j.lines.split('\n').forEach(function(l){if(all.indexOf(l)<0)all.push(l);});(j.bad||[]).forEach(function(b){if(bad.indexOf(b)<0)bad.push(b);});});});},Promise.resolve()).then(function(){return{lines:all.join('\n'),bad:bad};});}
function readOne(img){var usePhone=window.AndroidOCR&&(READER==='auto'||READER==='phone');
if(!usePhone&&READER==='phone')throw new Error('The phone reader is only in the Android app. Pick Gemini or Claude in Settings.');
if(!usePhone)return viaKey(img);
return phone(crop(img,0,img.height)).then(function(t){var ps=t.split('\u0001');raw.textContent=ps.join('\n---- read row by row ----\n');
return Promise.all(ps.map(function(x){return post('/mypicks/parse','text='+encodeURIComponent(x));})).then(function(js){var best=js[0],sc=function(j){var n=(j.lines||'').split('\n').filter(Boolean);return n.length*10+n.filter(function(l){return/\| (Won|Lost)/.test(l);}).length;};js.forEach(function(j){if(sc(j)>sc(best))best=j;});js.forEach(function(j){if(!best.ticket&&j.ticket)best.ticket=j.ticket;if(!best.placed&&j.placed)best.placed=j.placed;});return best;});}).then(function(j){return(!j.lines&&img.height>img.width*1.6)?phoneTiles(img).then(function(k){return k.lines?k:j;}):j;}).then(function(j){return(!j.lines&&READER==='auto'&&HASKEY)?viaKey(img):j;});}
function parseBest(t){var ps=t.split('\u0001');return Promise.all(ps.map(function(x){return post('/mypicks/parse','text='+encodeURIComponent(x));})).then(function(js){var best=js[0],sc=function(j){var n=(j.lines||'').split('\n').filter(Boolean);return n.length*10+n.filter(function(l){return/\| (Won|Lost)/.test(l);}).length;};js.forEach(function(j){if(sc(j)>sc(best))best=j;});js.forEach(function(j){if(!best.ticket&&j.ticket)best.ticket=j.ticket;if(!best.placed&&j.placed)best.placed=j.placed;});return best;});}
function phoneTiles(img){var th=Math.round(img.width*1.5),step=th-Math.round(img.width*0.35),ys=[],y=0;while(true){ys.push(y);if(y+th>=img.height)break;y+=step;}
var all=[],bad=[],tk='',pl='',rawAll=[];return ys.reduce(function(p,y0){return p.then(function(){var h=Math.min(th,img.height-y0);return phone(crop(img,y0,h)).then(function(t){rawAll.push(t.split('\u0001')[0]);return parseBest(t);}).then(function(j){(j.lines||'').split('\n').filter(Boolean).forEach(function(l){if(all.indexOf(l)<0)all.push(l);});(j.bad||[]).forEach(function(b){if(bad.indexOf(b)<0)bad.push(b);});if(!tk&&j.ticket)tk=j.ticket;if(!pl&&j.placed)pl=j.placed;});});},Promise.resolve()).then(function(){raw.textContent=rawAll.join('\n---- next slice ----\n');return{lines:all.join('\n'),bad:bad,ticket:tk,placed:pl};});}
var list=document.getElementById('shotlist');
function el(t,css,txt){var e=document.createElement(t);if(css)e.style.cssText=css;if(txt!=null)e.textContent=txt;return e;}
function join(g,lines){lines.forEach(function(l){if(g.lines.indexOf(l)<0)g.lines.push(l);});}
function prices(g,to,btn){post('/mypicks/prices','picks='+encodeURIComponent(g.lines.join('\n'))).then(function(j){to.innerHTML=j.html;btn.style.display=j.legs?"":"none";}).catch(function(e){to.textContent=e.message||'Could not check the prices.';});}
function count(g,w){return g.lines.filter(function(l){return new RegExp('\\| '+w+'(\\s*\\||$)').test(l);}).length;}
function render(groups){list.textContent='';if(!groups.length){list.style.display='none';return;}list.style.display='block';
var card=el('div','');card.className='card';card.style.marginTop='14px';card.appendChild(el('h3','',groups.length+(groups.length==1?' ticket found':' tickets found')));
groups.forEach(function(g,i){var box=el('div','');box.className='tk'+((!g.ticket||g.bad.length)?' warn':'');
var top=el('div','display:flex;justify-content:space-between;align-items:center;gap:8px');
var t=el('div','');t.appendChild(el('b','','Ticket '+(i+1)));t.appendChild(el('span','','  '+(g.ticket?'ID '+g.ticket:'ID not found')+(g.placed?' · '+g.placed:'')));t.lastChild.className='mut';
var x=el('button','padding:4px 10px','✕');x.type='button';x.setAttribute('aria-label','Remove');x.onclick=function(){groups.splice(i,1);render(groups);};top.appendChild(t);top.appendChild(x);box.appendChild(top);
var w=count(g,'Won'),l=count(g,'Lost'),info=el('div','font-size:13px;margin-top:4px',g.lines.length+' legs'+(w?' · '+w+' won':'')+(l?' · '+l+' lost':'')+(g.bad.length?' · '+g.bad.length+' need checking':''));box.appendChild(info);
box.appendChild(el('div','font-size:12px;margin-top:2px','from '+(g.pics.length>1?'pictures ':'picture ')+g.pics.join(' and ')));box.lastChild.className='mut';
var d=document.createElement('details');d.appendChild(el('summary','cursor:pointer;margin-top:6px','Edit'));d.lastChild.className='mut';
var tid=el('input','');tid.size=10;tid.value=g.ticket;tid.placeholder='Ticket number';tid.className='tkid';var dt=el('input','');dt.size=6;dt.value=g.placed;dt.placeholder='dd/mm';dt.className='tkdt';
var ta=el('textarea','width:100%;margin-top:6px');ta.rows=Math.min(10,g.lines.length+1);ta.value=g.lines.join('\n');ta.className='tkpk';
tid.oninput=function(){g.ticket=tid.value.trim();};dt.oninput=function(){g.placed=dt.value.trim();};ta.oninput=function(){g.lines=ta.value.split('\n').filter(Boolean);};
var r=el('div','display:flex;gap:8px;margin-top:6px');r.appendChild(tid);r.appendChild(dt);d.appendChild(r);d.appendChild(ta);
if(g.bad.length){d.appendChild(el('div','font-size:12px;margin-top:6px','Could not use: '+g.bad.join('; ')));d.lastChild.className='mut';}
if(i>0){var jn=el('button','margin-top:6px','Join with ticket above');jn.type='button';jn.onclick=function(){var p=groups[i-1];join(p,g.lines);p.pics=p.pics.concat(g.pics);p.bad=p.bad.concat(g.bad);groups.splice(i,1);render(groups);};d.appendChild(jn);}
box.appendChild(d);var pc=el('div','');box.appendChild(pc);var pb=el('button','margin-top:8px','Check prices');pb.type='button';pb.onclick=function(){prices(g,pc,pb);};box.appendChild(pb);prices(g,pc,pb);card.appendChild(box);});
var row=el('div','display:flex;gap:8px;flex-wrap:wrap;margin-top:12px');
var go=el('button','','Add all '+groups.length+(groups.length==1?' slip':' slips'));go.type='button';go.className='go';
go.onclick=function(){var b=[];groups.forEach(function(g){b.push('ticket='+encodeURIComponent(g.ticket||''));b.push('placed='+encodeURIComponent(g.placed||''));b.push('picks='+encodeURIComponent(g.lines.join('\n')));});
go.disabled=true;go.textContent='Adding...';post('/mypicks/addmany',b.join('&')).then(function(){location.href='/mypicks';}).catch(function(e){go.disabled=false;go.textContent='Add all';m.textContent=e.message||'Could not add the slips.';});};
var cl=el('button','','Clear');cl.type='button';cl.onclick=function(){groups.length=0;render(groups);m.textContent='';};row.appendChild(go);row.appendChild(cl);card.appendChild(row);list.appendChild(card);}
f.onchange=async function(){var groups=[],note='',prev=null;box.style.display='none';list.style.display='none';
for(var n=0;n<f.files.length;n++){m.textContent='Reading '+(n+1)+' of '+f.files.length+'...';
try{var img=await loadImg(f.files[n]);var j=await readOne(img);var ls=(j.lines||'').split('\n').filter(Boolean);
if(!ls.length){note+=' Nothing readable in picture '+(n+1)+'; type its legs instead.';if(raw.textContent)box.style.display='block';continue;}
var g=null;if(j.ticket){groups.forEach(function(x){if(x.ticket===j.ticket)g=x;});}else if(prev&&!prev.ticket){g=prev;}
else if(prev){var same=ls.filter(function(l){return prev.lines.indexOf(l)>=0;}).length;if(same)g=prev;}
if(!g){g={ticket:j.ticket||'',placed:j.placed||'',lines:[],bad:[],pics:[]};groups.push(g);}
if(!g.ticket&&j.ticket)g.ticket=j.ticket;if(!g.placed&&j.placed)g.placed=j.placed;join(g,ls);g.pics.push(n+1);(j.bad||[]).forEach(function(b){g.bad.push(b);});prev=g;}
catch(e){m.textContent=e.message||'Could not read that picture.';return;}}
render(groups);m.textContent='Read '+f.files.length+(f.files.length==1?' picture.':' pictures.')+' Check the list, then press Add.'+note;};})();</script>"""


class App:
    def __init__(self, db_path, refresh_fn=None, on_quit=None, today_fn=None, show_quit=True, fetch_fn=None):
        self.db_path = db_path
        self._own_refresh = lambda c, scope="all": refresh(c, sources=load_sources(c, enabled_only=True), scope=scope)
        self.refresh_fn = refresh_fn or self._own_refresh
        self._mood_lock = threading.Lock()
        self.fetch_fn = fetch_fn
        self.claude_post = None   # tests replace this; None means the real Claude API
        self.gemini_post = None   # same for Gemini
        self.on_quit = on_quit
        self.show_quit = show_quit
        self.today_fn = today_fn or (lambda: date.today().isoformat())
        self._lock = threading.Lock()
        self._rows = None
        self._rows_day = None
        self._busy = False
        self._message = None
        self._ready = False
        self._page_cache = {}
        self._mt = {"running": False, "progress": None, "error": None, "sport": "football", "size": "2000", "keys": None}
        self._sp = {"running": False, "progress": None}
        self._bk, self._bk_zip, self._bk_lock = None, None, threading.Lock()                       # a backup file waiting for "Load it"; the one last made
        self._bk_in, self._bk_side = (os.path.join(os.path.dirname(db_path), "backup-in" + x) for x in (".zip", ".db"))
        self._bb_key, self._bb_mine = None, {}
        self.conn().close()   # create the tables now, before any request or Refresh can hold the database

    def conn(self):
        c = connect(self.db_path)
        if not self._ready:   # create tables once; later requests only read, so a running Refresh can never block a page
            init_schema(c)
            self._ready = True
        return c

    def state(self):
        with self._lock:
            return self._rows, self._rows_day

    def _forget_saved(self):
        c = self.conn()
        try:
            snapshot.drop(c, "football")
        finally:
            c.close()

    def start_compute(self):
        with self._lock:
            if self._busy:
                return
            self._busy = True
        threading.Thread(target=self._compute, daemon=True).start()

    def recompute_now(self):
        """Rebuilds every forecast with the current switches. The pages show "Getting ready" until it is done."""
        with self._lock:
            if self._busy:
                return False
            self._busy = True
            self._rows = None
        self._bb_mine, self._bb_key = {}, None

        def job():
            try:
                c = self.conn()
                try:
                    snapshot.drop(c, "basketball")
                finally:
                    c.close()
            except Exception:
                pass
            self._page_cache.clear()
            self._compute(force=True)
        threading.Thread(target=job, daemon=True).start()
        return True

    def _compute(self, force=False):
        day = self.today_fn()
        try:
            c = self.conn()
            try:
                saved = None if force else snapshot.load(c, "football")
                if saved and saved[0] != day:
                    saved = None             # a new day: rebuild once, so the lines take in the news
                if saved:                    # same day: a launch shows what was built before; only Refresh rebuilds
                    day, rows = saved
                else:
                    rows = fixture_rows(c, day)
                    if rows:
                        snapshot.save(c, "football", day, rows)
                        try:
                            ledger.record_football(c, rows)
                            oddshist.record_all(c, basketball=False)       # the prices as they stood when this forecast was made
                        except Exception:
                            pass                 # the ledger must never stop a page from showing
            finally:
                c.close()
        except Exception as e:  # show the problem on screen instead of dying silently
            rows = []
            self._set_message(f"Could not calculate predictions: {e}", True)
        threading.Thread(target=self._self_check, args=(day,), daemon=True).start()
        with self._lock:
            self._rows, self._rows_day, self._busy = rows, day, False
        self.write_widget()

    def handle_widgetslip(self):
        """Adds the games the widget picked (widget_slip.json, written by the widget) to the slip. The file is used once."""
        path = os.path.join(os.path.dirname(self.db_path), "widget_slip.json")
        try:
            with open(path) as f:
                picks = json.load(f)
            os.remove(path)
        except Exception:
            return 0
        if not self._bb_mine:
            c = self.conn()
            try:
                self._bb_mine = self._bb_for_chances(c)
            finally:
                c.close()
        n = 0
        for p in picks if isinstance(picks, list) else []:
            try:
                status, _ = self.handle_basket("/basket/add", {"d": [str(p["d"])], "h": [str(p["h"])], "a": [str(p["a"])], "l": [str(p["label"])]})
                n += status == 200
            except Exception:
                pass
        return n

    def _sync_shuffles(self, c):
        """Reads the sets the phone's picker saved (widget_shuffles.jsonl beside the database) into the shuffle log."""
        try:
            return shufflelog.sync(c, os.path.join(os.path.dirname(self.db_path), "widget_shuffles.jsonl"))
        except Exception:
            return 0

    def write_widget(self):
        """Saves the list the phone's home-screen widget shows (widget.json beside the database). Never raises: the widget is an extra."""
        try:
            c = self.conn()
            try:
                feed = widgetfeed.build(self._rows or [], self._bb_for_chances(c), c, self.today_fn())
            finally:
                c.close()
            widgetfeed.save(os.path.join(os.path.dirname(self.db_path), "widget.json"), feed)
        except Exception:
            pass
        try:         # the day's single pick and the phone's shuffles are saved here too
            c = self.conn()
            try:
                if self._rows_day == self.today_fn():                      # never from yesterday's list: an app left open past midnight would pick a game already played
                    onepick.choose(c, self._rows or [], self._rows_day)    # locked as soon as the day's prices are in, whether or not its page is opened
                self._sync_shuffles(c)
            finally:
                c.close()
        except Exception:
            pass

    def _theme(self):
        try:
            c = self.conn()
            try:
                return get_setting(c, "theme", "yellow")
            finally:
                c.close()
        except Exception:
            return "yellow"

    def _set_message(self, text, error=False):
        with self._lock:
            self._message = (self._message or []) + [(text, error)]

    def _self_check(self, day):
        """Run the weekly self-check in the background."""
        try:
            c = self.conn()
            try:
                feedback.self_check(c, day)
                housekeeping.run(c, day)
            finally:
                c.close()
        except Exception:
            pass

    # ---------- backup
    def backup_zip(self):
        """The backup file. Kept for a few seconds, because a phone asks for it twice: once to learn that it is a file, once to save it."""
        with self._bk_lock:
            if self._bk_zip is None or time.time() - self._bk_zip[0] > 10:
                import io
                buf, c = io.BytesIO(), self.conn()
                try:
                    backup.save(c, buf)
                finally:
                    c.close()
                self._bk_zip = (time.time(), buf.getvalue())
            return self._bk_zip[1]

    def backup_saved(self):
        """The page says the file is stored: only now does it count as the last backup."""
        c = self.conn()
        try:
            set_setting(c, backup.LAST, f"{self.today_fn()} {datetime.now():%H:%M}")
            c.commit()
        finally:
            c.close()

    def _bk_forget(self):
        self._bk = None
        backup.forget(self._bk_side)
        if os.path.exists(self._bk_in):
            os.remove(self._bk_in)

    def backup_check(self, name):
        """Reads the file that was just sent and works out what it would add. Nothing in the app changes."""
        try:
            info = backup.read(self._bk_in, self._bk_side, self.today_fn())
            c = self.conn()
            try:
                rows = backup.compare(c, info)
            finally:
                c.close()
        except backup.NotABackup as e:
            self._bk_forget()
            return {"error": str(e)}
        except Exception as e:
            self._bk_forget()
            return {"error": f"That file could not be read: {e}"}
        self._bk = {"name": name, "info": info, "rows": rows}
        return {"ok": True}

    def handle_backup(self, path):
        """Load it / Cancel. Returns where to go next."""
        done = "/settings?open=backup"
        with self._bk_lock:
            if path == "/backup/cancel" or self._bk is None:
                self._bk_forget()
                return done
            with self._lock:
                if self._busy:
                    self._message = [("The app is still working on a refresh. Press Load it again in a minute.", True)]
                    return "/backup"
                self._busy = True          # no refresh or rebuild may start while the rows go in
            try:
                c = self.conn()
                try:
                    added, filled = backup.load(c, self._bk["info"])
                finally:
                    c.close()
            except Exception as e:
                self._set_message(f"The backup could not be loaded: {e}. Nothing was changed.", True)
                return "/backup"
            finally:
                self._busy = False
            self._bk_forget()
        self._set_message("Backup loaded. " + backup.said(added, filled))
        self.recompute_now()
        return done + "&loaded=1"

    def report_csv(self):
        import csv, io
        c = self.conn()
        try:
            items = feedback.graded_predictions(c)
        finally:
            c.close()
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["date", "league", "home", "away", "score", "app_home", "app_draw", "app_away", "market_home", "market_draw", "market_away", "risk", "result"])
        for t in items:
            w.writerow([t["date"], t["league"], t["home"], t["away"], t["score"]] + [None if t[k] is None else round(t[k], 4) for k in ("p_h", "p_d", "p_a", "m_h", "m_d", "m_a")]
                       + [t["risk_level"] or "", "HDA"[t["res"]]])
        return buf.getvalue()

    def handle_refresh(self, scope="all"):
        scope = scope if scope in ("football", "basketball", "all", "full") else "all"
        with self._lock:
            if self._busy:
                return
            self._rows, self._busy = None, True
        threading.Thread(target=self._refresh_then_compute, args=(scope,), daemon=True).start()

    RECHECK_EVERY = 600       # seconds between automatic score re-checks

    def _bb_for_chances(self, c):
        """The basketball forecasts to price ticket legs from: the ones in memory, else the copy saved today. {} when there are none."""
        if self._bb_mine:
            return self._bb_mine
        try:
            saved = snapshot.load(c, "basketball")
            return saved[1] if saved else {}
        except Exception:
            return {}

    def handle_recheck(self):
        """Light re-check of finished scores for games that have kicked off. At most once per RECHECK_EVERY seconds, never alongside a refresh."""
        now = time.time()
        with self._lock:
            if self._busy or now - getattr(self, "_last_recheck", 0) < self.RECHECK_EVERY:
                return False
            self._last_recheck = now
            self._busy = True
        threading.Thread(target=self._recheck_job, daemon=True).start()
        return True

    def _recheck_job(self):
        try:
            c = self.conn()
            try:
                try:
                    takes_scope = len(inspect.signature(self.refresh_fn).parameters) >= 2
                except (TypeError, ValueError):
                    takes_scope = False
                if takes_scope:
                    self.refresh_fn(c, "scores")
            finally:
                c.close()
            self._page_cache.clear()
        except Exception:
            pass
        finally:
            with self._lock:
                self._busy = False

    def _refresh_then_compute(self, scope="all"):
        try:
            c = self.conn()
            try:
                try:
                    takes_scope = len(inspect.signature(self.refresh_fn).parameters) >= 2
                except (TypeError, ValueError):
                    takes_scope = False
                rep = self.refresh_fn(c, scope) if takes_scope else self.refresh_fn(c)
            finally:
                c.close()
            self._set_message(f"Refresh done. {rep.rows_added} new rows.")
            for name, text in getattr(rep, "status", {}).items():
                self._set_message(f"{name}: {text}")
            if rep.unknown_names:
                names = rep.unknown_names
                more = f" and {len(names) - 8} more" if len(names) > 8 else ""
                self._set_message(f"{len(names)} team name(s) could not be matched with past results (those games get no APP line): "
                                  + ", ".join(names[:8]) + more + ". Fix them in Settings, team names to match.", True)
            for err in rep.errors:
                self._set_message(err, True)
        except Exception as e:
            self._set_message(f"Refresh failed: {e}", True)
        if scope in ("basketball", "all", "full"):      # only the sport that was refreshed loses its saved copy
            self._bb_mine, self._bb_key = {}, None
            try:
                c = self.conn()
                try:
                    snapshot.drop(c, "basketball")
                finally:
                    c.close()
            except Exception:
                pass
        if scope == "basketball":                          # football rows are untouched; just show them again
            self._compute()
        else:
            self._compute(force=True)
        if scope not in ("basketball", "scores"):
            threading.Thread(target=self._mood_job, daemon=True).start()
            self.handle_sporty(auto=True)
        try:
            self.handle_autotest()                         # due once a week; never delays the refresh itself
        except Exception:
            pass

    def _mood_job(self):
        """Reads the slow news-mood feed after a refresh. One at a time; never shows an error on a page, only on its own source line."""
        if self.fetch_fn is None and self.refresh_fn is not self._own_refresh:
            return                                         # a test's stand-in refresh: stay off the network
        if not self._mood_lock.acquire(blocking=False):
            return
        try:
            c = self.conn()
            try:
                run_mood(c, self.fetch_fn)
            finally:
                c.close()
        except Exception:
            pass
        finally:
            self._mood_lock.release()

    def handle_sporty(self, auto=False):
        """Checks SportyBet's prices in the background, one check at a time. auto: after a refresh, where only the first of the day asks for prices."""
        if self.fetch_fn is None and self.refresh_fn is not self._own_refresh:
            return False                                   # a test's stand-in refresh: stay off the network
        with self._lock:
            if self._sp["running"]:
                return False
            self._sp.update(running=True, progress=None if auto else (0, 0))
        threading.Thread(target=self._sporty_job, args=(auto,), daemon=True).start()
        return True

    def _sporty_job(self, auto=False):
        try:
            c = self.conn()
            try:
                sporty.run(c, self.fetch_fn or _http_get, auto=auto, progress=lambda done, total: self._sp.update(progress=(done, total)))
            finally:
                c.close()
        except Exception:
            pass
        finally:
            self._sp["running"] = False

    def _take_messages(self):
        with self._lock:
            m, self._message = self._message or [], None
        return "".join(f"<div class='msg{' err' if err else ''}'>{escape(t)}</div>" for t, err in m)

    # ---------- pages ----------
    def page(self, path, query):
        """Returns html for a known path, or None."""
        known = {"/": "Matches", "/fixtures": "Matches", "/mymodel": "My model", "/basketball": "Basketball", "/slip": "Slip builder", "/tables": "Tables", "/sim": "Match simulator", "/team": "Team profile", "/ask": "Ask the model",
                 "/browser": "Browser", "/results": "Results", "/how": "How it works", "/settings": "Settings", "/modelreport": "Model report", "/mypicks": "My picks", "/tickets": "Ticket totals", "/scorecard": "Scorecard", "/modeltest": "Model test", "/backup": "Backup", "/sporty": "SportyBet prices", "/single": "Single pick"}
        if path not in known:
            return None
        here = path + ("?" + urlencode(query, doseq=True) if query else "")
        rows, day = self.state()
        needs_rows = path in ("/", "/fixtures", "/slip", "/mymodel", "/single", "/sim")
        if rows is None and needs_rows:
            self.start_compute()
            body = ("<h1>Getting <i>ready</i></h1><div class='msg'>Calculating predictions… this page opens by itself when they are ready. "
                    "You can use the menu below meanwhile.</div>"
                    "<script>(function(){function t(){fetch('/ready').then(function(r){return r.text();}).then(function(x){if(x==='yes'){location.reload();}else{setTimeout(t,2500);}})"
                    ".catch(function(){setTimeout(t,4000);});}setTimeout(t,2500);})();</script>")
            return shell(known[path], path, body, self.show_quit, self.today_fn(), self._theme(), here, self._strip())
        c = self.conn()
        try:
            cacheable = path in ("/", "/mymodel", "/basketball") and not self._message
            key = None
            remind = backup.reminder(c, self.today_fn()) if path in ("/", "/mymodel") else ""
            if cacheable:   # a few quick taps on the menu must not each rebuild a big page: serve the same page for 15 seconds
                nb = c.execute("SELECT COUNT(*) FROM my_basket").fetchone()[0]
                key = (path, repr(sorted(query.items())), id(rows), day, get_setting(c, "theme", "yellow"), nb, remind)
                hit = self._page_cache.get(key)
                if hit and time.time() - hit[0] < 15:
                    return hit[1]
            msgs = self._take_messages() + (switches.banner(c) if path in ("/", "/fixtures", "/mymodel", "/basketball", "/slip", "/modelreport", "/scorecard") else "")
            theme = get_setting(c, "theme", "yellow")
            body = getattr(self, "_p" + (path.strip("/") or "home"))(c, rows or [], day or self.today_fn(), query)
            strip = statusbar.render(c)
        finally:
            c.close()
        if path == "/fixtures":
            body = (body.replace("</h1>", "</h1>" + FILTER_BAR, 1) if "</h1>" in body else FILTER_BAR + body) + FILTER_JS
        html = shell(known[path], path, msgs + remind + body, self.show_quit, day or self.today_fn(), theme, here, strip)
        if key is not None and not msgs:
            if len(self._page_cache) > 12:
                self._page_cache.clear()
            self._page_cache[key] = (time.time(), html)
        return html

    def _strip(self):
        c = self.conn()
        try:
            return statusbar.render(c)
        finally:
            c.close()

    def _phome(self, c, rows, day, q):
        return self._pmymodel(c, rows, day, q)

    @staticmethod
    def _basket_state(c):
        """({(date, home, away): pick on the slip}, number of picks on the slip)."""
        inb = {(b["date"], b["home"], b["away"]): b["label"] for b in c.execute("SELECT date, home, away, label FROM my_basket")}
        return inb, len(inb)

    def _pfixtures(self, c, rows, day, q, home="/fixtures"):
        dates = sorted({r["date"] for r in rows})[:MAX_DAY_TABS]   # the tab strip scrolls sideways
        pick_day = q.get("d", [""])[0]
        pick_day = pick_day if pick_day in dates else (dates[0] if dates else "")
        league = q.get("league", ["all"])[0]
        sel = q.get("sel", [""])[0]
        inbasket, nbasket = self._basket_state(c)
        tab = q.get("tab", ["pred"])[0]
        tab = tab if tab in ("pred", "stats", "slip") else "pred"
        pp, pdays = q.get("p", [""])[0], q.get("days", [""])[0].strip()
        pdays = pdays if pdays.isdigit() else ""
        range_mode = bool(pp or pdays)
        base = lambda **kw: home + "?" + urlencode({k: v for k, v in {"d": pick_day, "league": league,
                                                                      "p": pp, "days": pdays, **kw}.items() if v})
        tabs = (f"<a class='tab{' on' if pdays == '400' else ''}' href='{escape(base(p='', days='400'))}'>All upcoming</a>") + "".join(
            f"<a class='tab{' on' if d == pick_day and not range_mode else ''}' href='{escape(base(d=d, p='', days=''))}'>"
            f"{'Today' if d == day else date.fromisoformat(d).strftime('%a %d %b')}</a>" for d in dates)
        extra = sorted({r["league"] for r in rows if r["league"] not in LEAGUES})
        europe = ("EX:uefa.", "OA:UEFA")
        every = [c_ for c_ in extra if c_.startswith(europe)] + list(LEAGUES) + [c_ for c_ in extra if not c_.startswith(europe)]
        league = league if league in every else "all"
        lopts = "".join(f"<option value=\"{escape(k)}\"{' selected' if k == league else ''}>{escape(league_name(k) if k != 'all' else 'All leagues')}</option>"
                        for k in ["all"] + every)
        first, last = period_span(pp or "1", pdays, date.fromisoformat(day)) if range_mode else (None, None)
        in_span = (lambda r: first.isoformat() <= r["date"] <= last.isoformat()) if range_mode else (lambda r: r["date"] == pick_day)
        shown = [r for r in rows if in_span(r) and league in ("all", r["league"])]
        picked = next((r for r in rows if sel_key(r) == sel), None)
        body = ""
        for d_ in (sorted({r["date"] for r in shown}) if range_mode else [pick_day]):
            if range_mode:
                body += f"<div class='lg' style='background:var(--accbg)'>{date.fromisoformat(d_).strftime('%A %d %B')}</div>"
            fin_sc = finished_scores(c, [r for r in shown if r["date"] == d_], day)
            fin_keys = set(fin_sc)

            now_hm = datetime.now().strftime("%H:%M")
            favs = fav_set(c)

            def state_of(r):
                if (r["date"], r["home"], r["away"]) in fin_keys:
                    return "fin"
                return "aw" if kicked_off(r["date"], r["time"], day, now_hm) else "up"

            def block(want, controls):
                parts = []
                for code in every:
                    lr = sorted([r for r in shown if r["league"] == code and r["date"] == d_ and state_of(r) == want], key=lambda r: r["time"] or "")
                    if lr:
                        parts.append((country_of(code), (code, lr)))
                return parts, country_groups(
                    parts,
                    lambda g: "".join(f"<div class='lg'>{escape(league_name(code))}</div>" + "".join(
                        (result_line(r, fin_sc[(r["date"], r["home"], r["away"])]) if want == "fin" else "")
                        + match_row(r, base(sel=sel_key(r)), picked is not None and sel_key(r) == sel_key(picked), favs, inbasket) for r in lr) for code, lr in g),
                    lambda c_, g: picked is not None and any(r is picked for _, lr in g for r in lr), controls)

            up_parts, up_html = block("up", True)
            aw_parts, aw_html = block("aw", False)
            fin_parts, fin_html = block("fin", False)
            n_up = sum(len(lr) for _, (_, lr) in up_parts)
            n_aw = sum(len(lr) for _, (_, lr) in aw_parts)
            n_fin = sum(len(lr) for _, (_, lr) in fin_parts)
            fin_rows = [r for _, (_, lr) in fin_parts for r in lr]
            rt, wr = tally(fin_rows, fin_sc)
            body += status_groups(up_html, n_up, fin_html, n_fin, rt, wr, picked is not None and any(r is picked for r in fin_rows), aw_html, n_aw)
        if not body:
            body = "<div class='msg'>No matches for this day. Press Refresh data, then check <a href='/settings'>Settings</a> to see what each source found.</div>"
        here = base(sel=sel_key(picked)) if picked else base()
        pane = f"<div class='pane'>{self._detail(c, picked, day, tab, base, here)}</div>" if picked else ""
        npred = sum(1 for r in shown if r["markets"] or r["odds"] or r.get("elo"))
        count = counter_card(npred, len({country_of(r["league"]) for r in shown}), (f" · {len(shown) - npred} more with no data yet" if len(shown) > npred else "")) if shown else ""
        prange = (f"<form method='get' action='{home}'><input type='hidden' name='league' value=\"{escape(league)}\">"
                  f"{period_chips(pp or '1', pdays, name='p')}</form>")
        return (self.BASKET_JS.replace("__DISPLAY__", "block" if nbasket else "none").replace("__N__", str(nbasket))
                + "<h1>Matches &amp; <i>predictions</i></h1>"
                "<p class='sub'>MARKET = what the bookmakers think (margin removed). APP = our own model. Highlighted = the top pick of each line.</p>"
                f"<div class='mut'>Show a period (today and the coming days), or pick one day below:</div>{prange}"
                f"<div class='split{' has-sel' if picked else ''}'><div class='listcol'><div class='tabs'>{tabs}</div>"
                f"<form class='row' method='get'><input type='hidden' name='d' value='{pick_day}'>"
                f"<select name='league' onchange='this.form.submit()'>{lopts}</select></form>{count}{body}</div>{pane}</div>"
                "<p class='mut'>Estimates from past results and bookmaker odds, never guarantees. Only leagues with downloaded history have an APP line.</p>")

    def _detail(self, c, r, day, tab, base, here):
        """The match pane: predictions, stats or slip tabs."""
        key = sel_key(r)
        tabs = "".join(f"<a class='tab{' on' if t == tab else ''}' href='{escape(base(sel=key, tab=t))}'>{name}</a>"
                       for t, name in (("pred", "Predictions"), ("stats", "Stats"), ("slip", "Slip")))
        head = (f"<a class='back' href='{escape(base())}'>‹ Back to matches</a><h2 style='margin:0'>{escape(r['home'])} – {escape(r['away'])}</h2>"
                f"<div class='mut'>{escape(league_name(r['league']))} · {escape(r['date'])} {escape(r['time'] or '')}</div><div class='tabs'>{tabs}</div>")
        if tab == "stats":
            return head + "".join(f"<h3>{escape(t)}</h3>" + profile_html(team_profile(c, t, day)) for t in (r["home"], r["away"]))
        if tab == "slip":
            return head + self._slip_card(c, here)
        mk, mm = r["markets"], mchances(r)
        cell = lambda v, top: f"<td class='{'top' if top else ''}'>{pct(v)}</td>"
        topm = max("hda", key=mm.get) if mm else None
        topa = max("hda", key=mk.get) if mk else None
        rows_html = "".join(f"<tr><td>{PICK_NAME[k]}</td>{cell(mm[k] if mm else None, k == topm)}{cell(mk[k] if mk else None, k == topa)}</tr>" for k in "hda")
        rows_html += (f"<tr><td>Over 2.5 goals</td>{cell(None, 0)}{cell(mk['over25'] if mk else None, 0)}</tr>"
                      f"<tr><td>Both teams score</td>{cell(None, 0)}{cell(mk['btts'] if mk else None, 0)}</tr>"
                      f"<tr><td>Double chance 1X</td>{cell(mm['h'] + mm['d'] if mm else None, 0)}{cell(mk['dc_1x'] if mk else None, 0)}</tr>")
        why = []
        if mk and mm:
            why.append(f"APP leans {PICK_SHORT[topa]} ({pct(mk[topa])}); MARKET leans {PICK_SHORT[topm]} ({pct(mm[topm])}).")
        elif mm:
            why.append(f"No model for this competition: only the MARKET line is shown ({PICK_SHORT[topm]} {pct(mm[topm])})."
                       + (" The ELO line is a simple strength rating built from league and European cup results." if r.get("elo") else ""))
        elif mk:
            why.append("No bookmaker odds yet for this game: only the APP line is shown.")
        if r["pos_h"] or r["pos_a"]:
            why.append(f"Table: {escape(r['home'])} #{r['pos_h'] or '–'}, {escape(r['away'])} #{r['pos_a'] or '–'}.")
        if r["rest_h"] is not None or r["rest_a"] is not None:
            why.append(f"Rest: {r['rest_h'] if r['rest_h'] is not None else '–'} days vs {r['rest_a'] if r['rest_a'] is not None else '–'} days.")
        if r["unseen"]:
            why.append("⚠ The model has not seen: " + ", ".join(escape(t) for t in r["unseen"]) + ". Fix the name in Settings.")
        explain_html = self._risk_card(r) + self._viti_card(c, r) + self._explain_card(r) + self._news_card(c, r) + self._data_card(c, r)
        btns = ""
        if r["odds"]:
            for src, ch, lab in (("app", mk, "App"), ("market", mm, "Market")):
                if ch and not (src == "app" and r["unseen"]):
                    k = max("hda", key=ch.get)
                    btns += (f"<form method='post' action='/slip/add'><input type='hidden' name='d' value=\"{escape(r['date'])}\">"
                             f"<input type='hidden' name='h' value=\"{escape(r['home'])}\"><input type='hidden' name='a' value=\"{escape(r['away'])}\">"
                             f"<input type='hidden' name='pick' value='{k}'><input type='hidden' name='src' value='{src}'>"
                             f"<input type='hidden' name='next' value=\"{escape(here)}\">"
                             f"<button class='{'go' if src == 'app' else ''}'>Add {PICK_SHORT[k]} @ {r['odds'][k]:.2f} ({lab})</button></form>")
            if r.get("best"):
                tips = " · ".join(f"{PICK_SHORT[k]} <b>{v[0]:.2f}</b>{(' at ' + escape(v[1])) if v[1] else ''}"
                                  f"{' (avg ' + format(r['odds'][k], '.2f') + ')' if r['odds'].get(k) else ''}" for k, v in r["best"].items())
                btns += f"<div class='card' style='width:100%'><div class='k'>Best price found</div><p>{tips}</p><p class='mut'>Same chance, bigger payout: on past games the best bookmaker price was about 5% above the average. Check it is still on offer before you bet.</p></div>"
        else:
            btns = "<p class='mut'>No bookmaker odds for this game yet, so it cannot go on a slip.</p>"
        return (head + "<div class='card'><table class='pt'><tr><th></th><th>MARKET</th><th>APP</th></tr>" + rows_html + "</table></div>"
                + explain_html + "<div class='card'><div class='k'>Notes</div><p>" + " ".join(why) + f"</p></div><div class='btns'>{btns}</div>")

    def _viti_card(self, c, r):
        """What Vitibet (a third opinion) says about this game, if it published a tip."""
        v = vitibet.lookup(c, r["date"], r["home"], r["away"])
        if not v:
            return ""
        top = vitibet.top_pick(v)
        idx = "-" if v["idx"] is None else format(v["idx"], "+.2f")
        return ("<div class='card'><div class='k'>Vitibet says (third opinion)</div><table class='pt'><tr><th></th><th>VITIBET</th></tr>"
                + "".join(f"<tr><td>{PICK_NAME[k]}</td><td class='{'top' if k == top else ''}'>{pct(v[col])}</td></tr>"
                          for k, col in (("h", "p1"), ("d", "px"), ("a", "p2")))
                + f"</table><p class='mut'>Its tip: <b>{escape(v['tip'] or '-')}</b> · score tip <b>{escape(v['tip_score'] or '-')}</b> · INDEX "
                f"{idx}. Source: vitibet.com. Judged on the Results page like the others.</p></div>")

    def _viti_results(self, c):
        items = vitibet.graded(c)
        if not items:
            return ""
        sm = vitibet.summary(items)
        cmp_ = vitibet.compare(c)

        def tile(label, hits, n):
            return (f"<div class='card'><h3>{label}</h3><b style='font-size:26px'>{hits}/{n}</b><div class='mut'>{(hits * 100 // n) if n else 0}% right</div></div>"
                    if n else f"<div class='card'><h3>{label}</h3><div class='mut'>no result yet</div></div>")
        duel = (f"<div class='card'><h3>App v Vitibet</h3><p>{cmp_['n']} finished games both predicted: App right in <b>{cmp_['app']}</b>, "
                f"Vitibet in <b>{cmp_['viti']}</b>.</p></div>" if cmp_["n"] else "")
        return ("<h2>Vitibet <i>record</i></h2><p class='sub'>Every Vitibet tip the app has downloaded, graded when the real score arrives. "
                "Its tip (1X or X2) covers two outcomes, so it is easier to hit than a single pick.</p><div class='grid'>"
                + tile("Top chance", *sm["pick"]) + tile("Its tip (1 / 1X / X2 / 2)", *sm["tip"]) + tile("Score tip's winner", *sm["score"]) + "</div>" + duel)

    def _review_card(self, r):
        mi, dq = r.get("mi"), r.get("dq") or []
        if not mi:
            return ""
        lines = "".join(f"<li>-{p} {escape(w)}</li>" for _, p, w in mi["parts"]) or "<li>nothing taken off</li>"
        flags = "".join(f"<li><b>{'Blocked' if l == 'block' else 'Check'}:</b> {escape(t)}</li>" for l, t in dq) or "<li>all data checks passed</li>"
        return (f"<div class='card'><div class='k'>Match Intelligence: <b>{mi['score']}/100 ({mi['label']})</b></div>"
                f"<ul style='margin:6px 0 0 18px'>{lines}</ul><div class='k' style='margin-top:8px'>Data check</div><ul style='margin:6px 0 0 18px'>{flags}</ul>"
                "<p class='mut'>This score says how complete, fresh and consistent the information is. It is not the chance of anything winning and it is not a tip.</p></div>")

    def _risk_card(self, r):
        rk = r.get("risk")
        if not rk:
            return ""
        items = "".join(f"<li>{escape(t)}</li>" for t in rk["reasons"]) or "<li>no warning signs</li>"
        return self._review_card(r) + (f"<div class='card'><div class='k'>Risk: <b>{rk['level']}</b> ({rk['score']} warning points)</div><ul style='margin:6px 0 0 18px'>{items}</ul>"
                "<p class='mut'>Risk is how far to trust this line, not a prediction. Higher risk = a wider range of what could happen. "
                "The Report page shows how each risk level has actually done.</p></div>")

    def _news_card(self, c, r):
        """Premier League only: key players flagged as injured, doubtful or suspended (FPL feed). A warning, not part of the prediction."""
        if r["league"] != "E0":
            return ""
        blocks = ""
        for t in (r["home"], r["away"]):
            items = ""
            for n in fpl.team_news(c, t):
                odds = "" if n["chance"] is None else f" ({n['chance']}% to play)"
                note = f" · {escape(n['news'])}" if n["news"] else ""
                items += f"<div>{escape(n['player'])} · <b>{fpl.STATUS.get(n['status'], n['status'])}</b>{odds}{note}</div>"
            blocks += f"<p><b>{escape(t)}</b></p>" + (items or "<div class='mut'>no key player flagged</div>")
        return ("<div class='card'><div class='k'>Team news (Fantasy Premier League)</div>" + blocks +
                "<p class='mut'>A warning only: the APP line does not use injuries yet. The market does, so if news is bad for one side, trust MARKET more.</p></div>")

    def _data_card(self, c, r):
        """Exactly which data stands behind the APP line: only games played BEFORE this match date."""
        if not r.get("markets"):
            return ""
        n, first, last = c.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM matches WHERE league=? AND date < ?", (r["league"], r["date"])).fetchone()
        def last5(t):
            his, vals, _ = context.games_of(c, t)
            return c.execute(f"SELECT date, home, away, hg, ag FROM matches WHERE {his} AND date < ? ORDER BY date DESC LIMIT 5", (*vals, r["date"])).fetchall()

        def games(t):
            return "".join(f"<div class='mut'>{escape(g['date'])} · {escape(g['home'])} {g['hg']}–{g['ag']} {escape(g['away'])}</div>" for g in last5(t)) or "<div class='mut'>none</div>"
        used = ("the closing prices of both clubs' <b>past</b> games, in their own leagues (half as much after 30 days) and in earlier cup games (half as much after 60 days), who was at home, and how many goals earlier games of this cup had"
                if r.get("xdiv") else
                "goals scored and conceded, shots on target, corners, points, rating, rest days, who was at home, how long ago each game was (a game counts half as much after about 8 months), "
                "and where they are stored the closing prices of both teams' <b>past</b> games (half as much after 30 days)")
        return ("<div class='card'><div class='k'>Data behind the APP line</div>"
                f"<p>Only <b>games already played before {escape(r['date'])}</b>: {n} results in this {'cup' if r.get('xdiv') else 'league'} ({escape(first or '-')} to {escape(last or '-')}). "
                "Nothing from this game or later is ever used.</p>"
                f"<p><b>Used:</b> {used}.<br>"
                "<b>Not used:</b> this game's own price (it only makes the MARKET line), injuries, line-ups, news, weather.</p>"
                f"<p><b>Latest games of {escape(r['home'])}</b></p>{games(r['home'])}<p><b>Latest games of {escape(r['away'])}</b></p>{games(r['away'])}</div>")

    def _explain_card(self, r):
        """Why the APP line says what it says, in plain words."""
        ex, tie = r.get("explain"), r.get("xdiv")
        if tie:
            h, a = escape(r["home"]), escape(r["away"])
            where = [f"{t}: {escape(league_name(lg))} (tier {divisions.tier(lg)})." if lg else f"{t} is not in a league with prices: its strength comes from earlier cup games alone." for t, lg in zip((h, a), tie["leagues"])]
            lines = [f"Expected goals: <b>{h} {tie['home']:.2f}</b> – <b>{a} {tie['away']:.2f}</b>.", *where,
                     "How strong a club is inside its league comes from the closing prices of its past games there. How far apart the leagues are comes from the prices of earlier cup games between their clubs.",
                     "Most likely scores: " + ", ".join(f"{s} ({p * 100:.0f}%)" for s, p in tie["scores"]) + ".",
                     "This game's own price, injuries and line-ups are not known to the model. In cups clubs often rest players: the bookmakers see that, the model does not."]
            return "<div class='card'><div class='k'>Why the APP says this</div><ul>" + "".join(f"<li>{x}</li>" for x in lines) + "</ul></div>"
        if not ex:
            return ""

        def strength(x, good_high):   # x = multiplier against the league average team
            d = (x - 1) * 100
            if abs(d) < 5:
                return "about average"
            better = (d > 0) == good_high
            return f"{abs(d):.0f}% {'above' if d > 0 else 'below'} average ({'good' if better else 'weak'})"
        h, a = escape(r["home"]), escape(r["away"])

        def conf(n):
            return "plenty of recent games" if n >= 25 else "limited recent games, treat with care" if n >= 10 else "very little recent data, low confidence"
        lines = [
            f"Expected goals: <b>{h} {ex['xg_h']:.2f}</b> – <b>{a} {ex['xg_a']:.2f}</b>.",
            f"{h}: attack {strength(ex['att_h'], True)}, defence {strength(ex['dfn_h'], False)} (goals let in).",
            f"{a}: attack {strength(ex['att_a'], True)}, defence {strength(ex['dfn_a'], False)} (goals let in).",
            f"Playing at home adds about {ex['home_boost'] * 100:.0f}% to the home team's goals in this league.",
            "Most likely scores: " + ", ".join(f"{s} ({p * 100:.0f}%)" for s, p in ex["scores"]) + ".",
            f"Data: {h} has {r.get('recent_h', 0)} league games in the last year ({conf(r.get('recent_h', 0))}); "
            f"{a} has {r.get('recent_a', 0)} ({conf(r.get('recent_a', 0))}).",
            "The expected goals also take in what bookmakers priced each team at in its past games (main leagues), its last 8 games (goals, shots on target, corners, points), its rating and its rest. "
            "This game's own price, injuries and line-ups are not known to the model.",
        ]
        return "<div class='card'><div class='k'>Why the APP says this</div><ul>" + "".join(f"<li>{x}</li>" for x in lines) + "</ul></div>"

    def _slip_card(self, c, here="/slip"):
        picks = c.execute("SELECT * FROM slip_picks ORDER BY date, time, home").fetchall()
        if not picks:
            return "<div class='card'><h3>My slip</h3><p class='mut'>Empty. Open a match and tap Add, or fill it automatically from Build a slip.</p></div>"
        odds = chance = 1.0
        lines = ""
        for p in picks:
            odds *= p["odds"]; chance *= p["chance"]
            lines += (f"<div class='pick'><span><b>{escape(p['home'])}</b> v <b>{escape(p['away'])}</b><br><span class='mut'>{escape(p['date'])} "
                      f"{escape(p['time'] or '')} · {escape(league_name(p['league']))} · following {escape(SOURCE_NAME.get(p['source'], p['source']))}</span></span>"
                      f"<span style='text-align:right'><b class='pos'>{PICK_SHORT[p['pick']]}</b> @ {p['odds']:.2f}<br><span class='mut'>{pct(p['chance'])}</span>"
                      f"<form method='post' action='/slip/remove' style='margin-top:4px'><input type='hidden' name='d' value=\"{escape(p['date'])}\">"
                      f"<input type='hidden' name='h' value=\"{escape(p['home'])}\"><input type='hidden' name='a' value=\"{escape(p['away'])}\">"
                      f"<input type='hidden' name='next' value=\"{escape(here)}\"><button style='padding:4px 10px;font-size:12px'>Remove</button></form></span></div>")
        return (f"<div class='card ticket'><h3>My slip ({len(picks)})</h3>{lines}<div class='row' style='margin-top:12px;justify-content:space-between'>"
                f"<div><div class='k mut'>Combined odds</div><div class='big'>{odds:.2f}</div></div>"
                f"<div><div class='k mut'>Chance all win</div><div class='big'>{chance * 100:.1f}%</div></div>"
                f"<form method='post' action='/slip/clear'><input type='hidden' name='next' value=\"{escape(here)}\"><button>Clear slip</button></form></div>"
                "<p class='mut'>Chance all win multiplies each pick's chance, using the line you followed (App or Market). Estimates, never guarantees.</p></div>")

    def _slip_params(self, q, day):
        """Reads the builder settings from a web query or a posted form; junk falls back to safe defaults."""
        g = lambda k, d="": q.get(k, [d])[0]
        when, days = g("when", "7"), g("days").strip()
        risk = g("risk", "balanced") if g("risk", "balanced") in ("safe", "balanced", "adventurous") else "balanced"
        source = g("source", "market") if g("source", "market") in SOURCES else "market"
        try:
            target = max(1.01, float(g("target", "5")))
        except ValueError:
            target = 5.0
        try:
            max_picks = int(g("max")) or None
        except ValueError:
            max_picks = None
        d0 = date.fromisoformat(day)
        span = period_span(when, days, d0)
        self._slip_days = days if days.isdigit() else ""
        return when, risk, source, target, max_picks, span

    def _count_params(self, q):
        """(sport, number of games, lowest chance, optional target odds) for the build-by-number-of-games mode, or None for the older form."""
        g = lambda k, d="": (q.get(k) or [d])[0]
        if "n" not in q:
            return None
        sport = g("sport", "football") if g("sport", "football") in ("football", "basketball", "both") else "football"
        try:
            n = min(30, max(1, int(float(g("n", "5")))))
        except ValueError:
            n = 5
        try:
            floor = min(0.95, max(0.5, float(g("floor", "80")) / 100))
        except ValueError:
            floor = 0.8
        try:
            target = float(g("target", "")) if g("target", "").strip() else None
            target = target if target and target > 1 else None
        except ValueError:
            target = None
        return sport, n, floor, target

    def _bb_candidates(self, c, floor, first, last):
        """One basketball candidate per forecast game: the app's most likely pick (winner, total or handicap), real price when the bookmaker has one."""
        out = []
        for (d, h, a), m in sorted((self._bb_for_chances(c) or {}).items()):
            if not (first <= d <= last) or not m:
                continue
            odds, lines = self._bb_market_rows(c, {"date": d, "home": h, "away": a})
            best = None
            for r in bbmarkets.options(m, odds, lines):
                if r["group"] == "Team totals" or not floor <= r["p"] < slip_mod.CAP:
                    continue
                if best is None or r["p"] > best["p"]:
                    best = r
            if best:
                info = c.execute("SELECT time, league FROM viti_bb WHERE date=? AND home=? AND away=?", (d, h, a)).fetchone()
                out.append({"sport": "basketball", "date": d, "time": info["time"] if info else "", "league": info["league"] if info else "Basketball",
                            "home": h, "away": a, "label": best["label"], "group": best["group"], "chance": best["p"],
                            "odds": best["odds"] if best["odds"] else 1 / best["p"], "real": bool(best["odds"]), "key": None, "src": "basketball"})
        return out

    def _count_slip(self, c, rows, day, q, cp):
        sport, n, floor, target = cp
        when, risk, _s, _t, _m, span = self._slip_params(q, day)
        first, last = span[0].isoformat(), span[1].isoformat()
        source = (q.get("source") or ["mine"])[0]
        source = source if source in SOURCES else "mine"
        cands = []
        if sport in ("football", "both"):
            cands += football_candidates(rows, source, floor, first, last, learn.adjuster(c) if source == "mine" else None)
        if sport in ("basketball", "both"):
            cands += self._bb_candidates(c, floor, first, last)
        return count_build(cands, n, target), cands

    def _pslip(self, c, rows, day, q):
        cp = self._count_params(q)
        if cp is not None or "run" not in q:
            return self._pslip_count(c, rows, day, q, cp)
        when, risk, source, target, max_picks, span = self._slip_params(q, day)
        wchips = period_chips(when, self._slip_days)
        ropts = "".join(f"<option{' selected' if r == risk else ''}>{r}</option>" for r in ("safe", "balanced", "adventurous"))
        sopts = "".join(f"<option value='{k}'{' selected' if k == source else ''}>{escape(v)}</option>" for k, v in SOURCES.items())
        hidden = "".join(f"<input type='hidden' name='{k}' value='{escape(str(v))}'>" for k, v in
                         (("when", when), ("days", self._slip_days), ("risk", risk), ("source", source), ("target", f"{target:g}"), ("max", max_picks or "")))
        form = ("<div class='card'><form method='get'><input type='hidden' name='run' value='1'>"
                f"<label class='f'>When are you playing? (today and the coming days)</label>{wchips}"
                "<label class='f'>Which sport?</label><div class='chips'><span class='chipb on'>Football</span><span class='chipb mut'>Basketball (later)</span></div>"
                f"<div class='row'><div><label class='f'>Follow</label><select name='source'>{sopts}</select></div>"
                f"<div><label class='f'>How bold?</label><select name='risk'>{ropts}</select></div>"
                f"<div><label class='f'>Target combined odds</label><input name='target' value='{target:g}' size='6'></div>"
                f"<div><label class='f'>Max selections</label><input name='max' value='{max_picks or ''}' placeholder='no limit' size='8'></div></div>"
                "<p class='mut'>Safe: most likely results. Balanced: likely and good value. Adventurous: best value, bigger risk. "
                "Agree only: games where Market and App pick the same result. Only picks with a chance of 85% or more, on matches with real bookmaker odds, are ever used.</p><button class='go'>Build slip →</button></form></div>")
        out = ("<h1>My <i>slip</i></h1><p class='sub'>Collect picks yourself from a match, or let the app fill the slip until your target odds are reached.</p>"
               + self._basket_card(c) + self._slip_card(c, "/slip")) + "<div style='height:14px'></div>" + form
        if q.get("run"):
            s = build_slip(rows, target, risk, max_picks, span[0].isoformat(), span[1].isoformat(), source)
            if not s["picks"]:
                out += "<div class='msg'>No match with real odds and a chance of 85% or more for that choice in that period. Press Refresh data, choose a longer period, or follow another line.</div>"
            else:
                lines = "".join(f"<div class='pick'><span><b>{escape(p['home'])}</b> v <b>{escape(p['away'])}</b><br>"
                                f"<span class='mut'>{escape(p['date'])} {escape(p['time'] or '')} · {escape(league_name(p['league']))}</span></span>"
                                f"<span style='text-align:right'><b class='pos'>{p['pick']}</b> @ {p['odds']:.2f}<br>"
                                f"<span class='mut'>{'market' if source == 'market' else 'model'} {pct(p['chance'])}</span></span></div>" for p in s["picks"])
                note = ("" if s["reached"] else f"<div class='msg err'>Target {target:g} not reached with the matches available. This is the closest slip.</div>")
                out += (f"<div class='card ticket' style='margin-top:14px'><h3>Suggested picks</h3>{lines}"
                        f"<div class='row' style='margin-top:12px;justify-content:space-between'><div><div class='k mut'>Combined odds</div>"
                        f"<div class='big'>{s['odds']:.2f}</div></div><div><div class='k mut'>Chance all win</div>"
                        f"<div class='big'>{s['chance'] * 100:.1f}%</div></div></div>"
                        f"<form method='post' action='/slip/fill' style='margin-top:10px'>{hidden}<button class='go'>Put these on My slip</button></form></div>{note}"
                        "<p class='mut'>The chance that every pick wins is low by design: each pick multiplies the risk. Estimates, never guarantees.</p>")
        return out

    def _pslip_count(self, c, rows, day, q, cp):
        g = lambda k, d="": (q.get(k) or [d])[0]
        when, risk, _s, _t, _m, span = self._slip_params(q, day)
        sport, n, floor, target = cp or ("football", 5, 0.8, None)
        source = g("source", "mine") if g("source", "mine") in SOURCES else "mine"
        wchips = period_chips(when if "when" in q else "1", self._slip_days)
        sel = lambda name, opts, cur: f"<select name='{name}'>" + "".join(f"<option value='{k}'{' selected' if str(k) == str(cur) else ''}>{escape(v)}</option>" for k, v in opts) + "</select>"
        form = ("<div class='card'><form method='get'><input type='hidden' name='run' value='1'>"
                f"<label class='f'>When are you playing? (today and the coming days)</label>{wchips}"
                f"<div class='row'><div><label class='f'>Sport</label>{sel('sport', (('football', 'Football'), ('basketball', 'Basketball'), ('both', 'Both')), sport)}</div>"
                f"<div><label class='f'>Follow</label>{sel('source', SOURCES.items(), source)}</div>"
                f"<div><label class='f'>Number of games</label><input name='n' value='{n}' size='4' inputmode='numeric'></div>"
                f"<div><label class='f'>Lowest chance per pick</label>{sel('floor', ((70, '70%'), (75, '75%'), (80, '80%'), (85, '85%'), (90, '90%')), int(round(floor * 100)))}</div>"
                f"<div><label class='f'>Target odds (optional)</label><input name='target' value='{'' if not target else f'{target:g}'}' size='6' placeholder='none'></div></div>"
                "<p class='mut'>It picks the most likely pick of each game, best first, until it has that many games. My model picks can be any kind: result, double chance, goals, "
                "basketball winner or total points. Football and basketball picks with no bookmaker price are priced at fair odds (1 divided by the chance), flagged below.</p>"
                "<button class='go'>Build slip →</button></form></div>")
        out = ("<h1>My <i>slip</i></h1><p class='sub'>Collect picks yourself from a match, or press Build and the app compiles the slip from its own predictions.</p>"
               + self._basket_card(c) + self._slip_card(c, "/slip")) + "<div style='height:14px'></div>" + form
        if cp is None:
            return out
        if sport in ("basketball", "both") and not self._bb_for_chances(c):
            out += "<div class='msg'>No basketball forecasts yet. Open the Basketball page once, then build again.</div>"
        s, cands = self._count_slip(c, rows, day, q, cp)
        if not s["picks"]:
            return out + f"<div class='msg'>No game has a pick with a chance of {floor * 100:.0f}% or more in that period. Try a lower chance, a longer period or Refresh data.</div>"
        lines = "".join(f"<div class='pick'><span><b>{escape(p['home'])}</b> v <b>{escape(p['away'])}</b><br>"
                        f"<span class='mut'>{ICON[p['sport']]} {escape(p['date'])} {escape(p['time'] or '')} · {escape(league_name(p['league']))}</span></span>"
                        f"<span style='text-align:right'><b class='pos'>{escape(p['label'])}</b> @ {p['odds']:.2f}{'' if p['real'] else ' <span class=mut>(fair)</span>'}<br>"
                        f"<span class='mut'>{p['chance'] * 100:.0f}% chance</span></span></div>" for p in s["picks"])
        nfair = sum(1 for p in s["picks"] if not p["real"])
        note = ""
        if s["short"]:
            note += f"<div class='msg err'>You asked for {s['wanted']} games, but only {len(s['picks'])} have a pick at {floor * 100:.0f}% or more. Nothing was padded in.</div>"
        if nfair:
            note += f"<p class='mut'>{nfair} pick(s) have no bookmaker price here and use fair odds. The real SportyBet price is usually a little lower, so check it before you play.</p>"
        hidden = "".join(f"<input type='hidden' name='{k}' value='{escape(str(v))}'>" for k, v in
                         (("when", when), ("days", self._slip_days), ("source", source), ("sport", sport), ("n", n), ("floor", int(round(floor * 100))), ("target", f"{target:g}" if target else "")))
        out += (f"<div class='card ticket' style='margin-top:14px'><h3>Built from {'My model' if source == 'mine' else SOURCES[source]} ({len(s['picks'])} games)</h3>{lines}"
                f"<div class='row' style='margin-top:12px;justify-content:space-between'><div><div class='k mut'>Combined odds</div>"
                f"<div class='big'>{s['odds']:.2f}</div></div><div><div class='k mut'>Chance all win</div>"
                f"<div class='big'>{s['chance'] * 100:.1f}%</div></div></div>"
                f"<form method='post' action='/slip/fill' style='margin-top:10px'>{hidden}<button class='go'>Put these on My slip</button></form></div>{note}"
                "<p class='mut'>The chance that every pick wins is low by design: each pick multiplies the risk. Estimates, never guarantees.</p>")
        return out

    def _pteam(self, c, rows, day, q):
        names = [r[0] for r in c.execute("SELECT DISTINCT home FROM matches ORDER BY home")]
        head = "<h1>Team <i>profile</i></h1><p class='sub'>Form, table position, rest and home/away record for any team.</p>"
        if not names:
            return head + "<div class='msg'>No teams yet. Press Refresh data.</div>"
        team = q.get("team", [""])[0]
        if team not in names:
            team = rows[0]["home"] if rows and rows[0]["home"] in names else names[0]
        topts = "".join(f"<option value=\"{escape(n)}\"{' selected' if n == team else ''}>{escape(n)}</option>" for n in names)
        return (head + f"<form class='row' method='get'><select name='team' onchange='this.form.submit()'>{topts}</select>"
                "<noscript><button>Go</button></noscript></form>" + profile_html(team_profile(c, team, day)))

    def _pask(self, c, rows, day, q):
        """Ask the model about any two teams. A scratchpad: nothing is saved, locked or graded, and no odds are ever invented."""
        one = lambda k, d="": (q.get(k) or [d])[0].strip()
        num = lambda k: (lambda v: v if v and v > 1 else None)(_float(one(k)))
        known = teamnames.known_names(c)
        dl = "".join(f"<option value=\"{escape(n)}\">" for n in known)
        h, a, when = one("home"), one("away"), one("date", day)
        try:
            date.fromisoformat(when)
        except ValueError:
            when = day
        f = lambda k, t, ph="": f"<div><label class='f'>{t}</label><input name='{k}' value=\"{escape(one(k))}\" placeholder='{ph}' inputmode='decimal' style='width:92px'></div>"
        form = ("<form method='get' action='/ask' class='card' style='margin:10px 0'>"
                f"<div class='row'><div><label class='f'>Home team</label><input name='home' list='askteams' value=\"{escape(h)}\" required></div>"
                f"<div><label class='f'>Away team</label><input name='away' list='askteams' value=\"{escape(a)}\" required></div></div><datalist id='askteams'>{dl}</datalist>"
                f"<div class='row'><div><label class='f'>Date (optional)</label><input type='date' name='date' value='{when}'></div>"
                f"<div><label class='f'>League (optional)</label><input name='league' value=\"{escape(one('league'))}\" placeholder='e.g. E0' style='width:92px'></div></div>"
                "<div class='mut' style='margin-top:6px'>Odds (optional). If the game is already in your list its own odds are used.</div>"
                f"<div class='row'>{f('oh', 'Home', '2.10')}{f('od', 'Draw', '3.40')}{f('oa', 'Away', '3.60')}{f('o25', 'Over 2.5', '1.90')}{f('u25', 'Under 2.5', '1.95')}</div>"
                "<p><button class='go'>Ask the model</button></p></form>")
        head = "<h1>Ask the <i>model</i></h1><p class='sub'>Type two teams and see every chance the model has for the game. This is a scratchpad: nothing here is locked or graded.</p>"
        if not (h and a):
            return head + form
        if h == a:
            return head + form + "<div class='msg'>Pick two different teams.</div>"
        odds, ou, used = None, None, ""
        typed = (num("oh"), num("od"), num("oa"))
        if all(typed):
            odds, used = typed, "your odds"
        else:
            g = next((r for r in rows if r["home"] == h and r["away"] == a and (not one("date") or r["date"] == when) and r.get("odds")), None)
            if g:
                odds, used, when = (g["odds"]["h"], g["odds"]["d"], g["odds"]["a"]), "this game's own odds from your list", g["date"]
                o = c.execute("SELECT over_odds, under_odds FROM fixture_ou WHERE date=? AND home=? AND away=?", (g["date"], h, a)).fetchone()
                ou = (o["over_odds"], o["under_odds"]) if o else None
        if num("o25") and num("u25"):
            ou = (num("o25"), num("u25"))
        r = ask_row(c, h, a, when, one("league") or None, odds, ou)
        out = head + form + f"<h3>{escape(h)} v {escape(a)}</h3>"
        for n in r["notes"]:
            out += f"<div class='msg'>{escape(n)}</div>"
        if not r["breakdown"]:
            return out
        res = lock.result_of(r["breakdown"])
        line = lambda title, v, note="": (f"<div class='hdarow'>" + "".join(f"<div class='hda{' top' if i == max(range(3), key=lambda k: v[k]) else ''}'><span>{n}</span><b>{v[i] * 100:.0f}%</b></div>"
                                                                        for i, n in enumerate(("Home win", "Draw", "Away win"))) + f"</div><div class='mut' style='font-size:12px;margin:2px 0 8px'>{escape(title)}{escape(note)}</div>")
        tabs = []
        if r["p_h"] is not None:
            tabs.append(("App model", (r["p_h"], r["p_d"], r["p_a"]), ""))
        if r["m_h"] is not None:
            tabs.append(("Market (bookmaker price, margin removed)", (r["m_h"], r["m_d"], r["m_a"]), f" · from {used}"))
        if res:
            tabs.append(("My model", res, ""))
        out += "".join(line(t, v, n) for t, v, n in tabs)
        if r["m_h"] is None:
            out += ("<div class='msg'>No odds, so this is the app model alone. In our tests the app model alone is about 0.005 worse than the bookmaker's line in the main leagues "
                    "0.015 worse in small ones and 0.06 worse in cups (log-loss), so treat it as weaker than a game with a price. Type the odds above to bring the market in.</div>")
        own, (inbasket, _) = {}, self._basket_state(c)
        fam = {"Result": mypicks.F_RESULT, "Team to score": mypicks.F_TEAM, "Match goals": mypicks.F_O15, "Halves": mypicks.F_BH}
        out += "<div class='mmb'>" + self._mm_body(c, r, r["breakdown"], own, inbasket, fam) + "</div>"
        league_ok = r["league"] and when >= day
        if league_ok:
            out += (f"<form method='post' action='/ask/track' class='row'><input type='hidden' name='home' value=\"{escape(h)}\"><input type='hidden' name='away' value=\"{escape(a)}\">"
                    f"<input type='hidden' name='date' value='{when}'><input type='hidden' name='league' value=\"{escape(r['league'])}\">"
                    "<button class='go'>Track this game</button> <span class='mut'>adds it to the list so it is predicted, locked and graded like the others</span></form>")
        return out + self.MM_JS

    def _psim(self, c, rows, day, q):
        return simpage.body(c, rows, day, q, league_name)

    def _psettings(self, c, rows, day, q):
        def btn(path, sid, label, cls=""):
            return (f"<form method='post' action='{path}' style='display:inline'><input type='hidden' name='id' value='{sid}'>"
                    f"<button class='{cls}'>{label}</button></form> ")
        cards = ""
        for s in load_sources(c):
            on = bool(s["enabled"])
            cards += (f"<div class='card' style='margin:10px 0{'' if on else ';opacity:.6'}'><div class='row' style='justify-content:space-between'>"
                      f"<div><b>{escape(s['name'])}</b> <span class='mut'>· {escape(KINDS.get(s['kind'], s['kind']))}"
                      f"{' · built in' if s['builtin'] else ''}</span></div><div>"
                      + btn("/sources/test", s["id"], "Test") + btn("/sources/toggle", s["id"], "Turn off" if on else "Turn on")
                      + ("" if s["builtin"] else btn("/sources/delete", s["id"], "Delete")) + "</div></div>"
                      f"<div class='mut' style='word-break:break-all;font-family:ui-monospace,Menlo,monospace;margin:6px 0'>{escape(s['url'])}</div>"
                      f"<div class='mut'>{'Last test' if (s['last_status'] or '').startswith('Test: ') else 'Last refresh'}: {escape(s['last_run'] or 'never')} · {escape((s['last_status'] or 'nothing downloaded yet').removeprefix('Test: '))}</div></div>")
        key = get_setting(c, "oddsapi_key")
        used = get_setting(c, f"oa_calls_{day[:7]}", "0")
        keycard = ("<div class='card'><h3>The Odds API key</h3><p class='mut'>Free key from the-odds-api.com (no card needed). "
                   "It gives upcoming games and bookmaker odds for the Champions League, Europa League and the five big leagues. "
                   "Free plan: 500 credits a month; each Refresh uses about 7.</p>"
                   + (f"<p>Key saved (ends …{escape(key[-4:])}). Credits used this month: {escape(used)} of 500.</p>" if key else "<p class='mut'>No key saved yet.</p>")
                   + "<form method='post' action='/setting' class='row'><input name='oddsapi_key' placeholder='paste key here' style='width:320px'>"
                   "<button class='go'>Save key</button></form></div><div style='height:14px'></div>")
        pk = get_setting(c, "propline_key")
        plused = get_setting(c, f"pl_calls_{day}", "0")
        plcard = ("<div class='card'><h3>PropLine key (a second set of bookmaker odds)</h3><p class='mut'>Free key from prop-line.com (no card needed): 1,000 requests a day. "
                  "The app keeps its odds as a separate line beside the bookmaker line, and Pinnacle's line on its own if your key returns it. "
                  "Press Test on the PropLine source below to see which leagues, bookmakers and markets your key really gets. The key stays on this phone.</p>"
                  + (f"<p>Key saved (ends …{escape(pk[-4:])}). Requests used today: {escape(plused)} of 1,000.</p>" if pk else "<p class='mut'>No key saved yet.</p>")
                  + "<form method='post' action='/setting' class='row'><input name='propline_key' placeholder='paste key here' style='width:320px'>"
                  "<button class='go'>Save key</button></form></div><div style='height:14px'></div>")
        sk, now = get_setting(c, sporty.KEY), datetime.now().astimezone()
        spcard = (f"<div class='card'><h3>SportyBet price key</h3><p class='mut'>Free key from <a href='{sporty.SITE}'>dino.markets</a> (no card needed): {sporty.MONTHLY:,} game checks a month. "
                  "It gives SportyBet Nigeria's prices beside Pinnacle's, for the <a href='/sporty'>SportyBet prices</a> page. The key stays on this phone and is tried as soon as you save it.</p>"
                  + (f"<p>Key saved (ends …{escape(sk[-4:])}). Checks used this month: {sporty.used(c, now):,} of {sporty.MONTHLY:,}.</p>" if sk else "<p class='mut'>No key saved yet.</p>")
                  + "<form method='post' action='/setting' class='row'><input name='sporty_key' placeholder='paste key here' autocapitalize='off' autocorrect='off' autocomplete='off' spellcheck='false' style='width:320px'>"
                  "<button class='go'>Save key</button></form></div><div style='height:14px'></div>")
        ck = get_setting(c, "claude_key")
        rd = get_setting(c, "slip_reader", "auto")
        ropts = "".join(f"<option value='{v}'{' selected' if v == rd else ''}>{t}</option>" for v, t in (("auto", "Automatic (phone reader first; if it finds nothing, a key reader below)"), ("phone", "Phone reader only (free, offline)"), ("gemini", "Gemini only (free key, needs internet)"), ("claude", "Claude only (paid key, needs internet)")))
        readercard = ("<div class='card'><h3>Slip screenshot reader</h3><p class='mut'>The phone reader runs on this phone and costs nothing, but it can misread, so check every line. "
                      "Claude reads more accurately.</p><form method='post' action='/setting' class='row'>"
                      f"<select name='slip_reader'>{ropts}</select><button class='go'>Save</button></form></div><div style='height:14px'></div>")
        mode = get_setting(c, "my_mode", "learned")
        mode = mode if mode in ("learned", "market") else "learned"
        modecard = ("<div class='card'><h3>How My model makes its prediction</h3><p class='mut'>Learned blend: the market's price, plus the app's own model in any league where it has beaten the market on earlier games. "
                    "In tests the market's price alone scored better on win/draw/win than the app's own model (by about 0.005 in the main leagues, 0.01 to 0.015 in the smaller ones and 0.06 in cups), so for now this is the market's price. "
                    "Market-led: always the bookmaker's chances.</p>"
                    "<form method='post' action='/setting' class='row'><select name='my_mode'>"
                    + "".join(f"<option value='{v}'{' selected' if v == mode else ''}>{t}</option>" for v, t in (("learned", "Learned blend (recommended): weights set by the results"), ("market", "Market-led: the bookmaker's chances")))
                    + "</select><button class='go'>Save</button></form></div><div style='height:14px'></div>")
        gk = get_setting(c, "gemini_key")
        geminicard = ("<div class='card'><h3>Gemini key (free: reads slip screenshots)</h3><p class='mut'>Free. Sign in at aistudio.google.com with a Google account, press Get API key, copy it here. "
                      "Google's free plan may use what you send to improve its products, and it has daily limits. The picture is sent only when you press the button, and you check every line before it is saved.</p>"
                      + (f"<p>Key saved (ends …{escape(gk[-4:])}).</p>" if gk else "<p class='mut'>No key saved yet.</p>")
                      + "<form method='post' action='/setting' class='row'><input name='gemini_key' placeholder='paste key here' style='width:320px'>"
                      "<button class='go'>Save key</button></form></div><div style='height:14px'></div>")
        def newskey(name, title, blurb, field):
            k = apifootball.clean_key(get_setting(c, field))
            return (f"<div class='card'><h3>{title}</h3><p class='mut'>{blurb}</p>"
                    + (f"<p>Key saved: {len(k)} characters, ends …{escape(k[-4:])}." + (f" <b>{escape(apifootball.shape(k))}.</b>" if apifootball.shape(k) else "") + "</p>" if k else "<p class='mut'>No key saved yet.</p>")
                    + f"<form method='post' action='/setting' class='row'><input name='{field}' placeholder='paste key here' autocapitalize='off' autocorrect='off' autocomplete='off' spellcheck='false' style='width:320px'>"
                    "<button class='go'>Save key</button></form></div><div style='height:14px'></div>")
        afcard = newskey("apifootball", "API-Football key (free: injuries and starting lineups, saved every day)",
                         "Free, no card: 100 requests a day. " + apifootball.WHERE + " Each Refresh saves the injury lists and the starting elevens "
                         "as history. The history is used to find which missing players are regular starters (team news) and is graded in the calibration test before it changes any chance.", "apifootball_key")
        claudecard = ("<div class='card'><h3>Claude key (reads slip screenshots)</h3><p class='mut'>Optional. With your own key from console.anthropic.com the app can read a "
                      "screenshot of a slip into picks, which you check before they are saved. It costs a little per picture and needs internet. The picture is sent only when you press the button.</p>"
                      + (f"<p>Key saved (ends …{escape(ck[-4:])}).</p>" if ck else "<p class='mut'>No key saved yet.</p>")
                      + "<form method='post' action='/setting' class='row'><input name='claude_key' placeholder='paste key here' style='width:320px'>"
                      "<button class='go'>Save key</button></form></div><div style='height:14px'></div>")
        kopts = "".join(f"<option value='{k}'>{escape(v)}</option>" for k, v in KINDS.items())
        add = ("<div class='card'><h3>Add a source</h3><p class='mut'>Paste the web address of a file in the same layout as one of the types below. "
               "Past results: put {season} (like 2526) and {league} (like E0) in the address. openfootball: {season} (like 2026-27) and {code} (like en.1). "
               "The app only downloads when you press Refresh data.</p><form method='post' action='/sources/add'>"
               "<label class='f'>Name</label><input name='name' style='width:100%'><label class='f'>Type</label>"
               f"<select name='kind'>{kopts}</select><label class='f'>Web address</label><input name='url' style='width:100%'>"
               "<p><button class='go'>Add source</button></p></form></div>")
        known = teamnames.known_names(c)
        rv = teamnames.review(c, day)
        dl = "".join(f"<option value=\"{escape(n)}\">" for n in known)
        aliases = c.execute("SELECT alias, canonical FROM aliases ORDER BY alias").fetchall()
        use = "".join(f"<form method='post' action='/alias' class='pick'><span>{escape(n)}<br><span class='mut'>best guess: {escape(g)}</span></span>"
                      f"<input type='hidden' name='alias' value=\"{escape(n)}\"><input type='hidden' name='canonical' value=\"{escape(g)}\"><button class='go'>Use this</button></form>"
                      for n, g in rv["guesses"])
        fix = ("<div class='card'><h3>Team name fixes</h3><p class='mut'>If two sources spell a team differently, tell the app which name to use. "
               "Clear matches (accents, FC, City, United) are settled for you.</p>"
               + (f"<p class='mut'>Settled automatically just now: {len(rv['auto'])}.</p>" if rv["auto"] else "")
               + (f"<b>Needs your choice ({len(rv['guesses'])})</b>{use}" if rv["guesses"] else "<p class='mut'>Nothing needs your choice.</p>")
               + (f"<details class='cg' style='margin:8px 0'><summary class='mut'>{len(rv['nohistory'])} team(s) with no past matches (no APP line, nothing to fix)</summary>"
                  f"<p class='mut'>{', '.join(escape(u) for u in rv['nohistory'])}</p></details>" if rv["nohistory"] else "")
               + "<details class='cg' style='margin:8px 0'><summary class='mut'>Fix a name by hand</summary><form method='post' action='/alias' class='row'><div><label class='f'>Name as the source writes it</label><input name='alias'></div>"
               f"<div><label class='f'>Name the app uses</label><input name='canonical' list='teams'><datalist id='teams'>{dl}</datalist></div>"
               "<button class='go'>Save fix</button></form></details>"
               + "".join(f"<div class='pick'><span>{escape(a['alias'])}</span><span class='mut'>→ {escape(a['canonical'])}</span></div>" for a in aliases)
               + "</div>")
        every = ("<div class='card' style='margin:10px 0'><h3>Re-download everything</h3><p class='mut'>The Refresh button at the top of each page updates only the newest season. "
                 "Use this now and then: it downloads every old season again (slow).</p>"
                 "<form method='post' action='/refresh' class='row'><input type='hidden' name='scope' value='full'><input type='hidden' name='next' value='/settings'>"
                 "<button>Re-download all seasons</button></form></div>")
        def group(title, note, inner, open_=False):
            return f"<details class='cg'{' open' if open_ else ''}><summary><b>{title}</b> <span class='mut'>· {note}</span></summary>{inner}</details>"
        return ("<h1><i>Settings</i></h1><p class='sub'>Tap a group to open it. Nothing is downloaded until you press Refresh data.</p>"
                f"<p class='mut' id='ver'>{escape(version.label())}</p>"
                + (backup.TYPE_AGAIN if q.get("loaded") and not any(get_setting(c, k) for k in ("oddsapi_key", "propline_key", sporty.KEY)) else "")
                + group("App lock", "PIN and fingerprint", applock.card())
                + group("Backup", "save your record, load it back", backup.card(c, self.today_fn()), q.get("open") == ["backup"])
                + group("Menu and refresh", "other pages, refresh buttons", f"{every}", True)
                + group("Calculation switches", "turn each correction step on or off", switches.card(c))
                + group("My model prediction mode", "learned blend or market-led", modecard)
                + group("Slip readers and data keys", "phone, Gemini, API-Football, Claude", f"{readercard}{geminicard}{afcard}{claudecard}")
                + group("Data sources", "odds key, sources, add a source", f"{spcard}{keycard}{plcard}{cards}{add}")
                + group("Team name fixes", "when two sources spell a team differently", fix))

    def _pbackup(self, c, rows, day, q):
        return backup.page(self._bk)

    def handle_post(self, path, form):
        """Settings actions. Returns where to go next. Problems are shown as a message, never raised."""
        one = lambda k: (form.get(k) or [""])[0]
        c = self.conn()
        try:
            try:
                sid = int(one("id") or 0)
            except ValueError:
                sid = 0
            if path == "/sources/add":
                add_source(c, one("name"), one("kind"), one("url"))
                self._set_message("Source added. Press Refresh data to use it.")
            elif path == "/sources/toggle":
                cur = [s for s in load_sources(c) if s["id"] == sid]
                if cur:
                    set_enabled(c, sid, not cur[0]["enabled"])
            elif path == "/sources/delete":
                delete_source(c, sid)
            elif path == "/sources/test":
                cur = [s for s in load_sources(c) if s["id"] == sid]
                if cur:
                    text = probe(cur[0], fetch=self.fetch_fn, fetch_conn=c)
                    c.execute("UPDATE sources SET last_status=?, last_run=? WHERE id=?",
                              ("Test: " + text, date.today().isoformat(), sid))
                    c.commit()
            elif path == "/setting":
                if "oddsapi_key" in form:
                    set_setting(c, "oddsapi_key", one("oddsapi_key").strip())
                    self._set_message("API key saved. Press Refresh data to load games and odds.")
                if "propline_key" in form:
                    set_setting(c, "propline_key", one("propline_key").strip())
                    self._set_message("PropLine key saved. Press Test on the PropLine source to see what it returns, then Refresh data.")
                if "sporty_key" in form:
                    key = "".join(one("sporty_key").split())
                    set_setting(c, sporty.KEY, key)
                    if key:              # try it now, so a wrong key is known at once
                        said = sporty.probe(c, self.fetch_fn or _http_get)
                        fine = said.startswith("OK")
                        self._set_message("SportyBet price key saved. " + (said[4:5].upper() + said[5:] + ". Open SportyBet prices and press Check now." if fine else "The test did not pass: " + said.replace("failed: ", "") + "."), not fine)
                    else:
                        self._set_message("SportyBet price key removed.")
                if one("slip_reader") in ("auto", "phone", "gemini", "claude"):
                    set_setting(c, "slip_reader", one("slip_reader"))
                if "gemini_key" in form:
                    set_setting(c, "gemini_key", one("gemini_key").strip())
                    self._set_message("Gemini key saved. You can now read slip screenshots in My picks.")
                if "apifootball_key" in form:
                    key = apifootball.clean_key(one("apifootball_key"))
                    set_setting(c, "apifootball_key", key)
                    if key:              # try it now: a wrong key used to fail quietly on every refresh
                        said = apifootball.probe(c, self.fetch_fn or _http_get, key, date.today().isoformat())
                        if said.startswith("OK"):
                            self._set_message(f"API-Football key works ({said[4:].split('. ')[0]}). Press Refresh data to save the injury lists and lineups.")
                        else:
                            self._set_message("API-Football key saved, but the test did not pass. " + said.replace("failed: ", ""), True)
                    else:
                        self._set_message("API-Football key removed.")
                if "claude_key" in form:
                    set_setting(c, "claude_key", one("claude_key").strip())
                    self._set_message("Claude key saved. You can now read slip screenshots in My picks.")
                if one("sw_key") in switches.KEYS:
                    switches.set_(c, one("sw_key"), one("sw_val") == "1")
                    c.commit()
                    self._page_cache.clear()
                    if not self.recompute_now():
                        self._set_message("Switch saved. A calculation is running; press Refresh data to apply it everywhere.")
                if one("my_mode") in ("learned", "market"):
                    set_setting(c, "my_mode", one("my_mode"))
                    self._page_cache.clear() if hasattr(self, "_page_cache") else None
                    self._set_message("My model mode saved.")
                if one("theme") in ("yellow", "green"):
                    set_setting(c, "theme", one("theme"))
            elif path == "/mypicks/add":
                rows_now = self.state()[0] or []
                bb_now = self._bb_for_chances(c)
                n, bad = mypicks.add_slip(c, one("ticket").strip() or "my-slip", one("placed").strip(), one("picks"),
                                          chance_fn=lambda h, a, m, p: pricecheck.leg_chance(c, rows_now, h, a, m, p, bb_now))
                self._set_message(f"Added {n} pick(s)." + (f" Could not read {len(bad)} line(s): {'; '.join(bad)}" if bad else ""), bool(bad) and not n)
            elif path == "/mypicks/stake":
                if not ticketbook.set_stake(c, one("ticket"), one("stake")):
                    self._set_message("That stake is not a number.", True)
                c.commit()
            elif path == "/mypicks/stakeall":
                n = ticketbook.fill_stake(c, one("stake"))
                c.commit()
                self._set_message(f"Stake added to {n} ticket(s)." if n else "Type a stake above 0 first, or every ticket already has one.", not n)
            elif path == "/mypicks/result":
                if not mypicks.set_result(c, sid, one("result")):
                    self._set_message("That result is not one I know.", True)
            elif path in ("/slip/add", "/slip/remove", "/slip/clear", "/slip/fill"):
                self._slip_post(c, path, form, one)
            elif path == "/ask/track":
                lg = one("league")
                if lg and one("home") and one("away") and one("date"):
                    c.execute("INSERT OR IGNORE INTO fixtures (date,time,league,home,away) VALUES (?,?,?,?,?)", (one("date"), "", lg, one("home"), one("away")))
                    c.commit()
                    self._set_message(f"{one('home')} v {one('away')} is now in your list. Press Refresh to predict it.")
                return "/"
            elif path == "/alias":
                add_alias(c, one("alias"), one("canonical"))
                self._set_message("Team name fix saved. Press Refresh data to apply it.")
        except ValueError as e:
            self._set_message(str(e), True)
        finally:
            c.close()
        nxt = one("next")
        if nxt.startswith("/") and not nxt.startswith("//") and "\\" not in nxt and "\n" not in nxt and "\r" not in nxt:
            return nxt   # back to the page the person was on
        return "/slip" if path.startswith("/slip") else "/tickets" if path.startswith("/mypicks/stake") else "/mypicks" if path.startswith("/mypicks") else "/settings"

    def _psporty(self, c, rows, day, q):
        return sporty.render(c, running=self._sp["progress"] if self._sp["running"] else None)

    def _psingle(self, c, rows, day, q):
        today = self.today_fn()
        return onepick.render(c, rows if day == today else None, today, league_name=league_name)

    def _pscorecard(self, c, rows, day, q):
        from scoresense import scorecard
        return scorecard.render(c, day)

    def _pmodeltest(self, c, rows, day, q):
        from scoresense import modeltest
        st = dict(self._mt)
        sport = q.get("sport", [""])[0]
        if sport in modeltest.MODELS:
            st["sport"] = sport
            st["keys"] = None if sport != self._mt.get("sport") else st.get("keys")
        return modeltest.render(c, st)

    AUTOTEST_EVERY = 7 * 86400          # seconds between the automatic Model tests

    def handle_autotest(self, now=None):
        """Once a week, runs the football Model test in the background (App model, Learned blend, market: the rows that refresh Learned blend's league shares
        and the proven-signal tests). Skipped when the switch is off, when a week has not passed, or when a refresh or another test is running (it tries again next time).
        The shares are adopted by the same walk-forward proof as a manual run. Returns True when a run was started."""
        from scoresense import switches
        now = time.time() if now is None else now
        c = self.conn()
        try:
            if not switches.on(c, "autotest"):
                return False
            try:
                last = float(get_setting(c, "autotest_at", "0") or 0)
            except ValueError:
                last = 0.0
            if now - last < self.AUTOTEST_EVERY:
                return False
            if not self.handle_modeltest("football", "2000", ["market", "app", "learned"]):
                return False
            set_setting(c, "autotest_at", str(now))
            c.commit()
            return True
        finally:
            c.close()

    def handle_modeltest(self, sport, size, keys):
        """Starts a model test in the background (one at a time, never alongside a refresh)."""
        from scoresense import modeltest
        with self._lock:
            if self._mt["running"] or self._busy:
                return False
            self._mt.update(running=True, progress=(0, 1), error=None, sport=sport, size=size, keys=keys)

        def job():
            try:
                c = self.conn()
                try:
                    res = modeltest.run(c, sport, size, keys, progress=lambda d, n: self._mt.update(progress=(d, n)))
                    modeltest.save(c, res)
                finally:
                    c.close()
            except Exception as e:
                self._mt["error"] = str(e)[:300]
            finally:
                self._mt["running"] = False
        threading.Thread(target=job, daemon=True).start()
        return True

    def handle_search(self, q):
        rows, day = self.state()
        c = self.conn()
        try:
            names = dict(LEAGUES)
            for r in rows or []:
                names.setdefault(r["league"], league_name(r["league"]))
            return {"q": q, "groups": search_mod.search(c, rows or [], q, names, day or "")}
        finally:
            c.close()

    def handle_fav(self, form):
        """Star or un-star one game."""
        one = lambda k: (form.get(k) or [""])[0]
        d, h, a = one("d"), one("h"), one("a")
        if not (d and h and a):
            return 400, {"error": "Missing game."}
        c = self.conn()
        try:
            if one("on") == "1":
                c.execute("INSERT OR IGNORE INTO fav_games (date, home, away) VALUES (?,?,?)", (d, h, a))
            else:
                c.execute("DELETE FROM fav_games WHERE date=? AND home=? AND away=?", (d, h, a))
            c.commit()
            self._page_cache.clear()
            return 200, {"count": c.execute("SELECT COUNT(*) FROM fav_games").fetchone()[0]}
        finally:
            c.close()

    def handle_basket(self, path, form):
        """Add to / remove from / clear the slip of picks chosen on My model. The label and the chance come from the app's own rows, never from the form."""
        one = lambda k: (form.get(k) or [""])[0]
        c = self.conn()
        try:
            if path == "/basket/clear":
                c.execute("DELETE FROM my_basket")
            elif path == "/basket/remove":
                c.execute("DELETE FROM my_basket WHERE date=? AND home=? AND away=?", (one("d"), one("h"), one("a")))
            elif path == "/basket/add":
                rows, _ = self.state()
                r = next((x for x in rows or [] if (x["date"], x["home"], x["away"]) == (one("d"), one("h"), one("a"))), None)
                if r is None:                  # a basketball game: the line the Basketball page just worked out
                    m = (self._bb_mine or {}).get((one("d"), one("h"), one("a")))
                    g = {"date": one("d"), "home": one("h"), "away": one("a")}
                    odds, lines = self._bb_market_rows(c, g)
                    hit = next((x for x in bbmarkets.options(m, odds, lines) if x["label"] == one("l")), None) if m else None
                    if not hit:
                        return 400, {"error": "That pick is not on the list for this game."}
                    info = c.execute("SELECT time, league FROM viti_bb WHERE date=? AND home=? AND away=?", (g["date"], g["home"], g["away"])).fetchone()
                    info = info or c.execute("SELECT '' AS time, league FROM bb_odds WHERE date=? AND home=? AND away=?", (g["date"], g["home"], g["away"])).fetchone()
                    c.execute("INSERT OR REPLACE INTO my_basket VALUES (?,?,?,?,?,?,?,?,?,?)",
                              (g["date"], info["time"] if info else "", info["league"] if info else "Basketball", g["home"], g["away"], hit["label"],
                               "Basketball " + hit["group"].lower(), hit["p"], "basketball", datetime.now().isoformat(timespec="seconds")))
                    c.commit()
                    return 200, {"count": c.execute("SELECT COUNT(*) FROM my_basket").fetchone()[0]}
                adjf = learn.adjuster(c)
                hit = None
                for g in (r.get("breakdown") or []) if r else []:
                    for x in g["rows"]:
                        if x["label"] == one("l"):
                            hit = (x, adjf(x["p"], x["label"]))
                if not hit:
                    return 400, {"error": "That pick is not on the list for this game."}
                c.execute("INSERT OR REPLACE INTO my_basket VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (r["date"], r["time"], r["league"], r["home"], r["away"], hit[0]["label"], learn.kind_of(hit[0]["label"]), hit[1], hit[0]["src"],
                           datetime.now().isoformat(timespec="seconds")))
                pricelog.log_leg(c, r, hit[0]["label"])      # the price and fair chance now, to compare with the closing price later
                g_ = confidence.grade(hit[1], r.get("risk"), (r.get("mi") or {}).get("score"))
                gradelog.log(c, r["date"], r["home"], r["away"], hit[0]["label"], "football", hit[1], g_["letter"], g_["score"])   # kept to test the grades later
                one_x2 = {"Home win": "h", "Away win": "a"}.get(hit[0]["label"])
                if one_x2:             # a plain win leg is followed and graded on Results, the same as a leg added with + Slip
                    track.record(c, r, one_x2, "mine", str(self.today_fn()))
            c.commit()
            return 200, {"count": c.execute("SELECT COUNT(*) FROM my_basket").fetchone()[0]}
        finally:
            c.close()

    def _basket_card(self, c):
        picks = c.execute("SELECT * FROM my_basket ORDER BY date, time, home").fetchall()
        if not picks:
            return ""
        rows, _ = self.state()
        by_game = {(r["date"], r["home"], r["away"]): r for r in rows or []}
        chance = 1.0
        lines, legs = "", []
        for p in picks:
            chance *= p["chance"]
            g = confidence.grade(p["chance"], (by_game.get((p["date"], p["home"], p["away"])) or {}).get("risk"),
                                 (((by_game.get((p["date"], p["home"], p["away"])) or {}).get("mi")) or {}).get("score"))
            legs.append({"id": (p["home"], p["away"], p["label"]), "p": p["chance"], "score": g["score"], "letter": g["letter"]})
            lines += (f"<div class='pick'><span><b>{escape(p['home'])}</b> v <b>{escape(p['away'])}</b><br><span class='mut'>{escape(p['date'])} {escape(p['time'] or '')} · "
                      f"{escape(league_name(p['league']))}</span></span><span style='text-align:right'><b class='pos'>{escape(p['label'])}</b>"
                      f"<span class='gr g{g['letter']}' title='{escape(g['name'])}: {g['score']:.0f}/100'>{g['letter']}</span><br>"
                      f"<span class='mut'>{p['chance'] * 100:.0f}% · fair odds {1 / p['chance']:.2f}</span>"
                      f"<br><button type='button' class='rmb' data-d=\"{escape(p['date'])}\" data-h=\"{escape(p['home'])}\" data-a=\"{escape(p['away'])}\" style='padding:4px 10px;font-size:12px;margin-top:4px'>Remove</button></span></div>")
        t = confidence.ticket(legs)
        weak = t["weakest"]
        notes = (f"<div class='msg' style='margin-top:10px'><b>Weakest leg:</b> {escape(weak['id'][0])} v {escape(weak['id'][1])}, {escape(weak['id'][2])} "
                 f"({weak['p'] * 100:.0f}%, grade {weak['letter']})."
                 + (f" <b>Without it</b> all win {t['without_weakest'] * 100:.1f}% instead of {t['all_win'] * 100:.1f}%." if t["without_weakest"] is not None else "") + "</div>")
        if t["too_long"]:
            keep = t["by_legs"][confidence.LEGS_WARN - 1]
            notes = (f"<div class='msg err' style='margin-top:10px'><b>{len(picks)} legs are a lot.</b> Every leg multiplies the chance down: all win {t['all_win'] * 100:.1f}%. "
                     f"Keeping only your best {confidence.LEGS_WARN} gives {keep['chance'] * 100:.1f}%.</div>") + notes
        steps = "".join(f"<span style='margin-right:10px'>{x['legs']} legs {x['chance'] * 100:.0f}%</span>" for x in t["by_legs"][:8])
        return (f"<div class='card ticket' id='basketcard'><h3>Picked from My model ({len(picks)})</h3>{lines}"
                f"<div class='row' style='margin-top:12px;justify-content:space-between'><div><div class='k mut'>Chance all win</div><div class='big'>{chance * 100:.1f}%</div></div>"
                f"<div><div class='k mut'>Fair odds together</div><div class='big'>{1 / chance:.2f}</div></div>"
                "<button type='button' id='basketclear'>Clear</button></div>"
                + notes + f"<p class='mut' style='font-size:12px'>Your strongest legs first: {steps}</p>"
                "<p class='mut'>A to D is how much to trust a pick: its chance minus points for warning signs. It ranks risk, it does not remove it: even an A loses about one time in ten. "
                "One pick per game. Take a screenshot of this card. Check the real prices on SportyBet. Estimates, never guarantees.</p></div>"
                "<script>(function(){function go(p,b){return fetch(p,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:b}).then(function(){location.reload();});}"
                "document.querySelectorAll('.rmb').forEach(function(x){x.onclick=function(){go('/basket/remove','d='+encodeURIComponent(x.dataset.d)+'&h='+encodeURIComponent(x.dataset.h)+'&a='+encodeURIComponent(x.dataset.a));};});"
                "var cl=document.getElementById('basketclear');if(cl)cl.onclick=function(){go('/basket/clear','x=1');};})();</script>")

    def handle_parse(self, form):
        """Turns text found by the phone's own reader into pick lines."""
        text = (form.get("text") or [""])[0][:20000]
        lines, bad = slipocr.parse(text)
        return 200, {"lines": lines, "bad": bad, "raw": text[:3000], "ticket": slipocr.ticket_id(text), "placed": slipocr.placed_date(text)}

    def _bb_slip_price(self, c, day):
        """(home, away) -> the bookmakers' home-win chance for a coming basketball game under the slip's spelling, or None."""
        rows = [dict(r) for r in c.execute("SELECT date, home, away, odds_h, odds_a FROM bb_odds WHERE date>=? AND odds_h>1 AND odds_a>1 ORDER BY date", (day,))]

        def price(home, away):
            r = pricecheck.find_game(None, rows, home, away)
            return widgetfeed._fair(r["odds_h"], r["odds_a"]) if r else None
        return price

    def handle_prices(self, form):
        """The price check of the lines read from a slip (or typed): nothing is saved."""
        legs, bad = [], []
        for ln in (form.get("picks") or [""])[0].splitlines()[:60]:
            parts = [x.strip() for x in ln.split("|")]
            if len(parts) > 4 and any(x.lower() in ("won", "lost") for x in parts[4:]):
                continue                      # already finished: there is no price left to check
            got, b = mypicks.parse_lines(" | ".join(parts[:4])) if ln.strip() else ([], [])
            legs += got
            bad += b
        if not legs:
            return 200, {"html": "", "legs": 0, "bad": bad}
        rows, day = self.state()
        if rows is None:
            self.start_compute()
            return 200, {"html": "<div class='mut' style='margin-top:8px'>The app is still working out today's chances. Try again in a moment.</div>", "legs": len(legs), "bad": bad}
        c = self.conn()
        try:
            day = day or self.today_fn()
            res = pricecheck.check(c, rows, legs, bbmarkets.anchored(c, self._bb_for_chances(c)), self._bb_slip_price(c, day))
            age = dataquality.context(c, day)["feed_age_h"]
        finally:
            c.close()
        return 200, {"html": pricecheck.render(res, age), "legs": len(legs), "bad": bad}

    def handle_addmany(self, form):
        """Adds several slips at once: the form carries parallel lists ticket / placed / picks, one entry per slip."""
        tickets, placed, picks = form.get("ticket") or [], form.get("placed") or [], form.get("picks") or []
        c = self.conn()
        try:
            rows_now = self.state()[0] or []
            bb_now = self._bb_for_chances(c)
            total, bad, slips, seen = 0, [], 0, 0
            for i, text in enumerate(picks[:50]):
                if not text.strip():
                    continue
                t = (tickets[i] if i < len(tickets) else "").strip() or "my-slip"
                n, b, found = mypicks.add_slip(c, t, (placed[i] if i < len(placed) else "").strip(), text,
                                               chance_fn=lambda h, a, m, p: pricecheck.leg_chance(c, rows_now, h, a, m, p, bb_now), detail=True)
                seen += found
                total += n
                slips += 1 if n else 0
                bad += [f"{t}: {x}" for x in b]
            self._page_cache.clear()
        finally:
            c.close()
        again = seen - total
        self._set_message((f"Added {total} new pick(s) from {slips} slip(s)." if total else "Nothing new to add.")
                          + (f" {again} leg(s) were already saved from before, so they were skipped." if again > 0 else "")
                          + (f" Could not read {len(bad)} line(s): {'; '.join(bad)}" if bad else ""), bool(bad) and not total)
        return 200, {"added": total, "slips": slips, "bad": bad, "again": max(0, again)}

    def handle_read(self, form):
        """Reads one screenshot with the user's own Claude or Gemini key. Returns (http status, dict). The key never leaves this machine except to that API."""
        c = self.conn()
        try:
            ck, gk, reader = get_setting(c, "claude_key"), get_setting(c, "gemini_key"), get_setting(c, "slip_reader", "auto")
        finally:
            c.close()
        use_gemini = reader == "gemini" or (reader != "claude" and not ck and bool(gk))
        try:
            media, data = slipread.split_data_url((form.get("img") or [""])[0])
            if use_gemini:
                lines, bad = slipread.read_slip_gemini(data, media, gk, post=self.gemini_post)
            else:
                lines, bad = slipread.read_slip(data, media, ck, post=self.claude_post)
        except ValueError as e:
            return 400, {"error": str(e).replace("Add your Claude API key in Settings first.", "Add a Gemini key (free) or a Claude key in Settings first.")}
        return 200, {"lines": lines, "bad": bad}

    def _slip_post(self, c, path, form, one):
        rows, day = self.state()
        rows = rows or []
        if path == "/slip/clear":
            c.execute("DELETE FROM slip_picks")
        elif path == "/slip/remove":
            c.execute("DELETE FROM slip_picks WHERE date=? AND home=? AND away=?", (one("d"), one("h"), one("a")))
            c.execute("DELETE FROM my_basket WHERE date=? AND home=? AND away=? AND kind='Result' AND label IN ('Home win','Away win')", (one("d"), one("h"), one("a")))
        elif path == "/slip/add":
            r = next((x for x in rows if (x["date"], x["home"], x["away"]) == (one("d"), one("h"), one("a"))), None)
            k, src = one("pick"), one("src")
            ch = None if r is None else (r["markets"] if src == "app" and not r["unseen"] else mchances(r) if src == "market" else None)
            if r and r["odds"] and ch and k in ("h", "d", "a") and src in ("app", "market"):   # odds and chances come from our own data, never from the form
                c.execute("INSERT OR REPLACE INTO slip_picks VALUES (?,?,?,?,?,?,?,?,?)",
                          (r["date"], r["time"], r["league"], r["home"], r["away"], k, r["odds"][k], ch[k], src))
                track.record(c, r, k, src, str(self.today_fn()))
                label = {"h": "Home win", "a": "Away win"}.get(k)
                if label:              # one list of legs: a + Slip leg also shows on the My model slip
                    c.execute("INSERT OR REPLACE INTO my_basket VALUES (?,?,?,?,?,?,?,?,?,?)",
                              (r["date"], r["time"], r["league"], r["home"], r["away"], label, "Result", ch[k], src, datetime.now().isoformat(timespec="seconds")))
                self._set_message(f"Added {PICK_SHORT[k]} for {r['home']} v {r['away']} to My slip.")
            else:
                self._set_message("That game cannot go on a slip (no odds or no prediction yet).", True)
        elif path == "/slip/fill" and self._count_params(form) is not None:
            s, _c = self._count_slip(c, rows, day or str(self.today_fn()), form, self._count_params(form))
            c.execute("DELETE FROM my_basket")
            for p in s["picks"]:
                kind = ("Basketball " + p["group"].lower()) if p["sport"] == "basketball" else (learn.kind_of(p["label"]) or "Result")
                c.execute("INSERT OR REPLACE INTO my_basket VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (p["date"], p["time"], p["league"], p["home"], p["away"], p["label"], kind, p["chance"], p["src"], datetime.now().isoformat(timespec="seconds")))
                r = next((x for x in rows if (x["date"], x["home"], x["away"]) == (p["date"], p["home"], p["away"])), None) if p["sport"] == "football" else None
                if r and p.get("key"):
                    track.record(c, r, p["key"], "mine", str(self.today_fn()))
            self._set_message(f"My slip now has {len(s['picks'])} picks." if s["picks"] else "Nothing to put on the slip for that choice.", not s["picks"])
        elif path == "/slip/fill":
            when, risk, source, target, max_picks, span = self._slip_params(form, day or self.today_fn())
            s = build_slip(rows, target, risk, max_picks, span[0].isoformat(), span[1].isoformat(), source)
            c.execute("DELETE FROM slip_picks")
            for p in s["picks"]:
                c.execute("INSERT OR REPLACE INTO slip_picks VALUES (?,?,?,?,?,?,?,?,?)",
                          (p["date"], p["time"], p["league"], p["home"], p["away"], p["key"], p["odds"], p["chance"], source))
                r = next((x for x in rows if (x["date"], x["home"], x["away"]) == (p["date"], p["home"], p["away"])), None)
                if r:
                    track.record(c, r, p["key"], source, str(self.today_fn()))
            self._set_message(f"My slip now has {len(s['picks'])} picks." if s["picks"] else "Nothing to put on the slip for that choice.", not s["picks"])
        c.commit()

    def _bb_market_p(self, c, g):
        """The bookmaker's home-win chance (margin removed) for a basketball game, or None."""
        try:
            odds = c.execute("SELECT home, away, odds_h, odds_a FROM bb_odds WHERE date=?", (g["date"],)).fetchall()
        except Exception:
            return None
        teams = {x for r in odds for x in (r["home"], r["away"])}
        h, a = bball.find_team(g["home"], teams), bball.find_team(g["away"], teams)
        r = next((r for r in odds if r["home"] == h and r["away"] == a), None) if h and a else None
        if not r or not r["odds_h"] or not r["odds_a"]:
            return None
        ih, ia = 1 / r["odds_h"], 1 / r["odds_a"]
        return ih / (ih + ia)

    def _bb_market_row(self, c, g, m):
        """MARKET line for a basketball game: bookmaker odds with the margin removed, when The Odds API has the game."""
        try:
            odds = c.execute("SELECT home, away, odds_h, odds_a FROM bb_odds WHERE date=?", (g["date"],)).fetchall()
        except Exception:
            return ""
        teams = {x for r in odds for x in (r["home"], r["away"])}
        h, a = bball.find_team(g["home"], teams), bball.find_team(g["away"], teams)
        r = next((r for r in odds if r["home"] == h and r["away"] == a), None) if h and a else None
        if not r:
            return ""
        ih, ia = 1 / r["odds_h"], 1 / r["odds_a"]
        ph, pa = ih / (ih + ia), ia / (ih + ia)
        top = "h" if ph >= pa else "a"
        return (f"<tr><td>MARKET</td><td class='{'top' if top == 'h' else ''}'>{pct(ph)} <span class='mut'>@{r['odds_h']:.2f}</span></td>"
                f"<td class='{'top' if top == 'a' else ''}'>{pct(pa)} <span class='mut'>@{r['odds_a']:.2f}</span></td><td>-</td></tr>")

    BB_OPT_JS = ("<style>.obtn{padding:4px 10px;border:.5px solid var(--line);border-radius:8px;font-size:12px;cursor:pointer;color:inherit}.obtn.on{background:var(--acc);color:var(--on)}</style>"
                 "<script>document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('span.obtn');if(!b)return;var c=b.closest('.card');if(!c)return;"
                 "c.querySelectorAll('span.obtn').forEach(function(x){x.classList.toggle('on',x===b);});"
                 "c.querySelectorAll('.ogrp').forEach(function(t){t.style.display=t.dataset.g===b.dataset.g?'':'none';});});</script>")
    BB_GROUPS = ("Winner", "Total points", "Handicap", "Team totals")

    def _bb_market_rows(self, c, g):
        """The bookmaker's winner prices and total-points / handicap lines for a basketball game (names matched the way the MARKET line does)."""
        try:
            odds = c.execute("SELECT home, away, odds_h, odds_a FROM bb_odds WHERE date=?", (g["date"],)).fetchall()
        except Exception:
            return None, {}
        teams = {x for r in odds for x in (r["home"], r["away"])}
        h, a = bball.find_team(g["home"], teams), bball.find_team(g["away"], teams)
        r = next((r for r in odds if r["home"] == h and r["away"] == a), None) if h and a else None
        if not r:
            return None, {}
        lines = {}
        try:
            for x in c.execute("SELECT kind, line, price_a, price_b FROM bb_lines WHERE date=? AND home=? AND away=?", (g["date"], r["home"], r["away"])).fetchall():
                lines[x["kind"]] = (x["line"], x["price_a"], x["price_b"])
        except Exception:
            pass
        return dict(r), lines

    def _bb_options_html(self, c, g, m, inbasket, only_miss=False):
        """The bet options under a basketball game: a chip per kind of bet and a table of model chance, market chance and edge. Returns (html, how many possible misses)."""
        if not m or g.get("final") is not None:
            return "", 0
        odds, lines = self._bb_market_rows(c, g)
        rows = bbmarkets.options(m, odds, lines)
        nmiss = sum(1 for r in rows if bbmarkets.is_miss(r))
        if only_miss:
            rows = [r for r in rows if bbmarkets.is_miss(r)]
            if not rows:
                return "", nmiss
        groups = [k for k in self.BB_GROUPS if any(r["group"] == k for r in rows)]
        chips = "".join(f"<span class='obtn{' on' if i == 0 else ''}' data-g=\"{escape(k)}\">{escape(k)}</span>" for i, k in enumerate(groups))
        body = ""
        for i, k in enumerate(groups):
            trs = ""
            for r in (x for x in rows if x["group"] == k):
                if r["edge"] is None:
                    edge = f"<span class='mut'>fair {r['fair']:.2f}</span>" if r["fair"] else "-"
                    mkt = "<span class='mut'>-</span>"
                else:
                    edge = f"<span style='color:var(--{'ok' if r['edge'] > 0 else 'no'})'>{(r['p_model'] - r['p_market']) * 100:+.0f}</span>"
                    mkt = pct(r["p_market"])
                price = f" <span class='mut'>@{r['odds']:.2f}</span>" if r["odds"] else ""
                trs += (f"<tr><td>{escape(r['label'])}{price}</td><td>{pct(r['p_model'])}</td><td>{mkt}</td><td>{edge}</td>"
                        f"<td>{self._add_button(g, r['label'], inbasket)}</td></tr>")
            body += (f"<table class='pt ogrp' data-g=\"{escape(k)}\" style='{'' if (i == 0 or only_miss) else 'display:none;'}margin-top:6px'>"
                     "<tr><th></th><th>App</th><th>Market</th><th>Gap</th><th></th></tr>" + trs + "</table>")
        note = ""
        for r in rows:
            if bbmarkets.is_miss(r):
                note = (f"<div class='msg' style='margin-top:8px;font-size:12px'>Possible miss: {escape(r['label'])} at {r['odds']:.2f}. The app gives it {pct(r['p_model'])}, "
                        f"the bookmaker's price implies {pct(r['p_market'])}. The market's fair odds: {r['fair']:.2f}. A lead to check, not a sure thing.</div>")
                break
        return (f"<div class='ochips' style='display:{'none' if only_miss else 'flex'};gap:6px;flex-wrap:wrap;margin-top:8px'>{chips}</div>" + body + note), nmiss

    def _pbasketball(self, c, rows, day, q):
        """Basketball: the app's own points model (where it knows both teams) beside Vitibet's tips, and how each has done."""
        every = vitibet.graded_basket(c)
        sel = q.get("bd", [""])[0]
        try:
            sel = date.fromisoformat(sel).isoformat()
        except ValueError:
            sel = ""                                  # no day picked: everything still to be played
        if sel:
            games = [g for g in every if g["date"] == sel]
        else:
            games = [g for g in every if g["final"] is None and g["date"] >= day]
            games += [g for g in every if g["final"] is not None and g["date"] == day]       # today's played games: they go into the Finished group
        try:      # games only the bookmaker lists (Vitibet down or silent about them) still get a card
            for o in c.execute("SELECT date, league, home, away FROM bb_odds WHERE date " + ("= ?" if sel else ">= ?"), (sel or day,)).fetchall():
                if not any(g["date"] == o["date"] and bball.find_team(g["home"], {o["home"]}) and bball.find_team(g["away"], {o["away"]}) for g in games):
                    games.append({"date": o["date"], "time": "", "league": o["league"], "home": o["home"], "away": o["away"], "p1": None, "px": None, "p2": None,
                                  "tip": None, "idx": None, "pts_h": None, "pts_a": None, "final": None, "odds_only": True})
        except Exception:
            pass
        try:      # a result the odds feed or Vitibet has not caught up with yet: the stored scores of today's games
            today_scores = c.execute("SELECT home, away, hp, ap FROM bb_games WHERE date=? AND hp IS NOT NULL", (sel or day,)).fetchall()
        except Exception:
            today_scores = []
        for g in games:
            if g["final"] is None and g["date"] == (sel or day):
                for t in today_scores:
                    if bball.find_team(g["home"], {t["home"]}) and bball.find_team(g["away"], {t["away"]}):
                        g["final"] = (t["hp"], t["ap"])
                        break
        games.sort(key=lambda g: (g["date"], g["time"] or "", g["league"]))
        try:      # the app's lines are refitted only when the stored games change (a big league takes a while on a phone)
            if self._bb_key is None:     # built once a day, kept until Refresh drops it
                saved = snapshot.load(c, "basketball")
                if saved and saved[0] == day:
                    self._bb_mine = saved[1]
                else:
                    self._bb_mine = bball.predict_upcoming(c, day)
                    if self._bb_mine:
                        snapshot.save(c, "basketball", day, self._bb_mine)
                        try:
                            ledger.record_basketball(c, self._bb_mine)
                        except Exception:
                            pass
                self._bb_key = "kept" if self._bb_mine else None
                self.write_widget()
            mine = self._bb_mine
        except Exception:
            mine = {}
        leagues = sorted({g["league"] for g in games})
        lg = q.get("league", [""])[0]
        lg = lg if lg in leagues else ""
        only = q.get("model", [""])[0] == "1"
        opts = "<option value=''>All leagues</option>" + "".join(f"<option value=\"{escape(k)}\"{' selected' if k == lg else ''}>{escape(k)}</option>" for k in leagues)
        cards, fcards, acards, fright, fwrong, nothing = [], [], [], 0, 0, 0
        favs = fav_set(c)
        only_miss = q.get("miss", [""])[0] == "1"
        inbasket_bb = {(b["date"], b["home"], b["away"]): b["label"] for b in c.execute("SELECT date, home, away, label FROM my_basket")}
        misses = 0
        for g in games:
            m = mine.get((g["date"], g["home"], g["away"]))
            if (lg and g["league"] != lg) or (only and not m):
                continue
            vtop = None if g.get("odds_only") else vitibet.top_pick(g)
            v_row = "" if g.get("odds_only") else (f"<tr><td>VITIBET</td><td class='{'top' if vtop == 'h' else ''}'>{pct(g['p1'])}</td><td class='{'top' if vtop == 'a' else ''}'>{pct(g['p2'])}</td>"
                     f"<td>{g['pts_h']}–{g['pts_a']}</td></tr>" if g["pts_h"] is not None else
                     f"<tr><td>VITIBET</td><td>{pct(g['p1'])}</td><td>{pct(g['p2'])}</td><td>-</td></tr>")
            m_row = ""
            extra = ""
            mk_row = self._bb_market_row(c, g, m)
            if m:
                mtop = "h" if m["p_home"] >= 0.5 else "a"
                m_row = (f"<tr><td>APP</td><td class='{'top' if mtop == 'h' else ''}'>{pct(m['p_home'])}</td><td class='{'top' if mtop == 'a' else ''}'>{pct(m['p_away'])}</td>"
                         f"<td>{m['pts_h']:.0f}–{m['pts_a']:.0f}</td></tr>")
                fav, sp = (g["home"], m["margin"]) if m["margin"] >= 0 else (g["away"], -m["margin"])
                tired = [n for n, r in ((g["home"], m["rest_h"]), (g["away"], m["rest_a"])) if r is not None and r <= 1]
                extra = (f"<div class='mut'>APP expects <b>{m['total']:.0f}</b> total points (±{m['sd_total']:.0f}) and {escape(fav)} by about <b>{sp:.0f}</b> (±{m['sd_margin']:.0f}). "
                         + (f"Back-to-back: {escape(', '.join(tired))}. " if tired else "")
                         + (f"⚠ Little data on {escape(', '.join(m['unseen']))}." if m["unseen"] else "") + "</div>")
                hurt = bbinjuries.for_game(c, g["date"], m.get("canon_h"), m.get("canon_a")) if g["final"] is None else None
                if hurt:
                    say = lambda xs: "; ".join(f"{escape(p)} ({escape(st.lower())}{', ' + escape(w.lower()) if w else ''})" for p, st, w, _ in xs[:6]) + (f" and {len(xs) - 6} more" if len(xs) > 6 else "") if xs else "none listed"
                    extra += (f"<div class='mut'><b>Injury list</b>, read {date.fromisoformat(hurt['snap']).strftime('%d %b')}<br>{escape(g['home'])}: {say(hurt['home'])}<br>{escape(g['away'])}: {say(hurt['away'])}<br>"
                              "The market price already counts these.</div>")
                nw = m.get("news")
                if nw:
                    outs = "; ".join(x for x in (("Home out: " + ", ".join(nw["home_out"][:3])) if nw["home_out"] else "", ("Away out: " + ", ".join(nw["away_out"][:3])) if nw["away_out"] else "") if x)
                    extra += (f"<div class='mut'>Team news (unverified): {escape(outs or nw.get('note') or 'key players reported out')}. "
                              f"Points moved {nw['shift_h']:+.1f} home, {nw['shift_a']:+.1f} away; without it APP gave home {pct(m['p_home_base'])}.</div>")
            nothing += not (m or mk_row or not g.get("odds_only"))
            vp = None if g.get("odds_only") or g.get("p1") is None or g.get("p2") is None or not (g["p1"] + g["p2"]) else g["p1"] / (g["p1"] + g["p2"])
            j = agree.basketball(self._bb_market_p(c, g), m["p_home"] if m else None, vp)
            vline = "" if g.get("odds_only") else f"<div class='mut'>Vitibet tip <b>{escape(g['tip'] or '-')}</b> · INDEX {'-' if g['idx'] is None else format(g['idx'], '+.2f')}</div>"
            res_line = ""
            if g["final"] is not None:
                fh, fa = g["final"]
                won = "h" if fh > fa else "a" if fa > fh else "d"
                pm = self._bb_market_p(c, g)
                if pm is None:
                    sv = c.execute("SELECT p_home FROM bb_pred WHERE date=? AND home=? AND away=?", (g["date"], g["home"], g["away"])).fetchone()
                    pm = sv[0] if sv else vp
                pk = None if pm is None else "h" if pm >= 0.5 else "a"
                tail = "" if pk is None else (f" · picked {'Home' if pk == 'h' else 'Away'} · <b style='color:var(--ok)'>right</b>" if pk == won
                                              else f" · picked {'Home' if pk == 'h' else 'Away'} · <b style='color:var(--no)'>wrong</b>")
                fright += pk is not None and pk == won
                fwrong += pk is not None and pk != won
                res_line = f"<div style='font-size:13px;margin:4px 0'><b>Final {fh}-{fa}</b>{tail}</div>"
            gkey = (g["date"], g["home"], g["away"])
            opts_html, nmiss = self._bb_options_html(c, g, m, inbasket_bb, only_miss)
            misses += nmiss
            if only_miss and not opts_html.strip():
                continue
            is_aw = g["final"] is None and kicked_off(g["date"], g["time"], day)
            (fcards if g["final"] is not None else acards if is_aw else cards).append((bb_country(g["league"]), f"<div class='card fgame{' isfav' if gkey in favs else ''}'{ag_attrs(j)}>{star(favs, gkey)}<b>{escape(g['home'])}</b> v <b>{escape(g['away'])}</b>{ag_badge(j)}<div class='mut'>{escape(g['league'])} · {escape(g['date'])} {escape(g['time'] or '')}</div>{res_line}"
                      f"<table class='pt'><tr><th></th><th>Home</th><th>Away</th><th>Score</th></tr>{mk_row}{m_row}{v_row}</table>{extra}{vline}{opts_html}</div>"))
        if cards or fcards or acards:
            counter = counter_card(len(cards) + len(fcards) + len(acards), len({c_ for c_, _ in cards + fcards + acards}))
            cards = (FILTER_BAR + counter + status_groups(country_groups(cards, lambda g: "".join(g)), len(cards),
                                                          country_groups(fcards, lambda g: "".join(g), controls=False), len(fcards), fright, fwrong, False,
                                                          country_groups(acards, lambda g: "".join(g), controls=False), len(acards)) + FILTER_JS)
        else:
            cards = FILTER_BAR + "<div class='msg'>No basketball games to show. Press Refresh data (internet needed).</div>" + FILTER_JS
        sm = vitibet.summary_basket(vitibet.graded_basket(c))
        hits, n = sm["pick"]
        duel = bball.duel(c)

        def tile(label, h, k, extra=""):
            return (f"<div class='card'><h3>{label}</h3><b style='font-size:26px'>{h}/{k}</b><div class='mut'>{(h * 100 // k) if k else 0}% right{extra}</div></div>" if k else
                    f"<div class='card'><h3>{label}</h3><div class='mut'>no finished games graded yet</div></div>")
        rec = ("<div class='grid'>" + tile("Vitibet picks", hits, n, f" · margin off by {sm['margin']:.1f} pts" if sm["margin"] is not None else "")
               + tile("APP v Vitibet (same games)", duel["model"], duel["n"], f" · Vitibet {duel['vitibet']}/{duel['n']}") + "</div>")
        from urllib.parse import urlencode

        def link(**kw):
            base = {"bd": sel, "league": lg, "model": "1" if only else "", "miss": "1" if only_miss else ""}
            base.update(kw)
            return "/basketball?" + urlencode({k: v for k, v in base.items() if v})
        d0 = date.fromisoformat(sel or day)
        step = lambda n: (d0 + timedelta(days=n)).isoformat()
        chips_ = "".join(f"<a class='obtn{' on' if (sel or '') == dd else ''}' href='{escape(link(bd=dd))}' style='text-decoration:none'>{lab}</a>"
                         for dd, lab in [("", "All")] + [((date.fromisoformat(day) + timedelta(days=i)).isoformat(),
                                                          (date.fromisoformat(day) + timedelta(days=i)).strftime("%a %d")) for i in range(-1, 6)])
        daybar = (f"<div class='ochips' style='display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:8px 0'>"
                  f"<a class='obtn' href='{escape(link(bd=step(-1)))}' aria-label='Earlier day' style='text-decoration:none'>‹</a>{chips_}"
                  f"<a class='obtn' href='{escape(link(bd=step(1)))}' aria-label='Later day' style='text-decoration:none'>›</a>"
                  f"<form method='get' action='/basketball' style='display:inline'><input type='date' name='bd' value='{escape(sel)}' onchange='this.form.submit()' aria-label='Pick a date'></form></div>"
                  f"<div class='ochips' style='display:flex;gap:6px;margin:0 0 8px'><a class='obtn{'' if only_miss else ' on'}' href='{escape(link(miss=''))}' style='text-decoration:none'>All</a>"
                  f"<a class='obtn{' on' if only_miss else ''}' href='{escape(link(miss='1'))}' style='text-decoration:none'>Possible misses{f' ({misses})' if misses else ''}</a></div>")
        flt = ("<form class='row' method='get'>" + (f"<input type='hidden' name='bd' value='{escape(sel)}'>" if sel else "") + "<select name='league' onchange='this.form.submit()'>" + opts + "</select> "
               f"<label class='mut'><input type='checkbox' name='model' value='1' onchange='this.form.submit()'{' checked' if only else ''}> only games with an APP line</label></form>")
        nb = c.execute("SELECT COUNT(*) FROM my_basket").fetchone()[0]
        return (self.BASKET_JS.replace("__DISPLAY__", "block" if nb else "none").replace("__N__", str(nb)) + self.BB_OPT_JS + daybar
                + "<h1><i>Basketball</i></h1><p class='sub'>APP = our points model: US college (NCAA) and NBA from the bookmakers' closing lines of each team's earlier games, WNBA, EuroLeague and EuroCup from past scores. VITIBET = vitibet.com's tips. "
                "MARKET = bookmaker odds with the margin removed (needs the Odds API key; costs 12 credits a Refresh: winner, total points and handicap for four leagues). Other leagues show Vitibet only.</p>" + flt + rec + cards
                + "<p class='mut'>A tip counts in the record only if it was saved before the game. Estimates, not guarantees.</p>")

    def _pmypicks(self, c, rows, day, q):
        """The user's own slips: real hit rate per kind of pick, ticket lengths, and a chance-all-win calculator."""
        one = lambda k, d="": (q.get(k) or [d])[0]
        stats, lens = mypicks.market_stats(c), mypicks.length_table(c)
        overall = mypicks.overall_rate(c)
        n_all = sum(r["picks"] for r in stats)
        out = ("<h1>My <i>picks</i></h1><p class='sub'>Your own slips: what really won, compared with what the odds say. "
               "Only slips you logged are here, so the numbers lean good if you skipped logging a bad one.</p>")
        if not n_all:
            return out + "<div class='card'><p class='mut'>No settled picks yet. Add a slip below.</p></div>" + self._mypicks_forms(c)
        mrows = "".join(f"<tr><td>{escape(r['family'])}</td><td>{r['picks']}</td><td><b>{pct(r['rate'])}</b></td><td>{pct(r['implied'])}</td></tr>" for r in stats)
        out += (f"<div class='cards'><div class='card'><div class='k mut'>Picks that came in</div><div class='big'>{pct(overall)}</div>"
                f"<div class='mut'>{n_all} settled picks</div></div></div>"
                "<div class='card'><h3>By kind of pick</h3><table class='pt'><tr><th></th><th>Picks</th><th>Won</th><th>What the odds say</th></tr>"
                f"{mrows}</table><p class='mut'>\"What the odds say\" is the average of 1 divided by the odds. It includes the bookmaker's margin, so the fair figure is a little lower.</p></div>")
        from scoresense import edgecheck
        out += edgecheck.overlap_card(c)
        lrows = "".join(f"<tr><td>{escape(r['label'])}</td><td>{r['tickets']}</td><td>{r['won']}</td><td>{pct(r['leg_rate'])}</td></tr>" for r in lens if r["tickets"])
        out += ("<div class='card' style='margin-top:14px'><h3>Ticket length</h3><table class='pt'><tr><th></th><th>Tickets</th><th>Whole ticket won</th><th>Single picks won</th></tr>"
                f"{lrows}</table><p class='mut'>Counted: full tickets only. One lost pick loses the ticket, so longer tickets win much less often even when every pick is good.</p></div>")
        try:
            legs = max(1, min(40, int(one("legs", "6"))))
        except ValueError:
            legs = 6
        try:
            rate = max(1.0, min(99.0, float(one("rate", f"{(overall or 0.8) * 100:.0f}"))))
        except ValueError:
            rate = (overall or 0.8) * 100
        steps = "".join(f"<tr><td>{n} picks</td><td>{mypicks.chance_all_win(rate / 100, n) * 100:.1f}%</td></tr>" for n in (3, 4, 6, 8, 10, 12))
        out += ("<div class='card' style='margin-top:14px'><h3>Chance a ticket wins</h3><form method='get'><div class='row'>"
                f"<div><label class='f'>Picks on the ticket</label><input name='legs' value='{legs}' size='4'></div>"
                f"<div><label class='f'>Each pick wins (%)</label><input name='rate' value='{rate:g}' size='4'></div></div>"
                f"<button class='go'>Work it out</button></form><div class='big' style='margin-top:10px'>{mypicks.chance_all_win(rate / 100, legs) * 100:.1f}%</div>"
                f"<div class='mut'>chance all {legs} picks win at {rate:g}% each</div><table class='pt' style='margin-top:10px'>{steps}</table></div>")
        return out + self._mypicks_forms(c)

    def _ptickets(self, c, rows, day, q):
        """Every ticket added up: what was staked, what came back and the profit, from the stakes typed in beside each ticket."""
        m = lambda v: ("-" if v < 0 else "") + "\u20a6" + f"{abs(v):,.0f}"
        sm = ticketbook.summary(c)
        out = ("<h1>Ticket <i>totals</i></h1><p class='sub'>Type what you staked on each ticket. The app adds it all up. "
               "Amounts are in naira. Tickets still waiting are not counted.</p>")
        if not sm["tickets"]:
            return out + "<div class='card'><p class='mut'>No tickets yet. Add a slip on the My picks page.</p></div>"
        pcls = "" if not sm["staked_n"] else (" style='color:var(--ok)'" if sm["profit"] >= 0 else " style='color:var(--no)'")
        roi = "" if sm["roi"] is None else f"{sm['roi'] * 100:+.0f}% of what you staked"
        out += ("<div class='cards'>"
                f"<div class='card'><div class='k mut'>Staked</div><div class='big'>{m(sm['staked'])}</div><div class='mut'>{sm['staked_n']} tickets with a stake</div></div>"
                f"<div class='card'><div class='k mut'>Returned</div><div class='big'>{m(sm['back'])}</div></div>"
                f"<div class='card'><div class='k mut'>Profit</div><div class='big'{pcls}>{m(sm['profit'])}</div><div class='mut'>{roi}</div></div>"
                f"<div class='card'><div class='k mut'>Tickets won</div><div class='big'>{sm['won']} of {sm['settled']}</div><div class='mut'>{sm['open']} still open</div></div></div>")
        if sm["unstaked"]:
            out += f"<p class='mut'>{sm['unstaked']} finished tickets have no stake yet, so they are not in the money totals.</p>"
        lrows = "".join(f"<tr><td>{escape(r['label'])}</td><td>{r['tickets']}</td><td>{r['won']}</td><td>{pct(r['won'] / r['tickets'])}</td><td>{r['flat']:+.1f}</td></tr>"
                        for r in sm["lengths"] if r["tickets"])
        out += ("<div class='card' style='margin-top:14px'><h3>By ticket length</h3><table class='pt'><tr><th></th><th>Tickets</th><th>Won</th><th>Win rate</th><th>Units</th></tr>"
                f"{lrows}</table><p class='mut'>Units: the profit if every ticket had a stake of 1, whatever you really staked. "
                f"All finished tickets together: {sm['flat']:+.1f} units. A few large wins can carry this number, so look at it over many tickets.</p></div>")
        out += ("<div class='card' style='margin-top:14px'><h3>Same stake on the rest</h3><form method='post' action='/mypicks/stakeall' class='row'>"
                "<input type='hidden' name='next' value='/tickets'><div><label class='f'>Stake (naira)</label><input name='stake' inputmode='decimal' size='8'></div>"
                "<button class='go'>Fill empty stakes</button></form><p class='mut'>Only tickets with no stake yet get it. Stakes you typed stay as they are.</p></div>")
        lines = ""
        for t in reversed(ticketbook.tickets(c)):
            chip = {"won": "<b style='color:var(--ok)'>Won</b>", "lost": "<b style='color:var(--no)'>Lost</b>", "open": "<span class='mut'>Open</span>"}[t["status"]]
            back = "" if t["back"] is None else f" · back {m(t['back'])} · <b>{m(t['profit'])}</b>"
            val = "" if t["stake"] is None else f"{t['stake']:g}"
            lines += (f"<div class='pick'><span><b>{escape(t['ticket'])}</b> {chip}<br><span class='mut'>{escape(t['placed'])} · {t['legs']} games · odds {t['odds']:.2f}{back}</span></span>"
                      f"<form method='post' action='/mypicks/stake' style='display:inline'><input type='hidden' name='ticket' value='{escape(t['ticket'])}'>"
                      f"<input type='hidden' name='next' value='/tickets'><input name='stake' value='{val}' placeholder='stake' inputmode='decimal' size='7'> <button>Save</button></form></div>")
        return out + "<div class='card' style='margin-top:14px'><h3>Every ticket</h3>" + lines + "</div>"

    def _mypicks_forms(self, c):
        pend = c.execute("SELECT rowid, ticket, home, away, market, pick, odds FROM my_picks WHERE result='Pending' ORDER BY rowid").fetchall()
        lines = ""
        for r in pend:
            btns = "".join(f"<form method='post' action='/mypicks/result' style='display:inline'><input type='hidden' name='id' value='{r['rowid']}'>"
                           f"<input type='hidden' name='result' value='{v}'><input type='hidden' name='next' value='/mypicks'><button>{v}</button></form> " for v in ("Won", "Lost", "Void"))
            lines += (f"<div class='pick'><span><b>{escape(r['home'])}</b> v <b>{escape(r['away'])}</b><br><span class='mut'>{escape(r['ticket'])} · {escape(r['market'])} · "
                      f"{escape(r['pick'])} @ {r['odds']:.2f}</span></span><span>{btns}</span></div>")
        waiting = f"<div class='card' style='margin-top:14px'><h3>Waiting for a result</h3>{lines}</div>" if lines else ""
        learning = self._learning_card(c)
        reader = ("<div class='card' style='margin-top:14px'><h3>Read from a screenshot</h3><p class='mut'>Pick as many pictures as you like. Each ticket becomes its own slip, "
                  "and you check the list before anything is saved. Pick the reader in Settings.</p>"
                  "<div class='drop'><label class='pickbtn' for='shots'>Pick screenshots</label>"
                  "<input type='file' id='shots' accept='image/*' multiple style='display:none'><div id='shotmsg' class='mut' style='margin-top:10px'>No picture chosen yet</div></div>"
                  "<details id='shotrawbox' style='display:none;margin-top:10px'><summary class='mut'>What the phone read (screenshot this if legs are missed)</summary>"
                  "<pre id='shotraw' style='white-space:pre-wrap;font-size:12px;max-height:260px;overflow:auto'></pre></details></div><div id='shotlist' style='display:none'></div>"
                  + READER_JS.replace("__READER__", get_setting(c, "slip_reader", "auto")).replace("__HASKEY__", "true" if (get_setting(c, "claude_key") or get_setting(c, "gemini_key")) else "false"))
        return (learning + waiting + reader + "<div class='card' style='margin-top:14px'><h3>Add a slip</h3><form method='post' action='/mypicks/add'>"
                "<input type='hidden' name='next' value='/mypicks'><div class='row'><div><label class='f'>Ticket number</label><input name='ticket' size='10'></div>"
                "<div><label class='f'>Date (dd/mm)</label><input name='placed' size='6'></div></div>"
                "<label class='f'>One pick per line: Home v Away | Market | Pick | Odds | (optional) the My model chance, like 82%</label>"
                "<textarea name='picks' rows='5' style='width:100%' placeholder='Chelsea v Arsenal | Win with 1UP | Home | 1.35'></textarea>"
                "<div style='display:flex;gap:8px;flex-wrap:wrap'><button type='button' id='pcgo'>Check prices</button><button class='go'>Add slip</button></div><div id='pcout'></div></form></div>"
                + PRICE_JS)

    def _why_box(self, c, r):
        """The team facts behind a game: recent form, rest, the last meetings, and how much (if at all) they moved the goal chances."""
        fm = lambda t: "".join(f"<b class='{'pos' if x == 'W' else 'mut' if x == 'D' else ''}' style='margin-right:2px'>{x}</b>" for x in team_form(c, t, r["date"])) or "–"
        meet = c.execute("SELECT home, away, hg, ag FROM matches WHERE ((home=? AND away=?) OR (home=? AND away=?)) AND date < ? ORDER BY date DESC LIMIT 4",
                         (r["home"], r["away"], r["away"], r["home"], r["date"])).fetchall()
        w = d = l = gf = ga = 0
        for m in meet:
            mine, theirs = (m["hg"], m["ag"]) if m["home"] == r["home"] else (m["ag"], m["hg"])
            w, d, l, gf, ga = w + (mine > theirs), d + (mine == theirs), l + (mine < theirs), gf + mine, ga + theirs
        h2h = f"last {len(meet)} meetings: {escape(r['home'])} {w}W {d}D {l}L, goals {gf}-{ga}" if meet else "no meetings on record"
        rest = " · ".join(f"{escape(t)} {x}d" for t, x in ((r["home"], r.get("rest_h")), (r["away"], r.get("rest_a"))) if x is not None)
        sg = r.get("signals")
        nudge = ""
        if sg and (abs(sg["scale_h"] - 1) >= 0.01 or abs(sg["scale_a"] - 1) >= 0.01):
            nudge = (f"<div>Past prices, recent games, ratings and rest moved the expected goals: {escape(r['home'])} {(sg['scale_h'] - 1) * 100:+.0f}%, "
                     f"{escape(r['away'])} {(sg['scale_a'] - 1) * 100:+.0f}%</div>")
        cm = f"<div>Expected yellow cards: {r['cards_mean']:.1f}</div>" if r.get("cards_mean") else ""
        return (f"<div class='mut' style='font-size:12px;margin-top:10px;border-top:1px solid var(--line);padding-top:8px'>"
                f"<div>Form (latest first): {escape(r['home'])} {fm(r['home'])} &nbsp; {escape(r['away'])} {fm(r['away'])}</div>"
                f"<div>Rest before kick-off: {rest or 'unknown'}</div><div>Head to head, {h2h}</div>{nudge}{cm}</div>")

    def _add_button(self, r, label, inbasket):
        return add_btn(r, label, inbasket)

    BASKET_JS = ("<a id='basketbar' href='/slip' style='position:fixed;right:12px;bottom:84px;z-index:20;background:var(--acc);color:var(--on);padding:10px 16px;border-radius:24px;"
                 "font-weight:700;text-decoration:none;display:__DISPLAY__'>My slip · <span id='basketn'>__N__</span> →</a>"
                 "<script>(function(){var bar=document.getElementById('basketbar'),n=document.getElementById('basketn');"
                 "document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('.addb');if(!b)return;e.preventDefault();e.stopPropagation();"
                 "fetch('/basket/add',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'d='+encodeURIComponent(b.dataset.d)+'&h='+encodeURIComponent(b.dataset.h)+'&a='+encodeURIComponent(b.dataset.a)+'&l='+encodeURIComponent(b.dataset.l)})"
                 ".then(function(r){return r.json();}).then(function(j){if(j.error){b.textContent=j.error;return;}"
                 "document.querySelectorAll('.addb').forEach(function(x){if(x.dataset.d===b.dataset.d&&x.dataset.h===b.dataset.h&&x.dataset.a===b.dataset.a){x.classList.remove('done');x.textContent='+ Slip';}});"
                 "b.classList.add('done');b.textContent='Added ✓';n.textContent=j.count;bar.style.display=j.count?'block':'none';});});})();</script>")

    def _style_card(self, c, items, own, fam, inbasket=None):
        """The picks that look like the ones he plays: his kinds, his usual size of odds, best chance first, with both teams' last five results."""
        inbasket = inbasket or {}
        prof = style.profile(c)
        picks = style.shortlist(items, prof)
        if not picks:
            return ""
        form = lambda team, d: "".join(f"<b class='{'pos' if x == 'W' else 'mut' if x == 'D' else ''}' style='margin-right:2px'>{x}</b>" for x in team_form(c, team, d)) or "<span class='mut'>no recent games</span>"

        def one(o):
            h = own.get(fam.get(o["kind"], ""))
            hist = f" · your {escape(o['kind'].lower())} picks won {pct(h['rate'])}" if h else ""
            return (f"<div class='pick' style='display:block'><div style='display:flex;justify-content:space-between'><b>{escape(o['label'])}</b>"
                    f"<b class='pos'>{o['p'] * 100:.0f}%</b></div>"
                    f"<div>{escape(o['home'])} v {escape(o['away'])}</div>"
                    f"<div class='mut' style='font-size:12px'>{escape(league_name(o['league']))} · {escape(o['date'])} {escape(o['time'])} · fair odds {o['fair_odds']:.2f}{hist}</div>"
                    f"<div class='mut' style='font-size:12px'>Form (latest first): {escape(o['home'])} {form(o['home'], o['date'])} &nbsp; {escape(o['away'])} {form(o['away'], o['date'])}</div>"
                    f"<div style='margin-top:6px'>{self._add_button(o, o['label'], inbasket)}</div></div>")
        top, rest = picks[:12], picks[12:]
        basis = (f"From your {prof['n']} graded legs: you mostly play {escape(', '.join(sorted(prof['kinds'])))} at odds of about {prof['odds_lo']:.2f} to {prof['odds_hi']:.2f}, "
                 f"so these are picks with a chance of {prof['floor'] * 100:.0f}% or more." if prof["n"] else
                 f"No graded slips yet, so these are picks with a chance of {prof['floor'] * 100:.0f}% or more in the kinds the app offers.")
        more = (f"<details><summary class='mut' style='cursor:pointer;padding:8px 0'>Show {len(rest)} more</summary>" + "".join(one(o) for o in rest) + "</details>") if rest else ""
        return (f"<details class='card' style='margin:12px 0'><summary style='cursor:pointer;list-style:none'><h3 style='margin:0;display:inline'>Your style · {len(picks)} pick{'s' if len(picks) != 1 else ''}</h3>"
                f" <span class='mut' style='font-size:12px'>tap to open</span></summary>"
                f"<div class='mut' style='font-size:13px;margin:4px 0 8px'>{basis} Best chance first. Check the form before you choose.</div>"
                + "".join(one(o) for o in top) + more + "</details>")

    def _learning_card(self, c):
        rep = learn.report(c)
        rows = ""
        for r in rep:
            if r["n"]:
                note = (f"moved {r['shift'] * 100:+.0f} points" if r["shift"] else f"needs {learn.MIN_PICKS - r['n']} more graded picks" if r["n"] < learn.MIN_PICKS else "no change needed")
                rows += (f"<tr><td>{escape(r['kind'])}</td><td>{r['n']}</td><td>{pct(r['model'])}</td><td>{pct(r['rate'])}</td><td>{note}</td></tr>")
        body = (f"<table class='sp'><tr><th>Kind</th><th>Graded</th><th>My model said</th><th>You won</th><th>Effect</th></tr>{rows}</table>" if rows
                else "<p class='mut'>Nothing yet. Add slips here (not only from the first import); once their games are graded Won or Lost, this fills in.</p>")
        rt = learn.retrain_status(c) or {}
        retrain_note = ("<p><b>Retrain:</b> " + (f"ON. Fitted on {rt['n']} graded legs; on {rt['holdout']} legs it had not seen, its average error fell from {rt['ll_plain']:.3f} to {rt['ll_model']:.3f}. "
                        f"It moves a chance by at most {learn.MAX_MOVE * 100:.0f} points." if rt.get("enabled") else f"off for now: {escape(rt.get('why') or 'not run yet')}. "
                        f"(When on, it learns from your kinds of pick and sides, and it is tested each time on legs it never saw. Lower error is better.)") + "</p>") if rt else ""
        return ("<div class='card' style='margin-top:14px'><h3>What My model is learning</h3><p class='mut'>Each new leg is saved with the chance My model gave it. "
                f"After {learn.MIN_PICKS} graded legs of one kind, that kind's chances move toward what really happened, by at most {learn.MAX_SHIFT * 100:.0f} points. "
                "Every slip you add and grade trains it, old ones too. A leg with a saved chance (added before the game, or with the My model chance at the end of the line, like | 82%) is compared with that chance; "
                "any other leg is compared with what its own odds said. Keep adding every slip, wins and losses: missing losers make it too optimistic.</p>" + retrain_note + body + "</div>")

    def _mm_groups(self, c, r):
        adj, rt, adjf = learn.adjustments(c), learn.retrain_status(c) or {}, learn.adjuster(c)
        return [dict(g, rows=[dict(x, p=adjf(x["p"], x["label"])) for x in g["rows"]]) for g in (r.get("breakdown") or [])] if (adj or rt.get("enabled")) else (r.get("breakdown") or [])

    TABS_OF = {"Result": "Result", "Match goals": "Goals", "Team to score": "Teams", "Clean sheet and win to nil": "Teams", "Halves": "Halves", "Team to score by half": "Halves",
               "1UP and 2UP": "UP", "Cards": "Cards", "Team cards": "Cards", "Corners": "Corners", "Team corners": "Corners"}
    TAB_ORDER = ("Result", "Goals", "Teams", "Halves", "UP", "Cards", "Corners")

    def _mm_body(self, c, r, groups, own, inbasket, fam):
        """The opened part of a My model card, in tabs: Result, Goals, Halves, 1UP, Cards and Facts. Built only when the card is opened."""
        if not groups:
            return "<div class='mut' style='padding-top:10px'>No model or odds for this game yet.</div>"
        j = agree.football(r)
        xtag = (f"<div class='srcbox'>🔀 {escape(r['xdiv']['label'])}: both sides are put on one scale by the closing prices of their past games.</div>" if r.get("xdiv") else "")
        cmpbar = xtag + (("<div class='cmpbar'>" + "".join(f"<div>{escape(n)}<b>{PICK_SHORT.get(f, f)} {p * 100:.0f}%</b></div>" for n, (f, p) in j["favs"].items()) + "</div>") if j["favs"] else "")
        extra = ""
        ln = r.get("lines")
        if ln:
            nm = {"bookmaker": "Bookmaker"}
            ks = "hda"[ln["fav"]]
            parts = ", ".join(f"{escape(nm.get(s, s.title()))} <b>{v * 100:.0f}%</b>" for s, v in sorted(ln["by"].items(), key=lambda kv: -kv[1]))
            tail = f" · <span class='un'>{'sources split by %.0f points' % (ln['spread'] * 100)}</span>" if ln["split"] else ""
            if ln["outlier"]:
                tail += f" · furthest from the rest: <b>{escape(nm.get(ln['outlier'][0], ln['outlier'][0].title()))}</b>"
            extra += f"<div class='srcbox'>Sources on the favourite ({ks.upper()}): {parts}{tail}</div>"
        mv = r.get("move")
        if mv:
            extra += (f"<div class='srcbox'>Line moved: {escape(mv['source'])} {PICK_SHORT.get('hda'[mv['outcome']], '')} "
                      f"<b>{mv['from'] * 100:.0f}% → {mv['to'] * 100:.0f}%</b> since first seen</div>")
        ai = r.get("ai")
        if ai:
            outs = ", ".join(escape(x) for x in ai["home_out"][:4]) or "none found"
            outa = ", ".join(escape(x) for x in ai["away_out"][:4]) or "none found"
            extra += (f"<div class='srcbox'><b>Injury list</b> (API-Football, saved before kick-off): "
                      f"{escape(r['home'])} out: {outs} · {escape(r['away'])} out: {outa}"
                      f"{' · ' + escape(ai['note']) if ai['note'] else ''}<br>Counted in the risk rating only. It never moves a chance; the Model report grades whether it would help.</div>")
        extra += rev_box(r)
        cmpbar += extra
        panes = {}
        for g in groups:
            h = own.get(fam.get(g["title"], ""))
            hist = f"your picks of this kind won {pct(h['rate'])}" if h else ""
            by = {x["label"]: x for x in g["rows"]}
            if g.get("pairs"):       # Home and Away side by side: one compact table, never a long list of boxes
                trs = "".join(f"<tr><td>{escape(n)}</td>" + "".join(
                    f"<td><b class='{'pos' if by[l]['p'] >= 0.8 else ''}'>{by[l]['p'] * 100:.0f}%</b>{gchip(r, by[l]['p'])}<span class='pl'>{self._add_button(r, l, inbasket)}</span></td>"
                    for l in (hl, al)) + "</tr>" for n, hl, al in g["pairs"] if hl in by and al in by)
                cells = (f"<table class='pt2'><tr><th></th><th>{escape(r['home'])}</th><th>{escape(r['away'])}</th></tr>{trs}</table>")
            else:
                cells = "<div class='pgrid'>" + "".join(f"<div class='po'><span><b>{escape(x['label'])}</b><br><span class='mut' style='font-size:11px'>{escape(x['src'])}</span></span>"
                                                       f"<span class='pr'><b class='{'pos' if x['p'] >= 0.8 else ''}' style='font-size:16px'>{x['p'] * 100:.0f}%</b>{gchip(r, x['p'])}<br>{self._add_button(r, x['label'], inbasket)}</span></div>" for x in g["rows"]) + "</div>"
            panes.setdefault(self.TABS_OF.get(g["title"], g["title"]), []).append(
                f"<div style='margin-top:8px'><b>{escape(g['title'])}</b> <span class='mut' style='float:right;font-size:11px'>{escape(hist)}</span>"
                f"<div class='mut' style='font-size:12px'>{escape(g['note'])}</div>{cells}</div>")
        odds_pane = self._odds_pane(c, r)
        if odds_pane:
            panes["Odds"] = [odds_pane]
        panes["Facts"] = [self._why_box(c, r)]
        order = [t for t in self.TAB_ORDER if t in panes] + [t for t in panes if t not in self.TAB_ORDER and t != "Facts"] + ["Facts"]
        tabs = "".join(f"<span class='{'on' if i == 0 else ''}' data-t='{escape(t)}'>{escape(t)}</span>" for i, t in enumerate(order))
        body = "".join(f"<div class='mpane{' on' if i == 0 else ''}' data-t='{escape(t)}'>{''.join(panes[t])}</div>" for i, t in enumerate(order))
        return f"{cmpbar}<div class='mtabs'>{tabs}</div>{body}"

    def _odds_pane(self, c, r):
        """Price movement for one game, straight from the saved snapshots: one table per source with the price at opening, 24h, 12h and 1h before
        kick-off, and now (or the close). Arrows: shortening = the chance went up, drifting = it went down."""
        try:
            t = extlines.tracker(c, r["date"], r["home"], r["away"])
        except Exception:
            return ""
        if not t:
            return ("<div class='mut' style='padding-top:10px'>No saved prices for this game yet. Every Refresh data saves the price each source shows, "
                    "with the time, so the opening price and the movement build up from now.</div>")
        arrow = {"shortening": "<b style='color:#4ade80'>▲ shortening</b>", "drifting": "<b style='color:#f87171'>▼ drifting</b>", "steady": "<span class='mut'>steady</span>"}
        nm = lambda sname: {"bookmaker": "Bookmaker"}.get(sname, sname.title())
        out = ""
        for lad in t["ladders"]:
            trs = ""
            for row in lad["rows"]:
                if row["odds"]:
                    cells = "".join(f"<td>{o:.2f}<br><span class='mut'>{p * 100:.0f}%</span></td>" for o, p in zip(row["odds"], row["p"]))
                else:
                    cells = "".join(f"<td><span class='mut'>—</span><br>{p * 100:.0f}%</td>" for p in row["p"])
                when = f"<br><span class='mut' style='font-size:10px'>{escape(row['ts'].replace('T', ' '))}</span>" if row["ts"] else ""
                trs += f"<tr><td style='text-align:left'>{escape(row['label'])}{when}</td>{cells}</tr>"
            mv = t["moves"][lad["source"]]
            words = " · ".join(f"{k} {arrow[w]} {d * 100:+.1f}" for k, w, d in zip(("Home", "Draw", "Away"), mv["word"], mv["delta"])) if mv["n"] >= 2 else "<span class='mut'>only one price saved so far</span>"
            out += (f"<div style='margin-top:8px'><b>{escape(nm(lad['source']))}</b>"
                    f"<table class='pt2'><tr><th></th><th>Home</th><th>Draw</th><th>Away</th></tr>{trs}</table>"
                    f"<div style='font-size:12px'>{words}</div></div>")
        cons = t["consensus"]
        if cons:
            out += ("<div class='srcbox'>All sources together, "
                    + " · ".join(f"{k} {arrow[w]} {d * 100:+.1f}" for k, w, d in zip(("Home", "Draw", "Away"), cons["word"], cons["delta"]))
                    + f" ({cons['sources']} sources, chance points since opening)</div>")
        return out

    def mm_fragment(self, q):
        """One game's opened card, fetched when the person taps it (the home page used to carry all of them: over 3 MB)."""
        one = lambda k: (q.get(k) or [""])[0]
        rows, _ = self.state()
        r = next((x for x in (rows or []) if x["date"] == one("d") and x["home"] == one("h") and x["away"] == one("a")), None)
        if r is None:
            return "<div class='mut' style='padding-top:10px'>This game is no longer in the list. Press Refresh.</div>"
        c = self.conn()
        try:
            inbasket = {(b["date"], b["home"], b["away"]): b["label"] for b in c.execute("SELECT date, home, away, label FROM my_basket")}
            own = {x["family"]: x for x in mypicks.market_stats(c)}
            fam = {"Result": mypicks.F_RESULT, "Team to score": mypicks.F_TEAM, "Match goals": mypicks.F_O15, "Halves": mypicks.F_BH}
            return self._mm_body(c, r, self._mm_groups(c, r), own, inbasket, fam)
        finally:
            c.close()

    MM_JS = ("<script>document.addEventListener('click',function(e){var t=e.target.closest&&e.target.closest('.mtabs span');if(!t)return;var box=t.closest('.mmb');"
             "box.querySelectorAll('.mtabs span').forEach(function(x){x.classList.toggle('on',x===t);});box.querySelectorAll('.mpane').forEach(function(p){p.classList.toggle('on',p.dataset.t===t.dataset.t);});});</script>"
             "<script>document.addEventListener('toggle',function(e){var d=e.target;if(!d.classList||!d.classList.contains('mm')||!d.open||d.dataset.loaded)return;"
             "d.dataset.loaded='1';var b=d.querySelector('.mmb');b.innerHTML=\"<div class='mut' style='padding-top:10px'>Loading…</div>\";"
             "fetch('/mmx?d='+encodeURIComponent(d.dataset.d)+'&h='+encodeURIComponent(d.dataset.h)+'&a='+encodeURIComponent(d.dataset.a))"
             ".then(function(r){return r.text();}).then(function(t){b.innerHTML=t;}).catch(function(){d.dataset.loaded='';b.innerHTML='Could not load. Close and open again.';});},true);</script>")

    def _pmymodel(self, c, rows, day, q):
        """The home screen: every match with the chance of a home win, a draw and an away win. Tap one to open all the picks of
        his kinds with a chance for each."""
        one = lambda k, d="": (q.get(k) or [d])[0]
        try:
            bar = max(0, min(95, int(one("min", "0")))) / 100
        except ValueError:
            bar = 0.0
        try:
            days = max(1, min(400, int(one("days", "3"))))
        except ValueError:
            days = 3
        first = day
        last = (date.fromisoformat(day) + timedelta(days=days - 1)).isoformat()
        picked = None
        try:
            f_, t_ = date.fromisoformat(one("from")), date.fromisoformat(one("to") or one("from"))
            if t_ < f_:
                f_, t_ = t_, f_
            first, last, picked = f_.isoformat(), t_.isoformat(), (f_.isoformat(), t_.isoformat())
        except ValueError:
            if "days" not in q:      # no choice made: open on today, with the day bar to move between days
                first = last = day
                picked = (day, day)
        adj = learn.adjustments(c)
        inbasket = {(b["date"], b["home"], b["away"]): b["label"] for b in c.execute("SELECT date, home, away, label FROM my_basket")}
        adjf = learn.adjuster(c)      # the retrained calibration when it passed its test, else the per-kind nudge
        rt = learn.retrain_status(c) or {}
        own = {r["family"]: r for r in mypicks.market_stats(c)}
        fam = {"Result": mypicks.F_RESULT, "Team to score": mypicks.F_TEAM, "Match goals": mypicks.F_O15, "Halves": mypicks.F_BH}
        d0 = date.fromisoformat(day)
        minq = f"&min={int(bar * 100)}" if bar else ""
        one_day = lambda off: (d0 + timedelta(days=off)).isoformat()
        every = picked is None and "days" not in q
        chips = ""
        rng = f"from={first}&to={last}&" if picked else f"days={days}&" if "days" in q else ""
        chips += f"<a class='chipb{' on' if bar else ''}' href='/?{rng}min=80'>Picks of 80%+</a>"
        rangeform = ("<form method='get' action='/' class='row' style='margin:10px 0;gap:8px;align-items:end'>"
                     f"<div><label class='f'>From</label><input type='date' name='from' value='{first}'></div>"
                     f"<div><label class='f'>To</label><input type='date' name='to' value='{last}'></div>"
                     + (f"<input type='hidden' name='min' value='{int(bar * 100)}'>" if bar else "")
                     + "<button class='go'>Show this range</button></form>")
        nb = c.execute("SELECT COUNT(*) FROM my_basket").fetchone()[0]
        out = (self.BASKET_JS.replace("__DISPLAY__", "block" if nb else "none").replace("__N__", str(nb)) + self.MM_JS
               + "<h1>My <i>model</i></h1>" + FILTER_BAR
               + f"<div class='chips'>{chips}</div>"
               + f"<details class='cg' style='margin:6px 0'><summary class='mut'>Pick dates</summary>{rangeform}</details>"
               "<details class='cg' style='margin:6px 0'><summary class='mut'>How to read this page</summary><p class='sub'>Each game with the chance of a home win, a draw and an away win. "
               "Tap a game for every kind of pick, each with its chance. Result chances lean on the market's prices (the market beat the app's own model in every test) and learn from your slips. Goal chances come from the app's score grid, "
               "tied to the bookmaker's over/under 2.5 line when there is one, and shared between the two teams the way the win price says. It cannot see line-ups, injuries or odds moves: check those yourself.</p></details>")
        cards, fcards, acards, nopred, thin, style_items = [], [], [], 0, 0, []
        favs = fav_set(c)
        fin_sc = finished_scores(c, [r for r in rows if first <= r["date"] <= last], day)
        fin_rows = []
        for r in rows:
            if not (first <= r["date"] <= last):
                continue
            if not enough_data(r):      # My model is for deciding: games with no price and no trustworthy model stay on the Football page only
                thin += 1
                continue
            groups = [dict(g, rows=[dict(x, p=adjf(x["p"], x["label"])) for x in g["rows"]]) for g in (r.get("breakdown") or [])] if (adj or rt.get("enabled")) else (r.get("breakdown") or [])
            if bar and not any(x["p"] >= bar for g in groups for x in g["rows"] if x["label"] not in ("Home win", "Away win")):
                continue
            hda = ([r["m_h"], r["m_d"], r["m_a"]] if r.get("m_h") is not None else [r["p_h"], r["p_d"], r["p_a"]] if r.get("p_h") is not None
                   else [r["elo"]["h"], r["elo"]["d"], r["elo"]["a"]] if r.get("elo") else [None, None, None])
            top = max(range(3), key=lambda i: hda[i]) if hda[0] is not None else -1
            boxes = "".join(f"<div class='hda{' top' if i == top else ''}'><span>{n}</span><b>{'-' if hda[i] is None else f'{hda[i] * 100:.0f}%'}</b></div>"
                            for i, n in enumerate(("Home win", "Draw", "Away win")))
            best = sorted((x for g in groups for x in g["rows"] if x["p"] >= 0.8 and x["label"] not in ("Home win", "Away win", "Draw")), key=lambda x: -x["p"])[:2]
            best_line = ("Best picks: " + " &nbsp;·&nbsp; ".join(f"{escape(x['label'])} {x['p'] * 100:.0f}%" for x in best)) if best else "No pick reaches 80% here"
            lvl = (r.get("risk") or {}).get("level")
            if r.get("m_h") is None:
                best_line += "<br><span style='color:var(--no);font-size:12px'>No bookmaker price yet: app estimate only, treat it as weaker</span>"
            nopred += not groups
            style_items.append((r, groups))
            score = fin_sc.get((r["date"], r["home"], r["away"]))
            if score:
                fin_rows.append(r)
            j = agree.football(r)
            key = (r["date"], r["home"], r["away"])
            mk_ = r.get("markets")
            chips_ = ""
            if top >= 0:
                chips_ += f"<span class='cchip'>{'HDA'[top]} {hda[top] * 100:.0f}%</span><br>"
            if mk_ and mk_.get("over25") is not None:
                o_ = mk_["over25"]
                chips_ += f"<span class='cchip g'>{'O2.5' if o_ >= 0.5 else 'U2.5'} {max(o_, 1 - o_) * 100:.0f}%</span>"
            if score:
                won_ = 0 if score[0] > score[1] else 2 if score[0] < score[1] else 1
                k_ = pick_index(r)
                chips_ = (f"<span class='csc'>{score[0]} - {score[1]}</span>" + ("" if k_ is None else
                          f"<br><span class='{'cok' if k_ == won_ else 'cno'}'>{'right' if k_ == won_ else 'wrong'}</span>"))
            hm = (f"<b>{escape(r['home'])}</b>" if top == 0 else escape(r["home"])) + tpos(r.get("pos_h"), r.get("pos_n"))
            aw_ = (f"<b>{escape(r['away'])}</b>" if top == 2 else escape(r["away"])) + tpos(r.get("pos_a"), r.get("pos_n"))
            tags = f"{ag_badge(j)}{rev_badge(r)}{' · risk ' + escape(str(lvl)) if lvl else ''}"
            tag_line = f"<div class='mut' style='font-size:11.5px;margin:2px 0 0 52px'>{tags}</div>" if tags.strip() else ""
            tag_line += f"<div style='margin:2px 0 0 52px;font-size:12px'>{edge_html(r)}{draw_html(r)}</div>" if not score else ""
            is_aw = (not score) and kicked_off(r["date"], r["time"], day)
            html_ = (f"<details class='mm fgame{' isfav' if key in favs else ''}' data-d=\"{escape(r['date'])}\" data-h=\"{escape(r['home'])}\" data-a=\"{escape(r['away'])}\"{ag_attrs(j)}><summary>"
                     f"<div class='crow'>{star(favs, key)}<span class='ct'>{'FT' if score else escape(r['time'] or '-')}</span>"
                     f"<div class='cteams'>{hm}<br>{aw_}</div><div class='cr'>{chips_}</div></div>{tag_line}{rev_line(r)}</summary>"
                     f"<div class='mut cbest' style='margin:6px 0;font-size:12px'>{best_line}</div><div class='mmb'></div></details>")
            (fcards if score else acards if is_aw else cards).append((country_of(r["league"]), (league_name(r["league"]), html_)))
        shown = len(cards) + len(fcards) + len(acards)
        learned = [(k, v) for k, v in adj.items() if v]
        if rt.get("enabled"):
            out += (f"<div class='mut' style='font-size:13px;margin:6px 0'>Retrained on your {rt['n']} graded legs. On {rt['holdout']} it had not seen, its average error fell from "
                    f"{rt['ll_plain']:.3f} to {rt['ll_model']:.3f}, so it is switched on (applied to the chances below).</div>")
        elif learned:
            out += ("<div class='mut' style='font-size:13px;margin:6px 0'>Learned from your graded slips: "
                    + " · ".join(f"{escape(k)} {v * 100:+.0f} pts" for k, v in learned) + " (already applied to the chances below)</div>")
        if picked and picked[0] == picked[1]:      # one chosen day: a date bar, and only that day's games are ever on the page
            dd = date.fromisoformat(picked[0])
            nav = lambda off: (dd + timedelta(days=off)).isoformat()
            link = lambda off, txt: f"<a class='chipb' href='/?from={nav(off)}&to={nav(off)}{minq}'>{txt}</a>"
            times = [r["rev"]["daily"]["at"] for r, _ in style_items if r.get("rev") and r["rev"].get("daily") and r["rev"]["daily"]["at"][:10] == day]
            news = sum((r.get("rev") or {}).get("new_today", 0) for r, _ in style_items)
            note = (f" · analysed today {max(times)[11:16]}" if times else "") + (f" · {news} new since" if news else "")
            out += (f"<div class='datebar' style='display:flex;justify-content:space-between;align-items:center;margin:8px 0'>{link(-1, '◀ ' + (dd - timedelta(days=1)).strftime('%a %d'))}"
                    f"<b>{dd.strftime('%a %d %b')}</b>{link(1, (dd + timedelta(days=1)).strftime('%a %d') + ' ▶')}</div>"
                    f"<div class='mut' style='font-size:13px'>{shown} game{'s' if shown != 1 else ''} on {dd.strftime('%a %d %b')}{note}</div>")
        if shown:
            out += self._style_card(c, style_items, own, fam, inbasket)
            out += counter_card(shown, len({c_ for c_, _ in cards + fcards + acards}), (f" · {thin} more upcoming game{'s' if thin != 1 else ''} without enough data are on the Football page" if thin else ""))
            rt, wr = tally(fin_rows, fin_sc)

            def by_league(g):
                by = {}
                for ln, h_ in g:
                    by.setdefault(ln, []).append(h_)
                return "".join(f"<div class='cgf'><div class='lgh'><span>{escape(ln)}</span><span>{len(hs)}</span></div>{''.join(hs)}</div>" for ln, hs in sorted(by.items()))
            grp = lambda items, ctl=True: country_groups(items, by_league, lambda c_, g: True, ctl)
            out += status_groups(grp(cards), len(cards), grp(fcards, False), len(fcards), rt, wr, False, grp(acards, False), len(acards))
        if not shown:
            out += "<div class='msg'>No match has a pick that reaches that chance in this period. Lower the bar, look further ahead, or press Refresh data.</div>"
        return out + FILTER_JS + "<p class='mut'>Chances are estimates, never guarantees. 1UP, win-either-half and both-halves chances are new estimates not yet backtested. A ticket with several picks wins only when every pick wins: see My picks for the real chance.</p>"

    def _ptables(self, c, rows, day, q):
        small = {"EX:" + slug for slug in smallleagues.FILES.values()}      # these files say which season a game belongs to; ESPN's other leagues do not
        have = [l for l, in c.execute("SELECT DISTINCT league FROM matches ORDER BY league LIKE 'EX:%', league") if l in LEAGUES or l in small]
        lg = q.get("league", [have[0] if have else ""])[0]
        lg = lg if lg in have else (have[0] if have else "")
        opts = "".join(f"<option value=\"{escape(k)}\"{' selected' if k == lg else ''}>{escape(league_name(k))}</option>" for k in have)
        table = league_table(c, lg, day) if lg else []
        trs = "".join(f"<tr><td>{t['pos']}</td><td style='text-align:left'>{escape(t['team'])}</td><td>{t['played']}</td><td>{t['gd']:+d}</td><td><b>{t['pts']}</b></td></tr>" for t in table)
        grid = (f"<div class='card'><table class='pt'><tr><th>#</th><th style='text-align:left'>Team</th><th>P</th><th>GD</th><th>Pts</th></tr>{trs}</table></div>"
                if table else "<div class='msg'>No table yet. Press Refresh data first.</div>")
        return ("<h1><i>Tables</i></h1><form class='row' method='get'>"
                f"<select name='league' onchange='this.form.submit()'>{opts}</select></form>" + grid)

    def _pbrowser(self, c, rows, day, q):
        """The browser itself is part of the Android app (a second web view beside this one). This page only appears when the app could not open it."""
        return ("<h1><i>Browser</i></h1><div class='card'><p>The in-app browser opens as a pane beside your pages in the Android app. Tap <b>Browser</b> in the bottom bar there.</p>"
                "<p class='mut'>If you are seeing this page in the app, close and reopen ProofPick so the new version loads. In a normal web browser there is nothing to open here.</p></div>")

    def _pmodelreport(self, c, rows, day, q):
        self._sync_shuffles(c)
        tab = q.get("tab", ["vs"])[0]
        return modelreport.render(c, tab if tab in ("vs", "slips", "goals", "calib") else "vs", league_name, rows=rows)

    def _phow(self, c, rows, day, q):
        return ("<h1>How it <i>works</i></h1>"
                "<div class='card'><h3>Two opinions on every game</h3><p><b>MARKET</b> is what the bookmakers think, with their profit margin taken out. "
                "<b>APP</b> is our own model: it learns each team's attack and defence from past results and from shots on target, then corrects that with what bookmakers priced both teams at in their past games (the main leagues and about 40 smaller ones), "
                "recent form, corners, ratings and rest. It never sees this game's own price. How much each of those counts was learned from 69,669 finished games.</p></div>"
                "<div class='card'><h3>What testing showed</h3><p>We replayed 10,557 real games from 20 leagues (July 2025 to December 2026) that the model had not learned from, using only what was known before each one. "
                "Error, lower is better: blind guessing 1.099, our model 1.003, the bookmakers' prices 0.997. So the model is close, but <b>the bookmakers' odds were still the more accurate probability</b>. "
                "Adding our numbers to the odds did not help. So where odds exist, MARKET is the safer line. APP matters most where there are no odds. "
                "In the smaller leagues it is further behind: 1.016 against 1.005 on 6,739 games of 16 leagues, and 1.013 against 0.998 on 3,451 games of 27 leagues whose past prices came with the app (without those prices: 1.028).</p></div>"
                "<div class='card'><h3>Cup ties</h3><p>One cup's few results say little about its clubs. So APP reads how strong a club is from the bookmakers' closing prices of its <b>past</b> games in its own league, "
                "and how far apart two leagues are from the prices of earlier cup games between their clubs. A side from outside those leagues (an under-21 team, an amateur club, a country) is known by its own earlier cup games, "
                "and marked ⚠ when there are none. Goals are counted cup by cup. On 1,583 cup games from August to December 2026: APP 0.936, our older way 1.027, the bookmakers' closing price 0.873. "
                "Picks given 65% or more: 361 games, of which 79% won (the older way: 175 games, 66%).</p></div>"
                "<div class='card'><h3>Basketball</h3><p>In US college games and the NBA, APP reads how strong a team is mostly from the bookmakers' <b>closing lines of its earlier games</b>: one closing line says more than one final score. "
                "It never sees the line of the game it predicts. We replayed 1,865 college games from 10 November to 23 December 2026 that it had not learned from: winner right 74.8% of the time and margin off by 9.5 points; "
                "the closing line itself 74.3% and 9.4; our older model, from scores only, 72.6% and 10.2. In 350 NBA games it was off by 10.6 points, the closing line by 10.5, the older model by 11.0. "
                "So it is close to the bookmakers, <b>not ahead of them</b>. The WNBA, EuroLeague and EuroCup have no free past lines, so APP uses past scores there and is further behind.</p></div>"
                "<div class='card'><h3>League table of predictors</h3><p>Same 3,504 games from 5 leagues (Aug 2024 onwards), each predicted before it was played. "
                "Average penalty for the chance given to what happened (lower is better): bookmakers' closing odds 0.969, opening odds 0.971, "
                "<b>APP 0.988</b>, our Elo rating 1.013, base rates only 1.076. APP picked the right result 52.3% of the time; the bookmakers 54.1%. "
                "APP is clearly behind the closing odds and clearly ahead of Elo. Elo is used only where APP has no data "
                "(on 801 European cup games it scored 0.966 against 1.028 for base rates).</p></div>"
                "<div class='card'><h3>Against FiveThirtyEight's SPI</h3><p>SPI stopped publishing in December 2018 in the copy we could get, so it cannot be scored on today's games. "
                "On the 1,614 games from Aug 2017 to Dec 2018 where all four had a line (5 leagues, each game predicted before it was played), average penalty: "
                "bookmakers' closing odds 0.941, <b>SPI 0.961</b>, <b>APP 0.965</b>, our Elo 0.981. SPI was a little ahead of APP, but the gap is small and "
                "both trail the bookmakers by about 0.02 to 0.025.</p></div>"
                "<div class='card'><h3>Ideas we tested and did not ship</h3><p>On 3,504 games from 5 leagues (opening and closing odds both stored): "
                "closing odds beat opening odds by only a hair; mixing 10% to 50% of our numbers into the odds always made the odds worse; "
                "re-scaling our chances (sharper, more draws) helped our own line by about 0.002 on games it had not seen, nowhere near enough to catch the odds; "
                "teams with little history are where we lag the odds most (twice as far behind), so the app warns about them instead of guessing. "
                "Football outcome chances: the market is the benchmark, and APP is shown beside it, not blended into it.</p></div>"
                "<div class='card'><h3>Corners</h3><p>The Corners tab starts from what each league sees at the moment, adds who is expected to be ahead, and then what both clubs usually win and give away. "
                "Judged on 13,958 games since August 2025 that it had not learned from, lower is better: over 8.5 corners in the game 0.650 (our older way 0.658, always giving the usual rate 0.658), "
                "over 4.5 for one team 0.651 (0.667 and 0.693). What it called 77% came in 77% of the time. There are no free past corner prices, so whether it beats a bookmaker's corner line is <b>not known</b>.</p></div>"
                "<div class='card'><h3>Simulator</h3><p>Any two teams play 10,000 matches. Results, goals, corners and cards follow My model's own chances. Shots and fouls come from each club's last 30 games, "
                "offsides and ball share from ESPN's pages of 6,880 games. The 3D match plays one of those 10,000: all 22 players decide for themselves, and it still ends with that match's goals and cards. It shows how much luck a single match holds; it adds nothing to a pick.</p></div>"
                "<div class='card'><h3>Checking the chances are honest</h3><p>The <a href='/modelreport'>Model report</a> grades every saved prediction: "
                "how big the misses were (Brier and ranked probability score), whether 60% chances happen about 60% of the time, and how the goals markets "
                "(over 2.5, both teams to score, total goals, exact score) are doing. It only uses predictions saved before kick-off.</p></div>"
                "<div class='card'><h3>What it does not know</h3><p>Injuries, line-ups, suspensions, weather and motivation. Bookmakers price those in; the model cannot.</p></div>"
                "<div class='card'><h3>Track record</h3><p>Every match you put on My slip is remembered with both lines and graded on the <a href='/results'>Results</a> page, "
                "so you can judge APP against MARKET with your own games.</p></div>"
                "<p class='mut'>Predictions are statistical estimates, never guarantees. Adults 18+. Please gamble responsibly.</p>")

    def _presults(self, c, rows, day, q):
        items = track.graded(c)
        sm = track.summary(items)

        def tile(label, hits, n):
            return f"<div class='card'><h3>{label}</h3><b style='font-size:26px'>{hits}/{n}</b><div class='mut'>{(hits * 100 // n) if n else 0}% right</div></div>" if n else \
                   f"<div class='card'><h3>{label}</h3><div class='mut'>no result yet</div></div>"
        ah, mh, dn = sm["differ"]
        head = ("<h1><i>Results</i> &amp; track record</h1><p class='sub'>Every match you put on My slip is remembered with both lines as they were then, "
                "and graded when the real score arrives (press Refresh data).</p>")
        from scoresense import edgecheck
        head += edgecheck.clv_card(c)
        if not items:
            return head + "<div class='card'><p class='mut'>Nothing tracked yet. Put a match on My slip and it will appear here.</p></div>" + self._viti_results(c)
        tiles = "<div class='grid'>" + tile("APP model", *sm["app"]) + tile("MARKET", *sm["market"]) + tile("My slip picks", *sm["slip"]) + "</div>"
        vs = (f"<div class='card'><h3>When App and Market disagreed</h3><p>{dn} games: App was right in <b>{ah}</b>, Market in <b>{mh}</b>.</p></div>" if dn else "")

        def cell(pick, hit, p=None):
            if pick is None:
                return "<span class='mut'>-</span>"
            mark = "" if hit is None else (" ✓" if hit else " ✗")
            col = "" if hit is None else ("color:#1fd36e" if hit else "color:#ff6b6b")
            pct = f" {p * 100:.0f}%" if p else ""
            return f"<span style='{col}'>{PICK_SHORT[pick]}{pct}{mark}</span>"
        trs = ""
        for t in items:
            res = f"{t['score']} ({PICK_SHORT[t['result']]})" if t["result"] else "<span class='mut'>waiting</span>"
            trs += (f"<tr><td>{escape(t['date'])}<br><span class='mut'>{escape(t['league'])}</span></td><td>{escape(t['home'])} v {escape(t['away'])}</td>"
                    f"<td>{cell(t['app_pick'], t['app_hit'], t['app_p'])}</td><td>{cell(t['market_pick'], t['market_hit'], t['market_p'])}</td>"
                    f"<td>{cell(t['slip_pick'], t['slip_hit'])}<br><span class='mut'>{escape(t['slip_src'] or '')}</span></td><td>{res}</td></tr>")
        table = ("<div class='card' style='overflow-x:auto'><table><tr><th>Date</th><th>Match</th><th>App</th><th>Market</th><th>My pick</th><th>Result</th></tr>"
                 + trs + "</table><p class='mut'>Small samples prove little: judge App against Market over many games. A match is graded only when its league's results are downloaded.</p></div>")
        return head + tiles + vs + table + self._viti_results(c)


class Handler(BaseHTTPRequestHandler):
    app = None
    token = None

    def log_message(self, *a):
        pass

    def _ok_host(self):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        if host in ("127.0.0.1", "localhost", "::1"):
            return True
        self._send(403, "text/plain", "forbidden")
        return False

    def _cookie_ok(self):
        want = self.token
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "ss" and hmac.compare_digest(v.encode(), want.encode()):
                return True
        return False

    def _authed(self):
        """On the phone the app starts the server with a random token and opens the first page with ?k=token; the server then sets a strict
        cookie and every later request must carry it, so another app on the phone that finds the port gets nothing. No token set (Mac, tests) = no check."""
        if not self.token:
            return True
        if self.command == "GET":
            u = urlparse(self.path)
            k = parse_qs(u.query).get("k", [""])[0]
            if k and hmac.compare_digest(k.encode(), self.token.encode()):
                rest = urlencode([(a, b) for a, b in parse_qsl(u.query) if a != "k"])
                self._send(302, "text/plain", "", {"Location": u.path + ("?" + rest if rest else ""),
                                                   "Set-Cookie": f"ss={self.token}; Path=/; HttpOnly; SameSite=Strict"})
                return False
        if self._cookie_ok():
            return True
        self._send(403, "text/plain", "forbidden")
        return False

    def _same_origin(self):
        """Every POST changes something, so only the app's own pages may send one. A web page open in the in-app browser (or any browser on the
        phone) could otherwise post a form to 127.0.0.1 and swap a saved key, add a source or start a Refresh. Browsers always send Origin
        and/or Sec-Fetch-Site with a POST; a request with neither is not from a web page."""
        origin = self.headers.get("Origin")
        if origin is not None:
            o = urlparse(origin)
            try:
                port = o.port
            except ValueError:
                port = None
            if not (o.scheme == "http" and o.hostname in ("127.0.0.1", "localhost", "::1") and port == self.server.server_address[1]):
                self._send(403, "text/plain", "forbidden")
                return False
        site = (self.headers.get("Sec-Fetch-Site") or "").lower()
        if site and site not in ("same-origin", "none"):
            self._send(403, "text/plain", "forbidden")
            return False
        return True

    def _send(self, code, ctype, body, extra=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype if isinstance(body, bytes) else ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self._ok_host() or not self._authed():
            return
        u = urlparse(self.path)
        if u.path == "/health":
            return self._send(200, "text/plain", "ok")
        if u.path == "/search":
            return self._send(200, "application/json", json.dumps(self.app.handle_search((parse_qs(u.query).get("q") or [""])[0][:80])))
        if u.path == "/mmx":
            return self._send(200, "text/html", self.app.mm_fragment(parse_qs(u.query)))
        if u.path == "/widgetslip":      # the widget's "Open in slip": its picked games go onto the slip, then the slip page opens
            self.app.handle_widgetslip()
            return self._send(303, "text/plain", "", {"Location": "/slip"})
        if u.path.startswith("/sim3d/"):         # the files of the 3D match
            got = simpage.asset(u.path[7:])
            return self._send(200, got[0], got[1], {"Cache-Control": got[2]}) if got else self._send(404, "text/plain", "not found")
        if u.path == "/ready":   # the loading page asks this instead of reloading itself blindly
            return self._send(200, "text/plain", "yes" if self.app.state()[0] is not None else "no")
        if u.path == "/value":           # the page this one replaced: old links still work
            return self._send(303, "text/plain", "", {"Location": "/sporty"})
        if u.path == "/backup.zip":
            return self._send(200, "application/zip", self.app.backup_zip(),
                              {"Content-Disposition": f"attachment; filename=proofpick-backup-{date.today().isoformat()}.zip"})
        if u.path == "/report.csv":
            return self._send(200, "text/csv", self.app.report_csv(),
                              {"Content-Disposition": "attachment; filename=scoresense-graded-games.csv"})
        try:
            html = self.app.page(u.path, parse_qs(u.query))
        except Exception as e:   # show the problem instead of closing the connection with no reply
            return self._send(500, "text/html", f"<body style='font-family:sans-serif;padding:20px'><h2>Something went wrong</h2><p>{escape(repr(e))}</p>"
                                                 "<p><a href='/'>Back to start</a></p></body>")
        if html is not None:
            return self._send(200, "text/html", html)
        self._send(404, "text/plain", "not found")

    def _backup_file(self, n):
        """A backup file sent from Settings goes straight to the app's folder, piece by piece."""
        if not 0 < n <= backup.MAX_FILE:
            return {"error": "That file is empty." if n <= 0 else "That file is too big to be a ProofPick backup."}
        with self.app._bk_lock:
            self.app._bk_forget()
            with open(self.app._bk_in, "wb") as f:
                while n > 0:
                    part = self.rfile.read(min(n, 1 << 20))
                    if not part:
                        break
                    f.write(part)
                    n -= len(part)
            return self.app.backup_check((parse_qs(urlparse(self.path).query).get("name") or ["the file"])[0][:120])

    def do_POST(self):
        if not self._ok_host() or not self._authed() or not self._same_origin():
            return
        n = int(self.headers.get("Content-Length") or 0)
        path = urlparse(self.path).path
        if path == "/backup/check":
            return self._send(200, "application/json", json.dumps(self._backup_file(n)))
        self._body = self.rfile.read(n).decode("utf-8", "replace") if n else ""
        if path == "/backup/saved":
            self.app.backup_saved()
            return self._send(200, "text/plain", "ok")
        if path in ("/backup/load", "/backup/cancel"):
            return self._send(303, "text/plain", "", {"Location": self.app.handle_backup(path)})
        if path == "/mypicks/parse":
            status, payload = self.app.handle_parse(parse_qs(self._body))
            return self._send(status, "application/json", json.dumps(payload))
        if path in ("/basket/add", "/basket/remove", "/basket/clear"):
            status, payload = self.app.handle_basket(path, parse_qs(self._body))
            return self._send(status, "application/json", json.dumps(payload))
        if path == "/mypicks/prices":
            status, payload = self.app.handle_prices(parse_qs(self._body))
            return self._send(status, "application/json", json.dumps(payload))
        if path == "/mypicks/addmany":
            status, payload = self.app.handle_addmany(parse_qs(self._body))
            return self._send(status, "application/json", json.dumps(payload))
        if path == "/fav":
            status, payload = self.app.handle_fav(parse_qs(self._body))
            return self._send(status, "application/json", json.dumps(payload))
        if path == "/mypicks/read":
            status, payload = self.app.handle_read(parse_qs(self._body))
            return self._send(status, "application/json", json.dumps(payload))
        if path.startswith(("/sources/", "/slip/", "/mypicks/")) or path in ("/alias", "/setting", "/ask/track"):
            try:
                where = self.app.handle_post(path, parse_qs(self._body))
            except Exception as e:
                self.app._set_message(f"That did not work: {e}", True)
                where = "/settings"
            return self._send(303, "text/plain", "", {"Location": where})
        if path == "/refresh":
            form = parse_qs(self._body)
            self.app.handle_refresh((form.get("scope") or ["all"])[0])
            back = (form.get("next") or ["/"])[0]
            return self._send(303, "text/plain", "", {"Location": back if back.startswith("/") and not back.startswith("//") else "/"})
        if path == "/sporty/check":
            self.app.handle_sporty()
            return self._send(303, "text/plain", "", {"Location": "/sporty"})
        if path == "/recheck":
            self._send(200, "text/plain", "started" if self.app.handle_recheck() else "skipped")
            return
        if path == "/modeltest/run":
            from scoresense import modeltest
            form = parse_qs(self._body)
            sport = (form.get("sport") or ["football"])[0]
            sport = sport if sport in modeltest.MODELS else "football"
            size = (form.get("size") or ["2000"])[0]
            keys = [k for k in form.get("m", []) if k in dict(modeltest.MODELS[sport])] or modeltest.default_keys(sport)
            self.app.handle_modeltest(sport, size, keys)
            return self._send(303, "text/plain", "", {"Location": "/modeltest?sport=" + sport})
        if path == "/quit":
            self._send(200, "text/plain", "bye")
            if self.app.on_quit:
                self.app.on_quit()
            return
        self._send(404, "text/plain", "not found")


def make_server(app, host="127.0.0.1", port=0, token=None):
    handler = type("BoundHandler", (Handler,), {"app": app, "token": token})
    return ThreadingHTTPServer((host, port), handler)
