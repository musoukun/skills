"""三面図の横顔 (ref/turn_side.png) と, 正面 (ref/turn_front.png) を使い, 横から見た輪郭をお手本に合わせる。
python prof.py        → warp.json の profile (高さごとの前後のずれ) と side (横顔の絵の縮尺) を書き, out/profile.png に線を重ねる"""
import os, sys, json, cv2, numpy as np
import head_shape as hs
from look import LOOK, FRAME, PROJ
sys.path.insert(0, os.environ['SCRIPTS']); from common import detect
def pts(p): return next(iter(detect(PROJ + '/out', p).values()))
C = cv2.imread(PROJ + '/ref/canvas.png'); K = C.shape[1] / FRAME['w_cm']; a, b = pts(PROJ + '/ref/turn_front.png'), pts(PROJ + '/ref/canvas.png')
f = lambda D, n: D[n][:, :2].mean(0); A = np.array([f(a, n) for n in ('eyeL', 'eyeR', 'nose', 'lipsO')]); B = np.array([f(b, n) for n in ('eyeL', 'eyeR', 'nose', 'lipsO')])
z = FRAME['cz'] - (B[:, 1] - C.shape[0] / 2) / K; s = np.polyfit(z, A[:, 1], 1); sx = (A[1, 0] - A[0, 0]) / ((B[1, 0] - B[0, 0]) / K); print('三面図の縮尺 px/cm 縦', round(-s[0], 1), '横', round(sx, 1)); k = (sx - s[0]) / 2
row = lambda zz: np.mean(A[:, 1]) - (zz - z.mean()) * k
T = cv2.imread(PROJ + '/ref/turn_side.png'); bg = np.median(T[:60].reshape(-1, 3), 0); d = np.abs(cv2.GaussianBlur(T, (0, 0), 2).astype(float) - bg).max(-1) > 22; edge = lambda Z: np.array([np.argmax(d[int(np.clip(row(v), 0, len(d) - 1))]) for v in Z]) / k
P = np.load(PROJ + '/cache/c_head.npz')['a0']; old = json.load(open(PROJ + '/warp.json')); hs.WARP and (hs.WARP.pop('profile', None), hs.WARP.pop('deep', None)); Q = hs.place(P); Q = Q[np.abs(Q[:, 0]) < .9]; Z = np.arange(-11.6, 5.6, .1); now = np.array([Q[np.abs(Q[:, 2] - v) < .09, 1].min() for v in Z]); ref = edge(Z)
o = np.median((ref - now)[(Z > 2.5) & (Z < 4.5)]) * .5 + np.median((ref - now)[(Z > -9) & (Z < -5.5)]) * .5; dy = np.clip(cv2.GaussianBlur((ref - o - now).astype(np.float32)[None], (0, 0), 1.5)[0], -1.6, 1.2)
print('高さ: 前後の差 cm (- は お手本のほうが前)', {round(float(v), 1): round(float(q), 2) for v, q in zip(Z[::8], dy[::8])}); mo = (Z > -8.2) & (Z < -5.4); dy[mo] = np.interp(Z[mo], [-8.2, -5.4], [dy[~mo & (Z <= -8.2)][-1], dy[~mo & (Z >= -5.4)][0]]); dy = dy * (1 - .3 * np.exp(-.5 * ((Z - 1.4) / .5) ** 2)); cz_ = np.argmin(np.where((Z < -8) & (Z > -11.4), ref, 9)); chin = float(Z[(Z <= Z[cz_]) & (ref < ref[cz_] + .8)].min()); old['profile'] = dict(z=Z.tolist(), dy=dy.tolist(), chin=chin); old['side'] = dict(yaw=(old.get('side') or {}).get('yaw', 0), k=k, row0=float(row(0)), col0=float(o * k)); json.dump(old, open(PROJ + '/warp.json', 'w'))
for v, x, r in zip(Z, now, ref): cv2.circle(T, (int((x + o) * k), int(row(v))), 2, (0, 0, 255), -1); cv2.circle(T, (int(r * k), int(row(v))), 1, (0, 255, 0), -1)
cv2.imwrite(PROJ + '/out/profile.png', T)
