"""check.sh が撮った絵から, 直す前と後の比較を 1 枚にまとめ, 数字を出す。
out: check/all.png (上の段 = 直す前, 下の段 = 直した後), check/side.png (真横: お手本, 直した後, 差の色分け), check/spots.png (差の大きい所の拡大)"""
import sys, os, json, cv2, numpy as np
from common import board, W
P = sys.argv[1]; C = P + '/check'; f = json.load(open(P + '/frame.json')); rd = lambda p: cv2.imread(p) if os.path.exists(p) else None
if '--extra' in sys.argv:
    V = [(n, rd(f'{C}/{d}/v{t}.png')) for d in ('now',) for n, t in (('after', -25), ('after', -65), ('after', 40), ('after', -135))]; board(C + '/extra.png', V, 700); print(C + '/extra.png'); sys.exit()
Q = 50; T0 = 14; w, h = 24 * Q, 27 * Q  # 真横の絵は前後 -13〜11, 高さ 14〜-13 cm
def cm_side(p):
    """三面図の横顔を, 真横の 3D モデルと同じ cm の目盛りに置く。"""
    j = p[:-4] + '.json'; d = json.load(open(j)) if os.path.exists(j) else json.load(open(P + '/warp.json'))['side']; k = d['k'] / Q  # 髪のある横顔が別の絵のときは, その絵の縮尺を同じ名前の .json に書く
    return cv2.warpAffine(rd(p), np.float32([[k, 0, d['col0'] - 13 * d['k']], [0, k, d['row0'] - T0 * d['k']]]), (w, h), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
def mask(I):
    v = I.any(-1); x = np.argmax(v[:h // 3].any(0)); t = I[:h // 3, x:x + 40]; b = np.median(t[v[:h // 3, x:x + 40]], 0); m = (v & (np.abs(cv2.GaussianBlur(I, (0, 0), 1.2).astype(float) - b).max(-1) > 20)).astype(np.uint8); return cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9))) > 0
hair = P + '/ref/turn_side_hair.png'; ref = hair if os.path.exists(hair) else P + '/ref/turn_side.png'; HAS = os.path.exists(ref)  # 横顔のお手本が無い人では, 角度ごとの比較と正面の数字だけを出す
if HAS: R = cm_side(ref); has = R.any(-1); r_ = mask(R) & (cv2.erode(has.astype(np.uint8), np.ones((9, 9))) > 0)
def face(z0, z1, m): i = slice(int((T0 - z1) * Q), int((T0 - z0) * Q)); return np.argmax(m[i], 1) / Q - 13
def side(p):
    I = rd(p)
    if I is None: return None
    I = cv2.resize(I, (w, h), interpolation=cv2.INTER_AREA); m = mask(I); a = m & has; top = slice(0, int(23.5 * Q)); d = face(-11, 5, m) - face(-11, 5, r_); return I, m, (a & r_)[top].sum() / (a | r_)[top].sum() * 100, d
def heat(A, B, m):
    g = lambda I: cv2.cvtColor(cv2.GaussianBlur(I, (0, 0), 5).astype(np.float32) / 255, cv2.COLOR_BGR2LAB); e = np.linalg.norm(g(A) - g(B), axis=-1) * m; H = cv2.applyColorMap(np.clip(e * 5, 0, 255).astype(np.uint8), cv2.COLORMAP_TURBO); return np.where(m[..., None], H, 40).astype(np.uint8), e
b, a = (side(C + '/before/side.png'), side(C + '/now/side.png')) if HAS else (None, None); f0, f1 = rd(C + '/before/v0.png'), rd(C + '/now/v0.png')
for n, s in (('直す前', b), ('直した後', a)):
    if s: print(f'{n}: 真横の輪郭の重なり {s[2]:.1f}%  顔の前の線の差 平均 {np.abs(s[3]).mean() * 10:.1f}mm 最大 {np.abs(s[3]).max() * 10:.1f}mm')
if f0 is not None:
    x = np.abs(cv2.GaussianBlur(f0, (0, 0), 1.5).astype(float) - cv2.GaussianBlur(f1, (0, 0), 1.5)); K = f1.shape[1] / f['w_cm']; X = lambda v: int((v - f['cx']) * K + f1.shape[1] / 2); Z = lambda v: int(f1.shape[0] / 2 - (v - f['cz']) * K); s = x[Z(4):Z(-10.5), X(-5):X(5)]
    print(f'正面の顔が直す前から変わった量 (0〜255): 平均 {s.mean():.1f}  大きい所 {np.percentile(s, 99):.0f}   ← 平均 2 以下なら, 見え方は同じ')
rows = []
for d, n in (('before', 'before'), ('now', 'after')):
    if not os.path.exists(f'{C}/{d}/v0.png'): continue
    L = [rd(f'{C}/{d}/{v}.png') for v in ('v0', 'v-45', 'side', 'skin', 'v180')]; L[2:4] = [I[:, :int(I.shape[1] * .92)] for I in L[2:4]]; board('%s/_%s.png' % (C, d), [(n, I) for I in L], 640); rows.append(rd('%s/_%s.png' % (C, d))); os.remove('%s/_%s.png' % (C, d))
cv2.imwrite(C + '/all.png', np.vstack(rows))
if not HAS: print(C + '/all.png  横顔のお手本 (ref/turn_side.png) が無いので, 横顔との比較は作らない'); sys.exit()
H, e = heat(R, a[0], (r_ | a[1]) & has); T = a[0].copy(); T[cv2.dilate(cv2.morphologyEx(r_.astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((3, 3))), np.ones((2, 2))) > 0] = (0, 255, 0); board(C + '/side.png', [('turn', R), ('side', a[0]), ('line', T), ('mix', H)], 700)
# 差の大きい所を 4 か所, 自動で拡大する
E = cv2.GaussianBlur(e.astype(np.float32), (0, 0), 30); E[:, int(13 * Q):] = 0; s = int(2.2 * Q); O = []
for i in range(4):
    y, x = np.unravel_index(E.argmax(), E.shape); y, x = np.clip(y, s, h - s), np.clip(x, s, w - s); q = (slice(y - s, y + s), slice(x - s, x + s)); E[q] = 0; O.append(np.vstack([cv2.resize(I[q], (420, 420), interpolation=cv2.INTER_CUBIC) for I in ([R, b[0], a[0]] if b else [R, a[0]])])); print('差の大きい所', i + 1, f'前後 {x / Q - 13:+.1f} 高さ {T0 - y / Q:+.1f}')
cv2.imwrite(C + '/spots.png', np.hstack(O)); print(C + '/all.png  side.png  spots.png (上から お手本, 直す前, 直した後)')
