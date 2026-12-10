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
