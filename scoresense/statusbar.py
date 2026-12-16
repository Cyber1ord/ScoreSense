"""The status strip at the top of every page: one pill per data provider, coloured by how its last try went.
The app holds no live connection: it fetches when you refresh, so the colour is the result of the last try, not a ping."""
from datetime import datetime
from html import escape

from scoresense.sources import get_setting

SHORT = {"results_csv": "Results", "fixtures_csv": "Fixtures", "openfootball": "openfootball", "oddsapi": "Odds API", "propline": "PropLine", "vitibet": "ViTiBet",
         "cups": "Cup results", "espnleagues": "ESPN", "sofascore": "Sofascore", "ainews": "AI news", "apifootball": "API-Football", "fpl": "FPL news", "basketball": "Basketball"}
STALE_HOURS = 48
BAD_WORDS = ("failed", "refused", "403", "timed out", "blocked", "unknown source")


def _age(text, now):
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return (now - datetime.strptime(str(text)[:16 if fmt.endswith("%M") else 10], fmt)).total_seconds() / 3600.0
        except ValueError:
            continue
    return None


def _ago(h):
    if h is None:
        return ""
    if h < 1:
        return "now"
    if h < 48:
        return f"{int(h)}h"
    return f"{int(h // 24)}d"


def _has_key(conn, kind):
    g = lambda k: (get_setting(conn, k, "") or "").strip()
    if kind == "oddsapi":
        return bool(g("oddsapi_key"))
    if kind == "propline":
        return bool(g("propline_key"))
    if kind == "ainews":
        return bool(g("gemini_key") or ((g("tavily_key") or g("serper_key")) and (g("groq_key") or g("openrouter_key"))) or g("claude_key"))
    if kind == "apifootball":
        return bool(g("apifootball_key"))
    return True


def classify(conn, src, now=None):
    """-> (state, note): state is ok, warn, bad or off."""
    now = now or datetime.now()
    if not src["enabled"]:
        return "off", "off"
    if not _has_key(conn, src["kind"]):
        return "warn", "no key"
    status = (src["last_status"] or "")
    if not src["last_run"]:
        return "warn", "not run yet"
    h = _age(src["last_run"], now)
    low = status.lower()
    if low.startswith("failed") or any(w in low for w in BAD_WORDS):
        return "bad", "failed " + _ago(h)
    if "problem(s)" in low:
        return "warn", "partial " + _ago(h)
    if h is not None and h > STALE_HOURS:
        return "warn", "old " + _ago(h)
    return "ok", _ago(h) or "ok"


def pills(conn, now=None):
    out = []
    for s in conn.execute("SELECT id, name, kind, enabled, last_status, last_run FROM sources ORDER BY builtin DESC, id"):
        state, note = classify(conn, s, now)
        out.append({"id": s["id"], "name": SHORT.get(s["kind"]) or s["name"][:16], "state": state, "note": note, "detail": (s["last_status"] or "")[:120]})
    return out


COLORS = {"ok": "#4ade80", "warn": "#fb923c", "bad": "#f87171", "off": "#6b6b6b"}
JS = ("<script>(function(){var s=document.getElementById('ssbar');if(!s)return;if(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)return;"
      "var d=1,t=0,hold=0;function pause(){hold=Date.now()+6000;}['touchstart','mousedown','wheel','pointerdown'].forEach(function(e){s.addEventListener(e,pause,{passive:true});});"
      "setInterval(function(){if(Date.now()<hold||s.scrollWidth<=s.clientWidth)return;s.scrollLeft+=d;if(s.scrollLeft+s.clientWidth>=s.scrollWidth-1)d=-1;else if(s.scrollLeft<=0)d=1;},45);})();</script>")


def render(conn, now=None):
    try:
        items = pills(conn, now)
    except Exception:
        return ""
    if not items:
        return ""
    html = ""
    for p in items:
        html += (f"<a href='/settings' title='{escape(p['detail'])}' style='flex:none;text-decoration:none;color:inherit;background:var(--chip);border-radius:14px;padding:5px 11px;font-size:12px'>"
                 f"<span style='color:{COLORS[p['state']]}'>●</span> {escape(p['name'])} <span class='mut' style='font-size:11px'>{escape(p['note'])}</span></a>")
    bad = sum(1 for p in items if p["state"] == "bad")
    return (f"<div id='ssbar' aria-label='Data provider status' data-bad='{bad}' style='display:flex;gap:8px;overflow-x:auto;white-space:nowrap;padding:8px 12px;"
            "border-bottom:1px solid var(--line);scrollbar-width:none'>" + html + "</div>" + JS)
