# ProofPick Manager: a football manager game for one person's phone

25 December 2026, branch `football-manager`

## What was asked for

In his words: "create a full standard football manager game. It should be able to emulate real life club management, player training, transfer, buy, formation settings, tactical information, player age factor, energy refill, bonuses for winning match". "The manager game will play in landscape mode on Android". "Build a game engine like unity from start. The screen are right and it will be its own app on my phone for my personal amusement". And about the men on the pitch: "more realistic human look", "let the film show 30fps".

So: one person, one Android phone (Huawei Mate 30 Pro, Android 10, 8 GB, screen 2400 × 1176), held sideways. It is a pastime, not a product: no shop, no advertising, no real money, no gambling inside it. Because it stays on his own phone it uses real clubs and real players.

What would make it a failure even if it works: numbers that make no sense (Arsenal relegated in the first year, every star for sale, money that piles up without end), a match that looks like puppets, or a game that needs a manual.

## What he has decided

* The eight mock-up screens are right (`docs/manager/screens-1.jpg`, `screens-2.jpg`).
* It is an app of its own beside ProofPick, on a branch of its own. `main` and ProofPick stay as they are.
* A real engine underneath, of the Unity kind.
* Faces and bodies must look human. (`main` is not pushed before he says so.)

## Ways of building it

| | for | against |
|---|---|---|
| **Godot 4.7 (chosen)** | a full engine of the Unity kind, free, no account, runs here, so every picture can be checked before he gets it | the old match code has to be written again |
| Unity | best known | needs his account and licence and does not run here: I would build blind |
| go on with three.js inside ProofPick's web view | the match is there already | the look he turned down; the web view on the phone sets the limit |
| write an engine from nothing | "from start" to the letter | a year of work for what Godot already does |

**Light.** The engine's light with shadows is wrong in the renderer that suits older phones: it adds the shadowed lamp after the picture has been made for the screen, and everything burns out. So our materials work out the light of the four masts themselves, in one go, with a shadow picture of our own (`shaders/light.gdshaderinc`, `scripts/shade.gd`). It is also cheaper for the phone.

**Match.** `match.js` and `motion.js` are 110 KB of tight code in which every man decides for himself. A step takes 0.5 ms in a browser and would take fifty times that in the engine's script language. It is written again in C++ and checked against the old one with the same dice. The game rules and the screens are in the engine's own language, because there nothing is in a hurry and it can be changed quickly.

**Who decides the result?** One model, minute by minute, for every match of the world (`rules/match_model.gd`): chances, shots, cards, injuries from the men on the pitch, their energy and the tactics. A quick result plays the ninety minutes at once. In 3D the same model hands its events to the match minute by minute, and the match shows them. So watching or skipping gives the same chances, and a change of tactics works at once in both.

## The world

Built once, here, from ESPN's open pages and stored in the app (`tools/world.py` → `data/world.bin`): 31 leagues that publish squads, their clubs, about 14,000 players with birthday, nation, shirt number, games, goals and assists, today's tables and the matches still to play. The game starts on 25 December 2026 in the middle of the real season.

ESPN has no ratings and I do not copy anybody's. A player's rating is worked out:

* the club's strength: level of the league, points and goals per game this season;
* his part in it: minutes played, against men of his line;
* goals and assists, compared with what his position usually brings;
* age, for what he can still reach.

Exact positions come from the line-ups of real matches; where there is none, from his line, number and height.

## The rules, with numbers

**Rating** 40 to 94, made of eight skills (pace, shooting, passing, dribbling, defending, strength, heading, keeping) and stamina. Each position weighs them differently. Out of position costs 3 to 25 points.

**Age.** Grows from 16 to 23, slows to 26, best from 24 to 29, falls from 31 (pace first), quicker after 33. Keepers three years later. Stops between 34 and 40.

**Energy** 0 to 100. A match costs 24 to 38, by stamina, age, pressing and tempo. A day gives back 6 to 14. Under 75 he plays worse, under 55 much worse and gets hurt more easily. **Energy packs** (+22 for one man) are earned: one for a win, one more for every third win running, and never sold.

**Training.** Two slots a day (rest, recovery, gym, passing, finishing, pressing, shape, set pieces). Hard work makes them better and tired. Four men can get extra work on one skill.

**Tactics.** Six formations, five sliders (attitude, pressing, tempo, width, back line). Every slider gives and takes: a high line wins midfield and is open to pace, pressing wins the ball and empties the tank.

**Transfers.** Windows 1 January to 1 February and 1 July to 1 September. Fee, wage, years, win bonus. The club answers by value, contract and how much it needs him; the player by wage, club and place in the team. Other clubs bid for his men.

**Money.** Tickets by seats, price and form; television by league and place; sponsor by the year and for every win; prizes. Out go wages, win bonuses, upkeep, travel, building work. The win slip after each match shows it.

**Board.** Trust 0 to 100, three aims a season by the size of the club. Under 10 it is over.

**After the season**: prizes, up and down (England 1–4, Spain, Germany, Italy, France 1–2), birthdays, retirements, boys from the academy, a new fixture list.

## The screens

As approved: office, squad, tactics, training, transfers, club, tables, match, win slip. Added because the game cannot start without them: choose a club, a player's page, an offer, messages, settings with save and "start again". Drawn for 850 × 392 and scaled up; nothing to touch is smaller than 44 points.

## Steps

1. The men in the new engine, filmed at 30 pictures a second.
2. A small test app on his phone: the team in 3D with the number of pictures a second. This settles whether his phone carries it before the rest is built on it.
3. The game without 3D: world, rules, screens, seasons. A hundred seasons played by the computer against itself.
4. The match in 3D.
5. Then cups and Europe, sponsors to choose from, scouts, mood, contracts; after that loans, set-piece takers, job offers, records.

## How it is checked

* Rules: tests that run without a screen (`tests/`), among them a hundred seasons: champions' points, goals a match, home wins, share of titles of the strongest club, wages against income, average age and rating of the world must stay where real football has them.
* Match: the C++ against the old JavaScript with the same dice, then 300 matches compared by numbers.
* Screens: a picture of every screen, looked at, on 2400 × 1176 and on a 16:9 phone.
* The app: built on GitHub from this branch only, under its own name (`com.cyberlord.proofpick.manager`), with its own key and its own download link. It never touches ProofPick's link.

## Not in it

Other people's phones, real money, betting, badges and faces of real players (the men are stock figures; hair and skin are chosen to fit), commentary, women's teams, managing a national team.
