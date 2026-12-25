from acts import moment
from base import *
import json
A=json.load(open('/tmp/gd/mk/acts.json')); row=[]
for n,fs in (('m_cheer_01',(20,45,70)),('m_cheer_02',(130,170,210)),('m_cheer_03',(30,60,90)),('m_cheer_04',(40,80,120,160)),('m_cheer_05',(40,90,140))):
    P,Q=get(n)
    for f in fs:
        if f<len(P): h,q=moment(n,f); A[f'{n[2:]}_{f}']=[list(map(float,h)),[[float(x) for x in r] for r in q]]; row.append((0,.8+1.35*len(row),0,h,q,None)); print(len(row),n,f)
json.dump(A,open('/tmp/gd/mk/acts.json','w')); show([row],'/tmp/gd/c7.png',wide=1.35*len(row)+.4,size=(2200,None),high=2.6,front=1)
