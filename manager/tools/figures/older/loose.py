# the shirt comes out of the shorts: the lower part of it is stretched down over them and hangs free, as shirts are worn today
import numpy as np
Z=np.load('/tmp/sim4/mesh2.npz'); out={k:Z[k] for k in Z.files}
P=Z['body_p'].copy(); K=Z['body_k']; I=Z['body_i'].reshape(-1,3).copy(); B=Z['body_b'].copy(); W=Z['body_w'].copy(); N=Z['body_n'].copy()
S=np.where(K==1)[0]; H=np.where(K==3)[0]; CZ=.022; Y1,Y0,YH=1.10,P[S][:,1].min(),.866
pol=lambda p:(np.arctan2(p[:,2]-CZ,p[:,0]),np.hypot(p[:,0],p[:,2]-CZ))
def ring(p,q,order=4):                    # radius around the body at every angle, smooth. q = which part of the points counts (1 = the outermost)
    a,r=pol(p); g=np.linspace(-np.pi,np.pi,49); m=[]
    for x in g:
        d=np.abs(np.angle(np.exp(1j*(a-x)))); w=d<.32; m.append(np.quantile(r[w],q) if w.any() else np.nan)
    m=np.array(m); m=np.where(np.isnan(m),np.nanmean(m),m); F=lambda x:np.stack([np.ones_like(x)]+[f(k*x) for k in range(1,order+1) for f in (np.cos,np.sin)],1); c=np.linalg.lstsq(F(g),m,rcond=None)[0]; return lambda x:F(x)@c
hip=ring(P[H][(P[H][:,1]>.80)&(P[H][:,1]<.95)],.95); waist=ring(P[S][(P[S][:,1]>1.05)&(P[S][:,1]<1.17)],.6)
a,r=pol(P[S]); y=P[S][:,1]; t=np.clip((Y1-y)/(Y1-Y0),0,1); st=lambda e0,e1,x:(lambda u:u*u*(3-2*u))(np.clip((x-e0)/(e1-e0),0,1))
goal=waist(a)*(1-st(0,1,t))+(hip(a)+.017+.0045*np.sin(9*a+.6)*t+.003*np.sin(5*a)*t)*st(0,1,t); rn=r+(goal-r)*np.clip(t*2.4,0,1); yn=np.where(t>0,Y1-(Y1-y)*(Y1-YH)/(Y1-Y0),y); yn=yn+.006*np.cos(2*a)*st(.6,1,t)-.010*st(.6,1,t)*(np.sin(a)<0)
P[S,0]=np.where(t>0,np.cos(a)*rn,P[S,0]); P[S,2]=np.where(t>0,CZ+np.sin(a)*rn,P[S,2]); P[S,1]=yn
# it moves with the shorts it lies on
full=lambda i:np.bincount(B[i],W[i]/255.,22)
for i,ti in zip(S,t):
    s=float(st(.35,1.,np.array(ti)))
    if s<=0: continue
    d=np.linalg.norm(P[H]-P[i],axis=1); n=H[np.argsort(d)[:4]]; q=np.exp(-(d[np.argsort(d)[:4]]/.04)**2)+1e-6; w=(1-s)*full(i)+s*sum(full(j)*x for j,x in zip(n,q))/q.sum()
    o=np.argsort(-w)[:4]; v=w[o]/w[o].sum(); v=np.round(v*255).astype(int); v[0]+=255-v.sum(); B[i]=np.where(v>0,o,0); W[i]=v
# the top of the shorts is under the shirt now
gone=(K[I[:,0]]==3)&(P[I][:,:,1].min(1)>.915); I=I[~gone]
# new light on the shirt: normals from the new faces
F=P[I]; fn=np.cross(F[:,1]-F[:,0],F[:,2]-F[:,0]); key={}
sel=np.where(K[I[:,0]]==1)[0]
for f in sel:
    for v in I[f]: key.setdefault(tuple(np.round(P[v],4)),[]).append(f)
for v in S:
    fs=key.get(tuple(np.round(P[v],4)))
    if fs and P[v,1]<1.2: s=fn[fs].sum(0); n=s/max(np.linalg.norm(s),1e-9); u=np.clip((1.2-P[v,1])/.1,0,1); q=N[v]*(1-u)+n*u; N[v]=q/np.linalg.norm(q)
used=np.unique(I); new=np.full(len(P),-1); new[used]=np.arange(len(used))
for k,x in zip('pnubwk',(P,N,Z['body_u'],B,W,K)): out['body_'+k]=x[used]
out['body_i']=new[I].ravel(); np.savez('/tmp/sim4/mesh3.npz',**out); print('body',len(used),'vertices',len(I),'tris, shorts lost',int(gone.sum()),'hem at',round(float(P[S][:,1].min()),3),'half width there',round(float(np.abs(P[S][P[S][:,1]<.9][:,0]).max()),3))
