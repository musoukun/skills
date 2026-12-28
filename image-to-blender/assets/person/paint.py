"""肌と目の色・ざらつき・凹凸を計算で描く。お手本から写した肌 (photo.py) の下に敷く。"""
import numpy as np
from sdf import spline
from look import LOOK
from head_shape import sstep, gauss, lid_curves, LID_A, LID_B, lip_borders, beard_mask, mouth_line, EYE_X, MOUTH_W, MOUTH_Z, F, crease_z, brow_curve, jaw_z

SPAN, Z0 = (30.0, -17.5) if LOOK['base'] else (26.0, -13.5)  # 画像 1 枚が覆う幅と下端 (cm)


def blur1(m, r=24):
    """ふちをぼかす。"""
    for ax in (0, 1):
        c = np.cumsum(np.pad(m, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)], 'edge'), ax, dtype=np.float64); n = m.shape[ax]
        m = ((np.take(c, range(2 * r + 1, 2 * r + 1 + n), ax) - np.take(c, range(0, n), ax)) / (2 * r + 1)).astype(F)
    return m


def skin_u(P):
    """正面はそのまま x, 横に回る所だけ引き伸ばす。"""
    ax = np.abs(P[:, 0])
    s = np.maximum(P[:, 1] + 6.0, 0) * 0.8 * sstep(3.8, 5.2, ax)
    return np.stack([(P[:, 0] + np.sign(P[:, 0]) * s) / SPAN + 0.5, (P[:, 2] - Z0) / SPAN], 1)


def noise(shape, cells, rng, octaves=4, fall=0.5):
    """なめらかな乱れ。-1..1 くらい。"""
    out = np.zeros(shape, F); amp = 1.0
    for _ in range(octaves):
        cy, cx = [max(2, int(c)) for c in cells]
        g = rng.normal(0, 1, (cy + 3, cx + 3)).astype(F)
        def ax(n, c):
            t = np.linspace(0, c, n, endpoint=False); i = t.astype(int); f = (t - i).astype(F)
            w = np.stack([(1 - f) ** 3, 3 * f ** 3 - 6 * f ** 2 + 4, -3 * f ** 3 + 3 * f ** 2 + 3 * f + 1, f ** 3], 1) / 6
            return i, w
        iy, wy = ax(shape[0], cy); ix, wx = ax(shape[1], cx)
        rows = sum(g[iy + k] * wy[:, k:k + 1] for k in range(4))
        out += amp * sum(rows[:, ix + k] * wx[None, :, k] for k in range(4))
        cells = (cells[0] * 2.1, cells[1] * 2.1); amp *= fall
        if min(cells) > min(shape) / 2: break
    return out / out.std() * 0.5


def freckle_density(x, z):
    ax = np.abs(x)
    d = 0.85 * gauss(ax, z, 3.6, -2.8, 1.6, 1.35) + 1.7 * gauss(ax, z, 0.0, -1.5, 1.2, 0.85) + 0.55 * gauss(ax, z, 1.9, -2.2, 1.0, 0.9)
    d += 0.62 * gauss(ax, z, 0, 4.4, 4.5, 2.4) + 0.28 * gauss(ax, z, 4.0, -5.6, 2.0, 2.2) + 0.15 * gauss(ax, z, 0, -8.8, 2.4, 1.0)
    xl = ax - EYE_X; up, lo = lid_curves(xl)
    d *= 1 - 0.93 * np.exp(-0.5 * ((xl / 1.7) ** 2 + ((z + 0.1) / 0.85) ** 2) ** 2)
    bu, bl = lip_borders(ax)
    d *= ~((z < bu + .12) & (z > bl - .12) & (ax < MOUTH_W + .2))
    return d


def skin(N=4096, seed=4):
    sk = LOOK['skin']
    rng = np.random.default_rng(seed)
    px = N / SPAN
    c = (np.arange(N, dtype=F) + .5) / px
    X, Z = np.meshgrid(c - SPAN / 2, c + Z0)
    A = np.abs(X)
    base = np.array([.640, .345, .240], F)
    col = np.broadcast_to(base, (N, N, 3)).copy()
    n1, n2, n3 = noise((N, N), (7, 7), rng), noise((N, N), (28, 28), rng), noise((N, N), (110, 110), rng, 3)

    def tint(mask, c, k):
        m = np.clip(mask * k, 0, 1)[..., None]
        col[:] = col * (1 - m) + np.array(c, F) * m
    col *= (1 + 0.06 * n1 + 0.06 * n2 + 0.075 * n3)[..., None]
    # 赤み: 鼻, 頬, あご, 小鼻のわき
    red = 0.55 * gauss(A, Z, 0, -3.3, .85, .75) + .50 * gauss(A, Z, 3.7, -2.8, 1.5, 1.15) + .32 * gauss(A, Z, 0, -8.9, 1.3, .7)
    red += .25 * gauss(A, Z, 1.45, -3.95, .28, .45) + .20 * gauss(A, Z, 0, 4.0, 3.2, 1.5)
    tint(red * (1 + .18 * n2 + .3 * n3), (.58, .175, .115), .98 * sk['blush'])
    # 口のまわりと目頭のわきは少し黄色い
    tint(gauss(A, Z, 2.7, -7.2, 1.2, .9) + gauss(A, Z, 1.5, .1, .45, .9), (.58, .33, .19), .35)
    # 目の下とまぶた
    xl = A - EYE_X; up, lo = lid_curves(xl)
    tint(gauss(xl, Z, -.45, -1.05, 1.0, .33) * (1 + .3 * n2), (.38, .235, .225), .62 * sk['under_eye'])
    tint(gauss(xl, Z, 0, .72, 1.45, .42), (.40, .28, .24), .60)
    inx = sstep(LID_A - .14, LID_A + .08, xl) * sstep(LID_B + .20, LID_B - .04, xl)
    rim = np.minimum(np.abs(Z - up), np.abs(Z - lo))
    tint(np.exp(-(rim / .11) ** 2) * inx, (.36, .165, .145), .70)
    ap = (Z < up) & (Z > lo) & (xl > LID_A) & (xl < LID_B)
    tint((ap & (xl < -.8)).astype(F), (.40, .15, .12), .85); tint((ap & (xl >= -.8)).astype(F), (.46, .17, .135), .9)
    tint(np.exp(-((Z - up - .03) / .07) ** 2) * inx * sstep(-1.45, -.4, xl), (.13, .07, .055), .55)  # まつ毛の生え際
    tint(np.exp(-((Z - up - .025) / .062) ** 2) * sstep(-1.05, -.45, xl) * sstep(LID_B + .10, LID_B - .05, xl), (.022, .014, .012), .92)
    tint(np.exp(-((Z - lo + .16) / .16) ** 2) * sstep(-1.0, .3, xl) * sstep(LID_B + .30, LID_B - .1, xl), (.20, .115, .115), .50)
    cr = crease_z(xl); cx = sstep(LID_A - .02, LID_A + .35, xl) * sstep(LID_B + .50, LID_B + .05, xl)
    tint(np.exp(-((Z - cr) / .05) ** 2) * cx, (.16, .072, .050), .72); tint(np.exp(-((Z - cr + .02) / .12) ** 2) * cx, (.34, .19, .14), .35)
    # 小鼻の溝
    ring = np.hypot(A - .90, (Z + 3.86) * .95) - .74
    tint(np.exp(-(ring / .10) ** 2) * sstep(.95, 1.40, A) * sstep(-4.55, -4.25, Z) * (.2 * sstep(-2.95, -3.5, Z) + .8 * sstep(-3.6, -4.1, Z)), (.20, .095, .080), .42)
    zc = np.interp(A, [.90, 1.15, 1.35, 1.52], [-4.57, -4.48, -4.34, -4.10])  # 小鼻の付け根が内側へ回り込む線
    tint(np.exp(-((Z - zc) / .055) ** 2) * sstep(.80, 1.05, A) * sstep(1.58, 1.48, A), (.17, .060, .055), .62)
    tint(np.clip(1.3 * gauss(A, Z, .72, -4.29, .34, .15), 0, 1), (.17, .066, .058), .85)
    # 眉の下地と, 目のくぼみの陰
    bx = np.clip((A - 1.18) / LOOK['brows']['span'], 0, 1); _, bz, bw = brow_curve(bx)
    tint(np.exp(-((Z - bz) / bw) ** 2) * sstep(.95, 1.5, A) * sstep(5.6, 5.0, A), (.19, .145, .125), .46)
    tint(gauss(A, Z, 1.75, .55, .40, .60) + .75 * gauss(xl, Z, 0, up + .16, 1.3, .13) * inx, (.36, .20, .15), .32)
    # 陰: お手本と同じ場所の色を比べて決めた濃さ
    for m, c in ((gauss(A, Z, 1.50, .45, .45, .75), (.80, .74, .70)), (gauss(A, Z, 1.30, -1.4, .34, 1.3), (.93, .92, .91)), (np.exp(-((A - np.interp(Z, [-3.6, -3.0, -2.5, -2.0], [1.45, 1.12, .88, .72])) / .20) ** 2) * sstep(-3.75, -3.4, Z) * sstep(-1.7, -2.2, Z), (.80, .78, .77)), (gauss(A, Z, 0, -1.75, .38, .75), (.89, .74, .68)), (gauss(A, Z, 2.05, -1.35, .55, .28), (.86, .80, .86)), (gauss(A, Z, 2.6, -5.6, 1.3, 2.2), (1.0, .98, .88)), (gauss(xl, Z, -.1, -.95, 1.35, .40), (.66, .57, .59)), (np.exp(-((Z - np.interp(xl, [-1.4, -1.1, -.7, -.5, 0, .9], [-.72, -.80, -.88, -.97, -1.08, -1.02])) / .09) ** 2) * sstep(-1.45, -1.1, xl) * sstep(1.2, .5, xl), (.75, .70, .70)), (np.exp(-((Z - cr - .20) / .17) ** 2) * inx, (.80, .68, .62)),
                 (gauss(xl, Z, -.45, -.60, 1.15, .15), (.56, .46, .48)), (np.clip((Z > up) * (Z < up + .28), 0, 1) * inx, (.76, .66, .66)), (gauss(A, Z, .92, 0, .24, .60), (.50, .50, .54)), (gauss(A, Z, 1.35, .25, .22, .25), (.72, .72, .76)), (gauss(A, Z, .92, -1.7, .24, .85), (.74, .67, .62)), (gauss(A, Z, 0, 2.0, .6, .7), (.86, .77, .72)), (gauss(A, Z, .72, -4.46, .26, .11), (.72, .66, .66)), (gauss(A, Z, 0, -4.95, .75, .40), (.78, .68, .60)), (gauss(A, Z, 0, -7.88, .95, .20), (.66, .64, .64)), (gauss(A, Z, MOUTH_W + .02, MOUTH_Z - .02, .10, .05), (.45, .38, .37)), (gauss(A, Z, 2.80, -6.6, .30, .30), (.86, .80, .76))):
        m = np.clip(m, 0, 1)[..., None] * (sk['shade'] if sk['shade'] is not None else .25 if LOOK['base'] else 1.0); col *= 1 - m * (1 - np.array(c, F))
    # 唇
    wob = .035 * n3 + .02 * n2
    bu, bl = lip_borders(A); zm = mouth_line(A)
    d = np.minimum(bu - Z, Z - bl) + wob
    lip = sstep(-.06, .08, d) * sstep(MOUTH_W + .04, MOUTH_W - .16, A)
    cells = (34, 230)
    wr = noise((N, N), cells, rng, 3, .6)
    lc = np.array([.262, .060, .084], F) * (1 + .12 * n2 + .05 * wr)[..., None]
    lc *= (1 - .45 * np.exp(-((Z - zm) / .11) ** 2))[..., None] * np.where(Z > zm, .64, 1.0)[..., None]
    lc += np.array([.10, .060, .055], F) * (np.exp(-((Z - bu + .05) / .07) ** 2) * sstep(.95, .3, A))[..., None]
    lc += np.array([.10, .055, .05], F) * (np.exp(-((Z - (bl + .55)) / .22) ** 2) * sstep(1.6, .3, A))[..., None]
    k = (lip * .90)[..., None]; col[:] = col * (1 - k) + lc * k
    # そばかす
    fre = np.zeros((N, N), F)
    n = 125000
    fx, fz = rng.uniform(-6.6, 6.6, n), rng.uniform(-10, 7, n)
    keep = rng.random(n) < freckle_density(fx, fz) * .092 * sk['freckles']
    fx, fz = fx[keep], fz[keep]
    G, ok = {}, []  # 近すぎる点は置かない
    for i, (a, b) in enumerate(zip(fx, fz)):
        u, v = int(a // .16), int(b // .16); near = [q for p in (-1, 0, 1) for r in (-1, 0, 1) for q in G.get((u + p, v + r), ())]
        if all((a - p) ** 2 + (b - r) ** 2 > .15 ** 2 for p, r in near) or rng.random() < .06: ok.append(i); G.setdefault((u, v), []).append((a, b))
    fx, fz = fx[ok], fz[ok]
    size = np.clip(rng.lognormal(-2.72, .50, len(fx)) * (1 + .30 * gauss(fx, fz, 0, -1.7, 1.3, .9)), .020, .15)
    dens = np.clip(freckle_density(fx, fz), 0, 1)
    alpha = np.clip(rng.gamma(2.6, .175, len(fx)) * (.55 + .50 * dens), .06, .90)
    warp = noise((512, 512), (120, 120), rng, 2)
    for x0, z0, s, a in zip(fx, fz, size, alpha):
        R = int(s * px * 2.4) + 2; i, j = int((z0 - Z0) * px), int((x0 + SPAN / 2) * px)
        if min(i, j) < R or max(i, j) > N - R - 1: continue
        yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(F) / px
        t = np.arctan2(z0 - 1.5, x0) + rng.normal(0, .75); e = rng.uniform(.50, .95)
        u, v = xx * np.cos(t) + yy * np.sin(t), (-xx * np.sin(t) + yy * np.cos(t)) / e
        q, w = rng.integers(0, 512 - 2 * R - 2, 2) if 2 * R + 2 < 512 else (0, 0)
        r_ = np.hypot(u, v) / s * (1 + .30 * warp[q:q + 2 * R + 1, w:w + 2 * R + 1])
        sl = (slice(i - R, i + R + 1), slice(j - R, j + R + 1))
        fre[sl] = 1 - (1 - fre[sl]) * (1 - a * sstep(1.45, .25, r_))
    soft = np.array([.26, .088, .040], F)
    m = fre[..., None]
    col[:] = col * (1 - m) + (soft * (1 + .15 * n2[..., None])) * m
    # ほくろ
    for x0, z0, s in ((4.35, -5.4, .055), (-3.6, -6.3, .045), (2.0, -8.4, .04), (-1.7, 4.3, .04)) if sk['moles'] else ():
        q = np.exp(-(((X - x0) ** 2 + (Z - z0) ** 2) / s ** 2) ** 2)[..., None] * .85 * min(sk['moles'], 1)
        col[:] = col * (1 - q) + np.array([.10, .045, .03], F) * q
    for mx, mz, mr in sk['mole_at']: tint(np.clip(1.6 * np.exp(-((X - mx) ** 2 + (Z - mz) ** 2) / mr ** 2), 0, 1), (.16, .07, .045), .85)
    if sk['jaw_shade']:  # あごの下の影
        dz = jaw_z(A) - Z; tint(np.clip(sstep(-.5, .9, dz) * np.exp(-np.maximum(dz, 0) / 1.6) * sstep(6.2, 3.2, A), 0, 1), (.10, .055, .035), sk['jaw_shade'])
    # 端は一様な肌色へ
    edge = (sstep(-15.0, -17.0, Z) if LOOK['base'] else sstep(-10.4, -12.6, Z))[..., None]
    col[:] = col * (1 - edge) + np.array([.67, .41, .272], F) * edge

    if LOOK['beard']['n']:  # ひげの根元が肌を暗く見せる分
        b = beard_mask(A, Z)[0] * (1 if LOOK['beard']['neck'] else min(LOOK['beard']['n'] / 30000, 1)) * (.75 + .25 * n3); q = blur1(b, 60); mu = blur1(beard_mask(A, Z)[1] + .8 * np.exp(-(A / .75) ** 2) * (Z < -7.9) * (Z > -8.5), 40); tint(q * (1 - LOOK['beard']['neck']) + LOOK['beard']['neck'] * np.clip(.62 * q + .42 * mu, 0, 1), np.array(LOOK['beard']['color']) + .10, LOOK['beard']['shade'])
    # 画像に合わせた色の倍率
    T = LOOK['tint']; lp = (lip * .9)[..., None]; col *= np.array(T['skin'], F) * (1 - lp) + np.array(T['lips'], F) * lp

    # 凹凸 (cm)
    por = np.zeros((N, N), F); np_ = 95000
    x_, z_ = rng.uniform(-6.6, 6.6, np_), rng.uniform(-10.4, 7.5, np_); a_ = np.abs(x_)
    pd = .28 + .75 * gauss(a_, z_, 0, -2.8, 1.5, 1.2) + .75 * gauss(a_, z_, 2.6, -2.7, 1.3, 1.1) + .35 * gauss(a_, z_, 0, 4.5, 3.5, 1.6) + .35 * gauss(a_, z_, 0, -9, 1.6, .9)
    pd *= 1 - .9 * np.exp(-0.5 * (((a_ - EYE_X) / 1.8) ** 2 + (z_ / .95) ** 2) ** 2)
    bu_, bl_ = lip_borders(a_); pd *= ~((z_ < bu_) & (z_ > bl_) & (a_ < MOUTH_W))
    for x0, z0, d0 in zip(x_, z_, pd):
        if rng.random() > d0: continue
        i, j = int((z0 - Z0) * px), int((x0 + SPAN / 2) * px); s = rng.uniform(.8, 1.75) * (.75 + .4 * min(d0, 1))
        R = 4; yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
        por[i - R:i + R + 1, j - R:j + R + 1] += np.exp(-(xx ** 2 + yy ** 2) / (2 * s * s)) * rng.uniform(.4, 1)
    por = np.clip(por, 0, 1.4)
    fine_n = noise((N, N), (420, 420), rng, 2, .7)
    h = -.0100 * sk['pores'] * por + .0026 * fine_n * (1 - lip) + .0045 * noise((N, N), (75, 75), rng, 2) * (1 - lip)
    h += lip * (.0170 * wr - .014 * np.clip(.35 - np.abs(noise((N, N), (12, 150), rng, 2, .5)), 0, 1) * (Z < zm) + .0015 * fine_n) + .0012 * np.clip(fre, 0, 1)
    # 目の下の細かなしわ
    wr2 = noise((N, N), (260, 42), rng, 2)
    h += .0035 * wr2 * gauss(xl, Z, 0, -.95, 1.3, .35)
    if sk['wrinkles']: h += sk['wrinkles'] * creases(A, X, Z, n2)
    col *= (1 - .20 * sk['pores'] * np.clip(por, 0, 1) * (1 - lip))[..., None]

    # ざらつき
    ro = .47 + sk['rough'] + .035 * n2 + .05 * n3
    ro -= .13 * gauss(A, Z, 0, -2.6, .75, 1.3) + .10 * gauss(A, Z, 0, 4.2, 2.6, 1.5) + .05 * gauss(A, Z, 0, -8.9, .9, .6)
    ro = ro * (1 - lip) + (.45 + .06 * wr + .12 * (Z > zm)) * lip; ro += .10 * gauss(A, Z, 0, -5.35, .5, .25)
    ro = np.where(np.exp(-(rim / .06) ** 2) * inx > .5, .34, ro)
    ro += .35 * np.exp(-((Z - cr) / .10) ** 2) * cx + .16 * gauss(xl, Z, -.5, -.85, .9, .22)  # 二重の溝と目の下の折れ目は光らせない
    e = edge[..., 0]; h = h * (1 - e); ro = ro * (1 - e) + .47 * e
    return np.clip(col, .01, .95), np.clip(ro, .15, .9), h


# 色を合わせる場所: 名前: (|x|, 高さ, 横の広がり, 縦の広がり)。倍率は look.json の tone に書く
TONES = dict(
    inner_corner=(1.35, -.30, .28, .30), nose_wall=(1.30, .45, .40, .60), lid_in=(2.3, .55, .45, .30), lid_mid=(3.2, .85, .60, .25), lid_out=(4.3, .50, .40, .40), brow_under=(3.4, 1.25, .90, .25),
    under_in=(2.1, -.95, .50, .30), under_mid=(3.0, -1.0, .60, .25), under_out=(4.1, -.70, .50, .35), trough=(2.5, -1.7, .80, .35),
    bridge=(0, 0, .50, .90), nose_mid=(0, -1.8, .50, .70), nose_side=(1.0, -1.8, .35, .80), nose_tip=(0, -3.4, .50, .40), ala=(1.35, -3.8, .30, .40), beside_nose=(2.0, -3.4, .40, .70),
    cheek=(3.5, -2.9, .90, .70), cheek_out=(5.1, -2.6, .60, 1.1), hollow=(4.5, -5.0, .80, 1.0), jaw=(4.2, -7.5, .90, .90), mouth_side=(3.0, -6.4, .40, .70),
    philtrum=(0, -5.1, .80, .40), under_lip=(0, -7.95, 1.0, .25), chin=(0, -8.9, 1.1, .60), chin_side=(2.0, -8.7, .70, .60),
    forehead=(0, 4.0, 2.2, 1.4), forehead_side=(3.6, 3.6, 1.2, 1.2), glabella=(0, 1.5, .70, .60), temple=(5.3, 1.2, .60, 1.2))


def toned(col):
    """場所ごとの色の倍率を掛ける。計算し直さずに色だけ変えられる。"""
    if not LOOK['tone']: return col
    N = len(col); c = (np.arange(N, dtype=F) + .5) / N * SPAN; A, Z = np.abs(c - SPAN / 2), c + Z0; L = np.zeros((N, N, 3), F)
    for n, v in LOOK['tone'].items():
        if n == 'all': continue
        a, z, rx, rz = TONES[n]; g = np.outer(np.exp(-.5 * ((Z - z) / rz) ** 2), np.exp(-.5 * ((A - a) / rx) ** 2)).astype(F)
        for i in range(3): L[..., i] += np.log(v[i]) * g
    return np.clip(col * np.exp(L) * np.array(LOOK['tone'].get('all', [1, 1, 1]), F), .004, .95)


def creases(A, X, Z, n2):
    """年齢のしわ (cm, 負がくぼみ)。額の横じわ, 眉間, 目尻, ほうれい線, 口角の下。"""
    h = np.zeros_like(A); w = .10 * n2
    for z0, s in ((3.0, 3.0), (3.9, 3.9), (4.9, 3.3)): h -= .042 * np.exp(-((Z - z0 - .11 * np.cos(X * 1.25 + z0) + .03 * X * np.sin(z0 * 5) - 1.3 * w) / .06) ** 2) * sstep(s + .8, s - .8, A)
    h -= .030 * np.exp(-((A - .55 - .06 * (Z - 1.6) - .4 * w) / .05) ** 2) * sstep(.7, 1.1, Z) * sstep(2.7, 2.1, Z)
    for a0 in (-.45, -.12, .20, .52):
        u, v = A - 4.75, Z - .05; d = u * np.sin(a0) - v * np.cos(a0); r = np.hypot(u, v)
        h -= .024 * np.exp(-((d + .3 * w) / .035) ** 2) * sstep(.05, .35, u) * sstep(1.7, 1.0, r)
    nl = A - spline([-7.8, -6.6, -5.4, -4.4, -3.6], np.array([3.0, 2.95, 2.65, 2.15, 1.75]), Z.ravel()).reshape(Z.shape).astype(F)
    h -= .034 * np.exp(-((nl - .9 * w) / .17) ** 2) * sstep(-7.6, -6.8, Z) * sstep(-3.7, -4.3, Z)
    return h - .035 * np.exp(-((A - 2.75 - .10 * (Z + 7.6) - .4 * w) / .08) ** 2) * sstep(-8.9, -8.3, Z) * sstep(-6.8, -7.3, Z)


def eye(N=1536, seed=9):
    """正面から見た目玉の色。範囲は半径 1.25cm。"""
    rng = np.random.default_rng(seed)
    c = ((np.arange(N, dtype=F) + .5) / N * 2 - 1) * 1.25
    X, Z = np.meshgrid(c, c); r = np.hypot(X, Z); th = np.arctan2(Z, X)
    n1 = noise((N, N), (9, 9), rng); n2 = noise((N, N), (60, 60), rng)
    # 白目
    col = np.broadcast_to(np.array([.31, .270, .285], F) * np.array(LOOK['tint']['sclera'], F), (N, N, 3)).copy() * (1 + .03 * n1)[..., None]
    pink = sstep(.90, 1.25, np.abs(X))[..., None] * .34
    col = col * (1 - pink) + np.array([.66, .43, .38], F) * pink
    vein = np.zeros((N, N), F)
    for _ in range(46):
        a = rng.choice([0, np.pi]) + rng.normal(0, .55); rr = 1.24; w = rng.uniform(.004, .010); st = rng.uniform(.25, .7)
        while rr > .72 and st > .03:
            i, j = int((rr * np.sin(a) / 2.5 + .5) * N), int((rr * np.cos(a) / 2.5 + .5) * N)
            R = 5; yy, xx = np.mgrid[-R:R + 1, -R:R + 1] * 2.5 / N
            sl = (slice(max(i - R, 0), i + R + 1), slice(max(j - R, 0), j + R + 1))
            g = np.exp(-(xx ** 2 + yy ** 2) / (2 * w * w)) * st
            if vein[sl].shape == g.shape: vein[sl] = np.maximum(vein[sl], g)
            rr -= .004; a += rng.normal(0, .012); st *= .992
    col = col * (1 - .6 * vein[..., None]) + np.array([.55, .12, .09], F) * .6 * vein[..., None]
    # 虹彩の繊維
    M = 2048; pol = np.zeros((256, M), F)
    for cells, amp in (((3, 120), .4), ((6, 300), .7), ((14, 560), .7)):
        g = noise((256, M), cells, rng, 1); f = sstep(0, 160, np.arange(M)); g = g * f + np.roll(g, M // 2, 1) * (1 - f); pol += amp * g
    ri = np.clip((r - .155) / (.54 - .155), 0, .999)
    wig = th + .06 * np.sin(ri * 5 + n1 * 2)
    fib = pol[(ri * 255).astype(int), ((wig / (2 * np.pi) + .5) % 1 * (M - 1)).astype(int)]
    ir = np.array([.050, .058, .064], F) * (1 + .34 * np.clip(fib, -1.2, 1.6))[..., None]
    light = np.exp(-((ri - .42) / .24) ** 2)[..., None]
    ir = ir * (1 + .30 * light)
    amber = (sstep(.34, .10, ri + .06 * fib) * .55)[..., None]
    ir = ir * (1 - amber) + np.array([.075, .066, .045], F) * (1 + .5 * fib)[..., None] * amber
    ir *= (1 - .86 * sstep(.74, 1.0, ri + .05 * n2))[..., None]
    ir = ir * np.array(LOOK['tint']['iris'], F)
    pup = sstep(.176 * LOOK['pupil'], .150 * LOOK['pupil'], r + .004 * n2)[..., None]
    ir = ir * (1 - pup) + .002 * pup
    k = sstep(.549, .488, r + .008 * n1)[..., None]
    col = col * (1 - k) + ir * k
    halo = (np.exp(-((r - .549) / .05) ** 2) * .5)[..., None]
    col = col * (1 - halo) + np.array([.14, .15, .17], F) * halo
    col *= (1 - .70 * sstep(.10, .58, Z))[..., None] * (1 - .30 * sstep(.75, 1.25, np.abs(X)))[..., None]
    return np.clip(col, .001, .9)


if __name__ == '__main__':
    import sys, time, os
    t = time.time(); out = sys.argv[1]
    c, r, h = skin(); np.savez(os.path.join(out, 'skin.npz'), c=c.astype(np.float16), r=r.astype(np.float16), h=h.astype(F)); print('skin', round(time.time() - t, 1))
    np.save(os.path.join(out, 'eye.npy'), eye().astype(F)); print('all', round(time.time() - t, 1))
