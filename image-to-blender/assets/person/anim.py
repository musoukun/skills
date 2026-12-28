"""表情(シェイプキー)・首・目・髪の遅れを作り、361 フレーム分の動きを付ける。"""
import bpy, math
from bkit import add_mesh, plain_mat
import numpy as np
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree
import head_shape as hs
from look import LOOK
from sdf import sstep, gauss, F

HINGE = np.array([0, 0.3, -3.0])
N = 361


def rotx(P, c, a):
    y, z = P[:, 1] - c[1], P[:, 2] - c[2]; ca, sa = np.cos(a), np.sin(a)
    return np.stack([P[:, 0], c[1] + y * ca - z * sa, c[2] + y * sa + z * ca], 1)


# ---------- 表情の形 ----------
def jaw_weight(P):
    x, y, z = P.T; ax = np.abs(x); zm = hs.mouth_line(ax)
    hard = (z < zm).astype(float); soft = sstep(zm + 1.3, zm - 1.9, z)
    k = sstep(.62, 1.0, ax / hs.MOUTH_W)
    k = np.maximum(k, sstep(-7.0, -5.5, y))
    return (hard * (1 - k) + soft * k) * sstep(-13.5, -10.8, z) * sstep(.5, -4.0, y) * (z < -3.5)


def blink(P, amt, low=.16):
    x, y, z = P.T; xl = np.abs(x) - hs.EYE_X; yl, zl = y - hs.EYE_Y, z - hs.EYE_Z
    up, lo = hs.lid_curves(xl)
    R = 1.50; f = lambda h: np.arctan2(h, np.sqrt(np.clip(R * R - (xl * .85) ** 2 - h * h, .2, None)))
    gap = np.maximum(up - lo, 0); meet = lo + low * gap
    side = sstep(hs.LID_B + .5, hs.LID_B, xl) * sstep(hs.LID_A - .45, hs.LID_A + .02, xl) * sstep(-.25, -.60, yl)
    wu = sstep(up + .95, up + .02, zl) * (zl > (up + lo) / 2) * side
    wl = sstep(lo - .60, lo - .0, zl) * (zl <= (up + lo) / 2) * side
    da = (f(meet) - f(up) + .012) * wu + (f(meet) - f(lo) - .012) * wl
    a = da * amt; ca, sa = np.cos(a), np.sin(a)
    # 目の中心を軸に回す（手前が -y なので符号に注意）
    yn = yl * ca + zl * sa; zn = zl * ca - yl * sa
    out = P.copy(); out[:, 1] = hs.EYE_Y + yn; out[:, 2] = hs.EYE_Z + zn
    out[:, 1] -= .05 * amt * np.maximum(wu, wl) * np.sin(math.pi * amt * .5)
    return out - P


def shapes(P):
    x, y, z = P.T; ax = np.abs(x); s = np.sign(x); fr = sstep(-3.0, -6.0, y); zm = hs.mouth_line(ax)
    V = lambda dx, dy, dz: np.stack([dx, dy, dz], 1)
    lipz = sstep(1.5, .2, np.abs(z - zm)) * sstep(3.4, 2.0, ax) * fr
    K = {}
    K['blink50'] = blink(P, .5); K['blink100'] = blink(P, 1.0) + V(0 * x, -.10 * hs.crease_w(ax, y, z, .075), 0 * x)  # 閉じたら二重の線のくぼみを埋める
    # 笑顔: 口角が外と上へ, 頬が上がる, 下まぶたが上がる
    c = gauss(ax, z, 2.45, -6.45, 1.00, .85) * fr
    ck = gauss(ax, z, 3.9, -3.3, 1.35, 1.15) * fr
    nl = ax - np.interp(z, [-7.2, -4.0], [3.35, 1.95])
    fold = np.exp(-(nl / .20) ** 2) * sstep(-7.4, -6.2, z) * sstep(-3.7, -4.5, z) * fr
    xl = ax - hs.EYE_X; up, lo = hs.lid_curves(xl)
    ll = gauss(xl, z, 0, -.72, 1.2, .34) * fr
    K['smile'] = V(s * (.42 * c + .10 * ax / 2.3 * lipz), .30 * c - .22 * ck + .085 * fold, .40 * c + .30 * ck + .11 * ll)
    # 目を細める
    K['squint'] = V(0 * x, -.07 * ll - .08 * ck, .17 * ll + .16 * ck - .10 * gauss(xl, z, .1, 1.6, 1.6, .5) * fr)
    # 口を開ける
    w = jaw_weight(P); K['jaw'] = (rotx(P, HINGE, math.radians(8.0)) - P) * w[:, None]
    lu = (z >= zm) * sstep(1.6, .1, z - zm) * sstep(2.6, 1.2, ax) * sstep(-6.5, -8.0, y)
    K['lipup'] = V(0 * x, .08 * lu, .46 * lu * (.75 + .25 * np.exp(-(ax / 1.2) ** 2)))
    # 唇を押し合わせる
    lp = np.exp(-((z - zm) / .80) ** 2) * sstep(2.7, 1.9, ax) * sstep(-7.0, -8.3, y)
    K['press'] = V(s * .06 * lp, .22 * lp, -(z - zm) * .44 * lp)
    K['brow'] = V(0 * x, 0 * x, .24 * gauss(ax, z, 3.0, 2.2, 2.2, .9) * fr)
    b = sstep(-15, -24, z)
    K['breathe'] = V(x * .008 * b, -.16 * b * sstep(4, -3, y), .13 * sstep(-13, -20, z))
    return {k: v.astype(F) for k, v in K.items()}


def add_keys(o, base, deltas):
    o.shape_key_add(name='Basis')
    for k, d in deltas.items():
        b = o.shape_key_add(name=k); b.slider_min, b.slider_max = -1, 1.5
        b.points.foreach_set('co', (base + d).astype(F).ravel()); b.value = 0


# ---------- 眉・まつ毛・産毛を肌に付いて動かす ----------
def unit(v): return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def attach_nodes(skin):
    t = bpy.data.node_groups.new('AttachToSkin', 'GeometryNodeTree')
    t.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n = t.nodes.new; L = t.links.new
    gi, go = n('NodeGroupInput'), n('NodeGroupOutput'); oi = n('GeometryNodeObjectInfo'); oi.inputs['Object'].default_value = skin
    pos = n('GeometryNodeInputPosition'); p = []
    for i in range(3):
        a = n('GeometryNodeInputNamedAttribute'); a.data_type = 'INT'; a.inputs['Name'].default_value = f'v{i}'
        q = n('GeometryNodeSampleIndex'); q.data_type = 'FLOAT_VECTOR'; q.domain = 'POINT'
        L(oi.outputs['Geometry'], q.inputs['Geometry']); L(pos.outputs[0], q.inputs['Value']); L(a.outputs['Attribute'], q.inputs['Index']); p.append(q.outputs[0])
    def vm(op, a, b):
        m = n('ShaderNodeVectorMath'); m.operation = op; L(a, m.inputs[0]); L(b, m.inputs[1]); return m.outputs[0]
    e1, e2 = vm('SUBTRACT', p[1], p[0]), vm('SUBTRACT', p[2], p[0]); nz = vm('CROSS_PRODUCT', e1, e2)
    ar = n('FunctionNodeAxesToRotation'); ar.primary_axis = 'Z'; ar.secondary_axis = 'X'; L(nz, ar.inputs[0]); L(e1, ar.inputs[1])
    lc = n('GeometryNodeInputNamedAttribute'); lc.data_type = 'FLOAT_VECTOR'; lc.inputs['Name'].default_value = 'loc'
    rv = n('FunctionNodeRotateVector'); L(lc.outputs['Attribute'], rv.inputs['Vector']); L(ar.outputs[0], rv.inputs['Rotation'])
    sp = n('GeometryNodeSetPosition'); L(gi.outputs['Geometry'], sp.inputs['Geometry']); L(vm('ADD', rv.outputs[0], p[0]), sp.inputs['Position']); L(sp.outputs[0], go.inputs[0])
    return t


def attach(o, C, skin, S, group, kind=None, h=.16):
    """C: 毛の点 (n,m,3), S: 肌の点。3 点の三角形に対する位置を覚える。"""
    n, m, _ = C.shape; root = C[:, 0]
    sel = np.where((S[:, 1] < -5) & (S[:, 2] > -11) & (S[:, 2] < 7.5) & (np.abs(S[:, 0]) < 6.6))[0]
    def tree(ix):
        k = KDTree(len(ix))
        for i in ix: k.insert(S[i], int(i))
        k.balance(); return k
    if kind is None: trees = {None: tree(sel)}; lab = [None] * n
    else:
        zc = S[sel]; up, lo = hs.lid_curves(np.abs(zc[:, 0]) - hs.EYE_X); hi = zc[:, 2] > (up + lo) / 2
        ok = zc[:, 1] < hs.EYE_Y - .55
        trees = {True: tree(sel[hi & ok]), False: tree(sel[~hi & ok])}; lab = list(kind)
    I = np.empty((n, 3), np.int32)
    for j in range(n):
        T = trees[lab[j]]; r = root[j]; a = T.find(r)[1]; pa = S[a]
        dz = -h if lab[j] is False else h
        I[j] = a, T.find((pa[0] + h, pa[1], pa[2]))[1], T.find((pa[0], pa[1], pa[2] + dz))[1]
        if len(set(I[j])) < 3: I[j, 1:] = [q[1] for q in T.find_n(pa, 12)][5:12:6]
    p0, e1, e2 = S[I[:, 0]], S[I[:, 1]] - S[I[:, 0]], S[I[:, 2]] - S[I[:, 0]]
    z = unit(np.cross(e1, e2)); x = unit(e1); y = np.cross(z, x)
    d = C - p0[:, None]; loc = np.stack([(d * v[:, None]).sum(-1) for v in (x, y, z)], -1)
    c = o.data
    for i in range(3): c.attributes.new(f'v{i}', 'INT', 'CURVE').data.foreach_set('value', I[:, i].copy())
    c.attributes.new('loc', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', loc.astype(F).ravel())
    md = o.modifiers.new('Attach', 'NODES'); md.node_group = group


# ---------- 髪の遅れ ----------
def lag_nodes(ctl):
    t = bpy.data.node_groups.new('HairLag', 'GeometryNodeTree')
    t.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n = t.nodes.new; L = t.links.new; gi, go = n('NodeGroupInput'), n('NodeGroupOutput')
    oi = n('GeometryNodeObjectInfo'); oi.inputs['Object'].default_value = ctl; sx = n('ShaderNodeSeparateXYZ'); L(oi.outputs['Location'], sx.inputs[0])
    w = n('GeometryNodeInputNamedAttribute'); w.data_type = 'FLOAT'; w.inputs['Name'].default_value = 'lagw'
    cur = n('GeometryNodeInputPosition').outputs[0]
    for i, (ax, c) in enumerate((((0, 0, 1), (0, 1, 0)), ((1, 0, 0), (0, 1, 4)))):
        m = n('ShaderNodeMath'); m.operation = 'MULTIPLY'; L(sx.outputs[i], m.inputs[0]); L(w.outputs['Attribute'], m.inputs[1])
        r = n('ShaderNodeVectorRotate'); r.rotation_type = 'AXIS_ANGLE'; r.inputs['Center'].default_value = c; r.inputs['Axis'].default_value = ax
        L(cur, r.inputs['Vector']); L(m.outputs[0], r.inputs['Angle']); cur = r.outputs[0]
    sp = n('GeometryNodeSetPosition'); L(gi.outputs[0], sp.inputs['Geometry']); L(cur, sp.inputs['Position']); L(sp.outputs[0], go.inputs[0]); return t


def add_lag(o, C, group):
    n, m, _ = C.shape
    w = sstep(6.0, -9.0, C[..., 2]) * np.linspace(0, 1, m)[None] ** .8
    o.data.attributes.new('lagw', 'FLOAT', 'POINT').data.foreach_set('value', w.astype(F).ravel())
    o.modifiers.new('Lag', 'NODES').node_group = group


# ---------- 歯 ----------
def teeth(g, add_mesh, mat, gum):
    sc = bpy.context.scene; jaw = bpy.data.objects.new('Jaw', None); sc.collection.objects.link(jaw); jaw.parent = g['piv']; jaw.location = HINGE
    u, v = np.meshgrid(np.linspace(-np.pi / 2, np.pi / 2, 15), np.linspace(0, 2 * np.pi, 28, endpoint=False), indexing='ij')
    pw = lambda a, e: np.sign(a) * np.abs(a) ** e
    B = np.stack([pw(np.cos(u), .45) * pw(np.cos(v), .55), pw(np.cos(u), .45) * pw(np.sin(v), .75), pw(np.sin(u), .55)], -1).reshape(-1, 3)
    i = np.arange(14)[:, None] * 28; j = np.arange(28)[None]; k = (j + 1) % 28
    q = np.stack([i + j, i + k, i + 28 + k, i + 28 + j], -1).reshape(-1, 4)
    for up, W, H, zc, yf in ((True, [.43, .33, .38, .35, .35, .48], [.50, .44, .49, .43, .41, .40], -6.42, -8.80), (False, [.27, .30, .34, .35, .35, .50], [.42, .42, .46, .42, .40, .38], -7.36, -8.45)):
        V, Q, n = [], [], 0; ang = 0.0
        a, b = (2.75, 3.1) if up else (2.55, 2.95)
        for w, h in zip(W, H):
            r = np.hypot(a * np.cos(ang), b * np.sin(ang)); mid = ang + w / r; ang += 2 * w / r
            for s in (-1, 1):
                p = B * np.array([w * .985, .30, h]); p[:, 0] *= 1 - .10 * (p[:, 2] / h) * (1 if up else -1); p[:, 1] += .06 * (p[:, 2] / h) ** 2
                th = s * np.arctan2(a * np.sin(mid) * 0 + b * np.sin(mid), a * np.cos(mid)); c_, s_ = np.cos(th), np.sin(th)
                x = p[:, 0] * c_ - p[:, 1] * s_; y = p[:, 0] * s_ + p[:, 1] * c_
                V.append(np.stack([x + s * a * np.sin(mid), y + yf + b * (1 - np.cos(mid)) + .3, p[:, 2] + zc - (h - H[0]) * (1 if up else -1) * -1], 1)); Q.append(q + n); n += len(p)
        o = add_mesh('TeethUp' if up else 'TeethLow', np.concatenate(V), np.concatenate(Q), mat, g['piv'] if up else jaw)
        if not up: o.location = -HINGE
        cu = bpy.data.curves.new('Gum', 'CURVE'); cu.dimensions = '3D'; sp = cu.splines.new('POLY'); t = np.linspace(-1.35, 1.35, 40); sp.points.add(39)
        for pnt, tt in zip(sp.points, t): pnt.co = (a * math.sin(tt), yf + b * (1 - math.cos(tt)) + .42, zc + (.62 if up else -.60), 1)
        cu.bevel_depth = .36; cu.materials.append(gum); go = bpy.data.objects.new('Gum', cu); sc.collection.objects.link(go); go.parent = g['piv'] if up else jaw
        if not up: go.location = -HINGE
    return jaw


# ---------- 動きの表 ----------
def track(*kv):
    """(フレーム, 値) の間をなめらかにつなぐ。"""
    f = np.arange(1, N + 1, dtype=float); ks = np.array(kv, float); out = np.full(N, ks[0, 1])
    for (a, va), (b, vb) in zip(ks[:-1], ks[1:]):
        t = np.clip((f - a) / max(b - a, 1e-6), 0, 1); e = t ** 3 * (t * (6 * t - 15) + 10); m = f >= a; out[m] = (va + (vb - va) * e)[m]
    return out


def bump(f0, close, hold, open_, v=1.0): return [(f0, 0), (f0 + close, v), (f0 + close + hold, v), (f0 + close + hold + open_, 0)]


def wob(seed, amp, lo=.004, hi=.018):
    r = np.random.default_rng(seed); f = np.arange(N); return amp * sum(np.sin(2 * np.pi * r.uniform(lo, hi) * f + r.uniform(0, 6.28)) for _ in range(4)) / 2


def timeline():
    f = np.arange(1, N + 1, dtype=float); T = {}
    env = track((114, 0), (126, 1), (142, 1), (158, 0)); shake = np.sin((f - 118) * 2 * np.pi / 7.5) * env
    bl = np.zeros(N)
    for b in (bump(20, 3, 1, 6), bump(47, 3, 1, 5, .75), bump(86, 3, 1, 5, .9), bump(118, 8, 24, 14, 1.0), bump(168, 9, 5, 12), bump(228, 3, 1, 6), bump(287, 3, 2, 6), bump(336, 3, 1, 6)): bl = np.maximum(bl, track(*b))
    T['blink'] = np.clip(bl, 0, 1)
    T['smile'] = track((108, 0), (124, 1.0), (146, .92), (164, .25), (188, .18), (222, .85), (361, .78))
    T['squint'] = track((110, 0), (126, 1.0), (146, .9), (166, .15), (220, .50), (361, .45))
    T['jaw'] = track((112, 0), (126, .27), (140, .22), (156, 0)) + .06 * shake
    T['jaw'] = np.clip(T['jaw'], 0, 1); T['lipup'] = track((112, 0), (126, .55), (142, .48), (157, 0))
    T['press'] = track((154, 0), (166, 1.0), (184, .9), (204, 0))
    T['brow'] = track((64, 0), (92, .35), (112, .1), (126, .45), (156, 0), (220, .12), (361, .1))
    T['breathe'] = .5 + .5 * np.sin(2 * np.pi * f / 88 - 1.2) + .35 * shake
    T['yaw'] = track((71, 0), (98, 25), (109, 25), (131, 0)) + wob(1, .7) * track((1, .35), (190, .35), (230, 1.6))
    T['pitch'] = track((112, 0), (130, 9), (146, 7.5), (176, 0), (361, 0)) + 1.0 * shake + wob(2, .6) * track((1, .4), (190, .4), (230, 1.5))
    T['roll'] = track((74, 0), (98, 2.5), (131, -1.5), (150, -3), (190, 0), (240, 2.2), (300, -.6), (361, 1.2)) + wob(3, .4)
    gz = track((46, 0), (51, 21), (68, 21), (72, 21), (90, 14), (97, 14))
    comp = track((86, 0), (99, 1), (361, 1))
    T['eyaw'] = gz * (1 - comp) - T['yaw'] * np.maximum(comp, track((1, 1), (44, 1), (50, 0), (361, 0)))
    T['epitch'] = -T['pitch'] * .85
    return T


def hair_lag(a, k=.085, c=.36):
    p, v = a[0], 0.0; out = []
    for x in a: v += k * (x - p) - c * v; p += v; out.append(p - x)
    return np.array(out)


def keys(idblock, path, vals, index=-1):
    """1 フレームずつの値をまとめて打つ。"""
    for i, v in enumerate(vals):
        if index < 0: setattr(idblock, path, float(v)); idblock.keyframe_insert(path, frame=i + 1)
        else: getattr(idblock, path)[index] = float(v); idblock.keyframe_insert(path, index=index, frame=i + 1)


def rig(g, scn):
    P0 = g['P'].astype(float); PA = hs.place(P0).astype(float); sk = g['skin']
    add_keys(sk, PA, shapes(P0))
    vg = sk.vertex_groups.new(name='head'); w = hs.neck_w(P0); q = np.round(w * 60).astype(int)
    for v in np.unique(q):
        if v: vg.add(np.where(q == v)[0].tolist(), v / 60, 'REPLACE')
    hk = sk.modifiers.new('Neck', 'HOOK'); hk.object = g['head']; hk.vertex_group = 'head'; hk.falloff_type = 'NONE'; hk.strength = 1
    g['head'].rotation_euler = (0, 0, 0); bpy.context.view_layer.update(); hk.matrix_inverse = g['head'].matrix_world.inverted() @ sk.matrix_world
    ag = attach_nodes(sk)
    attach(g['brows'], g['B'], sk, PA, ag); attach(g['lashes'], g['L'], sk, PA, ag, kind=g['lup'].tolist()); attach(g['fuzz'], g['Z'], sk, PA, ag)
    if g['beard']: attach(g['beard'], g['D'], sk, PA, ag)
    ctl = bpy.data.objects.new('HairLagCtl', None); g['sc'].collection.objects.link(ctl); lg = lag_nodes(ctl)
    for o, c in ((g['hair'], g['H']), (g['streak'], g['S'])):
        if o: add_lag(o, c, lg)
    gum = plain_mat('Gum', (.50, .13, .12), .25, .08); ivory = plain_mat('Teeth', (.86, .79, .69), .22, .06)
    b = next(n for n in ivory.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Emission Color'].default_value = (.9, .80, .68, 1); b.inputs['Emission Strength'].default_value = .55  # 口の奥は暗く沈むので少し補う
    jaw = teeth(g, add_mesh, ivory, gum)
    # 服も胸の動きに合わせる
    cl = g['cloth']; cp = g['CP'].astype(float); add_keys(cl, cp, {'breathe': shapes(cp)['breathe']})
    return dict(ctl=ctl, jaw=jaw)


def animate(g, r):
    T = timeline(); po, gz = LOOK['pose'], LOOK['gaze']
    for k in ('yaw', 'pitch', 'roll'): T[k] = T[k] + po[k]
    T['eyaw'], T['epitch'] = T['eyaw'] + gz['yaw'], T['epitch'] + .85 * po['pitch'] + gz['pitch']; sc = g['sc']; sc.frame_start, sc.frame_end = 1, N; kb = g['skin'].data.shape_keys.key_blocks
    b = T['blink']; keys(kb['blink50'], 'value', np.where(b < .5, 2 * b, 2 - 2 * b)); keys(kb['blink100'], 'value', np.where(b < .5, 0, 2 * b - 1))
    for k in ('smile', 'squint', 'jaw', 'lipup', 'press', 'brow', 'breathe'): keys(kb[k], 'value', T[k])
    keys(g['cloth'].data.shape_keys.key_blocks['breathe'], 'value', T['breathe'])
    D = math.radians
    keys(g['head'], 'rotation_euler', np.radians(T['pitch']), 0); keys(g['head'], 'rotation_euler', np.radians(T['roll']), 1); keys(g['head'], 'rotation_euler', np.radians(T['yaw']), 2)
    keys(g['head'], 'location', -8.5 + .10 * T['breathe'], 2)
    for e in g['eyes']:
        keys(e, 'rotation_euler', np.radians(T['epitch']), 0); keys(e, 'rotation_euler', np.radians(T['eyaw']), 2)
    keys(r['jaw'], 'rotation_euler', D(8.0) * T['jaw'], 0)
    keys(r['ctl'], 'location', np.radians(hair_lag(T['yaw'])), 0); keys(r['ctl'], 'location', np.radians(hair_lag(T['pitch'])), 1)
