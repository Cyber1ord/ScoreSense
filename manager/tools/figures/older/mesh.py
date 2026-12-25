# one shared body and twelve heads, light enough for a phone
import bpy, bmesh, sys, os, json, numpy as np
sys.path.insert(0,'/tmp/sim4')
from skel import *
A='/tmp/look/Microsoft-Rocketbox/Assets/Avatars/'
HEADS=[('Professions/Sports_Male_02','m301'),('Professions/Sports_Male_03','m300'),('Adults/Male_Adult_04','m006'),('Adults/Male_Adult_12','m007'),('Adults/Male_Adult_08','m014'),('Adults/Male_Adult_07','m013'),('Adults/Male_Adult_16','m019'),('Professions/Business_Male_05','m016'),('Professions/Business_Male_02','m008'),('Professions/Police_Male_07','m176'),('Professions/Sports_Male_01','m021'),('Professions/Sports_Male_04','m026')]
IX={b:i for i,b in enumerate(BONES)}
def target(name):                       # which of the 22 joints takes over a small bone (fingers -> hand, face -> head)
    n=name.replace('Bip01 ','')
    if n in IX: return IX[n]
    if 'Finger' in n: return IX[n[0]+' Hand']
    if 'Toe' in n: return IX[n[0]+' Toe0']
    return IX['Head']
def load(f):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=A+f+'/Export/'+f.split('/')[1]+'.fbx', automatic_bone_orientation=False)
    return [x for x in bpy.data.objects if x.type=='MESH'][0], [x for x in bpy.data.objects if x.type=='ARMATURE'][0]
def curl(o, arm):
    """hands half closed, the way a running man holds them"""
    W=np.array(o.matrix_world); Wi=np.linalg.inv(W); V=np.array([W@np.array([*v.co,1.]) for v in o.data.vertices])
    gi={g.index:g.name for g in o.vertex_groups}; Jp=lambda b: np.array(arm.matrix_world@arm.data.bones['Bip01 '+b].head_local)
    out=np.zeros((len(V),4)); tot=np.zeros(len(V)); Mx={}
    for s in 'LR':
        across=Jp(s+' Finger1')-Jp(s+' Finger4'); across/=np.linalg.norm(across); along=Jp(s+' Finger2')-Jp(s+' Hand'); along/=np.linalg.norm(along)
        palm=np.cross(across,along)*(1 if s=='L' else -1)          # sign checked in the picture
        for f in range(5):
            m=np.eye(4); 
            for k,seg in enumerate(['','1','2']):
                n=f'{s} Finger{f}{seg}'; ang=np.radians([[12,18,14],[28,38,26],[32,42,28],[36,44,30],[40,46,30]][f][k])
                ax=across if f else (across*0.35+along*0.0+palm*0.6); ax=ax/np.linalg.norm(ax)
                if s=='R': pass
                sg=(1 if s=='L' else -1)*SGN
                c,si=np.cos(ang*sg),np.sin(ang*sg); K=np.array([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]]); R=np.eye(3)+si*K+(1-c)*(K@K)
                T=np.eye(4); T[:3,:3]=R; p=Jp(n); T[:3,3]=p-R@p; m=m@T; Mx['Bip01 '+n]=m.copy()
    for i,v in enumerate(o.data.vertices):
        for g in v.groups:
            m=Mx.get(gi[g.group]); q=(m@V[i]) if m is not None else V[i]; out[i]+=g.weight*q; tot[i]+=g.weight
    out/=tot[:,None]
    for i,v in enumerate(o.data.vertices): v.co=(Wi@np.append(out[i][:3],1.))[:3]
SGN=1
def keep(o, test, zr=None):                       # a copy with only the faces for which test(material, uv centre) is true
    c=o.copy(); c.data=o.data.copy(); bpy.context.scene.collection.objects.link(c); c.parent=None; c.modifiers.clear(); c.matrix_world=o.matrix_world.copy()
    bm=bmesh.new(); bm.from_mesh(c.data); uv=bm.loops.layers.uv[0]
    Wz=c.matrix_world
    bad=[f for f in bm.faces if (zr and not zr[0]<=(Wz@f.calc_center_median()).z<=zr[1]) or not test(f.material_index, sum(l[uv].uv.x for l in f.loops)/len(f.loops), sum(l[uv].uv.y for l in f.loops)/len(f.loops))]
    bmesh.ops.delete(bm, geom=bad, context='FACES'); bm.to_mesh(c.data); bm.free(); return c
def decimate(c, tris):
    c.data.calc_loop_triangles(); n=len(c.data.loop_triangles)
    if tris>=n: return
    # keep every corner that lies on a picture seam or an open edge where it is
    me=c.data; uv=me.uv_layers[0].data; at={}
    for l in me.loops: at.setdefault(l.vertex_index,set()).add((round(uv[l.index].uv.x,4),round(uv[l.index].uv.y,4)))
    cnt={}
    for p in me.polygons:
        for a,b in p.edge_keys: cnt[(a,b)]=cnt.get((a,b),0)+1
    hold={v for v,x in at.items() if len(x)>1}|{v for e,x in cnt.items() if x==1 for v in e}
    vg=c.vertex_groups.new(name='free'); vg.add([v.index for v in me.vertices if v.index not in hold],1.0,'REPLACE')
    m=c.modifiers.new('d','DECIMATE'); m.ratio=tris/n; m.use_collapse_triangulate=True; m.vertex_group='free'; m.vertex_group_factor=1000.0
    bpy.context.view_layer.objects.active=c; c.select_set(True); bpy.ops.object.modifier_apply(modifier='d'); c.select_set(False); c.vertex_groups.remove(c.vertex_groups['free'])
def skirt(c, drop=.055):                 # the neck goes on a little under the collar, so no gap can show
    bm=bmesh.new(); bm.from_mesh(c.data); W=c.matrix_world; Wi=W.inverted()
    e=[x for x in bm.edges if x.is_boundary and all((W@v.co).z<1.60 for v in x.verts)]
    r=bmesh.ops.extrude_edge_only(bm, edges=e); vs=[g for g in r['geom'] if isinstance(g,bmesh.types.BMVert)]
    for v in vs:
        p=W@v.co; p.z-=drop; p.x*=1.10; p.y=(p.y-.0)*1.02+.004; v.co=Wi@p
    bm.to_mesh(c.data); bm.free()
def arrays(c, part):
    me=c.data; me.calc_loop_triangles(); W=np.array(c.matrix_world); uv=me.uv_layers[0].data; gi={g.index:target(g.name) for g in c.vertex_groups}
    V=np.array([(W@np.array([*v.co,1.]))[:3] for v in me.vertices])@M.T; Wt=np.zeros((len(V),22))
    for i,v in enumerate(me.vertices):
        for g in v.groups:
            if g.group in gi: Wt[i,gi[g.group]]+=g.weight
    flip=np.linalg.det(W[:3,:3])<0
    T=[]; 
    for t in me.loop_triangles:
        ls=list(t.loops); ls=ls[::-1] if flip else ls
        T.append([(me.loops[l].vertex_index, uv[l].uv.x, uv[l].uv.y) for l in ls])
    return [(V,Wt,T,part)]
def pack(pieces):
    """corner data -> joined vertices; normals smooth over neighbouring faces, also across picture seams and between pieces"""
    P=[];U=[];W=[];K=[]
    for V,Wt,T,part in pieces:
        for t in T:
            for (i,u,v) in t: P.append(V[i]); U.append((u,v)); W.append(Wt[i]); K.append(part)
    P=np.array(P);U=np.array(U);W=np.array(W);K=np.array(K); F=P.reshape(-1,3,3); fn=np.cross(F[:,1]-F[:,0],F[:,2]-F[:,0]); ar=np.linalg.norm(fn,axis=1,keepdims=True); un=fn/np.maximum(ar,1e-12)
    key={}; 
    for c in range(len(P)): key.setdefault(tuple(np.round(P[c],4)),[]).append(c//3)
    N=np.zeros_like(P)
    for c in range(len(P)):
        fs=key[tuple(np.round(P[c],4))]; me_=un[c//3]; s=np.zeros(3)
        for f in set(fs):
            if un[f]@me_>0.25: s+=fn[f]
        N[c]=s/max(np.linalg.norm(s),1e-9)
    top=np.argsort(-W,axis=1)[:,:4]; w=np.take_along_axis(W,top,1); w/=np.maximum(w.sum(1,keepdims=True),1e-9); wi=np.round(w*255).astype(int); wi[:,0]+=255-wi.sum(1)
    top=np.where(wi>0,top,0)
    seen={}; idx=[]; rows=[]
    for c in range(len(P)):
        k=(tuple(np.round(P[c],4)),tuple(np.round(U[c],4)),tuple(np.round(N[c],1)),K[c]); 
        if k not in seen: seen[k]=len(rows); rows.append(c)
        idx.append(seen[k])
    r=np.array(rows); return dict(p=P[r],n=N[r],u=U[r],b=top[r],w=wi[r],k=K[r],i=np.array(idx))
def body():
    o,arm=load('Professions/Sports_Male_02'); curl(o,arm); X=[]
    inside=lambda u,v,a: a[0]<=u<=a[1] and a[2]<=v<=a[3]
    def part(name, boxes, tris=None, pid=0, zr=None):
        c=keep(o, lambda m,u,v: m==0 and any(inside(u,v,b) for b in boxes), zr); 
        if tris: decimate(c,tris)
        a=arrays(c,pid); X.extend(a); print('  ',name,len(a[0][2]))
    part('arms and hands',[(.73,1,.0,.39),(0,.265,.0,.39)],760,0,(.8,2))
    part('knees',[(0,.28,.695,.794),(.72,1,.695,.794)],None,0)
    part('shirt',[(.355,.645,.19,.892)],None,1,(.8,2))
    part('sleeves',[(.262,.398,.395,.698),(.602,.742,.395,.698),(.655,.68,.6985,.92),(.322,.348,.6985,.92)],None,2)
    part('shorts',[(0,.28,.7945,1),(.72,1,.7945,1),(.292,.316,.7,.98),(.684,.708,.7,.98)],None,3)
    part('socks',[(0,.258,.46,.672),(.742,1,.46,.672)],None,4)
    def boots(m,u,v): return m==0 and (.21<=u<=.392 or .608<=u<=.79) and v<.275 and not ((.284<u<.316 or .684<u<.716) and v<.0325)
    c=keep(o,boots,(-1,.2)); a=arrays(c,5); X.extend(a); print('   boots',len(a[0][2]))
    return pack(X)
def head(f, code):
    o,arm=load(f); hm=[i for i,s in enumerate(o.material_slots) if s.material.name.endswith('_head')][0]; om=[i for i,s in enumerate(o.material_slots) if s.material.name.endswith('_opacity')]
    mouth=lambda u,v: u<.2 and v<.38 and not (v>.271 and u>.109)
    c=keep(o, lambda m,u,v: m==hm and v>.262 and not (u<.112 and v<.375)); decimate(c,980); skirt(c); a=arrays(c,6)
    e=keep(o, lambda m,u,v: m==hm and .203<u<.33 and v<.128); decimate(e,72); a+=arrays(e,6)
    n=[len(x[2]) for x in a]
    if code in ('m300','m006'):
        extra=keep(o, lambda m,u,v: m==hm and v<=.37 and u>.335 or (m==hm and code=='m300' and .119<u<.36 and .13<v<.262)); a+=arrays(extra,6)
        k=keep(o, lambda m,u,v: m==om[0]); decimate(k,420); a+=arrays(k,7); n+=[len(x[2]) for x in a[2:]]
    print('  ',f,n); return pack(a)
if __name__=='__main__':
    out={}
    b=body(); print('body', len(b['p']),'vertices',len(b['i'])//3,'tris')
    for k,v in b.items(): out['body_'+k]=v
    for j,(f,c) in enumerate(HEADS):
        h=head(f,c); print('head',j,len(h['p']),'vertices',len(h['i'])//3,'tris')
        for k,v in h.items(): out[f'head{j}_'+k]=v
    np.savez('/tmp/sim4/mesh.npz', **out)
