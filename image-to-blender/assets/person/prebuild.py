"""重い計算を部品ごとに別のプロセスで済ませ、キャッシュに置く。"""
import sys, os, hashlib
import numpy as np
import json
import head_shape as hs, hair, paint
from look import LOOK, PROJ
here = os.path.dirname(os.path.abspath(__file__))


def cached(cache, name, src, keys, fn):
    """式のファイルか, 使う項目 (keys) が変わったときだけ計算し直す。"""
    k = hashlib.md5(b''.join(open(os.path.join(here, s), 'rb').read() for s in ['sdf.py'] + src) + json.dumps([LOOK[x] for x in keys], sort_keys=True).encode()).hexdigest()[:10]
    p = os.path.join(cache, f'c_{name}.npz')
    if os.path.exists(p):
        d = np.load(p)
        if str(d['k']) == k: return [d[f'a{i}'] for i in range(len(d.files) - 1)]
    v = fn(); np.savez(p, k=k, **{f'a{i}': x for i, x in enumerate(v)}); return v


PARTS = dict(
    head=lambda c: cached(c, 'head', ['head_shape.py'], ['base', 'ears', 'asym', 'lips', 'body', 'cloth'], hs.build),
    cloth=lambda c: cached(c, 'cloth', ['head_shape.py'], ['base', 'cloth', 'body'], hs.build_cloth),
    hair=lambda c: cached(c, 'hair', ['head_shape.py', 'hair.py'], ['base', 'hair', 'streak', 'brows', 'lashes', 'beard', 'ears', 'lips', 'body', 'cloth'], hair.all_hair),
    paint=lambda c: (lambda v: [paint.toned(v[0])] + v[1:])(list(cached(c, 'paint', ['head_shape.py', 'paint.py'], ['base', 'skin', 'tint', 'lips', 'beard', 'brows'], lambda: tuple(x.astype(np.float32) for x in paint.skin()) + (paint.eye(),)))))

if __name__ == '__main__': os.makedirs(os.path.join(PROJ, 'cache'), exist_ok=True); PARTS[sys.argv[1]](os.path.join(PROJ, 'cache'))
