"""今の絵とお手本の差から, 値を自動で直す。shoot.sh で撮ったあとに使い, もう一度撮って確かめる。
fit.py <作業フォルダ> outline  長い髪の外形 → look.json の hair.EL / ER / EZ
fit.py <作業フォルダ> color [skin,lips,iris,sclera,hair,brow,wall,cloth]  色 → look.json の tint"""
import sys, os, json, cv2, numpy as np
from common import Frame, W, project
proj, what = os.path.abspath(sys.argv[1]), sys.argv[2]; sys.path.insert(0, proj + '/code')
import head_shape as hs
from look import LOOK
fr = Frame(proj); pose = LOOK['pose']; out = proj + '/out'; lp = proj + '/look.json'; look = json.load(open(lp)) if os.path.exists(lp) else {}
head = lambda: np.load(proj + '/cache/c_head.npz')['a0']


def front():
    """正面から見える肌の点: 式の座標と, 画面の cm。"""
    P = head(); P = P[(P[:, 1] < 1.5) & (P[:, 2] > -12.5) & (P[:, 2] < 8)]; q, y = project(hs.place(P), pose); return P, q, y


def pick(P, q, y, t):
    d = np.hypot(*(q - t).T); near = d < max(.12, d.min() + .02); return P[near][y[near].argmin()]


def outline():
    Ma, Mb = (cv2.imread(f'{out}/mask_{n}', 0) > 127 for n in ('canvas.png', 'now780.png')); h = LOOK['hair']; EZ, EL, ER = (np.array(h[k], float) for k in ('EZ', 'EL', 'ER')); top = lambda M: fr.cm(0, np.where(M[:, W // 4:3 * W // 4].sum(1) > 8)[0][0])[1]
    dz = 0 if Ma[1].sum() > 8 else np.clip(top(Ma) - top(Mb), -3, 3); lo = max(h['tip_z'] + .5, -10.5) if h['flow'] == 'part' else 1.5
    for i, z in enumerate(EZ):
        Y = int(fr.px(0, z)[1])
        if z < lo or z > EZ[-1] - .4 or not 3 < Y < fr.H - 3: continue
        a, b = np.where(Ma[Y])[0], np.where(Mb[Y])[0]
        lim = 2 if z < EZ[-1] - 2.5 else .5  # 頭のてっぺんは線がほぼ水平で, 横のずれが大きく出る
        if len(a) and len(b):
            if a[0] > 2: EL[i] += np.clip((b[0] - a[0]) / fr.K, -lim, lim) * .8
            if a[-1] < W - 3: ER[i] += np.clip((a[-1] - b[-1]) / fr.K, -lim, lim) * .8
    k = np.clip((EZ - 4) / (EZ[-1] - 4), 0, 1); EZ = EZ + k * dz * .8; look.setdefault('hair', {}).update(EZ=EZ.round(2).tolist(), EL=EL.clip(.3).round(2).tolist(), ER=ER.clip(.3).round(2).tolist()); save(); print(f'頭の上 {dz * 8:+.1f}mm')


def color():
    A, B = ((cv2.imread(p)[..., ::-1] / 255.) ** 2.2 for p in (proj + '/ref/canvas.png', out + '/now780.png')); P, q, y = front(); want = sys.argv[3].split(',') if len(sys.argv) > 3 else ['skin', 'lips', 'iris', 'hair', 'brow', 'wall']
    F = dict(skin=[(1.5, 3.6, .5), (-1.5, 3.6, .5), (3.8, -3.2, .5), (-3.8, -3.2, .5), (0, -8.9, .4), (0, -2.0, .25)], lips=[(.8, -6.05, .12), (-.8, -6.05, .12), (.6, -7.1, .16), (-.6, -7.1, .16)], iris=[(3.42, -.08, .08), (-3.42, -.08, .08), (2.68, -.08, .08), (-2.68, -.08, .08)], sclera=[(4.0, 0, .07), (-4.0, 0, .07)], brow=[(2.8, 1.75, .14), (-2.8, 1.75, .14)])
    M = cv2.imread(out + '/mask_canvas.png', 0) > 127; M &= cv2.imread(out + '/mask_now780.png', 0) > 127; T = look.setdefault('tint', {}); d = proj + '/look.json'
    tz = LOOK['hair']['EZ'][-1]
    for n in want:
        r = []
        if n in F:
            for x, z, rad in F[n]:
                i = np.argmin(np.hypot(P[:, 0] - x, P[:, 2] - z) + .3 * (P[:, 1] > -3)); X, Y = fr.px(*q[i]); X, Y, k = int(X), int(Y), max(int(rad * fr.K), 1)
                if not (k < X < W - k and k < Y < fr.H - k): continue
                s = (slice(Y - k, Y + k + 1), slice(X - k, X + k + 1)); r.append([np.percentile(I[s].reshape(-1, 3), 80 if n == 'sclera' else 50, axis=0) for I in (A, B)])
        else:
            if n == 'wall': m = ~cv2.dilate((cv2.imread(out + '/mask_canvas.png', 0) > 20).astype(np.uint8) | (cv2.imread(out + '/mask_now780.png', 0) > 20).astype(np.uint8), np.ones((41, 41))).astype(bool); m[fr.H // 2:] = False
            elif n == 'hair': m = M.copy(); m[fr.box(-20, 20, 60, tz - .8)] = False; m[fr.box(-20, 20, tz - 3.6, -99)] = False; m = cv2.erode(m.astype(np.uint8), np.ones((9, 9))) > 0
            else: m = np.zeros_like(M); [m.__setitem__(fr.box(x - .8, x + .8, -18.5, -20.5), True) for x in (-8.6, 8.6)]; m &= M
            if m.sum() > 50: r.append([I[m].mean(0) if n == 'hair' else np.median(I[m], 0) for I in (A, B)])
        if not r: print(n, '測れる所が無いので飛ばした'); continue
        r = np.array(r); g = np.median((r[:, 0] + .004) / (r[:, 1] + .004), 0); old = np.array(LOOK['tint'][n], float); T[n] = np.clip(old * g ** .85, .02, 12 if n in ('hair', 'iris') else 3).round(3).tolist()
        print(f'{n}\tお手本/今 = {g.round(2)}\t倍率 {old.round(2)} → {T[n]}')
    save()


def save(): json.dump(look, open(lp, 'w'), indent=1, ensure_ascii=False)


dict(outline=outline, color=color)[what]()
