"""物のシーンを組み立てる。単位 cm。ふつうは scripts/shoot.sh から呼ぶ。"""
import bpy, sys, os, math, argparse, json, hashlib
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdf, shape
from bkit import Mat, add_mesh, vattr, setup_cycles, render, count_triangles

a = argparse.ArgumentParser(); a.add_argument('--res', type=float, default=.5); a.add_argument('--spp', type=int, default=64); a.add_argument('--out'); a.add_argument('--save'); a.add_argument('--crop'); a.add_argument('--azim', type=float)
a = a.parse_args(sys.argv[sys.argv.index('--') + 1:]); FR = json.load(open(shape.PROJ + '/frame.json')); C, L = shape.CAMERA, shape.LIGHT


def material(name, color, rough=.5, metal=0, glass=0, coat=0, bump=(.1, 0), spec=.5):
    m = Mat(name); pos = m.attr('rest').outputs['Vector']; b = m.n('BsdfPrincipled', None, Roughness=rough, Metallic=metal); m.set(b, 'Base Color', (*color, 1)); m.set(b, 'Transmission Weight', glass); m.set(b, 'Coat Weight', coat); m.set(b, 'Specular IOR Level', spec)
    if bump[1]: m.set(b, 'Normal', m.n('Bump', None, Height=m.n('TexNoise', None, Vector=pos, Scale=1 / bump[0], Detail=5.0).outputs[0], Strength=bump[1], Distance=bump[0]))
    return m.surface(b)


bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
cam = setup_cycles(sc, FR['out'], a.res, a.spp, L['look'] if L['view'] == 'AgX' else 'None', L['exposure'], L['view']); sc.cycles.diffuse_bounces = L['bounces']; d = C['dist']; cam.data.lens = 36 * d / FR['h_cm']; cam.data.shift_x, cam.data.shift_y = FR['cx'] / FR['h_cm'], FR['cz'] / FR['h_cm']
e = math.radians(FR.get('elev', 4)); cam.location = (0, -d * math.cos(e), d * math.sin(e)); cam.rotation_euler = (math.pi / 2 - e, 0, 0)
root = bpy.data.objects.new('Object', None); sc.collection.objects.link(root); root.rotation_euler.z = math.radians(C['azim'] if a.azim is None else a.azim)
mats = {k: material(k, **v) for k, v in shape.MATERIALS.items()}; src = open(shape.__file__, 'rb').read().split(b'\nMATERIALS')[0] + open(sdf.__file__, 'rb').read() + json.dumps(shape.T).encode(); key = hashlib.md5(src).hexdigest()[:10]
for n, (fn, lo, hi, fine, mat) in shape.PARTS.items():
    p = f'{shape.PROJ}/cache/{n}.npz'
    if os.path.exists(p) and str(np.load(p)['k']) == key: P, Q = np.load(p)['P'], np.load(p)['Q']
    else: P, Q = sdf.build(fn, lo, hi, fine); np.savez(p, P=P, Q=Q, k=key)
    o = add_mesh(n, P, Q, mats[mat], root); vattr(o, 'rest', P, 'FLOAT_VECTOR'); print(n, len(P))
w = bpy.data.worlds.new('Fill'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[1].default_value = L['fill']; w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
for x, y, z, en, size in [L['key'], *L['extra']]:
    k = bpy.data.lights.new('Light', 'AREA'); k.energy, k.size = en, size; ko = bpy.data.objects.new('Light', k); sc.collection.objects.link(ko); ko.location = (x, y, z); ko.rotation_euler = (Vector((0, 0, FR['h_cm'] / 4)) - ko.location).to_track_quat('-Z', 'Y').to_euler()
if L['floor']:  # 床から壁へ丸くつながる背景
    r = 30; t = np.linspace(0, math.pi / 2, 24); ys = np.r_[-400, L['wall_y'] - r + r * np.sin(t), L['wall_y']]; zs = np.r_[0, r - r * np.cos(t), 400]; n = len(ys)
    V = np.array([(s * 500, yy, zz) for s in (-1, 1) for yy, zz in zip(ys, zs)]); add_mesh('Backdrop', V, [[i, i + n, i + n + 1, i + 1] for i in range(n - 1)], material('Backdrop', L['floor_color'], .9))
if a.out: render(sc, a.out, a.crop)
if a.save: count_triangles(); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.save), compress=True)
