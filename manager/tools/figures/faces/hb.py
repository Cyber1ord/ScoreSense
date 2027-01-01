import numpy as np, json, struct
D='/home/claude/sports-prediction-app/manager/people/'
KIND={'p':('<f4',3),'n':('<f4',3),'t':('<f4',4),'u':('<f4',2),'b':('<i4',4),'w':('<f4',4),'c':('<f4',4),'i':('<i4',3),'d':('<f4',3),'dn':('<f4',3)}
def load(n):
    b=open(D+n+'.bin','rb').read(); k=struct.unpack('<I',b[:4])[0]; h=json.loads(b[4:4+k]); b=b[4+k:]; o={'h':h}
    for q,(t,w) in KIND.items():
        if q in h: o[q]=np.frombuffer(b[h[q][0]:h[q][0]+h[q][1]],t).reshape(-1,w).copy()
    return o
def orig(n):
    global D
    k,D=D,'/tmp/bd/orig/'
    try: return load(n)
    finally: D=k
