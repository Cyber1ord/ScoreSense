"""the pattern: the old kit's cloth, cut shorter and laid around the new body -> /tmp/bd/cut_{shirt,shorts}.npz (start, loose)"""
import sys; sys.path[:0]=['/tmp/bd','/tmp/v2']; import numpy as np,hb,trimesh
K=hb.orig('kit'); k=np.round(K['c'][:,1]*10).astype(int); T=K['i'][:,[0,2,1]]; z=np.load('/tmp/bd/body.npz'); R=np.load('/tmp/bd/rest.npy'); F=z['f'][z['inb'][z['f']].all(1)]; bt=np.r_[F[:,[0,1,2]],F[:,[0,2,3]]]
B=trimesh.Trimesh(R,bt,process=True); PQ=trimesh.proximity.ProximityQuery(B); BN=B.face_normals
def near(p): c,d,f=PQ.on_surface(p); s=((p-c)*BN[f]).sum(1); v=p-c; n=v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-9)*np.sign(s)[:,None]; flat=d<.002; n[flat]=BN[f][flat]; return c,n,np.where(s<0,-d,d)
def cut(p,part):
    p=p.copy(); x=np.abs(p[:,0]); y=p[:,1]
    if part==1:
        al=(x-.2104)*2.521-(y-1.4281)*2.429; sl=(x>.20)&(al>.18)
        d=np.array([.7198,-.6936]); mv=np.where(sl,(al-.18)*.26,0)*.2857; p[:,0]-=np.sign(p[:,0])*d[0]*mv; p[:,1]-=d[1]*mv
        lo=(~sl)&(y<1.05); p[lo,1]+=(1.05-y[lo])*.15
    if part==3: lo=y<.85; p[lo,1]=.85-(.85-y[lo])*.82
    return p
for part,name in ((1,"shirt"),(3,"shorts")) if __name__=="__main__" else ():
    t=T[k[T[:,0]]==part]; ids=np.unique(t); _,first,w=np.unique(K['p'][ids].round(4),axis=0,return_index=True,return_inverse=True); w=w.ravel(); m=np.full(len(k),-1); m[ids]=w; f=m[t]; f=f[(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])&(f[:,0]!=f[:,2])]
    p0=K['p'][ids][first].astype(float); p=cut(p0,part); n=len(p); e=np.unique(np.sort(np.r_[f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],1),axis=0); ed,ct=np.unique(np.sort(np.r_[f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],1),axis=0,return_counts=True); bo=np.unique(ed[ct==1])
    pin=np.zeros(n); 
    if part==1: pin[(p[:,1]>1.46)&(np.abs(p[:,0])<.115)]=1; pin=np.maximum(pin,np.clip((p[:,1]-1.44)/.02,0,1)*(np.abs(p[:,0])<.10)); hold=(pin>.99)|((p[:,1]>1.455)&(np.abs(p[:,0])<.10))
    else: hold=p[:,1]>.965; pin=np.clip((p[:,1]-.90)/.05,0,1)
    from scipy.sparse import coo_matrix,diags
    A=coo_matrix((np.ones(len(e)*2),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(n,n)).tocsr(); A=diags(1/np.asarray(A.sum(1)).ravel())@A
    ring=hold&(p[:,1]>1.49) if part==1 else np.zeros(n,bool)     # the collar keeps its place: every head's neck fits into it
    disp=np.zeros_like(p); 
    for r in range(70):
        q=p+disp; c,nn,d=near(q); push=np.maximum(.007-d,0)[:,None]*nn; disp=disp+push; s=disp.copy()
        for _ in range(3): s=.5*s+.5*(A@s)
        disp=s; disp[ring]=0
    loose=p+disp; c,nn,d=near(loose); print(name,n,'still inside',(d<.002).sum(),'gap mm',(np.percentile(d,[5,50,95])*1000).round())
    g=np.where(d>.007,.007+(.42 if part==1 else .60)*(d-.007),.007); D=(g-d)[:,None]*nn; D[ring]=0
    for _ in range(12): D=.5*D+.5*(A@D); D[ring]=0
    st=loose+D
    for _ in range(20): c,nn,d=near(st); mv=np.maximum(.006-d,0)[:,None]*nn; mv[ring]=0; st+=mv
    np.savez(f'/tmp/bd/cut_{name}.npz',start=st,loose=loose,f=f,pin=pin,ring=ring,ids=ids,w=w,bo=bo); print(' start inside',(near(st)[2]<.001).sum(),'low',st[:,1].min().round(3),'edge ratio',(np.linalg.norm(loose[e[:,0]]-loose[e[:,1]],axis=1).sum()/np.linalg.norm(st[e[:,0]]-st[e[:,1]],axis=1).sum()).round(3))
