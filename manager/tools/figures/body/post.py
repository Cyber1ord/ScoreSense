"""take the crumples out of hems and crotch, keep the folds -> post_NAME.npz"""
import numpy as np,sys; from scipy.sparse import coo_matrix,diags; from scipy.sparse.csgraph import dijkstra
sys.path[:0]=['/tmp/bd']
def go(name,wide,keep=.0,soft=2):
    s=np.load(f'/tmp/bd/sim_{name}.npz'); d=np.load(f'/tmp/bd/cut_{name}.npz'); f=s['f']; n=len(s['p']); f0=d['f']; e0=np.sort(np.r_[f0[:,[0,1]],f0[:,[1,2]],f0[:,[2,0]]],1); eu=np.unique(e0,axis=0); st=np.r_[d['start'],(d['start'][eu[:,0]]+d['start'][eu[:,1]])/2]
    e=np.sort(np.r_[f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],1); ed,ct=np.unique(e,axis=0,return_counts=True); bo=np.unique(ed[ct==1]); ln=np.linalg.norm(st[ed[:,0]]-st[ed[:,1]],axis=1)
    g=coo_matrix((ln,(ed[:,0],ed[:,1])),shape=(n,n)).tocsr(); dist=dijkstra(g,directed=False,indices=bo,min_only=True)
    A=coo_matrix((np.ones(len(ed)*2),(np.r_[ed[:,0],ed[:,1]],np.r_[ed[:,1],ed[:,0]])),shape=(n,n)).tocsr(); A=diags(1/np.asarray(A.sum(1)).ravel())@A
    D=s['p']-st; a=D.copy(); 
    for _ in range(260): a=.35*a+.65*(A@a)
    b=D.copy()
    for _ in range(soft): b=.5*b+.5*(A@b)
    x=np.clip((dist-wide*.45)/(wide*.9),0,1); x=x*x*(3-2*x)
    if name=='shorts': cr=np.clip(1-np.abs(st[:,0])/.045,0,1)*(st[:,1]<.88); x=np.minimum(x,1-.85*cr)
    q=st+a*(1-x)[:,None]+b*x[:,None]; np.savez(f'/tmp/bd/post_{name}.npz',p=q,f=f,n=int(s['n']),st=st,dist=dist); print(name,'done',q[:,1].min().round(3))
for a in sys.argv[1:]: go(a,.030)
