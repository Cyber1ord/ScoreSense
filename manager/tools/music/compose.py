"""Writes the three songs for the menus: own notes, instruments from the FluidR3 library (MIT), drums and basses worked out here.
python3 compose.py OUTDIR      needs fluidsynth, FluidR3_GM.sf2, mido, scipy, ffmpeg"""
import os, subprocess, sys
import mido, numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
R = 44100; SF = '/usr/share/sounds/sf2/FluidR3_GM.sf2'; OUT = sys.argv[1]; TMP = OUT + '/tmp'; os.makedirs(TMP, exist_ok=True)
rng = np.random.default_rng(7)


class Song:
    def __init__(s, name, bpm, bars, swing=0.0):
        s.name, s.bpm, s.bars, s.swing = name, bpm, bars, swing; s.beat = 60 / bpm; s.parts = {}; s.n = int((bars * 4 * s.beat + 4) * R); s.own = {}
    def t(s, bar, step):  # step in sixteenths; every second one comes a little late
        whole = int(np.floor(step)); return (bar * 4 + step / 4) * s.beat + (s.swing * s.beat / 4 if whole % 2 else 0)
    def note(s, part, prog, bar, step, pitch, long, vel=90, human=.006):
        s.parts.setdefault((part, prog), []).append((max(0, s.t(bar, step) + rng.normal(0, human)), pitch, long * s.beat / 4, int(np.clip(vel + rng.normal(0, 5), 20, 127))))
    def play(s, part):  # one instrument through the library
        k = [q for q in s.parts if q[0] == part][0]; drum = k[1] < 0; m = mido.MidiFile(ticks_per_beat=960); tr = mido.MidiTrack(); m.tracks.append(tr)
        tr.append(mido.MetaMessage('set_tempo', tempo=mido.bpm2tempo(s.bpm))); ch = 9 if drum else 0; ev = []
        if not drum: tr.append(mido.Message('program_change', program=k[1], channel=0))
        for a, p, l, v in s.parts[k]: ev += [(a, 1, p, v), (a + l, 0, p, 0)]
        ev.sort(); at = 0
        for a, on, p, v in ev:
            x = int(round(a / s.beat * 960)); tr.append(mido.Message('note_on' if on else 'note_off', note=int(p), velocity=v if on else 0, channel=ch, time=max(0, x - at))); at = max(at, x)
        f = f'{TMP}/{s.name}_{part}'; m.save(f + '.mid')
        subprocess.run(['fluidsynth', '-ni', '-R', '0', '-C', '0', '-g', '.5', '-r', str(R), '-O', 'float', '-T', 'raw', '-F', f + '.raw', SF, f + '.mid'], check=True, capture_output=True)
        x = np.fromfile(f + '.raw', np.float32).reshape(-1, 2); y = np.zeros((s.n, 2)); n = min(len(x), s.n); y[:n] = x[:n]; return y
    def hits(s, sound, list_):
        y = np.zeros(s.n)
        for a, v in list_:
            i = int(a * R); n = min(len(sound), s.n - i); y[i:i + n] += sound[:n] * v
        return np.stack([y, y], 1)


def env(n, a, d): t = np.arange(n) / R; return np.minimum(1, t / a) * np.exp(-t / d)
def kick(f0=46, up=120, d=.16, long=.45):
    n = int(long * R); t = np.arange(n) / R; ph = 2 * np.pi * np.cumsum(f0 + up * np.exp(-t / .028)) / R; return np.sin(ph) * env(n, .001, d) + rng.normal(0, .25, n) * env(n, .0005, .004)
def clap():
    n = int(.3 * R); x = filt(rng.normal(0, 1, n), 1100, 'hp'); x = filt(x, 6500, 'lp'); e = sum(np.where(np.arange(n) >= int(k * R), np.exp(-np.maximum(0, np.arange(n) / R - k) / (.008 if k < .025 else .075)), 0) for k in (0, .011, .022, .031)); return x * e * .3
def hat(d=.03): n = int(.25 * R); return filt(rng.normal(0, 1, n), 7500, 'hp') * env(n, .001, d) * .5
def shaker(): n = int(.12 * R); return filt(filt(rng.normal(0, 1, n), 4200, 'hp'), 11000, 'lp') * np.exp(-((np.arange(n) / R - .03) / .02) ** 2) * .5
def filt(x, f, k): return sosfilt(butter(2, f, k, fs=R, output='sos'), x, axis=0)
def tone(s, notes, kind):  # basses and wide chords worked out here. notes: (bar, step, pitch, steps, loud)
    y = np.zeros((s.n, 2))
    for b, st, p, l, v in notes:
        a = s.t(b, st); n = int((l * s.beat / 4 + (.25 if kind == 'pad' else .06)) * R); i = int(a * R); n = min(n, s.n - i); t = np.arange(n) / R; f = 440 * 2 ** ((p - 69) / 12); end = l * s.beat / 4
        if kind == 'log':  # the wooden bass drum of the south: a tone that falls into its note, with a knock
            ph = 2 * np.pi * np.cumsum(f * (1 + .5 * np.exp(-t / .018))) / R; x = np.tanh(1.8 * (np.sin(ph) + .35 * np.sin(2 * ph) * np.exp(-t / .09))) * np.exp(-t / (.32 + end * .5)) * np.minimum(1, t / .003); x = np.stack([x, x], 1)
        elif kind == 'bass':
            ph = 2 * np.pi * f * t; x = np.sin(ph) + .45 * np.sin(2 * ph) * np.exp(-t / .2) + .2 * np.sin(3 * ph) * np.exp(-t / .1); x = np.tanh(x) * np.minimum(1, t / .006); x = np.stack([x, x], 1)
        else:  # many saws side by side, a little out of tune
            x = np.zeros((n, 2))
            for k, c in enumerate((-11, -6, -2, 3, 7, 12)):
                g = f * 2 ** (c / 1200); w = 2 * ((g * t + rng.random()) % 1) - 1; pan = k / 5; x[:, 0] += w * np.cos(pan * np.pi / 2); x[:, 1] += w * np.sin(pan * np.pi / 2)
            x *= .16 * np.minimum(1, t / (.35 if l > 6 else .01))[:, None]
        x = x * np.clip((end + (.22 if kind == 'pad' else .03) - t) / (.22 if kind == 'pad' else .04), 0, 1)[:, None]; y[i:i + n] += x * v
    return y
def rooms(sec, bright=5000):
    n = int(sec * 1.6 * R); x = rng.normal(0, 1, (n, 2)) * np.exp(-np.arange(n) / R / (sec / 4))[:, None]; x = filt(filt(x, 250, 'hp'), bright, 'lp'); return x / np.sqrt((x ** 2).sum(0))
def duck(s, beats, much=.5, back=.22):  # everything else makes way for the kick
    g = np.ones(s.n); t = np.arange(int(.4 * R)) / R; e = 1 - much * np.exp(-t / back * 2.2) * np.minimum(1, t / .004)
    for a in beats:
        i = int(a * R); n = min(len(e), s.n - i); g[i:i + n] = np.minimum(g[i:i + n], e[:n])
    return g[:, None]
def level(x, db):  # as loud as asked, where it plays at all
    w = int(.4 * R); p = np.sqrt((x ** 2).mean(1)[:len(x) // w * w].reshape(-1, w).mean(1)); p = p[p > p.max() * .1]; return x * (10 ** (db / 20) / np.sqrt((p ** 2).mean()))
def pan(x, p): return x * np.array([np.cos((p + 1) * np.pi / 4), np.sin((p + 1) * np.pi / 4)]) * 1.41
def finish(s, dry, wet, sec):
    room = rooms(sec); r = np.stack([fftconvolve(wet[:, k], room[:, k])[:s.n] for k in (0, 1)], 1); x = dry + r; x = filt(x, 28, 'hp')
    w = int(.05 * R); e = np.sqrt(np.convolve((x ** 2).mean(1), np.ones(w) / w, 'same') + 1e-9); th = np.percentile(e, 70); g = np.where(e > th, (th / e) ** .4, 1); x *= g[:, None]; x *= 10 ** (-15.5 / 20) / np.sqrt((x ** 2).mean()); x = np.tanh(x * 1.05) / 1.05
    n = s.n; f = int(2.8 * R); x[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.5; x[:int(.02 * R)] *= np.linspace(0, 1, int(.02 * R))[:, None]; x = x / max(1, np.abs(x).max() / .95)
    x.astype(np.float32).tofile(f'{TMP}/{s.name}.f32'); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(R), '-ac', '2', '-i', f'{TMP}/{s.name}.f32', '-c:a', 'libvorbis', '-q:a', '3', f'{OUT}/{s.name}.ogg'], check=True); print(s.name, round(n / R), 's', os.path.getsize(f'{OUT}/{s.name}.ogg') // 1024, 'KB')


def first_whistle():  # an evening in Lagos: 106 beats, guitar, marimba, brass and the log drum
    s = Song('first_whistle', 106, 56, .10); C = [(45, [57, 60, 64, 67]), (41, [57, 60, 64, 65]), (48, [55, 60, 64, 67]), (43, [55, 59, 62, 67])]; D = [(41, [57, 60, 65, 69]), (43, [59, 62, 67, 71]), (45, [57, 60, 64, 69]), (45, [55, 60, 64, 69])]
    A = [[(0, 76, 3), (3, 74, 3), (6, 72, 2), (10, 69, 2), (12, 72, 4)], [(2, 72, 2), (4, 74, 2), (6, 76, 4), (12, 74, 2), (14, 72, 2)], [(0, 76, 3), (3, 79, 3), (6, 76, 2), (10, 74, 2), (12, 72, 4)], [(2, 74, 3), (6, 71, 3), (10, 67, 2), (12, 69, 4)]]
    B = [[(0, 81, 6), (6, 79, 2), (8, 77, 6)], [(0, 79, 6), (6, 77, 2), (8, 74, 8)], [(0, 76, 3), (3, 77, 3), (6, 79, 4), (10, 76, 2), (12, 72, 4)], [(0, 74, 3), (3, 76, 5), (10, 69, 2), (12, 67, 2), (14, 69, 2)]]
    kicks, claps, shak, hats, logs = [], [], [], [], []
    for b in range(56):
        part = 'in' if b < 4 else 'A' if b < 20 else 'B' if b < 28 else 'A2' if b < 36 else 'mid' if b < 40 else 'B2' if b < 48 else 'out'; q = b % 4; root, ch = (D if part[0] == 'B' else C)[q]
        for k, st in enumerate((0, 3, 6, 8, 11, 14)):  # the guitar walks up and down the chord
            s.note('guitar', 27, b, st, ch[[0, 2, 3, 1, 3, 2][k]] + (12 if k in (2, 4) else 0), 2.2, 76 + 14 * (st in (0, 6)))
        if part != 'in':
            for st in (3, 6, 11): [s.note('keys', 4, b, st, p, 1.6, 62) for p in ch]
        if part in ('A', 'A2') and b >= 8 or part == 'mid' or b < 4 and b >= 2:
            for st, p, l in A[q]: s.note('marimba', 12, b, st, p, l, 92)
        if part[0] == 'B':
            for st, p, l in B[q]: s.note('brass', 61, b, st, p - 12, l * .9, 84); s.note('flute', 73, b, st, p, l * .95, 78)
        if part in ('A2', 'B2'): [s.note('answer', 108, b, st, p + 12, 2, 80) for st, p in ((8, ch[3]), (9.5, ch[2]), (11, ch[1]), (14, ch[2]))]
        if part not in ('in', 'mid') or b == 3:
            for st, v in ((0, 1), (3, .55), (8, .9), (11, .7) if q % 2 else (10, .6)): kicks.append((s.t(b, st), v))
            for st, v in ((6, .9), (12, 1)): claps.append((s.t(b, st), v))
            for st, p, l, v in ((0, 0, 3, 1), (3, 0, 2, .7), (6, 12, 2, .6), (8, 0, 2, .9), (11, 7, 2, .75), (14, 12 if q == 3 else 0, 2, .7)): logs.append((b, st, root + p - 12 if root + p > 45 else root + p, l, v))
        for st in range(16): shak.append((s.t(b, st), [.9, .35, .6, .4][st % 4] * (1 if part != 'in' else .7)))
        for st, p, v in ((4, 37, 80), (7, 62, 66), (10, 63, 70), (12, 37, 74), (13, 64, 62), (15, 63, 60)):
            if part != 'in': s.note('drums', -1, b, st, p, 1, v)
        if b % 8 == 7: [s.note('drums', -1, b, 12 + k * .5, 63 + k % 2, 1, 60 + 6 * k) for k in range(8)]
    g = duck(s, [k[0] for k in kicks], .35); P = {k[0]: s.play(k[0]) for k in list(s.parts)}
    dry = level(s.hits(kick(), kicks), -17) + pan(level(s.hits(clap(), claps), -27), .1) + pan(level(s.hits(shaker(), shak), -35), -.35) + level(tone(s, logs, 'log'), -18) * g + level(P['drums'], -27)
    mel = pan(level(P['guitar'], -24), -.45) + pan(level(P['keys'], -28), .4) + pan(level(P['marimba'], -22), .15) + pan(level(P['brass'], -24), -.1) + pan(level(P['flute'], -26), .25) + pan(level(P['answer'], -29), .55); finish(s, dry + mel * g, mel * .32, 1.6)


def floodlights():  # the ground fills up: 122 beats, piano, strings and wide chords
    s = Song('floodlights', 122, 64); C = [(40, [59, 64, 67, 71]), (36, [60, 64, 67, 71]), (43, [59, 62, 67, 71]), (38, [57, 62, 66, 69])]
    M = [[(0, 71, 4), (4, 74, 4), (8, 76, 6), (14, 74, 2)], [(0, 71, 6), (6, 67, 2), (8, 69, 4), (12, 71, 4)], [(0, 74, 4), (4, 71, 4), (8, 79, 6), (14, 78, 2)], [(0, 74, 6), (6, 76, 2), (8, 69, 8)]]
    kicks, claps, hats, ohat, bass, pads = [], [], [], [], [], []
    for b in range(64):
        part = 'in' if b < 8 else 'A' if b < 16 else 'up' if b < 24 else 'drop' if b < 40 else 'calm' if b < 48 else 'drop2' if b < 60 else 'out'; q = b % 4; root, ch = C[q]; big = part.startswith('drop')
        for st in ((0, 3, 6, 10, 12) if part in ('A', 'up') or big else (0, 8)): [s.note('piano', 0, b, st, p, 2.4 if st else 3, 84 - 12 * (st % 4 != 0)) for p in ch]; s.note('piano', 0, b, st, root, 2.4, 70)
        if part in ('in', 'calm', 'up') or big:
            for p in ch[:3]: s.note('strings', 48, b, 0, p, 16, 62 if not big else 74, 0)
        for st in range(0, 16, 1 if part == 'up' and b >= 20 else 2):
            if part != 'in' and part != 'out': s.note('pluck', 46, b, st, ch[(st // 2 * 3) % 4] + 12, 1.6, 66 + (b - 16) * 2 * (part == 'up'))
        if big or part == 'calm' and b >= 44 or part == 'in' and b >= 4:
            for st, p, l in M[q]: s.note('lead' if big else 'bell', 81 if big else 11, b, st, p + (0 if big else 12), l * .92, 84); (s.note('lead2', 61, b, st, p - 12, l * .92, 80) if part == 'drop2' else None)
        if part == 'A' or big: [kicks.append((s.t(b, st), 1)) for st in (0, 4, 8, 12)]
        if part == 'up':
            for st in ((0, 4, 8, 12) if b < 20 else range(0, 16, 2) if b < 23 else range(16)): claps.append((s.t(b, st), .35 + .05 * (b - 16)))
            if b < 22: [kicks.append((s.t(b, st), .8)) for st in (0, 4, 8, 12)]
        if big or part == 'A': [claps.append((s.t(b, st), 1)) for st in (4, 12)]; [ohat.append((s.t(b, st), .8)) for st in (2, 6, 10, 14)]; [hats.append((s.t(b, st), .5)) for st in range(16)]
        if part == 'A' or big: [bass.append((b, st, root, 1.7, 1 if st % 4 else .75)) for st in ((2, 3, 6, 7, 10, 11, 14, 15) if big else (0, 6, 10))]
        if big: [pads.append((b, st, p + 12, l, .8)) for p in ch[:3] for st, l in ((0, 3), (3, 3), (6, 4), (10, 2), (12, 4))]
        elif part != 'A': [pads.append((b, 0, p, 16, .5)) for p in ch[:3]]
    g = duck(s, [k[0] for k in kicks], .62); P = {k[0]: s.play(k[0]) for k in list(s.parts)}
    dry = level(s.hits(kick(48, 150, .13, .32), kicks), -16) + level(s.hits(clap(), claps), -25) + pan(level(s.hits(hat(.018), hats), -37), .3) + pan(level(s.hits(hat(.07), ohat), -31), -.2) + level(tone(s, bass, 'bass'), -20) * g
    pd = filt(level(tone(s, pads, 'pad'), -25), 5200, 'lp')
    mel = level(P['piano'], -22) + level(P['strings'], -27) + pan(level(P['pluck'], -28), .4) + level(filt(P['lead'], 4200, 'lp'), -25) + level(P['lead2'], -27) + pan(level(P['bell'], -26), -.25) + pd; finish(s, dry + mel * g, mel * .42, 2.6)


def transfer_window():  # late in the office: 86 beats, electric piano, double bass, vibraphone
    s = Song('transfer_window', 86, 44, .30); C = [(39, [58, 62, 65, 67]), (38, [57, 60, 65, 69]), (43, [58, 62, 65, 69]), (36, [58, 62, 63, 67])]; D = [(44, [60, 63, 67, 70]), (46, [60, 62, 65, 68]), (43, [58, 62, 65, 69]), (36, [58, 63, 67, 74])]
    A = [[(2, 74, 2), (4, 77, 4), (10, 74, 2), (12, 72, 3)], [(0, 69, 6), (8, 72, 2), (10, 74, 4)], [(2, 77, 2), (4, 74, 4), (10, 70, 2), (12, 69, 3)], [(0, 67, 7), (10, 70, 2), (12, 72, 2), (14, 74, 2)]]
    B = [[(0, 79, 5), (6, 75, 2), (8, 72, 6)], [(0, 74, 3), (4, 77, 4), (10, 80, 4)], [(0, 77, 6), (8, 74, 3), (12, 70, 3)], [(0, 72, 8), (12, 67, 3)]]
    kicks, hats, brush = [], [], []
    for b in range(44):
        part = 'in' if b < 4 else 'A' if b < 20 else 'B' if b < 28 else 'A2' if b < 40 else 'out'; q = b % 4; root, ch = (D if part == 'B' else C)[q]
        for st, l, v in ((0, 5, 74), (6.5, 3, 58), (10, 5, 64)): [s.note('rhodes', 4, b, st + .06 * k, p, l, v, .004) for k, p in enumerate(ch)]
        if part != 'in':
            for st, p, l in ((0, 0, 3.5), (6, 7, 1.6), (8, 12 if q % 2 else 0, 3), (14, [11, 5, 7, 3][q], 1.8)): s.note('bass', 32, b, st, root + p if root + p < 52 else root + p - 12, l, 92)
            for st, v in ((0, 1), (7, .5), (10, .85)): kicks.append((s.t(b, st), v))
            for st in (4, 12): s.note('drums', -1, b, st, 37, 1, 78); brush.append((s.t(b, st), .8))
            for st in range(0, 16, 2): hats.append((s.t(b, st), .8 if st % 4 == 2 else .45))
        if part in ('A', 'A2') and b >= 8:
            for st, p, l in A[q]: s.note('vibes' if part == 'A' else 'gtr', 11 if part == 'A' else 26, b, st, p, l, 80)
        if part == 'B':
            for st, p, l in B[q]: s.note('vibes', 11, b, st, p, l, 84); s.note('strings', 49, b, st, p - 12, l, 60)
        if part == 'A2': [s.note('strings', 49, b, 0, p, 15, 52) for p in ch[:3]]
        if part == 'A2' and q % 2: [s.note('vibes', 11, b, st, p + 12, 2, 58) for st, p in ((8, ch[3]), (10, ch[2]), (13, ch[1]))]
    P = {k[0]: s.play(k[0]) for k in list(s.parts)}; g = duck(s, [k[0] for k in kicks], .22)
    dry = level(s.hits(kick(50, 60, .11, .3), kicks), -21) + pan(level(s.hits(hat(.022), hats), -39), .3) + pan(level(s.hits(clap(), brush), -35), -.1) + level(P['bass'], -20) + level(P['drums'], -30)
    mel = level(filt(P['rhodes'], 4500, 'lp'), -21) + pan(level(P['vibes'], -24), .25) + pan(level(P['gtr'], -23), -.25) + level(P['strings'], -30); finish(s, dry + mel * g, mel * .36, 2.0)


if __name__ == "__main__": first_whistle(); floodlights(); transfer_window()
