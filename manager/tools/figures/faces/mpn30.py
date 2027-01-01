import sys, os, shutil, math, bpy, addon_utils, glob, json
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
d=os.path.join(bpy.utils.user_resource('EXTENSIONS'),'user_default'); os.makedirs(d,exist_ok=True)
if not os.path.exists(d+'/mpfb'): shutil.copytree('/tmp/mpfb2/src/mpfb', d+'/mpfb')
try: bpy.context.preferences.extensions.repos
except Exception as e: print(e)
bpy.ops.preferences.addon_enable(module='bl_ext.user_default.mpfb')
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
AT='/tmp/npmh/ara3d-data/package/assets/textures/'; AM='/tmp/mhassets/base/'; T='/tmp/mpfb2/src/mpfb/data/targets/'
PEOPLE=json.load(open('/tmp/v2/people30.json'))
who=PEOPLE[sys.argv[1]]; out=sys.argv[2]
m={"gender":1.0,"age":.5,"muscle":.72,"weight":.44,"proportions":.75,"height":.56,"cupsize":.5,"firmness":.5,"race":{"asian":0,"caucasian":0,"african":0}}
m["race"].update(who["race"]); m.update(who.get("macro",{}))
h=HumanService.create_human(macro_detail_dict=m)
for k,v in who["face"].items():
    for f in ([k] if '*' not in k else [k.replace('*','l'),k.replace('*','r')]):
        TargetService.load_target(h, T+f+'.target.gz', weight=v)
def img(n,alpha=False):
    i=bpy.data.images.load(n); return i
def mat(name, tex, rough=.5, alpha=False, tint=None, sss=0, bump=0, hair=False, dark=1.0):
    M=bpy.data.materials.new(name); M.use_nodes=True; N=M.node_tree.nodes; L=M.node_tree.links; P=N['Principled BSDF']; t=N.new('ShaderNodeTexImage'); t.image=img(tex); c=t.outputs['Color']
    if tint is not None:
        q=N.new('ShaderNodeMix'); q.data_type='RGBA'; q.blend_type='MULTIPLY'; q.inputs['Factor'].default_value=1; L.new(c,q.inputs[6]); q.inputs[7].default_value=(*tint,1); c=q.outputs[2]
    L.new(c,P.inputs['Base Color']); P.inputs['Roughness'].default_value=rough
    if alpha: L.new(t.outputs['Alpha'],P.inputs['Alpha'])
    if sss: P.inputs['Subsurface Weight'].default_value=sss; P.inputs['Subsurface Radius'].default_value=(.9,.35,.2); P.inputs['Subsurface Scale'].default_value=.006
    if bump:
        b=N.new('ShaderNodeBump'); b.inputs['Strength'].default_value=bump; b.inputs['Distance'].default_value=.0012; g=N.new('ShaderNodeRGBToBW'); L.new(t.outputs['Color'],g.inputs[0]); L.new(g.outputs[0],b.inputs['Height'])
        v=N.new('ShaderNodeTexVoronoi'); v.inputs['Scale'].default_value=1500; co=N.new('ShaderNodeTexCoord'); L.new(co.outputs['Object'],v.inputs['Vector']); b2=N.new('ShaderNodeBump'); b2.inputs['Strength'].default_value=.12; b2.inputs['Distance'].default_value=.0004; L.new(v.outputs[0],b2.inputs['Height']); L.new(b.outputs[0],b2.inputs['Normal']); L.new(b2.outputs[0],P.inputs['Normal'])
    P.inputs['Specular IOR Level'].default_value=.45 if not hair else .06
    if hair: P.inputs['Roughness'].default_value=.85
    return M
def put(o,M):
    o.data.materials.clear(); o.data.materials.append(M)
    for p in o.data.polygons: p.material_index=0
def add(path,kind,M,sub=1):
    o=HumanService.add_mhclo_asset(path,h,asset_type=kind,subdiv_levels=sub,material_type="NONE"); put(o,M()); return o
import numpy as np
E='/tmp/makehuman/makehuman/data/eyes/high-poly/high-poly.mhclo'
eo=HumanService.add_mhclo_asset(E,h,asset_type='Eyes',subdiv_levels=0,material_type="NONE")
for m_ in h.modifiers: m_.show_viewport=(m_.type=='MASK' and False)
bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); me=h.evaluated_get(dg).data
bi=h.vertex_groups['body'].index; inb=np.array([any(g.group==bi for g in v.groups) for v in h.data.vertices])
P=np.array([v.co for v in me.vertices]); F=[];U=[]
uv=me.uv_layers.active.data
for p in me.polygons:
    if not all(inb[v] for v in p.vertices): continue
    l=list(p.loop_indices); v=list(p.vertices)
    for a in range(1,len(v)-1): F.append((v[0],v[a],v[a+1])); U.append([tuple(uv[l[k]].uv) for k in (0,a,a+1)])
ee=eo.evaluated_get(dg).data; EP=np.array([eo.matrix_world@v.co for v in ee.vertices])
P=np.c_[P[:,0],P[:,2],-P[:,1]]; EP=np.c_[EP[:,0],EP[:,2],-EP[:,1]]
np.savez(out,p=P,f=np.array(F),u=np.array(U),eyes=np.array([EP[EP[:,0]>0].mean(0),EP[EP[:,0]<0].mean(0)])); print('saved',P.shape,len(F),EP[EP[:,0]>0].mean(0), np.ptp(EP[EP[:,0]>0],0))
