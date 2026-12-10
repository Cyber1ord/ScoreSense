from datetime import date

from scoresense.slip import PERIODS, period_span


def test_period_spans_count_from_today():
    d0 = date(2026, 12, 10)
    assert period_span("1", "", d0) == (d0, d0)                                   # today only
    assert period_span("t", "", d0) == (date(2026, 12, 11), date(2026, 12, 11))   # tomorrow only
    assert period_span("2", "", d0) == (d0, date(2026, 12, 11))                   # today and tomorrow
    assert period_span("5", "", d0) == (d0, date(2026, 12, 14))                   # today and the coming 4 days
    assert period_span("7", "", d0)[1] == date(2026, 12, 16)                      # one week
    assert period_span("30", "", d0)[1] == date(2027, 1, 8)                       # a month


def test_old_names_custom_days_and_junk_are_handled():
    d0 = date(2026, 12, 10)
    assert period_span("today", "", d0) == (d0, d0) and period_span("week", "", d0)[1] == date(2026, 12, 16)
    assert period_span("all", "", d0)[1] > date(2027, 12, 1)
    assert period_span("7", "9", d0)[1] == date(2026, 12, 18)                     # custom number of days wins
    assert period_span("never", "abc", d0)[1] == date(2026, 12, 16)               # junk falls back to a week
    assert period_span("1", "0", d0) == (d0, d0) and period_span("1", "9999", d0)[1] <= date(2027, 12, 31)
    assert [k for k, _ in PERIODS][:3] == ["1", "t", "2"]
