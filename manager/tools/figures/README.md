How the men are made (only needed to change them, not to build the app):

1. `people.py` (runs in Blender's Python) takes heads, bodies and kit from Microsoft Rocketbox (MIT) and writes one file per part.
2. `textures.py` paints out marks, marks what is hair, writes the pictures in `people/`.
3. `build_people.py` makes the cloth finer, closes the seams, measures the shade at every point, writes `people/*.bin`.
4. `moves.js` and `motion_bin.js` turn the recorded movements of the ProofPick simulator into `people/moves.bin` and `data/motion.bin`.
5. `../make_people.gd` and `../make_ground.gd` (run in the engine) store meshes and stadium as `.res`.
