# Prices for the smaller leagues, and the SportyBet prices page

Approved in chat on 23 Dec 2026 ("Build both"), after a mockup of the page.

## Why
64% of the games finished in the app since August had no bookmaker price, so the app model ran without its best input there. On 6,739 unseen games in
16 smaller leagues, past prices closed 47% of its gap to the closing price and helped in all 16. The page is for the other half of the problem: the
model does not beat the market, but one bookmaker's single prices are sometimes too high, and that has paid in past tests (106 back per 100 at 1% or
more over Pinnacle's fair price, 6,285 picks at four bookmakers; falling: 112, 106, 102 by season).

## Part 1: free price files (football-data.co.uk/new/XXX.csv, new_league_fixtures.csv)
- Ten leagues the app already lists through ESPN get closing prices on their finished games: Argentina, Austria, Brazil, China, Denmark, Japan, Mexico, Norway, Sweden, USA.
- Five leagues ESPN has no data for come in whole (results, prices, coming games): Finland, Ireland, Poland, Romania, Switzerland.
- Russia is left out: its file stopped in August 2026.
- 600 days are kept: 550 to 1,500 days forecast equally well (1.0180 to 1.0181), 300 slightly worse.
- Phone data: only the end of each file is read (about 125 KB a league the first time, 15 KB later), and nothing when the file has not changed.
- Club names differ between the two sources. They are paired by the games both list (same day give or take one, same score), never by guessing from the name alone. A game that cannot be paired safely is left out, not added twice.
- No existing price, score or name is replaced by a guess. The market line of games that have one stays as it is.

## Part 2: kick-off times
The app read every kick-off as UK time, but ESPN, The Odds API and PropLine were stored on the phone's clock (an hour ahead of the UK in winter, in Lagos)
and Vitibet's list runs on Central European time (always an hour ahead). So the app thought those games started an hour late. Every time is now stored on the
phone's own clock, which is also the one SportyBet shows; football-data's UK times and Vitibet's are converted when they are read.

## Part 3: SportyBet prices (dino.markets, free key, 2,500 game checks a month)
- One question per league and day: today's games that have not started, with SportyBet Nigeria, Pinnacle and Betfair Exchange prices together (one check per game).
- Fair price: Pinnacle's price with its cut taken out; Betfair Exchange's when Pinnacle has none and the exchange's own book is tight (0.985 to 1.03).
- Listed: SportyBet pays 1% to 15% more than fair, price up to 6.00, one per game, win or draw. More than 15% is treated as a mistake. Goals are left out (0.5% of those prices beat fair, no gain).
- The first listing is saved with its price and never changed. Final scores come from the same feed (free) or the app's own results.
- Record: won, back per 100, how many beat the final fair price, and "too early" until 100 have finished.
- The first check of the day runs by itself after Refresh; "Check again" is by hand and says what it costs. The app stops when the month's checks are used.
- Takes the Value page's place in the menu.

## Left out on purpose
Goals and handicap prices, live prices, placing bets, any promise of profit.
