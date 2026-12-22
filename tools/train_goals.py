"""Trains the goal model (scoresense/trained.py) and writes scoresense/goalweights.py. Runs on a computer, never on the phone. Needs scikit-learn.

    python tools/train_goals.py MAIN_DIR EXTRA_DIR

MAIN_DIR: football-data.co.uk season files (2223-E0.csv ...), with shots and corners. EXTRA_DIR: its "extra leagues" files (BRA.csv ...), scores only.
Every game is seen the way the app would have seen it: Dixon-Coles refitted every 14 days on earlier games, form from earlier games.
Weights are learned from games before CUT and the printed scores are for games after it."""
import glob
import os
import sys
from multiprocessing import Pool
from pprint import pformat

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from scoresense.fixtures import ridge_for  # noqa: E402
from scoresense.form import NAMES, SHOTS, Form  # noqa: E402
from scoresense.model import DixonColes  # noqa: E402

CUT = pd.Timestamp("2025-07-01")
ALPHA = 0.03            # ridge on the standardised weights
MAIN = {"Date": "date", "HomeTeam": "home", "AwayTeam": "away", "FTHG": "hg", "FTAG": "ag", "HST": "sot_h", "AST": "sot_a", "HC": "c_h", "AC": "c_a"}
EXTRA = {"Date": "date", "Home": "home", "Away": "away", "HG": "hg", "AG": "ag", "League": "league"}


def read(path, names):
    d = pd.read_csv(path, encoding="utf-8-sig", encoding_errors="replace", on_bad_lines="skip")
    d = d[[c for c in names if c in d]].rename(columns=names)
    d["date"] = pd.to_datetime(d["date"], dayfirst=True, format="mixed", errors="coerce")
    for c in d.columns.difference(["date", "home", "away", "league"]):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d.dropna(subset=["date", "home", "away", "hg", "ag"])


def leagues(main_dir, extra_dir):
    by = {}
    for p in sorted(glob.glob(os.path.join(main_dir, "*.csv"))):
        by.setdefault(os.path.basename(p)[5:-4], []).append(read(p, MAIN))
    out = [("main", pd.concat(v)) for v in by.values()]
    for p in sorted(glob.glob(os.path.join(extra_dir, "*.csv"))):
        out += [("extra", g) for _, g in read(p, EXTRA).groupby("league")]
    return out


def replay(job):
    kind, g = job
    g = g.sort_values("date", kind="stable").reset_index(drop=True)
    form, out = Form(g), []
    for t in pd.date_range(max(g["date"].min(), pd.Timestamp("2014-01-01" if kind == "extra" else "2022-12-01")), g["date"].max(), freq="14D"):
        test = g[(g["date"] >= t) & (g["date"] < t + pd.Timedelta(days=14))]
        past = g[(g["date"] < t) & (g["date"] >= t - pd.Timedelta(days=1500))]
        if test.empty or len(past) < 60:
            continue
        m = DixonColes().fit(past, as_of=t, ridge=ridge_for(len(past)))
        for r in test.itertuples():
            for row, goals in zip(form.rows(r.date, r.home, r.away, *m.means(r.home, r.away)), (r.hg, r.ag)):
                out.append((kind, r.date, goals, row))
    return out


def learn(x, y):
    from sklearn.linear_model import PoissonRegressor
    x = np.array(x, dtype=float)
    mean = np.nan_to_num(np.nanmean(x, axis=0))
    x = np.where(np.isnan(x), mean, x) - mean
    sd = np.where(x.std(0) < 1e-9, 1.0, x.std(0))
    r = PoissonRegressor(alpha=ALPHA, max_iter=800).fit(x / sd, y)
    return {"base": round(float(r.intercept_), 5), "mean": [round(float(v), 4) for v in mean], "weight": [round(float(v), 5) for v in r.coef_ / sd]}


def loss(expected, goals):
    return float(np.mean(expected - goals * np.log(expected)))


def main():
    with Pool() as p:
        rows = sum(p.map(replay, leagues(*sys.argv[1:3]), chunksize=1), [])
    kind, date, goals = np.array([r[0] for r in rows]), pd.DatetimeIndex([r[1] for r in rows]), np.array([r[2] for r in rows], dtype=float)
    x = np.array([r[3] for r in rows], dtype=float)
    bare = x.copy()
    bare[:, list(SHOTS)] = 0.0
    old = date < CUT
    w = {"shots": learn(x[old & (kind == "main")], goals[old & (kind == "main")]), "goals": learn(bare[old], goals[old])}
    head = f'"""Written by tools/train_goals.py. Do not edit by hand. Learned from {int((old & (kind == "main")).sum()) // 2:,} main-league games and {int(old.sum()) // 2:,} games in all, before {CUT.date()}."""\n'
    with open(os.path.join(ROOT, "scoresense", "goalweights.py"), "w") as f:
        f.write(head + f"# order of the numbers: {' '.join(NAMES)}\nWEIGHTS = {pformat(w, width=170, compact=True, sort_dicts=False)}\n")
    import importlib
    from scoresense import trained
    importlib.reload(sys.modules["scoresense.goalweights"])
    importlib.reload(trained)
    for k in ("main", "extra"):
        s = ~old & (kind == k)
        new = np.array([trained.expected(r) for r in x[s]])
        print(f"{k}: {int(s.sum()) // 2:,} unseen games, goal loss {loss(np.exp(x[s, 0]), goals[s]):.4f} -> {loss(new, goals[s]):.4f}")


if __name__ == "__main__":
    main()
