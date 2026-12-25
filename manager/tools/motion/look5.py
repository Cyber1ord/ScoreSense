from base import *
rows=[]
for n in ('10_01','10_02','10_03','10_05','10_06','11_01'):
    P,Q=get(n); X=fk(P,Q); v=np.linalg.norm(np.gradient(X,axis=0),axis=2)*30; t=int(v[:,20].argmax()); p=piece(P,Q); 
    fr=[t+k for k in (-14,-11,-9,-7,-5,-3,-2,-1,0,1,2,4,6,8,10,13,17) if 0<=t+k<p['n']]; print(n,'frames',len(P),'hit',t,'foot',v[t,20].round(1),'body speed',np.hypot(*p['root'][max(0,t-8),:2]).round(2),np.hypot(*p['root'][t,:2]).round(2))
    rows.append(film(p,fr,z0=.6,gap=.98))
show(rows,'/tmp/gd/c5.png',wide=17.2)
