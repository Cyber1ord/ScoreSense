# My model as one model: market + proven signals

Date: 2026-12-17. Status: awaiting approval.

## Intent
Raphael wants an edge over the market, not a second opinion beside it. "My model" (Learned blend, Learned blend + AI news) should be ONE probability per game, built from the market price plus every information source that has proven it adds something. The MARKET line stays untouched so he can always compare.

## Findings that shape the design (real data, 13,978 games)
- App model, Elo, five alternative models and every mix of them are 0.02 or more behind the market. Mixing models adds nothing; the price already contains what they know.
- An edge can only come from information not yet in the price: injuries/lineups seen before the price moves, AI-read news, odds movement, thin markets (cups between divisions), basketball.
- Already in the code: `residual.py` (softmax with market log-chances as a fixed offset, features rest_diff/short_h/short_a plus logged fpl_diff/ai_diff, switched on only by walk-forward proof, MIN_TEST 1000, CI lower end above zero), `stack.py` (per-league App weight, prove_league), `odds_snapshots` (append-only price history), `sig_log`, API-Football tables `af_injuries`/`af_lineups`.

## Goals
1. One stacker: logit(My model) = log(market) + sum of weight_k * signal_k. All weights start at 0, so with nothing proven it equals the market.
2. Signals (each a disagreement or an evidence value, logged as of the day it was known):
   - app_diff: App model minus market (existing)
   - xdiv_diff: cross-division model minus market, cup games only (existing)
   - elo_diff: Elo minus market (test showed no gain; included, will get weight 0 unless proven)
   - inj_diff: home minus away absence impact from API-Football injuries/lineups (new)
   - ai_diff: AI news evidence (existing)
   - move: open-to-latest price movement, de-vigged (new, from odds_snapshots)
   - rest signals (existing)
3. Each signal is fitted per league group with ridge shrinkage, scored walk-forward (every block scored by a fit that never saw it), and admitted only when its own gain over the market has a 95% interval above zero. Admission is per signal, not all-or-nothing.
4. Closing-line value (CLV) is reported per signal and for My model: does My model's price beat the last price before kickoff? This shows usefulness in weeks, before win/loss results can.
5. One Model test row "My model (all proven signals)" next to Market, with a card listing each signal: games with data, weight, gain +- CI, admitted or not.

## Non-goals
- No change to the Market line or to how it is computed.
- No large ML model (XGBoost, neural net): 14k games is too few for the number of inputs.
- No paid data (Opta, Second Spectrum, Sportradar), no scraping of blocked sites.
- No betting advice; backtests are analysis.

## Anti-goals
- A signal that looks good on games it was fitted on and fails on new ones. The walk-forward gate prevents this.
- Quietly drifting from the market when evidence is thin. Default is the market.

## Approaches considered
1. Stacker on the market (chosen, recommended): extend `residual.py`; safest, explainable per signal.
2. Sequential adjusters (news/injuries change App goal rates, then blend): football-logical but effects are hard to measure separately and cannot be tested before history exists.
3. One big ML model: overfits at this sample size; rejected.

## Build order (each step tested and shipped separately)
1. Snapshot every 6 hours before kickoff: prices (existing), lineups and injuries (API-Football, within the free 100 calls/day), so history starts building. Log `inj_diff` and `move` into `sig_log` per game.
2. Generalise `residual.py` into a signal table with per-signal admission and the new Model test row and card.
3. Wire admitted signals into Learned blend. Admission rule unchanged: nothing is used until proven; nothing proven means equals the market.
4. CLV report.

Steps 1 and 3-4 depend on history: expect the first meaningful test after roughly 4-6 weeks of snapshots (about 1,000+ games with signals across leagues).

## Constraints
- Python 3.10 on Chaquopy (see `tests/test_py310_syntax.py`); stdlib server, SQLite, no new heavy dependencies.
- API keys only in app Settings, never in chat.
- Existing tests stay green; new code test-first.

## Left to the builder
Exact injury-impact formula (start: count of missing players ranked by minutes/starts share, shrunk), weight grid, block size for walk-forward, snapshot schedule inside API-Football's free quota.
