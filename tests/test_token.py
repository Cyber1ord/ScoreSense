import http.client
import threading

from scoresense.web import App, make_server
from scoresense.db import connect

TOKEN = "tok_abc123"


def req(port, method, path, headers=None, body=b""):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request(method, path, body=body, headers=headers or {})
    r = c.getresponse()
    return r.status, r.read().decode(), dict(r.getheaders())


def serve(tmp_path, token):
    app = App(str(tmp_path / "t.db"), show_quit=False)
    srv = make_server(app, token=token)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def test_without_a_token_requests_are_refused_even_health(tmp_path):
    srv, port = serve(tmp_path, TOKEN)
    try:
        for p in ("/", "/health", "/settings", "/report.csv"):
            assert req(port, "GET", p)[0] == 403
        assert req(port, "POST", "/setting", {"Content-Type": "application/x-www-form-urlencoded"}, b"oddsapi_key=zzzz")[0] == 403
    finally:
        srv.shutdown()


def test_first_visit_with_the_token_sets_a_strict_cookie_and_drops_it_from_the_address(tmp_path):
    srv, port = serve(tmp_path, TOKEN)
    try:
        st, _, h = req(port, "GET", f"/settings?k={TOKEN}")
        assert st == 302 and h["Location"] == "/settings"
        ck = h["Set-Cookie"]
        assert f"ss={TOKEN}" in ck and "HttpOnly" in ck and "SameSite=Strict" in ck
        assert req(port, "GET", "/health", {"Cookie": f"ss={TOKEN}"})[0] == 200
        assert req(port, "GET", "/health", {"Cookie": "ss=wrong"})[0] == 403
        assert req(port, "GET", "/health?k=wrong")[0] == 403
    finally:
        srv.shutdown()


def test_without_a_token_configured_nothing_changes(tmp_path):
    srv, port = serve(tmp_path, None)
    try:
        assert req(port, "GET", "/health")[0] == 200
    finally:
        srv.shutdown()


def test_android_config_is_locked_down():
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent / "android" / "app"
    m = (root / "src/main/AndroidManifest.xml").read_text()
    assert 'allowBackup="false"' in m and 'usesCleartextTraffic="false"' in m and "network_security_config" in m
    n = (root / "src/main/res/xml/network_security_config.xml").read_text()
    assert 'base-config cleartextTrafficPermitted="false"' in n and "127.0.0.1" in n
    k = (root / "src/main/java/com/scoresense/app/MainActivity.kt").read_text()
    assert "SecureRandom" in k and "?k=$token" in k and "MIXED_CONTENT_NEVER_ALLOW" in k
    assert "debuggable false" in (root / "build.gradle").read_text()
