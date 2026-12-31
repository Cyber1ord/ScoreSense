import re
s=open('/tmp/v2/mpnp.py').read(); a=s.index("AT='/tmp/npmh"); head=s[:a]
exec(head)
import numpy as np
T='/tmp/mpfb2/src/mpfb/data/'
m={"gender":1.0,"age":.5,"muscle":.86,"weight":.42,"proportions":.95,"height":.60,"cupsize":.5,"firmness":.5,"race":{"asian":.2,"caucasian":.5,"african":.3}}
h=HumanService.create_human(macro_detail_dict=m)
for m_ in h.modifiers: m_.show_viewport=False
bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); me=h.evaluated_get(dg).data
G={g.index:g.name for g in h.vertex_groups}; bi=h.vertex_groups['body'].index
n=len(h.data.vertices); print('points',n,len(me.vertices))
P=np.array([v.co for v in me.vertices]); inb=np.zeros(n,bool); J={}
for v in h.data.vertices:
    for g in v.groups:
        nm=G[g.group]
        if g.group==bi: inb[v.index]=True
        if nm.startswith('joint-'): J.setdefault(nm,[]).append(v.index)
Q=lambda x:np.c_[x[...,0],x[...,2],-x[...,1]]
P=Q(P); uv=me.uv_layers.active.data; F=[];U=[]
for p in me.polygons:
    v=list(p.vertices)
    if all(inb[x] for x in v) and len(v)==4: F.append(v); U.append([tuple(uv[l].uv) for l in p.loop_indices])
rig=json.load(open(T+'rigs/standard/rig.default.json')); rig=rig.get('bones',rig); W=json.load(open(T+'rigs/standard/weights.default.json'))['weights']
def pos(d):
    if d['strategy']=='CUBE': return P[J[d['cube_name']]].mean(0)
    if d['strategy']=='MEAN': return P[d['vertex_indices']].mean(0)
    return P[d['vertex_index']]
names=list(rig); H=np.array([pos(rig[b]['head']) for b in names]); TL=np.array([pos(rig[b]['tail']) for b in names])
w=np.zeros((n,len(names)),np.float32)
for i,b in enumerate(names):
    for q in W.get(b,[]): w[int(q[0]),i]=q[1]
np.savez('/tmp/bd/mh.npz',p=P,f=np.array(F),u=np.array(U),inb=inb,names=np.array(names),head=H,tail=TL,w=w,parent=np.array([rig[b]['parent'] for b in names]))
for b in ('upperarm01.L','lowerarm01.L','wrist.L','finger3-1.L','upperleg01.L','lowerleg01.L','foot.L','spine05','neck01','head'): print(b,H[names.index(b)].round(3))
print(P[inb].min(0),P[inb].max(0),len(F))
