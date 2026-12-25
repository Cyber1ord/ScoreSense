"""The pitch of the line-up page: ui/pitch.webp   (python3 tools/make_pitch.py)"""
import pathlib
import numpy as np, cv2
rng=np.random.default_rng(3); W,H=2520,1690; L=W/1.08; B=H/1.12; x0=(W-L)/2; y0=(H-B)/2; m=L/105.
yy,xx=np.mgrid[0:H,0:W].astype(np.float32); s=((xx-x0)/(L/18)).astype(int)%2; base=np.where(s[...,None]==0,np.array([62,132,58.]),np.array([54,118,50.]))   # rgb
n=cv2.GaussianBlur(rng.normal(size=(H,W)).astype(np.float32),(0,0),1.1); n/=n.std(); big=cv2.GaussianBlur(rng.normal(size=(H//16+1,W//16+1)).astype(np.float32),(0,0),5); big=cv2.resize(big/big.std(),(W,H)); base=base*(1+.045*n[...,None]+.035*big[...,None])
d=np.hypot((xx-W*.52)/(W*.62),(yy-H*.42)/(H*.72)); base*=(1.18-.42*np.clip(d,0,1.4)[...,None]**1.6)
line=np.zeros((H,W),np.uint8); t=max(3,int(.17*m)); P=lambda a,b:(int(x0+a*m),int(y0+b*m*B/(68*m)))
sy=B/(68*m)
def rect(a,b,c,e): cv2.rectangle(line,P(a,b),P(c,e),255,t,cv2.LINE_AA)
rect(0,0,105,68); cv2.line(line,P(52.5,0),P(52.5,68),255,t,cv2.LINE_AA); cv2.ellipse(line,P(52.5,34),(int(9.15*m),int(9.15*m*sy)),0,0,360,255,t,cv2.LINE_AA); cv2.circle(line,P(52.5,34),t,255,-1,cv2.LINE_AA)
for f in (lambda a:a, lambda a:105-a):
    rect(f(0),13.84,f(16.5),54.16); rect(f(0),24.84,f(5.5),43.16); cv2.circle(line,P(f(11),34),t,255,-1,cv2.LINE_AA)
    a=53; c=P(f(11),34); cv2.ellipse(line,c,(int(9.15*m),int(9.15*m*sy)),0 if f(0)==0 else 180,-a,a,255,t,cv2.LINE_AA)
line=line.astype(np.float32)/255*.86; o=base*(1-line[...,None])+np.array([232,238,228.])*line[...,None]
r=26; mask=np.zeros((H,W),np.uint8); cv2.rectangle(mask,(r,0),(W-r,H),255,-1); cv2.rectangle(mask,(0,r),(W,H-r),255,-1)
for c in ((r,r),(W-r,r),(r,H-r),(W-r,H-r)): cv2.circle(mask,c,r,255,-1,cv2.LINE_AA)
from PIL import Image
Image.fromarray(np.dstack([np.clip(o,0,255),mask]).astype(np.uint8)).resize((1680,1127),Image.LANCZOS).save(pathlib.Path(__file__).resolve().parent.parent/'ui/pitch.webp',quality=86,method=6)
