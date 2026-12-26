"""Rain on a stadium roof: twelve seconds that go round without a seam.  python3 tools/make_rain.py"""
import numpy as np, subprocess
R = 24000; n = R * 12; r = np.random.default_rng(3); f = np.fft.rfftfreq(n, 1 / R); s = np.fft.rfft(r.normal(size=n)); x = np.fft.irfft(s * (f / 900) ** .4 / (1 + (f / 5200) ** 4) / (1 + (90 / np.maximum(f, 1)) ** 4), n)
t = np.arange(n) / R; x /= x.std(); x *= 1 + .10 * np.sin(2 * np.pi * t * 2 / 12) + .06 * np.sin(2 * np.pi * t * 5 / 12 + 1)
for _ in range(900):                                                         # single drops that are nearer
    a = r.integers(0, n); m = r.integers(60, 200); q = np.exp(-np.arange(m) / (m / 5)) * np.sin(2 * np.pi * r.uniform(1800, 5200) * np.arange(m) / R) * r.uniform(.6, 2.4); x[(a + np.arange(m)) % n] += q
x = (x / np.abs(x).max() * .8 * 32767).astype('<i2')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', str(R), '-ac', '1', '-i', '-', '-c:a', 'libvorbis', '-q:a', '2', 'sound/rain.ogg'], input=x.tobytes(), check=True)
