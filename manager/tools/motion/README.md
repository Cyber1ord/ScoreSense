# Where the movements come from

`data/motion.bin` is made here, from free recordings (Carnegie Mellon's motion collection, and the figures of Microsoft Rocketbox, MIT).

1. `cmu.py` puts a recording on our figure. Subjects 75, 141 and 143 were filmed at 60 pictures a second, not 120: `grav.py` tells by how fast the men fall.
2. `cycles.py` cuts one clean double step out of every straight run; `anchors.py` gives all of them the same footfall and makes sprints out of runs; `runner.py` puts five ways of running together.
3. `kicks.py` lets a man kick in full stride, `jumps.py` makes headers from recorded jumps, `goes.py` lists the walks, starts, stops and turns, `hand.py` holds the dive and the sliding tackle made by hand.
4. `pack.py` writes the file.

The recordings themselves (`cmu2.npz`, `rb.npz`, 85 MB) are not in the repository.
