"""Trees, roofs and a few lit windows for behind the low stands: ground/town.png.  python3 tools/make_town.py"""
import math, random, cairocffi as cairo
W, H = 2048, 256; s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s); r = random.Random(4)
def tree(x, y, w, h, g):
    c.set_source_rgb(*g)
    for _ in range(26):
        a = r.uniform(0, 6.28); k = r.random() ** .5; c.arc((x + math.cos(a) * w * .5 * k) % W, y - h * .55 + math.sin(a) * h * .42 * k, r.uniform(.14, .24) * w, 0, 7); c.fill()
    c.rectangle(x - 2, y - h * .4, 4, h * .4); c.fill()
def house(x, w, h, col, roof):
    c.set_source_rgb(*col); c.rectangle(x, H - h, w, h); c.fill(); c.set_source_rgb(*roof)
    if h < 110: c.move_to(x - 5, H - h); c.line_to(x + w * .5, H - h - w * .32); c.line_to(x + w + 5, H - h); c.close_path(); c.fill()
    for i in range(int(w // 15)):
        for j in range(int(h // 24)):
            lit = r.random() < .34; c.set_source_rgb(*((.98, .84, .52) if lit else (.20, .23, .27))); c.rectangle(x + 5 + i * 15, H - h + 8 + j * 24, 7, 11); c.fill()
for x in range(-40, W, 30): tree(x + r.uniform(-9, 9), H - r.uniform(44, 74), r.uniform(50, 86), r.uniform(56, 96), [(.20, .30, .18), (.24, .33, .19), (.17, .26, .18)][r.randrange(3)])
x = 0
while x < W - 60:
    w = r.choice([46, 60, 76, 40]); h = r.choice([62, 74, 84, 96, 130, 150]) if r.random() < .8 else 176; house(x, min(w, W - x), h, [(.56, .47, .42), (.62, .58, .52), (.45, .42, .42), (.52, .36, .31)][r.randrange(4)], (.27, .22, .22)); x += w + r.choice([4, 14, 60, 110])
for x in range(0, W, 26): tree(x + r.uniform(-9, 9), H + 4, r.uniform(38, 62), r.uniform(44, 74), [(.22, .33, .19), (.26, .36, .20), (.18, .28, .18)][r.randrange(3)])
s.write_to_png('ground/town.png')
