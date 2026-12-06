"""ScoreSense desktop app: a native window, no browser, no Terminal.

The screens run in a small local server (a child process of this program). The window just shows it.
Running with  --serve PORT  starts only that server (the window process uses this on itself).
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))  # folder holding app.py when packaged
DATA = Path(os.environ.get("SCORESENSE_HOME") or Path.home() / "Library" / "Application Support" / "ScoreSense")


def serve(port: int) -> None:
    from streamlit import config
    from streamlit.web import bootstrap
    os.chdir(HERE)
    script = str(HERE / "app.py")
    options = {"global.developmentMode": False, "server.headless": True, "server.address": "127.0.0.1",
               "server.port": port, "browser.gatherUsageStats": False, "server.fileWatcherType": "none"}
    config._main_script_path = script  # tells Streamlit where .streamlit/config.toml is
    bootstrap.load_config_options(flag_options=options)
    bootstrap.run(script, False, [], options)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_ready(port: int, child, timeout: float = 90) -> None:
    """Wait until OUR server says it is healthy. Any other answer (or a dead server) is a failure."""
    end = time.time() + timeout
    while time.time() < end:
        if child.poll() is not None:
            raise RuntimeError("The ScoreSense server stopped while starting.")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=2) as r:
                if r.status == 200 and r.read().strip() == b"ok":
                    return
        except OSError:
            pass
        time.sleep(0.4)
    raise RuntimeError("The ScoreSense server did not start in time.")


def show_window(url: str, child) -> None:
    """A native window with its own modern browser engine (Chromium via Qt), so it works on any macOS version."""
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtGui import QColor
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    view = QWebEngineView()
    view.setWindowTitle("ScoreSense")
    view.resize(1320, 900)
    view.page().setBackgroundColor(QColor("#1c1c1c"))
    view.load(QUrl(url))
    view.show()
    watch = QTimer()  # the Quit button stops the server; then the window should close too
    watch.timeout.connect(lambda: app.quit() if child.poll() is not None else None)
    watch.start(500)
    report = os.environ.get("SCORESENSE_SELFTEST")  # build checks only: write the text the window shows, then quit
    if report:
        read = lambda: view.page().runJavaScript(
            "document.body.innerText", lambda text: (Path(report).write_text(text or "NO TEXT"), app.quit()))
        QTimer.singleShot(12000, read)
    app.exec()


def alert(message: str) -> None:
    try:
        subprocess.run(["osascript", "-e", f'display dialog "{message}" with title "ScoreSense" '
                        'buttons {"OK"} default button 1 with icon stop'], check=False)
    except OSError:
        print(message, file=sys.stderr)


def main() -> int:
    if "--serve" in sys.argv:
        serve(int(sys.argv[sys.argv.index("--serve") + 1]))
        return 0
    DATA.mkdir(parents=True, exist_ok=True)
    log = open(DATA / "log.txt", "a")
    port = free_port()
    own = [] if getattr(sys, "frozen", False) else [str(Path(__file__).resolve())]
    child = subprocess.Popen([sys.executable, *own, "--serve", str(port)], stdout=log, stderr=log,
                             env=dict(os.environ, SCORESENSE_DB=str(DATA / "scoresense.db")))
    try:
        wait_ready(port, child)
        show_window(f"http://127.0.0.1:{port}", child)
        return 0
    except Exception as error:
        alert(f"ScoreSense could not start. {error} Details: {DATA / 'log.txt'}")
        return 1
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()


if __name__ == "__main__":
    sys.exit(main())
