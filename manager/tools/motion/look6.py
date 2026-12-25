from base import *
rows=[]
for n in sys.argv[1:]:
    P,Q=get(n); t=int(P[:,1].argmax()); p=piece(P,Q); fr=[max(0,min(p['n']-1,t+k)) for k in (-22,-17,-13,-10,-7,-5,-3,0,3,5,7,10,13,17,22)]; v=np.hypot(p['root'][:,0],p['root'][:,1]); print(n,len(P),'apex',t,P[t,1].round(2),'speed before',v[max(0,t-15)].round(1),'after',v[min(len(v)-1,t+15)].round(1)); rows.append(film(p,fr,z0=.6,gap=1.1))
show(rows,'/tmp/gd/c9.png',wide=17,high=2.6)
