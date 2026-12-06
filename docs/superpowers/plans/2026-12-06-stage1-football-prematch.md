# Stage 1: Football Pre-match Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Mac-only app that downloads football results and odds on demand, fits a Dixon-Coles model, backtests it week by week against market closing odds, and shows upcoming fixtures with model chance beside market odds.

**Architecture:** A small Python package `scoresense` (db, loader, model, backtest, fixtures view-model) plus one Streamlit file `app.py`. All data lives in one SQLite file. The network is touched only inside `loader.refresh`, which is called by the Refresh button.

**Tech Stack:** Python 3.11, pandas, numpy, scipy (L-BFGS for the fit), requests, streamlit, pytest, SQLite (stdlib).

**Spec:** `docs/superpowers/specs/2026-12-05-sports-prediction-app-design.md`

## Global Constraints

- Runs on a 2017 MacBook Air (Intel), macOS Monterey. No Docker. Pin exact versions in `requirements.txt` only after they install in a fresh venv.
- Python must be plain and commented. Adeyemo knows VB.NET, not Python, and wants to edit it himself.
- Network only when he asks (Refresh button). Everything else works offline from SQLite.
- Pure model: market odds are shown beside the model and never used as a model input.
- Walk-forward backtest only. Never a shuffled split. A match may only be predicted from matches dated strictly before the prediction date.
- Leagues for stage 1: E0 (Premier League), SP1, D1, I1. At least 5 seasons per league.
- Markets in stage 1: 1X2, double chance, draw-no-bet, over/under 2.5, both teams to score.
- Dixon-Coles time-decay half-life: 180 days. New or unseen teams start from a below-average prior.
- Benchmark: margin-removed market closing odds.
- Not in stage 1: basketball, live mode, Sources page, team profiles, confidence tiers, ML layer.
- Original branding. Working name "ScoreSense". Disclaimer text on every page: "Predictions are statistical estimates, never guarantees. Adults 18+. Please gamble responsibly."

## Review Focus

1. A newly promoted or unseen team must still get valid probabilities summing to 1. (Task 3)
2. A CSV with blank rows, missing odds columns or a postponed match (no score) must be skipped, not crash the refresh. (Task 2)
3. An unknown team name in fixtures must be listed for the user, never silently dropped. (Task 2)
4. A match dated on or after the prediction date must never influence that prediction (leakage). (Tasks 3, 4)
5. A backtest window with too few matches must return a clear "not enough matches" result, not a crash or a fake number. (Task 4)

---

### Task 1: Project skeleton and database

**Files:**
- Create: `requirements.txt`, `scoresense/__init__.py`, `scoresense/db.py`, `tests/test_db.py`, `tests/data/E0_sample.csv`, `tests/data/fixtures_sample.csv`, `README.md`
- Run: `git init` in `/home/claude/sports-prediction-app`

**Interfaces:**
- Produces: `connect(path: str = "scoresense.db") -> sqlite3.Connection` (row_factory = `sqlite3.Row`), `init_schema(conn) -> None` (idempotent).
- Tables: `matches(date TEXT, league TEXT, season TEXT, home TEXT, away TEXT, hg INTEGER, ag INTEGER, odds_h REAL, odds_d REAL, odds_a REAL, odds_src TEXT, UNIQUE(date,home,away))`, `fixtures(date TEXT, time TEXT, league TEXT, home TEXT, away TEXT, odds_h REAL, odds_d REAL, odds_a REAL, UNIQUE(date,home,away))`, `aliases(alias TEXT PRIMARY KEY, canonical TEXT)`, `predictions(made_at TEXT, fixture_date TEXT, league TEXT, home TEXT, away TEXT, p_h REAL, p_d REAL, p_a REAL, model_version TEXT)`.

- [ ] **Step 1: Write the failing test** `test_init_schema_creates_tables_and_is_idempotent`: connect to `:memory:`, call `init_schema` twice, assert the four table names exist in `sqlite_master`.
- [ ] **Step 2: Run** `python -I -m pytest tests/test_db.py -v` → FAIL (module missing).
- [ ] **Step 3: Implement** `db.py` per Interfaces. Add `tests/data/E0_sample.csv` (about 30 real-format rows with football-data.co.uk columns `Date,HomeTeam,AwayTeam,FTHG,FTAG,PSCH,PSCD,PSCA`, including one blank line, one row with no score and one row with no odds) and `fixtures_sample.csv` (`Div,Date,Time,HomeTeam,AwayTeam,PSH,PSD,PSA` style, 3 rows).
- [ ] **Step 4: Run** the test → PASS. Create a venv, `pip install pandas numpy scipy requests streamlit pytest`, then write the installed exact versions into `requirements.txt`.
- [ ] **Step 5: Commit** `git add -A && git commit -m "feat: project skeleton and sqlite schema"`

### Task 2: Loader (download and parse football-data.co.uk)

**Files:**
- Create: `scoresense/loader.py`, `tests/test_loader.py`

**Interfaces:**
- Consumes: `connect`, `init_schema`.
- Produces:
  - `parse_results_csv(text: str, league: str, season: str) -> list[dict]` (keys match `matches` columns; skips blank lines, rows with no score, rows with no usable odds are kept with odds `None`).
  - `parse_fixtures_csv(text: str) -> list[dict]` (keys match `fixtures` columns).
  - `canonical(conn, name: str) -> str` (alias table lookup; returns `name` unchanged if no alias).
  - `RefreshReport` dataclass: `rows_added: int`, `unknown_names: list[str]`, `errors: list[str]`.
  - `refresh(conn, leagues=("E0","SP1","D1","I1"), seasons=None, fetch=None) -> RefreshReport`. `fetch(url) -> str` defaults to `requests.get(...).text` with a 30 s timeout. `seasons` defaults to the last 5 season codes (for example `"2526"`).
  - URLs: `https://www.football-data.co.uk/mmz4281/{season}/{league}.csv` and `https://www.football-data.co.uk/fixtures.csv`.

- [ ] **Step 1: Write failing tests** against `tests/data/*.csv`: `test_parse_results_skips_blank_and_unscored_rows` (assert count and that the no-odds row has `odds_h is None`), `test_parse_results_prefers_PSC_then_AvgC_then_B365_odds` (assert `odds_src`), `test_refresh_reports_unknown_fixture_team` (fake `fetch`; a fixture team not in `matches` or `aliases` appears in `report.unknown_names`), `test_refresh_is_idempotent` (running twice adds 0 rows the second time), `test_refresh_collects_errors_without_raising` (fake `fetch` raises for one URL; `report.errors` has one entry and other leagues still load).
- [ ] **Step 2: Run** `python -I -m pytest tests/test_loader.py -v` → FAIL.
- [ ] **Step 3: Implement** with `csv.DictReader`, date format `dd/mm/yyyy` or `dd/mm/yy` stored as ISO `YYYY-MM-DD`, `INSERT OR IGNORE`.
- [ ] **Step 4: Run** → PASS. Then check once whether the sandbox can reach the real URLs (`curl -sI https://www.football-data.co.uk/mmz4281/2526/E0.csv`). If blocked, say so in the report; tests above are the proof, and the live fetch is verified on Adeyemo's Mac.
- [ ] **Step 5: Commit** `git commit -m "feat: loader for football-data.co.uk results and fixtures"`

### Task 3: Dixon-Coles model and markets

**Files:**
- Create: `scoresense/model.py`, `tests/test_model.py`

**Interfaces:**
- Consumes: a pandas DataFrame with columns `date (datetime64), home, away, hg, ag`.
- Produces:
  - `class DixonColes` with `fit(matches: pd.DataFrame, as_of: pd.Timestamp, half_life_days: float = 180.0) -> "DixonColes"` (uses only rows with `date < as_of`; weight `exp(-ln2 * age_days / half_life_days)`; scipy L-BFGS-B on attack, defence, home advantage and rho; attack mean fixed to 0 for identifiability).
  - `score_grid(home: str, away: str, max_goals: int = 8) -> np.ndarray` (shape `(max_goals+1, max_goals+1)`, rows = home goals, sums to 1 after renormalising). Unseen teams use attack `-0.25`, defence `+0.25` (a below-average prior).
  - `markets(grid: np.ndarray) -> dict[str, float]` with keys `h, d, a, dc_1x, dc_x2, dc_12, dnb_h, dnb_a, over25, btts`.

- [ ] **Step 1: Write failing tests**: `test_grid_sums_to_one`, `test_markets_consistent` (`h+d+a == 1` within 1e-9; `dc_1x == h+d`; `dnb_h == h/(h+a)`), `test_stronger_home_team_gets_higher_h` (synthetic data where team S beats everyone), `test_unseen_team_gets_valid_probabilities` (predict a team name not in the data; markets valid and sum to 1), `test_fit_ignores_matches_on_or_after_as_of` (fit with one extra huge-score row dated on `as_of`; fitted `markets` equal those of a fit without that row).
- [ ] **Step 2: Run** `python -I -m pytest tests/test_model.py -v` → FAIL.
- [ ] **Step 3: Implement** `DixonColes`. Low-score correction `tau` applied to cells (0,0), (0,1), (1,0), (1,1) per Dixon and Coles (1997), then renormalise. Comment every step in plain words.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `git commit -m "feat: dixon-coles model and market probabilities"`

### Task 4: Walk-forward backtest

**Files:**
- Create: `scoresense/backtest.py`, `tests/test_backtest.py`

**Interfaces:**
- Consumes: `DixonColes`, `matches` table.
- Produces:
  - `remove_margin(odds_h: float, odds_d: float, odds_a: float) -> tuple[float, float, float]` (proportional normalisation so the three sum to 1).
  - `walk_forward(matches: pd.DataFrame, start: str, step_days: int = 7, min_train: int = 300) -> pd.DataFrame` (refit at the start of each window using only earlier matches; columns `date, home, away, p_h, p_d, p_a, m_h, m_d, m_a, outcome` where outcome is `"H"|"D"|"A"`; market columns are NaN where odds are missing).
  - `metrics(df: pd.DataFrame) -> dict` (keys `n, logloss_model, logloss_market, brier_model, brier_market, accuracy_model, accuracy_market`; market numbers use only rows with odds; returns `{"n": 0, "message": "not enough matches"}` when `df` is empty).
  - `calibration_table(df: pd.DataFrame, bins: int = 10) -> pd.DataFrame` (columns `bin, said, happened, n`, over every home/draw/away probability pooled).
  - CLI: `python -I -m scoresense.backtest --league E0 --start 2023-08-01` prints `metrics` and the calibration table.

- [ ] **Step 1: Write failing tests**: `test_remove_margin_sums_to_one`, `test_walk_forward_never_uses_future_matches` (synthetic data where later matches would flip the favourite; assert the prediction for an early match matches a fit on earlier data only), `test_walk_forward_returns_empty_when_train_too_small` (`min_train` larger than data → empty frame), `test_metrics_empty_returns_message`, `test_metrics_perfect_prediction_has_near_zero_logloss`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Log loss uses the probability of the actual outcome, clipped at 1e-12. Brier is the multiclass sum of squared errors.
- [ ] **Step 4: Run** tests → PASS. Then run the CLI on `tests/data/E0_sample.csv` loaded into a temp database to prove it executes end to end; report the printed numbers as sample-only.
- [ ] **Step 5: Commit** `git commit -m "feat: walk-forward backtest with market benchmark"`

### Task 5: Fixtures view-model and Streamlit app

**Files:**
- Create: `scoresense/fixtures.py`, `app.py`, `tests/test_fixtures.py`

**Interfaces:**
- Consumes: `DixonColes`, `markets`, `remove_margin`, `canonical`, `refresh`.
- Produces:
  - `fixture_rows(conn, today: str) -> list[dict]` (upcoming fixtures from `today`, each with `date, time, league, home, away, p_h, p_d, p_a, m_h, m_d, m_a, gap_h` where `gap_h = p_h - m_h` in percentage points; market keys are `None` when odds are missing; also inserts one row into `predictions` per fixture, skipping a fixture already saved for that date).
  - `app.py`: header with working name, "Refresh data" button (calls `refresh`, then shows rows added, unknown team names and errors), fixtures grouped by league with model bar and market comparison, a selectbox to open one match (markets table: model, market, gap; last 5 results per team), disclaimer footer. Layout follows `/home/claude/mockup/01-today.png` and `03-match.png`.

- [ ] **Step 1: Write failing tests**: `test_fixture_rows_orders_by_date_and_has_valid_probabilities` (probabilities sum to 1), `test_fixture_rows_missing_odds_gives_none_market`, `test_fixture_rows_saves_prediction_once` (call twice; `predictions` count unchanged the second time).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `fixture_rows` (fit one `DixonColes` per league on all matches dated before `today`), then `app.py`.
- [ ] **Step 4: Run** tests → PASS. Then start `streamlit run app.py --server.headless true` against a database loaded from the sample files and take a screenshot with Playwright (`/usr/bin/google-chrome`, `--no-sandbox`); look at it and fix layout problems.
- [ ] **Step 5: Commit** `git commit -m "feat: fixtures view-model and streamlit app"`

### Task 6: Mac setup notes and final check

**Files:**
- Modify: `README.md`

- [ ] **Step 1:** Write plain-English setup steps for his Intel Mac (python.org Python 3.11 installer, `python3 -m venv .venv`, `pip install -r requirements.txt`, `streamlit run app.py`, first Refresh, run the backtest). Say clearly that the sandbox build was not run on his Mac.
- [ ] **Step 2: Run** the whole suite `python -I -m pytest -v` → all PASS. Record the output.
- [ ] **Step 3: Commit** `git commit -m "docs: mac setup notes"`

---

## Plan self-review

- **Spec coverage:** loader (stage 1 data), Dixon-Coles with all five markets, 180-day half-life, below-average prior for new teams, walk-forward backtest with log loss, Brier and calibration against margin-removed closing odds, fair-odds vs market table, fixtures and match screens, predictions saved before kickoff, Mac-only on-demand fetch, original branding and disclaimer. Not covered on purpose: everything listed under Not in stage 1.
- **Skipped on purpose:** grading saved predictions against results and the track-record page (stage 3, per the design); RPS metric (log loss and Brier are enough for stage 1).
- **Types:** `DixonColes`, `markets` keys, `remove_margin`, `RefreshReport` and `fixture_rows` names are used identically in every task that consumes them.
