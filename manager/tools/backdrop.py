"""Out of the three photographs of tools/backdrop.gd: ui/ground.webp (the stadium without anybody's colours) and data/ground.bin, a webp too
(how much of the first and, below it, of the second colour of a club belongs into every place).
The stands lie behind the men of the menus, so they are a little out of focus, as in front of a real lens: lamps become small discs.
    python3 tools/backdrop.py /tmp/x"""
import sys
from pathlib import Path
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent.parent
W, H = 1700, 800


def disc(r):
    n = int(np.ceil(r)) + 1
    y, x = np.mgrid[-n:n + 1, -n:n + 1]
    k = np.clip(r + .5 - np.hypot(x, y), 0, 1).astype(np.float32)
    return k / k.sum()


def photo(path, r):
    a = cv2.imread(path)[:, :, :3].astype(np.float32) / 255
    a = a ** 2.2
    lamp = np.clip((a.min(2) - .80) / .20, 0, 1)[:, :, None]  # a lamp is far brighter than white
    a = a * (1 + 5 * lamp)
    a = cv2.resize(a, (W, H), interpolation=cv2.INTER_AREA)
    if r > 0:
        a = cv2.filter2D(a, -1, disc(r), borderType=cv2.BORDER_REPLICATE)
    return np.clip(a, 0, 1) ** (1 / 2.2)


def write(name, r, size):
    base, one, two = (cv2.resize(photo(f'{sys.argv[1]}{k}.png', r), size, interpolation=cv2.INTER_AREA) for k in range(3))
    cv2.imwrite(str(HERE / f'ui/{name}.webp'), (base * 255 + .5).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, 90])
    plan = np.concatenate([np.clip(one - base, 0, 1).mean(2), np.clip(two - base, 0, 1).mean(2)])
    data = cv2.imencode('.webp', cv2.cvtColor((plan * 255 + .5).astype(np.uint8), cv2.COLOR_GRAY2BGR), [cv2.IMWRITE_WEBP_QUALITY, 82])[1].tobytes()
    (HERE / f'data/{name}.bin').write_bytes(data)
    print(name, size, (HERE / f'ui/{name}.webp').stat().st_size // 1024, 'KB and', len(data) // 1024, 'KB')


if __name__ == '__main__':
    write('ground', 2.6, (W, H))
    write('ground_soft', 17, (W // 2, H // 2))  # far out of focus, behind the page before a match
