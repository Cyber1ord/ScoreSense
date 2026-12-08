"""Starts the ScoreSense screen server inside the Android app. Returns the port to show."""
import threading

from scoresense.web import App, make_server

_server = None


def start(db_dir):
    global _server
    if _server is None:
        app = App(db_dir + "/scoresense.db", show_quit=False)
        _server = make_server(app)
        threading.Thread(target=_server.serve_forever, daemon=True).start()
        app.start_compute()
    return _server.server_address[1]
