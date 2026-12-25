# the four little triangles under the arms belong to the shirt and not to the sleeves: in the figure and in the picture of the parts
import numpy as np, cv2
Z=np.load('/tmp/sim4/mesh3.npz'); out={k:Z[k].copy() for k in Z.files}; K=out['body_k']; I=out['body_i'].reshape(-1,3); U=out['body_u']; im=cv2.imread('/tmp/sim4/part_old.png'); S=im.shape[0]
at=np.stack([U[:,0]*S,(1-U[:,1])*S],1); mid=at[I].mean(1); f=(K[I[:,0]]==2)&(np.abs(mid[:,0]/S-.5)<.138)&((np.abs(mid[:,1]/S-.3155)<.012)|(np.abs(mid[:,1]/S-.602)<.012))
print('triangles',f.sum(),'at',np.round(mid[f]/S,3).tolist())
m=np.zeros((S,S),np.uint8)
for t in I[f]: cv2.fillConvexPoly(m,np.round(at[t]).astype(np.int32),255)
m=cv2.dilate(m,np.ones((9,9),np.uint8))
keep=np.zeros((S,S),np.uint8)
for t in I[(K[I[:,0]]==2)&~f]: cv2.fillConvexPoly(keep,np.round(at[t]).astype(np.int32),255)
m[cv2.dilate(keep,np.ones((3,3),np.uint8))>0]=0; im[(m>0)&(im==(40,120,240)).all(2)]=(40,40,200); cv2.imwrite('/tmp/sim4/part.png',im,[cv2.IMWRITE_PNG_COMPRESSION,9]); print('dots',int((m>0).sum()))
K[np.unique(I[f])]=1; assert not set(np.unique(I[f]))&set(np.unique(I[(out['body_k'][I[:,0]]==2)&~f])); np.savez('/tmp/sim4/mesh4.npz',**out)
# the lower edge of every neck goes under the shirt all around, and moves with the shirt: no gap beside the neck when a man turns his head
out=dict(np.load('/tmp/sim4/mesh4.npz')); P=out['body_p']; I=out['body_i'].reshape(-1,3); K=out['body_k']
def edge(p,i):
    u,v=np.unique(np.round(p,4),axis=0,return_inverse=True); v=v.ravel(); c={}
    for t in v[i]:
        for a,b in ((0,1),(1,2),(2,0)): e=tuple(sorted((t[a],t[b]))); c[e]=c.get(e,0)+1
    s={x for e,n in c.items() if n==1 for x in e}; return np.array([x in s for x in v])
top=edge(P,I[K[I[:,0]]==1])&(K==1)&(P[:,1]>1.38)&(np.abs(P[:,0])<.12); ring=np.where(top)[0]; ang=lambda p:np.arctan2(p[:,2]-.004,p[:,0]); ra=ang(P[ring])
for h in range(12):
    n=f'head{h}_'; p=out[n+'p'].copy(); low=np.where(edge(p,out[n+'i'].reshape(-1,3))&(p[:,1]<1.6)&(out[n+'k']==6)&(np.abs(p[:,0])<.13))[0]; a=ang(p[low]); r=ring[np.abs(np.angle(np.exp(1j*(a[:,None]-ra[None])))).argmin(1)]
    was=p[low].copy(); c,s=np.cos(a),np.sin(a); q=np.stack([.112*c,P[r,1]-.052,.004+np.where(s>0,.084,.090)*s],1); p[low]=q; out[n+'p']=p
    for k in 'bw': x=out[n+k].copy(); x[low]=out['body_'+k][r]; out[n+k]=x
    print(h,len(low),'points, moved',np.round(np.abs(q-was).max(0),3))
np.savez('/tmp/sim4/mesh5.npz',**out)
