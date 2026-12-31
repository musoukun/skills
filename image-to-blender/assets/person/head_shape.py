"""頭・首・肩の形を距離の式(SDF)で決め、メッシュにする。単位は cm。
+x = 見る人の右, -y = カメラ側, +z = 上。原点は両目の中間の高さ。"""
import os
import numpy as np
from look import LOOK, FRAME, WARP
from sdf import F, smin, smax, sstep, gauss, ellipsoid, cone, spline, axis, mesh, grad, relax

EYE_X, EYE_Y, EYE_Z = 3.05, -6.255, 0.0
BALL_R, BALL_C = 1.716, 0.399  # 目玉の半径と, 中心の奥行き (EYE_Y から)。目の幅いっぱいまでまぶたに沿う大きさ
LID_A, LID_B = -1.50, 1.20  # 目頭と目尻 (EYE_X からの距離)
MOUTH_Z, MOUTH_W = -6.57, 2.46


# ---------- 頭の大きな形: 高さごとの輪切り ----------
BACK = lambda w, d: [(w * np.sin(a), 0.6 + d * np.cos(a)) for a in np.radians([65, 40, 20, 0])]
ROWS = {
    -13.0: [(0, -7.8), (0.8, -7.6), (1.5, -6.9), (2.3, -5.6), (3.2, -4.0), (4.0, -2), (4.3, 0)] + BACK(5.0, 6.0),
    -10.6: [(0, -8.60), (0.9, -8.35), (1.7, -7.45), (2.5, -6.0), (3.5, -4.2), (4.4, -2), (4.7, 0)] + BACK(5.3, 6.6),
    -9.4: [(0.00, -9.1), (1.00, -8.8), (1.90, -7.9), (2.87, -6.45), (4.03, -4.5), (4.95, -2.2), (5.25, 0.0)] + BACK(5.5, 7.2),
    -8.3: [(0, -9.10), (1.2, -8.80), (2.30, -8.0), (3.60, -6.6), (4.78, -4.6), (5.50, -2.2), (5.70, 0)] + BACK(5.8, 7.8),
    -6.7: [(0.00, -9.35), (1.30, -9.0), (2.56, -8.2), (4.19, -6.85), (5.25, -4.8), (5.70, -2.4), (5.90, 0.0)] + BACK(6.2, 8.4),
    -4.5: [(0.00, -9.15), (1.70, -8.75), (3.26, -7.85), (4.72, -6.35), (5.52, -4.1), (5.86, -2.05), (6.07, 0.0)] + BACK(6.7, 9.0),
    -2.0: [(0.00, -8.75), (1.70, -8.45), (3.37, -7.75), (4.77, -6.3), (5.74, -4.25), (6.12, -2.0), (6.30, 0.0)] + BACK(6.6, 9.3),
    0.0: [(0, -8.70), (1.6, -8.35), (3.2, -7.70), (4.7, -6.05), (5.6, -4.3), (6.1, -2.2), (6.45, 0)] + BACK(6.75, 9.5),
    1.9: [(0, -9.25), (1.6, -9.10), (3.2, -8.45), (4.6, -6.95), (5.6, -4.9), (6.1, -2.7), (6.55, 0)] + BACK(6.9, 9.6),
    4.0: [(0, -9.25), (1.8, -9.0), (3.4, -8.25), (4.7, -6.9), (5.7, -4.8), (6.3, -2.4), (6.8, 0)] + BACK(7.0, 9.5),
    6.5: [(0, -8.65), (1.7, -8.35), (3.2, -7.55), (4.5, -6.2), (5.6, -4.2), (6.3, -2.0), (6.8, 0)] + BACK(6.9, 9.2),
}
for _z in (9.0, 12.0):
    _s = 1.0 - 0.03 * (_z - 6.5)
    ROWS[_z] = [(x * _s, 0.6 + (y - 0.6) * _s) for x, y in ROWS[6.5]]
CY = 0.6  # 輪切りの中心の y


def _table():
    zs = np.array(sorted(ROWS))
    th = np.linspace(0, np.pi, 181)
    tab = []
    for z in zs:
        p = np.array(ROWS[z], float)
        t = np.arctan2(p[:, 0], -(p[:, 1] - CY))
        r = np.hypot(p[:, 0], p[:, 1] - CY)
        t = np.concatenate([-t[1:3][::-1], t, 2 * np.pi - t[-3:-1][::-1]])
        r = np.concatenate([r[1:3][::-1], r, r[-3:-1][::-1]])
        tab.append(spline(t, r, th))
    tab = np.array(tab)
    zq = np.linspace(zs[0], zs[-1], 500)
    return zq, spline(zs, tab, zq)


ZQ, TAB = _table()


def radius(th, z):
    a = np.clip(th / np.pi * 180, 0, 179.999)
    b = np.clip((z - ZQ[0]) / (ZQ[-1] - ZQ[0]) * (len(ZQ) - 1), 0, len(ZQ) - 1.001)
    i, j = b.astype(int), a.astype(int)
    fb, fa = b - i, a - j
    return ((TAB[i, j] * (1 - fa) + TAB[i, j + 1] * fa) * (1 - fb) + (TAB[i + 1, j] * (1 - fa) + TAB[i + 1, j + 1] * fa) * fb).astype(F)


def skull(x, y, z):
    """目鼻の無い頭の形。髪を沿わせるときにも使う。"""
    ax = np.abs(x)
    r = np.sqrt(ax * ax + (y - CY) ** 2)
    th = np.arctan2(ax, -(y - CY))
    e = 0.12
    R = radius(th, z)
    dz = (radius(th, z + e) - radius(th, z - e)) / (2 * e)
    dt = (radius(th + 0.03, z) - radius(th - 0.03, z)) / (0.06 * np.maximum(R, 1))
    d = (r - R) / np.sqrt(1 + np.clip(dz, -4, 4) ** 2 + dt ** 2)
    d = smax(d, ellipsoid(x, y, z, (0, 0.55, 2.2), (7.9, 10.6, 9.3)) - 6 * sstep(6.0, -2.0, z) * sstep(2.0, -2.0, y), 1.0)
    jaw = -10.38 + 0.090 * ax ** 2 + 0.25 * np.maximum(y + 5.0, 0) + 0.30 * np.maximum(y - 0.5, 0)
    return smax(d, ((np.minimum(jaw, -4.0) - z) * 0.85).astype(F), 1.0)


# ---------- 目と口の輪郭線（メッシュ, 色, 動きで共通に使う） ----------
def lid_curves(xl):
    """xl = |x| - EYE_X。上まぶたと下まぶたの縁の高さ。"""
    a, b = LID_A, LID_B
    t = np.clip((xl - a) / (b - a), 0, 1)
    base = -0.43 + 0.40 * t
    up = base + 0.59 * np.abs(np.sin(np.pi * t ** 0.90)) ** 0.82 * (1 + 0.32 * t)
    lo = base - 0.34 * np.abs(np.sin(np.pi * t ** 1.70)) ** 1.20
    return up, lo


def mouth_line(ax):
    s = np.clip(ax / MOUTH_W, 0, 1.4)
    return MOUTH_Z - 0.03 * np.exp(-(ax / 0.35) ** 2) - 0.145 * np.exp(-((ax - 1.95) / 0.55) ** 2)


def lip_borders(ax):
    s = np.clip(ax / MOUTH_W, 0, 1)
    zm = mouth_line(ax)
    z0 = MOUTH_Z - 0.07 * np.exp(-(ax / 0.45) ** 2) + 0.05 * np.exp(-((ax - 1.0) / 0.5) ** 2) + 0.02 * s ** 2
    up = z0 + 0.98 * LOOK['lips']['upper'] * np.clip(1 - s ** 1.55, 0, 1) - 0.11 * np.exp(-(ax / 0.32) ** 2) + 0.05 * np.exp(-((ax - 0.48) / 0.3) ** 2)
    up = np.maximum(up, zm)
    lo = np.minimum(MOUTH_Z - 0.05 - 1.17 * LOOK['lips']['lower'] * np.clip(1 - s ** 2.8, 0, 1) ** 0.85, zm)
    return up, lo


CREASE = lambda t: np.interp(t, [0, .15, .5, .8, 1], [.38, .35, .28, .37, .43]).astype(F)  # 二重の線の, まつ毛の生え際からの高さ


def crease_z(xl):
    """二重の線の高さ。目尻の先へも, 下がりながら続く。"""
    up, _ = lid_curves(xl); return (up + CREASE(np.clip((xl - LID_A) / (LID_B - LID_A), 0, 1)) - .75 * np.maximum(xl - LID_B, 0)).astype(F)


def crease_w(ax, y, z, w=0.075):
    """二重の線のくぼみの強さ。目を閉じる動きで, くぼみを埋めるのにも使う。"""
    xl = ax - EYE_X
    return sstep(-5.6, -6.2, y) * np.exp(-((z - crease_z(xl)) / w) ** 2) * sstep(-1.55, -0.9, xl) * sstep(1.75, 1.15, xl)


# ---------- 首と肩 ----------
def body_sdf(x, y, z):
    ax = np.abs(x)
    neck = cone(x, y, z, (0, 0.25, -7.0), (0, 2.0, -18.0), 4.2 * LOOK['body']['neck'], 5.2 * LOOK['body']['neck'])
    scm = cone(ax, y, z, (3.6 * LOOK['body']['neck'], 0.6, -7.5), (1.1, -2.2, -18.0), 0.6, 0.45)  # 首の筋
    neck = smin(neck, scm, 1.0)
    trap = cone(ax, y, z, (1.1, 3.4, -15.3 + LOOK['body']['shoulder']), (13.2, 2.6, -19.9 + .5 * LOOK['body']['shoulder']), 1.97, 1.97)
    chest = ellipsoid(ax, y, z, (0, 2.4, -30.0), (16.0, 8.4, 13.6))
    should = ellipsoid(ax, y, z, (14.6, 2.4, -24.2), (4.3, 4.6, 4.8))
    arm = cone(ax, y, z, (15.4, 2.2, -23.4), (17.4, 2.4, -48.0), 4.1, 3.6)
    clav = cone(ax, y, z, (1.6, -3.3, -18.6), (12.0, 0.6, -17.9), 0.15, 0.15)
    body = smin(smin(trap, chest, 2.5), smin(should, arm, 1.5), 2.6)
    if LOOK['cloth']['kind'] != 'tee': body = smin(body, clav, 2.2)  # 鎖骨。服に隠れるときは段になるので付けない
    notch = ellipsoid(ax, y, z, (0, -4.7, -18.0), (0.7, 0.8, 0.8))
    neck = smin(neck, body, 2.85)
    neck = smax(neck, -notch, 1.4)
    return neck


def brow_curve(t):
    """眉頭 0 から眉尻 1 までの, |x|, 中心の高さ, 太さの半分。"""
    b = LOOK['brows']; return 1.18 + LOOK['brows']['span'] * t, np.interp(t, [0, .2, .45, .7, .85, 1], b['z']).astype(F), np.interp(t, [0, .08, .3, .65, .85, 1], b['w']).astype(F)


def jaw_z(a):
    """正面から見た, あごの下の線の高さ (お手本へ動かす前の座標)。"""
    return np.interp(a, [0, 2.2, 4, 5, 5.9, 6.4], [-10.9, -10.4, -8.95, -8.05, -6.2, -4.5]).astype(F)


def beard_mask(a, z):
    """ひげの生える所 (0〜1) と, そのうち口ひげの所。"""
    bu, bl = lip_borders(a)
    nk = LOOK['beard']['neck']; must = sstep(-4.95, -5.25, z) * (z > bu - .05) * sstep(2.9, 2.3, a) * (1 - .6 * np.exp(-(a / .16) ** 2))
    if nk: must = sstep(-4.45, -4.95, z + .26 * np.maximum(a - .6, 0)) * sstep(3.6, 2.4, a) * sstep(-7.5, -6.4, z) * ((z > bu - .02) | (a > MOUTH_W + .12)) * (1 - .25 * np.exp(-(a / .16) ** 2))  # 口角のわきまで下りる口ひげ
    jaw = sstep(.25 + .3 * bool(nk), -.35 - .7 * bool(nk), z - np.interp(a, [0, 1.9, 2.8, 3.6, 5.0, 5.7, 6.1], [-7.95, -7.9, -5.7, -5.6, -4.4, -2.0, -.6])); chin = sstep(-7.7, -8.1, z) * sstep(2.6, 1.8, a)
    soul = .6 * np.exp(-(a / .4) ** 2) * (z < bl - .05) * (z > -8.2)
    k = {'mustache': must, 'chin': np.maximum(chin, soul), 'full': np.maximum(np.maximum(must, jaw), soul)}[LOOK['beard']['zone']]
    dens = np.where(must > .1, 1, np.where(soul > .1, 1, .62)) if nk else 1
    return k * dens * (sstep(-12.6, -10.4, z) * (1 - nk) + nk * (1 - sstep(.2, -.5, z - jaw_z(a)) * (1 - .30 * sstep(5.0, 3.0, a) * sstep(-15.0, -12.8, z))) * (1 - .45 * np.exp(-(((a) / 1.5) ** 2 + ((z + 9.0) / .8) ** 2)))) * ~((z < bu) & (z > bl) & (a < MOUTH_W + .1)), must


def nostril(ax, y, z):
    """小鼻の屋根の下。上のふちはアーチで内側の端が尖り, 下は床が前へせり出して上唇につながる。"""
    q = np.clip((ax - 0.36) / 0.68, 0, 1)
    top = np.where(q < 0.60, -4.33 + 0.36 * np.sin(np.pi / 2 * np.clip(q / 0.60, 0, 1)) ** 1.15, -3.97 - 0.20 * ((q - 0.60) / 0.40) ** 2).astype(F)
    back = (np.interp(z, [-4.80, -4.50, -4.36, -4.27, -4.18, -4.10, -4.00], [-10.6, -9.95, -9.91, -9.89, -9.86, -9.78, -9.55]) - 0.35 * sstep(0.72, 0.42, ax)).astype(F)
    d = smax((z - top) * 0.75, (y - back) * 0.35, 0.04)
    return smax(d, np.maximum(0.36 - ax, ax - 1.04), 0.05)


def ear(d, ax, y, z):
    """耳。軟骨の皿を頭の横に少し開いて付け, ふちの巻き, 内側の山, 穴の前の出っぱり, 耳たぶを足す。"""
    E = LOOK['ears']; k = E['size']; near = (ax > 4.5) & (np.abs(y - 1.2) < 4.2) & (np.abs(z - E['z']) < 4.2 * k)
    if not near.any(): return d
    x_, y_, z_ = ax[near], y[near], z[near]
    # 皿の面の座標: u = 後ろへ, v = 上へ, w = 外へ
    a = np.radians(E['open']); p, q, r = (x_ - 6.05) / k, (y_ - .55) / k, (z_ - E['z']) / k
    u = q * np.cos(a) + p * np.sin(a); w = p * np.cos(a) - q * np.sin(a); v = r
    u = u - .16 * r  # 上が後ろへ倒れる
    wid = np.interp(v, [-3.2, -2.2, -.5, 1.4, 2.6, 3.1], [.55, .95, 1.35, 1.72, 1.45, .8])
    uc = np.interp(v, [-3.2, -2.2, 0, 1.4, 3.1], [.35, .55, 1.15, 1.30, 1.15])
    e = np.sqrt(((u - uc) / wid) ** 2 + (np.maximum(np.abs(v + .05) - 1.2, 0) / 1.95) ** 2 + 1e-6)
    rim = (e - 1) * np.minimum(wid, 1.6)
    plate = smax(rim, np.abs(w - .25 - .20 * e ** 2) - .13, .12)
    helix = np.sqrt((rim + .16) ** 2 + (w - .52) ** 2) - np.interp(v, [-2.4, -1.4, 2, 3], [.05, .15, .20, .20])
    anti = np.sqrt((rim + .62) ** 2 + (w - .42) ** 2) - np.interp(v, [-1.9, -1.2, 1.2, 2.0], [.02, .16, .16, .04])
    lobe = ellipsoid(u, w, v, (.55, .32, -2.45), (.62, .26, .72))
    tragus = ellipsoid(u, w, v, (.02, .30, -.75), (.24, .24, .48))
    n = smin(smin(smin(plate, helix, .14), anti, .16), smin(lobe, tragus, .05), .16)
    n = smax(n, -ellipsoid(u, w, v, (.55, .42, -.70), (.46, .42, .72)), .16)  # 耳の穴のくぼみ
    out = d.copy(); out[near] = smin(d[near], (n * k).astype(F), .28); return out


def neck_w(P):
    """頭と一緒に回る強さ。首で 1 から 0 へなだらかに変わる。"""
    P = np.asarray(P, float); rr = np.hypot(P[:, 0], P[:, 1] - 1.0)
    return sstep(-15.4, -10.6, P[:, 2]) * np.maximum(sstep(7.6, 4.9, rr), sstep(-12.5, -10.5, P[:, 2]))


def turned(Q, w, pose):
    """置いた後の点 Q を, 頭の向き (度) に合わせて回す。w = 点ごとの強さ。scripts/common.py の rot と同じ回し方。"""
    x, y, z = np.radians([pose['pitch'], pose['roll'], pose['yaw']]); c, s = np.cos, np.sin
    R = np.array([[c(z), -s(z), 0], [s(z), c(z), 0], [0, 0, 1]]) @ np.array([[c(y), 0, s(y)], [0, 1, 0], [-s(y), 0, c(y)]]) @ np.array([[1, 0, 0], [0, c(x), -s(x)], [0, s(x), c(x)]]); o = np.array([0, 1.0, -8.5])
    Q = np.asarray(Q, float); return (Q + np.asarray(w)[..., None] * ((Q - o) @ R.T + o - Q)).astype(F)


def is_ear(P):
    """耳の所だけ 1。生え際の色を耳に塗らないために使う。"""
    if not LOOK['ears']: return np.zeros(len(P), F)
    x, y, z = np.asarray(P, F).T; return sstep(.10, .30, skull(x, y, z)) * (np.abs(x) > 5) * (np.abs(z - LOOK['ears']['z']) < 4 * LOOK['ears']['size'])


# ---------- 顔全体 ----------
def sdf(P, slit=True):
    P = np.asarray(P, F)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ax = np.abs(x)
    d = skull(x, y, z)
    front = sstep(-3.0, -6.0, y)

    # 眉の骨, 目のくぼみ, 頬骨, 頬のこけ, 顎先, 口まわり
    m = 0.08 * gauss(ax, z, 2.9, 1.75, 1.7, 0.60)
    m -= 0.52 * gauss(ax, z, 1.85, 0.20, 0.55, 0.80) + 0.38 * gauss(ax, z, 3.3, 0.72, 1.35, 0.42)
    m -= 0.10 * gauss(ax, z, 2.5, -1.35, 0.9, 0.35)
    m += 0.10 * gauss(ax, z, 4.6, -2.2, 1.2, 0.9) + 0.10 * gauss(ax, z, 3.1, -3.2, 1.1, 1.0)
    m -= 0.14 * gauss(ax, z, 4.6, -6.0, 1.0, 1.5)
    m += 0.16 * gauss(ax, z, 0, -9.0, 1.15, 0.70) - 0.12 * gauss(ax, z, 0, -8.12, 1.3, 0.26)
    m += 0.34 * gauss(ax, z, 0, -6.4, 1.6, 1.25)
    m += 0.42 * gauss(ax, z, 0, -5.00, 1.3, 0.50)
    m -= 0.08 * gauss(ax, z, 2.8, -6.8, 0.35, 0.45)
    # ほうれい線はごく浅く
    nl = ax - np.interp(z, [-6.9, -4.0], [2.95, 1.85])
    m -= 0.05 * np.exp(-(nl / 0.28) ** 2) * sstep(-7.4, -6.2, z) * sstep(-3.7, -4.6, z)
    # 人中
    ph = sstep(-5.8, -5.4, z) * sstep(-4.2, -5.2, z)
    m += 0.4 * ph * (0.028 * np.exp(-((ax - 0.42) / 0.20) ** 2) - 0.028 * np.exp(-(ax / 0.30) ** 2))

    # 唇のふくらみ
    zm = mouth_line(ax)
    bu, bl = lip_borders(ax)
    inside = sstep(MOUTH_W + 0.15, MOUTH_W - 0.7, ax)
    tu = np.clip((bu - z) / np.maximum(bu - zm, 0.04), 0, 1) * (z >= zm)
    tl = np.clip((z - bl) / np.maximum(zm - bl, 0.04), 0, 1) * (z < zm)
    pu = np.sqrt(np.clip(1 - (np.clip(tu - 0.24, 0, 1) / 0.76) ** 2, 0, 1)) * sstep(-.25, 0.50, tu)
    pl = np.clip(1 - (np.clip(tl - 0.55, 0, 1) / 0.45) ** 2, 0, 1) * np.sin(np.pi / 2 * np.clip((tl + .02) / 0.85, 0, 1))
    m += inside * (0.32 * pu * (1 + 0.18 * np.exp(-(ax / 0.38) ** 2)) + 0.22 * pl * (1 - 0.10 * np.exp(-(ax / 0.25) ** 2)))
    hz = np.interp(z, [-5.5, -5.2, -4.9, -4.65, -4.4, -4.1, -3.4, -2.8, -1.9, -0.95, 0.0, 0.8, 1.6, 2.4], [0, 0.04, 0.14, 0.30, 0.46, 0.68, 1.72, 1.90, 1.46, 0.86, 0.44, 0.28, 0.12, 0]).astype(F)
    wz = np.interp(z, [-4.6, -4.1, -3.4, -2.6, -1.9, 0.0, 1.6], [0.75, 0.85, 1.10, 0.98, 0.88, 0.72, 0.95]).astype(F)
    m += hz * np.exp(-(ax / wz) ** 2.1)
    d = d - m * front

    # 鼻
    n = ellipsoid(ax, y, z, (0, -10.28, -3.44), (0.82, 0.94, 0.82))
    n = smin(n, ellipsoid(ax, y, z, (0.80, -9.40, -3.78), (0.70, 1.05, 0.66)), 0.80)
    n = smin(n, cone(ax, y, z, (0.28, -9.55, -1.9), (0.88, -9.05, -3.40), 0.24, 0.48), 0.50)
    n = smin(n, cone(ax, y, z, (1.22, -9.45, -4.02), (0.95, -9.60, -4.32), 0.27, 0.20), 0.25)
    n = smin(n, cone(ax, y, z, (0, -10.64, -3.76), (0, -10.26, -4.27), 0.36, 0.27), 0.30)
    d = smin(d, n, 0.62)
    d = smax(d, -nostril(ax, y, z), 0.07)
    # 鼻先と小鼻を分ける斜めのくぼみ
    d += 0.12 * np.exp(-((ax - np.interp(z, [-3.45, -3.0, -2.6], [1.42, 1.12, 0.95])) / 0.20) ** 2) * sstep(-3.65, -3.2, z) * sstep(-2.2, -2.75, z) * sstep(-8.4, -8.7, y)
    # 小鼻の溝
    d += 0.09 * np.exp(-((np.sqrt((ax - 0.90) ** 2 + ((z + 3.86) * 0.95) ** 2) - 0.74) / 0.12) ** 2) * sstep(1.20, 1.45, ax) * (.25 * sstep(-3.1, -3.5, z) + .75 * sstep(-3.55, -4.0, z)) * sstep(-8.4, -8.7, y)

    d += 0.022 * np.exp(-(ax ** 2 + (z + 3.27) ** 2) / 0.24 ** 2) * sstep(-9.5, -10.2, y)  # 鼻先のつやを広げる
    # まぶた
    xl, yl, zl = ax - EYE_X, y - EYE_Y, z - EYE_Z
    lid = ellipsoid(xl, yl, zl, (0, 0, 0), (np.where(xl > 0, 1.56, 1.78), 1.575, 1.55))
    d = smin(d, lid, 0.50 + 1.1 * sstep(.7, 1.6, xl))  # 目尻の外は, 境目が出ないように広くなじませる
    # 二重の線
    up, lo = lid_curves(xl)
    tt = np.clip((xl - LID_A) / (LID_B - LID_A), 0, 1)
    fr = sstep(-5.6, -6.2, y); crease = crease_z(xl)
    d += 0.12 * crease_w(ax, y, z)
    d -= fr * 0.02 * np.exp(-((z - crease - 0.20) / 0.14) ** 2) * sstep(-1.4, -0.7, xl) * sstep(1.9, 1.0, xl)
    d += fr * 0.30 * gauss(xl, z, -1.45, -.25, .32, .30)  # 目頭は奥へ下がる
    zf = np.interp(xl, [-1.4, -1.1, -.7, -.5, 0, .9], [-.72, -.80, -.88, -.97, -1.08, -1.02]).astype(F)
    d += fr * 0.04 * np.exp(-((z - zf) / .10) ** 2) * sstep(-1.45, -1.1, xl) * sstep(1.2, .5, xl)  # 目の下の折れ目
    # 涙袋
    d -= fr * 0.035 * np.exp(-((z - lo + 0.27) / 0.15) ** 2) * sstep(-1.4, -0.6, xl) * sstep(1.5, 0.7, xl)
    # まぶたの間を開ける
    ap = np.maximum(z - up, lo - z) * 0.9
    ap = np.maximum(ap, np.maximum(LID_A - xl, xl - LID_B))
    floor = -(yl + 0.50 - 0.32 * sstep(0.2, 1.5, xl))
    cut = np.maximum(ap, -floor)
    cut = np.maximum(cut, y + 6.1)
    d = smax(d, -cut, 0.055)

    # 口の中と唇の間
    if slit:
        cav = ellipsoid(ax, y, z, (0, -6.5, -6.7), (2.5, 2.55, 1.2))
        sl = np.maximum(np.abs(z - zm) - 0.032, ax - MOUTH_W + 0.02)
        sl = np.maximum(sl, y + 6.5)
        d = smax(d, -np.minimum(cav, sl), 0.03)

    if LOOK['ears']: d = ear(d, ax, y, z)
    neck = body_sdf(x, y, z)
    d = smin(d, neck, 0.8)
    return d.astype(F)


# ---------- タンクトップ ----------
def cloth_edges(x, y, z):
    """衿ぐりと袖ぐりの縁から内側への距離。"""
    nf, nw, p_ = LOOK['cloth']['neck'], LOOK['cloth']['neck_w'], LOOK['cloth']['neck_p']
    ax = np.abs(x)
    k = sstep(1.0, 3.5, y)
    bot, amp = nf * (1 - k) + (nf + 3.7 if nf < -18 else -14.6) * k, (-15.9 - nf) * (1 - k) + 3.2 * k
    u = np.clip(ax / nw, 0, 1.25)
    zn = bot + amp * u ** p_
    e1 = (zn - z) / np.sqrt(1 + (amp * p_ * u ** (p_ - 1) / nw) ** 2)
    q = np.maximum(-17.5 - z, 0)
    e2 = (9.9 + 0.0040 * q ** 2.6 - ax) / np.sqrt(1 + (0.0104 * q ** 1.6) ** 2)
    return e1, e2 if LOOK['cloth']['kind'] == 'tank' else np.full_like(e1, 9.0)


def cloth(P):
    P = np.asarray(P, F); x, y, z = P[:, 0], P[:, 1], P[:, 2]
    e1, e2 = cloth_edges(x, y, z)
    e = smin(e1, e2, 0.15)
    q = np.clip(e / 0.16, 0, 1)
    t = np.sqrt(1 - (1 - q) ** 2) * (0.12 + 0.09 * sstep(1.30, 1.18, e)) - 0.6 * sstep(0.0, -0.35, e)
    return (body_sdf(x, y, z) - t).astype(F)


def build_cloth():
    X = axis([(-27, -11, .2), (-11, -6, .07), (-6, 6, .10), (6, 11, .07), (11, 27, .2)])
    Y = axis([(-11, 4.5, .09), (4.5, 15, .2)] if LOOK['base'] else [(-8, 4.5, .09), (4.5, 12, .2)])
    Z = axis([(-34, -26, .2), (-26, -14, .08), (-14, -12, .2)])
    P, Q = mesh(cloth, X, Y, Z)
    P = relax(cloth, P, Q)
    e1, e2 = cloth_edges(*P.T)
    keep = (np.minimum(e1, e2) > -0.12)[Q].all(1)
    return P, Q[keep]


def close_lips(P):
    """計算のために空けた唇の間を閉じる。"""
    ax = np.abs(P[:, 0]); dz = P[:, 2] - mouth_line(ax)
    w = np.exp(-(np.maximum(np.abs(dz) - 0.03, 0) / 0.22) ** 2) * sstep(-6.4, -7.0, P[:, 1]) * (ax < MOUTH_W + 0.1)
    P = P.copy(); P[:, 2] -= np.sign(dz) * 0.0285 * w
    return P


# ---------- 彫り: 名前の付いた場所を盛る (+) / 削る (-)。look.json の relief に cm で書く ----------
# 名前: (中心の |x|, 高さ z, 横の広がり, 縦の広がり, 傾き 度)
SPOTS = dict(
    forehead=(0, 4.6, 2.6, 1.5, 0), temple=(5.5, 2.4, .9, 1.5, 0), glabella=(0, 1.35, .65, .6, 0), brow=(2.7, 1.55, 1.5, .42, 0), brow_out=(4.5, 1.35, .8, .5, 0),
    socket_in=(1.55, .55, .42, .55, 0), socket_up=(3.2, .95, 1.2, .30, 0), lid_up=(3.1, .55, 1.1, .16, 0), eye_out=(4.7, -.1, .45, .5, 0),
    bag=(3.0, -.85, 1.0, .20, 0), trough=(2.35, -1.30, .95, .24, -28), under_eye=(3.7, -1.55, 1.1, .35, -8),
    cheekbone=(4.7, -2.3, 1.0, .65, 12), cheek=(3.2, -2.9, .9, .8, 0), hollow=(4.6, -5.2, .9, 1.5, -12), jaw=(4.8, -7.8, .9, 1.1, 0), jowl=(3.4, -8.3, .7, .7, 0),
    bridge=(0, -.6, .36, 1.1, 0), bridge_low=(0, -2.2, .42, .7, 0), nose_side=(.95, -1.5, .34, 1.2, -6), above_ala=(1.35, -3.0, .30, .42, -20), ala=(1.38, -3.95, .28, .40, 0), nose_tip=(0, -3.5, .55, .45, 0), tip_side=(.85, -3.05, .20, .38, -18), columella=(0, -4.42, .30, .20, 0),
    philtrum=(0, -5.1, .22, .45, 0), upper_lip=(1.3, -5.2, .9, .4, 0), nasolabial=(2.45, -5.0, .22, 1.2, 28), beside_fold=(3.1, -4.9, .45, 1.1, 28),
    corner=(2.75, -6.65, .30, .35, 0), marionette=(2.75, -7.6, .22, .65, 10), under_lip=(0, -8.05, 1.1, .26, 0), chin=(0, -9.1, 1.0, .65, 0), chin_side=(1.9, -9.0, .6, .6, 0),
    adam=(0, -14.4, .75, .95, 0), tendon=(2.6, -14.5, .45, 2.6, 14), neck_side=(4.6, -13.5, 1.0, 2.0, 0), neck_pit=(0, -17.9, .6, .6, 0))


def bumps(P):
    """場所ごとの盛り上がり (cm)。relief の値は 1 つの数か, [見る人の左, 右]。"""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]; h = np.zeros(len(P), F); fr = sstep(1.5, -2.5, y)
    for n, v in LOOK['relief'].items():
        cx, cz, rx, rz, t = SPOTS[n]; t = np.radians(t); v = v if isinstance(v, list) else [v, v]
        for s, k in ((-1, v[0]), (1, v[1])) if cx else ((1, np.mean(v)),):
            if not k: continue
            u, w = s * x - cx, z - cz; h += (k * np.exp(-.5 * (((u * np.cos(t) + w * np.sin(t)) / rx) ** 2 + ((-u * np.sin(t) + w * np.cos(t)) / rz) ** 2)) * fr).astype(F)
    for cx, cz, rx, rz, k in LOOK['sculpt']: h += (k * np.exp(-.5 * (((x - cx) / rx) ** 2 + ((z - cz) / rz) ** 2)) * fr).astype(F)
    return h


NRM = [None]  # 肌の向きを先に計算してあれば, ここに入れる


def normals(P, e=.18):
    """なめらかにした肌の向き。"""
    if NRM[0] is not None: return NRM[0]
    E = np.eye(3, dtype=F) * e; g = np.stack([sdf(P + E[i], False) - sdf(P - E[i], False) for i in range(3)], 1); return g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-6)


def sculpted(P):
    """肌の点に彫りを加える。"""
    if not (LOOK['relief'] or LOOK['sculpt']): return P
    sh = np.shape(P); P = np.array(P, F).reshape(-1, 3); h = bumps(P); i = np.where(np.abs(h) > 1e-4)[0]
    if len(i): P[i] += h[i][:, None] * normals(P[i])
    return P.reshape(sh)


CAM_Y, CAM_Z, LENS_Y = -84.0, -1.2, -7.4


FLAT = False  # 遠近の無いカメラ (scene.py --views) で撮るときは True


def lens(P):
    """カメラから遠い所ほど大きくする。お手本は遠近の無い絵として測ったので, 85mm のカメラで撮ったときに同じ形に写るようにする。"""
    if FLAT: return np.array(P, F)
    P = np.array(P, F); k = (P[..., 1] - CAM_Y) / (LENS_Y - CAM_Y)
    P[..., 0] *= k; P[..., 2] = CAM_Z + (P[..., 2] - CAM_Z) * k
    return P


def asym(P):
    """自然な左右差。"""
    P = np.array(P, F); x, y, z = P[..., 0], P[..., 1], P[..., 2]
    f = sstep(-4.0, -7.0, y) * LOOK['asym']
    dx = 0.05 * sstep(-1.5, -6.0, z) * sstep(-13, -10, z) * f
    dz = f * (0.045 * np.clip(x / 2.3, -1, 1) * gauss(np.abs(x), z, 0, -6.6, 2.4, 1.3) + 0.05 * gauss(x, z, 3.2, 1.7, 1.8, .55) - 0.03 * gauss(x, z, -3.1, -.2, 1.6, .5))
    P[..., 0] = x + dx; P[..., 2] = z + dz
    return P


def profiled(P):
    """横から見た輪郭を三面図に合わせて前後に動かす (prof.py が warp.json の profile に書いた量)。"""
    d = WARP.get('profile')
    if not d: return P
    Z, dy = np.array(d['z']), np.array(d['dy']); lo = d.get('chin', -10.2); dy = np.where(Z < lo, np.median(dy[(Z > lo - .1) & (Z < lo + .5)]), dy); sh = P.shape; Q = P.reshape(-1, 3).copy(); x, y, z = np.abs(Q[:, 0]), Q[:, 1], Q[:, 2]
    wd = np.interp(z, [-10, -7, -5.2, -4.4, -.6, .5, 1.4, 3, 6], [3.4, 3.4, 2.6, 1.3, 1.0, 1.0, 2.6, 4.0, 5.0])
    Q[:, 1] += np.interp(z, Z, dy) * np.exp(-.5 * (x / wd) ** 2) * sstep(-1.0, -6.0, y) * sstep(-13.5, -11.5, z) * sstep(8.0, 5.0, z); return Q.reshape(sh).astype(F)


def warp(P):
    """画像の顔へ寄せる動き。warp.json の点 (x, z) が d だけ動くように, 間をなめらかにつなぐ。後ろ半分は動かさない。"""
    if not WARP: return P
    P = profiled(P); c, w = np.array(WARP['c'], np.float64), np.array(WARP['w'], np.float64); sh = P.shape; Q = P.reshape(-1, 3); out = np.empty_like(Q)
    for s in range(0, len(Q), 200000):
        q = Q[s:s + 200000]; x, z = q[:, 0].astype(float), q[:, 2].astype(float)
        r = np.sqrt((x[:, None] - c[None, :, 0]) ** 2 + (z[:, None] - c[None, :, 1]) ** 2 + 1); n = len(c)
        d = r @ w[:n] + w[n] + x[:, None] * w[n + 1] + z[:, None] * w[n + 2]
        # 囲みの外 (首から下, 頭の上と後ろ) では消す
        k = sstep(5.0, -1.0, q[:, 1]) * sstep(-17.0, -11.5, z) * sstep(16.0, 11.0, z) * sstep(17.0, 9.0, np.abs(x))
        out[s:s + 200000] = q; out[s:s + 200000, 0] += k * d[:, 0]; out[s:s + 200000, 2] += k * d[:, 1]
    return out.reshape(sh).astype(F)


def eye_round(x, z, D, G):
    """目のまわりだけ, 前後の動きを直す。黒目の幅では平らにし, 目頭と目尻へ向けて丸く奥へ曲げる。まっすぐ傾けると, 黒目が外を向いて, 横から真ん丸に見える。"""
    if not LOOK['eye_round']: return D
    e = (WARP or {}).get('eye'); cx = EYE_X + EYE_DX + (np.mean([-e['L'][0], e['R'][0]]) if e else 0); cz = EYE_Z + EYE_DZ + (np.mean([e['L'][1], e['R'][1]]) if e else 0)
    W = np.exp(-(((x - cx + .1) / 1.75) ** 2) ** 2 - (((z - cz) / .95) ** 2) ** 2) * LOOK['eye_round']; i = np.where(W > 1e-3)[0]
    if not len(i): return D
    at = lambda u: float(G(np.array([[cx + u, cz]]))[0]); m, lo, hi = at(0), at(LID_A), at(LID_B); s = np.clip((hi - lo) / (LID_B - LID_A), -.18, .18); f = .5; u = x[i] - cx  # f = 黒目の半径より少し内側まで平ら
    m = min(m, .5 * (m + min(lo, hi))); E = m + s * u + (hi - m - s * LID_B) * np.clip((u - f) / (LID_B - f), 0, 1.25) ** 2 + (lo - m - s * LID_A) * np.clip((-u - f) / (-LID_A - f), 0, 1.25) ** 2
    D = D.copy(); D[i] = D[i] * (1 - W[i]) + E * W[i]; return D


def deepen(Q):
    """置いた後の点を, カメラとその点を結ぶ線の上で前後に動かす。正面の絵での位置は変わらない。量は depth.py が warp.json の deep に書く。"""
    d = (WARP or {}).get('deep')
    if not d: return Q
    c, w = np.array(d['c']), np.array(d['w']); sh = Q.shape; Q = np.array(Q, np.float64).reshape(-1, 3); k = (Q[:, 1] - CAM_Y) / (LENS_Y - CAM_Y); x, z = Q[:, 0] / k, CAM_Z + (Q[:, 2] - CAM_Z) / k; f = sstep(2.5, -4.5, Q[:, 1]) * sstep(9.0, 6.6, np.abs(x)) * sstep(-13, -10.5, z) * sstep(8.5, 5, z); i = np.where(f > 0)[0]
    for a in range(0, len(i), 200000):
        j = i[a:a + 200000]; q = np.stack([np.abs(x[j]), z[j]], 1); G = lambda v: np.exp(-((v[:, None] - c[None]) ** 2).sum(-1) / (2 * d['r'] ** 2)) @ w; D = eye_round(q[:, 0], q[:, 1], G(q), G); y = Q[j, 1] + D * f[j]; n = (y - CAM_Y) / (LENS_Y - CAM_Y); Q[j] = np.stack([x[j] * n, y, CAM_Z + (z[j] - CAM_Z) * n], 1)
    return Q.reshape(sh).astype(F)


def place(P, face=True): return deepen(place_flat(P, face))


def place_flat(P, face=True):
    """式の座標から, 置く場所へ。face = 肌に付くもの (左右差も付ける)。"""
    Q = lens(warp(asym(sculpted(P)) if face else sculpted(P) if LOOK['base'] else P))
    if LOOK['body']['slope']: a_ = np.abs(Q[..., 0]) - 7.0; Q[..., 2] -= LOOK['body']['slope'] * np.maximum(a_, 0) ** 2 / (np.maximum(a_, 0) + 1.5) * sstep(-10.5, -12.5, Q[..., 2])  # なで肩
    if face and LOOK['chin_drop']:  # あご先の下を, 三面図の横顔の高さまで下げる (cm)
        x_, y_, z_ = Q[..., 0], Q[..., 1], Q[..., 2]; Q = Q.copy(); Q[..., 2] = z_ - (LOOK['chin_drop'] * sstep(-9.5, -10.5, z_ - .07 * np.minimum(x_ ** 2, 12)) * sstep(-13.5, -11.3, z_) * sstep(-3.8, -5.8, y_) * np.exp(-(np.abs(x_) / 3.9) ** 7)).astype(F)
    if not (face and (WARP or LOOK['base'])): return Q
    # まぶたを動かした分で目玉が肌を突き抜けないように, 目玉の前へ押し出す
    P, sh = np.asarray(P, F).reshape(-1, 3), Q.shape; Q = Q.reshape(-1, 3)
    for s, k in ((-1, 'L'), (1, 'R')):
        c0 = np.array([s * (EYE_X + EYE_DX), EYE_Y + BALL_C, EYE_Z + EYE_DZ]); c = c0 + ([WARP['eye'][k][0], 0, WARP['eye'][k][1]] if WARP else 0)
        i = np.where((np.linalg.norm(P - c0, axis=1) > BALL_R + (.03 if EYE_PAD else -.02)) & (P[:, 1] < c0[1]) & (np.linalg.norm(Q - c, axis=1) < BALL_R + EYE_PAD + LID_GAP))[0]
        v = Q[i] - c; Q[i] = c + v / np.linalg.norm(v, axis=1, keepdims=True) * (BALL_R + EYE_PAD + LID_GAP)
    return Q.reshape(sh).astype(F)


def build(fine=0.045):
    X = axis([(-21, -7.6, .24), (-7.6, -4.9, .10), (-4.9, 4.9, fine), (4.9, 7.6, .10), (7.6, 21, .24)])
    if LOOK['ears']: X = axis([(-21, -10, .24), (-10, -5.8, .055), (-5.8, -4.9, .10), (-4.9, 4.9, fine), (4.9, 5.8, .10), (5.8, 10, .055), (10, 21, .24)])
    Y = axis([(-12.2, -7.2, fine), (-7.2, -3.5, .08), (-3.5, 12, .20)])
    if LOOK['ears']: Y = axis([(-12.2, -7.2, fine), (-7.2, -3.5, .08), (-3.5, -.6, .16), (-.6, 4.2, .06), (4.2, 12, .20)])
    Z = axis([(-34, -20, .24), (-20, -11.6, .15), (-11.6, -8.3, .08), (-8.3, 1.6, fine), (1.6, 4, .08), (4, 12.2, .16)])
    P, Q = mesh(sdf, X, Y, Z)
    P = close_lips(relax(sdf, P, Q))
    return P, Q


LID_GAP = .03; EYE_DX, EYE_DZ, EYE_PAD = -.02, .05, .03  # 目玉の中心のずれと, まぶたとのすき間

if LOOK['base']:
    # ---------- 公式の人体モデルを使うとき: 上の式の代わりに, 人体モデルの点と, 人体モデルの肌までの距離の表を使う ----------
    BASE = np.load(os.path.join(os.path.expanduser('~/.cache/image-to-blender/base'), f"base_{LOOK['base']}.npz"))  # setup.sh が作る
    BALL_R, BALL_C = float(BASE['ball'][0]), -.305
    EYE_Y = float(BASE['ball'][1]) - BALL_C
    EYE_DX, EYE_DZ, EYE_PAD = 0.0, 0.0, 0.0; LID_GAP = .085  # 目玉は横に 1.07 倍してあるので, その分も空ける
    _T = {k: BASE[k].astype(F) for k in ('fine', 'wide', 'side')}

    def look_up(G, lo, h, P):
        """格子の表を, 間をなめらかにつないで読む。"""
        q = [np.clip((np.asarray(P[i], F) - F(lo[i])) / F(h), 0, G.shape[i] - 1.001) for i in range(3)]; i = [v.astype(np.int32) for v in q]; f = [v - k for v, k in zip(q, i)]; out = 0
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1): out = out + G[i[0] + a, i[1] + b, i[2] + c] * (f[0] if a else 1 - f[0]) * (f[1] if b else 1 - f[1]) * (f[2] if c else 1 - f[2])
        return out.astype(F)


    def body_sdf(x, y, z): return look_up(_T['wide'], BASE['lo2'], .25, np.broadcast_arrays(x, y, z))


    def sdf(P, slit=True):
        """顔の肌までの距離。眉・ひげ・まつ毛を肌に乗せるときに使う。"""
        P = np.asarray(P, F); return look_up(_T['fine'], BASE['lo1'], .1, P.T)


    def skull(x, y, z):
        """耳を除いた頭の形。髪を沿わせるときに使う。"""
        x, y, z = np.broadcast_arrays(x, y, z); d = body_sdf(x, y, z); y0, y1, z0, z1 = BASE['hole']; n = np.where((np.abs(x) > 5) & (y > y0) & (y < y1) & (z > z0) & (z < z1))[0]
        if len(n): d[n] = np.maximum(d[n], np.abs(x[n]) - side_x(y[n], z[n]))
        return d


    def side_x(y, z): return look_up(_T['side'][..., None].repeat(2, 2), (BASE['sy'][0], BASE['sz'][0], 0), .15, (y, z, np.zeros_like(y)))


    def is_ear(P):
        """耳の所だけ 1。生え際の色を耳に塗らないためと, 耳の大きさを変えるために使う。"""
        P = np.asarray(P, F); x, y, z = P.T; y0, y1, z0, z1 = BASE['hole']; return sstep(.05, .30, np.abs(x) - side_x(y, z)) * (np.abs(x) > 5) * (y > y0) * (y < y1) * (z > z0) * (z < z1)


    def normals(P, e=.25):
        """なめらかにした肌の向き。"""
        if NRM[0] is not None: return NRM[0]
        E = np.eye(3, dtype=F) * e; g = np.stack([body_sdf(*(P + E[i]).T) - body_sdf(*(P - E[i]).T) for i in range(3)], 1); return g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-6)


    def sculpted(P):
        """人体モデルの点に, 彫り・首の太さ・肩の高さ・耳の大きさを加える。毛の点にも同じ動きをかける。"""
        sh = np.shape(P); P = np.array(P, F).reshape(-1, 3); Q = P.copy(); E, B = LOOK['ears'] or {}, LOOK['body']
        i = np.where((P[:, 2] > -20) & (P[:, 1] < 2))[0]; h = bumps(P[i]); k = np.abs(h) > 1e-4; j = i[k]; Q[j] += h[k][:, None] * normals(P[j])
        if E:
            y0, y1, z0, z1 = BASE['hole']; e = is_ear(P); j = np.where(e > 0)[0]; x, y, z = P[j].T; b = side_x(y, z); s = np.sign(x); zc = (z0 + z1) / 2; k = e[j]
            Q[j, 0] += s * (np.abs(x) - b) * (E.get('out', 1) - 1) * k; Q[j, 2] += ((z - zc) * (E.get('size', 1) - 1) + E.get('dz', 0)) * k; Q[j, 1] += (y - y0 - .6) * (E.get('size', 1) - 1) * k
        z = P[:, 2]; k = np.interp(z, [-26, -20, -17.5, -11, -8.5], [1, 1, B['neck_low'] if B.get('neck_low') else B['neck'], B['neck'], 1]).astype(F); Q[:, 0] *= k; Q[:, 1] = 1.5 + (Q[:, 1] - 1.5) * (1 + (k - 1) * .5)
        Q[:, 2] += B['shoulder'] * sstep(-11, -17, z) * (1 - .35 * sstep(6, 16, np.abs(P[:, 0]))); Q[:, 0] += np.sign(P[:, 0]) * B.get('shoulder_w', 0) * sstep(-14, -19, z) * sstep(5, 14, np.abs(P[:, 0]))
        return Q.reshape(sh)


    def neck_w(P):
        """頭と一緒に回る強さ。首で 1 から 0 へなだらかに変わる。"""
        P = np.asarray(P, float); rr = np.hypot(P[:, 0], P[:, 1] - 1.0)
        return sstep(-15.4, -10.6, P[:, 2]) * np.maximum(sstep(7.6, 4.9, rr), sstep(-12.5, -10.5, P[:, 2]))


    def turned(Q, w, pose):
        """置いた後の点 Q を, 頭の向き (度) に合わせて回す。w = 点ごとの強さ。scripts/common.py の rot と同じ回し方。"""
        x, y, z = np.radians([pose['pitch'], pose['roll'], pose['yaw']]); c, s = np.cos, np.sin
        R = np.array([[c(z), -s(z), 0], [s(z), c(z), 0], [0, 0, 1]]) @ np.array([[c(y), 0, s(y)], [0, 1, 0], [-s(y), 0, c(y)]]) @ np.array([[1, 0, 0], [0, c(x), -s(x)], [0, s(x), c(x)]]); o = np.array([0, 1.0, -8.5])
        Q = np.asarray(Q, float); return (Q + np.asarray(w)[..., None] * ((Q - o) @ R.T + o - Q)).astype(F)


    def build():
        """肌の点, 面, くぼみの深さ (0〜1。鼻の穴・口の中・耳の穴で 1 に近い)。"""
        P, Q = BASE['P'], BASE['Q']; N = np.zeros_like(P); n = np.cross(P[Q[:, 2]] - P[Q[:, 0]], P[Q[:, 3]] - P[Q[:, 1]])
        for i in range(4): np.add.at(N, Q[:, i], n)
        N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; f = P[:, 2] > -12.5; d = np.ones(len(P), F); d[f] = np.minimum(sdf(P[f] + N[f] * .35) / .35, sdf(P[f] + N[f] * .7) / .7); return P, Q, np.clip(1 - d, 0, 1).astype(F)


if __name__ == '__main__':
    import sys, time
    t = time.time()
    P, Q = build(float(sys.argv[2]) if len(sys.argv) > 2 else 0.045)
    print('verts', len(P), 'quads', len(Q), 'sec', round(time.time() - t, 1))
    np.savez(sys.argv[1], P=P.astype(F), Q=Q.astype(np.int32))
