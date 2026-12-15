"""Reads a screenshot of a betting slip into the app's one-line-per-pick format, using Claude with the user's own API key.
The picture is sent only when he presses the button; nothing is read in the background. He confirms every line before it is saved."""
import json
import urllib.request

from scoresense import mypicks

URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-sonnet-5-5"
PROMPT = ("This is a screenshot of a SportyBet betting slip. Write one line per pick (leg), exactly in this format and nothing else:\n"
          "Home v Away | Market | Pick | Odds\n"
          "Use the market names as SportyBet shows them, for example: Win/Draw/Win, Win with 1UP, Win with 2UP, Double chance, Double chance 1UP, "
          "Home lead by 1, Away lead by 1, Team over 0.5, Team over 1.5, Over 1.5, Over 1.5 early goals, Match over 0.5, Over 3.5, Both halves under 1.5, "
          "Home win either half. A basketball leg is \"Basketball winner\" (Pick Home or Away) or \"Basketball over 154.5\" / \"Basketball under 154.5\" (Pick Over 154.5). For the Pick use Home, Away, Draw, Home or Away, Yes or No; for a team line write the team name then O0.5 or Over 1.5. "
          "Odds is the decimal price of that pick. If a value cannot be read, skip that pick. Do not add commentary.")
TYPES = ("image/jpeg", "image/png", "image/webp", "image/gif")


def split_data_url(url):
    head, sep, data = (url or "").partition(",")
    if not sep or not head.startswith("data:") or ";base64" not in head:
        raise ValueError("That is not an image I can read.")
    return head[5:].split(";")[0], data


def _default_post(url, headers, body):
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def read_slip(data_b64, media_type, key, post=None):
    """Returns (text of readable lines, lines that were not in the right format). Raises ValueError with a plain message."""
    if not (key or "").strip():
        raise ValueError("Add your Claude API key in Settings first.")
    if media_type not in TYPES or not data_b64:
        raise ValueError("That is not a picture I can read (use a JPEG, PNG or WebP image).")
    body = json.dumps({"model": MODEL, "max_tokens": 1500, "messages": [{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data_b64}},
        {"type": "text", "text": PROMPT}]}]}).encode()
    headers = {"x-api-key": key.strip(), "anthropic-version": "2023-06-01", "content-type": "application/json"}
    try:
        reply = json.loads((post or _default_post)(URL, headers, body))
    except Exception as e:
        msg = str(e).replace(key.strip(), "***")
        raise ValueError(f"Could not read the screenshot ({msg[:120]}). Check your key and your internet.") from None
    return _finish("".join(b.get("text", "") for b in reply.get("content", []) if b.get("type") == "text"))


def _finish(text):
    text = "\n".join(l for l in text.splitlines() if not l.strip().startswith("```"))
    legs, bad = mypicks.parse_lines(text)
    good = [l for l in text.splitlines() if l.strip() and l.strip() not in bad]
    return "\n".join(good), bad


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_MODELS = ("gemini-3.8-flash", "gemini-flash-latest", "gemini-2.5-flash")   # the next one is tried only when Google says a name does not exist


def read_slip_gemini(data_b64, media_type, key, post=None, models=GEMINI_MODELS):
    """Same job as read_slip, with Google's Gemini (free tier) and the user's own Gemini key."""
    if not (key or "").strip():
        raise ValueError("Add your Gemini key in Settings first.")
    if media_type not in TYPES or not data_b64:
        raise ValueError("That is not a picture I can read (use a JPEG, PNG or WebP image).")
    body = json.dumps({"contents": [{"parts": [{"text": PROMPT}, {"inline_data": {"mime_type": media_type, "data": data_b64}}]}]}).encode()
    headers = {"x-goog-api-key": key.strip(), "content-type": "application/json"}
    last = None
    for model in models:
        try:
            reply = json.loads((post or _default_post)(GEMINI_URL.format(model=model), headers, body))
        except Exception as e:
            last = str(e).replace(key.strip(), "***")
            if "404" in last or "NOT_FOUND" in last:
                continue
            break
        parts = [p.get("text", "") for c in (reply.get("candidates") or [])[:1] for p in (c.get("content") or {}).get("parts", [])]
        if not parts:
            raise ValueError("Gemini returned no text for that picture. Try another picture.")
        return _finish("".join(parts))
    raise ValueError(f"Could not read the screenshot ({(last or 'no answer')[:120]}). Check your Gemini key and your internet.")
