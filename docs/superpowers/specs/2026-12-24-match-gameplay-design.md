# The 3D match plays natural football

Asked for on 24 Dec 2026: "the game play isn't close to the pescmanager. Can the game play be natural?" A film goes to him before anything goes into the app.

## What was wrong
- Three quarters of a match were acted scenes. Of about 190 seconds only 46 were open play.
- The near camera showed 6 of the 22 men.
- The men followed a script, and every pass used the same big recorded kick.

## What it is now (`scoresense/sim/match.js`)
- **Every man decides for himself**, ten times a second. With the ball: shoot, cross, pass to feet, into space or over the top, take it past a man, clear it. Without it: find a free spot with an open lane, run behind the line, overlap, come into the box. The others hold a compact block, press with one man, cover with a second, mark goal side.
- **Real ball**: it rolls out on grass, bounces, bends, comes off bodies, boards and gloves.
- **The director** keeps the app's numbers. Goals and cards are certain. A shot ends as one of the shots still on the list, so there is never more of anything than the table says. The side whose goal is due gets a little help: looser marking, better passes, fewer lost duels. The longer no shot has come, the more an attack flows. The minute of an event is the minute it happens.
- **Never overrun**: the clock slows down when goals are behind plan, so a match lasts about 5 to 7 minutes at normal speed.
- **An end that is an end**: at half time and full time nobody plays on. The ball is left alone, the men slow down and walk, the winners cheer. Seven seconds after the final whistle nothing is worked out any more, and the result stays in the picture until the next match.
- **Movements** (`motion.js`): a side-foot pass made from the recorded kick (swinging less far from the moment the ball is met), a foot that reaches for the ball at the first touch, the dribble and the tackle, a throw-in from behind the head, the keeper's throw, and a sliding tackle made by hand like the keeper's dive.
- **Picture** (`view.js`): a high TV camera that shows 28 m of the pitch on an upright phone and 45 m on its side, a closer view as the other choice, a small map, a ring under the man on the ball. Full screen lies on its side when the phone is held upright, with speed, pause and skip in it.

## What the figures say (real football in brackets)
Passes a minute of play 13 (15 to 17), arrived 88 % (80 to 85), one side keeps the ball 8 s (8 to 12), defending side 30 m long and 37 m wide (30 to 38, 38 to 45), half of all goals from inside the box (80 %), 11 shots in a match of 5 to 7 minutes.

## What it does not do
No real faces, badges or names. No penalties, no free kick at goal, no substitutes. Not all shots and corners of the table are played out, and the page says so.

## Checks
`tests/test_sim_match.py`: whole matches with the real movements; score and cards exact, never more than the table, no freeze, nobody faster than 10 m/s, ten men after a red card, skipping to full time from any moment.
