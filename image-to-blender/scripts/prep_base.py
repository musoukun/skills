"""人体モデルを人物のひな形で使える形に直し, 一度だけ書き出す。単位 cm, 両目の中間が原点, -y がカメラ側。
目のふち・唇・小鼻・あごを head_shape.py の線にそろえ, 肌までの距離の表も作る。
blender -b human_base_meshes_bundle.blend --python prep_base.py -- male|female 出力フォルダ"""
import bpy, sys, os, numpy as np, openvdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree
kind, out = sys.argv[sys.argv.index('--') + 1:][:2]; sys.path.insert(0, os.environ['HS'])
import head_shape as hs
o = bpy.data.objects[f'GEO-body_{kind}_realistic']; m = next(m for m in o.modifiers if m.type == 'MULTIRES'); o.hide_viewport = False; o.hide_set(False)
DY = dict(male=-7.25, female=-6.95)[kind]  # 目玉の中心の奥行き


def mesh(level):
    m.levels = m.render_levels = level; dg = bpy.context.evaluated_depsgraph_get(); dg.update(); ev = o.evaluated_get(dg); me = ev.to_mesh()
    P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); Q = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', Q); ev.to_mesh_clear(); return P.reshape(-1, 3), Q.reshape(-1, 4)


E = [bpy.data.objects[f'GEO-body_{kind}_realistic.eye.{s}'] for s in 'LR']; M = [np.array(o.matrix_world.inverted() @ e.matrix_world) for e in E]
V = [np.array([v.co for v in e.data.vertices]) @ q[:3, :3].T + q[:3, 3] for e, q in zip(E, M)]
c = np.array([(v.max(0) + v.min(0)) / 2 for v in V]); s = 6.1 / abs(c[0, 0] - c[1, 0]); org = c.mean(0); to = lambda P: (P - org) * s + [0, DY, 0]
P, Q = mesh(3); P = to(P); P2, Q2 = mesh(2); P2 = to(P2); V = [to(v) for v in V]

# ---------- 元の人体モデルで目のふちと口の線を測る ----------
B = BVHTree.FromPolygons(P2.tolist(), Q2.tolist()); BE = BVHTree.FromPolygons(np.concatenate(V).tolist(), sum([[tuple(i + k * len(V[0]) for i in p.vertices) for p in e.data.polygons] for k, e in enumerate(E)], []))
def ray(b, x, z):
    h = b.ray_cast(Vector((x, -60, z)), Vector((0, 1, 0)))[0]; return h.y if h else 99
G = dict(male=dict(lid=((1.66, -.42), (4.40, -.18)), mouth=(2.78, -6.60, -6.88), lip=(-5.98, -7.58), ala=(1.84, -3.75), nos=(.92, -4.02), sub=-4.42, tip=-3.15, chin=-10.45),
         female=dict(lid=((1.60, -.25), (4.42, -.10)), mouth=(2.42, -6.27, -6.50), lip=(-5.42, -7.32), ala=(1.70, -3.55), nos=(.74, -3.62), sub=-4.12, tip=-2.75, chin=-10.15))[kind]
src, dst = [], []
def pair(a, b):
    for q in (1, -1): src.append([a[0] * q, a[1]]); dst.append([b[0] * q, b[1]])
A, Bl = hs.LID_A, hs.LID_B; ux = lambda t: hs.EYE_X + A + (Bl - A) * t
(ax, az), (bx, bz) = G['lid']
for (x, z), t in (((ax, az), 0), ((bx, bz), 1)): u, l = hs.lid_curves(np.array([A + (Bl - A) * t])); pair((x, z), (ux(t), float((u + l)[0] / 2)))
for x in np.arange(2.25, 3.95, .15):
    zz = np.arange(-1, 1, .01); e = np.array([ray(BE, x, z) < ray(B, x, z) for z in zz]); t = (x - ax) / (bx - ax); u, l = hs.lid_curves(np.array([A + (Bl - A) * t]))
    pair((x, zz[e].max()), (ux(t), float(u[0]))); pair((x, zz[e].min()), (ux(t), float(l[0])))
w, z0, z1 = G['mouth']
for t in (0, .2, .4, .6, .8, 1):
    zz = np.arange(-.35, .35, .01) + z0 + (z1 - z0) * t ** 2; y = np.array([ray(B, w * t * .985, z) for z in zz]); z = zz[y.argmax()] if t < .9 else z1
    pair((w * t, z), (hs.MOUTH_W * t, float(hs.mouth_line(np.array([hs.MOUTH_W * t]))[0])))
u, l = hs.lip_borders(np.array([0., .45, 1.2]))
for i, (k, f, g) in enumerate(((0, -.10, 0), (.45, 0, .0), (1.2, -.18, .12))): pair((k * w / hs.MOUTH_W, G['lip'][0] + f), (k, float(u[i]))); pair((k * w / hs.MOUTH_W, G['lip'][1] + g), (k, float(l[i])))
pair(G['ala'], (1.60, -3.95)); pair(G['nos'], (.70, -4.22)); pair((0, G['sub']), (0, -4.62)); pair((0, G['tip']), (0, -3.42)); pair((0, G['chin']), (0, -10.35)); pair((2.6, G['chin'] + .75), (2.6, -9.6))
for z in (2.2, 3.5, 6, 9): pair((0, z), (0, z)); pair((3, z), (3, z)); pair((5.5, z), (5.5, z))
for x, z in ((6.5, 0), (6.4, -3), (6, -6), (5.6, -8.5), (5.2, -11), (2, -12.5), (0, -13), (8, -3), (8, 3)): pair((x, z), (x, z))
C, D = np.array(src), np.array(dst); u, i = np.unique(C.round(4), axis=0, return_index=True); C, D = C[i], D[i]; n = len(C)
K = np.sqrt(((C[:, None] - C[None]) ** 2).sum(-1) + .02) - np.eye(n) * 1e-3; T = np.c_[np.ones(n), C]; W = np.linalg.solve(np.block([[K, T], [T.T, np.zeros((3, 3))]]), np.r_[D - C, np.zeros((3, 2))])
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def reg(P):
    R = P.copy(); k = ss(3, -3, P[:, 1]) * ss(-14, -10.5, P[:, 2]) * ss(12, 9, P[:, 2]) * ss(9, 7, np.abs(P[:, 0])); j = np.where(k > 0)[0]
    for a in range(0, len(j), 40000):
        q = j[a:a + 40000]; X = P[q][:, [0, 2]]; d = np.sqrt(((X[:, None] - C[None]) ** 2).sum(-1) + .02) @ W[:n] + np.c_[np.ones(len(q)), X] @ W[n:]; R[np.ix_(q, [0, 2])] += k[q, None] * d
    return R
P, P2 = reg(P), reg(P2); print('OUT そろえた量 最大', np.abs(D - C).max().round(2), 'cm')

# ---------- 距離の表 ----------
def table(P, Q, h, lo, hi, half):
    g = openvdb.FloatGrid.createLevelSetFromPolygons(((P - lo) / h).astype(np.float32), quads=Q.astype(np.uint32), halfWidth=half); N = np.ceil((np.array(hi) - lo) / h).astype(int) + 1
    a = np.empty(tuple(N), np.float32); g.copyToArray(a, ijk=(0, 0, 0)); return (a * h).astype(np.float16)
lo1, lo2 = np.array([-9.5, -12.5, -13.]), np.array([-26., -14., -36.])
fine = table(P2, Q2, .1, lo1, [9.5, 14, 13], 12); wide = table(P2, Q2, .25, lo2, [26, 16, 14], 28)
# 耳を除いた頭の横の面: 横から見た奥行きの, 耳の所をなめらかに埋める
B = BVHTree.FromPolygons(P2.tolist(), Q2.tolist()); ys, zs = np.arange(-8, 10, .15), np.arange(-9, 6, .15); X = np.zeros((len(ys), len(zs)))
for a, y in enumerate(ys):
    for b, z in enumerate(zs): h = B.ray_cast(Vector((40, y, z)), Vector((-1, 0, 0)))[0]; X[a, b] = h.x if h else 0
Y, Z = np.meshgrid(ys, zs, indexing='ij'); near = (Z > -6.5) & (Z < 2.5) & (Y > -4) & (Y < 5); cols = X.copy()
# 耳 = 前後の頬と後頭部を結ぶ線より外へ出た所
r = np.stack([np.interp(ys, [-4, 5], [X[np.argmin(abs(ys + 4)), b], X[np.argmin(abs(ys - 5)), b]]) for b in range(len(zs))], 1); print('OUT 耳の出', (X - r)[near].max().round(2))
ear = near & (X > 0); H = X.copy(); ex = np.argwhere((np.abs(np.gradient(X, .15, axis=0)) > 1.2) & near); y0, y1, zlo, zhi = ys[ex[:, 0].min()] - .3, ys[ex[:, 0].max()] + .3, zs[ex[:, 1].min()] - .3, zs[ex[:, 1].max()] + .3
print('OUT 耳の範囲 y', y0.round(1), y1.round(1), 'z', zlo.round(1), zhi.round(1)); hole = (Y > y0) & (Y < y1) & (Z > zlo) & (Z < zhi); H[hole] = r[hole]
for _ in range(3000): L = (np.roll(H, 1, 0) + np.roll(H, -1, 0) + np.roll(H, 1, 1) + np.roll(H, -1, 1)) / 4; H[hole] = L[hole]
k = (P[:, 2] > -36) & (np.abs(P[:, 0]) < 25); keep = k[Q].all(1); Q = Q[keep]; u, i = np.unique(Q, return_inverse=True); P, Q = P[u], i.reshape(-1, 4)
np.savez(f'{out}/base_{kind}.npz', P=P.astype(np.float32), Q=Q.astype(np.int32), fine=fine, wide=wide, lo1=lo1, lo2=lo2, side=H.astype(np.float32), sy=ys, sz=zs, hole=np.array([y0, y1, zlo, zhi]), ball=np.array([1.1145, DY]), lids=np.array([ray(B, x, z) for x, z in ((ux(.08), -.40), (ux(.5), 0.45))]))
print('OUT', kind, len(P), fine.shape, wide.shape, 'nose', P[:, 1].min().round(2))
