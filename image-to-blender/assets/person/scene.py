import os
"""人物のシーンを組み立てる。単位 cm。ふつうは scripts/shoot.sh から呼ぶ。
blender -b --python scene.py -- [--res 0.5] [--spp 64] [--crop x0,y0,x1,y1] [--out a.png] [--save a.blend] [--views side,faceside] [--anim --frames 1,24,60]"""
import bpy, sys, os, math, time, argparse
import numpy as np
from mathutils import Vector, Quaternion
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import head_shape as hs, hair, paint, scalp
from look import LOOK, FRAME, WARP, PROJ
from prebuild import PARTS
from sdf import F, sstep, smin, ellipsoid, grad
from bkit import Mat, image, hair_mat, glass_mat, plain_mat, add_mesh, vattr, add_curves, lathe, setup_cycles, render, count_triangles

CACHE = os.path.join(PROJ, 'cache')
tint = lambda name, c: tuple(float(np.clip(a * b, 0, .95)) for a, b in zip(c, LOOK['tint'][name]))


def args():
    a = argparse.ArgumentParser(); a.set_defaults(cache=CACHE)
    a.add_argument('--res', type=float, default=.5); a.add_argument('--spp', type=int, default=64)
    a.add_argument('--crop'); a.add_argument('--out'); a.add_argument('--save'); a.add_argument('--turn', type=float, default=0, help='カメラを人のまわりに回す角度。頭も体も動かさない'); a.add_argument('--bust', action='store_true', help='肩と胸の上まで入る画角にする'); a.add_argument('--orbit', help='カメラを回しながら続けて撮る角度 (例 -90,-45,0)。--out は %%04d 入り'); a.add_argument('--first', type=int, default=0)
    a.add_argument('--nohair', action='store_true')
    a.add_argument('--views', help='front,side,face,faceside: 遠近なしの正面と横。--out は %%s を含む名前にする')
    a.add_argument('--profile', action='store_true', help='頭を回さず, カメラを真横に置いて撮る (遠近なし。前後 -13〜11, 高さ 7〜-13 cm)')
    a.add_argument('--tall', action='store_true', help='--profile の範囲を, 頭のてっぺんまで広げる (高さ 14〜-13 cm)')
    a.add_argument('--anim', action='store_true'); a.add_argument('--frames')
    return a.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


# ---------- 材質 ----------
SIDE_GAIN = np.ones(3, F); EAR = NAPE = None


def mixcol(m, a, col, by='ear'):
    x = m.n('Mix', dict(data_type='RGBA')); i = {s.identifier: s for s in x.inputs}; m.t.links.new(a, i['A_Color']); i['B_Color'].default_value = (*map(float, col), 1); m.t.links.new(m.attr(by).outputs['Fac'], i['Factor_Float']); return next(o for o in x.outputs if o.identifier == 'Result_Color')


def mixc(m, a, b, f):
    x = m.n('Mix', dict(data_type='RGBA')); i = {s.identifier: s for s in x.inputs}; m.t.links.new(a, i['A_Color']); m.t.links.new(b, i['B_Color']); m.t.links.new(f, i['Factor_Float']); return next(o for o in x.outputs if o.identifier == 'Result_Color')


def skin_mat(cache):
    lt = float(np.clip(np.mean(tint('hair', LOOK['hair']['color'])) / .08, 0, 1)); scalp = tuple(np.array(tint('hair', (.012, .009, .008))) * (1 - lt) + np.array(tint('skin', (.40, .24, .16))) * lt)  # 明るい髪では地肌も明るい
    c_, r_, h_, _ = PARTS['paint'](cache); d = dict(c=c_, r=r_, h=h_)
    m = Mat('Skin'); uv = m.n('UVMap', dict(uv_map='face'))
    tex = lambda n, a, c: m.n('TexImage', dict(image=image(n, a, c), extension='EXTEND', interpolation='Cubic'), Vector=uv)
    c, r, h = tex('skin_color', d['c'], True), tex('skin_rough', d['r'], False), tex('skin_height', d['h'] * 20 + .5, False)
    dk = m.attr('dark').outputs['Fac']; bd = m.attr('body').outputs['Fac']; sc_ = m.attr('scalp').outputs['Fac']
    P = m.attr('rest'); pos = P.outputs['Vector']
    mott = m.n('TexNoise', None, Vector=pos, Scale=.45, Detail=6.0)
    warm = m.n('Mix', dict(data_type='RGBA', blend_type='MULTIPLY'))
    wi = {s.identifier: s for s in warm.inputs}
    wi['Factor_Float'].default_value = .45; m.t.links.new(c.outputs[0], wi['A_Color'])
    ramp = m.n('ValToRGB', None, Fac=mott.outputs[0])
    ramp.color_ramp.elements[0].color = (.86, .72, .66, 1); ramp.color_ramp.elements[0].position = .3
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1); ramp.color_ramp.elements[1].position = .7
    m.t.links.new(ramp.outputs[0], wi['B_Color'])
    b1 = m.n('Bump', None, Height=h.outputs[0], Strength=1.0, Distance=.05)
    mic = m.n('TexVoronoi', dict(feature='F1'), Vector=pos, Scale=26.0)
    b2 = m.n('Bump', None, Height=mic.outputs[0], Strength=.6, Distance=.006, Normal=b1)
    b = m.n('BsdfPrincipled', dict(subsurface_method='RANDOM_WALK_SKIN', distribution='MULTI_GGX'), IOR=1.42, Roughness=m.math('ADD', r.outputs[0], m.math('MULTIPLY', bd, .10)), Normal=b2)
    col_out = next(o for o in warm.outputs if o.identifier == 'Result_Color')
    def mix(a, col, f):
        x = m.n('Mix', dict(data_type='RGBA')); i = {s.identifier: s for s in x.inputs}
        m.t.links.new(a, i['A_Color']); i['B_Color'].default_value = (*col, 1); m.t.links.new(f, i['Factor_Float'])
        return next(o for o in x.outputs if o.identifier == 'Result_Color')
    # 首と胸の細かいしみ
    vo = m.n('TexVoronoi', dict(feature='F1'), Vector=pos, Scale=1.5); sp = m.n('TexNoise', None, Vector=pos, Scale=9.0)
    spot = m.math('MULTIPLY', m.math('LESS_THAN', m.math('ADD', vo.outputs['Distance'], m.math('MULTIPLY', sp.outputs[0], .10)), .125), m.math('MULTIPLY', bd, .60 * min(LOOK['skin']['freckles'], 1)))
    red = m.math('MULTIPLY', m.math('MULTIPLY', m.math('SUBTRACT', m.n('TexNoise', None, Vector=pos, Scale=.22, Detail=4.0).outputs[0], .42), .6), bd)
    red.node.use_clamp = True
    col_out = mix(mix(col_out, tint('skin', (.56, .19, .125)), red), tint('skin', (.36, .13, .06)), spot)
    col_out = mix(col_out, tint('skin', (.60, .355, .212)), m.attr('nside').outputs['Fac'])  # 首の両わき
    base = mix(mix(col_out, scalp, m.math('MULTIPLY', sc_, (.985 - .25 * lt) if LOOK['hair']['n'] else 0)), tint('skin', (.045, .016, .013)), m.math('MAXIMUM', m.math('MULTIPLY', dk, .90), m.math('MULTIPLY', m.attr('hole').outputs['Fac'], .42)))
    ph = os.path.join(PROJ, 'cache', 'photo.npz')
    if os.path.exists(ph):  # お手本の肌の色と模様を, カメラから見た位置で写す
        d_ = np.load(ph); pu = m.n('UVMap', dict(uv_map='photo')); t_ = m.n('TexImage', dict(image=image('photo', d_['c'][::-1], True), extension='EXTEND', interpolation='Cubic'), Vector=pu)
        sp = os.path.join(PROJ, 'cache', 'side.npz')
        if os.path.exists(sp):  # 横を向いた所は, 三面図の横顔から写す
            ts = m.n('TexImage', dict(image=image('photo_side', np.clip(np.load(sp)['c'][::-1] * SIDE_GAIN, .004, .95), True), extension='EXTEND', interpolation='Cubic'), Vector=m.n('UVMap', dict(uv_map='photo_side'))); base = mixc(m, mixcol(m, base, NAPE, 'behind') if NAPE is not None else base, ts.outputs[0], m.attr('side_w').outputs['Fac'])
        x = m.n('Mix', dict(data_type='RGBA')); i_ = {s.identifier: s for s in x.inputs}; m.t.links.new(base, i_['A_Color']); m.t.links.new(t_.outputs[0], i_['B_Color']); m.t.links.new(m.attr('photo_w').outputs['Fac'], i_['Factor_Float']); base = next(o for o in x.outputs if o.identifier == 'Result_Color')
    if EAR is not None:  # 耳は横顔の絵と形が合わないので写さない。色むらと, くぼみの赤みと影を付ける
        en = m.n('ValToRGB', None, Fac=m.n('TexNoise', None, Vector=pos, Scale=1.1, Detail=8.0, Roughness=.65).outputs[0]); e0, e1 = en.color_ramp.elements; e0.position, e1.position = .32, .68; e0.color, e1.color = (*np.clip(np.multiply(EAR, (.84, .66, .60)), 0, 1), 1), (*np.clip(np.multiply(EAR, (.99, .97, .95)), 0, 1), 1)
        base = mixc(m, base, mix(en.outputs[0], np.multiply(EAR, (.62, .34, .27)), m.attr('ear_in').outputs['Fac']), m.attr('ear').outputs['Fac'])
    m.set(b, 'Base Color', base)
    m.set(b, 'Subsurface Weight', 1.0); m.set(b, 'Subsurface Radius', (1.0, .36, .20)); m.set(b, 'Subsurface Scale', .11)
    m.set(b, 'Subsurface IOR', 1.4); m.set(b, 'Subsurface Anisotropy', .75)
    hol = m.attr('hole').outputs['Fac']; m.set(b, 'Specular IOR Level', m.math('MULTIPLY', m.math('SUBTRACT', 1.0, hol), .55 if not os.path.exists(os.path.join(PROJ, 'cache', 'photo.npz')) else .30))  # 鼻の穴の中は光らせない
    m.set(b, 'Sheen Weight', .05); m.set(b, 'Sheen Roughness', .4)
    return m.surface(b)


def cloth_photo():
    p = os.path.join(PROJ, 'cache', 'photo.npz'); d = np.load(p) if os.path.exists(p) else {}
    return np.clip(d['cl'] * d['clg'], .002, .95).astype(F) if 'cl' in d else None


def photo_uv(o, q):
    """カメラから見た位置を, お手本の絵の位置にする。"""
    k = (hs.LENS_Y - hs.CAM_Y) / (q[:, 1] - hs.CAM_Y); uv = np.stack([(q[:, 0] * k - FRAME['cx']) / FRAME['w_cm'] + .5, (hs.CAM_Z + (q[:, 2] - hs.CAM_Z) * k - FRAME['cz']) / FRAME['h_cm'] + .5], 1); vi = np.empty(len(o.data.loops), np.int32); o.data.loops.foreach_get('vertex_index', vi); o.data.uv_layers.new(name='photo').uv.foreach_set('vector', uv[vi].astype(F).ravel())


def in_photo(q):
    """お手本の絵に写っている所だけ 1。外では端の色が伸びて縞になるので, 写した色を使わない。"""
    k = (hs.LENS_Y - hs.CAM_Y) / (q[:, 1] - hs.CAM_Y); u = np.abs(q[:, 0] * k - FRAME['cx']) / FRAME['w_cm']; v = (FRAME['cz'] - hs.CAM_Z - (q[:, 2] - hs.CAM_Z) * k) / FRAME['h_cm']  # 上の端より上は髪なので見ない
    return sstep(.505, .47, u) * sstep(.505, .47, v)


def cloth_w(q, Q):
    """服に, お手本の色としわを写す強さ。正面を向いていて, 絵に写っている所だけ 1。"""
    fn = np.cross(q[Q[:, 2]] - q[Q[:, 0]], q[Q[:, -1]] - q[Q[:, 1]]); no = np.stack([np.bincount(Q.ravel(), np.repeat(fn[:, i], Q.shape[1]), len(q)) for i in range(3)], 1); no /= np.maximum(np.linalg.norm(no, axis=1), 1e-9)[:, None]; no *= np.sign((no * (q - [0, 1, q[:, 2].mean()])).sum(1).mean())
    vd = np.array([0, hs.CAM_Y, hs.CAM_Z]) - q; vd /= np.linalg.norm(vd, axis=1)[:, None]; w = sstep(.12, .42, (no * vd).sum(1)) * in_photo(q)
    for _ in range(10): w = np.bincount(Q.ravel(), np.repeat(w[Q].mean(1), Q.shape[1]), len(q)) / np.maximum(np.bincount(Q.ravel(), minlength=len(q)), 1)
    return w


def cloth_plain(q, w):
    """お手本に写っていない所の服の色。髪がかからない, 胸の真ん中の色を使う。"""
    c = cloth_photo(); k = (hs.LENS_Y - hs.CAM_Y) / (q[:, 1] - hs.CAM_Y); j = (w > .8) & (np.abs(q[:, 0]) < 4.5); h, wd = c.shape[:2]
    if j.sum() < 50: return np.median(c.reshape(-1, c.shape[-1]), 0)[:3]
    x = ((q[j, 0] * k[j] - FRAME['cx']) / FRAME['w_cm'] + .5) * wd; y = (.5 - (hs.CAM_Z + (q[j, 2] - hs.CAM_Z) * k[j] - FRAME['cz']) / FRAME['h_cm']) * h
    return np.median(c[np.clip(y, 0, h - 1).astype(int), np.clip(x, 0, wd - 1).astype(int)], 0)[:3]


def cloth_mat(plain=None):
    m = Mat('Cotton'); rib, trim, edge = m.attr('rib').outputs['Fac'], m.attr('trim').outputs['Fac'], m.attr('edge').outputs['Fac']
    pos = m.attr('rest').outputs['Vector']
    wave = m.math('ABSOLUTE', m.math('SINE', m.math('MULTIPLY', rib, math.pi / .13)))
    wave = m.math('POWER', wave, .55) if LOOK['cloth']['rib'] else m.math('ADD', m.math('MULTIPLY', wave, .06), .9)
    sep = m.n('SeparateXYZ', None, Vector=pos)
    kn = m.math('MULTIPLY', m.math('SINE', m.math('MULTIPLY', sep.outputs[2], 2 * math.pi / .115)), m.math('SINE', m.math('MULTIPLY', rib, 2 * math.pi / .10)))
    fz = m.n('TexNoise', None, Vector=pos, Scale=14.0, Detail=5.0)
    seam = m.math('MULTIPLY', m.math('EXPONENT', m.math('MULTIPLY', m.math('POWER', m.math('SUBTRACT', edge, 1.24), 2.0), -900.0)), -1.6)
    hgt = m.math('ADD', m.math('ADD', wave, m.math('MULTIPLY', kn, .16)), m.math('ADD', m.math('MULTIPLY', fz.outputs[0], .5), seam))
    bmp = m.n('Bump', None, Height=hgt, Strength=.9, Distance=.035)
    c = m.n('ValToRGB', None, Fac=wave); c.color_ramp.elements[0].color = (*tint('cloth', np.multiply(LOOK['cloth']['color'], (.52, .53, .55))), 1); c.color_ramp.elements[1].color = (*tint('cloth', np.multiply(LOOK['cloth']['color'], (.86, .87, .90))), 1); c.color_ramp.elements[1].position = .7
    b = m.n('BsdfPrincipled', None, Roughness=.92, Normal=bmp); m.set(b, 'Base Color', c.outputs[0]); m.set(b, 'Specular IOR Level', .15)
    if cloth_photo() is not None:  # お手本に服が写っていれば, 色としわを写す
        m.set(b, 'Base Color', mixcol(m, m.n('TexImage', dict(image=image('photo_cloth', cloth_photo()[::-1], True), extension='EXTEND', interpolation='Cubic'), Vector=m.n('UVMap', dict(uv_map='photo'))).outputs[0], plain, 'cloth_out')); bmp.inputs['Strength'].default_value = .25; m.set(b, 'Specular IOR Level', .05); return m.surface(b)
    m.set(b, 'Sheen Weight', .25); m.set(b, 'Sheen Roughness', .5); m.set(b, 'Subsurface Weight', .3); m.set(b, 'Subsurface Radius', (1, 1, 1)); m.set(b, 'Subsurface Scale', .08)
    return m.surface(b)


# ---------- 物を置く ----------
def eyes(cache, parent):
    img = image('eye_color', PARTS['paint'](cache)[3])
    m = Mat('Eyeball'); uv = m.n('UVMap', dict(uv_map='eye'))
    t = m.n('TexImage', dict(image=img, interpolation='Cubic', extension='EXTEND'), Vector=uv)
    b = m.n('BsdfPrincipled', None, Roughness=.55); m.set(b, 'Base Color', t.outputs[0]); m.set(b, 'Subsurface Weight', .15); m.set(b, 'Subsurface Radius', (1, .5, .35)); m.set(b, 'Subsurface Scale', .03); m.set(b, 'Specular IOR Level', 0)
    ball = m.surface(b); cornea = glass_mat('Cornea', 1.376)
    p_ = LOOK['pupil']; r = np.r_[np.linspace(.002, .17 * p_, 6), np.linspace(.18 * p_, .60, 24)]
    y = -(1.02 - .05 * sstep(.2, .55, r) + .012 * np.exp(-((r - .30) / .06) ** 2)); y[r < .172 * p_] = -.99
    R, C = hs.BALL_R / 1.1 - .012, hs.BALL_C / 1.1; a = np.linspace(math.asin(.638 / R), np.radians(178), 80)
    rs, ys = np.r_[r, R * np.sin(a)], np.r_[y, C - R * np.cos(a)]
    V, Q = lathe(rs, ys)
    a2 = np.linspace(.002, np.radians(178), 120); r2 = (R + .012) * np.sin(a2); y2 = C - (R + .012) * np.cos(a2)
    yc = -(np.sqrt(np.clip(.90 ** 2 - r2 ** 2, 0, None)) + 1.0605 - .612); front = (a2 < np.pi / 2) & (r2 < .9)
    y2 = np.where(front, hs.smin(y2, np.where(front, yc, 9), .03), y2)
    V2, Q2 = lathe(r2, y2)
    V, V2 = V * 1.1 - np.array([0, hs.BALL_C, 0]), V2 * 1.1 - np.array([0, hs.BALL_C, 0]); out = []
    for s, nm in ((-1, 'L'), (1, 'R')):
        e = bpy.data.objects.new('Eye' + nm, None); bpy.context.scene.collection.objects.link(e); e.parent = parent
        e.location = (s * (hs.EYE_X + hs.EYE_DX), hs.EYE_Y + hs.BALL_C, hs.EYE_Z + hs.EYE_DZ); e.scale = (1.07 if LOOK['base'] else 1, 1, 1); e.empty_display_size = 1
        if WARP and WARP.get('eye'): e.location.x += WARP['eye'][nm][0]; e.location.z += WARP['eye'][nm][1]
        bend = lambda v: (hs.deepen(v * np.array(e.scale) + np.array(e.location)) - np.array(e.location)) / np.array(e.scale); V_, V2_ = bend(V), bend(V2)  # まぶたと同じだけ前後に動かす
        o = add_mesh('Eyeball' + nm, V_, Q, ball, e)
        u = o.data.uv_layers.new(name='eye'); vi = np.empty(len(o.data.loops), np.int32); o.data.loops.foreach_get('vertex_index', vi)
        u.uv.foreach_set('vector', (V[vi][:, [0, 2]] * [s, 1] / 2.75 + .5).astype(F).ravel())
        add_mesh('Cornea' + nm, V2_, Q2, cornea, e)
        out.append(e)
    # 涙の線と涙丘
    wet = glass_mat('Tear', 1.336); pink = Mat('Caruncle'); b = pink.n('BsdfPrincipled', None, Roughness=.30)
    pink.set(b, 'Base Color', (.30, .105, .090, 1)); pink.set(b, 'Subsurface Weight', .5); pink.set(b, 'Subsurface Scale', .08); pink = pink.surface(b)
    for s in (-1, 1):
        xl = np.linspace(-1.40, 1.15, 48); up, lo = hs.lid_curves(xl); z = lo + .015
        yy = hs.BALL_C - np.sqrt(np.clip((hs.BALL_R + (.02 if LOOK['base'] else .012)) ** 2 - xl ** 2 - z ** 2, .02 if LOOK['base'] else .05, None))
        cu = bpy.data.curves.new('Tear', 'CURVE'); cu.dimensions = '3D'; sp = cu.splines.new('POLY'); sp.points.add(len(xl) - 1)
        for p, q in zip(sp.points, hs.place(np.stack([s * (hs.EYE_X + xl), hs.EYE_Y + yy, z], 1))): p.co = (*map(float, q), 1)
        for i, p in enumerate(sp.points): p.radius = math.sin(math.pi * (i + .5) / len(xl)) ** .5
        cu.bevel_depth = .022; cu.materials.append(wet); o = bpy.data.objects.new('Tear', cu); bpy.context.scene.collection.objects.link(o); o.parent = parent
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16); o = bpy.context.object; o.name = 'Caruncle'
        o.scale = (.16, .11, .10) if LOOK['base'] else (.20, .13, .115); o.location = hs.place(np.array([[s * (hs.EYE_X + hs.LID_A + .17), hs.EYE_Y + (hs.BALL_C - .62 if LOOK['base'] else -.98), -.36]], F))[0]; o.data.shade_smooth(); o.data.materials.append(pink); o.parent = parent
    return out


def star(parent):
    """角の丸い 5 角の星。"""
    n = 220; a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rad = .60 * (1 + .30 * np.cos(5 * a) + .035 * np.cos(10 * a)); rings = []
    for k, y in ((1.0, .0), (1.03, -.05), (1.03, -.12), (.99, -.19), (.90, -.235), (.75, -.26), (.45, -.275), (.15, -.28), (.001, -.28)):
        rings.append(np.stack([rad * k * np.sin(a), np.full(n, y), rad * k * np.cos(a)], -1))
    V = np.concatenate(rings); i = np.arange(len(rings) - 1)[:, None] * n; j = np.arange(n)[None]; k = (j + 1) % n
    m = Mat('Clip'); nz = m.n('TexNoise', None, Scale=18.0); bm = m.n('Bump', None, Height=nz.outputs[0], Strength=.15, Distance=.02)
    b = m.n('BsdfPrincipled', None, Roughness=.52, Normal=bm); m.set(b, 'Base Color', (*LOOK['clip']['color'], 1)); m.set(b, 'Subsurface Weight', .4); m.set(b, 'Subsurface Scale', .1)
    o = add_mesh('StarClip', V, np.stack([i + j, i + n + j, i + n + k, i + k], -1).reshape(-1, 4), m.surface(b), parent)
    p = hair.on_env(np.array([LOOK['clip']['at']], F), 1.0)
    p[:, 0] *= hair.SGN; N = [hair.SGN, 1, 1] * hair.sgrad(p, np.array([1.0], F))[0]; o.location = hs.place((p[0] + N * .36)[None], face=False)[0]
    o.rotation_euler = (Vector((.80, -1, .38)).to_track_quat('-Y', 'Z') @ Quaternion((0, 1, 0), math.radians(6))).to_euler()
    return o


def studio(sc, res, spp):
    li = LOOK['light']; o = setup_cycles(sc, FRAME['out'], res, spp, li['look'], li['exposure'])
    # カメラは両目の少し下に置いたまま, 画像と同じ範囲が写るように画角とずらし (shift) を決める
    cam = o.data; cam.lens = 36 * (hs.LENS_Y - hs.CAM_Y) / FRAME['h_cm']; cam.shift_x = FRAME['cx'] / FRAME['h_cm']; cam.shift_y = (FRAME['cz'] - hs.CAM_Z) / FRAME['h_cm']
    o.location = (0, hs.CAM_Y, hs.CAM_Z); o.rotation_euler = (math.pi / 2, 0, 0)
    f = bpy.data.lights.new('Flash', 'AREA'); f.shape = 'RECTANGLE'; f.size, f.size_y = li['flash_size']; f.energy = li['flash']; f.color = (1, .965, .92)
    fo = bpy.data.objects.new('Flash', f); sc.collection.objects.link(fo); fo.location = li['flash_at']; fo.rotation_euler = (Vector((0, -5, -2)) - fo.location).to_track_quat('-Z', 'Y').to_euler()
    b2 = bpy.data.lights.new('Bounce', 'AREA'); b2.size = 45; b2.energy = li['bounce']; b2.color = (1, .93, .86); bo = bpy.data.objects.new('Bounce', b2); sc.collection.objects.link(bo)  # 服や床からの弱い照り返し
    bo.location = (0, -55, -42); bo.rotation_euler = (Vector((0, -3, -10)) - bo.location).to_track_quat('-Z', 'Y').to_euler(); bo.visible_glossy = False
    w = bpy.data.worlds.new('Fill'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.80, .90, 1, 1); w.node_tree.nodes['Background'].inputs[1].default_value = li['fill']
    wm = Mat('Wall'); nz = wm.n('TexNoise', None, Scale=6.0, Detail=6.0); bm = wm.n('Bump', None, Height=nz.outputs[0], Strength=.12, Distance=.05)
    b = wm.n('BsdfPrincipled', None, Roughness=.85, Normal=bm); wm.set(b, 'Base Color', (*tint('wall', (.70, .725, .76)), 1)); wm.set(b, 'Specular IOR Level', .2)
    add_mesh('Wall', np.array([(x, li['wall_y'], z) for x, z in ((-200, -150), (200, -150), (200, 150), (-200, 150))]), [[0, 1, 2, 3]], wm.surface(b))


def build(a):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    studio(sc, a.res, a.spp)
    t0 = time.time()
    hd = PARTS['head'](a.cache); P, Q = hd[:2]
    head = bpy.data.objects.new('HeadCtl', None); sc.collection.objects.link(head); head.location = (0, 1.0, -8.5)
    piv = bpy.data.objects.new('HeadLocal', None); sc.collection.objects.link(piv); piv.parent = head; piv.location = (0, -1.0, 8.5)
    po = dict(LOOK['pose']); po['yaw'] += a.turn; still = lambda V, w=None: V if a.anim else hs.turned(V, np.ones(V.shape[:-1]) if w is None else w, po)  # 動画では骨組みが回すので, ここでは回さない
    sk = add_mesh('Skin', still(hs.place(P), hs.neck_w(P)), Q, None)
    vattr(sk, 'rest', P, 'FLOAT_VECTOR')
    x_, y_, z_ = P.T; ax_ = np.abs(x_)
    if len(hd) > 2: cv = hd[2] * (ax_ < 3.2) * (z_ < -3.2); hole = sstep(.62, .9, cv) * (z_ > -5.2); dark = sstep(.86, .99, cv); bz_ = (-15.0, -17.0)
    dn = 0 if len(hd) > 2 else sstep(.035, -.015, hs.nostril(ax_, y_, z_)) * sstep(-4.30, -4.02, z_)  # 屋根のすぐ下が一番暗く, 床は肌へなじむ
    dm = sstep(-8.6, -8.0, y_) * (hs.ellipsoid(ax_, y_, z_, (0, -6.5, -6.7), (2.56, 2.61, 1.26)) < .02)
    if len(hd) < 3: hole = sstep(.06, .0, hs.nostril(ax_, y_, z_)); dark = np.clip(dn * .40 + dm * .8, 0, 1); bz_ = (-10.5, -13)
    vattr(sk, 'dark', dark); vattr(sk, 'body', sstep(*bz_, z_))
    vattr(sk, 'hole', hole)
    vattr(sk, 'nside', sstep(-10.5, -12.5, z_) * sstep(1.6, 3.0, ax_) * (0 if LOOK['base'] else 1))
    bare = hair.on_scalp(P); vattr(sk, 'scalp', sstep(-.22, .12, bare) * (z_ > -7) * (1 - hs.is_ear(P)))
    u = sk.data.uv_layers.new(name='face'); vi = np.empty(len(sk.data.loops), np.int32); sk.data.loops.foreach_get('vertex_index', vi)
    u.uv.foreach_set('vector', np.clip(paint.skin_u(P), .001, .999)[vi].astype(F).ravel())
    if os.path.exists(os.path.join(PROJ, 'cache', 'photo.npz')):
        q_ = hs.turned(hs.place(P), hs.neck_w(P), LOOK['pose']); k_ = (hs.LENS_Y - hs.CAM_Y) / (q_[:, 1] - hs.CAM_Y); sx, sz = q_[:, 0] * k_, hs.CAM_Z + (q_[:, 2] - hs.CAM_Z) * k_
        pv = sk.data.uv_layers.new(name='photo'); pv.uv.foreach_set('vector', np.stack([(sx - FRAME['cx']) / FRAME['w_cm'] + .5, (sz - FRAME['cz']) / FRAME['h_cm'] + .5], 1)[vi].astype(F).ravel())
        e1_, e2_ = q_[Q[:, 2]] - q_[Q[:, 0]], q_[Q[:, -1]] - q_[Q[:, 1]]; fn = np.cross(e1_, e2_); no = np.stack([np.bincount(Q.ravel(), np.repeat(fn[:, i], Q.shape[1]), len(P)) for i in range(3)], 1); no /= np.maximum(np.linalg.norm(no, axis=1), 1e-9)[:, None]; no *= np.sign((no * (q_ - [0, 1, -3])).sum(1).mean())  # 頭を回す前の向き
        vd = np.array([0, hs.CAM_Y, hs.CAM_Z]) - q_; vd /= np.linalg.norm(vd, axis=1)[:, None]; fc = (no.reshape(-1, 3) * vd).sum(1)
        ix, iz = np.clip(((sx + 20) / .15).astype(int), 0, 266), np.clip(((sz + 25) / .15).astype(int), 0, 333); top = np.full((267, 334), 99.); np.minimum.at(top, (ix, iz), q_[:, 1])
        sp = os.path.join(PROJ, 'cache', 'side.npz'); has = os.path.exists(sp); noh = 1 - sstep(-.05, .30, bare) * (z_ > -7) * (1 - hs.is_ear(P)); lo, hi = (.30, .62) if has else (.02, .16)
        lw = sstep(-8.0, -9.5, z_) * sstep(2.6, 4.0, ax_) * has; kx = np.maximum(sstep(.30, .60, np.abs(no[:, 0])), lw) if has else 0.0; lo, hi = lo * (.1 + .9 * kx) + .22 * lw, hi * (.35 + .65 * kx) + .22 * lw  # 下を向いた所 (あごの下) は横顔に写らないので, 正面の絵を使う
        wf = sstep(0, 1, (fc - lo) / (hi - lo)) * sstep(3.0, 1.6, q_[:, 1] - top[ix, iz]) * noh
        wf = np.maximum(wf, sstep(-8.3, -9.3, z_) * sstep(.97, .85, np.abs(no[:, 0])) * sstep(-.22, -.42, no[:, 1]) * (q_[:, 1] < -1.5) * noh * (sstep(4.4, 2.8, ax_) if has else 1))  # あごの下は, 横顔にも写らないので, 正面の絵の色を使う。正面を向いていない面に使うと, 模様が伸びる
        for _ in range(14):  # 境目がぎざぎざにならないように, 面の上でならす
            fm = wf[Q].mean(1); wf = np.bincount(Q.ravel(), np.repeat(fm, Q.shape[1]), len(P)) / np.maximum(np.bincount(Q.ravel(), minlength=len(P)), 1)
        wf = wf * noh * in_photo(q_); vattr(sk, 'photo_w', wf)
        if has:
            global SIDE_GAIN, EAR, NAPE
            ya_ = math.radians(((WARP or {}).get('side') or {}).get('yaw', 0)); d = np.load(sp); h_, w_ = d['c'].shape[:2]; r_ = hs.place(P); y2, z2 = r_[:, 1] * math.cos(ya_) + np.abs(r_[:, 0]) * math.sin(ya_), r_[:, 2]; ie = hs.is_ear(P); ep = (LOOK['ears'] or {}).get('photo')
            if ep:  # 横顔の絵の耳 [左, 上, 右, 下] (cm) を, 3D の耳の大きさに合わせて写す
                j = ie > .5; a0, a1, b0, b1 = *np.percentile(y2[j], [1, 99]), *np.percentile(z2[j], [1, 99]); y2 = y2 + ie * (ep[0] + (y2 - a0) * (ep[2] - ep[0]) / (a1 - a0) - y2); z2 = z2 + ie * (ep[3] + (z2 - b0) * (ep[1] - ep[3]) / (b1 - b0) - z2); print('耳の範囲 (前後, 高さ)', np.round([a0, b1, a1, b0], 2))
            u_, v_ = (y2 * float(d['k']) + float(d['col0'])) / w_, 1 - (float(d['row0']) - z2 * float(d['k'])) / h_
            ps = sk.data.uv_layers.new(name='photo_side'); ps.uv.foreach_set('vector', np.stack([u_, v_], 1)[vi].astype(F).ravel()); nx = np.abs(no.reshape(-1, 3)[:, 0]); vattr(sk, 'side_w', np.maximum(sstep(.10, .40, nx), sstep(.0, .12, nx) * lw) * noh * (1 - ie * (not ep)) * (r_[:, 1] < 7) * sstep(-15, -13, z_))
            c1 = np.load(os.path.join(PROJ, 'cache', 'photo.npz'))['c']; j_ = np.where((fc > .4) & (fc < .7) & (nx > .5) & (np.abs(z_ + 3) < 3) & (y_ < -2) & (wf > .2))[0]
            s1 = c1[np.clip((.5 - (sz[j_] - FRAME['cz']) / FRAME['h_cm']) * c1.shape[0], 0, c1.shape[0] - 1).astype(int), np.clip(((sx[j_] - FRAME['cx']) / FRAME['w_cm'] + .5) * c1.shape[1], 0, c1.shape[1] - 1).astype(int)]; s2 = d['c'][np.clip((1 - v_[j_]) * h_, 0, h_ - 1).astype(int), np.clip(u_[j_] * w_, 0, w_ - 1).astype(int)]
            SIDE_GAIN = (np.median(s1, 0) / np.median(s2, 0)).astype(F); EAR = np.median(d['c'][int(float(d['row0']) + 1.0 * float(d['k'])):int(float(d['row0']) + 3.5 * float(d['k'])), int(float(d['col0']) - 3.0 * float(d['k'])):int(float(d['col0']) - 1.0 * float(d['k']))].reshape(-1, 3), 0) * SIDE_GAIN * [1.08, .97, .95]; vattr(sk, 'ear', ie * (1 - wf) * (.9 if not ep else 1 - .85 * sstep(.05, .35, nx) * (r_[:, 0] * no[:, 0] > 0))); vattr(sk, 'ear_in', hs.is_ear(P) * (sstep(.25, .85, hd[2]) * .75 if len(hd) > 2 else 0 * z_)); r0, c0, k0 = float(d['row0']), float(d['col0']), float(d['k']); NAPE = np.median(d['c'][int(r0 + 8 * k0):int(r0 + 12 * k0), int(c0 + 1 * k0):int(c0 + 5 * k0)].reshape(-1, 3), 0) * SIDE_GAIN; vattr(sk, 'behind', sstep(-1, 2, y_) * (z_ > -26) * (1 - sstep(-.22, .12, bare) * (z_ > -7)))  # 首の後ろは, どの絵にも写らない。横の首の色でそろえる
            print('横の色の倍率', SIDE_GAIN.round(2), len(j_))
    sk.data.materials.clear(); sk.data.materials.append(skin_mat(a.cache))
    cp, cq = PARTS['cloth'](a.cache)
    if LOOK['cloth']['kind'] == 'none': cq = cq[:1]  # 服なし: 面を 1 枚だけ残して動きの処理を共通にする
    cw = hs.place(cp, False); w_ = cloth_w(cw, cq) if cloth_photo() is not None else np.ones(len(cw)); cl = add_mesh('Cloth', cw, cq, cloth_mat(cloth_plain(cw, w_) if cloth_photo() is not None else None)); vattr(cl, 'cloth_out', 1 - w_); vattr(cl, 'rest', cp, 'FLOAT_VECTOR'); photo_uv(cl, hs.place(cp, False))
    e1, e2 = hs.cloth_edges(*cp.T); e = np.minimum(e1, e2)
    nf, nw = LOOK['cloth']['neck'], LOOK['cloth']['neck_w']; am = -15.9 - nf; xs = np.linspace(0, 9, 400); np_ = LOOK['cloth']['neck_p']; bot = nf + am * (xs / nw) ** np_; al = np.r_[0, np.cumsum(np.hypot(np.diff(xs), np.diff(bot)))]
    sl = am * np_ / nw * (np.clip(np.abs(cp[:, 0]) / nw, 0, 1.25)) ** (np_ - 1)
    along = np.where(e1 < e2, np.interp(np.abs(cp[:, 0]) - e1 * sl / np.sqrt(1 + sl ** 2), xs, al), cp[:, 2])
    vattr(cl, 'edge', e); vattr(cl, 'trim', (e < 1.24)); vattr(cl, 'rib', np.where(e < 1.24, along, np.abs(cp[:, 0])))
    ey = eyes(a.cache, piv)
    bk, hk = LOOK['brows'], LOOK['hair']
    face_mat = hair_mat('BrowLash', melanin=float(np.clip(bk['melanin'] / max(np.mean(LOOK['tint']['brow']), .05) ** .5, .02, 1)), red=bk['red'], rough=.40, rand=.25)
    if bk['color']: face_mat = hair_mat('BrowLash', color=bk['color'], rough=.40, ior=1.45, gray=bk['gray'])
    H, S, B, L, lup, lsd, Z, D = PARTS['hair'](a.cache); H0 = H; B, L, Z, D = (still(hs.place(v)) for v in (B, L, Z, D)); H, S = hs.place(H, False), hs.place(S, False); br = add_curves('Brows', B, .0025 * bk['thick'], face_mat, tip=.12)
    la = add_curves('Lashes', L, np.where(lup, .0085, .0036) * LOOK['lashes']['thick'], hair_mat('Lash', color=(.0065, .0050, .0048), rough=.38, ior=1.45), tip=.10)
    fz = add_curves('PeachFuzz', Z, .0007, hair_mat('Fuzz', color=(.62, .45, .32), rough=.35), tip=.3)
    st = hh = bd = None
    if LOOK['beard']['n']: bd = add_curves('Beard', D, .0034 * LOOK['beard']['thick'], hair_mat('Beard', color=LOOK['beard']['color'], rough=.35, ior=1.45, gray=LOOK['beard']['gray']), tip=.25 + .4 * bool(LOOK['beard']['neck']))
    if not a.nohair and len(H):
        hh = add_curves('Hair', H, np.random.default_rng(1).uniform(.0052, .0080, len(H)) * hk['thick'], hair_mat('Hair', color=tint('hair', hk['light'] or hk['color']), dark=tint('hair', hk['color']) if hk['light'] else None, lum=bool(scalp.M_), rough=hk['rough'], radial=.32, ior=hk['ior']), tip=.35, root=.8, parent=piv)
        if scalp.M_ and hk['light']: at = hh.data.attributes.new('lum', 'FLOAT', 'POINT'); at.data.foreach_set('value', (scalp.lum_at(H0.reshape(-1, 3)) + np.interp(H0.reshape(-1, 3)[:, 2], [-16, -8, 2, 8], hk.get('lum_z') or [0, 0, 0, 0])).astype(F))
    if not a.nohair and LOOK['streak']:
        st = add_curves('Streak', S, .0048, hair_mat('StreakHair', color=LOOK['streak']['color'], dark=LOOK['streak']['dark'], rough=.30, ior=1.36, radial=.30), tip=.3, parent=piv)
    if not a.nohair and LOOK['clip']: star(piv)
    gz = LOOK['gaze']; head.rotation_euler = [math.radians(v) for v in (po['pitch'], po['roll'], po['yaw'])]
    for e in ey: e.rotation_euler = (math.radians(gz['pitch']), 0, math.radians(gz['yaw']))
    print('build', round(time.time() - t0, 1), 's  verts', len(P))
    return dict(sc=sc, skin=sk, P=P, Q=Q, head=head, piv=piv, eyes=ey, brows=br, B=B, lashes=la, L=L, lup=lup, lsd=lsd, hair=hh, streak=st, H=H, S=S, fuzz=fz, Z=Z, beard=bd, D=D, cloth=cl, CP=hs.place(cp, False))


# ---------- 別の角度から見る ----------
def bust(g):
    """頭のてっぺんから胸の上までが入る画角にする。首のすぐ下で切ると, 体ごと横から見ているのか, 首を回したのかが絵から分からない。"""
    low = []
    for o in (g['skin'], g['cloth']):
        q = np.empty(len(o.data.vertices) * 3, F); o.data.vertices.foreach_get('co', q); q = q.reshape(-1, 3); t = ((np.arctan2(q[:, 0], q[:, 1] - 1) / math.tau + .5) * 24).astype(int) % 24; low.append(max((q[t == i, 2].min() for i in range(24) if (t == i).any()), default=-30))
    D = hs.LENS_Y - hs.CAM_Y; bot = hs.CAM_Z + (max(low) + 1.0 - hs.CAM_Z) * D / (D + 20); top = 15.5; h = top - bot; c = g['sc'].camera.data  # 奥の肩の下の端が, 絵に入らない高さ
    c.lens = 36 * D / h; c.shift_x = 0; c.shift_y = ((top + bot) / 2 - hs.CAM_Z) / h; print('肩まで入れた範囲 (cm)', round(bot, 1), top, np.round(low, 1))


def orbiter(g):
    """カメラを人のまわりに回す処理を返す。頭も体も動かさない。カメラに付いたフラッシュと, 後ろの壁も一緒に回す。"""
    from mathutils import Matrix
    bpy.context.view_layer.update(); t = Matrix.Translation((0, 1.0, 0)); O = [(o, o.matrix_world.copy()) for o in [g['sc'].camera] + [bpy.data.objects[n] for n in ('Flash', 'Bounce', 'Wall')]]  # (0, 1) は首の中心
    def go(deg):
        R = t @ Matrix.Rotation(math.radians(-deg), 4, 'Z') @ t.inverted()
        for o, m in O: o.matrix_world = R @ m
    return go


if __name__ == '__main__':
    a = args(); hs.FLAT = bool(a.views); orbit, a.turn = (0, a.turn) if a.anim else (a.turn, 0); g = build(a)
    if a.bust or a.orbit: bust(g)
    go = orbiter(g); go(orbit)
    if a.anim:
        import anim; t = time.time(); r = anim.rig(g, sys.modules['__main__']); anim.animate(g, r); print('rig', round(time.time() - t, 1), 's')
    if a.views:
        # 名前: (向き, 左端cm, 上端cm, 幅cm, 高さcm)
        V = dict(front=(0, -13, 14.5, 26, 32), side=(90, -13, 14.5, 26, 32), face=(0, -7, 5, 14, 17), faceside=(90, -12, 5, 14, 17))  # side は鼻が左を向く
        cam = g['sc'].camera; cam.data.type = 'ORTHO'; cam.data.shift_x = cam.data.shift_y = 0; r = g['sc'].render; r.resolution_percentage = 100
        bpy.data.lights['Flash'].size, bpy.data.lights['Flash'].size_y = 60, 60; bpy.data.lights['Flash'].energy *= 1.1; bpy.data.worlds['Fill'].node_tree.nodes['Background'].inputs[1].default_value = .6
        for v in a.views.split(','):
            yaw, l, t, w, h = V[v]; k = 780 / w; r.resolution_x, r.resolution_y = 780, int(round(h * k)); cam.data.ortho_scale = max(w, h)
            m, z = l + w / 2, t - h / 2
            cam.location, cam.rotation_euler = ((m, -84, z), (math.pi / 2, 0, 0)) if yaw == 0 else ((84, m, z), (math.pi / 2, 0, math.pi / 2))
            fo = bpy.data.objects['Flash']; fo.location = (-15, -90, 30) if yaw == 0 else (90, -30, 30); fo.rotation_euler = (Vector((0, -3, -2)) - fo.location).to_track_quat('-Z', 'Y').to_euler()
            bpy.data.objects['Wall'].hide_render = yaw != 0
            render(g['sc'], a.out % v)
    elif a.profile:
        cam = g['sc'].camera; cam.data.type = 'ORTHO'; cam.data.shift_x = cam.data.shift_y = 0; r = g['sc'].render; r.resolution_x, r.resolution_y, r.resolution_percentage = 960, 800, 100; top_, len_ = (14, 27) if a.tall else (7, 20); cam.data.ortho_scale = len_; r.resolution_y = int(40 * len_)  # 縦 (sensor_fit が VERTICAL) の長さ
        ya = math.radians((WARP.get('side') or {}).get('yaw', 0)); cam.location, cam.rotation_euler = (84 * math.cos(ya), -1 / math.cos(ya) - 84 * math.sin(ya), top_ - len_ / 2), (math.pi / 2, 0, math.pi / 2 - ya); bpy.data.objects['Wall'].hide_render = True
        fo = bpy.data.objects['Flash']; fo.location = (80, -35, 24); fo.rotation_euler = (Vector((0, -3, -2)) - fo.location).to_track_quat('-Z', 'Y').to_euler(); render(g['sc'], a.out)
    elif a.orbit:
        for i, d in enumerate(map(float, a.orbit.split(','))): go(d); render(g['sc'], a.out % (i + a.first), a.crop)
    elif a.frames:
        for f in map(int, a.frames.split(',')): g['sc'].frame_set(f); render(g['sc'], a.out % f, a.crop)
    elif a.out: render(g['sc'], a.out, a.crop)
    if a.save:
        r = g['sc'].render; r.use_overwrite = False; r.image_settings.file_format = 'PNG'; g['sc'].frame_set(1)
        count_triangles()
    if a.save: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.save), compress=True)
