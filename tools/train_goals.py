"""Trains the goal model (scoresense/trained.py) and writes scoresense/goalweights.py. Runs on a computer, never on the phone. Needs scikit-learn.

    python tools/train_goals.py MAIN_DIR EXTRA_DIR

MAIN_DIR: football-data.co.uk season files (2223-E0.csv ...), with shots, corners and closing prices. EXTRA_DIR: its "extra leagues" files (BRA.csv ...), used for their scores only.
Every game is seen the way the app would have seen it: Dixon-Coles refitted every 14 days on earlier games, form and past prices from earlier games.
Weights are learned from games before CUT and the printed scores are for games after it, worked out with the app's own code."""
import glob
import math
import os
import sys
from multiprocessing import Pool
from pprint import pformat

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from scoresense.backtest import shin_many  # noqa: E402
from scoresense.fixtures import ridge_for  # noqa: E402
from scoresense.form import NAMES, PRICES, SHOTS, Form  # noqa: E402
from scoresense.model import DixonColes  # noqa: E402

CUT = pd.Timestamp("2025-07-01")
ALPHA = 0.01            # ridge on the standardised weights: chosen on 2024/25, like everything else here
MAIN = {"Date": "date", "HomeTeam": "home", "AwayTeam": "away", "FTHG": "hg", "FTAG": "ag", "HST": "sot_h", "AST": "sot_a", "HC": "c_h", "AC": "c_a",
        "AvgCH": "odds_h", "AvgCD": "odds_d", "AvgCA": "odds_a", "AvgH": "pre_h", "AvgD": "pre_d", "AvgA": "pre_a"}
EXTRA = {"Date": "date", "Home": "home", "Away": "away", "HG": "hg", "AG": "ag", "League": "league"}
SETS = {"prices": (), "shots": PRICES, "goals": PRICES + SHOTS}      # which numbers each set of weights does without


def read(path, names):
    d = pd.read_csv(path, encoding="utf-8-sig", encoding_errors="replace", on_bad_lines="skip")
    d = d[[c for c in names if c in d]].rename(columns=names)
    d["date"] = pd.to_datetime(d["date"], dayfirst=True, format="mixed", errors="coerce")
    for c in d.columns.difference(["date", "home", "away", "league"]):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    if "pre_h" in d:                                                 # no closing price: the one from a day or two before
        gap = d[["odds_h", "odds_d", "odds_a"]].isna().any(axis=1)
        d.loc[gap, ["odds_h", "odds_d", "odds_a"]] = d.loc[gap, ["pre_h", "pre_d", "pre_a"]].to_numpy()
    return d.dropna(subset=["date", "home", "away", "hg", "ag"])


def leagues(main_dir, extra_dir):
    by = {}
    for p in sorted(glob.glob(os.path.join(main_dir, "*.csv"))):
        by.setdefault(os.path.basename(p)[5:-4], []).append(read(p, MAIN))
    out = [("main", pd.concat(v)) for v in by.values()]
    for p in sorted(glob.glob(os.path.join(extra_dir, "*.csv"))):
        d = read(p, EXTRA)
        out += [("extra", g) for _, g in d.groupby(d["league"].astype(str).str.contains("Challenge"))]      # two divisions in one file; a new sponsor's name is still the same league
    return out


def replay(job):
    kind, g = job
    g = g.sort_values("date", kind="stable").reset_index(drop=True)
    form, out = Form(g), []
    pre = g[["pre_h", "pre_d", "pre_a"]].to_numpy() if "pre_h" in g else np.full((len(g), 3), np.nan)
    for t in pd.date_range(max(g["date"].min(), pd.Timestamp("2014-01-01" if kind == "extra" else "2022-12-01")), g["date"].max(), freq="14D"):
        test = g[(g["date"] >= t) & (g["date"] < t + pd.Timedelta(days=14))]
        past = g[(g["date"] < t) & (g["date"] >= t - pd.Timedelta(days=1500))]
        if test.empty or len(past) < 60:
            continue
        m = DixonColes().fit(past, as_of=t, ridge=ridge_for(len(past)))
        for r in test.itertuples():
            h, a = form.rows(r.date, r.home, r.away, *m.means(r.home, r.away))
            out.append((kind, r.date, int(r.hg), int(r.ag), float(m.rho), h, a, tuple(pre[r.Index])))
    return out


def without(x, columns):
    x = x.copy()
    x[:, list(columns)] = 0.0
    return x


def learn(x, y):
    from sklearn.linear_model import PoissonRegressor
    mean = np.nan_to_num(np.nanmean(x, axis=0))
    x = np.where(np.isnan(x), mean, x) - mean
    sd = np.where(x.std(0) < 1e-9, 1.0, x.std(0))
    r = PoissonRegressor(alpha=ALPHA, max_iter=2000).fit(x / sd, y)
    return {"base": round(float(r.intercept_), 5), "mean": [round(float(v), 4) for v in mean], "weight": [round(float(v), 5) for v in r.coef_ / sd]}


def results(lh, la, rho):
    """(home, draw, away) chances of Dixon-Coles grids, many games at once: the same numbers as DixonColes.score_grid."""
    k = np.arange(9)
    fact = np.array([math.lgamma(i + 1) for i in k])
    a, b = (np.exp(k * np.log(m)[:, None] - m[:, None] - fact) for m in (lh, la))
    g = a[:, :, None] * b[:, None, :]
    for i, j, f in ((0, 0, 1 - lh * la * rho), (0, 1, 1 + lh * rho), (1, 0, 1 + la * rho), (1, 1, 1 - rho)):
        g[:, i, j] *= f
    g /= g.sum((1, 2), keepdims=True)
    h, d = np.tril(g, -1).sum((1, 2)), np.trace(g, axis1=1, axis2=2)
    return np.stack([h, d, 1 - h - d], 1)


def against_draw(p):
    return np.stack([np.log(p[:, 0] / p[:, 1]), np.log(p[:, 2] / p[:, 1])], 1)


def learn_results(p, y):
    """How the grid's result chances must be stretched to match what happened (trained.calibrated)."""
    from sklearn.linear_model import LogisticRegression
    r = LogisticRegression(C=100, max_iter=3000).fit(against_draw(p), y)
    return tuple(tuple(round(float(v), 4) for v in (r.intercept_[k] - r.intercept_[1], *(r.coef_[k] - r.coef_[1]))) for k in (0, 2))


def expected(w, x):
    x = np.where(np.isnan(x), np.array(w["mean"]), x)
    return np.exp(w["base"] + (x - np.array(w["mean"])) @ np.array(w["weight"]))


def log_loss(p, y):
    return -np.log(np.clip(p[np.arange(len(y)), y], 1e-9, 1))


def main():
    from sklearn.linear_model import LogisticRegression
    with Pool() as p:
        rows = sum(p.map(replay, leagues(*sys.argv[1:3]), chunksize=1), [])
    kind, date = np.array([r[0] for r in rows]), pd.DatetimeIndex([r[1] for r in rows])
    hg, ag, rho = (np.array([r[i] for r in rows], dtype=float) for i in (2, 3, 4))
    xh, xa = (np.array([r[i] for r in rows], dtype=float) for i in (5, 6))
    y = np.where(hg > ag, 0, np.where(hg == ag, 1, 2))
    old, is_main = date < CUT, kind == "main"
    weights, both = {}, []
    for name, gone in SETS.items():
        s = old & (np.ones(len(old), bool) if name == "goals" else is_main) & (name != "prices" or ~np.isnan(xh[:, list(PRICES)]).any(1))      # past prices: only leagues that have them
        w = learn(np.vstack([without(xh, gone)[s], without(xa, gone)[s]]), np.concatenate([hg[s], ag[s]]))
        lh, la = expected(w, without(xh, gone)[s]), expected(w, without(xa, gone)[s])
        w["result"] = learn_results(results(lh, la, rho[s]), y[s])
        weights[name] = w
        both.append(((1 - np.exp(-lh)) * (1 - np.exp(-la)), (hg[s] > 0) & (ag[s] > 0)))
    p, t = np.concatenate([b[0] for b in both]), np.concatenate([b[1] for b in both])
    r = LogisticRegression(C=1e6).fit(np.log(p / (1 - p))[:, None], t)
    head = (f'"""Written by tools/train_goals.py. Do not edit by hand. Learned from {int((old & is_main).sum()):,} main-league games and {int(old.sum()):,} games in all, before {CUT.date()}."""\n')
    with open(os.path.join(ROOT, "scoresense", "goalweights.py"), "w") as f:
        f.write(head + f"# order of the numbers: {' '.join(NAMES)}\nWEIGHTS = {pformat(weights, width=170, compact=True, sort_dicts=False)}\n"
                f"# both teams to score: log-odds become a + b * log-odds\nBOTH_SCORE = ({r.intercept_[0]:.3f}, {r.coef_[0, 0]:.3f})\n")
    import importlib
    from scoresense import trained
    importlib.reload(sys.modules["scoresense.goalweights"])
    importlib.reload(trained)

    def app(i):                                                      # the app's own code, game by game
        w = trained.weights(xh[i])
        q = results(np.array([trained.expected(xh[i])]), np.array([trained.expected(xa[i])]), rho[[i]])[0]
        (c, bx, by), (e, dx, dy) = w["result"]
        u, v = np.log(q[0] / q[1]), np.log(q[2] / q[1])
        z = np.exp([c + bx * u + by * v, 0.0, e + dx * u + dy * v])
        return z / z.sum()
    for k in ("main", "extra"):
        i = np.where(~old & (kind == k))[0]
        plain, new = results(np.exp(xh[i, 0]), np.exp(xa[i, 0]), rho[i]), np.array([app(j) for j in i])
        gap = log_loss(new, y[i]) - log_loss(plain, y[i])
        line = (f"{k}: {len(i):,} unseen games, win/draw/win log-loss {log_loss(plain, y[i]).mean():.4f} -> {log_loss(new, y[i]).mean():.4f} ({gap.mean():+.4f} ±{1.96 * gap.std() / len(i) ** 0.5:.4f}), "
                f"draws said {new[:, 1].mean():.1%} came {(y[i] == 1).mean():.1%}")
        odds = np.array([rows[j][7] for j in i], dtype=float)
        ok = (np.nan_to_num(odds) > 1).all(1)
        if ok.sum() > 100:
            line += f"; on the {int(ok.sum()):,} with a price: market {log_loss(np.array(shin_many(odds[ok])), y[i][ok]).mean():.4f}, app {log_loss(new[ok], y[i][ok]).mean():.4f}, before training {log_loss(plain[ok], y[i][ok]).mean():.4f}"
        print(line)


if __name__ == "__main__":
    main()
