# The pictures of the men for the manager game: colour with a hair mask, relief with gloss, hair tufts. 24 heads, the bare skin, the cloth, the boots.
import cv2, numpy as np, sys, os
from PIL import Image
A = '/tmp/look/Microsoft-Rocketbox/Assets/Avatars/'
FACTS = []; OUT = '/home/claude/match-simulator-src/godot/raw/'
HEADS = [l.split() for l in open('/tmp/gd/want.txt') if l.strip()]
S = 1024
rd = lambda f, m='RGB', s=S: np.asarray(Image.open(f).convert(m).resize((s, s), Image.LANCZOS)).astype(np.float32)
st = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
u, v = np.meshgrid((np.arange(S) + .5) / S, 1 - (np.arange(S) + .5) / S)
box = lambda a, u0, u1, v0, v1: a[(u >= u0) & (u <= u1) & (v >= v0) & (v <= v1)]


def lab(c): return cv2.cvtColor((c / 255).astype(np.float32), cv2.COLOR_RGB2LAB)


def tex(f, c, kind):
    for ext in ('', '_acu'):
        p = f'{A}{f}/Textures/{c}_{kind}{ext}.tga'
        if os.path.exists(p): return p
    raise FileNotFoundError(p)


def save(a, name): Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(OUT + name, compress_level=6)


def clean(col, c):
    """one head was photographed in yellow light, one is a fireman with soot on his face"""
    if c == 'm024': col = np.clip(col * np.array([1.02, .955, 1.22]), 0, 255)
    if c == 'm102':                       # a band across his forehead: the same man was photographed twice, the other picture has none
        other = rd(tex('Adults/Male_Adult_12', 'm007', 'head_color')); w = st(.752, .772, v) * (1 - st(.86, .885, v)) * (1 - st(.105, .135, abs(u - .5))) * (other.max(-1) > 60) * (col.max(-1) > 45); w = cv2.GaussianBlur(w.astype(np.float32), (0, 0), 4)[..., None]; col = col * (1 - w) + other * w
    if c == 'm134':
        L = lab(col); inside = (((u - .5) / .19) ** 2 + ((v - .70) / .16) ** 2 < 1) & (v > .585); wide = cv2.GaussianBlur(L, (0, 0), 26); d = L[..., 0] - wide[..., 0]
        keep = np.zeros_like(d); 
        for x, y, a, b in ((.42, .725, .075, .045), (.58, .725, .075, .045), (.5, .66, .06, .07), (.5, .60, .10, .03)): keep = np.maximum(keep, 1 - st(.8, 1.25, ((u - x) / a) ** 2 + ((v - y) / b) ** 2))      # eyes, brows, nose and mouth stay
        w = cv2.GaussianBlur((inside * (1 - keep)).astype(np.float32), (0, 0), 6)[..., None] * .8; mid = np.median(L[inside & (keep < .1)], 0); fine = L - cv2.GaussianBlur(L, (0, 0), 3.5); even = cv2.GaussianBlur(L, (0, 0), 40) * .5 + mid * .5 + fine
        col = np.clip(cv2.cvtColor((L * (1 - w) + even * w).astype(np.float32), cv2.COLOR_LAB2RGB) * 255, 0, 255)
    return col


def eye(col):
    """the eyes were photographed with a window in them: it goes, the lamps of the stadium are drawn by the shader"""
    x0, y0, r = .2633 * S, .9323 * S, .0215 * S; yy, xx = np.mgrid[0:S, 0:S]; d = np.hypot(xx + .5 - x0, yy + .5 - y0) / r; g = col.max(-1); ring = (d > .5) & (d < .95); usual = np.median(g[ring])
    spot = (d < .93) & (g > max(usual * 1.45, 62)); spot = cv2.dilate(spot.astype(np.uint8), np.ones((3, 3), np.uint8)) & (d < .95).astype(np.uint8); a = col.astype(np.uint8); fixed = cv2.inpaint(a, spot, 3, cv2.INPAINT_TELEA).astype(np.float32)
    pupil = st(.36, .28, d)[..., None]; return fixed * (1 - pupil) + np.array([9., 8, 8]) * pupil * (d < 1)[..., None] + fixed * pupil * (d >= 1)[..., None]


def whole(m, c):
    """no holes in the hair: what is surrounded by hair is hair (fair hair has the colour of skin in places)"""
    from scipy.ndimage import binary_fill_holes, binary_closing
    k = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n)); on = (m > .45) & (v > .50); pad = np.pad(on, 60, mode='edge').astype(np.uint8); shut = cv2.morphologyEx(pad, cv2.MORPH_CLOSE, k(61 if c in ('m019', 'm021') else 31))[60:-60, 60:-60] > 0
    face = (((u - .5) / .165) ** 2 + ((v - .69) / .150) ** 2 < 1) | (((abs(u - .5) - .255) / .050) ** 2 + ((v - .63) / .090) ** 2 < 1); shut &= ~face & (v > .52); shut |= on; soft = cv2.GaussianBlur(shut.astype(np.float32), (0, 0), 3.)
    if c == 'm019': soft = cv2.GaussianBlur(st(.36, .64, cv2.GaussianBlur(shut.astype(np.float32), (0, 0), 13)).astype(np.float32), (0, 0), 6); return soft * (v > .50)                 # fair hair on fair skin: the line itself is drawn anew
    return np.maximum(m, soft * (v > .50))


def even_skin(col, m):
    """the light of the photograph goes out of the face: dark rings, bands and stains are evened, pores, brows, eyes and lips stay"""
    L = lab(col); skin = (1 - st(.05, .4, m)) * (v > .44) * (col.max(-1) > 16); inside = ((u - .5) / .215) ** 2 + ((v - .665) / .215) ** 2 < 1
    keep = np.zeros_like(m)
    for x, y, a, b in ((.42, .722, .062, .030), (.58, .722, .062, .030), (.42, .757, .078, .020), (.58, .757, .078, .020), (.5, .648, .042, .022), (.5, .597, .075, .026)): keep = np.maximum(keep, 1 - st(.75, 1.35, ((u - x) / a) ** 2 + ((v - y) / b) ** 2))      # eyes, brows, nostrils, mouth
    w = (skin * (1 - keep)).astype(np.float32); blur = lambda s: cv2.GaussianBlur(L * w[..., None], (0, 0), s) / np.maximum(cv2.GaussianBlur(w, (0, 0), s), .02)[..., None]
    low = blur(26); mid = np.median(L[(w > .9) & inside], 0); throat = np.median(L[(abs(u - .5) < .12) & (abs(v - .50) < .02)], 0); mid[1:] = mid[1:] * .55 + throat[1:] * .45; d = low - mid; pull = np.array([.52, .55, .55]); dark = np.clip(-d[..., :1] / 14, 0, 1); pull = np.concatenate([pull[0] + .22 * dark, np.full_like(dark, pull[1]), np.full_like(dark, pull[2])], -1)
    new = L - d * pull; f = cv2.GaussianBlur((w * inside).astype(np.float32), (0, 0), 10)[..., None]; out = L * (1 - f) + new * f
    return np.clip(cv2.cvtColor(out.astype(np.float32), cv2.COLOR_LAB2RGB) * 255, 0, 255)


def head(j, f, c):
    col = rd(tex(f, c, 'head_color')); nor = rd(tex(f, c, 'head_normal')); gl = rd(tex(f, c, 'head_specular'), 'L'); L = lab(col); col = eye(clean(col, c)); L = lab(col)
    skin = np.median(np.concatenate([box(L, .42, .58, .75, .81), box(L, .385, .43, .61, .66), box(L, .57, .615, .61, .66)]), 0); hair = np.median(box(L, .12, .30, .84, .92), 0); gap = np.linalg.norm(skin - hair)
    if c == 'sm021':                      # the soldier's collar becomes neck
        low = v < np.interp(u, [0, .06, .2, .5, .8, .95, 1], [.62, .575, .50, .455, .50, .60, .62]); neck = np.median(box(col, .42, .58, .47, .50), 0); keep = cv2.GaussianBlur((low & (v > .30)).astype(np.float32), (0, 0), 14)[..., None]; col = col * (1 - keep) + neck * keep; nor = nor * (1 - keep) + np.array([128, 128, 255.]) * keep
    # how much every dot is hair: nearer to the colour of the scalp than to that of the cheek. The eyes, brows and lips do not count
    d1 = np.linalg.norm(L - skin, axis=-1); d2 = np.linalg.norm(L - hair, axis=-1); m = st(.42, .60, d1 / (d1 + d2 + 1e-6)) * st(10, 22, gap)
    face = ((u - .5) / .150) ** 2 + ((v - .705) / .125) ** 2; m = m * st(.92, 1.10, face)
    ears = np.minimum(((u - .245) / .045) ** 2 + ((v - .63) / .085) ** 2, ((u - .755) / .045) ** 2 + ((v - .63) / .085) ** 2); m = m * st(.8, 1.2, ears) * st(.44, .52, v); m = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.6)
    beard = (v < .60) & (abs(u - .5) < .21); m = np.where(beard, m * (.28 if c in ('m176', 'm021', 'm134', 'm006', 'm152', 'm016') else 0), m)     # a beard is short, and only some have one
    m = np.where(beard, m, whole(m, c)); col = even_skin(col, m)
    save(np.dstack([col, m * 255]), f'h{j:02d}_c.png'); save(np.dstack([nor[..., 0], nor[..., 1], np.clip(gl * 2.1, 0, 255)]), f'h{j:02d}_n.png')
    if c in ('m300', 'm006', 'm014', 'm013', 'm008', 'm020', 'm024', 'm152'):
        t = np.asarray(Image.open(f'{A}{f}/Textures/{c}_opacity_color.tga').convert('RGBA').resize((S, S), Image.LANCZOS)).astype(np.float32); a = t[..., 3:] / 255; w = cv2.GaussianBlur(a, (0, 0), 9)[..., None] if a.ndim == 2 else cv2.GaussianBlur(a[..., 0], (0, 0), 9)[..., None]
        rgb = np.where(a > .5, t[..., :3], cv2.GaussianBlur(t[..., :3] * a, (0, 0), 9) / np.maximum(w, .02)); on = a > .5 if a.ndim == 2 else a[..., 0] > .5
        want, have = np.percentile(col[m > .7], 68, 0) * 1.15 if (m > .7).any() else rgb[on].mean(0), rgb[on].mean(0); rgb = np.clip(rgb * np.clip(want / np.maximum(have, 4), .8, 3.2), 0, 255); print('   tufts', c, have.round(), '->', want.round()); save(np.dstack([rgb, t[..., 3]]), f'h{j:02d}_o.png')
    nk = np.median(box(col, .44, .56, .47, .52), 0); lin = lambda x: (np.asarray(x, float) / 255) ** 2.2; q = np.mean([np.log(lin(np.median(box(col, *b), 0)) + 1e-4) for b in ((.37, .42, .56, .62), (.58, .63, .56, .62), (.44, .56, .80, .85))], 0); tone = np.exp(q) / lin([200, 141, 115]); grey = float(tone @ [.35, .5, .15]); tone = grey * (tone / grey) ** .55; FACTS.append({'code': c, 'tone': [round(float(x if x > 1 else x ** .78), 3) for x in tone], 'hair': [round(float(x)) for x in (np.median(col[m > .7], 0) if (m > .7).any() else [30, 25, 20])], 'much': round(float(m.mean()), 3), 'tufts': c in ('m300', 'm006', 'm014', 'm013', 'm008', 'm020', 'm024', 'm152')}); return [round(float(x)) for x in nk], round(float(gap), 1), round(float(m.mean()), 3)


def body():
    f = 'Professions/Sports_Male_01'; col = rd(tex(f, 'm021', 'body_color')); nor = rd(tex(f, 'm021', 'body_normal')); gl = rd(tex(f, 'm021', 'body_specular'), 'L')
    save(col, 'skin_c.png'); save(np.dstack([nor[..., 0], nor[..., 1], np.clip(gl * 2.1, 0, 255)]), 'skin_n.png'); print('arm', np.median(box(col, .08, .22, .2, .4), 0), 'leg', np.median(box(col, .08, .22, .6, .8), 0), 'gloss', np.percentile(gl, [50, 90, 99]))
    f = 'Professions/Sports_Male_02'; nor = rd(tex(f, 'm301', 'body_normal')); save(np.dstack([nor[..., 0], nor[..., 1], np.full((S, S), 255.)]), 'kit_n.png')
    big = 2048; c = rd(tex(f, 'm301', 'body_color'), s=big); n = rd(tex(f, 'm301', 'body_normal'), s=big); g = rd(tex(f, 'm301', 'body_specular'), 'L', big); y, x0, x1 = int(big * .725), int(big * .205), int(big * .795)
    cut = lambda a: cv2.resize(a[y:, x0:x1], (1024, 512), interpolation=cv2.INTER_AREA); gray = cv2.cvtColor(cut(c).astype(np.uint8), cv2.COLOR_RGB2GRAY); hide = np.zeros_like(gray)
    for x, y, a, b, dark in ((62, 335, 58, 70, 1), (215, 335, 58, 70, 1), (752, 335, 58, 70, 1), (905, 335, 58, 70, 1), (148, 412, 42, 24, 0), (838, 412, 42, 24, 0)): z = gray[y:y + b, x:x + a]; hide[y:y + b, x:x + a] = cv2.dilate(((z < 150) if dark else (z > 45)).astype(np.uint8) * 255, np.ones((5, 5), np.uint8))   # no maker's marks
    gray = cv2.inpaint(gray, hide, 5, cv2.INPAINT_TELEA); save(np.dstack([gray] * 3), 'boots_c.png'); q = cut(n); save(np.dstack([q[..., 0], q[..., 1], np.clip(cut(g) * 1.6 + 60, 0, 255)]), 'boots_n.png')
    # the figures 0 to 9 side by side: red = the figure, green = the figure with an edge
    from PIL import ImageFont, ImageDraw
    w, h = 1600, 256; a = Image.new('L', (w, h)); b = Image.new('L', (w, h)); ft = ImageFont.truetype('/tmp/mgr/archivo.ttf', 262); ft.set_variation_by_axes([800, 72])
    for i in range(10):
        for im, sw in ((a, 0), (b, 11)): ImageDraw.Draw(im).text((i * 160 + 80, h / 2 + 4), str(i), font=ft, fill=255, anchor='mm', stroke_width=sw, stroke_fill=255)
    Image.merge('RGB', (a, b, Image.new('L', (w, h)))).save(OUT + 'digits.png'); t = Image.new('L', (512, 128)); ft = ImageFont.truetype('/tmp/mgr/archivo.ttf', 104); ft.set_variation_by_axes([750, 88]); ImageDraw.Draw(t).text((256, 62), 'ProofPick', font=ft, fill=255, anchor='mm'); t.save(OUT + 'sponsor.png')


if __name__ == '__main__':
    import json
    body()
    for j, (f, c) in enumerate(HEADS): print(j, c, *head(j, f, c))
    json.dump(FACTS, open('/home/claude/sports-prediction-app/manager/people/heads.json', 'w'))
