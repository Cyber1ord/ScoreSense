import sys; sys.path[:0]=['/tmp/bd','/tmp/v2','/home/claude/sports-prediction-app/manager/tools/figures']; import numpy as np,hb,build_people as bp,trimesh
from scipy.sparse import coo_matrix,diags
o=hb.orig('boots'); P=o['p'].astype(float).copy(); T=o['i'][:,[0,2,1]]; st=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
g=np.sign(P[:,0]); A=np.array([.117,-.0145]); d=np.array([.247,.969]); x=P[:,0]*g-A[0]; z=P[:,2]-A[1]; s=x*d[0]+z*d[1]; t=x*d[1]-z*d[0]; y=P[:,1]
mid=np.interp(s,[-.08,0,.08,.20],[t[(s<-.03)&(y<.05)].mean(),t[abs(s)<.02].mean(),t[abs(s-.08)<.02].mean(),t[s>.17].mean()])
# low: what stood above the ankle bone folds down to a close collar
lid=.074+.012*np.clip(s/.05,-1,1); y2=np.where(y>lid,lid+(y-lid)*np.where(s>-.02,.16,.45),y)
# slim: narrower, flatter over the toes, the waist of the sole drawn in
nar=.90-.05*np.exp(-((s-.045)/.035)**2)-.03*st(.13,.20,s); t2=mid+(t-mid)*nar; y2=y2*(1-.10*st(.03,.10,s)*(1-st(.0,.02,.03-y)))
t2=np.where(y>lid,mid+(t2-mid)*(1-.10*st(lid,lid+.03,y)),t2); s2=s+.006*st(.14,.20,s)
P[:,0]=g*(A[0]+s2*d[0]+t2*d[1]); P[:,2]=A[1]+s2*d[1]-t2*d[0]; P[:,1]=y2
_,inv=np.unique(o['p'].round(4),axis=0,return_inverse=True); inv=inv.ravel(); n=inv.max()+1; f=inv[T]; e=np.unique(np.sort(np.r_[f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],1),axis=0); M=coo_matrix((np.ones(len(e)*2),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(n,n)).tocsr(); M=diags(1/np.asarray(M.sum(1)).ravel())@M
q=np.zeros((n,3)); q[inv]=P; q0=q.copy()
for _ in range(5): q=.5*q+.5*(M@q); q=q+.5*(q-(.5*q+.5*(M@q)))
top=q0[:,1]>.02; q=np.where(top[:,None],q,q0); P=q[inv]
def boots(sky_with=None):
    m=dict(p=P,i=T,u=np.c_[o['u'][:,0],1-o['u'][:,1]],b=o['b'],w=o['w'],n=bp.smooth(P,T),d=np.zeros((len(P),0)),place=np.c_[s2,t2-mid*0])
    m['c']=o['c'] if sky_with is None else np.c_[bp.sky(m,sky_with),o['c'][:,1:]]; return m
if __name__=='__main__':
    from clay import clay
    clay([(P,T,(.7,.7,.7))],'/tmp/bd/b_new.png',(0,1.0,-1.57,2.6),0,.20,.40,1300,.14)
