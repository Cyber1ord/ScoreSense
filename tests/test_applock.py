import re
from pathlib import Path

from scoresense import applock
from tests.test_web import served  # noqa: F401 (fixture)

ROOT = Path(__file__).resolve().parent.parent / "android" / "app"


def test_settings_page_has_the_lock_card_and_it_talks_to_the_phone_app(served):
    from tests.test_web import get
    app, port, _ = served
    body = get(port, "/settings")[1]
    assert "App lock" in body and "AndroidLock" in body and "lockbody" in body
    for call in ("L.setup()", "L.change()", "L.disable()", "L.setFingerprint(", "L.setTimeout("):
        assert call in body


def test_card_outside_the_phone_app_shows_the_plain_note():
    assert "phone app only" in applock.card()


def test_every_bridge_call_the_card_makes_exists_in_the_app_code():
    kt = (ROOT / "src/main/java/com/scoresense/app/MainActivity.kt").read_text()
    for name in re.findall(r"L\.(\w+)\(", applock.card()):
        assert f"fun {name}(" in kt, name
    assert 'addJavascriptInterface(LockBridge(), "AndroidLock")' in kt


def test_lock_wiring_in_the_android_project():
    kt = (ROOT / "src/main/java/com/scoresense/app/MainActivity.kt").read_text()
    lock = (ROOT / "src/main/java/com/scoresense/app/AppLock.kt").read_text()
    gradle = (ROOT / "build.gradle").read_text()
    assert "androidx.biometric:biometric" in gradle
    assert "class MainActivity : FragmentActivity()" in kt                     # the fingerprint prompt needs a FragmentActivity
    assert "lock.onCreate()" in kt and "FLAG_SECURE" in kt and "lock.showing()" in kt
    assert "PBKDF2WithHmacSHA256" in lock and "MessageDigest.isEqual" in lock     # salted hash, constant-time compare
    assert "putString(\"pin\"" not in lock                                         # the PIN itself is never stored
    assert "until" in lock and "fails" in lock                                     # waiting time after wrong tries


def test_the_kotlin_files_have_balanced_braces():
    for f in ("AppLock.kt", "MainActivity.kt"):
        src = (ROOT / "src/main/java/com/scoresense/app" / f).read_text()
        assert src.count("{") == src.count("}") and src.count("(") == src.count(")"), f
