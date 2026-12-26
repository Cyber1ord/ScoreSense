# records everything that is said in the game. Can be stopped and started again.  produce.py stage...   out: say.raw (16 bit, 24 kHz), say.idx
import json,os,re,sys,time
from lib import *
BOOK='/home/claude/sports-prediction-app/manager/tools/voice/book.txt'
W1=['nil','one','two','three','four','five','six','seven','eight','nine']
ORD=['','first','second','third','fourth','fifth','sixth','seventh','eighth','ninth','tenth','eleventh','twelfth','thirteenth','fourteenth','fifteenth','sixteenth','seventeenth','eighteenth','nineteenth','twentieth','twenty-first','twenty-second','twenty-third','twenty-fourth','twenty-fifth','twenty-sixth','twenty-seventh','twenty-eighth','twenty-ninth','thirtieth','thirty-first','thirty-second','thirty-third','thirty-fourth','thirty-fifth','thirty-sixth','thirty-seventh','thirty-eighth','thirty-ninth','fortieth']
def score(x,y): return 'nil–nil' if x==y==0 else W1[x]+' all' if x==y else W1[x]+'–'+W1[y]
def book():
    """[(when, mood, voice, [parts])]"""
    out=[]; k=None
    for l in open(BOOK):
        l=l.strip()
        if not l or l[0]=='#': continue
        m=re.match(r'^\[(\w+)\] (\d) (\w)$',l)
        if m: k=(m[1],int(m[2]),m[3]); continue
        out.append((*k,[p.strip() for p in l.split('|')]))
    return out
slot=lambda p: re.fullmatch(r'\{\w+\}',p) is not None
def pieces():
    out={}
    for k,mood,v,ps in book():
        for i,p in enumerate(ps):
            if slot(p): continue
            b=i>0; a=i<len(ps)-1; out[f'p|{v}{mood}{int(b)}{int(a)}|{p}']=(p,mood,v,b,a)
    return out
def jobs(stage):
    if stage=='pieces':
        for k,(p,m,v,b,a) in pieces().items(): yield k,lambda p=p,m=m,v=v,b=b,a=a: piece(p,m,v,b,a)
    if stage=='scores':
        for x in range(10):
            for y in range(x+1):
                s=score(x,y)
                yield f'sa|{x}-{y}',lambda s=s: piece(f"It's {s}.",0,'a',0,0)
                yield f'se|{x}-{y}',lambda s=s: piece(f"It ends {s}.",1,'a',0,0)
                if x>y:
                    yield f'sb|{x}-{y}',lambda s=s: piece(f"It's {s} to",0,'a',0,1)
                    yield f'sc|{x}-{y}',lambda s=s: piece(f"lead {s}.",0,'a',1,0)
        for i in range(1,41): yield f'k|{i}',lambda i=i: piece(f"That's his {ORD[i]} of the season.",1,'a',0,0)
    if stage=='clubs':
        for i,(n,l,p) in json.load(open('clubs.json')).items():
            p=p.replace('æ','a')
            yield f'c1|{i}',lambda p=p: make(p+'.',0)
            yield f'c0|{i}',lambda p=p: make(p+' '+'hˈav wˈʌn ɪt.',1,'a',(0,len(p)))
    if stage in('shout','soft'):
        N=json.load(open('names.json')); L=list(N.items())
        if stage=='shout':
            for n,p in L[:4000]: yield f'N|{n}',lambda p=p.replace('æ','a'): make(p+'!',3)
        else:
            for n,p in L:
                if p.lstrip('ˈˌ')[0] in 'fhvsʃθzð': yield f'n|{n}',lambda p=p.replace('æ','a'): make(p+'.',0)
if __name__=='__main__':
    done=set()
    if os.path.exists('say.idx'):
        for l in open('say.idx'): done.add(json.loads(l)[0])
    at=os.path.getsize('say.raw') if os.path.exists('say.raw') else 0
    f=open('say.raw','ab'); g=open('say.idx','a'); t0=time.time(); n=0
    for st in sys.argv[1:]:
        for k,go in jobs(st):
            if k in done: continue
            try: x=go()
            except Exception as e: print('ERR',k,repr(e)[:160],flush=True); continue
            b=(np.clip(x,-.99,.99)*32767).astype('<i2').tobytes(); f.write(b); f.flush(); g.write(json.dumps([k,at,len(b)//2],ensure_ascii=False)+'\n'); g.flush(); at+=len(b); n+=1; done.add(k)
            if n%100==0: print(st,n,round(time.time()-t0),'s',flush=True)
        print(st,'done',n,round(time.time()-t0),'s',flush=True)
