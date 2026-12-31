"""the athletic body, moved into the game's own joints -> /tmp/bd/body.npz (all of it: also what the shirt hangs on)"""
import numpy as np, json, sys, trimesh; sys.path.insert(0,'/tmp/v2'); import hb
z=np.load('/tmp/bd/mh.npz'); P=z['p'].astype(float); N=[str(x) for x in z['names']]; H=dict(zip(N,z['head'].astype(float))); w=z['w'].astype(float); par=dict(zip(N,[str(x) for x in z['parent']]))
B=json.load(open(hb.D+'bones.json')); G={n:np.array(p,float) for n,p in zip(B['bones'],B['bind'])}
nm=lambda x:x/np.linalg.norm(x)
def turn(a,b):
    a,b=nm(a),nm(b); v=np.cross(a,b); c=a@b; K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]); return np.eye(3)+K+K@K/(1+c)
def seg(a,b,A,B_,thick):
    d=nm(b-a); L=np.linalg.norm(B_-A)/np.linalg.norm(b-a); S=thick*np.eye(3)+(L-thick)*np.outer(d,d); M=turn(b-a,B_-A)@S; return M,A-M@a
def grp(n):
    b=n.rsplit('.',1)[0]; s=n.rsplit('.',1)[1] if '.' in n else ''
    for k,t in (('upperarm','ua'),('lowerarm','fa'),('wrist','ha'),('metacarpal','ha'),('finger','ha'),('upperleg','th'),('lowerleg','ca'),('foot','fo'),('toe','fo'),('clavicle','cl'),('shoulder','cl')):
        if b.startswith(k): return t+s
    return 'neck' if b.startswith('neck') else 'to' if b.startswith(('spine','pelvis','breast','root')) else 'head'
TW=float(sys.argv[1]) if len(sys.argv)>1 else -1
gr=[grp(n) for n in N]; T={}
o=hb.orig('skin'); op=o['p']
for s,S,g in (('L','L',1),('R','R',-1)):
    f=np.array([g,1,1.]); q=lambda n:H[n+'.L']*f
    T['ua'+s]=seg(q('upperarm01'),q('lowerarm01'),G[S+' UpperArm'],G[S+' Forearm'],.90)
    T['fa'+s]=seg(q('lowerarm01'),q('wrist'),G[S+' Forearm'],G[S+' Hand'],1.0)
    T['th'+s]=seg(q('upperleg01'),q('lowerleg01'),G[S+' Thigh'],G[S+' Calf'],.97)
    T['ca'+s]=seg(q('lowerleg01'),q('foot'),G[S+' Calf'],G[S+' Foot'],.98)
    M=T['ca'+s][0]; T['fo'+s]=(M,G[S+' Foot']-M@q('foot'))
    # the hand: its own turn, so that fingers and palm lie as the old hand's did (the joints of the wrist expect it)
    wr=G[S+' Hand']; h=op[(op[:,0]*g>.55)&(op[:,1]>.6)&(op[:,1]<1.05)]; tip=h[np.argsort(h[:,1])[:12]].mean(0); hc=h[np.linalg.norm(h-wr,axis=1)<.10]
    c=np.linalg.svd(hc-hc.mean(0))[2][2]; c=c if c[0]*g>0 else -c
    r_=np.linalg.norm(h-wr,axis=1); ax=nm(h[(r_>.070)&(r_<.105)].mean(0)-wr); print('old tip dir',nm(tip-wr).round(2),'knuckles',ax.round(2)); pn=nm(c-(c@ax)*ax)
    kn=[q(f'finger{i}-1') for i in (2,3,4,5)]; mt=q('finger3-3'); a2=nm(np.mean([q(f'finger{i}-1') for i in (1,2,3,4,5)],0)*.35+np.mean(kn,0)*.65-q('wrist')); acr=kn[0]-kn[3]; p2=nm(np.cross(a2,acr)); p2=p2 if (p2@(T['fa'+s][0].T@pn))>0 else -p2; p2=nm(p2-(p2@a2)*a2)
    F1=np.c_[a2,p2,np.cross(a2,p2)]; F2=np.c_[ax,pn,np.cross(ax,pn)]; k=.98; fx=np.radians(-20); tw=np.radians(26)*g*TW; K_=lambda a:np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]]); ro=lambda a,t:np.eye(3)+np.sin(t)*K_(nm(a))+(1-np.cos(t))*K_(nm(a))@K_(nm(a)); M=ro(ax,tw)@ro(np.cross(ax,-pn),fx)@F2@F1.T*k; T['ha'+s]=(M,wr-M@q('wrist')); 
    if g==1: print('hand axis',ax.round(2),'palm',pn.round(2),'old thumb side',(op[(op[:,0]>.5)&(op[:,2]>.12)].mean(0)).round(3),'new',(M@q('finger1-3')+T['haL'][1]).round(3),'tip old',tip.round(3),'new',(M@mt+T['haL'][1]).round(3))
hip,ne=H['upperleg01.L'],H['neck01']; sy=(G['Neck'][1]-G['Pelvis'][1])/(ne[1]-hip[1]); sx=G['L UpperArm'][0]/H['upperarm01.L'][0]
M=np.diag([sx,sy,.95]); T['to']=(M,np.array([0,G['Pelvis'][1]-sy*hip[1],-.012])); print('torso scale',sx.round(3),sy.round(3))
for s,g in (('L',1),('R',-1)): 
    f=np.array([g,1,1.]); T['cl'+s]=T['to']
T['neck']=(np.eye(3)*.95,G['Neck']-.95*H['neck01']); T['head']=T['neck']
W={k:np.zeros(len(P)) for k in T}
for i,k in enumerate(gr): W[k]+=w[:,i]
tot=sum(W.values()); tot[tot<1e-6]=1; Q=sum((W[k]/tot)[:,None]*(P@T[k][0].T+T[k][1]) for k in T)
st=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); ax=np.abs(Q[:,0]); Q[:,1]-=.018*st(.09,.185,ax)*(1-st(.24,.33,ax))*st(1.36,1.44,Q[:,1]); Q[:,0]*=1-.035*st(.10,.20,ax)*st(1.05,1.2,Q[:,1])*(1-st(.24,.36,ax))
names=B['bones']; to={'ua':'UpperArm','fa':'Forearm','ha':'Hand','th':'Thigh','ca':'Calf','fo':'Foot','cl':'Clavicle'}; V=np.zeros((len(P),22))
for k in T:
    if k[:2] in to and k not in('to',): V[:,names.index(k[2]+' '+to[k[:2]])]+=W[k]/tot
y=Q[:,1]; st=lambda a,b,x:np.clip((x-a)/(b-a),0,1)
V[:,names.index('Spine2')]+=W['to']/tot; V[:,names.index('Neck')]+=W['neck']/tot; V[:,names.index('Head')]+=W['head']/tot
fin={n:w[:,i] for i,n in enumerate(N) if n.startswith('finger')}
J={n:(T[gr[i]][0]@z['head'][i]+T[gr[i]][1]) for i,n in enumerate(N) if n.startswith(('finger','meta','wrist'))}; E={n:(T[gr[i]][0]@z['tail'][i]+T[gr[i]][1]) for i,n in enumerate(N) if n.startswith('finger')}
np.savez('/tmp/bd/body.npz',p=Q,f=z['f'],u=z['u'],inb=z['inb'],v=V,fin=np.array(list(fin.values())),finn=np.array(list(fin)),jn=np.array(list(J)),j=np.array(list(J.values())),en=np.array(list(E)),e=np.array(list(E.values())))
F=z['f']; tri=np.r_[F[:,[0,1,2]],F[:,[0,2,3]]]; tm=trimesh.Trimesh(Q,tri,process=False)
K=hb.orig('kit'); part=np.round(K['c'][:,1]*10); used=np.unique(tri); qq=trimesh.proximity.ProximityQuery(trimesh.Trimesh(Q,tri,process=True))
for k,nme in ((1,'shirt'),(3,'shorts'),(4,'sock')):
    d=qq.signed_distance(K['p'][part==k]); print(nme,'inside the body',(d>0).mean().round(3),'gap mm',(np.percentile(-d,[5,25,50,75,95])*1000).round(0))
