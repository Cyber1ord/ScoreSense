"""sim.py NAME FRAMES SHRINK [other colliders npz]"""
import bpy,sys,numpy as np,time
name,frames,shrink=sys.argv[1],int(sys.argv[2]),float(sys.argv[3]); d=np.load(f'/tmp/bd/cut_{name}.npz'); z=np.load('/tmp/bd/body.npz'); R=np.load('/tmp/bd/rest.npy')
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; S.frame_start=1; S.frame_end=frames
U=lambda p:np.c_[p[:,0],-p[:,2],p[:,1]]
def obj(n,p,f): m=bpy.data.meshes.new(n); m.from_pydata(U(p).tolist(),[],[list(map(int,a)) for a in f]); o=bpy.data.objects.new(n,m); S.collection.objects.link(o); return o
def coll(o,t): bpy.context.view_layer.objects.active=o; o.modifiers.new('c','COLLISION'); o.collision.thickness_outer=t; o.collision.cloth_friction=8; o.collision.damping=.6
b=obj('body',R,z['f'][z['inb'][z['f']].all(1)]); coll(b,.003)
for x in sys.argv[4:]: q=np.load(x); coll(obj('o',q['p'],q['f']),.002)
# finer: every edge gets a point in its middle
f=d['f']; n=len(d['start']); e=np.sort(np.r_[f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],1); eu,ei=np.unique(e,axis=0,return_inverse=True); ei=ei.ravel(); a,b_,c=[n+ei[i*len(f):(i+1)*len(f)] for i in range(3)]
f2=np.r_[np.c_[f[:,0],a,c],np.c_[a,f[:,1],b_],np.c_[c,b_,f[:,2]],np.c_[a,b_,c]]; mid=lambda v:np.concatenate([v,(v[eu[:,0]]+v[eu[:,1]])/2])
st,lo,pin=mid(d['start']),mid(d['loose']),mid(d['pin'])
rng=np.random.default_rng(3); st=st+rng.normal(0,.0004,st.shape)*(pin<.5)[:,None]
o=obj('cloth',st,f2); k0=o.shape_key_add(name='Basis'); k1=o.shape_key_add(name='loose'); k1.data.foreach_set('co',U(lo).ravel()); k1.value=0
g=o.vertex_groups.new(name='pin'); 
for i in np.where(pin>.01)[0]: g.add([int(i)],float(pin[i]),'REPLACE')
bpy.context.view_layer.objects.active=o; m=o.modifiers.new('cloth','CLOTH'); s=m.settings; s.quality=10; s.mass=.16; s.tension_stiffness=22; s.compression_stiffness=22; s.shear_stiffness=6; s.bending_stiffness=.06; s.tension_damping=8; s.compression_damping=8; s.shear_damping=6; s.bending_damping=.4; s.air_damping=2; s.vertex_group_mass='pin'; s.rest_shape_key=k1; s.shrink_min=shrink
c=m.collision_settings; c.collision_quality=4; c.distance_min=.003; c.use_self_collision=True; c.self_distance_min=.002; c.self_friction=3
m.point_cache.frame_end=frames; t=time.time()
for fr in range(1,frames+1):
    S.frame_set(fr)
    if fr in(2,20,frames): print(fr,round(time.time()-t),'s',flush=True)
dg=bpy.context.evaluated_depsgraph_get(); me=o.evaluated_get(dg).data; q=np.array([v.co for v in me.vertices]); q=np.c_[q[:,0],q[:,2],-q[:,1]]
np.savez(f'/tmp/bd/sim_{name}.npz',p=q,f=f2,n=n); print(name,q.min(0).round(3),q.max(0).round(3),'moved mm',(np.linalg.norm(q-st,axis=1).mean()*1000).round(1))
