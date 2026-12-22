"""The Value page: games where the best bookmaker price is above the fair price (the market's chance with its margin taken out).

Honest limit, shown on the page: the best of many bookmakers is nearly always above the average, so some of these flags are just the best price
among several. A flag is only worth something if the price you can really get is that good, and the Closing-line card in the Model report tests
whether flagged prices later beat the market's final price."""
import datetime as dt
from html import escape

from scoresense import widgetfeed

MIN_EDGE = 0.03
FAV_EDGE = 0.02          # favourites need less: this is where the edge held up (below)
FAV = 0.50
MAX_OVER = 1.30          # a price this far above the usual one is a mistake or a different game, not an offer
SEL = (("h", "Home win"), ("d", "Draw"), ("a", "Away win"))


def flags(rows, now=None, min_edge=MIN_EDGE, limit=40):
    """[{date, time, league, home, away, sel, team, price, bk, fair_p, fair_odds, edge, mine}] favourites first, then best edge first; only games not yet started.
    Favourites lead because that is where a better-than-fair best price paid on past closing prices, in two separate sets of leagues: +3% on 8,576 games
    (16 smaller leagues, 2014-26) and +3% on 3,821 (20 main leagues, 2022-26). On the rest it did not repeat."""
    n = now or dt.datetime.now(dt.timezone.utc)
    out = []
    for r in rows or []:
        best, k = r.get("best") or {}, widgetfeed._kick(r)
        if not best or k is None or k <= n:
            continue
        for key, label in SEL:
            fair, pb = r.get("m_" + key), best.get(key)
            if not fair or not pb:
                continue
            price, bk = pb
            edge = price * fair - 1.0
            usual = (r.get("odds") or {}).get(key)
            if edge < (min(min_edge, FAV_EDGE) if fair >= FAV else min_edge) or (usual and price / usual > MAX_OVER):
                continue
            mine = (r.get("blend") or (None, None, None))["hda".index(key)]
            out.append({"date": r["date"], "time": r.get("time", ""), "league": r.get("league", ""), "home": r["home"], "away": r["away"], "sel": label,
                        "team": r["home"] if key == "h" else r["away"] if key == "a" else "Draw", "price": float(price), "bk": bk, "fair_p": fair,
                        "fair_odds": 1.0 / fair, "edge": edge, "mine": mine})
    out.sort(key=lambda f: (f["fair_p"] < FAV, -f["edge"]))
    return out[:limit]


def render(rows, now=None):
    f = flags(rows, now)
    body = ("<h1><i>Value</i> prices</h1><div class='card'><p>A flag means the best price any bookmaker offers is above the <b>fair price</b> "
            "(the market's chance with its margin removed). <b>It is not a tip.</b> The best of many bookmakers is nearly always above the average, "
            "so check the price at the bookmaker you really use, and watch the <i>Do your prices beat the close?</i> card in the Model report: "
            "it tests whether flagged prices later beat the market's closing price.</p>"
            "<p class='mut'>Favourites are listed first: on past closing prices, favourites whose best price was above fair returned about 3% more than staked "
            "(12,397 games). The same bets at the average price lost money, so the flag is only worth something at that price.</p></div>")
    if not f:
        return body + "<div class='card'><p class='mut'>No better-than-fair prices right now (or no bookmaker prices loaded: add an Odds API key in Settings and Refresh).</p></div>"
    trs = "".join(
        f"<tr><td style='text-align:left'>{escape(x['home'])} v {escape(x['away'])}<br><span class='mut'>{escape(x['league'])} · {escape(x['date'][5:])} {escape(x['time'])}</span></td>"
        f"<td>{escape(x['team'])}</td><td><b>{x['price']:.2f}</b><br><span class='mut'>{escape(x['bk'])}</span></td><td>{x['fair_odds']:.2f}</td>"
        f"<td><b>{x['edge'] * 100:+.1f}%</b></td></tr>" for x in f)
    return (body + "<div class='card'><table class='pt'><tr><th>Game</th><th>Pick</th><th>Best price</th><th>Fair</th><th>Edge</th></tr>" + trs + "</table></div>")
