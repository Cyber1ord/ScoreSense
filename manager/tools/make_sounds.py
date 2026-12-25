"""The sounds of a match, made from nothing: hundreds of voices that babble, roar and groan in a big stadium, clapping hands, whistle, ball.
python3 manager/tools/make_sounds.py manager/sound      (needs numpy, scipy, ffmpeg)"""
import os, subprocess, sys
import numpy as np
from scipy.signal import fftconvolve, butter, sosfilt
SR = 32000
R = np.random.default_rng(11)
VOWEL = {'a': (760, 1250, 2550), 'e': (520, 1850, 2550), 'o': (470, 860, 2450), 'u': (330, 780, 2300), 'i': (300, 2200, 2950), 'E': (640, 1700, 2500)}   # where the mouth lets the voice through
WIDTH = (95, 120, 190); LOUD = (1.0, .55, .22)


def curve(f, form):
    g = sum(l / (1 + ((f - c) / w) ** 2) for c, w, l in zip(form, WIDTH, LOUD)); return g + .015


def sing(f0, forms, gain, breath=.12):
    """one voice: f0 = its pitch, forms = [three rows], gain, all sample by sample. Harmonics up to 5 kHz, each as strong as the mouth lets it through"""
    n = len(f0); ph = 2 * np.pi * np.cumsum(f0) / SR; out = np.zeros(n); top = int(5000 / f0.mean()); jitter = np.cumsum(R.normal(0, .0025, n)); step = 64
    for k in range(1, min(top, 34)):
        f = f0[::step] * k; g = curve(f, [forms[j][::step] for j in range(3)]) / k ** .62; g = np.repeat(g, step)[:n]; out += g * np.sin(k * (ph + jitter * .5) + R.uniform(0, 6.28))
    hiss = R.normal(0, 1, n); hiss = np.diff(hiss, prepend=0) * .5; return (out + breath * hiss * np.repeat(curve(np.full(len(f0[::step]), 1500.), [forms[j][::step] for j in range(3)]), step)[:n] * 3) * gain


def smooth(x, ms):
    k = max(1, int(SR * ms / 1000)); w = np.hanning(k + 2)[1:-1]; return np.convolve(x, w / w.sum(), 'same')


def babble(sec, base):
    """somebody talks: syllables with a pitch of their own, and pauses"""
    n = int(sec * SR); f0 = np.full(n, float(base)); forms = np.zeros((3, n)); gain = np.zeros(n); t = 0
    while t < n:
        d = int(SR * R.uniform(.11, .30)); v = VOWEL['aeouiE'[R.integers(6)]]; f0[t:t + d] = base * R.uniform(.86, 1.35); forms[:, t:t + d] = np.array(v)[:, None]; gain[t:t + d] = R.uniform(.45, 1); e = t + d
        if R.random() < .16: gap = int(SR * R.uniform(.15, .9)); f0[e:e + gap] = base; forms[:, e:e + gap] = np.array(v)[:, None]; e += gap
        t = e
    return sing(smooth(f0, 60), [smooth(f, 45) for f in forms], smooth(gain, 40))


def shout(sec, base, vowels, pitch, loud):
    """one long call. vowels = [(when, which)], pitch and loud = curves over the time as [(when, value)]"""
    n = int(sec * SR); t = np.arange(n) / SR; late = R.gamma(2., .05); f = base * np.interp(t - late, *zip(*pitch)) * (1 + .012 * np.sin(2 * np.pi * R.uniform(4, 7) * t + R.uniform(0, 6))); g = np.interp(t - late, *zip(*loud), left=0) * R.uniform(.6, 1.2)
    F = [np.interp(t - late, [w for w, _ in vowels], [VOWEL[v][k] for _, v in vowels]) * R.uniform(.93, 1.08) for k in range(3)]; return sing(f, F, smooth(g, 30), breath=.22)


def many(stems, count, n, loop):
    """a crowd from a few voices: each one again and again, a little higher or lower, sooner or later, nearer or further"""
    out = np.zeros(n)
    for _ in range(count):
        s = stems[R.integers(len(stems))]; q = R.uniform(.88, 1.14); far = R.uniform(0, 1); a = .25 + .75 * (1 - far) ** 2; x = np.arange(n) * q
        if loop: y = np.interp(x + R.uniform(0, len(s)), np.arange(len(s) + 1), np.r_[s, s[0]], period=len(s))
        else: y = np.interp(x - R.gamma(1.6, .035) * SR, np.arange(len(s)), s, left=0, right=0)
        out += a * y
    return out


def place(x, wet=.5, loop=False, long_=1.9):
    """the stadium: the sound comes back from everywhere, the high notes get lost on the way"""
    m = int(SR * long_); t = np.arange(m) / SR; ir = R.normal(0, 1, m) * np.exp(-6.2 * t / long_) * (1 - np.exp(-t / .012)); ir = sosfilt(butter(1, 2300, 'low', fs=SR, output='sos'), ir); ir = sosfilt(butter(1, 180, 'high', fs=SR, output='sos'), ir); ir /= np.sqrt((ir ** 2).sum())
    if loop: k = np.r_[x[-m:], x]; r = fftconvolve(k, ir)[m:m + len(x)]
    else: r = fftconvolve(np.r_[x, np.zeros(m)], ir)
    x = x if loop else np.r_[x, np.zeros(m)]; return x * (1 - wet) + r[:len(x)] * wet


def colour(x, low, high):
    x = sosfilt(butter(2, low, 'high', fs=SR, output='sos'), x); return sosfilt(butter(1, high, 'low', fs=SR, output='sos'), x)


def write(name, x, peak=.9, q=4):
    x = x / np.abs(x).max() * peak; raw = (np.clip(x, -1, 1) * 32767).astype('<i2').tobytes(); f = os.path.join(sys.argv[1], name + '.ogg')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 's16le', '-ar', str(SR), '-ac', '1', '-i', '-', '-c:a', 'libvorbis', '-q:a', str(q), f], input=raw, check=True); print(name, '%.1f s' % (len(x) / SR), os.path.getsize(f) // 1024, 'KB')


def fade(x, a=.01, b=.3):
    n = len(x); e = np.ones(n); i, j = int(a * SR), int(b * SR); e[:i] = np.linspace(0, 1, i); e[-j:] *= np.linspace(1, 0, j) ** 1.5; return x * e


def crowd():
    sec = 21; n = int(sec * SR); stems = [babble(sec, R.uniform(95, 175) if R.random() < .72 else R.uniform(180, 260)) for _ in range(26)]
    x = many(stems, 520, n, True); t = np.arange(n) / n * 2 * np.pi; swell = 1 + .16 * np.sin(t * 3 + 1) + .11 * np.sin(t * 7 + 2) + .07 * np.sin(t * 13); x = place(x * swell, .62, True); noise = R.normal(0, 1, n); air = colour(np.r_[noise, noise], 250, 900)[n:]; write('crowd', colour(np.r_[x, x], 130, 3400)[n:] / x.std() + .35 * air / air.std(), .8)


def calls():
    up = [shout(5.4, R.uniform(120, 200) if R.random() < .75 else R.uniform(210, 300), [(0, 'E'), (.25, 'a'), (5, 'a')], [(0, .8), (.25, 1.35), (1.2, 1.5), (3, 1.25), (5, 1.0)], [(0, 0), (.12, .8), (.5, 1), (2.2, .8), (4.2, .25), (5.3, 0)]) for _ in range(34)]
    x = many(up, 620, int(5.8 * SR), False); n = len(x); hiss = colour(R.normal(0, 1, n), 700, 3000) * np.interp(np.arange(n) / SR, [0, .3, 2, 5.5], [0, 1, .7, 0]); write('goal', fade(place(x / x.std() + .5 * hiss / hiss.std(), .5), .02, 1.4))
    oh = [shout(2.3, R.uniform(115, 190) if R.random() < .75 else R.uniform(200, 280), [(0, 'o'), (.6, 'o'), (2, 'u')], [(0, 1.05), (.25, 1.32), (1.0, 1.0), (2.2, .78)], [(0, 0), (.16, .9), (.5, 1), (1.3, .5), (2.2, 0)]) for _ in range(26)]
    write('ooh', fade(place(many(oh, 420, int(2.5 * SR), False), .55), .02, 1.2), .75)
    boo = [shout(3.0, R.uniform(95, 160), [(0, 'u'), (.4, 'u'), (3, 'u')], [(0, 1.0), (.4, 1.08), (3, .92)], [(0, 0), (.4, .8), (1.6, 1), (3, 0)]) for _ in range(20)]
    write('boo', fade(place(many(boo, 300, int(3.2 * SR), False), .55), .05, 1.2), .6)


def claps():
    """clap, clap, clap-clap-clap, twice"""
    beat = .46; when = [0, 1, 2, 2.5, 3, 4, 5, 6, 6.5, 7]; n = int((8 * beat + .6) * SR); x = np.zeros(n)
    for _ in range(260):
        own = R.normal(0, .022); hand = colour(R.normal(0, 1, int(.05 * SR)) * np.exp(-np.arange(int(.05 * SR)) / SR / R.uniform(.004, .009)), R.uniform(500, 1100), R.uniform(1800, 3200)); a = R.uniform(.2, 1)
        for w in when:
            i = int(max(0, (w * beat + own + R.normal(0, .008) + .05)) * SR); x[i:i + len(hand)] += a * hand[:max(0, n - i)][:len(hand)]
    write('claps', fade(place(x, .45), .005, .8), .6)


def small():
    def whistle(sec):
        t = np.arange(int(sec * SR)) / SR; pea = .5 + .5 * np.sign(np.sin(2 * np.pi * 34 * t + 2 * np.sin(5 * t))); pea = smooth(pea, 9); f = 2790 + 120 * pea + 25 * np.sin(2 * np.pi * 6 * t); ph = 2 * np.pi * np.cumsum(f) / SR
        x = (np.sin(ph) + .35 * np.sin(ph * 1.052 + 1) + .12 * np.sin(2 * ph)) * (.45 + .55 * pea) + .10 * colour(R.normal(0, 1, len(t)), 2000, 6000); return fade(x * np.minimum(1, t / .018), .004, .05)
    write('whistle', place(whistle(.42), .28, long_=1.2), .5); write('whistle_long', place(whistle(1.05), .28, long_=1.2), .5)
    def ball(f0, f1, sec, hard):
        t = np.arange(int(sec * SR)) / SR; f = f1 + (f0 - f1) * np.exp(-t / .018); x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (.034 + .02 * hard)); n = colour(R.normal(0, 1, len(t)), 400, 2600) * np.exp(-t / .006); return x + (.25 + .5 * hard) * n / n.std() * .18
    write('kick', place(fade(ball(210, 82, .16, .3), .0005, .05), .12, long_=.5), .5); write('shot', place(fade(ball(300, 74, .24, 1.), .0005, .08), .16, long_=.6), .85)
    t = np.arange(int(.5 * SR)) / SR; net = colour(R.normal(0, 1, len(t)), 1200, 5200) * np.exp(-t / .09) * (1 - np.exp(-t / .012)); write('net', fade(net, .002, .2), .4)


def post():
    """the ball hits the frame of the goal: a hollow tube rings"""
    t = np.arange(int(.9 * SR)) / SR; x = sum(a * np.sin(2 * np.pi * f * t + k) * np.exp(-t / d) for k, (f, a, d) in enumerate(((392, 1, .20), (1046, .62, .15), (1985, .30, .10), (3120, .14, .06), (212, .8, .05))))
    n = colour(np.random.default_rng(3).normal(0, 1, len(t)), 500, 3200) * np.exp(-t / .005); write('post', place(fade(x + .5 * n / n.std() * .2, .0005, .3), .2, long_=.9), .8)


if __name__ == '__main__':
    os.makedirs(sys.argv[1], exist_ok=True)
    if len(sys.argv) > 2: [globals()[k]() for k in sys.argv[2:]]          # only these
    else: crowd(); calls(); claps(); small(); post()
