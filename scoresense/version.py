"""The app's version, shown in Settings. The number is bumped by hand when something people notice changes; the build number is written by the build server."""
from pathlib import Path

VERSION = "0.5.1"


def build_number() -> str:
    """The build server's run number (the same number that goes into the APK), or '' when running from source."""
    try:
        return (Path(__file__).with_name("BUILD").read_text().strip() or "")[:8]
    except OSError:
        return ""


def label() -> str:
    b = build_number()
    return f"ScoreSense {VERSION}" + (f" · build {b}" if b else " · dev build")
