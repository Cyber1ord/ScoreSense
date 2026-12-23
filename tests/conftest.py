"""The app works on the clock of the phone it runs on, so the tests pick one: UTC, whatever machine they run on. Tests about clocks set their own.
The history that ships inside the app is left out, so that a test sees only its own games; tests about it ask for it with @pytest.mark.shipped."""
import os
import time

import pytest

os.environ["TZ"] = "UTC"
time.tzset()


def pytest_configure(config):
    config.addinivalue_line("markers", "shipped: this test uses the history that ships inside the app")


@pytest.fixture(autouse=True)
def without_shipped_history(request, monkeypatch):
    if "shipped" not in request.keywords:
        from scoresense import shipped
        monkeypatch.setattr(shipped, "raw", lambda name: b"")
