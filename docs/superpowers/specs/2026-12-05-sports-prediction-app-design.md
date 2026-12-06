# Sports Prediction App: Design

Date: 2026-12-05. Owner: Adeyemo Raphael. Status: draft, awaiting approval.

## Intent and why

Adeyemo wants an app that predicts football and basketball results, both before the match and live during it. The idea comes from SportyBet's Cash Out, which prices a bet from the live win probability, and from sites like Punt X. He wants it "very accurate" and wants it to surface things he cannot see by eye or by research.

Success means:
- Probabilities that are **well calibrated** (events given 70% happen about 70% of the time).
- A walk-forward track record, published inside the app, measured against bookmaker closing odds.
- A screen set he can use daily and a codebase he can read and edit himself.

"Very accurate" is redefined as calibrated and close to the closing line. Football 1X2 realistically tops out around 50-55% accuracy, and basketball winners around 65-70%. The app will never promise sure wins.

## Goals

1. Pre-match probabilities for football (1X2, double chance, draw-no-bet, over/under, both teams to score) and basketball (win probability, predicted spread).
2. Live probabilities for both sports that update with score, time and key events.
3. A fair-odds vs bookmaker-odds comparison, so disagreements between model and market are visible.
4. Confidence tiers and a one-line reason per pick.
5. Punt X-style screens: fixtures grouped by league, a match page, a top-picks page, league tables, a track-record page.
6. Coverage of as many leagues as the data allows, added in stages.

7. A **Sources setup page** (added 2026-12-06, requested by Adeyemo): he pastes a website or data link, chooses what kind of team data it provides, maps its columns once, checks a preview, and saves it. Pressing Refresh re-fetches every saved source. Supports, in order: (1) CSV / JSON / API links in stage 1, (2) web pages with HTML tables in stage 2, (3) JavaScript-heavy pages only if later decided, since they need a hidden browser that is heavy on his old Mac and break when sites change. The app respects each site's robots.txt and terms, and refuses sites that forbid automated reading.
8. A **team profile** per team holding everything available about it (added 2026-12-06): core results and home/away records (stage 1); lineups, injuries, rest and travel, shots/xG, head-to-head (stage 2); managers, transfers, referee, weather, news (later). Rules: every stored item keeps its source and the time it became known (as-of timestamp, no leakage); each signal must prove itself in the backtest before the model uses it, but all of it is shown on the team page; news text is display-only unless turned into a structured fact; a team-name matching table (aliases) joins data from different sites, and the app asks Adeyemo to match any unknown name; other sites' predictions (e.g. Punt X) are shown beside ours as labelled outside opinions and never fed into the model.

## Non-goals

- Guaranteeing wins or showing "sure" picks.
- Placing bets, holding money, or integrating with bookmaker accounts.
- Copying Punt X's branding, wording or assets. Only layout ideas are borrowed. The app gets its own name and look.
- Beating bookmakers' live prices. Free live feeds are 15-60 seconds slower, so live mode is for insight, not betting signals.

## Anti-goals (failure even if it technically works)

- Probabilities that look confident but are not calibrated.
- "Hidden patterns" that are really noise from mining a backtest.
- A model that mostly copies the bookmaker because odds were fed in as an input.
- Code he cannot read or change.

## Constraints

- Development on a 2017 MacBook Air, macOS Monterey. No Docker. Homebrew is not officially supported on Monterey, so use the python.org installer or pyenv.
- Adeyemo knows VB.NET, not Python. The Python must be plain and well commented.
- Paid APIs often reject Nigerian cards. Free tiers are the baseline, and any paid feed needs a payment check first.
- Personal tool first. A public product would bring Nigerian betting regulation and responsible-gambling requirements into scope, and is not part of this design.

## Approaches considered

- **A. Statistical models, phased.** Chosen. Dixon-Coles for football, Elo plus spread for basketball, score-and-time live models. Light, explainable, editable.
- **B. Machine learning first.** Not chosen as the base: needs lots of clean data, overfits easily, and copies the market if odds are an input. **Chosen as a later layer on top of A** (LightGBM fed with A's outputs plus rest, travel, lineups).
- **C. Wrap a paid prediction API.** Rejected: not his own model, and payment from Nigeria is unreliable.

Adeyemo picked A with B layered on top, covering all leagues, with Punt X-style screens.

## Design

### Models
- **Football pre-match:** Dixon-Coles bivariate Poisson (attack/defence per team, home advantage, low-score correction, time decay with about a 6-month half-life). All markets come from one score grid so they cannot contradict each other. A goal-based Elo runs alongside as a sanity check.
- **Basketball pre-match:** Elo with margin of victory (or ridge net rating), plus home court and rest/back-to-back adjustment. Predict the spread, convert to win probability with a normal distribution.
- **Football live:** time-inhomogeneous Poisson. Each team's pre-match expected goals scaled by minutes left, adjusted for red cards and game state. Final-score probabilities come from current score plus remaining goals.
- **Basketball live:** win probability from lead, remaining expected margin (pre-match spread scaled by time left) and remaining time. Possession and free-throw adjustments later.
- The pre-match model is the prior for the live model.
- **Machine-learning layer (phase 4):** gradient boosting on A's outputs plus rest, travel and lineup strength.

### Evaluation
- Walk-forward only: train through season N, predict N+1 week by week. No shuffled splits.
- Metrics: log loss, Brier score, RPS for 1X2, calibration plot. Accuracy is secondary.
- Benchmark: margin-removed Pinnacle closing odds. Target is log loss within about 1-2% of the closing line, well calibrated, over 1,000+ matches.
- Live models: Brier score by match minute and calibration at fixed checkpoints (60', 75', basketball Q4 with 6:00 left).
- The market's odds are shown next to the model, never fed into it.
- A track-record page shows these results.

### Data
- football-data.co.uk: free results and closing odds, about 25 leagues, weekly updates. Primary backtest source.
- API-Football and API-Basketball (api-sports.io): free tier about 100 requests/day for fixtures, lineups, injuries, scores.
- The Odds API: about 500 free credits/month for pre-match odds snapshots.
- `nba_api` for NBA data, run from his Mac because cloud IPs are sometimes blocked. Basketball-Reference only with slow polite scraping.
- Understat for xG in the top 5 leagues (scraped). Do not depend on FBref.
- Live: poll a feed every 30-60 seconds. The feed is slower than bookmakers.

### Screens (layout borrowed, branding original)
Today's fixtures grouped by league and country; match page (probabilities, form, head-to-head, one-line reason, model vs market); top picks with confidence tiers and an upset-risk screen; league tables; track record. Built in Streamlit.

### Stack
Python 3.11, pandas, scipy, statsmodels, LightGBM (later), SQLite, Streamlit.

### Staging
1. Football Dixon-Coles for the Premier League plus 2-3 leagues from football-data.co.uk, walk-forward backtest, calibration chart, fair-odds vs market table. Screens for fixtures and match page.
2. NBA model. Daily automatic fixture and lineup pulls.
3. Live models for both sports. Top picks, tiers and upset-risk screen.
4. Machine-learning layer, many more leagues, public-quality track-record page.

"All leagues" means every league the data sources cover, reached through these stages, not on day one.

## Pitfalls to design around
1. Leakage: every feature needs an "as-of" timestamp.
2. Pattern mining: any pattern needs a stated reason and an out-of-sample test.
3. Odds circularity: keep the model pure.
4. Small samples: high-confidence tiers hold few football matches, mostly heavy favourites at odds near 1.15.
5. Live latency: live view is for insight, not signals.

## Calls made by Claude after the builder review (Adeyemo can overrule)

- **History:** load at least 5 seasons per league. Newly promoted or new teams start from a low league-average prior and a wide uncertainty.
- **Markets, stage 1:** over/under 2.5 and both teams to score only. More lines later.
- **Confidence tiers:** bands of the model's calibrated probability, shown only with the measured hit rate for that band from the backtest. A band with too few matches is labelled "too few to judge".
- **Upset-risk screen:** flags a pick when the model and the market disagree strongly, or the favourite is on short rest. It is tested in the backtest before it is shown.
- **One-line reason:** a template filled from model outputs (for example "strong home attack, weak away defence"), never free-written text.
- **xG / Understat:** left out of stages 1-3, so there is no scraper to maintain. Considered again in stage 4.
- **Basketball benchmark:** until a source of historical NBA closing odds is found, success is calibration plus Brier score against a simple baseline (home-team and Elo-only). The market comparison is added when odds history is available.
- **Live models:** judged on calibration and Brier by minute. No market benchmark.
- **Free-tier budget:** live mode covers a small set of matches at a time (the ones he chooses to follow). The Odds API credits go to daily pre-match odds snapshots only.
- **Paid live feed:** go/no-go decision at the start of stage 3, after the pre-match stages are proven.

## Open questions for Adeyemo (answers change the build)

1. ANSWERED by Adeyemo: it runs only on his Intel Mac, and fetches data online only when he asks (a "Refresh data" button). Consequences: all data is cached in a local SQLite database and models run offline; live mode polls only while the app is open; predictions are saved before kickoff and graded on the next refresh; the track record shows the historical backtest and the app's own saved predictions separately, because days he does not open the app leave gaps; closing odds for the backtest come from past-season data, not from his refreshes; the refresh shows remaining free-tier requests and never fetches the same data twice; library versions are pinned and tested on macOS Monterey Intel.
2. Is he willing to pay a small monthly fee for a live data feed if the free tier proves too thin?

## Left to the builder
File and module layout, database schema, exact Dixon-Coles fitting method, Streamlit page structure, caching and scheduling of data pulls, how to name and style the app within the original-branding rule.
