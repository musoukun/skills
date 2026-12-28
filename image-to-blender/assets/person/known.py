"""目頭・目尻・口角・唇のように, 頭の側で場所が決まっている点を, お手本の同じ点へ動かす。python known.py スキルのscripts [--wire]
鼻と輪郭は, 撮った絵から取った点との差で合わせる。結果は warp.json。--wire で, 決まった線をお手本に重ねた絵 out/wire.png を作る。"""
import sys, os, json
import cv2, numpy as np
sys.path.insert(0, sys.argv[1]); import common
import head_shape as hs
from look import LOOK, FRAME, PROJ
ref = PROJ + '/ref/canvas.png'; I = cv2.imread(ref); H, W = I.shape[:2]; K = W / FRAME['w_cm']; now = PROJ + '/out/now780.png'
cv2.imwrite(now, cv2.resize(cv2.imread(PROJ + '/out/now.png'), (W, H), interpolation=cv2.INTER_AREA))
cm = lambda p: np.stack([(np.asarray(p)[:, 0] - W / 2) / K + FRAME['cx'], (H / 2 - np.asarray(p)[:, 1]) / K + FRAME['cz']], 1); D = common.detect(PROJ + '/out', ref, now)
for n, j in (('canvas.png', 'お手本'), ('now780.png', '今の絵')):
    if 'eyeL' not in D.get(n, {}): sys.exit(f'{j}から顔の点を取れなかった。お手本なら, 写実で正面を向いた絵を用意する (references/reference-image.md)')
r, c = ({k: cm(v) for k, v in D[n].items() if np.ndim(v) == 2} for n in ('canvas.png', 'now780.png'))
flat = lambda p: hs.asym(np.stack([p[:, 0], np.full(len(p), -8.5), p[:, 1]], 1))[:, [0, 2]]  # 奥行きは, 左右差の計算に使うだけ
S_, T_, L_, N_ = [], [], [], []


def add(n, s, t, lam): S_.extend(np.atleast_2d(s).tolist()); T_.extend(np.atleast_2d(t).tolist()); L_.extend([lam] * len(np.atleast_2d(s))); N_.extend([n] * len(np.atleast_2d(s)))


def lid(s, t, upper):  # t = 目頭 0 〜 目尻 1
    xl = hs.LID_A + (hs.LID_B - hs.LID_A) * np.atleast_1d(t); return np.stack([s * (hs.EYE_X + xl), hs.lid_curves(xl)[0 if upper else 1]], 1)


for s, k in ((-1, 'eyeL'), (1, 'eyeR')):
    p = r[k]; i, o = p[np.argmin(np.abs(p[:, 0]))], p[np.argmax(np.abs(p[:, 0]))]; add('目頭', lid(s, 0, True), i, .02); add('目尻', lid(s, 1, True), o, .02)
    for up in (True, False):
        q = np.array([v for v in p if (v[1] > np.interp(v[0], *zip(*sorted([tuple(i), tuple(o)])))) == up and np.hypot(*(v - i)) > .15 and np.hypot(*(v - o)) > .15])
        if len(q): t = (q[:, 0] - i[0]) / (o[0] - i[0]); add('上まぶた' if up else '下まぶた', lid(s, t, up), q, .04)
lo, li = r['lipsO'], r['lipsI']; L, R = lo[np.argmin(lo[:, 0])], lo[np.argmax(lo[:, 0])]; up, dn = hs.lip_borders(np.array([0., 1.1]))
for s, e in ((-1, L), (1, R)): add('口角', [s * hs.MOUTH_W, hs.mouth_line(hs.MOUTH_W)], e, .02)
mx = (L[0] + R[0]) / 2; hw = (R[0] - L[0]) / 2; edge = lambda top, x: float((np.interp(x, *map(np.array, zip(*sorted(map(tuple, [v for v in lo if (v[1] >= np.interp(v[0], [L[0], R[0]], [L[1], R[1]])) == top] + [L, R])))))))
for j, a in enumerate((0, 1.1)):
    for s in ((1,) if a == 0 else (-1, 1)):
        x = mx + s * a / hs.MOUTH_W * hw; add('唇の上', [s * a, up[j]], [x, edge(True, x)], .04); add('唇の下', [s * a, dn[j]], [x, edge(False, x)], .04); add('唇の間', [s * a, hs.mouth_line(np.array([a]))[0]], [x, np.interp(x, *map(np.array, zip(*sorted(map(tuple, li)))))], .04)
base = flat(np.array(S_)); S_ = np.array(S_).tolist(); known = len(S_)
# 検出した点: 今の絵の点 → 動かす前の場所へ戻してから使う
G = np.stack(np.meshgrid(np.arange(-9, 9.01, .1), np.arange(-12, 9, .1)), -1).reshape(-1, 2).astype(np.float32); g3 = np.stack([G[:, 0], np.full(len(G), -6.), G[:, 1]], 1); fw = hs.warp(hs.asym(g3))[:, [0, 2]]
def jaw_line(n=17):
    """3D の形から, 正面で見えるあごの線を取る。口のあたりから外へ進み, 奥行きが急に跳ぶ所。戻り値: 動かす前の場所, 今の絵の上の場所"""
    P = np.load(PROJ + '/cache/c_head.npz')['a0']; P = P[P[:, 2] > -17]; Q = hs.place(P); k = (hs.LENS_Y - hs.CAM_Y) / (Q[:, 1] - hs.CAM_Y); sx, sz = Q[:, 0] * k, hs.CAM_Z + (Q[:, 2] - hs.CAM_Z) * k
    st = .1; nx, nz = 180, 200; ix, iz = np.round(sx / st).astype(int) + 90, np.round((sz + 16) / st).astype(int); m = (ix >= 0) & (ix < nx) & (iz >= 0) & (iz < nz); top = np.full((nx, nz), 30., np.float32); np.minimum.at(top, (ix[m], iz[m]), Q[m, 1]); top = cv2.erode(top, np.ones((3, 3))); a_, b_ = [], []
    for t in np.radians(np.linspace(-172, -8, n)):
        r = np.arange(3.0, 9.0, .05); u = np.array([0, -6.0]) + r[:, None] * [np.cos(t), np.sin(t)]; y = top[np.clip(np.round(u[:, 0] / st).astype(int) + 90, 0, nx - 1), np.clip(np.round((u[:, 1] + 16) / st).astype(int), 0, nz - 1)]
        e = np.where(y[4:] - y[:-4] > 1.5)[0]
        if len(e):
            v = u[max(e[0] + 1, 0)]; q = np.where((np.hypot(sx - v[0], sz - v[1]) < .15) & (Q[:, 1] < y[e[0]] + 1.2))[0]
            if len(q): a_.append(P[q][:, [0, 2]].mean(0)); b_.append([sx[q].mean(), sz[q].mean()])
    return np.array(a_), np.array(b_)


back = lambda p: G[np.argmin(((fw[None] - p[:, None]) ** 2).sum(-1), 1)]
for n, lam in (('nose', .10), ('browL', .4), ('browR', .4), ('contour', .5)):
    if n not in r or n not in c or len(r[n]) != len(c[n]): continue
    a, b = c[n], r[n]; d = b - a
    if n == 'contour' and LOOK['base']:
        s0, a = jaw_line(); e = b; t = (a - [0, -6]); t /= np.linalg.norm(t, axis=1)[:, None]; w0 = e - [0, -6]; o = np.argsort(np.arctan2(w0[:, 0], -w0[:, 1])); an = np.arctan2(w0[o, 0], -w0[o, 1]); rr = np.interp(np.arctan2(t[:, 0], -t[:, 1]), an, np.hypot(*w0[o].T)); g_ = [0, -6] + t * rr[:, None]; k = g_[:, 1] < -5.0; print('あごの線の差 mm', np.round((rr - np.hypot(*(a - [0, -6]).T))[k] * 10, 1).tolist()); add('jaw', s0[k], g_[k], .10); k = (b[:, 1] < -1.0) & (b[:, 1] > -5.0); add(n, back(a_ := c[n][k]), b[k] * [1, 0] + a_ * [0, 1], .3); continue
    if n == 'contour': t = np.gradient(a, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; d = d - (d * t).sum(1)[:, None] * t; k = a[:, 1] < -1.0; a, d = a[k], d[k]
    add(n, back(a), a + d, lam)
S_, T_ = np.array(S_), np.array(T_); C = S_; V = T_ - flat(S_); lam = list(L_)
for t in np.linspace(0, 2 * np.pi, 28, endpoint=False): C = np.r_[C, [[12 * np.cos(t), -2 + 14 * np.sin(t)]]]; V = np.r_[V, [[0, 0]]]; lam.append(.05)
n = len(C); M = np.sqrt(((C[:, None] - C[None]) ** 2).sum(-1) + 1) - np.diag(lam); T = np.c_[np.ones(n), C]; w = np.linalg.solve(np.block([[M, T], [T.T, np.zeros((3, 3))]]), np.r_[V, np.zeros((3, 2))])
f = lambda a: np.sqrt(((a[:, None] - C[None]) ** 2).sum(-1) + 1) @ w[:n] + np.c_[np.ones(len(a)), a] @ w[n:]
eye = {k: (r[p].mean(0) - [s * hs.EYE_X, 0]).tolist() for s, k, p in ((-1, 'L', 'pupL'), (1, 'R', 'pupR'))}
json.dump(dict(hs.WARP or {}, c=C.tolist(), w=w.tolist(), eye=eye), open(PROJ + '/warp.json', 'w'))
g = G[(np.abs(G[:, 0]) < 6) & (G[:, 1] > -10) & (G[:, 1] < 3)].astype(float); h = .02; jx, jz = (f(g + [h, 0]) - f(g)) / h + [1, 0], (f(g + [0, h]) - f(g)) / h + [0, 1]; det = jx[:, 0] * jz[:, 1] - jx[:, 1] * jz[:, 0]; e = f(C[:known]) + flat(C[:known]) - T_[:known]
print(f'動かした量 平均 {np.hypot(*V[:len(S_)].T).mean() * 10:.1f}mm 最大 {np.hypot(*V[:len(S_)].T).max() * 10:.1f}mm  のび縮み {det.min():.2f}〜{det.max():.2f} 倍 (場所 {g[det.argmin()]}, {g[det.argmax()]})')
for k in dict.fromkeys(N_): i = [j for j, q in enumerate(N_) if q == k]; print(k, '動かす量mm', np.round(np.hypot(*V[i].T) * 10, 1).tolist())
if '--wire' in sys.argv:
    Z = cv2.resize(I, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC); mv = lambda p: flat(p) + f(np.asarray(p, float)); px = lambda q: np.round(np.stack([(q[:, 0] - FRAME['cx']) * K + W / 2, H / 2 - (q[:, 1] - FRAME['cz']) * K], 1) * 2 * 16).astype(np.int32)
    ax = np.linspace(0, hs.MOUTH_W, 30); t = np.linspace(0, 1, 30); lines = [lid(s, t, u) for s in (-1, 1) for u in (True, False)] + [np.stack([s * ax, v], 1) for s in (-1, 1) for v in (*hs.lip_borders(ax), hs.mouth_line(ax))]
    for a in np.arange(-6, 6.1, .5): lines += [np.stack([np.full(60, a), np.linspace(-10, 5, 60)], 1)]
    for b in np.arange(-10, 5.1, .5): lines += [np.stack([np.linspace(-6, 6, 60), np.full(60, b)], 1)]
    for j, q in enumerate(lines): cv2.polylines(Z, [px(mv(q))], False, (40, 60, 255) if j < 10 else (235, 140, 40), 2 if j < 10 else 1, cv2.LINE_AA, 4)
    cv2.imwrite(PROJ + '/out/wire.png', Z)
