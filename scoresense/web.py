"""ScoreSense screen as plain HTML served from this computer only (no browser engine tricks, no Streamlit)."""
import threading
from datetime import date
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from scoresense.context import team_profile
from scoresense.db import connect, init_schema
from scoresense.fixtures import fixture_rows, sort_rows
from scoresense.loader import refresh

LEAGUES = {"E0": "England · Premier League", "SP1": "Spain · La Liga",
           "D1": "Germany · Bundesliga", "I1": "Italy · Serie A"}
DISCLAIMER = "Predictions are statistical estimates, never guarantees. Adults 18+. Please gamble responsibly."
COLS = [("1", "h"), ("X", "d"), ("2", "a"), ("1X", "dc_1x"), ("12", "dc_12"), ("X2", "dc_x2"),
        ("DNB 1", "dnb_h"), ("DNB 2", "dnb_a"), ("O2.5", "over25"), ("BTTS", "btts")]
SORTS = {"time": "Kick-off time", "top": "Top pick chance", "gap": "Top pick vs market", "h": "Home win",
         "d": "Draw", "a": "Away win", "over25": "Over 2.5 goals", "btts": "Both teams score"}

CSS = """
*{box-sizing:border-box}body{margin:0;background:#1c1c1c;color:#eee;font:14px -apple-system,Roboto,Arial,sans-serif}
main{padding:12px;max-width:1200px;margin:auto}h1{font-size:22px;margin:0}h1 b{color:#ffd400}
h2{font-size:17px;margin:18px 0 6px}.top{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.mut{color:#a0a0a0;font-size:12px}.pos{color:#ffd400;font-weight:700}.neg{color:#c8c8c8;font-weight:700}
button,select{background:#2c2c2c;color:#eee;border:1px solid #444;border-radius:6px;padding:8px 12px;font-size:14px}
button.go{background:#ffd400;color:#141414;border:0;font-weight:700}
.msg{background:#2c2c2c;border-left:4px solid #ffd400;padding:8px 12px;margin:10px 0}.err{border-color:#e5534b}
form.ctl{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:10px 0}
.wrap{overflow-x:auto}.mt{width:100%;border-collapse:collapse;font-size:13px;min-width:820px}
.mt th{color:#a0a0a0;font-weight:600;text-align:center;padding:4px 6px;border-bottom:1px solid #3a3a3a}
.mt td{text-align:center;padding:6px;border-bottom:1px solid #2a2a2a;vertical-align:middle}
.mt td:nth-child(2),.mt th:nth-child(2){text-align:left;position:sticky;left:0;background:#1c1c1c;min-width:130px}
.mt td.top{background:#ffd400;color:#141414;font-weight:700}
.chip{display:inline-block;width:22px;height:22px;border-radius:5px;text-align:center;line-height:22px;
font-weight:700;font-size:11px;margin-right:3px;color:#141414}.W{background:#ffd400}.D{background:#8c8c8c}.L{background:#e5534b}
.kp{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;margin:8px 0}
.kp div{background:#2c2c2c;border-radius:8px;padding:8px}.kp b{display:block;font-size:20px;color:#ffd400}
table.sp{border-collapse:collapse}.sp th,.sp td{padding:4px 10px;text-align:center;border-bottom:1px solid #2a2a2a}
""".strip()


def pct(x):
    return "–" if x is None else f"{x * 100:.0f}%"


def tag(pos, rest):
    bits = ([f"#{pos}"] if pos else []) + ([f"{rest}d rest"] if rest is not None else [])
    return escape(" · ".join(bits))


def gap_text(gap):
    if gap is None:
        return '<span class="mut">no odds</span>'
    return f'<span class="{"pos" if gap >= 0 else "neg"}">{gap:+.0f} pts vs market</span>'


def chips(form):
    return "".join(f'<span class="chip {escape(c)}">{escape(c)}</span>' for c in form) or '<span class="mut">no games</span>'


def match_row(r):
    mk = r["markets"]
    warn = " ⚠" if r["unseen"] else ""
    teams = (f"<b>{escape(r['home'])}</b>{warn} <span class='mut'>{tag(r['pos_h'], r['rest_h'])}</span><br>"
             f"<b>{escape(r['away'])}</b> <span class='mut'>{tag(r['pos_a'], r['rest_a'])}</span>")
    cells = f"<td class='mut'>{escape(r['date'][5:])}<br>{escape(r['time'] or '')}<br>{escape(r['league'])}</td><td>{teams}</td>"
    if mk is None:
        return f"<tr>{cells}<td colspan='{len(COLS) + 1}' class='mut'>No model data yet. Press Refresh data.</td></tr>"
    for _, key in COLS:
        cells += f"<td class='{'top' if key == r['top'] else ''}'>{pct(mk[key])}</td>"
    return f"<tr>{cells}<td>{gap_text(r['gap_top'])}</td></tr>"


def league_table(title, rows):
    head = "".join(f"<th>{label}</th>" for label, _ in COLS)
    out = (f"<h2>{escape(title)}</h2><div class='wrap'><table class='mt'><tr><th>When</th><th>Match</th>{head}"
           f"<th>Top pick vs market</th></tr>" + "".join(match_row(r) for r in rows) + "</table></div>")
    if any(r["unseen"] for r in rows):
        out += "<p class='mut'>⚠ No history for a team in that match: starting estimate only. Check the spelling or press Refresh data.</p>"
    return out


def profile_html(p):
    pos = f"#{p['pos']}" if p["pos"] else "–"
    pts = f"{p['pts']} / {p['played']}" if p["pos"] else "–"
    gd = f"{p['gd']:+d}" if p["gd"] is not None else "–"
    rest = p["rest_days"] if p["rest_days"] is not None else "–"
    kp = "".join(f"<div>{k}<b>{v}</b></div>" for k, v in
                 [("League position", pos), ("Points / played", pts), ("Goal difference", gd), ("Days since last game", rest)])
    split = "".join(f"<tr><td>{s.title()}</td><td>{p[s]['w']}</td><td>{p[s]['d']}</td><td>{p[s]['l']}</td>"
                    f"<td>{p[s]['gf']}</td><td>{p[s]['ga']}</td></tr>" for s in ("home", "away"))
    nxt = "".join(f"<div>{escape(g['date'])} {escape(g['time'] or '')} · {'vs' if g['home'] else 'at'} {escape(g['opponent'])}</div>"
                  for g in p["next"]) or "<p class='mut'>No upcoming games in the data we hold. Injuries, lineups and news arrive in the next step.</p>"
    return (f"<div class='kp'>{kp}</div><p>Last 5: {chips(p['form'])}</p><table class='sp'><tr><th></th><th>W</th><th>D</th>"
            f"<th>L</th><th>Goals for</th><th>Goals against</th></tr>{split}</table><p><b>Next games</b></p>{nxt}")


def shell(body, refresh_seconds=None, quit_button=True):
    meta = f'<meta http-equiv="refresh" content="{refresh_seconds}">' if refresh_seconds else ""
    return (f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"{meta}<title>ScoreSense</title><style>{CSS}</style></head><body><main>{body}"
            f"<hr style='border-color:#333'><p class='mut'>{escape(DISCLAIMER)}</p></main></body></html>")


class App:
    def __init__(self, db_path, refresh_fn=None, on_quit=None, today_fn=None, show_quit=True):
        self.db_path = db_path
        self.refresh_fn = refresh_fn or refresh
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

    def page(self, query):
        rows, day = self.state()
        if rows is not None and day != self.today_fn():
            self.start_compute()  # the date moved on: rebuild
        if rows is None:
            self.start_compute()
            return shell("<h1>Score<b>Sense</b></h1><div class='msg'>Calculating predictions… this page reloads by itself.</div>", 2)
        sort = query.get("sort", ["time"])[0]
        sort = sort if sort in SORTS else "time"
        grouped = query.get("group", ["1"])[0] != "0"
        opts = "".join(f"<option value='{k}'{' selected' if k == sort else ''}>{v}</option>" for k, v in SORTS.items())
        gopts = "".join(f"<option value='{v}'{' selected' if (v == '1') == grouped else ''}>{t}</option>"
                        for v, t in (("1", "Group by league"), ("0", "One list")))
        body = ["<div class='top'><h1>Score<b>Sense</b> <span class='mut'>working name</span></h1><div>"
                "<form method='post' action='/refresh' style='display:inline'><button class='go'>Refresh data ⟳</button></form> "
                + ("<form method='post' action='/quit' style='display:inline' onsubmit=\"fetch('/quit',{method:'POST'});"
                   "document.body.innerHTML='<p style=padding:20px>ScoreSense stopped. You can close this window.</p>';return false\">"
                   "<button>Quit</button></form>" if self.show_quit else "") + "</div></div>", self._take_messages()]
        if not rows:
            body.append("<div class='msg'>No upcoming fixtures yet. Press Refresh data (needs internet).</div>")
        body.append(f"<form class='ctl' method='get'><label>Sort (biggest first) <select name='sort' onchange='this.form.submit()'>{opts}</select></label>"
                    f"<select name='group' onchange='this.form.submit()'>{gopts}</select><noscript><button>Go</button></noscript></form>")
        if grouped:
            for code, name in LEAGUES.items():
                lr = sort_rows([r for r in rows if r["league"] == code], sort)
                if lr:
                    body.append(league_table(name, lr))
        elif rows:
            body.append(league_table("All leagues", sort_rows(rows, sort)))
        body.append("<p class='mut'>1 home win · X draw · 2 away win · 1X home or draw · 12 either wins · X2 draw or away · "
                    "DNB = draw no bet (stake back on a draw) · O2.5 over 2.5 goals · BTTS both teams score. "
                    "Yellow = the model's top pick of 1 / X / 2. The gap compares that pick with the bookmaker (margin removed); "
                    "the model never sees the odds.</p><hr style='border-color:#333'><h2>Team profile</h2>")
        c = self.conn()
        try:
            names = [r[0] for r in c.execute("SELECT DISTINCT home FROM matches ORDER BY home")]
            if not names:
                body.append("<div class='msg'>No teams yet. Press Refresh data.</div>")
            else:
                team = query.get("team", [""])[0]
                if team not in names:
                    team = rows[0]["home"] if rows and rows[0]["home"] in names else names[0]
                topts = "".join(f"<option value=\"{escape(n)}\"{' selected' if n == team else ''}>{escape(n)}</option>" for n in names)
                body.append(f"<form class='ctl' method='get'><input type='hidden' name='sort' value='{sort}'>"
                            f"<input type='hidden' name='group' value='{'1' if grouped else '0'}'>"
                            f"<select name='team' onchange='this.form.submit()'>{topts}</select><noscript><button>Go</button></noscript></form>")
                body.append(profile_html(team_profile(c, team, day)))
        finally:
            c.close()
        return shell("".join(body))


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
        if u.path == "/":
            return self._send(200, "text/html", self.app.page(parse_qs(u.query)))
        self._send(404, "text/plain", "not found")

    def do_POST(self):
        if not self._ok_host():
            return
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            self.rfile.read(n)
        path = urlparse(self.path).path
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
