"""お手本と三面図から, 短い髪の生え際と外形を測る → look.json の hair (hairline, EZ, EL, ER, EF, EB)。prof.py の後に使う。"""
import sys, json, cv2, numpy as np
import head_shape as hs, hair
from look import LOOK, FRAME, PROJ
from photo import scr, hairness, side_hair, W, H, K
P = np.load(PROJ + '/cache/c_head.npz')['a0']; P = P[(P[:, 2] > -4) & ~hs.is_ear(P).astype(bool)]; I = cv2.resize(cv2.imread(PROJ + '/ref/canvas.png'), (W, H)); L = cv2.GaussianBlur(hairness(I), (0, 0), .10 * K); fg = cv2.resize(cv2.imread(PROJ + '/ref/mask_canvas.png', 0), (W, H)) > 128
cm = lambda x, y: ((x - W / 2) / K + FRAME['cx'], (H / 2 - y) / K + FRAME['cz']); py = lambda z: int(H / 2 - (z - FRAME['cz']) * K); pxx = lambda x: int((x - FRAME['cx']) * K + W / 2)
F_ = P[P[:, 1] < 2]; s = scr(F_); sc = np.stack(cm(s[:, 0], s[:, 1]), 1); near = lambda x, z: F_[np.where(np.hypot(sc[:, 0] - x, sc[:, 1] - z) < .15)[0]]; T = []
for x in np.arange(0, 5.0, .5):  # 額の上: 縦に見て髪が始まる高さ
    z = [cm(0, py(3.2) - np.argmax(L[py(9):py(3.2), pxx(s_ * x)][::-1] < 80))[1] for s_ in (-1, 1)]; q = near(x, np.mean(z)); T.append((hair.azim(q).mean(), q[:, 2].mean()))
for z in np.arange(5.5, -.6, -.5):  # こめかみ: 横に見て髪が始まる所
    v = [np.argmax((L[py(z), pxx(4.6):pxx(8)] if s_ > 0 else L[py(z), pxx(-8):pxx(-4.6)][::-1]) < 80) / K + 4.6 for s_ in (-1, 1)]; q = near(np.mean(v), z)
    if len(q) and max(v) > 4.7: T.append((hair.azim(q).mean(), z))
A = cv2.imread(PROJ + '/ref/turn_side.png'); d = json.load(open(PROJ + '/warp.json'))['side']; k = d['k']; bg = np.median(A[:60].reshape(-1, 3), 0); solid = np.abs(cv2.GaussianBlur(A, (0, 0), 2).astype(float) - bg).max(-1) > 22; La = side_hair(A, solid, k, .1)
row, col = (lambda z: int(d['row0'] - z * k)), (lambda y: int(y * k + d['col0'])); side = lambda y, z: P[np.where((np.abs(P[:, 1] - y) < .2) & (np.abs(P[:, 2] - z) < .2))[0]]
for z in np.arange(-.5, -3.6, -.5):  # もみあげ
    c = L_ = La[row(z), col(-3.4):col(3)] < 72; q = side(-3.4 + np.argmax(c) / k, z) if c.any() else []
    if len(q): T.append((hair.azim(q).max(), z)); last = z
top = [q for q in T if q[1] > 5.9 and q[0] < 43]; tem = sorted([q for q in T if q not in top], key=lambda q: -q[1]); az = np.maximum.accumulate([max(q[0], top[-1][0] + 2) for q in tem]) + np.arange(len(tem)) * .3; T = sorted(top) + list(zip(az, [q[1] for q in tem])); az, zz = np.array(T).T; keep = [0]  # こめかみは縦に切り立つので, 下へ行くほど後ろへ回るようにそろえる
for i in range(1, len(az)):
    if az[i] > az[keep[-1]] + .25: keep.append(i)
tab = [[round(float(az[i]), 1), round(float(zz[i]), 2)] for i in keep]; e = tab[-1][0]; tab = [[a - 3.0 * (a > 42), z] for a, z in tab]; tab += [[e + 3, 1.0], [104, 1.2], [118, -2], [135, -5], [180, -7]]; print('生え際', tab)
EZ = np.array([-3, 0, 2, 4, 6, 7.5, 9, 10, 11, 11.8]); f = cv2.morphologyEx(fg.astype(np.uint8), cv2.MORPH_OPEN, np.ones((int(.3 * K),) * 2)) > 0
def lr(z):
    r = np.where(f[py(z)])[0]
    if not len(r): return 1.5, 1.5
    return -cm(r[0], 0)[0], cm(r[-1], 0)[0]
E = np.array([lr(z) for z in EZ]); E[EZ < 1.0] = E[EZ >= 1.0][0]
def fb(z):
    r = np.where(solid[row(z)])[0]
    if not len(r): return 2.0, 3.0
    return 1.0 - (r[0] - d['col0']) / k, (r[-1] - d['col0']) / k - 1.0
G = np.array([fb(z) for z in EZ]); G[EZ < 5.5, 0] = G[EZ >= 5.5][0, 0]; print('横からの外形 前', G[:, 0].round(1), '後ろ', G[:, 1].round(1)); print('正面の外形 左', E[:, 0].round(1), '右', E[:, 1].round(1))
q = PROJ + '/look.json'; J = json.load(open(q)); ez = EZ.tolist() + [12.6]; J.setdefault('hair', {}).update(hairline=tab, EZ=ez, EL=E[:, 0].round(2).tolist() + [1.2], ER=E[:, 1].round(2).tolist() + [1.2], EF=np.clip(G[:, 0], 2, 12).round(2).tolist() + [1.5], EB=np.clip(G[:, 1], 3, 12).round(2).tolist() + [1.5]); json.dump(J, open(q, 'w'), indent=1)
