"""正面の見え方を変えずに, 目・口・頬の前後の位置を三面図の横顔に合わせる → warp.json の deep。prof.py の後に使う。
python depth.py --yaw 9 目尻=-6.45 口角=-7.2 "2.0,-3.6=-8.6" …
名前 (または正面の絵での x,z) = 横顔の絵での左右の位置 (cm)。profile.sh の目盛りで読む。--yaw = 横顔の絵が真横からこちらへ向いている角度。
値を渡さなければ, 今の位置を表示する。--add = 前に渡した位置を残したまま, 足りない所だけを動かす。値の代わりに「そのまま」と書いた所は動かさない (動かす所のとなりを止めるのに使う)。"""
import sys, json, argparse, numpy as np
import head_shape as hs, hair
from look import PROJ
a = argparse.ArgumentParser(); a.add_argument('--yaw', type=float); a.add_argument('--r', type=float, default=1.1); a.add_argument('--keep', type=float, default=.03); a.add_argument('--add', action='store_true'); a.add_argument('pts', nargs='*'); a = a.parse_args()
q = PROJ + '/warp.json'; J = json.load(open(q)); old = J.get('deep') if a.add else None
if old: a.r = old['r']
else: hs.WARP.pop('deep', None)
if a.yaw is not None: J.setdefault('side', {})['yaw'] = a.yaw
ya = np.radians(J['side'].get('yaw', 0)); f = lambda t, u: [hs.EYE_X + hs.LID_A + (hs.LID_B - hs.LID_A) * t, float(hs.lid_curves(np.array([hs.LID_A + (hs.LID_B - hs.LID_A) * t]))[0 if u else 1][0]) + (.06 if u else -.06)]
b = lambda t: [1.18 + 4.1 * t, float(hs.brow_curve(np.array([t]))[1][0])]; u_, l_ = hs.lip_borders(np.array([0.]))
N = dict(目頭=f(0, 1), 上まぶた=f(.5, 1), 下まぶた=f(.5, 0), 目尻=f(1, 1), 眉頭=b(.05), 眉山=b(.6), 眉尻=b(.97), 口角=[hs.MOUTH_W + .05, float(hs.mouth_line(np.array([hs.MOUTH_W]))[0])], 上唇=[0, float(u_[0]) - .25], 下唇=[0, float(l_[0]) + .3], 小鼻=[1.75, -3.95])
P = np.load(PROJ + '/cache/c_head.npz')['a0']; P = P[(P[:, 1] < 2) & (P[:, 2] > -13) & (P[:, 0] > -.3)]; Q = hs.place(P); k = (hs.LENS_Y - hs.CAM_Y) / (Q[:, 1] - hs.CAM_Y); X = np.stack([Q[:, 0] * k, hs.CAM_Z + (Q[:, 2] - hs.CAM_Z) * k], 1)
def front(p):
    """正面の絵での場所 → その場所で一番手前の肌の前後の位置"""
    i = np.where(np.hypot(*(X - p).T) < .10)[0]; i = i if len(i) else [np.hypot(*(X - p).T).argmin()]; return float(np.percentile(Q[i, 1], 15))
def where(n):
    if n in N: R = hs.place(hair.on_face(np.array([N[n]], np.float32)))[0]; s = (hs.LENS_Y - hs.CAM_Y) / (R[1] - hs.CAM_Y); return [float(R[0] * s), float(hs.CAM_Z + (R[2] - hs.CAM_Z) * s)]
    return [float(v) for v in n.split(',')]
if not a.pts:
    json.dump(J, open(q, 'w'))
    for n in N: p = where(n); y = front(p); print(n, '正面 x %.2f z %.2f' % tuple(p), '横顔の絵での位置 %.2f' % (y * np.cos(ya) + p[0] * np.sin(ya)))
    sys.exit()
C, V = [], []
for t in a.pts: n, v = t.rsplit('=', 1); p = where(n); y = front(p); d = 0. if v == 'そのまま' else (float(v) - p[0] * np.sin(ya)) / np.cos(ya) - y; C.append([abs(p[0]), p[1]]); V.append(d); print(n, '前後に動かす量 %+.2f cm (+ は奥へ)' % d)
C, V = np.array(C), np.array(V); G = np.exp(-((C[:, None] - C[None]) ** 2).sum(-1) / (2 * a.r ** 2)); w = np.linalg.solve(G + np.eye(len(C)) * a.keep, V); print('合わせた後の残り', (V - G @ w).round(2).tolist()); J['deep'] = dict(c=(old['c'] if old else []) + C.tolist(), w=(old['w'] if old else []) + w.tolist(), r=a.r); json.dump(J, open(q, 'w'))
