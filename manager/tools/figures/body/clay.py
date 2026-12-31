import bpy,sys,numpy as np
from mathutils import Vector
def clay(meshes,out,views=(0,.7,3.14),lo=0,hi=1.9,wide=1.4,dots=520,x0=0):
    bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; S.render.engine='CYCLES'; S.cycles.samples=12; S.cycles.device='CPU'; S.render.film_transparent=False
    W=bpy.data.worlds.new('w'); S.world=W; W.use_nodes=True; W.node_tree.nodes['Background'].inputs[0].default_value=(.55,.6,.68,1); W.node_tree.nodes['Background'].inputs[1].default_value=.45
    import math
    for i,yaw in enumerate(views):
        c,s=math.cos(yaw),math.sin(yaw); 
        for p,f,col in meshes:
            q=np.c_[(p[:,0]-x0)*c+p[:,2]*s,p[:,1],-(p[:,0]-x0)*s+p[:,2]*c]; m=bpy.data.meshes.new('m'); m.from_pydata(np.c_[q[:,0]+(i-(len(views)-1)/2)*wide,-q[:,2],q[:,1]].tolist(),[],[list(map(int,a)) for a in f]); m.polygons.foreach_set('use_smooth',[True]*len(m.polygons)); o=bpy.data.objects.new('m',m); S.collection.objects.link(o); M=bpy.data.materials.new('c'); M.use_nodes=True; M.node_tree.nodes['Principled BSDF'].inputs[0].default_value=(*col,1); M.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.6; m.materials.append(M)
    l=bpy.data.lights.new('s','SUN'); l.energy=3; l.angle=.1; o=bpy.data.objects.new('s',l); o.rotation_euler=(.8,.25,-.7); S.collection.objects.link(o)
    k=bpy.data.cameras.new('c'); k.type='ORTHO'; o=bpy.data.objects.new('c',k); o.location=(0,-9,(lo+hi)/2); o.rotation_euler=(1.5708,0,0); S.collection.objects.link(o); S.camera=o
    X=int(wide*len(views)*dots); Y=int((hi-lo)*dots); S.render.resolution_x=X; S.render.resolution_y=Y; k.ortho_scale=max(wide*len(views),hi-lo); S.render.filepath=out; S.view_settings.view_transform='Standard'; bpy.ops.render.render(write_still=True)
