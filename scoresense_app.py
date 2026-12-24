"""ProofPick desktop app: a native window (pywebview) showing the local screen server.

  python scoresense_app.py              open the window
  python scoresense_app.py --selftest   start the server, fetch the page, print OK, exit (used by build checks)
"""
import os
import sys
import threading
import urllib.request
from pathlib import Path

from scoresense.web import App, make_server

DATA = Path(os.environ.get("SCORESENSE_HOME") or Path.home() / "Library" / "Application Support" / "ProofPick")


def start_server(db_path, on_quit=None):
    app = App(str(db_path), on_quit=on_quit)
    server = make_server(app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    app.start_compute()
    return app, server, f"http://127.0.0.1:{server.server_address[1]}/"


def selftest() -> int:
    import tempfile
    app, server, url = start_server(Path(tempfile.mkdtemp()) / "t.db")
    page = ""
    for _ in range(100):
        page = urllib.request.urlopen(url, timeout=10).read().decode()
        if "Calculating" not in page:
            break
        import time
        time.sleep(0.2)
    import webview  # the window library must load in the packaged app too
    ok = "ProofPick" in page and "press refresh data" in page.lower()
    print("SELFTEST", "OK" if ok else "FAIL")
    return 0 if ok else 1


def alert(message):
    import subprocess
    msg = message.replace('"', "'")[:400]
    subprocess.run(["osascript", "-e", f'display dialog "{msg}" with title "ProofPick" buttons {{"OK"}} icon stop'], check=False)


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        return run_window()
    except BaseException:
        import traceback
        text = traceback.format_exc()
        (DATA / "log.txt").write_text(text)
        alert("ProofPick could not start.\n\n" + text.strip().splitlines()[-1] + f"\n\nDetails: {DATA}/log.txt")
        return 1


def run_window() -> int:
    import webview
    holder = {}
    app, server, url = start_server(DATA / "scoresense.db", on_quit=lambda: holder["w"].destroy())
    holder["w"] = webview.create_window("ProofPick", url, width=1300, height=900, background_color="#1c1c1c")
    webview.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
