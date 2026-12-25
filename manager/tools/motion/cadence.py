from base import *
def cad(n):
    P,Q=get(n); X=fk(P,Q); d=X[:,16]-X[:,20]; f=heading(P,Q,31); a=d[:,0]*np.sin(f)+d[:,2]*np.cos(f); a=a-smooth(a,min(61,len(a)-(1-len(a)%2))) if len(a)>20 else a; z=np.where(np.diff(np.sign(a))!=0)[0]
    v=np.linalg.norm(np.diff(lowpass(P[:,[0,2]],1.5) if len(P)>30 else P[:,[0,2]],axis=0),axis=1)*30; return len(z)/(len(P)/30), np.median(v)
for g in (('104_19','104_22','35_01','69_01','16_15'),('139_28','139_30','139_10','139_12','139_13'),('143_32','143_38','143_04','143_42'),('141_19','141_25','141_29','141_30'),('144_30','144_33','144_34'),('38_01','38_03'),('127_03','128_02','105_62')):
    print('   '.join(f'{n}: {c:.1f} steps/s at {v:.1f} m/s = {v/max(c,.1):.2f} m a step' for n in g for c,v in [cad(n)]))
