"""髪・前髪・差し色・眉・まつ毛の毛を 1 本ずつ作る。単位 cm。戻り値は (本数, 点の数, 3)。"""
import numpy as np
from look import LOOK
from sdf import grad
from head_shape import skull, sdf, body_sdf, smax, sstep, ellipsoid, lid_curves, LID_A, LID_B, lip_borders, beard_mask, brow_curve, MOUTH_W, EYE_X, EYE_Y, EYE_Z, F

ST = LOOK['hair']; SGN = -1.0 if ST['mirror'] else 1.0  # 計算は「前髪が見る人の左」で行い, mirror のときは最後に左右を返す
flip = lambda tab: None if not tab else sorted([[SGN * x, z] for x, z in tab])
PART_X, TIP_Z, CROWN = SGN * ST['part_x'], ST['tip_z'], ST['flow'] in ('crown', 'short')
FRINGE, CLEAR = flip(ST['fringe']), flip(ST['clear'])
FULL = bool(FRINGE) and FRINGE[-1][0] > 2.5   # 額の端から端まである前髪
BOB = ST['tweaks'] == 'bob'
EZ, EF, EB = ST['EZ'], ST['EF'], ST['EB']
EL, ER = (ST['ER'], ST['EL']) if ST['mirror'] else (ST['EL'], ST['ER'])


def env(x, y, z):
    """髪の外側の輪郭。"""
    t = lambda c: np.interp(z, EZ, c).astype(F)
    w = np.where(x > 0, t(ER), t(EL)); yc = y - 1.0; dep = np.where(yc > 0, t(EB), t(EF))
    k = np.sqrt((x / w) ** 2 + (yc / dep) ** 2) + 1e-6
    r = np.hypot(x, yc)
    e = r * (1 - 1 / k) + np.maximum(z - 12.6, 0) + np.maximum(EZ[0] - z, 0) * 0.3
    if CROWN: return np.minimum(e, skull(x, y, z) - .35)  # 短い髪: 測った外形をそのまま使い, 地肌より必ず外に置く
    # 右前は頭の上に薄く乗る。前へふくらむのは左の前髪
    th = np.interp(z, [-8, -5, -3, 0, 3, 6.6, 10, 12], [4.2, 3.2, 2.9, 1.6, .65, .50, .45, .6]) + 3.5 * sstep(.2, 4.0, y) + (3.0 * (1 if FULL else sstep(2.6, 0.2, x)) if FRINGE else 0)
    sk = skull(x, y, z) - th.astype(F)
    if TIP_Z < -11: sk = sk - 60 * sstep(-6.5, -11, z)  # 肩より下では頭からの距離を使わない
    return smax(e, sk, 1.2)


def core(x, y, z):
    """内側の面。耳から下で首へすぼまないように, 輪郭を縮めた面でつなぐ。"""
    s = skull(x, y, z) - 0.10
    c = env(x / np.where(x > 0, .62, .70), (y - 1.0) / .72 + 1.0, z) * .7
    k = sstep(1.0, -3.0, z)
    return s * (1 - k) + np.minimum(s, c) * k


def surf(P, lam):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    return (1 - lam) * core(x, y, z) + lam * env(x, y, z)


def sgrad(P, lam, e=0.05, mag=False):
    g = np.stack([surf(P + np.eye(3, dtype=F)[i] * e, lam) - surf(P - np.eye(3, dtype=F)[i] * e, lam) for i in range(3)], 1) / (2 * e)
    m = np.linalg.norm(g, axis=1, keepdims=True) + 1e-6
    return (g / m, m[:, 0]) if mag else g / m


def on_env(P, lam, it=30):
    """点を髪の面の上へ動かす。"""
    lam = np.full(len(P), lam, F)
    for _ in range(it):
        N, m = sgrad(P, lam, mag=True); P = P - (np.clip(surf(P, lam) / np.maximum(m, .6), -.8, .8) * .6)[:, None] * N
    return P.astype(F)


def azim(P):
    return np.degrees(np.arctan2(np.abs(P[:, 0]), -(P[:, 1] - 0.6)))


def hairline(a):
    return np.interp(a, *zip(*ST['hairline']))


def on_scalp(P):
    """髪の生える所の内側へ入っている深さ (cm)。"""
    import scalp
    if scalp.D: return scalp.dist(P)
    d = P[:, 2] - hairline(azim(P)); g = ST.get('part_gap')
    if g:  # 分け目の地肌: [[高さ, 幅の半分], …]
        t = np.array(sorted(g), float).T; w = np.interp(P[:, 2], t[0], t[1]); d = np.where((P[:, 1] < 1) & (w > 0), np.minimum(d, (np.abs(P[:, 0] - part_x(P[:, 1])) - w) * 1.5 + .1), d)
    return d


def roots(n, rng):
    out = []
    while sum(map(len, out)) < n:
        v = rng.normal(size=(n * 3, 3)); v /= np.linalg.norm(v, axis=1, keepdims=True)
        P = (np.array([0, .6, 2.5]) + v * 9).astype(F)
        z0 = np.zeros(len(P), F)
        for _ in range(8):
            P = P - (skull(P[:, 0], P[:, 1], P[:, 2]))[:, None] * sgrad(P, z0) * 0.9
        ok = on_scalp(P) > rng.normal(0, .12, len(P)) - rng.exponential(ST['edge'], len(P)) + ST['edge'] - .16 + .1
        out.append(P[ok])
    return np.concatenate(out)[:n]


def unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def part_x(y):
    k = .25 if ST.get('part_gap') else 1.0; return PART_X + k * (0.12 * np.sin(y * 1.7) + 0.07 * np.sin(y * 4.3))


def simulate(R, rng, npt=64, ds=0.55):
    """根元 R から, 分け目で流れを決めて, 頭と輪郭の間の面に沿って下ろす。"""
    if CROWN: return simulate_short(R, rng, npt, ds)
    n = len(R); px = part_x(R[:, 1])
    side = np.where(R[:, 0] > px, 1.0, -1.0); clean = (side > 0) | (not FRINGE)  # clean = 前髪にならず横へ流れる側
    q = np.stack([px, np.clip(R[:, 1], -8.4, 1.5), R[:, 2]], 1)
    away = R - q; away[:, 2] = 0
    dpart = np.linalg.norm(away, axis=1)
    back = sstep(-1.0, 3.0, R[:, 1])
    d = unit(away) + np.stack([side * 0.9, np.where(clean, 0.30, 0.0), np.full(n, 0.25)], 1) * (1 - back)[:, None]
    fw = sstep(-2.0, -5.0, R[:, 1]) * ((side < 0) | FULL) * bool(FRINGE)  # 前髪
    drop = sstep(9.0, 7.0, R[:, 2])
    fd = np.stack([.02 * R[:, 0] if FULL else -.55 * sstep(1.0, -2.0, R[:, 0]) - .45 * sstep(6.8, 9.5, R[:, 2]), -0.75 - 0.25 * drop, -.10 - 0.50 * drop], 1)
    d = unit(d * (1 - fw)[:, None] + fd * fw[:, None])
    lam1 = np.clip(1.12 - dpart / 11.0, 0.12, 1) * np.where(R[:, 2] < 2, 0.6, 1) * rng.beta(4.5, 1.2, n) * 1.12
    lam1 = np.clip(np.where(fw > .5, rng.beta(2.2, 1.3, n), lam1), 0.03, 1.0)
    # 右の生え際の毛は内側を通して, ほおと外の髪の間を埋める
    inn = clean * sstep(3.5, .3, R[:, 2] - hairline(azim(R))) * sstep(95, 80, azim(R))
    lam1 = lam1 * (1 - inn) + rng.uniform(0, .10, n) * inn
    kf = sstep(34, 14, azim(R)) * bool(ST.get('inner'))  # 額の真ん中の生え際は, 下へ垂らさず横へ流す
    d = unit(d * (1 - inn)[:, None] + np.stack([(.38 + 1.3 * kf) * side, np.full(n, .10) + .1 * kf, -1.0 + 1.15 * kf], 1) * inn[:, None])  # 生え際は輪郭に沿って斜め下へ
    P = R.astype(F).copy(); path = [P]
    spread = rng.uniform(0, 10, n)
    for i in range(1, npt):
        t = i * ds
        z = P[:, 2]
        lam = lam1 * sstep(0, np.where(clean, 1.0, 2.2), np.full(n, t)) * (1 - 0.45 * fw * sstep(6.0, -1.0, z) * sstep(-7.5, -4.0, P[:, 0]))
        lam = lam.astype(F)
        d = unit(d + np.array([0, 0, -1.0]) * np.where(fw > .5, 0.050, 0.15)[:, None])
        d = unit(d + np.array([-1.0, 0, 0]) * (.26 * (not FULL) * fw * sstep(5.2, 3.0, z) * sstep(-3.5, -1.5, P[:, 0]))[:, None])  # 眉の上で左へ流れる
        N, m = sgrad(P, lam, mag=True)
        d = unit(d - (d * N).sum(1, keepdims=True) * N)
        Pn = P + d * ds
        for _ in range(2):
            N, m = sgrad(Pn, lam, mag=True)
            Pn = Pn - np.clip(surf(Pn, lam) / np.maximum(m, .6), -.5, .5)[:, None] * N * 0.8
        # 生え際より前へは出さない（お手本を横から測った線）
        a = azim(Pn); am = np.interp(Pn[:, 2], [-9.5, -2.5, 0, 2.8, 6.4], ST.get('front_az') or [40, 62, 64, 56, 41]) + spread
        am = np.where(fw > .5, np.interp(Pn[:, 2], [-9.5, -5, -1, 3], [38, 43, 42, 32]) + spread * .7, am)  # 左は前髪からほおの横へそのまま流れる
        push = np.clip(am - a, 0, 60) * np.where(fw > .5, sstep(4.0, -3.0, Pn[:, 2]) * sstep(-3.5, -5.5, Pn[:, 0]) * .45, sstep(7.5, 5.5, Pn[:, 2])) * 0.35
        an = np.radians(a + push); rr = np.hypot(Pn[:, 0], Pn[:, 1] - 0.6)
        s = np.where(Pn[:, 0] >= 0, 1, -1)
        Pn = np.stack([s * rr * np.sin(an), 0.6 - rr * np.cos(an), Pn[:, 2]], 1).astype(F)
        d = unit(d * .35 + unit(Pn - P) * .65)
        P = Pn; path.append(P)
    return np.stack(path, 1)


def simulate_short(R, rng, npt, ds):
    """短い髪: つむじから放射状に出し, 額の上だけ front_dir へ向ける。"""
    n = len(R); C0 = np.array([.8, 3.0]); a = np.zeros((n, 3)); a[:, :2] = R[:, :2] - C0; a = unit(a)
    front = sstep(-1.0, -6.0, R[:, 1]) * sstep(2.5, 6.0, R[:, 2]); fd = np.array(ST['front_dir'], float) * [SGN, 1, 1]
    d = unit(a + np.array([0, 0, .30]) + rng.normal(0, .12, (n, 3))); d = unit(d * (1 - front)[:, None] + unit(fd[None])[0] * front[:, None])
    d = unit(d + rng.normal(0, 1, (n, 3)) * (ST['mess'] * (.15 + .85 * sstep(5.0, 8.0, R[:, 2])))[:, None])  # 束ごとに向きを変える
    lam1 = (rng.beta(2.0, 1.2, n) * 1.05).astype(F); P = R.astype(F).copy(); path = [P]; h = ds * .35
    for i in range(1, npt):
        lam = (lam1 * sstep(0, 1.6, np.full(n, i * h))).astype(F)
        d = unit(d + np.array([0, 0, -1.0]) * .035); N, m = sgrad(P, lam, mag=True); d = unit(d - .8 * (d * N).sum(1, keepdims=True) * N); Pn = P + d * h
        N, m = sgrad(Pn, lam, mag=True); Pn = Pn - np.clip(surf(Pn, lam) / np.maximum(m, .6), -.25, .25)[:, None] * N * .7
        d = unit(d * .4 + unit(Pn - P) * .6); P = Pn.astype(F); path.append(P)
    return np.stack(path, 1)


def max_len(R):
    """毛の長さの上限。頭の上は len_top, 耳のまわりは len_side。"""
    return ST['len_side'] + (ST['len_top'] - ST['len_side']) * sstep(3.0, 7.5, R[:, 2])


def end_height(path, jl):
    """毛先の高さ。顔の前に来る毛は眉のあたりで, 横は段を付けて, ほかはあごの下で終わる。"""
    if not FRINGE: return TIP_Z + .12 * jl, np.zeros(len(path))
    n = len(path); k = (path[:, :, 2] <= 2.2).argmax(1); xi, yi = path[np.arange(n), k, 0], path[np.arange(n), k, 1]
    f = (yi < -3.5) * (xi < (6.6 if FULL else 3.5)) * 1.0
    e = np.interp(xi, [p[0] for p in FRINGE], [p[1] for p in FRINGE]) + 0.35 * jl * sstep(-6.8, -5, xi)
    return np.where(f > 0, np.minimum(e, 2.9), TIP_Z) + 0.12 * jl * (1 - f), f


def cut(path, end, npt, maxlen=None):
    """end の高さで切り、等しい間隔に並べ直す。"""
    n, m, _ = path.shape
    below = path[:, :, 2] <= end[:, None]
    below[:, -1] = True; below[:, 0] = False
    k = below.argmax(1)
    z1 = path[np.arange(n), k, 2]; z0 = path[np.arange(n), k - 1, 2]
    f = np.clip((z0 - end) / np.maximum(z0 - z1, 1e-4), 0.05, 1)
    L = (k - 1 + f)
    if maxlen is not None:  # 長さの上限で切る
        q = np.cumsum(np.linalg.norm(np.diff(path, axis=1), axis=-1), 1); L = np.minimum(L, np.maximum((q < maxlen[:, None]).sum(1), 1.5))
    s = np.linspace(0, 1, npt)[None] * L[:, None]
    return sample(path, s)


def sample(path, s):
    n, m, _ = path.shape
    i = np.clip(s.astype(int), 0, m - 2); fr = (s - i)[..., None]
    r = np.arange(n)[:, None]
    p0, p1, p2, p3 = path[r, np.maximum(i - 1, 0)], path[r, i], path[r, i + 1], path[r, np.minimum(i + 2, m - 1)]
    return 0.5 * (2 * p1 + (p2 - p0) * fr + (2 * p0 - 5 * p1 + 4 * p2 - p3) * fr ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * fr ** 3)


def split(P):
    """分け目の左右を混ぜないための印。額の端から端までの前髪では, 前の毛は分けない。"""
    return ((P[:, 0] > part_x(P[:, 1])) & (P[:, 1] < 2) & ~(FULL & (P[:, 1] < -2.5)))[:, None] * (0.0 if CROWN else 60.0)


def knn(A, B, k, chunk=2000):
    I = np.empty((len(A), k), int); D = np.empty((len(A), k))
    for s in range(0, len(A), chunk):
        d = ((A[s:s + chunk, None] - B[None]) ** 2).sum(-1); i = np.argpartition(d, k, 1)[:, :k]; dd = np.take_along_axis(d, i, 1)
        o = dd.argsort(1); I[s:s + chunk] = np.take_along_axis(i, o, 1); D[s:s + chunk] = np.take_along_axis(dd, o, 1)
    return I, np.sqrt(D)


def follow(C, G, path):
    """近くの 3 本の芯の毛を混ぜて, 根元 C から始まる流れを作る。"""
    key = lambda P: np.concatenate([P, split(P)], 1).astype(F)
    I, D = knn(key(C), key(G), 3); w = 1 / (D + .08) ** 2; w = (w / w.sum(1, keepdims=True)).astype(F)
    out = np.zeros((len(C),) + path.shape[1:], F)
    fade = (1 - sstep(0, .55, np.linspace(0, 1, path.shape[1])))[None, :, None] * .6 + .4
    for j in range(3): out += w[:, j, None, None] * (path[I[:, j]] + (C - G[I[:, j]])[:, None] * fade)
    return out


def waves(n, m, rng, amp, lo, hi):
    t = np.linspace(0, 1, m)[None, :, None]
    return amp * sstep(.05, .7, t) * np.sin(6.28 * rng.uniform(lo, hi, (n, 1, 3)) * t + rng.uniform(0, 6.28, (n, 1, 3)))


def bob_tweaks(P, li, si, nlock, rng):
    """あご丈ボブの手直し: 前髪のすき間, 横の毛の S 字, 毛先の内巻き。"""
    n = len(P)
    x3 = P[np.arange(n), np.abs(P[:, :, 2] - 3.0).argmin(1), 0]
    mv = (P[:, 0, 1] < -3) * (x3 < -1.1) * sstep(-4.1, -1.1, x3)
    P[..., 0] -= .6 * mv[:, None] * sstep(4.6, 2.6, P[..., 2])
    # 左の横の毛: こめかみから外へ流れてから戻る, ゆるい S 字
    z_ = P[..., 2]; g = (P[:, :1, 0] < part_x(P[:, :1, 1])) * sstep(-3.5, -5.5, P[..., 0]) * sstep(3.0, -1.0, P[..., 1])
    lk = li[si][:, None]; am = (rng.uniform(.5, 1.0, nlock) * (rng.random(nlock) < 0.7))[lk]; ph = rng.uniform(0, 6.28, nlock)[lk]; wl = rng.uniform(5.5, 8.5, nlock)[lk]
    s_ = g * (4.0 * am * sstep(4.0, -3.5, z_) * sstep(-10.5, -6.0, z_) + 0.3 * sstep(4.5, 1.0, z_) * np.sin(6.28 * z_ / wl + ph))
    s_ = np.minimum(s_, .3 * np.maximum(np.interp(z_, EZ, EL) + P[..., 0], 0)); P[..., 0] -= s_; P[..., 1] += .45 * s_
    # 横の髪: 束ごとに前後へゆるく波打たせる
    a_ = np.abs(P[..., 0]); wb = sstep(3.5, 6.5, a_) * sstep(6.5, 0.0, z_) * sstep(-3.5, .5, P[..., 1]) * ST['side_wave']; ph2 = rng.uniform(0, 6.28, nlock)[lk]; wl2 = rng.uniform(7.0, 12.0, nlock)[lk]; am2 = rng.uniform(.25, .75, nlock)[lk]
    P[..., 1] += wb * am2 * np.sin(6.28 * z_ / wl2 + ph2); P[..., 0] += np.sign(P[..., 0]) * wb * .35 * am2 * np.sin(6.28 * z_ / wl2 + ph2 + 1.3)
    # 毛先は首の前へ内巻き
    c = sstep(-6.8, -10.0, P[..., 2]) * (P[..., 0] < -3) * sstep(2.0, -1.0, P[..., 1])
    P[..., 0] += 1.7 * c; P[..., 1] -= .5 * c
    return P


def bend(B, R, most=.7):
    """束を, お手本の髪に見える毛の向きへ曲げる。動かす量は most (cm) までにして, 髪型の形は保つ。"""
    import scalp
    if not scalp.M_: return B
    n, m, _ = B.shape; Q = B.astype(F)
    for _ in range(2):
        a = scalp.views(Q.reshape(-1, 3))[0]; tv, c = scalp.flow_at(a); tv, c = tv.reshape(n, m, 2), c.reshape(n, m); D = np.diff(Q, axis=1); L = np.linalg.norm(D[..., [0, 2]], axis=-1); t = tv[:, :-1]
        t = t * np.where((t * D[..., [0, 2]]).sum(-1) < 0, -1, 1)[..., None]; k = (np.clip(c[:, :-1] * 1.3, 0, 1) * sstep(.5, -2.0, Q[:, :-1, 1]) * ST['follow'])[..., None]; E = D.copy(); E[..., [0, 2]] = D[..., [0, 2]] * (1 - k) + t * L[..., None] * k
        V = np.concatenate([Q[:, :1], Q[:, :1] + np.cumsum(E, 1)], 1); o = V - B; r = np.linalg.norm(o, axis=-1, keepdims=True) + 1e-6; Q = (B + o / r * most * np.tanh(r / most)).astype(F)
        for _ in range(2): Q[:, 1:-1] = .5 * Q[:, 1:-1] + .25 * (Q[:, :-2] + Q[:, 2:])
    return Q


def curtain(P, rng):
    """顔の両わきの髪を, お手本の内側の線 (inner) まで前へ寄せる。根元は動かさず, 顔に埋まる所は肌の外へ出す。"""
    T = np.array(sorted(ST['inner']), float).T; n = len(P); q = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=-1), 1)], 1)
    dep = (.12 + rng.gamma(1.6, .22, n))[:, None].astype(F)
    for s, col in ((-1, 1), (1, 2)):
        own = np.where((P[:, 0, 0] > part_x(P[:, 0, 1])) == (s > 0))[0]; A = P[own]; u, y, z = s * A[..., 0], A[..., 1], A[..., 2]; zs = np.arange(-24, 7.1, .5); cur = np.full(len(zs), np.nan)
        for i, h in enumerate(zs):
            m = (np.abs(z - h) < .4) & (y < 0) & (u > 1)
            if m.sum() > 200: cur[i] = np.percentile(u[m], 4)
        g = np.isfinite(cur); cur = np.interp(zs, zs[g], cur[g]); d = np.clip(cur - np.interp(zs, T[0], T[col]), 0, 3.5); d = np.convolve(np.pad(d, 2, 'edge'), np.ones(5) / 5, 'valid'); print('内側の線の差 cm', s, d.round(1)[::4].tolist())
        w = np.clip(1 - (u - np.interp(z, zs, cur)) / 5, 0, 1) * sstep(3, -.5, y) * sstep(.2, 3.5, q[own]); A[..., 0] -= s * np.interp(z, zs, d) * w
        for _ in range(5):
            f = A.reshape(-1, 3); b = np.where((w.reshape(-1) > .02) & (f[:, 2] < 7))[0]; dd = sdf(f[b].astype(F)); e = np.repeat(dep[own], P.shape[1], 1).reshape(-1)[b]; h = dd < e; b = b[h]; g_ = grad(sdf, f[b].astype(F)); f[b] += ((e - dd)[h][:, None] * unit(g_)).clip(-.6, .6); A = f.reshape(A.shape)
        A[:, 1:-1] = .5 * A[:, 1:-1] + .25 * (A[:, :-2] + A[:, 2:]); P[own] = A
    return P


def head_hair(nguide=2400, nlock=520, nsub=6500, npt=30):
    """芯の流れ → 大きい束 → 小さい束 → 1 本。どれも自分の長さで切ってから束ねるので, 短い前髪も毛先が細くまとまる。"""
    n, seed = ST['n'], ST['seed']; rng = np.random.default_rng(seed); wv, fl = ST['wave'] * (.25 if CROWN else 1), ST['fly'] * (.4 if CROWN else 1)
    if CROWN: nlock, nsub, npt = 1500, 9000, 16
    if TIP_Z < -13: npt = 44
    G = roots(nguide, rng); path = simulate(G, rng, npt=max(64, int((14 - TIP_Z) / .4) if not CROWN else 64))
    LR, SR, C = roots(nlock, rng), roots(nsub, rng), roots(n, rng)
    if FRINGE and not CROWN: x = roots(60000, rng); x = x[((x[:, 0] < part_x(x[:, 1])) | FULL) & (x[:, 1] < -3.5) & (np.abs(x[:, 0]) < 6)][:min(9000, n // 10)]; C[:len(x)] = x  # 前髪は濃く
    side = lambda P: np.concatenate([P, split(P)], 1).astype(F)
    t = np.linspace(0, 1, npt)[None, :, None]
    jl = rng.normal(0, 1, nlock)
    li = knn(side(SR + rng.normal(0, .15, SR.shape)), side(LR), 2)[0][:, 0]
    si = knn(side(C + rng.normal(0, .06, C.shape)), side(SR), 2)[0][:, 0]
    L = follow(LR, G, path); eL, fL = end_height(L, jl); L = cut(L.astype(F), eL, npt, max_len(LR))
    calm = (.22 + .78 * sstep(3.5, 7.5, np.concatenate([LR[:, 2], SR[:, 2]])))[:, None, None] if CROWN else np.ones((nlock + nsub, 1, 1))  # 短い髪の横と後ろは寝かせる
    L = L + calm[:nlock] * wv * waves(nlock, npt, rng, (rng.gamma(3, .40, nlock) * np.where(fL > .5, .45, 1))[:, None, None], .5, 1.5) * np.array([1, 1, .35])
    B = follow(SR, G, path); eB, fB = end_height(B, jl[li] + rng.normal(0, .55, nsub)); B = cut(B.astype(F), eB, npt, max_len(SR))
    st = (rng.uniform(.65, 1.0, nlock)[li] * (np.abs(eB - eL[li]) < np.where(fB > .5, 1.0, 3.5)))[:, None, None]
    B = B + (.45 * sstep(.05, .5, t) + .55 * sstep(.4, 1, t)) * st * (L[li] - B)
    B = B + calm[nlock:] * wv * waves(nsub, npt, rng, (rng.gamma(2, .115, nsub) * np.where(fB > .5, .5, 1))[:, None, None], .6, 2.0)
    B = bend(B, SR, ST.get('bend') or .7)
    P = cut(follow(C, G, path).astype(F), eB[si], npt, max_len(C))
    loose = rng.random(n) < .06
    k = np.where(loose, rng.uniform(.0, .5, n), rng.uniform(.84, .99, n))[:, None, None]
    P = P + (.55 * sstep(.0, .35, t) + .45 * sstep(.5, 1, t)) * k * (B[si] - P)
    P = P + waves(n, npt, rng, np.where(loose, rng.gamma(2, .11 * (.4 if CROWN else 1), n), rng.gamma(2, .013, n))[:, None, None], .5, 1.8)
    sh = np.linalg.norm(np.diff(P, axis=1), axis=-1).sum(1) < 13
    for _ in range(25): P[sh, 1:-1] = .5 * P[sh, 1:-1] + .25 * (P[sh, :-2] + P[sh, 2:])
    if BOB: P = bob_tweaks(P, li, si, nlock, rng)
    c_ = ST['curl']
    if c_['r']:  # 巻き毛: 小さい束ごとに同じらせんを描く
        q = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=-1), 1)], 1); ph = rng.uniform(0, 6.28, nsub)[si][:, None] + rng.normal(0, .25, (n, 1)); w = 6.28 * q / (c_['pitch'] * rng.uniform(.75, 1.3, nsub)[si][:, None]) + ph
        r_ = c_['r'] * sstep(0, 3 * c_['r'], q) * rng.uniform(.7, 1.2, nsub)[si][:, None]; P[..., 0] += r_ * np.cos(w); P[..., 1] += r_ * np.sin(w) - .5 * r_; P[..., 2] += .5 * r_ * np.sin(w)
    if TIP_Z < -11:  # 長い髪: 肩と胸に埋まらないように外へ出す
        sw = ST.get('s_wave')
        if sw:  # 横から下の大きな S 字: [振れ幅, 1 周の長さ, 始まる高さ]
            lk = li[si]; sg = np.where(P[:, 0, 0] > part_x(P[:, 0, 1]), 1, -1); ph = (sg * .9 + rng.normal(0, .9, nlock)[lk] + rng.normal(0, .25, nsub)[si])[:, None]; wl = (sw[1] * rng.uniform(.8, 1.25, nlock)[lk])[:, None]
            am = (sw[0] * rng.uniform(.5, 1.3, nlock)[lk])[:, None] * sstep(sw[2], sw[2] - 7, P[..., 2]); th = 6.28 * P[..., 2] / wl + ph; P[..., 0] += am * np.sin(th); P[..., 1] += .7 * am * np.cos(th); P[..., 2] += .25 * am * np.sin(th + .8)
        if ST.get('inner'): P = curtain(P, rng)
        inn_, sd_ = ST.get('inner'), np.where(P[:, 0, 0] > part_x(P[:, 0, 1]), 1, -1)[:, None]; ji = (rng.gamma(1.5, .45, nsub)[si] + rng.gamma(1.5, .12, n))[:, None]
        for _ in range(4):
            if inn_:  # 首の前にかかる毛を, お手本の内側の線 [高さ, 左, 右] より外へ出す
                iz, il, ir = np.array(sorted(inn_), float).T; w_ = np.where(sd_ > 0, np.interp(P[..., 2], iz, ir), np.interp(P[..., 2], iz, il)) * sstep(-7.5, -9.5, P[..., 2]); u_ = P[..., 0] * sd_; m_ = (w_ > .3) & (u_ < w_ + 1.5) & (P[..., 1] < 2)
                P[..., 0] = np.where(m_, sd_ * np.maximum(u_, w_ + ji * np.clip((w_ + 1.5 - u_) / 3, 0, 1)), P[..., 0])
            q = P.reshape(-1, 3); b = np.where((q[:, 2] < -9) & (np.abs(q[:, 1]) < 14))[0]; dd = body_sdf(*q[b].T); h = dd < .75; b = b[h]; q[b] += (.75 - dd[h])[:, None] * unit(grad(lambda a: body_sdf(*a.T), q[b])); P = q.reshape(P.shape)
    # 毛の長さを少しずつ変えて, 毛先を切りそろえた線にしない
    ln = 1 - np.abs(rng.normal(0, .035 * ST['ragged'], n)) * rng.choice([1, 1, 1, 4], n)
    P = sample(P.astype(F), t[..., 0] * (npt - 1.001) * ln[:, None])
    if BOB: P[..., 0] -= .85 * sstep(-1.5, -7, P[..., 2]) * sstep(6, 9.5, P[..., 0])  # 右下のふくらみを抑える
    # 飛び毛: 1 本ずつ外へ弧を描く
    fly = np.where((rng.random(n) < .040) & ((not CROWN) | (P[:, 0, 2] > 6.5)))[0]; q = len(fly)
    o = unit(P[fly, -8] - np.array([0, 1, 2.0])) * rng.gamma(2, .42 * fl, (q, 1))
    o = o * np.clip(np.linalg.norm(np.diff(P[fly], axis=1), axis=-1).sum(1) / 20, 0, 1)[:, None] ** 2
    P[fly] += np.sin(np.pi * np.clip(t * rng.uniform(.5, 1.0, (q, 1, 1)), 0, 1)) * o[:, None] + waves(q, npt, rng, rng.gamma(2, .26, (q, 1, 1)) * np.clip(np.linalg.norm(np.diff(P[fly], axis=1), axis=-1).sum(1) / 20, 0, 1)[:, None, None] ** 2, .6, 2.4)
    # 頭の上で立つ短い毛
    top = np.where((P[:, 0, 2] > 8.5) & (P[:, 0, 1] > -5.5) & (rng.random(n) < .05))[0]; q = len(top)
    P[top] = sample(P[top], t[..., 0] * (npt - 1.001) * rng.uniform(.12, .45, (q, 1)))
    o = unit(unit(P[top, 0] - np.array([0, .6, 2.5])) + rng.normal(0, .35, (q, 3)))
    P[top] += (t ** 1.4) * o[:, None] * rng.gamma(2.2, .40 * fl * (.5 if CROWN else 1), (q, 1, 1))
    # 1 本だけ顔の前へ長く垂れた毛は, 目の上で切る
    cl = CLEAR or [[-5.6, -1.0], [-4.6, 1.5], [0, 4.5], [4.6, 1.5], [5.6, -1.0]]
    lim = np.interp(P[..., 0], [p[0] for p in cl], [p[1] for p in cl]) + jl[li][si][:, None] * .35 + rng.normal(0, .18, (n, 1))
    bad = (P[..., 2] < lim) & (P[..., 0] > -5.4) & (P[..., 0] < 5.0) & (P[..., 1] < -6.0); j = np.where(bad.any(1))[0]
    P[j] = sample(P[j], t[..., 0] * np.maximum(bad[j].argmax(1) - 1, 2)[:, None])
    # 下へ垂れすぎた毛は切りそろえる
    low = P[..., 2] < TIP_Z - .3 + rng.normal(0, .15, (n, 1)); j = np.where(low.any(1))[0]
    P[j] = sample(P[j], t[..., 0] * np.maximum(low[j].argmax(1) - .5, 2)[:, None])
    if CROWN:  # 測った外形より外へ飛び出した毛を, 外形のすぐ外まで戻す
        room = (.12 + .5 * sstep(7.5, 10.5, P[:, 0, 2])) * rng.uniform(.3, 1.6, n)
        for _ in range(3):
            q = P.reshape(-1, 3).astype(F); e = env(*q.T) - np.repeat(room, npt); j = np.where(e > 0)[0]
            if len(j): g = np.stack([env(*(q[j] + np.eye(3, dtype=F)[k] * .05).T) - env(*(q[j] - np.eye(3, dtype=F)[k] * .05).T) for k in range(3)], 1); q[j] -= np.clip(e[j], 0, 1.5)[:, None] * unit(g); P = q.reshape(P.shape)
        for _ in range(4): P[:, 1:-1] = .5 * P[:, 1:-1] + .25 * (P[:, :-2] + P[:, 2:])
    P[..., 0] *= SGN
    return P.astype(F)


def streak(n=300, npt=48, seed=5):
    """分け目から横の髪の上を流れる差し色。x はお手本を測った値に固定し, y だけ髪の面に合わせて黒髪にもぐらせる。"""
    rng = np.random.default_rng(seed)
    KZ = np.array([10.2, 9.5, 8.5, 7, 6, 5, 4, 3, 2, 1, 0, -1, -2, -3, -4, -5, -6, -7, -8, -8.8])
    KX = np.array([2.35, 3.05, 3.83, 4.80, 5.27, 5.70, 6.04, 6.48, 7.03, 7.44, 7.86, 8.27, 8.62, 8.88, 9.06, 9.15, 9.16, 8.90, 8.35, 7.70])
    KW = np.array([.10, .17, .20, .19, .17, .17, .17, .15, .14, .15, .16, .18, .19, .17, .13, .11, .08, .06, .05, .04])
    path = (LOOK['streak'] or {}).get('path')
    if path: KZ, KX, KW = np.array(path, float).T; KX = KX * SGN  # [高さ, x, 幅の半分] を上から順に
    top, bot = KZ[0], KZ[-1]
    nl = 9; lock = rng.integers(0, nl, n); t = np.linspace(0, 1, npt)[None]
    out = rng.random(n) < .30  # 芯から離れて黒髪の中を走る毛
    end = np.where(out, rng.uniform(bot + .2, (top + bot) / 2 - 1.7, n), bot + rng.exponential(1.3, n))[:, None]
    z = top + rng.uniform(-.15, .15, (n, 1)) + (end - top) * t
    at = lambda c: np.interp(-z, -KZ, c)
    ph = rng.uniform(0, 6.28, (nl, 2))[lock]; c = np.linspace(-1, 1, nl)[lock][:, None]
    u = c * (.75 + .35 * np.sin(4.2 * t + ph[:, :1])) + .30 * np.sin(6 * t + ph[:, 1:]) + rng.normal(0, .22, (n, 1))
    u = np.where(out[:, None], rng.normal(.25, 1.5, (n, 1)) * (.7 + .5 * np.sin(3 * t + rng.uniform(0, 6.28, (n, 1)))), u)
    def front(x):  # その x と高さで, 髪のいちばん前の y
        a, b = np.full(x.shape, -14, F), np.full(x.shape, 1, F)
        for _ in range(16): y = (a + b) / 2; s = env(x.ravel().astype(F), y.ravel().astype(F), z.ravel().astype(F)).reshape(x.shape) < 0; b = np.where(s, y, b); a = np.where(s, a, y)
        return b
    sl = np.abs(front(at(KX) + .15) - front(at(KX) - .15)) / .3; wd = np.minimum(at(KW), (LOOK['streak'] or {}).get('half', .34) / np.sqrt(1 + sl ** 2))  # 横を向いた面では, 正面で細く見えても実際は太い。面に沿った太さで決める
    wd = np.maximum(wd, .50 * at(KW)); u = np.where(out[:, None], u * wd / at(KW), u); x = at(KX) + wd * u + waves(n, npt, rng, np.where(out, .05, .015)[:, None, None], .6, 2.0)[..., 0]
    # x と z は変えずに, y だけ動かして髪の外側の面に乗せる
    lo, hi = np.full(x.shape, -14, F), np.full(x.shape, 1, F)
    for _ in range(22):
        y = (lo + hi) / 2; s = env(x.ravel().astype(F), y.ravel().astype(F), z.ravel().astype(F)).reshape(x.shape) < 0
        hi = np.where(s, y, hi); lo = np.where(s, lo, y)
    for _ in range(60): hi[:, 1:-1] = .5 * hi[:, 1:-1] + .25 * (hi[:, :-2] + hi[:, 2:])  # 横から見て波打たないように
    P = np.stack([x, hi, z], -1).astype(F)
    dep = rng.normal(.20, .30, nl)[lock][:, None] + rng.normal(0, .18, (n, 1)) + .15 * np.sin(5 * t + ph[:, :1]) + np.where(out, .15, 0)[:, None]
    dep = dep + .60 * sstep(4.0, 1.0, z) - .30 * (1 - sstep(0, .10, t))
    P[..., 1] -= dep; P[..., 0] *= SGN; return P


def on_face(xz, y0=-12.0 - .4 * bool(LOOK['base'])):
    """正面から (x, z) に当たる肌の点。"""
    n = len(xz); y1 = 1.0 if LOOK['base'] else -4.0; lo = np.full(n, y0); hi = np.full(n, y1)
    ys = np.linspace(y0, y1, 96 if LOOK['base'] else 60)
    hit = np.full(n, -7.0); done = np.zeros(n, bool); prev = np.full(n, y0)
    for y in ys:
        P = np.stack([xz[:, 0], np.full(n, y), xz[:, 1]], 1)
        inside = sdf(P) < 0
        new = inside & ~done
        hit[new] = y; lo[new] = prev[new]; hi[new] = y; done |= new; prev[:] = y
    for _ in range(14):
        m = (lo + hi) / 2
        ins = sdf(np.stack([xz[:, 0], m, xz[:, 1]], 1)) < 0
        hi = np.where(ins, m, hi); lo = np.where(ins, lo, m)
    return np.stack([xz[:, 0], (lo + hi) / 2, xz[:, 1]], 1).astype(F)


def brows(npt=8, seed=7):
    out = []; bk = LOOK['brows']; n = bk['n']
    for s in (-1, 1):
        rng = np.random.default_rng(seed + s); n = int(bk['n'] * bk['boost'][s > 0])  # boost = 左の眉, 右の眉の毛の量の倍率
        t = np.clip(rng.beta(1.12, 1.25, n), 0, 1); v = rng.triangular(-1.15, -.05, 1.15, n)
        x, z, w = brow_curve(t)
        z = z + v * w * bk['width']
        R = on_face(np.stack([s * x, z], 1))
        N = unit(grad(sdf, R))
        ang = np.radians(np.interp(t, [0, .12, .22, .35, .5, .7, .85, 1], [100, 73, 66, 42, 17, -10, -24, -36]) - v * 20 + rng.normal(0, 7, n))
        T = np.stack([s * np.cos(ang), np.zeros(n), np.sin(ang)], 1)
        T = unit(T - (T * N).sum(1, keepdims=True) * N)
        L = np.interp(t, [0, .25, .7, 1], [.55, .78, .66, .42]) * rng.uniform(.65, 1.1, n) * bk['length']
        k = np.linspace(0, 1, npt)[None, :, None]
        bend = unit(np.stack([s * np.ones(n), np.zeros(n), -0.35 * np.ones(n)], 1))
        P = R[:, None] + L[:, None, None] * (T[:, None] * k + 0.22 * bend[:, None] * k ** 2) + N[:, None] * (0.10 * k - 0.075 * k ** 2) * 0.8
        out.append(P)
    return np.concatenate(out).astype(F)


def lashes(seed=11, npt=9):
    """上下のまつ毛。戻り値: 位置, 上か下か, 目の左右。"""
    P_, up_, sd_ = [], [], []
    for s in (-1, 1):
        for upper, n in ((True, 230), (False, 120)):
            rng = np.random.default_rng(seed + s + 5 * upper)
            t = np.sort((.16 + .83 * rng.uniform(0, 1, n) ** .72) if upper else rng.uniform(.22, .985, n))
            q = 26 if upper else 19; cl = np.round(t * q + rng.normal(0, .12, n)) / q
            xl = LID_A + (LID_B - LID_A) * t
            up, lo = lid_curves(xl)
            z = up if upper else lo
            y = on_face(np.stack([s * (EYE_X + xl), z + (.05 if upper else -.05)], 1))[:, 1] + .02 if LOOK['base'] else EYE_Y - 1.56 * np.sqrt(np.clip(1 - (xl / np.where(xl > 0, 1.56, 1.78)) ** 2 - (z / 1.55) ** 2, .06, None)) + (.02 if upper else .04)
            R = np.stack([s * (EYE_X + xl), y, EYE_Z + z], 1)
            fan = (cl - 0.42) * 1.15 + (cl - t) * 3 + rng.normal(0, .07, n)
            k = np.linspace(0, 1, npt)[None, :, None]
            if upper:
                L = np.interp(t, [.16, .35, .6, .8, 1], [.20, .46, .74, 1.0, 1.12]) * rng.uniform(.72, 1.08, n)
                d0 = unit(np.stack([s * fan * .8, -np.ones(n), -0.22 * np.ones(n)], 1))
                d1 = np.stack([s * fan * .5, np.full(n, .25), np.interp(t, [0, .5, .8, 1], [1.05, 1.0, .55, .10])], 1)
                P = R[:, None] + L[:, None, None] * (d0[:, None] * k + 0.62 * d1[:, None] * k ** 2.1)
            else:
                L = np.interp(t, [.2, .5, .8, 1], [.22, .40, .50, .46]) * rng.uniform(.5, 1.1, n)
                d0 = unit(np.stack([s * (fan * 1.25 + .12), -np.ones(n), -0.80 * np.ones(n)], 1))
                d1 = np.stack([s * fan * .3, np.full(n, .2), np.full(n, -.35)], 1)
                P = R[:, None] + L[:, None, None] * (d0[:, None] * k + 0.6 * d1[:, None] * k ** 2)
            P = R[:, None] + (P - R[:, None]) * LOOK['lashes']['length']
            yf = on_face(P.reshape(-1, 3)[:, [0, 2]])[:, 1].reshape(P.shape[:2])
            P[..., 1] = np.minimum(P[..., 1], yf - .015 - .06 * k[..., 0])  # 肌に埋まらないように
            P_.append(P); up_.append(np.full(n, upper)); sd_.append(np.full(n, s))
    return np.concatenate(P_).astype(F), np.concatenate(up_), np.concatenate(sd_)


def beard(seed=31, npt=7):
    """ひげ。zone: full = もみあげからあごまで, mustache = 口ひげ, chin = あご。無精ひげは length を .08 前後にする。"""
    b = LOOK['beard']; n = b['n']; rng = np.random.default_rng(seed); m = n * 8
    x, z = rng.uniform(-6.6, 6.6, m), rng.uniform(-11.5 - 3 * b['neck'], -.5, m); a = np.abs(x)
    k, must = beard_mask(a, z)
    i = np.where(rng.random(m) < k)[0][:n]; R = on_face(np.stack([x[i], z[i]], 1)); q = np.abs(sdf(R)) < .03; R, i = R[q], i[q]; n = len(R); N = unit(grad(sdf, R))  # 肌に当たらなかった点は捨てる
    T = np.stack([R[:, 0] * .05 + np.sign(R[:, 0]) * .5 * must[i], np.zeros(n), -np.ones(n)], 1) + rng.normal(0, .28 + .25 * b['neck'], (n, 3)); T[:, 0] += b['neck'] * R[:, 0] * .12 * sstep(-9.5, -11.5, R[:, 2]); T = unit(T - (T * N).sum(1, keepdims=True) * N)
    L = b['length'] * rng.uniform(.4, 1.25, n) * (1 - .25 * must[i]); s = np.linspace(0, 1, npt)[None, :, None]
    return (R[:, None] + L[:, None, None] * (T[:, None] * s * .9 + N[:, None] * (s * .55 - .30 * s ** 2) + rng.normal(0, .10, (n, 1, 3)) * s ** 2)).astype(F)


def fuzz(n=16000, npt=4, seed=21):
    """産毛。"""
    rng = np.random.default_rng(seed)
    x, z = rng.uniform(-6.0, 6.0, n), rng.uniform(-10.2, 5.5, n)
    a = np.abs(x); bu, bl = lip_borders(a); up, lo = lid_curves(a - EYE_X)
    ok = ~((z < bu + .05) & (z > bl - .05) & (a < 2.4)) & ~((np.abs(a - EYE_X) < 1.6) & (z < up + .25) & (z > lo - .2)) & ~((a < 1.5) & (z < -2.2) & (z > -4.7))
    R = on_face(np.stack([x[ok], z[ok]], 1)); R = R[R[:, 1] > -11.5]; n = len(R)
    N = unit(grad(sdf, R)); T = np.stack([R[:, 0] * .12, np.zeros(n), -np.ones(n)], 1) + rng.normal(0, .35, (n, 3))
    T = unit(T - (T * N).sum(1, keepdims=True) * N); k = np.linspace(0, 1, npt)[None, :, None]
    return (R[:, None] + rng.uniform(.10, .30, (n, 1, 1)) * (T[:, None] * k * .9 + N[:, None] * (k * .55 - .25 * k ** 2))).astype(F)


def fade(q):
    """お手本の正面から毛の向きが読める所では, 絵の向きを優先する。"""
    return 1 - .6 * sstep(1.0, -2.5, q[:, 1]) * sstep(5.0, 7.0, q[:, 2])


def part_field(q, R):
    """横分けの髪の, その場所での毛の向き。分け目 part_x より右の毛は右の横へ下り, 左の毛は頭の上を左へ渡ってから下りる。"""
    e = np.eye(3, dtype=F) * .08; N = unit(np.stack([skull(*(q + e[i]).T.astype(F)) - skull(*(q - e[i]).T.astype(F)) for i in range(3)], 1))
    right = R[:, 0] + .9 * sstep(-4.5, -1.5, R[:, 1]) * np.sin(R[:, 1] * 997 + R[:, 2] * 1523) > ST['part_x'] - .10 * np.maximum(R[:, 1], 0); t = sstep(4.0, 8.0, q[:, 2]); back = sstep(2.0, 7.0, q[:, 1])
    up = np.stack([np.where(right, .9, -1.0), .25 + .6 * back, np.where(right, -.5, .15) - .6 * back], 1); dn = np.stack([np.where(right, .1, -.1), np.full(len(q), .38), -np.ones(len(q))], 1)
    d = up * t[:, None] + dn * (1 - t)[:, None]; d = d - (d * N).sum(1, keepdims=True) * N; return unit(d + N * (.10 * t * sstep(0, -3, q[:, 1]))[:, None])


def short_hair(npt=14):
    """短い髪: 横と後ろは寝かせ, 上は小さい束ごとに違う向きへ曲げて, うねりを出す。曲がり方は wave, 向きのばらつきは mess。"""
    n, rng = ST['n'], np.random.default_rng(ST['seed']); nb, ns = 520, 7500
    BR, SR, C = roots(nb, rng), roots(ns, rng), roots(n, rng); bi, si = knn(SR, BR, 1)[0][:, 0], knn(C + rng.normal(0, .05, C.shape), SR, 1)[0][:, 0]
    N = unit(np.stack([skull(*(SR + np.eye(3, dtype=F)[i] * .05).T) - skull(*(SR - np.eye(3, dtype=F)[i] * .05).T) for i in range(3)], 1)); top = sstep(4.5, 8.0, SR[:, 2]); front = sstep(-1.0, -5.5, SR[:, 1]) * top
    a = np.zeros((ns, 3)); a[:, :2] = SR[:, :2] - [-1.0, 3.5]; a = unit(a); fd = unit(np.array(ST['front_dir'], float) * [SGN, 1, 1]); rb = rng.normal(0, 1, (nb, 3))[bi] * .9 + rng.normal(0, 1, (ns, 3)) * .28
    sd = unit(N * .22 + np.array([0, .42, -.85])); tp = unit(a * .7 + N * .75); ft = unit(fd + N * .45); d = sd * (1 - top)[:, None] + (tp * (1 - front)[:, None] + ft * front[:, None]) * top[:, None]; d = unit(unit(d) + rb * (.10 + ST['mess'] * top)[:, None])
    L = (ST['len_side'] + (ST['len_top'] - ST['len_side']) * sstep(4.0, 8.5, SR[:, 2])) * rng.uniform(.72, 1.15, ns) * rng.uniform(.85, 1.1, nb)[bi]; ax = unit(np.cross(d, N) + rng.normal(0, .55, (ns, 3)) * .25 + rng.normal(0, .45, (nb, 3))[bi] * top[:, None]); w = (rng.normal(-1.0, .45, nb)[bi] + rng.normal(0, .18, ns)) * ST['wave'] * (.12 + .88 * top) * (1 - .55 * front)  # 負 = 頭のほうへ曲がる
    h = L / (npt - 1); live = np.ones(ns, bool); g = np.zeros((ns, 3)); path = [g]; m = npt - 1
    import scalp; a0 = scalp.views(SR.astype(F))[0] if scalp.M_ else None; vis = sstep(1.0, -1.5, SR[:, 1]) * sstep(4.0, 6.0, SR[:, 2])
    for i in range(m):
        th = (w / m * (.4 + 1.2 * i / m))[:, None]; d = unit(d * np.cos(th) + np.cross(ax, d) * np.sin(th))
        if scalp.M_:  # お手本の毛の向きへ寄せる
            tv, c = scalp.flow_at(a0 + g[:, [0, 2]]); tv = tv * np.where((tv * (d[:, [0, 2]] + [.15 * SGN, .05])).sum(1) < 0, -1, 1)[:, None]; r_ = np.linalg.norm(d[:, [0, 2]], axis=1).clip(.55, 1); k_ = (vis * np.clip(c * 1.3, 0, 1) * ST['follow'])[:, None]; d = d.copy(); d[:, [0, 2]] = d[:, [0, 2]] * (1 - k_) + tv * r_[:, None] * k_; d = unit(d)
        if ST['part_side'] and scalp.D:  # 横分け: 分け目から左右へ流し, 髪の生える所の外 (額・耳) へ出たら止める
            q = SR + g; D_ = part_field(q, SR); D_ = unit(D_ + (np.exp(-(i / (.42 * m)) ** 2) * sstep(-2.5, -6.0, SR[:, 1]) * sstep(6.5, 8.0, SR[:, 2]))[:, None] * np.array([0, -2.8, .3])); d = unit(d * .45 + D_ * .55) if not i else unit(d * (1 - .45 * fade(q)[:, None]) + D_ * .45 * fade(q)[:, None]); live = live & (scalp.dist(q + d * h[:, None]) > -.06 - .35 * (i < 3)); h = np.where(live, h, h * .02)
        g = g + d * h[:, None]; q = SR + g; e = skull(*q.T.astype(F)) - (.05 + .20 * (i + 1) / m) ; b = np.minimum(e, 0); g = g - b[:, None] * N; path.append(g)
    G = np.stack(path, 1); t = np.linspace(0, 1, npt)[None, :, None]; off = C - SR[si]; k = np.where(rng.random(n) < .10, rng.uniform(.0, .4, n), rng.uniform(.80, 1.0, n))[:, None, None]
    P = C[:, None] + G[si] * rng.uniform(.8, 1.06, (n, 1, 1)) - off[:, None] * k * sstep(.05, .9, t) + waves(n, npt, rng, rng.gamma(2, .022, (n, 1, 1)) * (.4 + .6 * top[si])[:, None, None], .5, 1.6)
    fly = np.where((rng.random(n) < .05 * ST['fly'] / .3) & (C[:, 2] > 3))[0]; P[fly] += rng.normal(0, .35, (len(fly), 1, 3)) * t ** 1.5
    room = (.6 if ST['part_side'] else 1) * (.10 + .45 * sstep(7.0, 10.5, C[:, 2])) * rng.uniform(.0, 1.7, n)
    for _ in range(3):
        q = P.reshape(-1, 3).astype(F); e = env(*q.T) - np.repeat(room, npt); j = np.where(e > 0)[0]
        if len(j): gr = np.stack([env(*(q[j] + np.eye(3, dtype=F)[c] * .05).T) - env(*(q[j] - np.eye(3, dtype=F)[c] * .05).T) for c in range(3)], 1); q[j] -= np.clip(e[j], 0, 1.5)[:, None] * unit(gr); P = q.reshape(P.shape)
    for _ in range(2): P[:, 1:-1] = .5 * P[:, 1:-1] + .25 * (P[:, :-2] + P[:, 2:])
    P[..., 0] *= SGN; return inside(P.astype(F), rng)


def inside(P, rng, loose=.12):
    """お手本の頭の輪郭から飛び出した毛を, その手前で切る。"""
    import scalp
    if not scalp.D: return P
    n, m, _ = P.shape; q = P.reshape(-1, 3); near = np.where((np.abs(q[:, 0]) > 5) & (np.abs(q[:, 2] + 2) < 5))[0]; e = np.zeros(len(q), bool); e[near] = (sdf(q[near]) < .03) & (skull(*q[near].T) > .15); e = e.reshape(n, m)  # 耳の中へ入った毛も切る
    o = e | (scalp.silhouette(q).reshape(n, m) > rng.exponential(loose, (n, 1))); j = np.where(o.any(1))[0]
    P[j] = sample(P[j], np.linspace(0, 1, m)[None] * np.maximum(o[j].argmax(1) - .5, 1.0)[:, None]); return P.astype(F)


def all_hair():
    e = lambda: np.zeros((0, 8, 3), F)
    return ((short_hair() if ST['flow'] == 'short' else head_hair()) if ST['n'] else e(), streak() if LOOK['streak'] else e(), brows() if LOOK['brows']['n'] else e(), *lashes(), fuzz(), beard() if LOOK['beard']['n'] else e())
