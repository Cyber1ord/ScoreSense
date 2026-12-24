# Match simulator: two teams, 10,000 matches, one of them played in 3D

Approved in chat on 24 Dec 2026 ("Build"), after a private test page with the 3D match and a 20-second clip.

## Why
He asked for a menu where he pairs two teams, the match plays, and it gives the result of a full match: goals, corners, cards, offsides. The first 3D version did not look real, so the men are now
real human bodies moved by recordings of real people.

## What
- **Simulator** in the menu, Football group. Pick a listed game, or type any two teams the app has past games of.
- **10,000 matches**: how often each side wins, the scores that come up most, over 2.5, both score, and the average corners, cards, offsides, shots and fouls of each team.
- **Play one match**: one of those 10,000 in 3D, with a full-time table. New match takes another one. Skip to full time. Works without the internet.

## Rules
- The results and the goals are My model's, to the decimal: the table of scores is bent until it agrees with every chance on the My model page. Corners and cards are that page's own too.
- What My model does not have comes from the clubs' past games: shots, on target and fouls from the phone's own results; offsides and share of the ball from ESPN's game pages, shipped with the app
  (`sides.json.gz`), because no free source gives them on the phone. Throw-ins are in no free source, so they are left out.
- The picture never decides anything. The numbers are drawn first and the match acts them out.
- It changes nothing: no pick, prediction or record is saved, and the page says that one match is a roll of the dice.
- No club badges, no real players' faces or names. Shirts are plain and in the club's colours; the away side changes when the two are too close.
- No 3D on the phone, or an error in it: the same match is told in words, with its table.

## How the other numbers are made (measured on 26,186 stored games, learned before August 2025, checked on the 27,540 team games after)
- A count is the league's average, moved by how far the side should be ahead (beyond the usual home edge, which the average already holds) and by the club's own last 30 games. Typical miss a team:
  shots on target 2.25 (league average alone 2.42), shots 4.70 (5.20), fouls 3.65 (3.85). Expected goals alone, or past games alone, were worse each time.
- Real counts swing more than plain chance. One hidden "pressure" for each side (spread 0.30, the two sides pulling against each other at -0.5) gives the measured swing of saves, shots off target and
  corners at once, and their link with each other.

## Approaches looked at
1. Numbers first, the match acts them out (chosen): the pictures can never disagree with My model.
2. A real game engine that decides by itself: its results would be its own, not the model's, and it would need tuning against thousands of games.
3. A ready video: small, but the same few matches every time.

## Parts
`scoresense/simulator.py` (numbers, 10,000 matches, shirts), `mymodel.goal_means` (one place for the expected goals), `scoresense/sim/` (the 3D files), the `/sim` page and the `/sim3d/` route in `web.py`,
`tools/ship_history.py sides` (offsides, share of the ball, shirt colours).
