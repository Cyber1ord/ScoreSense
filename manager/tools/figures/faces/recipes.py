import json,random
R=random.Random(2027); H=json.load(open('/home/claude/sports-prediction-app/manager/people/heads.json'))
base=[0,1,2,3,4,5,6,7,8,9,10,11,13,14,15,16,17,18,19,20,21,23]+[3,13,7,10,14,19,15,2]; assert len(base)==30
ax=[("head/head-oval","head/head-square"),("head/head-round","head/head-rectangular"),("head/head-triangular","head/head-invertedtriangular"),("head/head-fat-incr","head/head-fat-decr"),("head/head-diamond","head/head-oval"),
("nose/nose-hump-incr","nose/nose-curve-concave"),("nose/nose-scale-vert-incr","nose/nose-scale-vert-decr"),("nose/nose-scale-horiz-incr","nose/nose-scale-horiz-decr"),("nose/nose-point-up","nose/nose-point-down"),("nose/nose-flaring-incr","nose/nose-flaring-decr"),("nose/nose-scale-depth-incr","nose/nose-scale-depth-decr"),("nose/nose-width2-incr","nose/nose-width2-decr"),
("chin/chin-width-incr","chin/chin-width-decr"),("chin/chin-prominent-incr","chin/chin-prominent-decr"),("chin/chin-height-incr","chin/chin-height-decr"),("chin/chin-bones-incr","chin/chin-bones-decr"),("chin/chin-triangle","chin/chin-jaw-drop-incr"),
("cheek/*-cheek-bones-incr","cheek/*-cheek-bones-decr"),("cheek/*-cheek-volume-incr","cheek/*-cheek-volume-decr"),("cheek/*-cheek-inner-incr","cheek/*-cheek-inner-decr"),
("eyebrows/eyebrows-trans-forward","eyebrows/eyebrows-trans-backward"),("forehead/forehead-trans-forward","forehead/forehead-trans-backward"),("forehead/forehead-temple-incr","forehead/forehead-temple-decr"),("mouth/mouth-trans-forward","mouth/mouth-trans-backward")]
out={}; 
for k,b in enumerate(base):
    t=H[b]['tone'][0]; second=k>=22
    race={"african":.95,"caucasian":.05} if t<.40 else {"african":.6,"caucasian":.3,"asian":.1} if t<.6 else {"african":.3,"caucasian":.5,"asian":.2} if t<.8 else {"caucasian":.95,"asian":.05}
    if b in(18,) or (b==19 and second): race={"asian":.9,"caucasian":.1}
    if b in(9,20): race={"caucasian":.7,"asian":.3}
    # one each of head, nose twice, chin twice, cheek, brow: strong enough to be known by
    f={}
    for grp,n,lo,hi in ((range(0,5),2,.45,.95),(range(5,12),3,.45,1.),(range(12,17),3,.4,.95),(range(17,20),2,.4,.95),(range(20,24),2,.35,.9)):
        for i in R.sample(list(grp),n): f[R.choice(ax[i])]=round(R.uniform(lo,hi),2)
    out[str(24+k)]={"base":b,"race":race,"face":f,"macro":{"age":R.choice([.5,.5,.55,.6,.66]),"weight":R.choice([.34,.42,.5,.6])}}
json.dump(out,open('/tmp/v2/people30.json','w'),indent=0); print({k:v['base'] for k,v in out.items()})
