"""raw pictures (PNG) -> what the app carries (WebP). In the head pictures the fourth channel says how much hair there is. It is kept above a quarter everywhere, because
picture programs like to throw away the colour of dots that are fully see-through."""
import glob, os, sys
import numpy as np
from PIL import Image
R = '/home/claude/match-simulator-src/godot/raw/'; O = '/home/claude/sports-prediction-app/manager/people/'
for f in sorted(glob.glob(R + '*.png')):
    n = os.path.basename(f)[:-4]; i = Image.open(f)
    if n in ('digits', 'sponsor'): i.save(O + n + '.webp', 'WEBP', lossless=True); continue
    if n.startswith('h') and n.endswith('_c'): a = np.asarray(i).copy(); a[..., 3] = 64 + a[..., 3] * 191. / 255; i = Image.fromarray(a)
    i.save(O + n + '.webp', 'WEBP', quality=93 if n.endswith('_n') else 88, method=5, exact=True)
print(len(glob.glob(O + '*.webp')))
