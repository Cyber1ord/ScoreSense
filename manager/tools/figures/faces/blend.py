"""blend.py PERSON.npz NEUTRAL.npz OUT: the photographed face keeps its proportions; what sets the person apart from the plain face is added"""
import sys,numpy as np
from scipy.sparse import coo_matrix,diags
a,b=np.load(sys.argv[1]),np.load(sys.argv[2]); P=b['old'].astype(float); assert len(a['p'])==len(b['p'])==len(P); k=b['k']; T=b['i']
_,inv=np.unique(np.c_[P.round(5),k],axis=0,return_inverse=True); inv=inv.ravel(); n=inv.max()+1; f=inv[T]; e=np.unique(np.sort(np.r_[f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],1),axis=0); A=coo_matrix((np.ones(len(e)*2),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(n,n)).tocsr(); d=np.maximum(np.asarray(A.sum(1)).ravel(),1); A=diags(1/d)@A; cnt=np.bincount(inv)
pool=lambda x:np.stack([np.bincount(inv,x[:,c])/cnt for c in range(3)],1)
def smooth(x,r):
    x=pool(x)
    for _ in range(r): x=.5*x+.5*(A@x)
    return x[inv]
st=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); lim=lambda v,m:v*(m*np.tanh(np.linalg.norm(v,axis=1,keepdims=True)/m)/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-9))
raw=a['p']-b['p']; wide=smooth(raw,45)                            # the broad build of the face spreads softly, without lumps
jowl=np.exp(-(((P[:,1]-1.605)/.030)**2+((np.abs(P[:,0])-.055)/.026)**2)); side=np.sign(P[:,0])
wide[:,0]-=side*np.maximum(wide[:,0]*side,0)*.75*jowl              # no puffed cheeks beside the mouth
delta=lim(wide,.0080)+lim(smooth(raw,4)-smooth(raw,45),.0030)*(1-.7*jowl)[:,None]
ab=b['p']-P; low=smooth(ab,60); fine=lim(smooth(ab,1)-low,.003)   # from the plain computer face only the fine form of nose, lids and lips, never its proportions
mouth=np.exp(-(((P[:,1]-1.625)/.016)**2+(P[:,0]/.032)**2))*(P[:,2]>.05)
q=P+delta+fine*(.75*(1-.8*mouth))[:,None]
skin=(k==6)|(k==7)|(k==8); q=np.where(skin[:,None],q,P); inside=k==8
if inside.any(): m=(k==6)&(mouth>.6); q[inside]=P[inside]+delta[m].mean(0)
o=dict(b); o['p']=q; np.savez(sys.argv[3],**o); print('apart mm',(np.linalg.norm(delta,axis=1)[k==6].max()*1000).round(1),'mean',(np.linalg.norm(delta,axis=1)[(k==6)&(P[:,2]>.05)].mean()*1000).round(1))
