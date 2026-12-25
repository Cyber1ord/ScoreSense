"""quick pictures of meshes with soft light (Cycles, on the processor)"""
import bpy, numpy as np, math
def scene(size=(700, 1000), samples=24):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = samples; s.cycles.use_denoising = False
    s.render.resolution_x, s.render.resolution_y = size; s.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .6, .7, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .55
    for loc, e, size_ in (((-2.2, -3.2, 3.4), 190, 1.2), ((2.6, -2.0, 2.0), 45, 2.0), ((1.6, 3.0, 2.8), 160, 1.0), ((-2.0, 3.0, 2.2), 90, 1.0)):
        l = bpy.data.lights.new('l', 'AREA'); l.energy = e; l.size = size_; o = bpy.data.objects.new('l', l); s.collection.objects.link(o); o.location = loc
        import mathutils; o.rotation_euler = (mathutils.Vector((0, 0, 1.1)) - mathutils.Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return s
def mesh(name, p, i, colour=(.8, .1, .1, 1), smooth=True, rough=.75):
    """p in the axes of the game (y up, z to us)"""
    q = np.c_[p[:, 0], -p[:, 2], p[:, 1]]; me = bpy.data.meshes.new(name); me.from_pydata(q.tolist(), [], np.asarray(i).tolist()); me.update()
    if smooth: me.shade_smooth()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = colour; b.inputs['Roughness'].default_value = rough; me.materials.append(m); return o
def shoot(path, yaw=0., look=(0, 1.05), high=1.3, dist=6.):
    s = bpy.context.scene; c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); s.collection.objects.link(o); a = math.radians(yaw); c.type = 'PERSP'; c.sensor_fit = 'VERTICAL'; c.angle = 2 * math.atan(high / 2 / dist)
    o.location = (look[0] + math.sin(a) * dist, -math.cos(a) * dist, look[1]); o.rotation_euler = (math.pi / 2, 0, a); s.camera = o; s.render.filepath = path; s.render.image_settings.file_format = 'JPEG'; s.render.image_settings.quality = 92; bpy.ops.render.render(write_still=True)
