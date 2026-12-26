"""Twenty-four plain signs for the crests of the clubs, all drawn here. No club's own badge is copied: which sign a club gets is worked out from its number.
python3 tools/make_crests.py ui/icons"""
import math, sys
from pathlib import Path
out = Path(sys.argv[1]); P = lambda *a: 'M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in a) + 'Z'
def ring(n, r1, r2, a0=-90): return P(*[(12 + (r1 if k % 2 == 0 else r2) * math.cos(math.radians(a0 + k * 180 / n)), 12 + (r1 if k % 2 == 0 else r2) * math.sin(math.radians(a0 + k * 180 / n))) for k in range(2 * n)])
def disc(x, y, r): return f'M{x - r} {y}a{r} {r} 0 1 0 {2 * r} 0a{r} {r} 0 1 0 {-2 * r} 0z'
S = {
 'star': ring(5, 11, 4.4), 'sun': ring(12, 11, 7.2), 'compass': ring(4, 11.5, 3.2), 'crown': 'M2 7l5 5 5-8 5 8 5-5-2 13H4z', 'tower': 'M5 3h3v3h2.500V3h3v3H16V3h3v7l-2 2v9h-3.500v-5a1.500 1.500 0 0 0-3 0v5H7v-9l-2-2z',
 'peaks': 'M1 20L8.500 6l4 6.500L15 9l8 11z', 'wave': 'M1 9c3-4 6-4 9 0s6 4 13-1v4c-6 5-10 5-13 1s-6-4-9 0zM1 16c3-4 6-4 9 0s6 4 13-1v4c-6 5-10 5-13 1s-6-4-9 0z', 'oak': 'M12 2c4 0 7 2.500 7 6 2 1 3 5-1 7-1.500.8-3.500.8-4.500.3V22h-3v-6.700c-1 .5-3 .5-4.500-.3-4-2-3-6-1-7 0-3.500 3-6 7-6z',
 'anchor': 'M12 1.500a2.800 2.800 0 0 1 1.500 5.200V9H17v2.500h-3.500v7.700c2.500-.5 4.300-2.200 5-4.400L16.500 14l5-2.500.7 5.500-1.700-.7C19 20 15.500 22.500 12 22.500S5 20 3.500 16.300L1.800 17l.7-5.500 5 2.500-2 .8c.7 2.200 2.500 3.900 5 4.400v-7.700H7V9h3.500V6.700A2.800 2.800 0 0 1 12 1.500z',
 'key': 'M12 1a5 5 0 0 1 1.700 9.700V14H17v3h-3.300v2H17v3h-6.700V10.700A5 5 0 0 1 12 1zm0 3a2 2 0 1 0 0 4 2 2 0 0 0 0-4z', 'flame': 'M12 1c1 5 7 7 7 13a7 7 0 0 1-14 0c0-3 1.500-5 3-6 0 2 1 3 2 3 1-3 0-6 2-10z', 'bolt': 'M14 1L4 14h6l-2 9 12-14h-7z',
 'leaf': 'M21 2c1 11-4 17-12 17-1.500 0-2.500 2-3 3.500L3.500 21C4 18 5 16.500 6 15 3 7 11 3 21 2z', 'moon': 'M16 2a10.500 10.500 0 1 0 6 14A9 9 0 0 1 16 2z', 'gem': 'M6 3h12l5 7-11 12L1 10z', 'bell': 'M12 1.500a2 2 0 0 1 2 2c3 1 4.500 3.500 4.500 7V16l2.500 3H3l2.500-3v-5.500c0-3.500 1.500-6 4.500-7a2 2 0 0 1 2-2zM9 20h6a3 3 0 0 1-6 0z',
 'bridge': 'M1 6h22v3h-1v11h-3v-5a7 7 0 0 0-14 0v5H2V9H1z', 'ship': 'M11 1.500h2V4l7 8h-7v2h9l-3 7H5l-3-7h9v-2H4l7-8z', 'wing': 'M2 4c8 0 12 1 20-1-1 4-3 6-6 7 2 0 3 0 4-.5-1 4-4 5.500-7 6 1.500.3 2 .2 3 0-2 4-6 5.500-9 5 1-4 0-7-5-16.500z', 'hammer': 'M5 3h12l3 3v5h-6v11h-4V11H5z',
 'rose': ''.join(disc(12 + 5.6 * math.cos(math.radians(a)), 12 + 5.6 * math.sin(math.radians(a)), 4.6) for a in range(-90, 270, 72)), 'wheel': disc(12, 12, 11) + 'M12 4.500a7.500 7.500 0 1 1 0 15 7.500 7.500 0 0 1 0-15zM10.800 4h2.400v16h-2.400zM4 10.800h16v2.400H4z', 'arrows': 'M12 1l5 6h-3.300v10H17l-5 6-5-6h3.300V7H7z', 'drop': 'M12 1c4 6 7 9.500 7 14a7 7 0 0 1-14 0c0-4.500 3-8 7-14z'}
for n, d in S.items(): (out / f'crest_{n}.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill-rule="{"evenodd" if n in ("key", "wheel") else "nonzero"}" d="{d}" fill="#fff"/></svg>')
print(len(S), list(S))
