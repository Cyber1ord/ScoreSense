"""body.npz + skin.npz + sim_*.npz -> people/kit.bin, skin.bin, kit_n.webp, skin_c/n.webp"""
import sys,json,struct; sys.path[:0]=['/tmp/bd','/tmp/v2','/home/claude/sports-prediction-app/manager/tools/figures']; import numpy as np,hb,trimesh,build_people as bp; from PIL import Image,ImageFilter; from scipy.sparse import coo_matrix,diags; from scipy.sparse.csgraph import dijkstra
from cut import near,bt,R
O=hb.D; hb.D='/tmp/bd/orig/'; hb.KIND['v']=('<f4',2); hb.KIND['j']=('<i4',3); hb.KIND['f']=('<i4',3); K=hb.load('kit'); k=np.round(K['c'][:,1]*10).astype(int); T=K['i'][:,[0,2,1]]; hb.D=O
st_=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); P=K['p'].astype(float).copy(); H={}
def adj(f,n): e=np.unique(np.sort(np.r_[f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],1),axis=0); A=coo_matrix((np.ones(len(e)*2),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(n,n)).tocsr(); return e,diags(1/np.asarray(A.sum(1)).ravel())@A
for name,part in (('shorts',3),('shirt',1)):
    s=np.load(f'/tmp/bd/sim_{name}.npz'); d=np.load(f'/tmp/bd/cut_{name}.npz'); f=s['f']; n=len(s['p']); n0=int(s['n']); f0=d['f']; eu=np.unique(np.sort(np.r_[f0[:,[0,1]],f0[:,[1,2]],f0[:,[2,0]]],1),axis=0); st=np.r_[d['start'],(d['start'][eu[:,0]]+d['start'][eu[:,1]])/2]
    e,A=adj(f,n); ln=np.linalg.norm(st[e[:,0]]-st[e[:,1]],axis=1); x=np.sort(np.r_[f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],1); ed,ct=np.unique(x,axis=0,return_counts=True); bo=np.unique(ed[ct==1]); bo=bo[~((st[bo,1]>1.46)&(np.abs(st[bo,0])<.14))] if part==1 else bo[st[bo,1]<.8]
    dist=dijkstra(coo_matrix((ln,(e[:,0],e[:,1])),shape=(n,n)).tocsr(),directed=False,indices=bo,min_only=True)
    D=s['p']-st; soft=D.copy(); 
    for _ in range(3): soft=.5*soft+.5*(A@soft)
    low=soft.copy()
    for _ in range(90): low=.4*low+.6*(A@low)
    high=soft-low; keep=np.full(n,.95) if part==3 else .72+.28*st_(1.0,1.2,st[:,1])
    keep*=st_(.020,.060,dist) if part==3 else st_(.035,.15,dist)*st_(.0,.05,dist)
    if part==3: keep*=1-.8*np.clip(1-np.abs(st[:,0])/.05,0,1)*(st[:,1]<.88)
    q=st+.30*low*(st_(.0,.05,dist)[:,None])+high*keep[:,None]
    ring=np.zeros(n,bool)
    if part==1: q0=st.copy(); r=st_(1.475,1.505,st[:,1])*(np.abs(st[:,0])<.12); q=q*(1-r)[:,None]+q0*r[:,None]; 
    for _ in range(6):
        c,nn,dd=near(q); mv=np.maximum(.0045-dd,0)[:,None]*nn; 
        if part==1: mv*=(1-r)[:,None]
        q+=mv
    H[part]=dict(p=q,f=f,n0=n0,ids=d['ids'],w=d['w'],f0=f0,eu=eu); P[d['ids']]=q[:n0][d['w']]; print(name,'low',q[:,1].min().round(3),q[:,1].max().round(3))
# the socks: close around the new calf, the turned top a little thicker
ids=np.where(k==4)[0]; q=P[ids].copy(); old=q.copy(); f=np.searchsorted(ids,T[k[T[:,0]]==4]); _,A=adj(f,len(ids)); x=np.zeros_like(q); y=q[:,1]; ank=st_(.17,.11,y)
for r in range(60):
    c,nn,d=near(q+x); want=.0042+.0022*st_(.385,.395,y); x+=((want-d)*(1-ank))[:,None]*nn*.7
    _,i,inv=np.unique(old.round(4),axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); cnt=np.bincount(inv); x=np.stack([np.bincount(inv,x[:,a])/cnt for a in range(3)],1)[inv]
    if r<45: x=.6*x+.4*(A@x)
P[ids]=q+x; P[ids,1]-=.006*st_(.38,.44,y)
# joints: as the old cloth had them at the nearest place
W=np.zeros((len(P),22)); np.add.at(W,(np.arange(len(P))[:,None],K['b']),K['w'])
oldall=K['p']; 
for part in (1,3,4):
    t=T[k[T[:,0]]==part]; m=trimesh.Trimesh(oldall,t,process=False); i=np.where(k==part)[0]; c,_,fi=trimesh.proximity.closest_point(m,P[i]); b=np.clip(trimesh.triangles.points_to_barycentric(m.triangles[fi],c),0,1); b/=b.sum(1,keepdims=True); new=(W[t[fi]]*b[:,:,None]).sum(1); _,A=adj(np.searchsorted(i,t),len(i))
    for _ in range(4): new=.5*new+.5*(A@new)
    _,inv=np.unique(oldall[i].round(4),axis=0,return_inverse=True); inv=inv.ravel(); cnt=np.bincount(inv)[:,None]; g=np.zeros((inv.max()+1,22)); np.add.at(g,inv,new); W[i]=(g/cnt)[inv]
b=np.argsort(-W,1)[:,:4]; w=np.take_along_axis(W,b,1); w/=w.sum(1,keepdims=True)
kit=dict(p=P,n=bp.smooth(P,T),i=T,u=np.c_[K['u'][:,0],1-K['u'][:,1]],b=b,w=w,k=k,d=np.zeros((len(P),0)),place=K['v'],mid=K['j'][:,[0,2,1]] if 'j' in K else None,far=K['f'][:,[0,2,1]] if 'f' in K else None)
s=dict(np.load('/tmp/bd/skin.npz')); s['k']=np.zeros(len(s['p'])); q=s['d'].reshape(len(s['p']),2,3); import boot; boots=boot.boots(); h0=hb.load('head00'); h0=dict(p=h0['p'],i=h0['i'][:,[0,2,1]])
wide={**s,'p':s['p']+q[:,1],'n':bp.norm(s['n']+s['dn'][1])}; print('shade'); ao=bp.sky(kit,[s,boots,h0]); kit['c']=np.c_[ao,K['c'][:,1:]]; s['c']=np.c_[bp.sky(wide,[kit,boots,h0]),np.zeros((len(s['p']),2)),np.ones(len(s['p']))]
boots['c']=np.c_[bp.sky(boots,[kit,s]),hb.orig('boots')['c'][:,1:]]; bp.OUT=O; bp.write('boots',boots); bp.write('kit',kit); bp.write('skin',s)
# ---- the folds that are finer than the points go into the picture
S=1024; tn=bp.across(kit); N=kit['n']; pic=np.asarray(Image.open('/tmp/bd/orig/kit_n.webp').convert('RGB')).astype(float)/255; new=pic.copy(); done=np.zeros((S,S),bool); sock=done.copy()
for part in (1,3):
    h=H[part]; hp,hf,n0=h['p'],h['f'],h['n0']; hn=bp.smooth(hp,hf); em={(int(a),int(b)):n0+i for i,(a,b) in enumerate(h['eu'])}; w_=np.full(len(P),-1); w_[h['ids']]=h['w']; depth=hp-(lambda z:z)(hp); _,A=adj(hf,len(hp)); lo=hp.copy()
    for _ in range(14): lo=.5*lo+.5*(A@lo)
    cav=((hp-lo)*hn).sum(1)      # + stands out, - lies in a fold
    for t in T[k[T[:,0]]==part]:
        uv=K['u'][t]*S; a0,b0=np.floor(uv.min(0)).astype(int)-1,np.ceil(uv.max(0)).astype(int)+1; X,Y=np.meshgrid(np.arange(max(a0[0],0),min(b0[0],S)),np.arange(max(a0[1],0),min(b0[1],S))); 
        if X.size==0 or X.size>40000: continue
        M=np.array([uv[1]-uv[0],uv[2]-uv[0]]).T; de=np.linalg.det(M)
        if abs(de)<1e-9: continue
        l=np.linalg.solve(M,np.stack([X.ravel()+.5-uv[0,0],Y.ravel()+.5-uv[0,1]])); l1,l2=l; l0=1-l1-l2; tol=1.0/np.sqrt(abs(de)); inn=(l0>-tol)&(l1>-tol)&(l2>-tol); strict=(l0>=0)&(l1>=0)&(l2>=0); yy,xx=Y.ravel(),X.ravel(); use=inn&(strict|~done[yy,xx]); 
        if not use.any(): continue
        L=np.clip(np.stack([l0,l1,l2],1)[use],0,1); L/=L.sum(1,keepdims=True); v=w_[t]
        try: m=[em[tuple(sorted((int(v[a]),int(v[b]))))] for a,b in ((0,1),(1,2),(2,0))]
        except KeyError: continue
        # which of the four small ones
        big=L.argmax(1); mx=L.max(1); r=np.zeros((len(L),3)); rc=np.zeros(len(L)); C=[(v[0],m[0],m[2]),(m[0],v[1],m[1]),(m[2],m[1],v[2])]
        for g in range(3):
            q=(mx>=.5)&(big==g); z=L[q]*2; z[:,g]=L[q][:,g]*2-1; r[q]=z@hn[list(C[g])]; rc[q]=z@cav[list(C[g])]
        q=mx<.5; z=1-2*L[q]; r[q]=z@hn[[m[1],m[2],m[0]]]; rc[q]=z@cav[[m[1],m[2],m[0]]]
        n_=bp.norm(L@N[t]); ta=L@tn[t][:,:3]; ta=bp.norm(ta-n_*(ta*n_).sum(1,keepdims=True)); bi=np.cross(n_,ta)*tn[t][0,3]; dn=np.maximum((r*n_).sum(1),.25); sx,sy=(r*ta).sum(1)/dn,(r*bi).sum(1)/dn
        new[yy[use],xx[use]]=np.c_[np.clip(sx/1.55/2+.5,0,1),np.clip(sy/1.55/2+.5,0,1),np.clip(.93+rc*70,.35,1)]; done[yy[use],xx[use]]|=True
for t in T[k[T[:,0]]==4]:
    uv=K['u'][t]*S; lo_=np.floor(uv.min(0)).astype(int); hi_=np.ceil(uv.max(0)).astype(int)
    if (hi_-lo_).max()<120: done[max(lo_[1],0):hi_[1]+1,max(lo_[0],0):hi_[0]+1]|=False; sock[max(lo_[1],0):hi_[1]+1,max(lo_[0],0):hi_[0]+1]=True
sock&=~done; new[sock]=np.c_[.5+(new[sock][:,:2]-.5)*.42,1-(1-new[sock][:,2:])*.45]
im=Image.fromarray((new*255).round().clip(0,255).astype('uint8')); im.save('/tmp/bd/kit_n.png'); im.save(O+'kit_n.webp','WEBP',quality=94,method=5); print('picture',done.mean().round(3),'slope',np.abs(new[done][:,:2]-.5).mean(0).round(3))
for x in 'cn': Image.open(f'/tmp/bd/skin_{x}.png').save(O+f'skin_{x}.webp','WEBP',quality=93 if x=='n' else 90,method=5)
