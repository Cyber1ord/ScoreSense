"""Share of football goals that come before half-time, learned from the loaded matches."""

DEFAULT_SHARE = 0.45     # about 45% of football goals come before half-time (replaced by the data once HT scores are loaded)


def half_share(conn) -> float:
    """Share of goals scored in the first half, from the played matches that carry half-time scores."""
    r = conn.execute("SELECT SUM(hthg + htag), SUM(hg + ag), COUNT(*) FROM matches WHERE hthg IS NOT NULL AND htag IS NOT NULL").fetchone()
    return r[0] / r[1] if r and r[2] and r[2] >= 200 and r[1] else DEFAULT_SHARE
