from base import *
# how do the heads look: up or down
import collections
s=takes()['c']; E=collections.defaultdict(list); T=collections.defaultdict(list)
for n in [f[:-2] for f in s.files if f.endswith('|q')]:
    Q=s[n+'|q'].astype(float); f=qrot(Q[:,5],np.tile([0,0,1.],(len(Q),1))); u=qrot(Q[:,3],np.tile([0,1.,0],(len(Q),1))); g=qrot(Q[:,3],np.tile([0,0,1.],(len(Q),1)))
    e=np.degrees(np.arcsin(np.clip(f[:,1],-1,1))); t=np.degrees(np.arcsin(np.clip(g[:,1],-1,1))); E[n.split('_')[0]].append(np.median(e)); T[n.split('_')[0]].append(np.median(t))
for k in E: print(k, 'face up by', np.round(np.median(E[k]),1), 'chest up by', np.round(np.median(T[k]),1), len(E[k]))
rows=[]
for n in ('143_01','141_01','78_12','127_08'):
    P,Q=get(n); p=piece(P,Q); rows.append(film(p,range(0,p['n'],2),z0=.6,gap=1.05))
show(rows,'/tmp/gd/c1.png',wide=14.5)
