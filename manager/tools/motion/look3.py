from base import *
L=np.load('cycles.npy',allow_pickle=True); D={c['n']:c for c in L}; rows=[]
for n in ('78_12','78_06','127_07','104_48','16_46','143_01'):
    c=D[n]; f=np.linspace(0,40,13)[:-1].astype(int); rows.append([(0,.7+i*1.15,0,c['h'][k],c['q'][k],None) for i,k in enumerate(f)])
show(rows,'/tmp/gd/c2.png',wide=14.5)
