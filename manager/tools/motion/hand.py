# pieces made by hand and cut from the recordings: the keeper's dive, the sliding tackle
from base import *
import base
def piece(P, Q, a=0, z=None, win=31, dy=0, root=None): return base.piece(P, Q, a, z, win, dy, root)
# ---- pieces played on demand: kicks, header, falls, cheers, the keeper's dive ----
def aim(b, d, Qw, twist=0):
    """world turn that points joint b's rest direction towards d"""
    nx={'L UpperArm':'L Forearm','L Forearm':'L Hand','R UpperArm':'R Forearm','R Forearm':'R Hand','L Thigh':'L Calf','L Calf':'L Foot','R Thigh':'R Calf','R Calf':'R Foot'}[b]
    r=BP[BONES.index(nx)]-BP[BONES.index(b)]; return between(r,np.array(d,float))
def kick0(n,span=(-.62,.75)):
    P,Q=get(n); X=fk(P,Q); v=np.linalg.norm(np.gradient(X,axis=0),axis=2)*30; t=int(v[:,20].argmax())        # right foot at its fastest: just after the ball is hit
    V=np.gradient(X[:,20],axis=0)*30; c=t; a=max(0,c+int(round(span[0]*30))); z=min(len(P),c+int(round(span[1]*30)))
    p=piece(P,Q,a/30,z/30); f=c-a; toe=X[c,21]; ft=X[c,20]
    # where the ball lies and where it goes, seen from the player's own point
    hips=qrot(Q[:,0],np.tile([0,0,1.],(len(P),1)))+qrot(Q[:,3],np.tile([0,0,1.],(len(P),1))); yaw=smooth(np.unwrap(np.arctan2(hips[:,0],hips[:,2])),31)[c]; xz=smooth(P[:,[0,2]],31)[c]
    vv=(V[c]+V[min(c+1,len(V)-1)])[[0,2]]; vv=vv/np.linalg.norm(vv); d=toe[[0,2]]+vv*.17-xz; cs,sn=np.cos(yaw),np.sin(yaw); loc=[d[0]*cs-d[1]*sn,d[0]*sn+d[1]*cs]; vl=[vv[0]*cs-vv[1]*sn,vv[0]*sn+vv[1]*cs]
    p['hit']=f; p['ball']=[round(float(loc[0]),3),round(float(loc[1]),3)]; p['dir']=round(float(np.arctan2(vl[0],vl[1])),3); return p
def dive():
    """the keeper's dive to his left: recorded crouch, a flight made by hand from the laws of falling, then the recorded getting up"""
    P0,Q0=get('78_27'); a=int(2.2*30); P1,Q1=get('140_04')
    f=qrot(Q0[a],np.array([0,0,1.]))[0]; y0=np.arctan2(f[0],f[2]); r=yawq(np.array(-y0)); crouch=qmul(np.tile(r,(22,1)),Q0[a])
    rot=lambda ax,deg: np.concatenate([[np.cos(np.radians(deg)/2)],np.sin(np.radians(deg)/2)*np.array(ax,float)])
    def pose(roll, armL, armR, thL, caL, thR, caR, lean=0, turn=0, head=0):
        """roll to the left about the forward axis; limbs given in the body's own axes"""
        B=qmul(rot([0,0,1],-roll),qmul(rot([0,1,0],turn),rot([1,0,0],lean))); W=np.zeros((22,4)); W[:]=B
        W[1]=qmul(B,rot([1,0,0],4)); W[2]=qmul(B,rot([1,0,0],7)); W[3]=qmul(B,rot([1,0,0],9)); W[4]=qmul(B,rot([1,0,0],2)); W[5]=qmul(qmul(B,rot([0,1,0],head)),rot([1,0,0],-8))
        for b,d in (('L UpperArm',armL[0]),('L Forearm',armL[1]),('R UpperArm',armR[0]),('R Forearm',armR[1]),('L Thigh',thL),('L Calf',caL),('R Thigh',thR),('R Calf',caR)): W[BONES.index(b)]=qmul(B,aim(b,d,None))
        W[6]=qmul(B,rot([0,0,1],22)); W[10]=qmul(B,rot([0,0,1],-22)); W[9]=W[8]; W[13]=W[12]; W[16]=qmul(W[15],rot([1,0,0],28)); W[20]=qmul(W[19],rot([1,0,0],28)); W[17]=W[16]; W[21]=W[20]; return W
    up=lambda x,z:([x*.55,1,z],[x*.15,1,z+.12])
    keys=[(0.0,crouch,[0,P0[a,1],0]),
      (0.16,pose(16,([.75,.1,.55],[.35,.55,.7]),([-.45,-.05,.75],[-.05,.6,.75]),[.30,-1,.55],[.05,-1,-.55],[-.42,-1,.38],[-.1,-1,-.5],lean=16),[.16,.66,.05]),
      (0.30,pose(44,([.72,.72,.35],[.4,1,.35]),([-.3,.55,.7],[.25,1,.5]),[.12,-1,.62],[0,-1,-.75],[-.30,-1,.05],[-.05,-1,-.12],lean=8,head=12),[.55,.86,.10]),
      (0.46,pose(74,up(.55,.18),up(-.1,.30),[.10,-1,.45],[0,-1,-.75],[-.16,-1,-.10],[-.03,-1,-.25],head=16),[1.18,.93,.12]),
      (0.62,pose(86,up(.35,.14),up(-.05,.24),[.05,-1,.30],[0,-1,-.55],[-.10,-1,-.12],[0,-1,-.45],head=14),[1.80,.62,.12]),
      (0.76,pose(93,up(.25,.22),up(-.05,.30),[.05,-1,.35],[0,-1,-.45],[-.05,-1,.02],[0,-1,-.6],head=10),[2.18,.21,.12]),
      (0.98,pose(95,([.2,.75,.7],[.0,.5,1.]),([-.1,.55,.85],[.1,.35,1.]),[.0,-1,.75],[0,-1,-.7],[-.05,-1,.45],[0,-1,-.7],lean=6,head=4),[2.42,.175,.12]),
      (1.45,pose(96,([.2,.6,.8],[.0,.2,1.]),([-.1,.4,.9],[.1,.1,1.]),[.0,-1,.9],[0,-1,-.8],[-.05,-1,.6],[0,-1,-.8],lean=9,head=0),[2.50,.17,.12])]
    n=int(keys[-1][0]*30)+1; T=np.arange(n)/30; kt=np.array([k[0] for k in keys]); QQ=np.zeros((n,22,4)); PP=np.zeros((n,3))
    from scipy.interpolate import PchipInterpolator
    PP=PchipInterpolator(kt,np.array([k[2] for k in keys]))(T); KQ=smooth_signs(np.array([k[1] for k in keys])); QQ=PchipInterpolator(kt,KQ)(T); QQ/=np.linalg.norm(QQ,axis=-1,keepdims=True)
    # getting up: the recording starts lying on the side; turn it so that he lies the same way
    b0=int(2.5*30); b1=int(7.4*30); P1,Q1=P1[b0:b1],Q1[b0:b1]
    spine=lambda Q: qrot(Q[0],np.array([[0,1.,0]]))[0]; s0=spine(QQ[-1:,0]); s1=spine(Q1[:1,0]); y=np.arctan2(s0[0],s0[2])-np.arctan2(s1[0],s1[2]); r=yawq(np.array(y)); Q1=qmul(np.tile(r,Q1.shape[:2]+(1,)),Q1); p1=P1-P1[0]; p1=qrot(np.tile(r,(len(P1),1)),p1); p1[:,1]=P1[:,1]; 
    sp=1.55; m=int(len(P1)/sp); ii=np.minimum((np.arange(m)*sp).astype(int),len(P1)-1); Q1,p1=Q1[ii],p1[ii]; p1[:,[0,2]]+=PP[-1][[0,2]]
    k=14; w=np.linspace(0,1,k)[:,None]; w=w*w*(3-2*w)                      # a soft change from the made pose to the recorded one
    Qa=np.concatenate([QQ,np.zeros((m-0,22,4))]); Pa=np.concatenate([PP,np.zeros((m,3))]); Qa[n:]=Q1; Pa[n:]=p1
    last=QQ[-1]; 
    for j in range(k):
        q=Qa[n+j]; s=np.sign(np.sum(q*last,-1,keepdims=True)); s[s==0]=1; q=q*s; q=last*(1-w[j])+q*w[j]; Qa[n+j]=q/np.linalg.norm(q,axis=-1,keepdims=True); Pa[n+j]=PP[-1]*(1-w[j])+Pa[n+j]*w[j]
    return Pa,smooth_signs(Qa)
def slide():
    """a sliding tackle on the left hip, right foot at the ball: made by hand, limbs given as directions on the pitch (x to his left, y up, z the way he runs)"""
    rot=lambda ax,deg: np.concatenate([[np.cos(np.radians(deg)/2)],np.sin(np.radians(deg)/2)*np.array(ax,float)])
    inv=lambda q: q*np.array([1,-1,-1,-1.])
    def pose(lean, roll, armL, armR, thL, caL, thR, caR, turn=0, curl=0, head=0, toe=28):
        B=qmul(rot([0,1,0],turn),qmul(rot([0,0,1],-roll),rot([1,0,0],lean))); W=np.zeros((22,4)); W[:]=B
        for b,k in ((1,.3),(2,.6),(3,1.),(4,1.),(5,1.)): W[b]=qmul(B,rot([1,0,0],curl*k))
        W[5]=qmul(W[4],rot([1,0,0],head))
        def to(b,d,frame):
            d=np.array(d,float); d/=np.linalg.norm(d); W[BONES.index(b)]=qmul(frame,aim(b,qrot(inv(frame)[None],d[None])[0],None))
        T=W[3]
        for b,d,f in (('L UpperArm',armL[0],T),('L Forearm',armL[1],T),('R UpperArm',armR[0],T),('R Forearm',armR[1],T),('L Thigh',thL,B),('L Calf',caL,B),('R Thigh',thR,B),('R Calf',caR,B)): to(b,d,f)
        W[6]=W[10]=T; W[9]=W[8]; W[13]=W[12]; W[16]=qmul(W[15],rot([1,0,0],toe)); W[20]=qmul(W[19],rot([1,0,0],toe)); W[17]=W[16]; W[21]=W[20]; return W
    keys=[
      (0.00,pose(-4,0,([.35,-1,-.45],[.15,-.5,.75]),([-.35,-1,.35],[-.1,.1,1]),[.05,-1,-.05],[0,-1,-.75],[-.05,-.75,.75],[0,-1,.10],toe=10),[0,.88,0]),
      (0.14,pose(-22,6,([.7,-.8,-.5],[.4,-.7,.2]),([-.75,-.55,.2],[-.45,.2,.85]),[.16,-.80,.62],[.05,-.55,-.85],[-.05,-.42,.92],[0,-.42,.92],curl=10),[0,.62,.86]),
      (0.28,pose(-44,14,([.45,-.75,-.55],[.25,-.9,-.35]),([-.9,-.1,.15],[-.6,.5,.55]),[.42,-.16,.90],[-.62,-.10,-.72],[-.06,-.07,1],[0,-.06,1],curl=26,head=14),[0,.21,1.72]),
      (0.55,pose(-50,16,([.40,-.75,-.60],[.25,-.92,-.25]),([-.9,.15,.2],[-.5,.75,.45]),[.44,-.10,.90],[-.64,-.06,-.72],[-.06,-.03,1],[0,-.05,1],curl=30,head=16),[0,.165,2.95]),
      (0.80,pose(-40,12,([.40,-.80,-.50],[.25,-.92,-.25]),([-.8,-.1,.5],[-.35,.35,.85]),[.40,-.08,.92],[-.55,-.10,-.80],[-.08,.42,.90],[0,-.80,.55],curl=28,head=12),[0,.175,3.50]),
      (1.02,pose(6,6,([.45,-.85,-.10],[.25,-.92,.25]),([-.35,-.6,.75],[-.05,-.2,1]),[.22,-.55,.62],[-.10,-.42,-.90],[-.10,.02,1],[0,-1,-.12],curl=22,head=-6),[0,.42,3.72]),
      (1.28,pose(20,0,([.30,-.95,-.15],[.12,-.7,.65]),([-.30,-.95,.10],[-.12,-.45,.85]),[.10,-.92,.30],[0,-.75,-.70],[-.08,-.80,.62],[0,-1,-.28],curl=12,head=-8,toe=14),[0,.76,3.98]),
      (1.50,pose(8,0,([.25,-1,-.1],[.10,-.85,.5]),([-.25,-1,.05],[-.10,-.8,.55]),[.06,-1,.10],[0,-1,-.30],[-.06,-1,.30],[0,-1,-.22],curl=6,toe=6),[0,.90,4.45])]
    n=int(keys[-1][0]*30)+1; T=np.arange(n)/30; kt=np.array([k[0] for k in keys])
    from scipy.interpolate import PchipInterpolator
    PP=PchipInterpolator(kt,np.array([k[2] for k in keys]))(T); KQ=smooth_signs(np.array([k[1] for k in keys])); QQ=PchipInterpolator(kt,KQ)(T); QQ/=np.linalg.norm(QQ,axis=-1,keepdims=True)
    X=fk(PP,QQ); fat=np.full(22,.07); fat[[0,1]]=.13; fat[[2,3]]=.13; fat[[16,20]]=.05; fat[[17,21]]=.012; fat[[9,13,8,12]]=.035; low=(X[:,:,1]-fat).min(1); PP[:,1]+=smooth(np.maximum(0,-low),7).clip(0); stand=np.minimum(X[:,17,1],X[:,21,1])-.012
    return PP,smooth_signs(QQ)
