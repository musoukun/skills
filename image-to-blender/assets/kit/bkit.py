"""Blender の材質・メッシュ・毛・カメラを短く書くための部品。人物にも物にも使う。"""
import bpy, os, math, time
import numpy as np
from mathutils import Vector
from sdf import F, sstep


# ---------- 材質 ----------
class Mat:
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True
        s.t = s.m.node_tree; s.t.nodes.clear(); s.out = s.n('OutputMaterial')
    def n(s, kind, props=None, **inp):
        x = s.t.nodes.new('ShaderNode' + kind)
        for k, v in (props or {}).items(): setattr(x, k, v)
        for k, v in inp.items(): s.set(x, k.replace('_', ' '), v)
        return x
    def set(s, node, key, v):
        i = node.inputs[int(key)] if key.isdigit() else node.inputs[key]
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, i)
        elif isinstance(v, bpy.types.Node): s.t.links.new(v.outputs[0], i)
        else: i.default_value = v
    def math(s, op, a, b=0.0, c=None):
        x = s.t.nodes.new('ShaderNodeMath'); x.operation = op
        for i, v in enumerate((a, b, c)):
            if v is not None: s.set(x, str(i), v)
        return x.outputs[0]
    def attr(s, name):
        return s.n('Attribute', dict(attribute_name=name))
    def surface(s, node): s.t.links.new(node.outputs[0], s.out.inputs['Surface']); return s.m


def image(name, arr, color=True):
    arr = np.asarray(arr, F)
    if arr.ndim == 2: arr = np.repeat(arr[..., None], 3, 2)
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, float_buffer=True, alpha=False)
    im.colorspace_settings.name = 'Linear Rec.709' if color else 'Non-Color'
    im.pixels.foreach_set(np.concatenate([arr, np.ones((h, w, 1), F)], 2).ravel())
    im.update(); im.pack()
    return im


def hair_mat(name, melanin=None, color=None, rough=.28, radial=.34, coat=0.0, rand=.08, red=.4, ior=1.55, dark=None, gray=0, lum=False):
    m = Mat(name)
    b = m.n('BsdfHairPrincipled', dict(model='CHIANG', parametrization='MELANIN' if color is None else 'COLOR'))
    if color is None: m.set(b, 'Melanin', melanin); m.set(b, 'Melanin Redness', red)
    else: m.set(b, 'Color', (*color, 1))
    m.set(b, 'Roughness', rough); m.set(b, 'Radial Roughness', radial); m.set(b, 'Coat', coat); m.set(b, 'IOR', ior)
    if color is None: m.set(b, 'Random Color', rand)
    if dark:  # 1 本ごとに色を変える
        mix = m.n('Mix', dict(data_type='RGBA')); fac = m.n('HairInfo').outputs['Random']; m.t.links.new(m.math('ADD', m.attr('lum').outputs['Fac'], m.math('MULTIPLY', m.math('SUBTRACT', fac, .5), .35)) if lum else fac, mix.inputs['Factor'])
        if lum: m.set(b, 'IOR', m.math('ADD', 1.12, m.math('MULTIPLY', m.attr('lum').outputs['Fac'], (ior - 1.12) * 2)))  # 束の間の暗い毛は, 光も反射しない
        mix.inputs[6].default_value, mix.inputs[7].default_value = (*dark, 1), (*color, 1); m.t.links.new(mix.outputs[2], b.inputs['Color'])
    if gray:  # 白い毛を, この割合だけ混ぜる
        mix = m.n('Mix', dict(data_type='RGBA')); m.t.links.new(m.math('LESS_THAN', m.n('HairInfo').outputs['Random'], gray), mix.inputs['Factor']); mix.inputs[6].default_value, mix.inputs[7].default_value = (*color, 1), (.42, .38, .33, 1); m.t.links.new(mix.outputs[2], b.inputs['Color'])
    m.set(b, 'Random Roughness', .5)
    return m.surface(b)


def glass_mat(name, ior, rough=0.0):
    m = Mat(name); lp = m.n('LightPath')
    g = m.n('BsdfGlass', None, IOR=ior, Roughness=rough); tr = m.n('BsdfTransparent')
    fac = m.math('MAXIMUM', lp.outputs['Is Shadow Ray'], lp.outputs['Is Diffuse Ray'])
    mix = m.n('MixShader', None, Fac=fac)
    m.t.links.new(g.outputs[0], mix.inputs[1]); m.t.links.new(tr.outputs[0], mix.inputs[2])
    return m.surface(mix)


def plain_mat(name, col, rough=.5, sss=0.0, spec=.5):
    m = Mat(name); b = m.n('BsdfPrincipled', None, Roughness=rough); m.set(b, 'Base Color', (*col, 1)); m.set(b, 'Specular IOR Level', spec)
    if sss: m.set(b, 'Subsurface Weight', 1.0); m.set(b, 'Subsurface Radius', (1, .4, .25)); m.set(b, 'Subsurface Scale', sss)
    return m.surface(b)


# ---------- 物を置く ----------
def add_mesh(name, P, Q, mat, parent=None):
    me = bpy.data.meshes.new(name); Q = np.asarray(Q, np.int32); k = Q.shape[1]
    me.vertices.add(len(P)); me.vertices.foreach_set('co', np.asarray(P, F).ravel())
    me.loops.add(Q.size); me.loops.foreach_set('vertex_index', Q.ravel())
    me.polygons.add(len(Q)); me.polygons.foreach_set('loop_start', np.arange(0, Q.size, k, dtype=np.int32))
    me.update(calc_edges=True); me.validate(); me.shade_smooth()
    if mat: me.materials.append(mat)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.parent = parent
    return o


def vattr(o, name, v, kind='FLOAT'):
    a = o.data.attributes.new(name, kind, 'POINT'); a.data.foreach_set('vector' if kind == 'FLOAT_VECTOR' else 'value', np.asarray(v, F).ravel())


def add_curves(name, P, rad, mat, tip=.15, root=1.0, parent=None):
    n, m, _ = P.shape
    c = bpy.data.hair_curves.new(name); c.add_curves([m] * n)
    c.position_data.foreach_set('vector', np.asarray(P, F).ravel())
    t = np.linspace(0, 1, m)[None]
    r = np.broadcast_to(np.asarray(rad, F).reshape(-1, 1), (n, 1)) * (root + (1 - root) * sstep(0, .2, t)) * (1 - (1 - tip) * sstep(.45, 1, t))
    a = c.attributes.get('radius') or c.attributes.new('radius', 'FLOAT', 'POINT'); a.data.foreach_set('value', r.astype(F).ravel())
    c.materials.append(mat)
    o = bpy.data.objects.new(name, c); bpy.context.scene.collection.objects.link(o); o.parent = parent
    return o


def lathe(rs, ys, n=96):
    """-y を向いた回転体。"""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    V = np.stack([np.outer(rs, np.cos(a)), np.repeat(np.asarray(ys)[:, None], n, 1), np.outer(rs, np.sin(a))], -1).reshape(-1, 3)
    i = np.arange(len(rs) - 1)[:, None] * n; j = np.arange(n)[None]; k = (j + 1) % n
    return V, np.stack([i + j, i + n + j, i + n + k, i + k], -1).reshape(-1, 4)  # 面は外向き。逆だと角膜の端で全反射する


def setup_cycles(sc, out, res, spp, look='AgX - Medium High Contrast', exposure=.30, view='AgX'):
    """Cycles と出力の設定をして, カメラを 1 台置く。"""
    r = sc.render; r.resolution_x, r.resolution_y = out; r.resolution_percentage = max(1, round(res * 100)); r.fps = 24
    r.engine = 'CYCLES'; p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    c = sc.cycles; c.device = 'GPU'; c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .02
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; c.denoising_prefilter = 'ACCURATE'; c.denoising_use_gpu = True
    c.max_bounces = 10; c.diffuse_bounces = 3; c.glossy_bounces = 4; c.transmission_bounces = 8; c.transparent_max_bounces = 12; c.sample_clamp_indirect = 4; c.caustics_reflective = False; c.caustics_refractive = False
    sc.view_settings.view_transform = view; sc.view_settings.look = look; sc.view_settings.exposure = exposure; r.use_persistent_data = True
    cam = bpy.data.cameras.new('Cam'); cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 36; cam.clip_end = 2000
    o = bpy.data.objects.new('Cam', cam); sc.collection.objects.link(o); sc.camera = o; return o


def render(sc, out, crop=None):
    if crop:
        x0, y0, x1, y1 = map(float, crop.split(',')); r = sc.render
        r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1 - y1, 1 - y0
    t = time.time(); sc.render.filepath = os.path.abspath(out); bpy.ops.render.render(write_still=True); print('render', round(time.time() - t, 1), 's', out)


def count_triangles():
    dg = bpy.context.evaluated_depsgraph_get(); tri = 0
    for o in bpy.context.scene.objects:
        if o.type in ('MESH', 'CURVE'):
            e = o.evaluated_get(dg); m = e.to_mesh(); m.calc_loop_triangles(); tri += len(m.loop_triangles); e.to_mesh_clear()
    print('triangles', tri, 'strands', {o.name: len(o.data.curves) for o in bpy.context.scene.objects if o.type == 'CURVES'})
