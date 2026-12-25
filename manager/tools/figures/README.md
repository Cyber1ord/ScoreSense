How the men are made (only needed to change them, not to build the app):

1. `people.py` (runs in Blender's Python) takes heads, bodies and kit from Microsoft Rocketbox (MIT) and writes one file per part.
2. `textures.py` paints out marks, marks what is hair, writes the pictures in `people/`.
3. `build_people.py` makes the cloth finer, closes the seams, measures the shade at every point, writes `people/*.bin`.
4. `moves.js` and `motion_bin.js` turn the recorded movements of the ProofPick simulator into `people/moves.bin` and `data/motion.bin`.
5. `../make_people.gd` and `../make_ground.gd` (run in the engine) store meshes and stadium as `.res`.

The kit (folder `cloth`, works in /tmp/cloth): `bare.py` (Blender's Python) writes the bare body, `fall.py .0062` cuts shirt and shorts to it, `drape.cpp` lets them fall
(`g++ -O3 -march=native -ffast-math -fopenmp -o drape drape.cpp`, `./drape in.bin out2.bin bend=7e-7 mu=.25 settle=90 stretch=.0008 sub=24 shrink=1.03`),
`all.sh out2.bin` turns the result into the kit of the game: shape, folds, places on the cloth in metres. `heads.sh 1 1` makes pictures and shapes of all heads.
