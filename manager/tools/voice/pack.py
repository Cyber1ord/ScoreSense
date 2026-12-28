# puts everything that has been recorded into two files for the game: data/voice.bin (the sounds) and data/voice.json (what is where)
import json,os,re,subprocess,sys
sys.path.insert(0,'/tmp/voice')
exec(open('/tmp/voice/produce.py').read().split("def jobs(stage):")[0].replace('from lib import *','import re'))
D='/home/claude/sports-prediction-app/manager/data/'
idx={}
for l in open('/tmp/voice/say.idx'):
    k,a,n=json.loads(l); idx[k]=('/tmp/voice/say.raw',a,n)
for l in open('/tmp/voice/names.idx'):
    k,a,n=json.loads(l); idx.setdefault('n|'+k,('/tmp/voice/names.raw',a,n))
order=[]; num={}
def use(k):
    if k not in idx: return -1
    if k not in num: num[k]=len(order); order.append(k)
    return num[k]
B={}; lost=[]
for i,(w,mood,v,ps) in enumerate(book()):
    parts=[]
    for j,p in enumerate(ps):
        if slot(p): parts.append(p.strip('{}')); continue
        k=use(f'p|{v}{mood}{int(j>0)}{int(j<len(ps)-1)}|{p}')
        if k<0: lost.append(p)
        parts.append(k)
    B.setdefault(w,[]).append([mood,v,parts,' '.join('@'+p.strip('{}') if slot(p) else p for p in ps)])
S={}
for k in list(idx):
    if k.split('|')[0] in('sa','sb','sc','se','k'): S[k]=use(k)
clubs=[[use(f'c0|{i}'),use(f'c1|{i}')] for i in range(len(json.load(open('/tmp/voice/clubs.json'))))]
names={}; loud={}
for k in list(idx):
    if k.startswith('n|'): names[k[2:]]=use(k)
    if k.startswith('N|'): loud[k[2:]]=use(k)
open('/tmp/voice/list.tsv','w').write(''.join(f'{idx[k][0]}\t{idx[k][1]}\t{idx[k][2]}\n' for k in order))
print(subprocess.run(['/tmp/voice/enc','/tmp/voice/list.tsv',D+'voice.bin','/tmp/voice/at.txt',sys.argv[1] if len(sys.argv)>1 else '13000'],capture_output=True,text=True).stdout)
at=[int(x) for x in open('/tmp/voice/at.txt')]
_f=open(D+'voice.bin','rb').read()
json.dump({'early':at[0],'at':at[1:],'len':[int.from_bytes(_f[i:i+4],'little') for i in at[1:-1]],'book':B,'scores':S,'clubs':clubs,'names':names,'loud':loud},open(D+'voice.json','w'),ensure_ascii=False,separators=(',',':'))
print(len(order),'pieces; not recorded yet:',len(lost),lost[:5],'clubs',sum(c[0]>=0 for c in clubs),'names',len(names),'loud',len(loud), 'json',os.path.getsize(D+'voice.json'))
