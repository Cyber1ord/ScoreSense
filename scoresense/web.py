"""ScoreSense screen as plain HTML served from this computer only (no browser engine tricks, no Streamlit)."""
import threading
from datetime import date, timedelta
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from scoresense.context import team_profile
from scoresense.db import connect, init_schema
from scoresense.fixtures import fixture_rows, sort_rows
from scoresense.loader import LEAGUE_NAMES, refresh
from scoresense.slip import build_slip
from scoresense.sources import get_setting, set_setting, KINDS, add_alias, add_source, delete_source, load_sources, probe, set_enabled

LEAGUES = LEAGUE_NAMES
DISCLAIMER = "Predictions are statistical estimates, never guarantees. Adults 18+. Please gamble responsibly."
COLS = [("1", "h"), ("X", "d"), ("2", "a"), ("1X", "dc_1x"), ("12", "dc_12"), ("X2", "dc_x2"),
        ("DNB 1", "dnb_h"), ("DNB 2", "dnb_a"), ("O2.5", "over25"), ("BTTS", "btts")]
SORTS = {"time": "Kick-off time", "top": "Top pick chance", "gap": "Top pick vs market", "h": "Home win",
         "d": "Draw", "a": "Away win", "over25": "Over 2.5 goals", "btts": "Both teams score"}
def league_name(code):
    return LEAGUES.get(code) or (code[3:] if code.startswith("OA:") else code)


PICK_NAME = {"h": "Home win", "d": "Draw", "a": "Away win"}
NAV = [("/", "Dashboard", "Explore"), ("/fixtures", "Matches & predictions", None), ("/live", "Live matches", None),
       ("/results", "Results", None), ("/slip", "Build a slip", "Your slips"), ("/team", "Team profile", "Tools"), ("/settings", "Settings", None)]

CSS = """
*{box-sizing:border-box}body{margin:0;background:#161616;color:#eee;font:15px -apple-system,Roboto,Arial,sans-serif}
a{color:#ffd400;text-decoration:none}
.app{display:flex;min-height:100vh}
nav.side{width:230px;flex:none;background:#1c1c1c;border-right:1px solid #2e2e2e;padding:18px 12px;position:sticky;top:0;height:100vh;overflow:auto}
.logo{font-size:20px;font-weight:800;padding:0 10px 14px}.logo b{color:#ffd400}
.grp{color:#8a8a8a;font-size:11px;letter-spacing:.12em;text-transform:uppercase;padding:14px 10px 6px}
nav.side a.item{display:block;padding:10px 12px;border-radius:10px;color:#cfcfcf;margin:2px 0}
nav.side a.item.on{background:#2b2700;color:#ffd400;border:1px solid #5a4f00}
.safe{position:absolute;bottom:0}.note{color:#8a8a8a;font-size:12px;padding:16px 10px}
.main{flex:1;min-width:0}
header.topbar{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:14px 22px;border-bottom:1px solid #2e2e2e;background:#1c1c1c}
header.topbar h2{margin:0;font-size:18px}header.topbar .dt{color:#8a8a8a;margin-left:10px;font-size:13px}
.page{padding:22px;max-width:1100px}
h1{font-size:34px;margin:6px 0 4px}h1 i{color:#ffd400;font-family:Georgia,serif;font-weight:400}
.sub{color:#a0a0a0;margin:0 0 20px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin-bottom:18px}
.card{background:#1f1f1f;border:1px solid #303030;border-radius:16px;padding:16px}
.card .k{color:#a0a0a0;font-size:12px;letter-spacing:.08em;text-transform:uppercase}
.card .v{font-size:32px;font-weight:700;margin:6px 0 2px}.card .v.y{color:#ffd400}
.two{display:grid;grid-template-columns:3fr 2fr;gap:14px}
.card h3{margin:0 0 4px;font-size:16px}.mut{color:#a0a0a0;font-size:13px}
.pos{color:#ffd400;font-weight:700}.neg{color:#c8c8c8;font-weight:700}
button,select,input{background:#262626;color:#eee;border:1px solid #444;border-radius:10px;padding:10px 12px;font-size:15px;font-family:inherit}
button.go{background:#ffd400;color:#141414;border:0;font-weight:700;cursor:pointer}
label.f{display:block;color:#a0a0a0;font-size:12px;letter-spacing:.08em;text-transform:uppercase;margin:12px 0 6px}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end}
.msg{background:#262626;border-left:4px solid #ffd400;padding:10px 14px;margin:10px 0;border-radius:6px}.err{border-color:#e5534b}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
.chipb{padding:9px 16px;border-radius:12px;background:#222;border:1px solid #3a3a3a;color:#ddd}
.chipb.on{background:#f2f2f2;color:#141414;font-weight:700}
.match{background:#1f1f1f;border:1px solid #303030;border-radius:16px;padding:14px 16px;margin:10px 0}
.match .top{display:flex;justify-content:space-between;color:#a0a0a0;font-size:12px;margin-bottom:8px}
.match .teams{font-size:16px;line-height:1.5}.match .teams span{color:#8a8a8a;font-size:12px}
.bar{display:flex;height:26px;border-radius:7px;overflow:hidden;font-size:12px;font-weight:700;margin:10px 0 6px}
.bar div{display:flex;align-items:center;justify-content:center;color:#141414;min-width:30px}
.h{background:#ffd400}.d{background:#8c8c8c}.a{background:#e6e6e6}
details summary{cursor:pointer;color:#ffd400;font-size:13px;margin-top:6px}
.mk{display:grid;grid-template-columns:repeat(auto-fill,minmax(68px,1fr));gap:6px;margin-top:8px}
.mk div{background:#262626;border-radius:8px;padding:6px;text-align:center;font-size:12px;color:#a0a0a0}.mk b{display:block;color:#eee;font-size:15px}
.mk div.top{background:#ffd400;color:#141414}.mk div.top b{color:#141414}
.tabs{display:flex;gap:6px;overflow-x:auto;padding-bottom:6px;margin:10px 0}
.tab{white-space:nowrap;padding:9px 14px;border-radius:10px;background:#222;border:1px solid #3a3a3a;color:#ddd}.tab.on{background:#ffd400;color:#141414;font-weight:700}
.lg{background:#262626;padding:8px 12px;font-weight:700;border-radius:8px 8px 0 0;margin-top:14px;color:#ffd400}
.mr{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:11px 12px;border-bottom:1px solid #2a2a2a;background:#1c1c1c}
.tt{color:#a0a0a0;width:46px;flex:none}.tms{flex:1 1 260px;min-width:200px}.tm{font-weight:600}.dash{color:#777;margin:0 8px}
.pr{display:flex;gap:6px;flex-wrap:wrap;align-items:center}.pc{background:#262626;border-radius:8px;padding:5px 9px;font-size:13px;color:#a0a0a0;white-space:nowrap}
.pc b{color:#eee}.pc.top{background:#ffd400;color:#141414}.pc.top b{color:#141414}.pc.g{background:#202020;border:1px solid #333}
.pk{font-size:12px;color:#ffd400;font-weight:700;margin-left:4px;white-space:nowrap}
.ticket{border:1px dashed #5a4f00;background:#1f1d0d}
.pick{display:flex;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid #333}
.big{font-size:30px;font-weight:800;color:#ffd400;font-family:ui-monospace,Menlo,monospace}
.chip{display:inline-block;width:22px;height:22px;border-radius:5px;text-align:center;line-height:22px;font-weight:700;font-size:11px;margin-right:3px;color:#141414}
.W{background:#ffd400}.D{background:#8c8c8c}.L{background:#e5534b}
table.sp{border-collapse:collapse}.sp th,.sp td{padding:4px 12px;text-align:center;border-bottom:1px solid #2a2a2a}
@media(max-width:820px){.app{display:block}nav.side{width:auto;height:auto;position:static;display:flex;overflow-x:auto;gap:4px;padding:8px;border-right:0;border-bottom:1px solid #2e2e2e}
.logo,.grp,.note{display:none}nav.side a.item{white-space:nowrap}.two{grid-template-columns:1fr}.page{padding:14px}h1{font-size:26px}header.topbar{padding:10px 14px}}
""".strip()


def pct(x):
    return "–" if x is None else f"{x * 100:.0f}%"


def tag(pos, rest):
    bits = ([f"#{pos}"] if pos else []) + ([f"{rest}d rest"] if rest is not None else [])
    return escape(" · ".join(bits))


def gap_text(gap):
    if gap is None:
        return '<span class="mut">no market odds</span>'
    return f'<span class="{"pos" if gap >= 0 else "neg"}">{gap:+.0f} pts vs market</span>'


def chips(form):
    return "".join(f'<span class="chip {escape(c)}">{escape(c)}</span>' for c in form) or '<span class="mut">no games</span>'


def match_card(r):
    warn = " ⚠" if r["unseen"] else ""
    mk = r["markets"]
    head = (f"<div class='top'><span>{escape(league_name(r['league']))}</span>"
            f"<span>{escape(r['date'])} · {escape(r['time'] or '')}</span></div>"
            f"<div class='teams'><b>{escape(r['home'])}</b>{warn} <span>{tag(r['pos_h'], r['rest_h'])}</span><br>"
            f"<b>{escape(r['away'])}</b> <span>{tag(r['pos_a'], r['rest_a'])}</span></div>")
    if mk is None:
        return f"<div class='match'>{head}<p class='mut'>No model data yet. Press Refresh data.</p></div>"
    bar = "".join(f"<div class='{k}' style='width:{mk[k] * 100:.0f}%'>{pct(mk[k])}</div>" for k in "hda")
    best = r["top"]
    odds = r.get("odds")
    pick = (f"<div>Model pick: <b>{PICK_NAME[best]}</b> {pct(mk[best])}"
            + (f" · odds {odds[best]:.2f}" if odds else "") + f" · {gap_text(r['gap_top'])}</div>")
    more = "".join(f"<div class='{'top' if key == best else ''}'>{label}<b>{pct(mk[key])}</b></div>" for label, key in COLS)
    return (f"<div class='match'>{head}<div class='bar'>{bar}</div><div class='mut'>1 home · X draw · 2 away</div>{pick}"
            f"<details><summary>More markets</summary><div class='mk'>{more}</div></details></div>")


def match_row(r):
    """One LiveScore-style line: time, teams, 1/X/2 chances, goals, both teams score, pick."""
    mk = r["markets"]
    teams = (f"<span class='tm'>{escape(r['home'])}{' ⚠' if r['unseen'] else ''}</span><span class='dash'>–</span>"
             f"<span class='tm'>{escape(r['away'])}</span>")
    if mk is None and r.get("m_h") is not None:   # no model for this competition: show what the bookmakers think
        mm = {"h": r["m_h"], "d": r["m_d"], "a": r["m_a"]}
        top = max(mm, key=mm.get)
        cell = lambda k, lab: f"<span class='pc{' top' if k == top else ''}'>{lab} <b>{mm[k] * 100:.0f}%</b></span>"
        return (f"<div class='mr'><span class='tt'>{escape(r['time'] or '')}</span><span class='tms'>{teams}</span>"
                f"<span class='pr'>{cell('h', '1')}{cell('d', 'X')}{cell('a', '2')}"
                f"<span class='pk' title='bookmaker odds with the margin removed; the app has no model for this competition'>Market: {PICK_NAME[top]}</span></span></div>")
    if mk is None:
        return f"<div class='mr'><span class='tt'>{escape(r['time'] or '')}</span><span class='tms'>{teams}</span><span class='mut pr'>no prediction yet</span></div>"
    best = r["top"]
    cell = lambda k, lab: f"<span class='pc{' top' if k == best else ''}'>{lab} <b>{pct(mk[k])}</b></span>"
    goals = ("Over 2.5" if mk["over25"] >= 0.5 else "Under 2.5", mk["over25"] if mk["over25"] >= 0.5 else 1 - mk["over25"])
    btts = ("BTTS yes", mk["btts"]) if mk["btts"] >= 0.5 else ("BTTS no", 1 - mk["btts"])
    pick = {"h": "Home win", "d": "Draw", "a": "Away win"}[best]
    return (f"<div class='mr'><span class='tt'>{escape(r['time'] or '')}</span><span class='tms'>{teams}</span>"
            f"<span class='pr'>{cell('h', '1')}{cell('d', 'X')}{cell('a', '2')}"
            f"<span class='pc g'>{goals[0]} <b>{pct(goals[1])}</b></span><span class='pc g'>{btts[0]} <b>{pct(btts[1])}</b></span>"
            f"<span class='pk'>{pick}</span></span></div>")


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


def stat(k, v, note="", y=True):
    return f"<div class='card'><div class='k'>{k}</div><div class='v{' y' if y else ''}'>{v}</div><div class='mut'>{note}</div></div>"


def shell(title, active, body, show_quit=True, refresh_seconds=None, today=""):
    meta = f'<meta http-equiv="refresh" content="{refresh_seconds}">' if refresh_seconds else ""
    items = ""
    for path, name, group in NAV:
        if group:
            items += f"<div class='grp'>{group}</div>"
        items += f"<a class='item{' on' if path == active else ''}' href='{path}'>{name}</a>"
    try:
        d = date.fromisoformat(today).strftime("%A %d %B")
    except ValueError:
        d = ""
    quit_btn = ("<form method='post' action='/quit' style='display:inline' onsubmit=\"fetch('/quit',{method:'POST'});"
                "document.body.innerHTML='<p style=padding:20px>ScoreSense stopped. You can close this window.</p>';return false\">"
                "<button>Quit</button></form>" if show_quit else "")
    return (f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"{meta}<title>ScoreSense</title><style>{CSS}</style></head><body><div class='app'>"
            f"<nav class='side'><div class='logo'>Score<b>Sense</b></div>{items}"
            f"<div class='note'>18+ Play responsibly. Estimates, never guarantees. ScoreSense never places bets or holds money.</div></nav>"
            f"<div class='main'><header class='topbar'><div><h2 style='display:inline'>{escape(title)}</h2><span class='dt'>{escape(d)}</span></div>"
            f"<div><form method='post' action='/refresh' style='display:inline'><button class='go'>Refresh data ⟳</button></form> {quit_btn}</div></header>"
            f"<div class='page'>{body}<hr style='border-color:#2e2e2e;margin-top:28px'><p class='mut'>{escape(DISCLAIMER)}</p></div></div></div></body></html>")


class App:
    def __init__(self, db_path, refresh_fn=None, on_quit=None, today_fn=None, show_quit=True, fetch_fn=None):
        self.db_path = db_path
        self.refresh_fn = refresh_fn or (lambda c: refresh(c, sources=load_sources(c, enabled_only=True)))
        self.fetch_fn = fetch_fn
        self.on_quit = on_quit
        self.show_quit = show_quit
        self.today_fn = today_fn or (lambda: date.today().isoformat())
        self._lock = threading.Lock()
        self._rows = None
        self._rows_day = None
        self._busy = False
        self._message = None

    def conn(self):
        c = connect(self.db_path)
        init_schema(c)
        return c

    def state(self):
        with self._lock:
            return self._rows, self._rows_day

    def start_compute(self):
        with self._lock:
            if self._busy:
                return
            self._busy = True
        threading.Thread(target=self._compute, daemon=True).start()

    def _compute(self):
        day = self.today_fn()
        try:
            c = self.conn()
            try:
                rows = fixture_rows(c, day)
            finally:
                c.close()
        except Exception as e:  # show the problem on screen instead of dying silently
            rows = []
            self._set_message(f"Could not calculate predictions: {e}", True)
        with self._lock:
            self._rows, self._rows_day, self._busy = rows, day, False

    def _set_message(self, text, error=False):
        with self._lock:
            self._message = (self._message or []) + [(text, error)]

    def handle_refresh(self):
        with self._lock:
            if self._busy:
                return
            self._rows, self._busy = None, True
        threading.Thread(target=self._refresh_then_compute, daemon=True).start()

    def _refresh_then_compute(self):
        try:
            c = self.conn()
            try:
                rep = self.refresh_fn(c)
            finally:
                c.close()
            self._set_message(f"Refresh done. {rep.rows_added} new rows.")
            for name, text in getattr(rep, "status", {}).items():
                self._set_message(f"{name}: {text}")
            if rep.unknown_names:
                self._set_message("Team names not matched with any past match: " + ", ".join(rep.unknown_names), True)
            for err in rep.errors:
                self._set_message(err, True)
        except Exception as e:
            self._set_message(f"Refresh failed: {e}", True)
        self._compute()

    def _take_messages(self):
        with self._lock:
            m, self._message = self._message or [], None
        return "".join(f"<div class='msg{' err' if err else ''}'>{escape(t)}</div>" for t, err in m)

    # ---------- pages ----------
    def page(self, path, query):
        """Returns html for a known path, or None."""
        known = {"/": "Dashboard", "/fixtures": "Matches", "/slip": "Build a slip", "/team": "Team profile",
                 "/live": "Live matches", "/results": "Results", "/settings": "Settings"}
        if path not in known:
            return None
        rows, day = self.state()
        needs_rows = path in ("/", "/fixtures", "/slip")
        if rows is not None and day != self.today_fn():
            self.start_compute()  # the date moved on: rebuild
        if rows is None and needs_rows:
            self.start_compute()
            body = "<h1>Getting <i>ready</i></h1><div class='msg'>Calculating predictions… this page reloads by itself.</div>"
            return shell(known[path], path, body, self.show_quit, 2, self.today_fn())
        c = self.conn()
        try:
            msgs = self._take_messages()
            body = getattr(self, "_p" + (path.strip("/") or "home"))(c, rows or [], day or self.today_fn(), query)
        finally:
            c.close()
        return shell(known[path], path, msgs + body, self.show_quit, None, day or self.today_fn())

    def _phome(self, c, rows, day, q):
        week_end = (date.fromisoformat(day) + timedelta(days=7)).isoformat()
        priced = [r for r in rows if r["markets"] and r["odds"] and not r["unseen"]]
        status = "".join(
            f"<div class='pick'><span>{escape(LEAGUES.get(l, l))}</span><span class='mut'>{n} past matches · to {escape(last)}</span></div>"
            for l, n, last in c.execute("SELECT league, COUNT(*), MAX(date) FROM matches GROUP BY league ORDER BY league")
        ) or "<p class='mut'>No past matches yet. Press Refresh data (needs internet).</p>"
        up = "".join(match_card(r) for r in rows[:5]) or "<div class='msg'>No upcoming fixtures yet. Press Refresh data, then check <a href='/settings'>Settings</a> to see what each data source found.</div>"
        return (f"<h1>Hello. <i>Matchday</i></h1><p class='sub'>Your fixtures and predictions at a glance.</p><div class='cards'>"
                + stat("Fixtures today", sum(r["date"] == day for r in rows), "From downloaded data")
                + stat("Next 7 days", sum(r["date"] <= week_end for r in rows), "Matches coming up")
                + stat("With real odds", len(priced), "Usable in a slip")
                + stat("Live now", 0, "Live mode comes later", False) + "</div>"
                "<div class='two'><div class='card'><h3>Quick slip</h3><p class='mut'>Pick the odds you want; the rest is in Build a slip.</p>"
                "<form method='get' action='/slip'><input type='hidden' name='run' value='1'><div class='row'>"
                "<div><label class='f'>Target odds</label><input name='target' value='5' size='6'></div>"
                "<div><label class='f'>Style</label><select name='risk'><option>safe</option><option selected>balanced</option>"
                "<option>adventurous</option></select></div><button class='go'>Build</button></div></form></div>"
                f"<div class='card'><h3>Data</h3><p class='mut'>What the model learned from.</p>{status}</div></div>"
                f"<h2>Upcoming fixtures <a href='/fixtures' style='font-size:14px'>All fixtures</a></h2>{up}")

    def _pfixtures(self, c, rows, day, q):
        dates = sorted({r["date"] for r in rows})[:10]
        pick_day = q.get("d", [""])[0]
        pick_day = pick_day if pick_day in dates else (dates[0] if dates else "")
        league = q.get("league", ["all"])[0]
        tabs = "".join(
            f"<a class='tab{' on' if d == pick_day else ''}' href='?d={d}&league={quote(league)}'>"
            f"{'Today' if d == day else date.fromisoformat(d).strftime('%a %d %b')}</a>" for d in dates)
        extra = sorted({r["league"] for r in rows if r["league"] not in LEAGUES})
        every = [c for c in extra if c.startswith("OA:UEFA")] + list(LEAGUES) + [c for c in extra if not c.startswith("OA:UEFA")]
        league = league if league in every else "all"
        lopts = "".join(f"<option value=\"{escape(k)}\"{' selected' if k == league else ''}>{escape(league_name(k) if k != 'all' else 'All leagues')}</option>"
                        for k in ["all"] + every)
        shown = [r for r in rows if r["date"] == pick_day and league in ("all", r["league"])]
        body = ""
        for code in every:
            lr = sorted([r for r in shown if r["league"] == code], key=lambda r: r["time"] or "")
            if lr:
                body += f"<div class='lg'>{escape(league_name(code))}</div>" + "".join(match_row(r) for r in lr)
        if not body:
            body = "<div class='msg'>No matches for this day. Press Refresh data, then check <a href='/settings'>Settings</a> to see what each source found.</div>"
        return ("<h1>Matches &amp; <i>predictions</i></h1>"
                "<p class='sub'>1 = home win, X = draw, 2 = away win. Yellow = the model's top pick. Goals and both-teams-score show the likelier side.</p>"
                f"<div class='tabs'>{tabs}</div><form class='row' method='get'><input type='hidden' name='d' value='{pick_day}'>"
                f"<select name='league' onchange='this.form.submit()'>{lopts}</select></form>{body}"
                "<p class='mut'>Estimates from past results, never guarantees. Only leagues with downloaded history have predictions.</p>")

    def _pslip(self, c, rows, day, q):
        when = q.get("when", ["week"])[0]
        when = when if when in ("today", "tomorrow", "week", "all") else "week"
        risk = q.get("risk", ["balanced"])[0]
        risk = risk if risk in ("safe", "balanced", "adventurous") else "balanced"
        try:
            target = max(1.01, float(q.get("target", ["5"])[0]))
        except ValueError:
            target = 5.0
        try:
            max_picks = int(q.get("max", [""])[0]) or None
        except ValueError:
            max_picks = None
        d0 = date.fromisoformat(day)
        span = {"today": (d0, d0), "tomorrow": (d0 + timedelta(1), d0 + timedelta(1)), "week": (d0, d0 + timedelta(6)), "all": (d0, d0 + timedelta(400))}[when]
        wchips = "".join(f"<label class='chipb{' on' if k == when else ''}'><input type='radio' name='when' value='{k}' "
                         f"style='display:none'{' checked' if k == when else ''} onchange='this.form.submit()'>{t}</label>"
                         for k, t in (("today", "Today"), ("tomorrow", "Tomorrow"), ("week", "Next 7 days"), ("all", "Everything loaded")))
        ropts = "".join(f"<option{' selected' if r == risk else ''}>{r}</option>" for r in ("safe", "balanced", "adventurous"))
        form = ("<div class='card'><form method='get'><input type='hidden' name='run' value='1'>"
                f"<label class='f'>When are you playing?</label><div class='chips'>{wchips}</div>"
                "<label class='f'>Which sport?</label><div class='chips'><span class='chipb on'>Football</span><span class='chipb mut'>Basketball (later)</span></div>"
                f"<div class='row'><div><label class='f'>How bold?</label><select name='risk'>{ropts}</select></div>"
                f"<div><label class='f'>Target combined odds</label><input name='target' value='{target:g}' size='6'></div>"
                f"<div><label class='f'>Max selections</label><input name='max' value='{max_picks or ''}' placeholder='no limit' size='8'></div></div>"
                "<p class='mut'>Safe: most likely results. Balanced: likely and good value. Adventurous: best value, bigger risk. "
                "Only matches with real bookmaker odds are used.</p><button class='go'>Build slip →</button></form></div>")
        out = "<h1>Build a <i>slip</i></h1><p class='sub'>The model picks one result per match until your target odds are reached.</p>" + form
        if q.get("run"):
            s = build_slip(rows, target, risk, max_picks, span[0].isoformat(), span[1].isoformat())
            if not s["picks"]:
                out += "<div class='msg'>No match with a model and real odds in that period. Press Refresh data, or choose a longer period.</div>"
            else:
                lines = "".join(f"<div class='pick'><span><b>{escape(p['home'])}</b> v <b>{escape(p['away'])}</b><br>"
                                f"<span class='mut'>{escape(p['date'])} {escape(p['time'] or '')} · {escape(league_name(p['league']))}</span></span>"
                                f"<span style='text-align:right'><b class='pos'>{p['pick']}</b> @ {p['odds']:.2f}<br>"
                                f"<span class='mut'>model {pct(p['chance'])}</span></span></div>" for p in s["picks"])
                note = ("" if s["reached"] else f"<div class='msg err'>Target {target:g} not reached with the matches available. This is the closest slip.</div>")
                out += (f"<div class='card ticket' style='margin-top:14px'><h3>Your picks</h3>{lines}"
                        f"<div class='row' style='margin-top:12px;justify-content:space-between'><div><div class='k mut'>Combined odds</div>"
                        f"<div class='big'>{s['odds']:.2f}</div></div><div><div class='k mut'>Model chance all win</div>"
                        f"<div class='big'>{s['chance'] * 100:.1f}%</div></div></div></div>{note}"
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
                      f"<div class='mut'>Last refresh: {escape(s['last_run'] or 'never')} · {escape(s['last_status'] or 'nothing downloaded yet')}</div></div>")
        key = get_setting(c, "oddsapi_key")
        used = get_setting(c, f"oa_calls_{day[:7]}", "0")
        keycard = ("<div class='card'><h3>The Odds API key</h3><p class='mut'>Free key from the-odds-api.com (no card needed). "
                   "It gives upcoming games and bookmaker odds for the Champions League, Europa League and the five big leagues. "
                   "Free plan: 500 credits a month; each Refresh uses about 7.</p>"
                   + (f"<p>Key saved (ends …{escape(key[-4:])}). Credits used this month: {escape(used)} of 500.</p>" if key else "<p class='mut'>No key saved yet.</p>")
                   + "<form method='post' action='/setting' class='row'><input name='oddsapi_key' placeholder='paste key here' style='width:320px'>"
                   "<button class='go'>Save key</button></form></div><div style='height:14px'></div>")
        kopts = "".join(f"<option value='{k}'>{escape(v)}</option>" for k, v in KINDS.items())
        add = ("<div class='card'><h3>Add a source</h3><p class='mut'>Paste the web address of a file in the same layout as one of the types below. "
               "Past results: put {season} (like 2526) and {league} (like E0) in the address. openfootball: {season} (like 2026-27) and {code} (like en.1). "
               "The app only downloads when you press Refresh data.</p><form method='post' action='/sources/add'>"
               "<label class='f'>Name</label><input name='name' style='width:100%'><label class='f'>Type</label>"
               f"<select name='kind'>{kopts}</select><label class='f'>Web address</label><input name='url' style='width:100%'>"
               "<p><button class='go'>Add source</button></p></form></div>")
        known = [r[0] for r in c.execute("SELECT DISTINCT home FROM matches ORDER BY home")]
        unknown = sorted({t for r in c.execute("SELECT home, away FROM fixtures WHERE date >= ?", (day,)) for t in r} - set(known))
        dl = "".join(f"<option value=\"{escape(n)}\">" for n in known)
        aliases = c.execute("SELECT alias, canonical FROM aliases ORDER BY alias").fetchall()
        fix = ("<div class='card'><h3>Team name fixes</h3><p class='mut'>If two sources spell a team differently, tell the app which name to use.</p>"
               + ("<p class='mut'>Names with no past matches: " + ", ".join(escape(u) for u in unknown) + "</p>" if unknown else "")
               + "<form method='post' action='/alias' class='row'><div><label class='f'>Name as the source writes it</label><input name='alias'></div>"
               f"<div><label class='f'>Name the app uses</label><input name='canonical' list='teams'><datalist id='teams'>{dl}</datalist></div>"
               "<button class='go'>Save fix</button></form>"
               + "".join(f"<div class='pick'><span>{escape(a['alias'])}</span><span class='mut'>→ {escape(a['canonical'])}</span></div>" for a in aliases)
               + "</div>")
        return ("<h1><i>Settings</i></h1><p class='sub'>Where the data comes from. Nothing is downloaded until you press Refresh data.</p>"
                f"{keycard}{cards}{add}<div style='height:14px'></div>{fix}")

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
                set_setting(c, "oddsapi_key", one("oddsapi_key").strip())
                self._set_message("API key saved. Press Refresh data to load games and odds.")
            elif path == "/alias":
                add_alias(c, one("alias"), one("canonical"))
                self._set_message("Team name fix saved. Press Refresh data to apply it.")
        except ValueError as e:
            self._set_message(str(e), True)
        finally:
            c.close()
        return "/settings"

    def _plive(self, c, rows, day, q):
        return ("<h1>Live <i>matches</i></h1><div class='card'><h3>Coming later</h3><p class='mut'>Live predictions need a live data feed, "
                "which is a paid service. It is planned after the pre-match model is proven.</p></div>")

    def _presults(self, c, rows, day, q):
        return ("<h1><i>Results</i></h1><div class='card'><h3>Coming later</h3><p class='mut'>This page will show how past predictions did against the "
                "real scores. Predictions are saved from now on, so the record starts building as matches finish.</p></div>")


class Handler(BaseHTTPRequestHandler):
    app = None

    def log_message(self, *a):
        pass

    def _ok_host(self):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        if host in ("127.0.0.1", "localhost", "::1"):
            return True
        self._send(403, "text/plain", "forbidden")
        return False

    def _send(self, code, ctype, body, extra=None):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self._ok_host():
            return
        u = urlparse(self.path)
        if u.path == "/health":
            return self._send(200, "text/plain", "ok")
        html = self.app.page(u.path, parse_qs(u.query))
        if html is not None:
            return self._send(200, "text/html", html)
        self._send(404, "text/plain", "not found")

    def do_POST(self):
        if not self._ok_host():
            return
        n = int(self.headers.get("Content-Length") or 0)
        self._body = self.rfile.read(n).decode("utf-8", "replace") if n else ""
        path = urlparse(self.path).path
        if path.startswith("/sources/") or path in ("/alias", "/setting"):
            return self._send(303, "text/plain", "", {"Location": self.app.handle_post(path, parse_qs(self._body))})
        if path == "/refresh":
            self.app.handle_refresh()
            return self._send(303, "text/plain", "", {"Location": "/"})
        if path == "/quit":
            self._send(200, "text/plain", "bye")
            if self.app.on_quit:
                self.app.on_quit()
            return
        self._send(404, "text/plain", "not found")


def make_server(app, host="127.0.0.1", port=0):
    handler = type("BoundHandler", (Handler,), {"app": app})
    return ThreadingHTTPServer((host, port), handler)
