"""撮らずに, 毛を線で描いて流れと外形を確かめる (1 分かからない)。code フォルダで python drawhair.py → out/hairlines.png。赤い点 = 毛の根元"""
import os, sys, json, cv2, numpy as np
sys.path.insert(0, os.environ.get('SCRIPTS', '')); import look; from look import LOOK, FRAME, PROJ
short = LOOK['hair']['flow'] == 'short'
if short: LOOK['hair']['n'] = 6000
import hair, head_shape as hs, scalp
H = hair.short_hair() if short else hair.head_hair(nguide=700, nlock=260, nsub=5000); H = H[0] if isinstance(H, tuple) else H; H = np.asarray(H)
Q = hs.place(H.reshape(-1, 3).astype(np.float32), False).reshape(H.shape); k = (hs.LENS_Y - hs.CAM_Y) / (Q[..., 1] - hs.CAM_Y); X, Z = Q[..., 0] * k, hs.CAM_Z + (Q[..., 2] - hs.CAM_Z) * k
I = cv2.imread(PROJ + '/ref/canvas.png'); K = I.shape[1] / FRAME['w_cm']; V = (I * .45).astype(np.uint8); m = H.shape[1] // 2
c = np.clip(scalp.lum_at(H[:, m].astype(np.float32)), 0, 1) * 235 + 20 if scalp.M_ else np.full(len(H), 170)
def draw(J, p, v, see):  # see = 見る側から見える点。頭の向こう側の毛は描かない
    v = int(v)
    for q in np.split(p, np.where(np.diff(see.astype(int)))[0] + 1)[0 if see[0] else 1::2]:
        if len(q) > 1: cv2.polylines(J, [(q * 8).astype(np.int32)], False, (v, v, v), 1, cv2.LINE_AA, 3)
    if see[0]: cv2.circle(J, (int(p[0, 0]), int(p[0, 1])), 1, (0, 0, 255), -1)
for i in np.argsort(-Q[:, 0, 1]):
    draw(V, np.stack([(X[i] - FRAME['cx']) * K + I.shape[1] / 2, I.shape[0] / 2 - (Z[i] - FRAME['cz']) * K], 1), c[i], Q[i, :, 1] < np.where(np.abs(X[i]) < 6.5, -1.0, 4.0))
O = [('ref', I), ('front', V)]; f = PROJ + '/ref/turn_side.png'; d = json.load(open(PROJ + '/warp.json')).get('side')
if d and os.path.exists(f):
    A = (cv2.imread(f) * .45).astype(np.uint8)
    for i in np.argsort(-H[:, 0, 0]):
        draw(A, np.stack([Q[i, :, 1] * d['k'] + d['col0'], d['row0'] - Q[i, :, 2] * d['k']], 1), c[i], H[i, :, 0] < -1.5)
    O.append(('side', A))
from common import board; board(PROJ + '/out/hairlines.png', O, 800); print(PROJ + '/out/hairlines.png')
