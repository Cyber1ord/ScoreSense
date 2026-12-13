"""ProofPick icon: a yellow ball marked with a bold check (the proof) inside a green ring, PROOF underneath, on dark gray. Drawn with Pillow."""
from PIL import Image, ImageDraw, ImageFont

DARK, GREEN, YELLOW = (28, 28, 28, 255), (31, 211, 110, 255), (255, 212, 0, 255)
FONTS = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"]
# everything below is on a 100 x 100 grid; the ball centre is (50, 42)
PENTAGON = [(0, -8), (7.6, -2.5), (4.7, 6.5), (-4.7, 6.5), (-7.6, -2.5)]
SPOKES = [((0, -8), (0, -22)), ((7.6, -2.5), (21, -7)), ((4.7, 6.5), (13, 18)), ((-4.7, 6.5), (-13, 18)), ((-7.6, -2.5), (-21, -7))]


def draw_icon(size=1024, rounded=True):
    big = size * 4
    k = big / 100
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle((0, 0, big - 1, big - 1), radius=22 * k, fill=DARK)
    else:
        d.rectangle((0, 0, big, big), fill=DARK)
    cx, cy = 50 * k, 42 * k
    d.ellipse((cx - 35 * k, cy - 35 * k, cx + 35 * k, cy + 35 * k), outline=GREEN, width=max(2, round(3.2 * k)))
    d.ellipse((cx - 23 * k, cy - 23 * k, cx + 23 * k, cy + 23 * k), fill=YELLOW)
    pt = lambda p: (cx + p[0] * k, cy + p[1] * k)
    # the proof: a bold check mark
    tick = [pt((-13, 1)), pt((-4, 10)), pt((14, -12))]
    d.line(tick, fill=DARK, width=round(7.5 * k), joint="curve")
    for x, y in (tick[0], tick[-1]):
        r = 3.75 * k
        d.ellipse((x - r, y - r, x + r, y + r), fill=DARK)
    font = None
    for name in FONTS:
        try:
            font = ImageFont.truetype(name, round(13 * k))
            break
        except OSError:
            continue
    d.text((50 * k, 91 * k), "PROOF", fill=GREEN, font=font or ImageFont.load_default(round(13 * k)), anchor="mm")
    return img.resize((size, size), Image.LANCZOS)
