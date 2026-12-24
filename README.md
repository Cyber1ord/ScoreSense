# ProofPick (working name)

Football predictions for the Premier League, La Liga, Bundesliga and Serie A.
It learns team strength from past results, gives win/draw/loss chances and other markets,
and shows them beside the bookmaker's odds. It never promises wins.

**Honest status (stage 1):** built and tested in a cloud workspace, never run on a Mac.
That workspace could not reach football-data.co.uk, so the download code is tested with sample
files only. The first real download happens on your Mac. Numbers seen during the build came from
simulated games, not real matches.

## Quick start (Mac)

1. Install Python 3.11 from python.org (once).
2. Unzip this folder, then **right-click `Start ProofPick.command` and choose Open** (the first time, macOS asks
   to confirm because the file came from the internet). It sets everything up and opens the app in your browser.
3. Click **Refresh data** in the app (needs internet).

The manual steps below do the same thing by hand.

## Set up on your Intel Mac (macOS Monterey)

1. Install Python 3.11 from python.org (the macOS installer).
2. Open Terminal and go to this folder: `cd path/to/sports-prediction-app`
3. Make a private Python space and install the tools:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
   If `pip` shows an error, copy the error text and send it to Claude. Some newest versions may not exist for older Macs.
4. Start the app: `streamlit run app.py`
5. Click **Refresh data** (needs internet). The first refresh downloads 5 seasons for 4 leagues.
   After that the app works offline. Upcoming fixtures come from the site's `fixtures.csv`, which
   only lists the next week or so of games.

## Test the model on past seasons

After one Refresh:

```
python -m scoresense.backtest --league E0 --start 2024-08-01
```

It replays each week using only what was known before that week and prints log loss, Brier score
and a calibration table, next to the bookmaker's closing odds. Close to the bookmaker is good.
Beating the bookmaker is rare. A model that says 70% should be right about 70% of the time.

## Run the tests

```
python -m pytest
```

## Where things are

- `scoresense/loader.py` downloads and reads football-data.co.uk files
- `scoresense/onegame.py` one real game, one line in the list: finds the game a feed means under another spelling, another name for the cup, the wrong way round or on an old date
- `scoresense/model.py` the Dixon-Coles model and the markets
- `scoresense/trained.py` corrects its expected goals with past closing prices (`pastprice.py`), recent form, ratings and rest (`form.py`); weights: `goalweights.py`, made by `tools/train_goals.py`
- `scoresense/simulator.py` two teams play 10,000 matches with My model's numbers; `simpage.py` is its page, `scoresense/sim/` the 3D match (`match.js` the play, `view.js` the cameras, `players.js` the figures and their kits, `page.js` the buttons), `strips.py` what the best-known clubs wear, `sides.json.gz` offsides, ball share and shirt colours (made by `tools/ship_history.py`)
- `scoresense/backup.py` one small file with the whole record (no keys, no PIN), and loading it back: only what is missing is added
- `scoresense/smallleagues.py` closing prices for 15 smaller leagues from football-data's free country files, joined to ESPN's games
- `scoresense/bbline.py` college and NBA basketball: team strength read from the closing lines of earlier games; `scoresense/bball.py` the scores-only model for the other competitions
- `scoresense/cupline.py` cup ties: clubs of different leagues on one scale, from the closing prices of their past games
- `scoresense/shipped.py` history that travels inside the app (`bbseed.json.gz`, `fbseed.json.gz`: results, closing prices, how ESPN spells each club), made by `tools/ship_history.py CACHE_FOLDER` before a release
- `scoresense/sporty.py` the SportyBet prices page: prices above the sharp bookmakers' fair price (dino.markets, free key), saved and graded
- `scoresense/kickoff.py` every kick-off on the phone's own clock, and whether a game has started
- `scoresense/backtest.py` the week-by-week test
- `scoresense/fixtures.py` upcoming fixtures with model vs market
- `app.py` the screen

## Install the apps

Push a tag like `v0.1` (or run "Build apps" by hand on GitHub). It builds `ProofPick-Mac-Intel.dmg` and
`ProofPick-Android.apk` and puts both on the repo's Releases page.

- Mac (Intel): open the .dmg, drag ProofPick to Applications. First open: right-click, Open (the app is not signed).
- Android: open the .apk on the phone and allow "install unknown apps" when asked.

Run from source: `python scoresense_app.py` (needs `pip install -r requirements-app.txt`).
