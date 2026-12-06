"""Honest test of the model: replay past seasons one week at a time.

For each week we teach the model ONLY what was known before that week, predict
that week's games, then compare with what really happened and with the
bookmaker's closing odds (margin removed).

Run:  python -m scoresense.backtest --league E0 --start 2023-08-01
"""
import argparse

import numpy as np
import pandas as pd

from scoresense.db import connect
from scoresense.model import DixonColes, markets

COLUMNS = ["date", "home", "away", "p_h", "p_d", "p_a", "m_h", "m_d", "m_a", "outcome"]


def remove_margin(odds_h: float, odds_d: float, odds_a: float) -> tuple:
    """Turn bookmaker odds into chances that add to 100% (the margin is shared out evenly)."""
    inverse = np.array([1 / odds_h, 1 / odds_d, 1 / odds_a])
    h, d, a = inverse / inverse.sum()
    return float(h), float(d), float(a)


def walk_forward(matches: pd.DataFrame, start: str, step_days: int = 7, min_train: int = 300) -> pd.DataFrame:
    """One row per match played on/after `start`. Needs columns date, home, away, hg, ag, odds_h/d/a."""
    matches = matches.sort_values("date").reset_index(drop=True)
    step = pd.Timedelta(days=step_days)
    day, last = pd.Timestamp(start), matches["date"].max()
    rows = []
    while day <= last:
        window = matches[(matches["date"] >= day) & (matches["date"] < day + step)]
        if len(window) and (matches["date"] < day).sum() >= min_train:
            model = DixonColes().fit(matches, as_of=day)  # sees only matches before `day`
            for r in window.itertuples():
                m = markets(model.score_grid(r.home, r.away))
                if pd.notna(r.odds_h) and pd.notna(r.odds_d) and pd.notna(r.odds_a):
                    mh, md, ma = remove_margin(r.odds_h, r.odds_d, r.odds_a)
                else:
                    mh = md = ma = np.nan
                outcome = "H" if r.hg > r.ag else "A" if r.hg < r.ag else "D"
                rows.append([r.date, r.home, r.away, m["h"], m["d"], m["a"], mh, md, ma, outcome])
        day += step
    return pd.DataFrame(rows, columns=COLUMNS)


def _scores(df: pd.DataFrame, prefix: str) -> dict:
    p = df[[f"{prefix}_h", f"{prefix}_d", f"{prefix}_a"]].to_numpy(dtype=float)
    hit = np.stack([df["outcome"] == "H", df["outcome"] == "D", df["outcome"] == "A"], axis=1).astype(float)
    chance_of_truth = np.clip((p * hit).sum(axis=1), 1e-12, 1)  # chance given to what happened
    return {
        "logloss": float(-np.log(chance_of_truth).mean()),   # lower is better
        "brier": float(((p - hit) ** 2).sum(axis=1).mean()),  # lower is better
        "accuracy": float((p.argmax(axis=1) == hit.argmax(axis=1)).mean()),
    }


def metrics(df: pd.DataFrame) -> dict:
    if df.empty:
        return {"n": 0, "message": "not enough matches"}
    out = {"n": len(df)}
    out.update({f"{k}_model": v for k, v in _scores(df, "p").items()})
    rows = df.dropna(subset=["m_h", "m_d", "m_a"])
    out["n_market"] = len(rows)
    if len(rows):
        out.update({f"{k}_market": v for k, v in _scores(rows, "m").items()})
        # same games as the market, so the comparison is fair
        out["logloss_model_on_market_rows"] = _scores(rows, "p")["logloss"]
    return out


def calibration_table(df: pd.DataFrame, bins: int = 10) -> pd.DataFrame:
    """When the model said ~70%, how often did it happen? 'said' and 'happened' should match."""
    pooled = pd.concat([
        pd.DataFrame({"p": df["p_h"], "hit": df["outcome"] == "H"}),
        pd.DataFrame({"p": df["p_d"], "hit": df["outcome"] == "D"}),
        pd.DataFrame({"p": df["p_a"], "hit": df["outcome"] == "A"}),
    ])
    pooled["bin"] = pd.cut(pooled["p"], np.linspace(0, 1, bins + 1), include_lowest=True).astype(str)
    table = pooled.groupby("bin", observed=True).agg(said=("p", "mean"), happened=("hit", "mean"), n=("p", "size"))
    return table.reset_index().sort_values("said").reset_index(drop=True)


def rest_signal(result: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    """Does the model still miss when one team is more rested? miss = home win (1/0) minus model's home chance.

    Rest is counted from league games only (cups are not in our data). A mean miss far from 0
    (compare with se) means rest may be worth adding to the model. Near 0 means the model already covers it.
    """
    both = pd.concat([matches[["date", "home"]].rename(columns={"home": "team"}),
                      matches[["date", "away"]].rename(columns={"away": "team"})]).sort_values(["team", "date"])
    both["rest"] = both.groupby("team")["date"].diff().dt.days
    rest = {(t, d): r for t, d, r in zip(both["team"], both["date"], both["rest"])}
    df = result.copy()
    df["gap"] = [rest.get((h, d), np.nan) - rest.get((a, d), np.nan) for h, a, d in zip(df["home"], df["away"], df["date"])]
    df = df.dropna(subset=["gap"])
    df["miss"] = (df["outcome"] == "H").astype(float) - df["p_h"]
    groups = {"home more tired": df["gap"] <= -2, "about even": df["gap"].abs() < 2, "home more rested": df["gap"] >= 2}
    rows = []
    for name, mask in groups.items():
        part = df[mask]["miss"]
        rows.append({"group": name, "n": len(part), "miss": part.mean() if len(part) else np.nan,
                     "se": part.std(ddof=1) / np.sqrt(len(part)) if len(part) > 1 else np.nan})
    return pd.DataFrame(rows)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Walk-forward backtest of the football model")
    parser.add_argument("--db", default="scoresense.db")
    parser.add_argument("--league", default="E0")
    parser.add_argument("--start", required=True, help="first day to predict, e.g. 2023-08-01")
    parser.add_argument("--min-train", type=int, default=300)
    args = parser.parse_args(argv)

    conn = connect(args.db)
    matches = pd.read_sql_query(
        "SELECT date, home, away, hg, ag, odds_h, odds_d, odds_a FROM matches WHERE league = ? ORDER BY date",
        conn, params=(args.league,), parse_dates=["date"])
    result = walk_forward(matches, args.start, min_train=args.min_train)
    for key, value in metrics(result).items():
        print(f"{key}: {value:.4f}" if isinstance(value, float) else f"{key}: {value}")
    if not result.empty:
        print(calibration_table(result).to_string(index=False))
        print("\nRest check (miss near 0 = model already handles rest):")
        print(rest_signal(result, matches).to_string(index=False))


if __name__ == "__main__":
    main()
