import json

import pytest

from scoresense import slipread

REPLY = {"content": [{"type": "text", "text": "```\nBenfica v Famalicao | Win with 1UP | Home | 1.03\nnot a leg\nBournemouth v Wolves | Win with 1UP | Home | 1,23\n```"}]}


def fake_post(seen):
    def post(url, headers, body):
        seen.update(url=url, headers=headers, body=json.loads(body))
        return json.dumps(REPLY).encode()
    return post


def test_read_slip_sends_the_image_and_returns_only_lines_the_app_can_use():
    seen = {}
    lines, bad = slipread.read_slip("QUJD", "image/jpeg", "sk-test", post=fake_post(seen))
    assert lines == "Benfica v Famalicao | Win with 1UP | Home | 1.03\nBournemouth v Wolves | Win with 1UP | Home | 1,23"
    assert bad == ["not a leg"]
    assert seen["url"].startswith("https://api.anthropic.com/") and seen["headers"]["x-api-key"] == "sk-test"
    img = seen["body"]["messages"][0]["content"][0]
    assert img["type"] == "image" and img["source"]["data"] == "QUJD" and img["source"]["media_type"] == "image/jpeg"
    assert seen["body"]["model"] == "claude-sonnet-5-5"
    assert "Home v Away | Market | Pick | Odds" in seen["body"]["messages"][0]["content"][1]["text"]


def test_a_missing_key_or_bad_image_is_a_plain_error():
    with pytest.raises(ValueError, match="key"):
        slipread.read_slip("QUJD", "image/jpeg", "", post=fake_post({}))
    with pytest.raises(ValueError, match="image"):
        slipread.read_slip("QUJD", "text/html", "k", post=fake_post({}))
    with pytest.raises(ValueError, match="image"):
        slipread.read_slip("", "image/jpeg", "k", post=fake_post({}))


def test_a_failed_request_gives_a_readable_error_without_the_key():
    def boom(url, headers, body):
        raise OSError("no network sk-secret")
    with pytest.raises(ValueError) as e:
        slipread.read_slip("QUJD", "image/jpeg", "sk-secret", post=boom)
    assert "sk-secret" not in str(e.value)


def test_data_url_is_split_into_type_and_data():
    assert slipread.split_data_url("data:image/png;base64,QUJD") == ("image/png", "QUJD")
    with pytest.raises(ValueError):
        slipread.split_data_url("junk")


GEMINI_REPLY = {"candidates": [{"content": {"parts": [{"text": "Benfica v Famalicao | Win with 1UP | Home | 1.03\nnot a leg"}]}}]}


def test_gemini_reader_sends_the_image_with_the_key_header_and_returns_usable_lines():
    seen = {}

    def post(url, headers, body):
        seen.update(url=url, headers=headers, body=json.loads(body))
        return json.dumps(GEMINI_REPLY).encode()
    lines, bad = slipread.read_slip_gemini("QUJD", "image/png", "g-key", post=post)
    assert lines == "Benfica v Famalicao | Win with 1UP | Home | 1.03" and bad == ["not a leg"]
    assert seen["url"].startswith("https://generativelanguage.googleapis.com/") and ":generateContent" in seen["url"]
    assert seen["headers"]["x-goog-api-key"] == "g-key" and "g-key" not in seen["url"]
    img = seen["body"]["contents"][0]["parts"][1]["inline_data"]
    assert img == {"mime_type": "image/png", "data": "QUJD"}


def test_gemini_tries_the_next_model_name_only_when_a_name_is_not_found():
    tried = []

    def post(url, headers, body):
        tried.append(url)
        if len(tried) < 2:
            raise OSError("404 Not Found models/x")
        return json.dumps(GEMINI_REPLY).encode()
    lines, _ = slipread.read_slip_gemini("QUJD", "image/jpeg", "k", post=post)
    assert len(tried) == 2 and tried[0] != tried[1] and lines

    def denied(url, headers, body):
        tried.append(url)
        raise OSError("403 Forbidden key secret-k")
    before = len(tried)
    with pytest.raises(ValueError) as e:
        slipread.read_slip_gemini("QUJD", "image/jpeg", "secret-k", post=denied)
    assert len(tried) == before + 1 and "403" in str(e.value) and "secret-k" not in str(e.value)


def test_gemini_errors_are_plain_and_never_show_the_key():
    with pytest.raises(ValueError, match="Gemini key"):
        slipread.read_slip_gemini("QUJD", "image/jpeg", "", post=lambda *a: b"")
    with pytest.raises(ValueError, match="no text"):
        slipread.read_slip_gemini("QUJD", "image/jpeg", "k", post=lambda *a: b'{"candidates": []}')

    def boom(url, headers, body):
        raise OSError("bad request secret-123")
    with pytest.raises(ValueError) as e:
        slipread.read_slip_gemini("QUJD", "image/jpeg", "secret-123", post=boom)
    assert "secret-123" not in str(e.value)
