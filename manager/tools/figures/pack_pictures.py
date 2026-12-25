"""raw pictures (PNG) -> what the app carries (WebP). In the head pictures the fourth channel says how much hair there is. It is kept above a quarter everywhere, because
picture programs like to throw away the colour of dots that are fully see-through."""
import glob, os, sys
import numpy as np
from PIL import Image


def bare_neck(a):
    """below the photographed neck a dark band is painted (the shadow of a T-shirt). It becomes skin: the neck above it, mirrored, in the colour of the edge"""
    from scipy.ndimage import binary_closing, gaussian_filter, gaussian_filter1d, median_filter
    c = a[..., :3].astype(np.float32); S = len(c); s = S / 1024.; low = np.stack([gaussian_filter(c[..., k], 14 * s) for k in range(3)], -1); full = binary_closing(np.pad(c.max(-1) > 14, 20, constant_values=True), np.ones((21, 21)))[20:-20, 20:-20]                   # a black beard is not the end of the picture
    y0, y1 = int(460 * s), int(760 * s); end = np.array([(np.where(~full[y0:y1, x])[0][:1] + y0).tolist()[0] if (~full[y0:y1, x]).any() else y1 for x in range(S)]); end = median_filter(end, 31)
    x = np.arange(S); thick = (34 + 40 * np.exp(-((x - S / 2) / (170 * s)) ** 2)) * s; top = gaussian_filter1d(end - thick, 5 * s).astype(int); ref = np.stack([c[np.clip(top - int(16 * s), 0, S - 1) - j, x] for j in range(int(14 * s))]).mean(0); ref = np.stack([gaussian_filter1d(ref[:, k], 22 * s) for k in range(3)], -1)
    for i in range(S):
        for y in range(top[i] - int(12 * s), min(S, end[i] + int(3 * s))):
            m = max(0, 2 * (top[i] - int(12 * s)) - y); w = min(1., (y - top[i] + 12 * s) / (12 * s)); new = ref[i] * np.clip(c[m, i] / np.maximum(low[m, i], 8), .8, 1.2); a[y, i, :3] = np.clip(c[y, i] * (1 - w) + new * w, 0, 255)
    return a


R = '/home/claude/match-simulator-src/godot/raw/'; O = '/home/claude/sports-prediction-app/manager/people/'
only = sys.argv[1:]
for f in sorted(glob.glob(R + '*.png')):
    if only and os.path.basename(f)[:-4] not in only: continue
    n = os.path.basename(f)[:-4]; i = Image.open(f)
    if n in ('digits', 'sponsor'): i.save(O + n + '.webp', 'WEBP', lossless=True); continue
    if n.startswith('h') and n.endswith('_c'): a = bare_neck(np.asarray(i).copy()); a[..., 3] = 64 + a[..., 3] * 191. / 255; i = Image.fromarray(a)
    i.save(O + n + '.webp', 'WEBP', quality=93 if n.endswith('_n') else 88, method=5, exact=True)
print(len(glob.glob(O + '*.webp')))
