"""Download and read football data from football-data.co.uk.

The network is only touched inside refresh(), which the Refresh button calls.
"""
import csv
from dataclasses import dataclass, field
from datetime import date, datetime

import requests

RESULTS_URL = "https://www.football-data.co.uk/mmz4281/{season}/{league}.csv"
FIXTURES_URL = "https://www.football-data.co.uk/fixtures.csv"

# Closing odds columns, best source first: Pinnacle, then average, then Bet365.
RESULT_ODDS = [
    ("PSC", ("PSCH", "PSCD", "PSCA")),
    ("AvgC", ("AvgCH", "AvgCD", "AvgCA")),
    ("B365", ("B365H", "B365D", "B365A")),
]
FIXTURE_ODDS = [
    ("PS", ("PSH", "PSD", "PSA")),
    ("Avg", ("AvgH", "AvgD", "AvgA")),
    ("B365", ("B365H", "B365D", "B365A")),
]


@dataclass
class RefreshReport:
    rows_added: int = 0
    unknown_names: list = field(default_factory=list)  # team names we could not match
    errors: list = field(default_factory=list)  # one line per failed download


def _to_iso(text: str):
    """'05/12/2026' or '05/12/26' -> '2026-12-05'. None if it is not a date."""
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(text.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _number(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if value > 1.0 else None  # decimal odds are always above 1


def _pick_odds(row: dict, sources):
    """Return (home, draw, away, source_name) from the first source with all 3 odds."""
    for name, (h, d, a) in sources:
        values = [_number(row.get(h)), _number(row.get(d)), _number(row.get(a))]
        if all(v is not None for v in values):
            return values[0], values[1], values[2], name
    return None, None, None, None


def _rows(text: str):
    # utf-8 files from this site sometimes start with an invisible BOM character
    return csv.DictReader(text.lstrip("﻿").splitlines())


def parse_results_csv(text: str, league: str, season: str) -> list:
    """Played matches only. A match with no score (postponed) is skipped."""
    out = []
    for row in _rows(text):
        day = _to_iso(row.get("Date") or "")
        home, away = (row.get("HomeTeam") or "").strip(), (row.get("AwayTeam") or "").strip()
        try:
            hg, ag = int(row.get("FTHG")), int(row.get("FTAG"))
        except (TypeError, ValueError):
            continue
        if not (day and home and away):
            continue
        odds_h, odds_d, odds_a, src = _pick_odds(row, RESULT_ODDS)
        out.append(dict(date=day, league=league, season=season, home=home, away=away,
                        hg=hg, ag=ag, odds_h=odds_h, odds_d=odds_d, odds_a=odds_a, odds_src=src))
    return out


def parse_fixtures_csv(text: str) -> list:
    out = []
    for row in _rows(text):
        day = _to_iso(row.get("Date") or "")
        home, away = (row.get("HomeTeam") or "").strip(), (row.get("AwayTeam") or "").strip()
        if not (day and home and away):
            continue
        odds_h, odds_d, odds_a, _ = _pick_odds(row, FIXTURE_ODDS)
        out.append(dict(date=day, time=row.get("Time") or "", league=row.get("Div") or "",
                        home=home, away=away, odds_h=odds_h, odds_d=odds_d, odds_a=odds_a))
    return out


def canonical(conn, name: str) -> str:
    """Our standard spelling of a team name (from the aliases table)."""
    row = conn.execute("SELECT canonical FROM aliases WHERE alias = ?", (name,)).fetchone()
    return row["canonical"] if row else name


def default_seasons(today: date) -> tuple:
    """Last five season codes, oldest first. A season starts in July/August."""
    start = today.year if today.month >= 7 else today.year - 1
    return tuple(f"{s % 100:02d}{(s + 1) % 100:02d}" for s in range(start - 4, start + 1))


def _http_get(url: str) -> str:
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return response.content.decode("utf-8-sig", errors="replace")


def refresh(conn, leagues=("E0", "SP1", "D1", "I1"), seasons=None, fetch=None) -> RefreshReport:
    """Download results and fixtures, save them, and report what happened."""
    fetch = fetch or _http_get
    seasons = seasons or default_seasons(date.today())
    report = RefreshReport()

    def save(table: str, rows: list) -> None:
        for r in rows:
            r["home"], r["away"] = canonical(conn, r["home"]), canonical(conn, r["away"])
            cols = ", ".join(r)
            marks = ", ".join("?" for _ in r)
            cur = conn.execute(f"INSERT OR IGNORE INTO {table} ({cols}) VALUES ({marks})", list(r.values()))
            report.rows_added += cur.rowcount

    for league in leagues:
        for season in seasons:
            url = RESULTS_URL.format(season=season, league=league)
            try:
                save("matches", parse_results_csv(fetch(url), league, season))
            except Exception as err:  # one bad download must not stop the rest
                report.errors.append(f"{url}: {err}")

    fixtures = []
    try:
        fixtures = [f for f in parse_fixtures_csv(fetch(FIXTURES_URL)) if f["league"] in leagues]
        save("fixtures", fixtures)
        for f in fixtures:  # odds move between refreshes: keep the newest
            conn.execute("UPDATE fixtures SET odds_h=?, odds_d=?, odds_a=? WHERE date=? AND home=? AND away=?",
                         (f["odds_h"], f["odds_d"], f["odds_a"], f["date"], f["home"], f["away"]))
    except Exception as err:
        report.errors.append(f"{FIXTURES_URL}: {err}")
    conn.commit()

    known = {r[0] for r in conn.execute("SELECT home FROM matches UNION SELECT away FROM matches")}
    names = {f["home"] for f in fixtures} | {f["away"] for f in fixtures}
    report.unknown_names = sorted(names - known)  # shown to the user to match by hand
    return report
