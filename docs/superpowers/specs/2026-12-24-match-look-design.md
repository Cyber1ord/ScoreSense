# How the 3D match looks

Asked on 24 December 2026: "Can the visual be improved?" The first round rebuilt the ground (build 131). The same evening: "Can the visual still be improved?" The second round is about the players, the cameras and the screen.

## What was wrong
The grass was a smooth green sheet, the crowd a painted pattern, the stands had gaps and bare walls, and one hard light came from one side. The players were fine, so the ground around them was rebuilt.

## What it is now
A night match under floodlights.

- **Grass** (`grass.webp`, `tuft.png`): blades drawn once and repeated, two sizes on top of each other so that the pattern does not show. Mown bands look light or dark depending on where the camera stands. Worn in front of the goals. In pictures from close to the ground 13,000 small strips of grass stand up around the camera.
- **People** (`crowd.webp`): about 22,000 flat pictures that always turn to the camera. Sixteen men in six poses, photographed from our own stock figures, never real people. The clothes get their colour when they are drawn. The side that scores jumps, the visitors have the far right corner.
- **Stadium**: two tiers with stairs and ways out, glass boxes, banners and flags in the club colours, a roof with lamps, two big screens with the score, light boards that flash after a goal.
- **Light**: one lamp throws the worked-out shadow, the other three leave a long soft patch under each man.
- **Cameras**: a flight over the ground opens the first match and closes every match. The scorer is seen from lower and closer, with the stands behind him. The corner camera always shows the whole taker.

## Second round: the players
- **Faces**: every head has a mouth inside and four expressions: shout, smile, sad, eyes shut. Each point of the face carries twelve small numbers that say how far it moves for them (`players.bin`), mixed when it is drawn (`mood` in players.js, `feel` in view.js). The side that scores shouts and smiles, the beaten side is sad and looks at the grass, whoever sprints breathes with his mouth open, everybody blinks.
- **Kits** (`strips.py`): 273 clubs and countries with shirt, sleeves, shorts, socks, edges and pattern, written down one line a club. All others wear the two colours of the shipped file. No badges and no sponsors but our own name. The shirt hangs over the shorts, the cloth has a woven pattern, and a striped shirt has a plain field for the number. Boots, winter sleeves, gloves and the captain's band differ from man to man. Two shirts that could be mistaken for each other never meet: the visitors change (`alike`, `_clash` in simulator.py).
- **Cameras**: the normal view stands at 17.5 metres and no longer at 24, so the crowd is behind the play. After a goal the scorer runs to the corner, then comes a cut to his face; the others gather behind him, so nobody stands in between. The corner camera stands inside the light boards. For a card the referee stops beside the man, and the lens closes in on both.
- **Screen**: in full screen the buttons leave after three seconds and a touch brings them back; that touch presses nothing. The goal sign is a slim bar in the corner where the small map was. The map shows only in the normal view.

## Rules kept
- Nothing here decides anything about the match. The ground has its own dice.
- No club badges, no real faces, no real adverts: only ProofPick, "18+ Play responsibly" and the names of the two clubs.
- A slower phone gives things up in this order: standing grass, sharpness, worked-out shadows and half the crowd, sharpness again (`care()` in page.js).

## How it is checked
`tests/sim_view.js` follows whole matches with every camera without drawing: nobody stands on the grass or in front of the lens, and the ball, the scorer and the taker are in the picture. In the close-up the face is turned to the camera, nobody stands before it, and the faces fit what has happened. `tests/test_simulator.py` holds the kits against each other: no two of them can be mixed up, and every number can be read.

## Where the pictures come from
Made on 24 December 2026 with small scripts that are kept with the sources of the movements, not in the app: supporters photographed in a browser from `players.bin`, grass drawn in Python. The faces come from the same free library as the figures (Microsoft Rocketbox, its facial shapes), thinned in Blender with the lips and lids left as they are.
