"""髪の生える所を, お手本と三面図の横顔の絵から決める。python scalp.py で測る → cache/scalp.npz。
値は「肌までの距離 (cm)」で, + が髪の生える所。正面を向いた所はお手本, 横を向いた所は横顔の絵で見る。cv2 は測るときだけ使う。"""
import os, json, numpy as np
import head_shape as hs
from look import LOOK, FRAME, PROJ
OUT = PROJ + '/cache/scalp.npz'; D = dict(np.load(OUT)) if os.path.exists(OUT) and LOOK['hair'].get('scalp') else None
MP = PROJ + '/cache/hairmap.npz'; M_ = dict(np.load(MP)) if os.path.exists(MP) and LOOK['hair'].get('map') else None
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def views(P):
    """点 → (正面の絵での x, z), (横顔の絵での y, z)。単位 cm。"""
    p = hs.place(np.asarray(P, hs.F)); q = hs.turned(p, hs.neck_w(P), LOOK['pose']); k = (hs.LENS_Y - hs.CAM_Y) / (q[:, 1] - hs.CAM_Y)
    ya = np.radians((hs.WARP or {}).get('side', {}).get('yaw', 0)); return np.stack([q[:, 0] * k, hs.CAM_Z + (q[:, 2] - hs.CAM_Z) * k], 1), np.stack([p[:, 1] * np.cos(ya) + np.abs(p[:, 0]) * np.sin(ya), p[:, 2]], 1)


def look_up(M, x0, z0, k, u, v):
    return M[np.clip(((z0 - v) * k).astype(int), 0, M.shape[0] - 1), np.clip(((u - x0) * k).astype(int), 0, M.shape[1] - 1)]


def dist(P):
    """髪の生える所の内側なら +, 肌なら -。"""
    a, b = views(P); P = np.asarray(P); az = np.degrees(np.arctan2(np.abs(P[:, 0]), -(P[:, 1] - .6))); f = look_up(D['f'], *D['fk'], a[:, 0], a[:, 1]); s = look_up(D['s'], *D['sk'], b[:, 0], b[:, 1])
    w = ss(66, 82, az); s = np.where((az > 150), P[:, 2] + 6.0, s); return f * (1 - w) + s * w


def silhouette(P):
    """お手本の頭の輪郭より外なら + (cm)。"""
    a, _ = views(P); return look_up(D['o'], *D['fk'], a[:, 0], a[:, 1])


def flow_at(a):
    """お手本の髪の, その位置での毛の向き (x, z) と, はっきりしている度合い。a = 正面の絵での位置。"""
    i = lambda m: look_up(m, *M_['k'], a[:, 0], a[:, 1]); return np.stack([i(M_['tx']), i(M_['tz'])], 1), i(M_['c'])


def lum_at(P):
    """毛の濃淡 0〜1 (.5 = ふつう)。正面から見える所はお手本, 横は横顔の絵から取る。"""
    a, b = views(P); f = look_up(M_['l'], *M_['k'], a[:, 0], a[:, 1]); P = np.asarray(P); w = ss(0.5, 3.5, P[:, 1])
    s = look_up(M_['ls'], *M_['ks'], b[:, 0], b[:, 1]) if 'ls' in M_ else .5; return .5 + (f * (1 - w) + (s + LOOK['hair']['side_even'] * (.10 - .55 * (s - .5))) * w - .5) * LOOK['hair']['contrast']


def hairmap():
    """お手本の髪から, 毛の向きと濃淡を読む → cache/hairmap.npz"""
    import cv2, hashlib
    from photo import big_dark, not_cloth, W, H, K
    def one(I, m, k):
        L = cv2.cvtColor(I, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255; L = np.log(np.maximum(L ** 2.2, 1e-3)); md = np.median(L[m]); L[~m] = md; b = cv2.GaussianBlur(L, (0, 0), .03 * k); gx, gy = cv2.Sobel(b, cv2.CV_32F, 1, 0), cv2.Sobel(b, cv2.CV_32F, 0, 1); g = lambda x: cv2.GaussianBlur(x * m, (0, 0), .16 * k)
        xx, yy, xy = g(gx * gx), g(gy * gy), g(gx * gy); th = .5 * np.arctan2(2 * xy, xx - yy) + np.pi / 2; c = np.sqrt((xx - yy) ** 2 + 4 * xy ** 2) / (xx + yy + 1e-9); w = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .1 * k)
        mi = cv2.erode(m.astype(np.uint8), np.ones((3, 3)), iterations=int(.14 * k)).astype(np.float32); near = lambda s: (cv2.GaussianBlur((L - md) * mi, (0, 0), s * k), cv2.GaussianBlur(mi, (0, 0), s * k)); (p1, w1), (p2, w2) = near(.035), near(.35); v1 = np.clip(w1 * 2 - .6, 0, 1); l = p1 / np.maximum(w1, .05) * v1 + np.minimum(p2 / np.maximum(w2, .02), 0) * (1 - v1); return np.cos(th), -np.sin(th), c * (w > .5), np.clip(.5 + l * .28, 0, 1)
    I = cv2.resize(cv2.imread(PROJ + '/ref/canvas.png'), (W, H)); fg = cv2.resize(cv2.imread(PROJ + '/ref/mask_canvas.png', 0), (W, H)) > 128; m = cv2.erode((big_dark(I, 95, 6) & fg & not_cloth(I)).astype(np.uint8), np.ones((5, 5))) > 0
    tx, tz, c, l = one(I, m, K); o = dict(tx=tx, tz=tz, c=c, l=l, k=[FRAME['cx'] - W / 2 / K, FRAME['cz'] + H / 2 / K, K]); p = PROJ + '/ref/turn_side.png'
    if D or LOOK['hair'].get('scalp'):
        d = np.load(OUT); A = cv2.imread(p); o.update(ls=one(A, d['s'] > .05, d['sk'][2])[3], ks=d['sk'])
    np.savez(MP, **{a: np.asarray(b, np.float32) for a, b in o.items()}); v = np.zeros_like(I); v[..., 0] = (np.arctan2(tz, tx) % np.pi / np.pi * 180).astype(np.uint8); v[..., 1] = (c * 255).astype(np.uint8); v[..., 2] = (l * 255).astype(np.uint8); cv2.imwrite(PROJ + '/out/hairmap.png', np.hstack([I, cv2.cvtColor(v, cv2.COLOR_HSV2BGR)])[::3, ::3])
    q = PROJ + '/look.json'; J = json.load(open(q)); h_ = J.setdefault('hair', {})
    if LOOK['hair']['flow'] == 'part' and not LOOK['hair']['fringe'] and 'inner' not in h_:  # 前髪の無い長い髪: 顔と首の両わきで髪が始まる所 [高さ, 左, 右]
        M = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((int(.3 * K),) * 2)) > 0; x0 = int(W / 2 - FRAME['cx'] * K); T_ = []
        for z in np.arange(7, LOOK['hair']['tip_z'] - 1, -1.0):
            y = int(H / 2 - (z - FRAME['cz']) * K)
            if not 3 < y < H - 3: continue
            r = M[y - 3:y + 4].mean(0) > .5; a, b = np.where(r[:x0][::-1])[0], np.where(r[x0:])[0]; T_.append([z, a[0] / K if len(a) else np.nan, b[0] / K if len(b) else np.nan])
        T_ = np.array(T_)
        for c in (1, 2):
            g = np.isfinite(T_[:, c]) & (T_[:, c] < 9.5)
            if g.sum() > 5: v = np.interp(-T_[:, 0], -T_[g, 0], T_[g, c]); v = np.array([np.median(v[max(i - 1, 0):i + 2]) for i in range(len(v))]); T_[:, c] = v
        if np.isfinite(T_).all(): h_['inner'] = T_.round(2).tolist(); print('顔の両わきの髪の線 [高さ, 左, 右]', h_['inner'][::3])
    if 'light' not in h_ and m.sum() > 500:  # 束の暗い所と明るい所の色。look.json に light があれば触らない
        R = (cv2.GaussianBlur(I, (0, 0), 1.2)[m][:, ::-1] / 255.) ** 2.2; Y = R.mean(1); a_, b_ = np.percentile(Y, [20, 85]); lo, hi = np.median(R[Y < a_], 0), np.median(R[Y > b_], 0); hi = (hi * .6 + hi.mean() * .4) * (.4 + .6 * hi.mean())  # 絵の明るい所には, つやが入っている。毛の色は, それより暗く, 色が薄い
        h_.update(color=np.maximum(lo, .002).round(4).tolist(), light=np.maximum(hi, .006).round(4).tolist()); print('髪の色 暗い所', h_['color'], '明るい所', h_['light'])
    from photo import plain
    if 'side_even' not in h_ and not plain(): h_['side_even'] = 1.0
    h_['map'] = hashlib.md5(l.tobytes()).hexdigest()[:8]; json.dump(J, open(q, 'w'), indent=1)


def measure():
    import cv2, hashlib
    from photo import big_dark, side_hair, plain, W, H, K
    sd = lambda m, k: ((cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5) - cv2.distanceTransform((~m).astype(np.uint8), cv2.DIST_L2, 5)) / k).astype(np.float32)
    I = cv2.resize(cv2.imread(PROJ + '/ref/canvas.png'), (W, H)); fg = cv2.resize(cv2.imread(PROJ + '/ref/mask_canvas.png', 0), (W, H)) > 128; x0, z0 = FRAME['cx'] - W / 2 / K, FRAME['cz'] + H / 2 / K
    z = z0 - np.arange(H)[:, None] / K; hr = big_dark(I, 84 if plain() else 96, 6) & (z > -3.6); hr = cv2.morphologyEx(hr.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9))) > 0; hr = cv2.morphologyEx(hr.astype(np.uint8), cv2.MORPH_OPEN, np.ones((int(.35 * K),) * 2)) > 0
    f = sd(hr | (~fg & (z > -3)), K); o = -sd(fg, K)
    A = cv2.imread(PROJ + '/ref/turn_side.png'); d = json.load(open(PROJ + '/warp.json'))['side']; k = d['k']; bg = np.median(A[:60].reshape(-1, 3), 0); solid = np.abs(cv2.GaussianBlur(A, (0, 0), 2).astype(float) - bg).max(-1) > 22; L = side_hair(A, solid, k, .05)
    y0, zt = -d['col0'] / k, d['row0'] / k; zz = zt - np.arange(A.shape[0])[:, None] / k; yy = y0 + np.arange(A.shape[1])[None] / k
    s = (L < (84 if plain() else 100)) & solid & (zz > -7.5); s = cv2.morphologyEx(cv2.morphologyEx(s.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((int((.18 if plain() else .7) * k),) * 2)), cv2.MORPH_OPEN, np.ones((int(.25 * k),) * 2)); n, lab, st, _ = cv2.connectedComponentsWithStats(s); s = lab == 1 + st[1:, 4].argmax()
    c = (I * .5).astype(np.uint8); c[hr] = I[hr]; e = (A * .4).astype(np.uint8); e[s] = A[s]; h = 700; cv2.imwrite(PROJ + '/out/scalp.png', np.hstack([cv2.resize(i, (int(i.shape[1] * h / i.shape[0]), h)) for i in (c, e)]))
    for r in np.where((zz[:, 0] < 2.5) & (zz[:, 0] > -4.5))[0]:  # 耳で隠れた頭皮にも髪が生えているので, 耳の後ろの髪を前へ延ばす
        q = np.where(s[r])[0]; q = q[q > (2.0 - y0) * k]
        if len(q): s[r, max(int(q[0] - 2.6 * k), 0):q[0]] = True
    s = sd(s | (~solid & (zz > -3)), k); np.savez(OUT, f=f, fk=[x0, z0, K], o=o, s=s, sk=[y0, zt, k])
    q = PROJ + '/look.json'; J = json.load(open(q)); J.setdefault('hair', {})['scalp'] = hashlib.md5(f.tobytes() + s.tobytes()).hexdigest()[:8]; json.dump(J, open(q, 'w'), indent=1)


if __name__ == '__main__':
    import sys; (hairmap if 'map' in sys.argv else measure)()
