# How the 3D match looks

Asked on 24 December 2026: "Can the visual be improved?"

## What was wrong
The grass was a smooth green sheet, the crowd a painted pattern, the stands had gaps and bare walls, and one hard light came from one side. The players were fine, so the ground around them was rebuilt.

## What it is now
A night match under floodlights.

- **Grass** (`grass.webp`, `tuft.png`): blades drawn once and repeated, two sizes on top of each other so that the pattern does not show. Mown bands look light or dark depending on where the camera stands. Worn in front of the goals. In pictures from close to the ground 13,000 small strips of grass stand up around the camera.
- **People** (`crowd.webp`): about 22,000 flat pictures that always turn to the camera. Sixteen men in six poses, photographed from our own stock figures, never real people. The clothes get their colour when they are drawn. The side that scores jumps, the visitors have the far right corner.
- **Stadium**: two tiers with stairs and ways out, glass boxes, banners and flags in the club colours, a roof with lamps, two big screens with the score, light boards that flash after a goal.
- **Light**: one lamp throws the worked-out shadow, the other three leave a long soft patch under each man.
- **Cameras**: a flight over the ground opens the first match and closes every match. The scorer is seen from lower and closer, with the stands behind him. The corner camera always shows the whole taker.

## Rules kept
- Nothing here decides anything about the match. The ground has its own dice.
- No club badges, no real faces, no real adverts: only ProofPick, "18+ Play responsibly" and the names of the two clubs.
- A slower phone gives things up in this order: standing grass, sharpness, worked-out shadows and half the crowd, sharpness again (`care()` in page.js).

## How it is checked
`tests/sim_view.js` follows whole matches with every camera without drawing: nobody stands on the grass or in front of the lens, and the ball, the scorer and the taker are in the picture.

## Where the pictures come from
Made on 24 December 2026 with small scripts that are kept with the sources of the movements, not in the app: supporters photographed in a browser from `players.bin`, grass drawn in Python.
