"""The small sounds of the pages, a song of the fans, their drums, and the quiet of an empty ground. All worked out here, nothing recorded.
python3 tools/make_ui_sounds.py sound      (needs numpy, scipy, ffmpeg)"""
import importlib.util, os, subprocess, sys
import numpy as np
from scipy.signal import butter, sosfilt
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = sys.argv[1]; SR = 32000; R = np.random.default_rng(5)
def filt(x, f, k): return sosfilt(butter(2, f, k, fs=SR, output='sos'), x)
def t_(s): return np.arange(int(s * SR)) / SR
def ping(f, s, d, a=.002, h=(1, .35, .12)): t = t_(s); return sum(w * np.sin(2 * np.pi * f * (k + 1) * t) for k, w in enumerate(h)) * np.minimum(1, t / a) * np.exp(-t / d)
def noise(s, lo, hi): return filt(filt(R.normal(0, 1, int(s * SR)), lo, 'hp'), hi, 'lp')
def at(n, *parts):
    y = np.zeros(int(n * SR))
    for a, x in parts: i = int(a * SR); m = min(len(x), len(y) - i); y[i:i + m] += x[:m]
    return y
def save(name, x, loud=.5, q=4):
    x = x / np.abs(x).max() * loud; p = f'{OUT}/{name}'; x.astype(np.float32).tofile(p + '.raw')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', p + '.raw', '-c:a', 'libvorbis', '-q:a', str(q), p + '.ogg'], check=True); os.remove(p + '.raw'); print(name, round(len(x) / SR, 2), 's', os.path.getsize(p + '.ogg') // 1024, 'KB')
click = lambda s=.012: noise(s, 1800, 9000) * np.exp(-t_(s) / .003)
def whoosh(s, up=True):
    t = t_(s); x = R.normal(0, 1, len(t)); y = np.zeros(len(t)); n = 256; f = np.linspace(500, 4200, len(t) // n + 1); f = f if up else f[::-1]; z = 0.; w = 0.
    for i in range(len(t)):
        g = 2 * np.sin(np.pi * f[i // n] / SR); z += g * w; h = x[i] - z - .7 * w; w += g * h; y[i] = w
    return y * np.sin(np.pi * t / s) ** 1.6
save('ui_tap', at(.10, (0, click() * .8), (0, ping(1480, .09, .016)), (.004, ping(2220, .09, .012) * .5)), .42)
save('ui_back', at(.16, (0, click() * .5), (0, ping(1240, .09, .02)), (.045, ping(830, .11, .028))), .40)
save('ui_page', at(.30, (0, whoosh(.24) * .9), (.10, ping(988, .15, .035) * .5), (.10, ping(1480, .15, .03) * .3)), .34)
save('ui_yes', at(.50, (0, click() * .5), (0, ping(784, .3, .07)), (.075, ping(1175, .4, .11)), (.075, ping(1568, .4, .09) * .4)), .46)
save('ui_no', at(.26, (0, ping(262, .12, .05, h=(1, .5, .3))), (.09, ping(208, .16, .06, h=(1, .5, .3)))), .42)
save('ui_pick', at(.10, (0, ping(620, .08, .02)), (.015, ping(930, .08, .02) * .7)), .36)
save('ui_drop', at(.14, (0, click(.02)), (0, ping(190, .12, .03, h=(1, .4, .1))), (.01, ping(740, .08, .015) * .4)), .44)
save('ui_switch', at(.09, (0, click() * .9), (.028, click() * .6), (0, ping(1760, .05, .008) * .4)), .34)
save('ui_skill', at(.85, *[(k * .055, ping(f, .6, .16, h=(1, .25, .1)) * (.6 + .1 * k)) for k, f in enumerate((880, 1109, 1319, 1760))], (0, whoosh(.3) * .5)), .40)
save('ui_level', at(1.3, *[(k * .09, ping(f, .9, .28, h=(1, .4, .2))) for k, f in enumerate((523, 659, 784, 1047, 1319))], (.36, noise(.8, 5000, 12000) * np.exp(-t_(.8) / .2) * .3)), .50)
# the fans: their own little song on o, forty voices from seven, with clapping, and big drums
argv = sys.argv; sys.argv = ['x', '/tmp/none']; spec = importlib.util.spec_from_file_location('ms', HERE + '/make_sounds.py'); src = open(HERE + '/make_sounds.py').read().split("if __name__")[0]; cut = src.rfind('\nsave('); ns = {}
body = src if cut < 0 else src[:src.find('\nsave(')]
exec(compile(body, 'ms', 'exec'), ns); sys.argv = argv
sing, many, place, smooth, V = ns['sing'], ns['many'], ns['place'], ns['smooth'], ns['VOWEL']
beat = .52; tune = [(0, 0, 1.5), (1.5, 2, .5), (2, 4, 1), (3, 2, 1), (4, 0, 1.5), (5.5, -3, .5), (6, -1, 2), (8, 0, 1.5), (9.5, 2, .5), (10, 4, 1), (11, 7, 1), (12, 5, 1), (13, 4, 1), (14, 2, 2)]
def voice(base):
    n = int(17.4 * beat * SR); f0 = np.full(n, float(base)); g = np.zeros(n); late = R.uniform(0, .05)
    for a, p, l in tune:
        i, j = int((a * beat + late) * SR), int(((a + l * .92) * beat + late) * SR); f0[i:int((a + l) * beat * SR) + int(late * SR)] = base * 2 ** (p / 12) * R.uniform(.988, 1.012); g[i:j] = 1
    f0 = smooth(f0, 70) * (1 + .010 * np.sin(2 * np.pi * R.uniform(4.6, 6) * np.arange(n) / SR + R.uniform(0, 6))); forms = [np.full(n, v * R.uniform(.95, 1.06)) for v in V['o']]
    return sing(f0, forms, smooth(g, 60), breath=.16)
stems = [voice(b) for b in (110, 110, 110, 110, 220, 110, 55 * 2)]; n = len(stems[0]); x = np.zeros(n)
for _ in range(46): s = stems[R.integers(len(stems))]; d = int(R.gamma(1.7, .022) * SR); x[d:] += np.interp(np.arange(n - d) * R.uniform(.992, 1.008), np.arange(n), s) * R.uniform(.3, 1)
save('chant', place(x, .62), .5, 2)
def drum(): t = t_(.5); return np.sin(2 * np.pi * np.cumsum(62 + 70 * np.exp(-t / .02)) / SR) * np.exp(-t / .13) + noise(.5, 80, 900) * np.exp(-t / .03) * .4
d = at(8.6, *[((b + s) * beat, drum() * v) for b in range(0, 16, 4) for s, v in ((0, 1), (1, .8), (1.5, .6), (2, 1), (3, .5))], *[((b + .5) * beat, noise(.06, 900, 5200) * np.exp(-t_(.06) / .012) * .5) for b in range(0, 16, 2)])
save('drums', place(d, .55), .5, 2)
# an evening at an empty ground: air, far away voices, now and then a flag that knocks on its pole
m = 24.0; air = noise(m, 90, 420) * (1 + .5 * np.sin(2 * np.pi * t_(m) / 12)) + noise(m, 700, 2600) * .10 * (1 + .6 * np.sin(2 * np.pi * t_(m) / 8 + 1)); y = air / air.std() * .10
for a in (3.1, 3.9, 11.4, 12.0, 12.9, 19.7, 20.3): y += at(m, (a, ping(R.uniform(1900, 2300), .5, .07, h=(1, .6, .5)) * .035))
k = int(1.5 * SR); y[:k] = y[:k] * np.linspace(0, 1, k) + y[-k:] * np.linspace(1, 0, k); save('evening', y[:-k], .28, 1)
