# how fast do the men in every recording fall? 9.8 m/s2 means the recording has the right speed, about 39 means it runs twice too fast
from base import *
import collections
s=takes()['c']; A=collections.defaultdict(list)
for n in [f[:-2] for f in s.files if f.endswith('|q')]:
    P,Q=get(n)
    if len(P)<12: continue
    X=fk(P,Q); low=np.minimum(np.minimum(X[:,17,1],X[:,21,1]),np.minimum(X[:,16,1]-.08,X[:,20,1]-.08)); c=X[:,[0,1,2,3,5,15,19]].mean(1)[:,1]   # near the middle of the body
    for i,j in runs(low>.06):
        if j-i>=4:
            t=np.arange(j-i+1)/30; k=np.polyfit(t,c[i:j+1],2); r=np.abs(np.polyval(k,t)-c[i:j+1]).max()
            if r<.02 and c[i:j+1].max()-min(c[i],c[j])>.03: A[n.split('_')[0]].append((-2*k[0],n,j-i+1))
for k in sorted(A): v=np.array([a[0] for a in A[k]]); print(k,'falls with',np.median(v).round(1),'(',len(v),'flights )',[ (a[1],round(a[0],1),a[2]) for a in A[k][:4]])
