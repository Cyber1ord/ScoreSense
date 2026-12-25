# the twelve heads once more, now with a mouth inside and four expressions: shout, smile, sad, eyes shut
import bpy, bmesh, sys, os, json, numpy as np
sys.path.insert(0,'/tmp/sim4')
import mesh as Q
from skel import *
A='/tmp/look/Microsoft-Rocketbox/Assets/Avatars/'
MIX={'shout':{'AK_25_JawOpen':.92,'AK_48_MouthUpperUpLeft':.55,'AK_49_MouthUpperUpRight':.55,'AK_34_MouthLowerDownLeft':.35,'AK_35_MouthLowerDownRight':.35,'AK_03_BrowInnerUp':.35,'AK_04_BrowOuterUpLeft':.35,'AK_05_BrowOuterUpRight':.35,'AK_46_MouthStretchLeft':.25,'AK_47_MouthStretchRight':.25},
 'smile':{'AK_44_MouthSmileLeft':1.,'AK_45_MouthSmileRight':1.,'AK_07_CheekSquintLeft':1.,'AK_08_CheekSquintRight':1.,'AK_19_EyeSquintLeft':.8,'AK_20_EyeSquintRight':.8,'AK_48_MouthUpperUpLeft':.35,'AK_49_MouthUpperUpRight':.35},
 'sad':{'AK_30_MouthFrownLeft':1.,'AK_31_MouthFrownRight':1.,'AK_03_BrowInnerUp':.55,'AK_01_BrowDownLeft':.75,'AK_02_BrowDownRight':.75,'AK_09_EyeBlinkLeft':.3,'AK_10_EyeBlinkRight':.3,'AK_42_MouthShrugLower':.5,'AK_36_MouthPressLeft':.3,'AK_37_MouthPressRight':.3},
 'shut':{'AK_09_EyeBlinkLeft':1.,'AK_10_EyeBlinkRight':1.}}
NAMES=list(MIX)
def load(f):
    n=f.split('/')[1]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=A+f+'/Export/'+n+'_facial.fbx', automatic_bone_orientation=False)
    o=[x for x in bpy.data.objects if x.type=='MESH'][0]; me=o.data; kb=me.shape_keys.key_blocks; n=len(me.vertices)
    def co(b): a=np.zeros(n*3); b.data.foreach_get('co',a); return a.reshape(-1,3)
    base=co(kb[0]); W=np.array(o.matrix_world)[:3,:3]; D=[]
    for m in NAMES:
        d=np.zeros((n,3))
        for k,w in MIX[m].items():
            if k not in kb: print('   missing',k); continue
            d+=w*(co(kb[k])-base)
        D.append(d@W.T@M.T)                               # metres, in the axes of the page
    D=np.concatenate(D,1)                                 # n x 12
    o.shape_key_clear(); me.vertices.foreach_set('co',base.ravel()); me.update()
    vi=np.zeros(len(me.loops),int); me.loops.foreach_get('vertex_index',vi)
    for q in range(6):                                    # carried through the thinning as extra picture coordinates
        l=me.uv_layers.new(name=f'd{q}'); l.data.foreach_set('uv',D[vi][:,2*q:2*q+2].astype(np.float32).ravel())
    me.uv_layers.active_index=0
    return o,D
def thin(c,tris,keepabove=None):
    """like Q.decimate, but what moves most in an expression (lips, lids) stays as it is"""
    me=c.data; me.calc_loop_triangles(); n=len(me.loop_triangles)
    if tris>=n: return
    uv=me.uv_layers[0].data; at={}; mv=np.zeros(len(me.vertices)); dd=np.stack([np.array([x.uv[:] for x in me.uv_layers[f'd{q}'].data]) for q in range(6)],1).reshape(len(me.loops),12)
    for l in me.loops:
        at.setdefault(l.vertex_index,set()).add((round(uv[l.index].uv.x,4),round(uv[l.index].uv.y,4))); mv[l.vertex_index]=max(np.linalg.norm(dd[l.index][k:k+3]) for k in (0,3,6,9))
    cnt={}
    for p in me.polygons:
        for a,b in p.edge_keys: cnt[(a,b)]=cnt.get((a,b),0)+1
    hold={v for v,x in at.items() if len(x)>1}|{v for e,x in cnt.items() if x==1 for v in e}
    if keepabove: hold|=set(np.where(mv>keepabove)[0])
    vg=c.vertex_groups.new(name='free'); vg.add([v.index for v in me.vertices if v.index not in hold],1.0,'REPLACE')
    m=c.modifiers.new('d','DECIMATE'); m.ratio=tris/n; m.use_collapse_triangulate=True; m.vertex_group='free'; m.vertex_group_factor=1000.0
    bpy.context.view_layer.objects.active=c; c.select_set(True); bpy.ops.object.modifier_apply(modifier='d'); c.select_set(False); c.vertex_groups.remove(c.vertex_groups['free'])
def collar(c, drop=.075):
    """the neck goes on under the shirt, wider than it is, so that no gap shows beside it"""
    bm=bmesh.new(); bm.from_mesh(c.data); W=c.matrix_world; Wi=W.inverted(); e=[x for x in bm.edges if x.is_boundary and all((W@v.co).z<1.60 for v in x.verts)]
    for v in [g for g in bmesh.ops.extrude_edge_only(bm,edges=e)['geom'] if isinstance(g,bmesh.types.BMVert)]:
        p=W@v.co; p.z-=drop; p.x*=1.26; p.y=(p.y-.012)*1.16+.012; v.co=Wi@p
    bm.to_mesh(c.data); bm.free()
def arrays(c,part):
    """as Q.arrays, with the twelve numbers of the expressions at every corner"""
    V,Wt,T,p=Q.arrays(c,part)[0]; me=c.data; dd=np.stack([np.array([x.uv[:] for x in me.uv_layers[f'd{q}'].data]) for q in range(6)],1).reshape(len(me.loops),12)
    D=np.zeros((len(V),12)); n=np.zeros(len(V))
    for l in me.loops: D[l.vertex_index]+=dd[l.index]; n[l.vertex_index]+=1
    return V,Wt,T,p,D/np.maximum(n,1)[:,None]
def pack(X):
    out=Q.pack([x[:4] for x in X]); at={}
    for V,Wt,T,p,D in X:
        for i in range(len(V)): at.setdefault((tuple(np.round(V[i],4)),p),[]).append(D[i])
    key=[(tuple(np.round(q,4)),int(k)) for q,k in zip(out['p'],out['k'])]; out['d']=np.array([np.mean(at[k],0) for k in key]); return out
def head(f,code):
    o,D=load(f); hm=[i for i,s in enumerate(o.material_slots) if s.material.name.endswith('_head')][0]; om=[i for i,s in enumerate(o.material_slots) if s.material.name.endswith('_opacity')]
    inside=lambda u,v: u<.2 and v<.38 and not (v>.271 and u>.109)
    c=Q.keep(o, lambda m,u,v: m==hm and v>.262 and not (u<.112 and v<.375)); c.data.calc_loop_triangles(); full=len(c.data.loop_triangles); thin(c,1180,.009); collar(c); X=[arrays(c,6)]
    e=Q.keep(o, lambda m,u,v: m==hm and .203<u<.33 and v<.128); thin(e,72); X.append(arrays(e,6))
    w=Q.keep(o, lambda m,u,v: m==hm and inside(u,v)); w.data.calc_loop_triangles(); wf=len(w.data.loop_triangles); thin(w,230); X.append(arrays(w,8))
    if code in ('m300','m006'):
        extra=Q.keep(o, lambda m,u,v: m==hm and v<=.37 and u>.335 or (m==hm and code=='m300' and .119<u<.36 and .13<v<.262)); X.append(arrays(extra,6))
        k=Q.keep(o, lambda m,u,v: m==om[0]); thin(k,420); X.append(arrays(k,7))
    r=pack(X); print('  ',f,'face',full,'mouth',wf,'->',[len(x[2]) for x in X],'moves up to',[round(float(np.abs(r['d'][:,k:k+3]).max()*1000),1) for k in (0,3,6,9)],'mm'); return r
if __name__=='__main__':
    old=np.load('/tmp/sim4/mesh.npz'); out={k:old[k] for k in old.files if k.startswith('body_')}; pick=[int(x) for x in sys.argv[1:]] or range(12)
    for j,(f,c) in enumerate(Q.HEADS):
        if j not in pick: continue
        h=head(f,c); a=old[f'head{j}_p']; print('head',j,len(h['p']),'vertices',len(h['i'])//3,'tris | before',len(a),len(old[f'head{j}_i'])//3,'| same place',np.round(a.min(0)-h['p'].min(0),3),np.round(a.max(0)-h['p'].max(0),3))
        for k,v in h.items(): out[f'head{j}_'+k]=v
    np.savez('/tmp/sim4/mesh2.npz',**out)
