import numpy as np, json, sys, trimesh; sys.path[:0]=['/tmp/v2','/home/claude/sports-prediction-app/manager/tools/figures']; import hb, build_people as bp; from PIL import Image, ImageFilter
z=np.load('/tmp/bd/body.npz'); P=z['p'].copy(); J=dict(zip(z['jn'],z['j'])); E=dict(zip(z['en'],z['e'])); FW=dict(zip(z['finn'],z['fin'])); nm=lambda x:x/np.linalg.norm(x)
def R(ax,a): ax=nm(ax); K=np.array([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]]); return np.eye(3)+np.sin(a)*K+(1-np.cos(a))*K@K
def hands(X,curl,together,thumb):
    X=X.copy()
    for s,g in (('L',1),('R',-1)):
        wr=J['wrist.'+s]; ax=nm(J['finger3-3.'+s]-wr); acr=J['finger2-1.'+s]-J['finger5-1.'+s]; back=nm(np.cross(ax,acr)); back=back if back[0]*g>0 else -back
        for i in range(1,6):
            js=[J[f'finger{i}-{k}.{s}'].copy() for k in (1,2,3)]+[E[f'finger{i}-3.{s}'].copy()]; D=np.zeros_like(X); tot=sum(FW[f'finger{i}-{k}.{s}'] for k in (1,2,3)); on=tot>1e-4
            M=np.eye(4)
            for k in (1,2,3):
                o=js[k-1]; d=nm(js[k]-o); a=(M[:3,:3]@d)
                dd=M[:3,:3]@d
                if k==1 and i>1: fl=nm(d-(d@back)*back); mid=nm(J[f'finger3-2.{s}']-J[f'finger3-1.{s}']); mid=nm(mid-(mid@back)*back); an=np.arctan2(np.cross(fl,mid)@back,fl@mid); pre=R(back,an*together); dd=pre@d
                if i>1 and k==1: base_ax=nm(np.cross(dd,-back))
                axis=base_ax if i>1 else np.cross(dd,-back)
                if i==1: axis=nm(np.cross(a,-back*.55+nm(-acr)*.85)); rot=R(axis,np.radians(thumb[k-1]))
                else:
                    rot=R(axis,np.radians(curl[k-1]*(1+.07*(i-3))))
                    if k==1: # beside the middle finger, not spread
                        rot=rot@pre
                A=np.eye(4); A[:3,:3]=rot; p0=(M@np.r_[o,1])[:3]; A[:3,3]=p0-rot@p0; M=A@M
                D+=FW[f'finger{i}-{k}.{s}'][:,None]*((X@M[:3,:3].T+M[:3,3])-X)
            X+=D*on[:,None]
    return X
rest=hands(P,(12,17,11),.80,(10,8,10)); fist=hands(P,(58,76,46),.95,(20,26,30)); flat=hands(P,(3,5,4),.35,(-6,0,0)); np.save('/tmp/bd/rest.npy',rest)
F=z['f']; al=lambda p:np.where(p[:,1]>.70,(np.abs(p[:,0])-.2104)*2.521-(p[:,1]-1.4281)*2.429,0)
A=al(rest)*(np.abs(rest[:,0])>.2); arm=(A>.50)&(np.abs(rest[:,0])>.24)&(rest[:,1]>.7); leg=(rest[:,1]<.685)&(rest[:,1]>.355)&(np.abs(rest[:,0])<.25)&(z['v'][:,[14,15,18,19]].sum(1)>.9)
hand=arm&((z['v'][:,9]+z['v'][:,13])>.5)
keep=(arm[F].all(1)|leg[F].all(1))&z['inb'][F].all(1); F=F[keep]; UV=z['u'][keep]; isH=hand[F].sum(1)>=3
print('faces',len(F)*2,'hands',isH.sum()*2)
# ---- pictures: arms and legs from the old photograph, hands from the hand photograph laid where the old picture has a chest nobody sees
o=hb.orig('skin'); ot=o['i'][:,[0,2,1]]; om=trimesh.Trimesh(o['p'],ot,process=False); ofc=o['p'][ot].mean(1); ouc=o['u'][ot].mean(1)
def lift(q,near):   # the old picture's place for points q, only from old faces whose picture lies beside `near`
    pass
from trimesh.triangles import closest_point, points_to_barycentric
from scipy.spatial import cKDTree
tree=cKDTree(ofc)
def place(q,mask_uv=None):
    out=np.zeros((len(q),2)); _,c=tree.query(q,k=60)
    for a in range(len(q)):
        cc=c[a]
        if mask_uv is not None:
            k=np.abs(ouc[cc]-mask_uv[a]).max(1)<.115; cc=cc[k] if k.any() else cc
        t=o['p'][ot[cc]]; cp=closest_point(t,np.repeat(q[a][None],len(cc),0)); i=np.argmin(np.linalg.norm(cp-q[a],axis=1)); ba=np.clip(points_to_barycentric(t[i][None],cp[i][None])[0],0,1); ba=ba/ba.sum(); out[a]=ba@o['u'][ot[cc[i]]]
    return out
# the old arm where the new one is: along the arm the same, around it the nearest
C=rest[F].mean(1); mid=place(C); cu=np.zeros((len(F),4,2))
q=np.where(~isH)[0]; key={}
flatq=rest[F[q]].reshape(-1,3); cu[q]=place(flatq,np.repeat(mid[q],4,0)).reshape(-1,4,2)
D='/tmp/bd/orig/'
c=np.asarray(Image.open(D+'skin_c.webp').convert('RGB')).astype(float).copy(); nr=np.asarray(Image.open(D+'skin_n.webp').convert('RGB')).astype(float).copy(); S=1024
src=np.asarray(Image.open('/tmp/npmh/ara3d-data/package/assets/textures/skin_young_caucasian_male.jpg').convert('RGB')).astype(float)
for g,y0 in ((1,.10),(-1,.45)):
    k=isH&(np.sign(C[:,0])==g); u=np.c_[UV[k][:,:,0].ravel(),1-UV[k][:,:,1].ravel()]; lo=u.min(0)-.004; hi=u.max(0)+.004; size=(hi-lo).max(); W=int(.332*S); box=[int(v*2048) for v in (lo[0],lo[1],lo[0]+size,lo[1]+size)]
    im=Image.fromarray(src.astype('uint8')).crop(box); im=np.asarray(im.resize((W,W),Image.LANCZOS)).astype(float); x0=int(.334*S); yy=int(y0*S)
    v=UV[k]; q=np.stack([(v[...,0]-lo[0])/size*W/S+x0/S,((1-v[...,1])-lo[1])/size*W/S+yy/S],-1); cu[k]=q
    # as light as the forearm where the two meet
    near=isH&(np.sign(C[:,0])==g)&(np.linalg.norm(C-J['wrist.'+('L' if g>0 else 'R')],axis=1)<.045); no=(~isH)&(np.sign(C[:,0])==g)&(np.linalg.norm(C-J['wrist.'+('L' if g>0 else 'R')],axis=1)<.05)
    pa=lambda uv,im_,ox,oy:im_[np.clip((uv[:,1]*S-oy).astype(int),0,len(im_)-1),np.clip((uv[:,0]*S-ox).astype(int),0,len(im_[0])-1)].mean(0)
    a_=pa(cu[near].mean(1),im,x0,yy); b_=pa(cu[no].mean(1),c,0,0); print('hand colour',a_.round(),'arm',b_.round()); im=np.clip(im*(b_/a_),0,255); c[yy:yy+W,x0:x0+W]=im
    lum=im.mean(2); blur=lum-np.asarray(Image.fromarray(lum.astype('uint8')).filter(ImageFilter.GaussianBlur(5))).astype(float); gy,gx=np.gradient(blur); n_=np.stack([np.clip(127-gx*1.8,0,255),np.clip(127+gy*1.8,0,255),np.full_like(gx,nr[int(.75*S),int(.12*S),2])],-1); nr[yy:yy+W,x0:x0+W]=n_
Image.fromarray(c.clip(0,255).astype('uint8')).save('/tmp/bd/skin_c.png'); Image.fromarray(nr.clip(0,255).astype('uint8')).save('/tmp/bd/skin_n.png')
# ---- one point for every different corner
seen={}; T=[]; V=[]; U=[]
for f,u in zip(F,cu):
    ix=[]
    for a in range(4):
        key=(int(f[a]),round(float(u[a,0]),3),round(float(u[a,1]),3))
        if key not in seen: seen[key]=len(V); V.append(f[a]); U.append(u[a])
        ix.append(seen[key])
    T+=[[ix[0],ix[1],ix[2]],[ix[0],ix[2],ix[3]]]
V=np.array(V); T=np.array(T); U=np.array(U); w=z['v'][V]; b=np.argsort(-w,1)[:,:4]; ww=np.take_along_axis(w,b,1); ww/=ww.sum(1,keepdims=True)
body=F; all_=np.r_[z['f'][z['inb'][z['f']].all(1)][:,[0,1,2]],z['f'][z['inb'][z['f']].all(1)][:,[0,2,3]]]
N=bp.smooth(rest,all_); dF=fist-rest; dO=flat-rest; m=dict(p=rest[V],u=np.c_[U[:,0],1-U[:,1]],b=b,w=ww,i=T,n=N[V]); m['d']=np.concatenate([dF[V],dO[V]],1); m['dn']=np.stack([(bp.smooth(fist,all_)-N)[V],(bp.smooth(flat,all_)-N)[V]])
# under the cloth the limb is a little thinner, so that it never comes through
sm=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); pp=m['p']; isleg=np.abs(pp[:,0])<.25; inn=np.where(isleg&(pp[:,1]>.5),.017*sm(.588,.640,pp[:,1]),0)+np.where(~isleg&(pp[:,1]>.9),.008*(1-sm(.58,.72,al(pp))),0); m['p']=pp-inn[:,None]*m['n']
np.savez('/tmp/bd/skin.npz',**m); print('points',len(V),'faces',len(T))
