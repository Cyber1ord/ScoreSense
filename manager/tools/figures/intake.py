"""Looks at a player model from a shop before it goes into the game: how heavy it is, whether our movements fit it, whether kit and head come apart, and what his face is like.
    python3 intake.py MODEL.glb|fbx|blend OUTDIR        (needs: pip install bpy)"""
import sys, os, re, math, json, bpy
from mathutils import Vector
SRC, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
# our 22 joints, and what the usual skeletons call them (Mixamo, Unreal, Biped, Rigify/MakeHuman, Character Creator)
SIDE = {'L': r'(left|_l$|\.l$|^l[_ ]|[ _]l[_ ]|\bl\b)', 'R': r'(right|_r$|\.r$|^r[_ ]|[ _]r[_ ]|\br\b)'}
WORDS = {'Pelvis': r'(hips|pelvis|^root$|hip$)', 'Spine': r'spine', 'Neck': r'neck', 'Head': r'head(?!.*(top|end|nub))', 'Clavicle': r'(clavicle|shoulder(?!.*twist))',
         'UpperArm': r'(upper_?arm|uparm|(left|right)arm$|\barm\b)(?!.*twist)', 'Forearm': r'(fore_?arm|lower_?arm)(?!.*twist)', 'Hand': r'(hand|wrist)(?!.*(thumb|index|middle|ring|pinky|finger|\d))',
         'Thigh': r'(thigh|upper_?leg|upleg)(?!.*twist)', 'Calf': r'(calf|shin|lower_?leg|(left|right)leg$)(?!.*twist)', 'Foot': r'foot(?!.*(ball|toe))', 'Toe0': r'(toe|ball)(?!.*(end|nub))'}
def clean(n): return re.sub(r'^(mixamorig\d*:|bip\d*[ _]|cc_base_|def-|org-)', '', n.lower())
def joints(arm):
    names = [b.name for b in arm.data.bones]; got = {}
    for part in ['Pelvis', 'Neck', 'Head']:
        for n in names:
            if re.search(WORDS[part], clean(n)): got[part] = n; break
    got['Spine'] = [n for n in names if re.search(WORDS['Spine'], clean(n))][:3] or None
    for part in ['Clavicle', 'UpperArm', 'Forearm', 'Hand', 'Thigh', 'Calf', 'Foot', 'Toe0']:
        for s in 'LR':
            for n in names:
                c = clean(n)
                if re.search(SIDE[s], c) and re.search(WORDS[part], c): got[s + ' ' + part] = n; break
    want = ['Pelvis', 'Neck', 'Head', 'Spine'] + [s + ' ' + p for s in 'LR' for p in ['Clavicle', 'UpperArm', 'Forearm', 'Hand', 'Thigh', 'Calf', 'Foot', 'Toe0']]
    return got, [w for w in want if not got.get(w)]
bpy.ops.wm.read_factory_settings(use_empty=True)
e = SRC.lower().rsplit('.', 1)[-1]
if e in ('glb', 'gltf'): bpy.ops.import_scene.gltf(filepath=SRC)
elif e == 'fbx': bpy.ops.import_scene.fbx(filepath=SRC)
elif e == 'blend': bpy.ops.wm.open_mainfile(filepath=SRC, use_scripts=False)
else: sys.exit('glb, gltf, fbx or blend')
arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']; meshes = [o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.polygons) > 20 and o.name in bpy.context.scene.objects]
bpy.context.view_layer.update(); men = []
for a in arms or [None]:
    his = [m for m in meshes if a is None or any(x.type == 'ARMATURE' and x.object == a for x in m.modifiers) or m.parent == a]
    if not his: continue
    if a: a.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    pts = [m.matrix_world @ Vector(c) for m in his for c in m.bound_box]; lo = Vector([min(p[k] for p in pts) for k in range(3)]); hi = Vector([max(p[k] for p in pts) for k in range(3)])
    tri = sum(sum(len(p.vertices) - 2 for p in m.data.polygons) for m in his); mats = {s.material.name: s.material for m in his for s in m.material_slots if s.material}
    pics = {}
    for n, m in mats.items():
        if m.node_tree:
            for x in m.node_tree.nodes:
                if x.type == 'TEX_IMAGE' and x.image: pics[x.image.name] = [*x.image.size, sorted({l.to_socket.name for o in x.outputs for l in o.links})]
    got, miss = joints(a) if a else ({}, ['everything: it has no skeleton'])
    held = 0
    if a:
        for m in his: held = max(held, max((sum(1 for g in v.groups if g.weight > .01) for v in m.data.vertices), default=0))
    blob = ' '.join([m.name for m in his] + list(mats)).lower(); part = lambda w: bool(re.search(w, blob))
    men.append({'name': a.name if a else his[0].name, 'triangles': tri, 'parts': [m.name for m in his], 'materials': list(mats), 'pictures': pics, 'height': round(hi.z - lo.z, 3), 'joints missing': miss, 'bones': len(a.data.bones) if a else 0, 'most joints a point': held,
        'face moves': [k.name for m in his if m.data.shape_keys for k in m.data.shape_keys.key_blocks][:60], 'kit apart': len(mats) > 1 and part(r'(shirt|jersey|kit|top|cloth|uniform|short)'), 'hair apart': part('hair'), 'eyes apart': part('eye'), '_': (his, lo, hi, got, a)})
sc = bpy.context.scene; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.22, .26, .32, 1)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
def lamp(p, power, size):
    l = bpy.data.lights.new('l', 'AREA'); l.energy = power; l.size = size; o = bpy.data.objects.new('l', l); sc.collection.objects.link(o); return o, p
lamps = [lamp((-1.4, -1.9, .8), 60, 1), lamp((1.8, -1.2, .2), 22, 1.4), lamp((.6, 1.6, 1), 50, .8)]
sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.cycles.transparent_max_bounces = 16
def look(name, at, dist, lens, turn, size):
    cam.data.lens = lens; g = math.radians(turn); cam.location = at + Vector((math.sin(g) * dist, -math.cos(g) * dist, dist * .02)); cam.rotation_euler = (at - cam.location).to_track_quat('-Z', 'Y').to_euler()
    for o, p in lamps: o.location = at + Vector(p) * max(1, dist * .5); o.rotation_euler = (at - o.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.resolution_x, sc.render.resolution_y = size; sc.render.filepath = os.path.join(OUT, name); bpy.ops.render.render(write_still=True)
for i, m in enumerate(men):
    his, lo, hi, got, a = m.pop('_'); tall = hi.z - lo.z; k = tall / 1.82  # some shops measure in centimetres
    for x in meshes: x.hide_render = x not in his
    head = a.matrix_world @ a.data.bones[got['Head']].head_local if a and got.get('Head') else Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z - .2 * k)); face = Vector((head.x, head.y, (head.z + hi.z) / 2))
    for l, _ in lamps: l.data.energy *= k * k if i == 0 else 1
    look(f'man{i:02d}_face.png', face, 1.25 * k, 85, 20, (560, 640)); look(f'man{i:02d}_side.png', face, 1.25 * k, 85, 75, (560, 640)); look(f'man{i:02d}_body.png', (lo + hi) / 2, 4.6 * k, 75, 20, (420, 640))
    good, bad = [], []
    (good if m['triangles'] <= 16000 else bad).append(f"{m['triangles']} triangles a man" + ('' if m['triangles'] <= 16000 else ': has to be made lighter (we draw about 9,000 near by)'))
    (bad if m['joints missing'] else good).append('our movements fit' if not m['joints missing'] else 'joints not found: ' + ', '.join(m['joints missing']))
    (good if m['kit apart'] else bad).append('the kit is a part of its own: it can take the colours of every club' if m['kit apart'] else 'kit and man are one piece: only his head can be used')
    (good if m['hair apart'] else bad).append('hair is a part of its own' if m['hair apart'] else 'hair is baked into the head: it cannot be changed')
    m['good'], m['bad'] = good, bad
json.dump(men, open(os.path.join(OUT, 'report.json'), 'w'), indent=1)
for m in men:
    print(f"\n{m['name']}: {m['height']} high, {m['bones']} bones, pictures {list(m['pictures'].values())}")
    for g in m['good']: print('  good ', g)
    for b in m['bad']: print('  BAD  ', b)
