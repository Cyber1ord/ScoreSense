"""a new face on an old head: new shape (MakeHuman, CC0), the photographed skin and all the wiring of the game's head.  newhead.py BASE SHAPE.npz OUT [strength]"""
import sys, json, struct, numpy as np; sys.path.insert(0,'/tmp/v2'); sys.path.insert(0,'/home/claude/sports-prediction-app/manager/tools/figures')
from hb import *; from scipy.spatial import cKDTree; from scipy.interpolate import RBFInterpolator; import trimesh
base,shape,out=sys.argv[1:4]; power=float(sys.argv[4]) if len(sys.argv)>4 else 1.
norm=lambda x:x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-12); st=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def smooth(P,T):
    F=P[T]; fn=np.cross(F[:,1]-F[:,0],F[:,2]-F[:,0]); _,s=np.unique(np.round(P,4),axis=0,return_inverse=True); s=s.ravel(); N=np.zeros((s.max()+1,3)); np.add.at(N,s[T].ravel(),np.repeat(fn,3,0)); return norm(N[s])
H=load(base); n=len(H['p']); T=H['i'][:,[0,2,1]]; k=np.round(H['c'][:,1]*10).astype(int); D=H['d'].reshape(-1,n,3)
# ---- four times the faces for the skin, also for what the expressions do
def finer(P,U,B,W,C,D,T,k,bend=.6):
    sk=np.isin(k[T[:,0]],(6,)); S=T[sk]; rest=T[~sk]; N=smooth(P,S); e=np.sort(np.concatenate([S[:,[0,1]],S[:,[1,2]],S[:,[2,0]]]),1); E,q=np.unique(e,axis=0,return_inverse=True); q=q.ravel().reshape(3,-1)+len(P); a,b=E.T
    mid=(P[a]+P[b])/2; pa=mid-((mid-P[a])*N[a]).sum(1,keepdims=True)*N[a]; pb=mid-((mid-P[b])*N[b]).sum(1,keepdims=True)*N[b]
    F=np.zeros((len(P),22)); np.add.at(F,(np.arange(len(P))[:,None],B),W); G=(F[a]+F[b])/2; t=np.argsort(-G,1)[:,:4]; w=np.take_along_axis(G,t,1); w/=w.sum(1,keepdims=True)
    return np.r_[P,mid+((pa+pb)/2-mid)*bend*st(1.50,1.53,mid[:,1:2])],np.r_[U,(U[a]+U[b])/2],np.r_[B,np.where(w>0,t,0)],np.r_[W,w],np.r_[C,np.c_[(C[a,0]+C[b,0])/2,C[a,1:]]],np.concatenate([D,(D[:,a]+D[:,b])/2],1),np.concatenate([np.c_[S[:,0],q[0],q[2]],np.c_[q[0],S[:,1],q[1]],np.c_[q[2],q[1],S[:,2]],np.c_[q[0],q[1],q[2]],rest]),np.r_[k,k[a]]
P,U,B,W,C,D,T,k=finer(H['p'].astype(float),H['u'].astype(float),H['b'].astype(int),H['w'].astype(float),H['c'].astype(float),D.astype(float),T,k)
skin=k==6; S=T[k[T[:,0]]==6]; m=np.load(shape); MP,MF,MU,ME=m['p'],m['f'],m['u'],m['eyes']; ME=ME[np.argsort(ME[:,0])]
EYE=np.array([.0324,1.6861,.1018]); s=EYE[0]*2/(ME[1,0]-ME[0,0]); mc=ME.mean(0); MP=(MP-mc)*s+[0,EYE[1],EYE[2]]; MF=MF[(MP[MF][:,:,1].min(1)>1.40)&(np.abs(MP[MF][:,:,0]).max(1)<.2)]
keepf=(m['f'][:,None]==0).any()  # noqa
sel=(((m['p']-mc)*s+[0,EYE[1],EYE[2]])[m['f']][:,:,1].min(1)>1.40); MU=m['u'][sel&(np.abs(((m['p']-mc)*s)[m['f']][:,:,0]).max(1)<.2)]
def at(tri,uv,pos,want):  # the place on a head that this point of its picture shows
    c=uv-np.array(want); a=tri; d=np.linalg.norm(c.mean(1),axis=1); best=None
    for j in np.argsort(d)[:60]:
        M=np.c_[uv[j],np.ones(3)].T
        try: l=np.linalg.solve(M,[*want,1])
        except np.linalg.LinAlgError: continue
        if l.min()>-.01: return (pos[a[j]]*l[:,None]).sum(0)
    j=d.argmin(); return pos[a[j]].mean(0)
ge=np.concatenate([P[k==9][P[k==9][:,0]*g>0].mean(0)[None] for g in (1,-1)]); de=np.min([np.hypot((P[:,0]-c[0])/1.25,P[:,1]-c[1]) for c in ge],0)
rim=np.where(skin&(P[:,2]>.05)&(de>.012)&(de<.024))[0]; ry=trimesh.Trimesh(MP,MF,process=False); o_=P[rim]+[0,0,.1]; l_,i_,_=ry.ray.intersects_location(o_,np.tile([0,0,-1.],(len(rim),1)),multiple_hits=False); far=l_[:,2]-P[rim][i_][:,2]; MP=MP-[0,0,np.median(far)]; print('eyes deeper by mm',(np.median(far)*1000).round(2),'spread',(far.std()*1000).round(2))
low_=lambda p:np.exp(-(((np.abs(p[:,0])-.034)/.020)**2+((p[:,1]-1.664)/.012)**2))
mh=lambda X,Y:at(MF,MU,MP,((1560+Y)/2048,1-(1400-X)/2048)); rb=lambda x,y:at(S,U[S],P,(x/1024,y/1024))
pairs=[((341,222),(511,352)),((341,252),(511,372)),((341,155),(511,285)),((303,232),(473,358)),((341,272),(511,397)),((341,338),(511,425)),((300,300),(452,408)),((243,156),(413,291)),((293,161),(467,294))]
A,Z=[],[]
for (X,Y),(x,y) in pairs:
    a,z=rb(x,y),mh(X,Y); two=abs(x-511)>3
    if two:
        sx=abs(z[0]); A+=[[a[0],a[1],a[2]]]; Z+=[[np.sign(a[0])*sx,z[1],z[2]]]; a2=rb(1023-x,y); z2=mh(682-X,Y) if X>100 else z; A+=[a2]; Z+=[[np.sign(a2[0])*abs(z2[0]),z2[1],z2[2]]]
    else: A+=[[0,a[1],a[2]]]; Z+=[[0,z[1],z[2]]]
def prof(p,y0,y1): q=p[(np.abs(p[:,0])<.006)&(p[:,1]>y0)&(p[:,1]<y1)]; return q
MV=MP[np.unique(MF)]
lipR,lipM=A[ [i for i,x in enumerate(pairs)][0] ],None
ch_r=prof(P[skin],1.565,1.600); ch_m=prof(MV,1.545,1.600); a=ch_r[ch_r[:,2].argmax()]; z=ch_m[ch_m[:,2].argmax()]; A+=[[0,a[1],a[2]]]; Z+=[[0,z[1],z[2]]]; print('chin',a.round(4),z.round(4))
from PIL import Image
pic=np.asarray(Image.open(f'/home/claude/sports-prediction-app/manager/people/h{base[-2:]}_c.webp').convert('RGBA'))[:,:,3]/255.; I=len(pic); hair=np.clip((pic[np.clip((U[:,1]*I).astype(int),0,I-1),np.clip((U[:,0]*I).astype(int),0,I-1)]-.251)/.749,0,1)*(U[:,1]<.47)
ear=(np.abs(P[:,0])>.066)&(P[:,2]<.035)&(P[:,2]>-.03)&(P[:,1]>1.61)&(P[:,1]<1.73)
for i in np.where(skin&(((P[:,1]>1.70)&(hair>.6))|((P[:,2]<-.02)&(P[:,1]>1.56))|ear))[0][::23]: A+=[P[i]]; Z+=[P[i]]
for i in np.where(skin&(P[:,1]<1.49))[0][::9]: A+=[P[i]]; Z+=[P[i]]
A,Z=np.array(A,float),np.array(Z,float); _,o=np.unique(A.round(4),axis=0,return_index=True); A,Z=A[o],Z[o]; print(len(A),'marks, moved',np.linalg.norm(Z-A,axis=1).round(3).max())
warp=RBFInterpolator(A,Z-A,kernel='thin_plate_spline',smoothing=1e-7); Q=P+warp(P)
# ---- onto the new surface, a little more in every round, and what neighbours do has to agree
tm_=trimesh.Trimesh(MP,MF,process=False); E=np.unique(np.sort(np.concatenate([S[:,[0,1]],S[:,[1,2]],S[:,[2,0]]]),1),axis=0); _,same=np.unique(np.round(P,5),axis=0,return_inverse=True); same=same.ravel()
def even(d,r):
    for _ in range(r):
        a=np.zeros((same.max()+1,3)); c=np.zeros(same.max()+1); np.add.at(a,same[E[:,0]],d[E[:,1]]); np.add.at(a,same[E[:,1]],d[E[:,0]]); np.add.at(c,same[E[:,0]],1); np.add.at(c,same[E[:,1]],1); a/=np.maximum(c,1)[:,None]; d=np.where(skin[:,None],.4*d+.6*a[same],d)
    return d
ge=np.concatenate([P[k==9][P[k==9][:,0]*g>0].mean(0)[None] for g in (1,-1)]); print('eyes',ge.round(4))
de=np.min([np.hypot((P[:,0]-c[0])/1.25,P[:,1]-c[1]) for c in ge],0); lid=np.where(P[:,2]>.05,st(.011,.034,de),1.)
fr=st(-.005,.045,P[:,2])*(1-st(1.70,1.745,P[:,1])*.0); hold=np.clip(1-hair*1.6,0,1)*fr*(~ear)*st(1.50,1.575,Q[:,1])*skin*lid
for _ in range(10): h3=even(np.repeat(hold[:,None],3,1),1)[:,0]; hold=np.minimum(hold,h3)
for r in range(5):
    c,dist,f=trimesh.proximity.closest_point(tm_,Q[skin]); N=smooth(Q,S)[skin]; ok=((tm_.face_normals[f]*N).sum(1)>.35)&(dist<.014); d=np.zeros_like(Q); d[skin]=(c-Q[skin])*ok[:,None]; d*=hold[:,None]; Q=Q+even(d,[14,8,5,3,2][r])*[.8,.9,.95,1,1][r]
    print('round',r,'mean distance mm',(dist[ok]*1000).mean().round(2))
low=st(1.47,1.56,P[:,1])[:,None]; dd=(Q-P)
# the two lips move as one where they meet, so a shut mouth stays shut
mo=np.array(rb(511,397)); r_=np.sqrt((P[:,0]/.031)**2+((P[:,1]-mo[1])/.0135)**2+(np.minimum(P[:,2]-.09,0)/.03)**2); one=(1-st(.80,1.75,r_))*skin; w=one*(r_<1); av=(dd*w[:,None]).sum(0)/w.sum(); av[0]=0
bow=(dd[:,2]*w*(np.abs(P[:,0])>.018)).sum()/(w*(np.abs(P[:,0])>.018)).sum()-av[2]; goal=np.tile(av,(len(P),1)); goal[:,2]+=bow*(np.clip(np.abs(P[:,0])/.026,0,1.3)**2-.35); dd=dd*(1-one[:,None])+goal*one[:,None]; print('mouth moved',(av*1000).round(1),'bow',(bow*1000).round(1))
Q=P+dd*low*lid[:,None]*power; Q=P+(Q-P)
# inside of the mouth and the lashes go along with the skin next to them; the eyes stay where the game wants them
t=cKDTree(P[skin]); g,j=t.query(P[k==8],k=6); w=1/(g+.002); w/=w.sum(1,keepdims=True); mv=((Q-P)[skin][j]*w[:,:,None]).sum(1); front=np.exp(-((P[k==8][:,2]-P[k==8][:,2].max())/.03)**2)[:,None]; Q[k==8]=P[k==8]+mv*front+mv.mean(0)*(1-front); 
if (k==7).any(): g,j=t.query(P[k==7],k=6); w=1/(g+.001); w/=w.sum(1,keepdims=True); Q[k==7]=P[k==7]+((Q-P)[skin][j]*w[:,:,None]).sum(1)
Q[k==9]=P[k==9]
np.savez(out,p=Q,u=U,b=B,w=W,c=C,d=D,i=T,k=k,old=P,hair=hair); print('written',len(Q),len(T))
