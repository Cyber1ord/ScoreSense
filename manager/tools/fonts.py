"""The letters of the app: Archivo in the weights and widths of the screens, with the letters of all the names in the world file."""
import sys, os
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools.merge import Merger, Options
F = '/tmp/mgr/font/package/files/archivo-%s-standard-normal.woff2'; OUT = '/home/claude/sports-prediction-app/manager/ui/'
for name, wght, wdth in (('Regular', 500, 100), ('Semi', 650, 100), ('Bold', 720, 100), ('Head', 750, 78), ('Heavy', 800, 76), ('Slim', 560, 86)):
    parts = []
    for p in ('latin', 'latin-ext', 'vietnamese'):
        f = TTFont(F % p); f = instancer.instantiateVariableFont(f, {'wght': wght, 'wdth': wdth}, inplace=False); f.flavor = None
        for t in ('STAT', 'DSIG', 'HVAR', 'MVAR', 'avar', 'gasp'):
            if t in f: del f[t]
        q = f'/tmp/mgr/fonts/{p}.ttf'; f.save(q); parts.append(q)
    m = Merger(options=Options(drop_tables=['vhea', 'vmtx'])).merge(parts); 
    for r in m['name'].names:
        if r.nameID in (1, 4, 6, 16): r.string = f'Archivo {name}' if r.nameID != 6 else f'Archivo-{name}'
    m.save(OUT + f'Archivo-{name}.ttf'); print(name, len(m.getBestCmap()), os.path.getsize(OUT + f'Archivo-{name}.ttf') // 1024, 'KB', 'tnum' in {x.FeatureTag for x in m['GSUB'].table.FeatureList.FeatureRecord} if 'GSUB' in m else None)
