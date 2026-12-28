"""計測で共通に使うもの: 座標の変え方, 顔の点の読み取り, 頭の向き。
比べる絵は, どちらも横 780px の同じ範囲にそろえる。原点は両目の中間 (人物) か物の足元の中央 (物), 単位は cm, x は見る人の右, z は上。"""
import json, os, subprocess, sys
import cv2, numpy as np

W = 780
CACHE = os.path.expanduser('~/.cache/image-to-blender')


class Frame:
    def __init__(s, proj):
        f = json.load(open(os.path.join(proj, 'frame.json'))); s.d = f; s.K = W / f['w_cm']; s.H = int(round(W * f['h_cm'] / f['w_cm'])); s.cx, s.cz = f['cx'], f['cz']
    def px(s, x, z): return W / 2 + (np.asarray(x) - s.cx) * s.K, s.H / 2 - (np.asarray(z) - s.cz) * s.K
    def cm(s, X, Y): return (np.asarray(X) - W / 2) / s.K + s.cx, (s.H / 2 - np.asarray(Y)) / s.K + s.cz
    def box(s, x0, x1, z1, z0):
        a, b = s.px(x0, z1); c, d = s.px(x1, z0); q = lambda v, m: int(np.clip(round(float(v)), 0, m)); return slice(q(b, s.H), q(d, s.H)), slice(q(a, W), q(c, W))


def detect(folder, *paths):
    """顔の点と頭の向きを取り, 切り抜きを mask_<名前> に書く。戻り値 {名前: {部位: 点}}"""
    r = subprocess.run([CACHE + '/vision', folder, *paths], capture_output=True, text=True); D = {}
    for l in r.stdout.splitlines():
        a = l.split()
        if a[0] == 'ERR': continue
        D.setdefault(a[0], {}).setdefault(a[1], []).append([float(v) for v in a[3:]])
    return {k: {n: np.array(p) for n, p in v.items()} for k, v in D.items()}


def rot(pose):
    """scene.py の頭の回転と同じ行列。"""
    x, y, z = np.radians([pose['pitch'], pose['roll'], pose['yaw']]); c, s = np.cos, np.sin
    return np.array([[c(z), -s(z), 0], [s(z), c(z), 0], [0, 0, 1]]) @ np.array([[c(y), 0, s(y)], [0, 1, 0], [-s(y), 0, c(y)]]) @ np.array([[1, 0, 0], [0, c(x), -s(x)], [0, s(x), c(x)]])


PIV = np.array([0, 1.0, -8.5]); CAM_Y, CAM_Z, LENS_Y = -84.0, -1.2, -7.4


def project(P, pose):
    """置いた後の点を, 頭の向きと遠近を入れて画面の cm に変える。"""
    Q = (np.asarray(P, float) - PIV) @ rot(pose).T + PIV; k = (LENS_Y - CAM_Y) / (Q[:, 1] - CAM_Y)
    return np.stack([Q[:, 0] * k, CAM_Z + (Q[:, 2] - CAM_Z) * k], 1), Q[:, 1]


def board(out, cols, h=None):
    """絵を横に並べ, 上に名前の帯を付けて書き出す。cols = [(名前, 絵), …]。名前は labels/ の画像。灰色の帯 = お手本, 橙の帯 = 3D モデル, 黒い帯 = 2 つを合わせた絵。"""
    h = h or cols[0][1].shape[0]; O = []
    for n, I in cols:
        I = I if I.shape[0] == h else cv2.resize(I, (max(int(round(I.shape[1] * h / I.shape[0])), 1), h), interpolation=cv2.INTER_AREA); w = I.shape[1]; b = int(np.clip(h * .07, 34, 64))
        c = (143, 128, 120) if n in ('ref', 'turn') else (40, 40, 40) if n in ('mix', 'line') else (32, 98, 224); T = np.full((b, w, 3), c, np.uint8); L = cv2.imread(f'{os.path.dirname(os.path.abspath(__file__))}/labels/{n}.png', 0); s = min(b * .72 / L.shape[0], (w - 12) / L.shape[1]); L = cv2.resize(L, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        y = (b - L.shape[0]) // 2; q = L[..., None] / 255.; k = T[y:y + L.shape[0], 6:6 + L.shape[1]]; k[:] = (k * (1 - q) + 255 * q).astype(np.uint8); O.append(np.pad(np.vstack([T, I]), ((0, 0), (0, 6), (0, 0)), constant_values=255))
    cv2.imwrite(out, np.hstack(O)[:, :-6])
