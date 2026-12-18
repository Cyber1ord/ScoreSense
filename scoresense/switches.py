"""Calculation switches: each one turns a correction step on or off. OFF means the step is skipped and the chance stays what the step before it gave.
Most are ON by default, which is how the app has always worked. Retrain and Per-kind nudge are OFF by default: their evidence came from a small, self-selected set of graded slips and they moved chances up 5-8 points."""
from html import escape

from scoresense.sources import get_setting, set_setting

SWITCHES = (
    ("retrain", "Retrain calibration", "OFF by default. Learns from your graded slips; moves a chance up to 8 points. Turn on only after the slips are graded against saved model chances."),
    ("nudge", "Per-kind nudge", "OFF by default. A simple fix per kind of pick (up to 5 points), from your own graded slips."),
    ("appweight", "Learned App weight in My model", "OFF: My model leans fully on the market price wherever a price exists."),
    ("ainews", "AI news", "Players-out shifts: football goals and basketball points. The news is still shown."),
    ("goalanchor", "Goals line anchoring", "Scales goal picks to the bookmaker's Over 2.5 line."),
    ("autotest", "Weekly Model test", "ON: once a week, in the background while the app is open, re-runs the Model test so Learned blend's league shares and the proven signals refresh by themselves. OFF: only when you press Run."),
    ("outside", "Outside market lines", "Pinnacle and the other price sources blended into the market line."),
)
KEYS = tuple(k for k, _, _ in SWITCHES)
DEFAULT_OFF = ("retrain", "nudge")
NOT_A_STEP = ("autotest",)          # a schedule, not a calculation step: turning it off changes no chance on screen, so it is never a warning


def on(conn, key):
    try:
        return get_setting(conn, "sw_" + key, "0" if key in DEFAULT_OFF else "1") != "0"
    except Exception:
        return True


def set_(conn, key, value):
    if key in KEYS:
        set_setting(conn, "sw_" + key, "1" if value else "0")


def off_list(conn):
    return [t for k, t, _ in SWITCHES if not on(conn, k)]


def banner(conn):
    off = [t for k, t, _ in SWITCHES if not on(conn, k) and k not in DEFAULT_OFF + NOT_A_STEP]   # the two default-off steps are not a warning
    if not off:
        return ""
    return ("<div class='msg err'><b>Calibration OFF:</b> " + escape(", ".join(off)) + ". The chances on screen skip those steps. "
            "<a href='/settings'>Change in Settings</a></div>")


def card(conn):
    rows = ""
    for k, title, note in SWITCHES:
        is_on = on(conn, k)
        rows += (f"<form method='post' action='/setting' style='margin:0'><input type='hidden' name='sw_key' value='{k}'>"
                 f"<input type='hidden' name='sw_val' value='{0 if is_on else 1}'>"
                 "<div style='display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 0;border-top:1px solid var(--line)'>"
                 f"<span><b>{escape(title)}</b><br><span class='mut' style='font-size:12px'>{escape(note)}</span></span>"
                 f"<button class='{'go' if is_on else ''}' style='min-width:64px'>{'ON' if is_on else 'OFF'}</button></div></form>")
    return ("<div class='card'><h3>Calculation switches</h3><p class='mut'>Each switch changes the chances the app shows and saves. OFF skips that step. "
            "Turning one changes the numbers on every page after a few seconds. Forecasts already saved keep the settings they were made with.</p>" + rows + "</div><div style='height:14px'></div>")
