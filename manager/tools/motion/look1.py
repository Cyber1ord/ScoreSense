from base import *
rows=[]
for n in ('143_01','141_01','78_12','127_08'):
    P,Q=get(n); p=piece(P,Q); print(n,p['n'],p['root'][:,1].mean().round(2), 'con',''.join(map(str,p['con']))); rows.append(film(p,range(0,p['n'],2),z0=.6,gap=1.05))
show(rows,'/tmp/gd/c1.png',wide=14.5)
