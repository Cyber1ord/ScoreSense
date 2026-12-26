# one voice, four tempers, and pieces that are cut out of whole sentences so that a name fits in
from vox import *
import pyworld as pw
from scipy.signal import butter,sosfilt,lfilter
A='bm_george'; B=(('bm_daniel',.6),('bm_lewis',.4))
#        speed  up   wide  nadd stretch tilt(dB) loud
MOOD={0:(1.12,1.00,1.00,0.0,1.00,0.0,.078),1:(1.17,1.09,1.08,0.1,1.00,1.0,.088),2:(1.22,1.24,1.10,0.3,1.02,2.5,.105),3:(1.13,1.40,1.02,0.6,1.22,4.0,.125)}
MOODB={0:(1.12,1.00,1.05,0.0,1.00,0.0,.078),1:(1.15,1.08,1.12,0.1,1.00,1.0,.086)}
V=None
def vox():
    global V
    if V is None: V=Vox(1)
    return V
def tokens(ph): return len(vox().t.tokenize(ph))
VOW=set('ɑɒaɔəɛɜɪiʊuʌeoɐæ')
def make(ph,mood=0,voice='a',cut=None,stretch=None):
    """ph: the sounds. cut=(from,to): only this part of the string comes back"""
    v=A if voice=='a' else B; sp,up,wide,na,st,tilt,loud=(MOOD if voice=='a' else MOODB)[mood]
    n=tokens(ph); dm=np.ones(n+2,np.float32)
    if st!=1 or stretch:
        # the strong vowel of the last word grows, the others stay as they are
        last=ph.rfind('ˈ',0,cut[1] if cut and cut[1]<len(ph) else len(ph)); k=0; inside=False
        for i,c in enumerate(ph):
            if tokens(c)==0: continue
            k+=1
            if i==last: inside=True
            elif inside and c in VOW|{'ː'}: dm[k]=stretch if stretch else st
            elif inside and dm[k-1]!=1: inside=False
    x,d,f,e=vox().raw(ph,v,sp,dmul=dm)
    if up!=1 or wide!=1 or na:
        vo=f>45; m=np.exp(np.log(f[vo]).mean()) if vo.any() else 120
        g=np.where(vo,m*up*(np.maximum(f,1)/m)**wide,f); g=np.minimum(g,340); x,d,f,e=vox().raw(ph,v,sp,dmul=dm,fmul=np.where(vo,g/np.maximum(f,1),1),nadd=[na])
    t=np.maximum(0,np.concatenate([[0],np.cumsum(d)])*600-int(.066*R)) # what is heard comes a little before what is planned
    if cut:
        a,b=cut; i=1+tokens(ph[:a]); j=1+tokens(ph[:b])
        p,q=int(t[i]) if a>0 else 0, int(t[j]) if b<len(ph) else len(x)
        def quiet(at,lo,hi):
            w=int(.008*R); best=(9e9,at)
            for s in range(max(w,at-lo),min(len(x)-w,at+hi),w//3):
                z=float(np.sqrt((x[s-w:s+w]**2).mean()))+abs(s-at)/R*.15
                if z<best[0]: best=(z,s)
            return best[1]
        if a>0: p=quiet(p,int(.03*R),int(.02*R))
        if b<len(ph): q=quiet(q,int(.03*R),int(.04*R))
        x=x[p:q]
    return finish(x,tilt,loud,.004,.006)
_hp=butter(2,95,'hp',fs=R,output='sos')
def shelf(x,db,f0=1500):
    if not db: return x
    a=10**(db/40); w=2*np.pi*f0/R; al=np.sin(w)/2*np.sqrt(2); c=np.cos(w); sq=2*np.sqrt(a)*al
    b0=a*((a+1)+(a-1)*c+sq); b1=-2*a*((a-1)+(a+1)*c); b2=a*((a+1)+(a-1)*c-sq); a0=(a+1)-(a-1)*c+sq; a1=2*((a-1)-(a+1)*c); a2=(a+1)-(a-1)*c-sq
    return lfilter(np.array([b0,b1,b2])/a0,np.array([1,a1/a0,a2/a0]),x)
def finish(x,tilt=0,loud=.09,u0=.004,u1=.006):
    x=np.asarray(x,np.float64); x=sosfilt(_hp,x); x=shelf(x,tilt+1.5)
    e=np.abs(x); m=e.max()
    if m<1e-4: return np.zeros(10)
    x=x[max(0,np.where(e>m*u0)[0][0]-int(.006*R)):np.where(e>m*u1)[0][-1]+int(.02*R)]
    # like in a studio: the loud parts are held back a little
    w=int(.012*R); env=np.sqrt(np.convolve(x*x,np.ones(w)/w,'same')+1e-9); th=np.sqrt((x*x).mean())*.9; g=np.where(env>th,(th/env)**.45,1); g=np.convolve(g,np.ones(w)/w,'same'); x=x*g
    x=x*(loud/np.sqrt((x*x).mean())); p=np.abs(x).max()
    if p>.96: x=np.tanh(x/.96*1.0)*.96/np.tanh(1.0) if p<1.6 else x*(.96/p)
    a=int(.004*R); b=int(.012*R); x[:a]*=np.linspace(0,1,a); x[-b:]*=np.linspace(1,0,b); return x
CARTER='kˈɑːtə'
def piece(t,mood,voice,before,after):
    """a piece of a sentence: before/after = a name stands there"""
    s=t
    if before: s='Carter '+s[0].lower()+s[1:] if not re.match(r"^(I|I'|He|She|They)\b",s) else 'Carter '+s
    if after: s=s.rstrip('.')+' Carter.' if not s.rstrip().endswith(',') else s+' Carter.'
    ph=ipa(s,'en-gb'); a,b=0,len(ph)
    if before:
        k=ph.find(CARTER); assert k>=0,(s,ph); a=k+len(CARTER)
        while a<len(ph) and ph[a]==' ': a+=1
    if after:
        k=ph.rfind(CARTER); assert k>=0,(s,ph); b=k
        while b>0 and ph[b-1] in ' ': b-=1
    return make(ph,mood,voice,(a,b) if before or after else None)
