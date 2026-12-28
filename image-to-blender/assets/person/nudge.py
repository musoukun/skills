"""重ねて見つけたずれを, その場所だけ直す。ほかの部位 (目・鼻・口…) は今の位置に留める。
python nudge.py jaw [--dry]                     あごの線を, お手本の肌の境目に合わせる
python nudge.py "x,z>x,z" "x,z>x,z" …           今の絵の上の点を, お手本の上の点へ動かす (画面の cm)"""
import sys, os, json, cv2, numpy as np
import head_shape as hs
from look import FRAME, PROJ, WARP
P0 = np.load(PROJ + '/cache/c_head.npz')['a0']; P0 = P0[(P0[:, 2] > -17) & (P0[:, 1] < 6)]; Q = hs.place(P0); k = (hs.LENS_Y - hs.CAM_Y) / (Q[:, 1] - hs.CAM_Y); sx, sz = Q[:, 0] * k, hs.CAM_Z + (Q[:, 2] - hs.CAM_Z) * k
I = cv2.imread(PROJ + '/ref/canvas.png'); H, W = I.shape[:2]; K = W / FRAME['w_cm']; px = lambda p: ((p[..., 0] - FRAME['cx']) * K + W / 2, H / 2 - (p[..., 1] - FRAME['cz']) * K)
st = .1; nx, nz = 180, 260; ix, iz = np.round(sx / st).astype(int) + 90, np.round((sz + 16) / st).astype(int); m = (ix >= 0) & (ix < nx) & (iz >= 0) & (iz < nz); top = np.full((nx, nz), 30., np.float32); np.minimum.at(top, (ix[m], iz[m]), Q[m, 1]); top = cv2.erode(top, np.ones((3, 3)))


def under(v, r=.15):
    """画面の点に見えている肌の, 動かす前の場所。"""
    d = np.hypot(sx - v[0], sz - v[1]); q = np.where(d < max(r, d.min() + .02))[0]; q = q[Q[q, 1] < Q[q, 1].min() + 1.0]; return P0[q].mean(0)


def jaw(n=25):
    L = cv2.GaussianBlur(cv2.cvtColor(I, cv2.COLOR_BGR2LAB).astype(np.float32), (0, 0), .05 * K); a, b = [], []
    for t in np.radians(np.linspace(-168, -12, n)):
        e = np.array([np.cos(t), np.sin(t)]); r = np.arange(3.0, 9.0, .05); u = np.array([0, -6.0]) + r[:, None] * e; y = top[np.clip(np.round(u[:, 0] / st).astype(int) + 90, 0, nx - 1), np.clip(np.round((u[:, 1] + 16) / st).astype(int), 0, nz - 1)]; j = np.where(y[4:] - y[:-4] > 1.2)[0]
        if not len(j): continue
        r0 = r[j[0] + 1]; rr = np.arange(r0 - .7, r0 + .75, .02); v = np.array([0, -6.0]) + rr[:, None] * e; X, Y = px(v); c = cv2.remap(L, X.astype(np.float32)[None], Y.astype(np.float32)[None], 1)[0]
        g = np.linalg.norm((c[8:] - c[:-8]) * [1, .6, .6], axis=1) * np.exp(-.5 * ((rr[4:-4] - r0) / .45) ** 2); i = g.argmax(); a.append(np.array([0, -6.0]) + r0 * e); b.append(np.r_[v[4 + i], g[i]])
    b = np.array(b); a = np.array(a); d = np.hypot(*(b[:, :2] - [0, -6]).T) - np.hypot(*(a - [0, -6]).T); med = np.array([np.median(d[max(0, i - 2):i + 3]) for i in range(len(d))]); ok = (np.abs(d - med) < .15) & (b[:, 2] > 6); print('あごの線の差 mm (+ は お手本のほうが外)', np.round(d * 10, 1).tolist(), '使う点', int(ok.sum()))
    th = np.arctan2(b[:, 1] + 6, b[:, 0]); rb = np.hypot(b[:, 0], b[:, 1] + 6); w = ok.astype(float) + 1e-3  # お手本の線を, なめらかな曲線にならしてから使う
    for _ in range(4): cf = np.polyfit(th + np.pi / 2, rb, 6, w=w); e = rb - np.polyval(cf, th + np.pi / 2); w = ok / (1 + (e / .05) ** 2) + 1e-3
    r2 = np.polyval(cf, th + np.pi / 2); print('ならした線との差 mm', ((r2 - np.hypot(a[:, 0], a[:, 1] + 6)) * 10).round(1).tolist()); return a, np.stack([r2 * np.cos(th), r2 * np.sin(th) - 6], 1)


args = [v for v in sys.argv[1:] if not v.startswith('--')]
a, b = jaw() if args == ['jaw'] else (np.array([[float(q) for q in p.split('>')[i].split(',')] for p in args]) for i in (0, 1))
if '--dry' in sys.argv or args == ['jaw']:
    V = I.copy()
    for c, p in (((0, 0, 255), a), ((0, 255, 0), b)):
        for x, y in zip(*px(p)): cv2.circle(V, (int(x), int(y)), 3, c, -1)
    cv2.imwrite(PROJ + '/out/nudge.png', V)
if '--dry' in sys.argv: sys.exit()
src = np.array([under(p)[[0, 2]] for p in a]); f = lambda p: (hs.warp(np.stack([p[:, 0], np.full(len(p), -6.), p[:, 1]], 1).astype(np.float32))[:, [0, 2]] - p)
G = np.stack(np.meshgrid(np.arange(-11, 11.1, .8), np.arange(-15, 12.1, .8)), -1).reshape(-1, 2); G = G[np.min(np.hypot(*(G[:, None] - src[None]).transpose(2, 0, 1)), 1) > 1.3]
lx = np.linspace(hs.LID_A, hs.LID_B, 7); mx = np.linspace(0, hs.MOUTH_W, 6); keep = [np.stack([s * (hs.EYE_X + lx), z], 1) for s in (-1, 1) for z in hs.lid_curves(lx)] + [np.stack([s * mx, z], 1) for s in (-1, 1) for z in (*hs.lip_borders(mx), hs.mouth_line(mx))] + [np.array([[s * x, z] for s in (-1, 1) for x, z in ((.7, -4.2), (1.6, -3.9), (1.2, -3.0), (.6, -1.5))])]
keep = np.concatenate(keep); keep = keep[np.min(np.hypot(*(keep[:, None] - src[None]).transpose(2, 0, 1)), 1) > .5]; C = np.r_[src, G, keep]; V = np.r_[f(src) + (b - a), f(G), f(keep)]; _, i = np.unique(C.round(2), axis=0, return_index=True); C, V = C[i], V[i]; n = len(C)
M = np.sqrt(((C[:, None] - C[None]) ** 2).sum(-1) + 1) - np.eye(n) * .01; T = np.c_[np.ones(n), C]; w = np.linalg.solve(np.block([[M, T], [T.T, np.zeros((3, 3))]]), np.r_[V, np.zeros((3, 2))])
json.dump(dict(WARP or {}, c=C.tolist(), w=w.tolist(), eye=(WARP or dict(eye=dict(L=[0, 0], R=[0, 0])))['eye']), open(PROJ + '/warp.json', 'w')); print('直した点', len(src))
