"""距離の式 (SDF) で形を書き, メッシュにするための部品。人物にも物にも使う。
式は「点 (n,3) を渡すと面までの距離 (中が負) を返す関数」にそろえる。"""
import numpy as np

F = np.float32


# ---------- 小さな部品 ----------
def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def gauss(x, z, cx, cz, sx, sz):
    return np.exp(-0.5 * (((x - cx) / sx) ** 2 + ((z - cz) / sz) ** 2))


def ellipsoid(x, y, z, c, r):
    px, py, pz = (x - c[0]) / r[0], (y - c[1]) / r[1], (z - c[2]) / r[2]
    k0 = np.sqrt(px * px + py * py + pz * pz) + 1e-6
    k1 = np.sqrt((px / r[0]) ** 2 + (py / r[1]) ** 2 + (pz / r[2]) ** 2) + 1e-6
    return k0 * (k0 - 1) / k1


def cone(x, y, z, a, b, ra, rb):
    ax, ay, az = a
    dx, dy, dz = b[0] - ax, b[1] - ay, b[2] - az
    t = np.clip(((x - ax) * dx + (y - ay) * dy + (z - az) * dz) / (dx * dx + dy * dy + dz * dz), 0, 1)
    return np.sqrt((x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2 + (z - az - t * dz) ** 2) - (ra + (rb - ra) * t)


def spline(xs, ys, q):
    """自然 3 次スプライン。ys は (n, ...)。"""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    n = len(xs)
    h = np.diff(xs)
    A = np.eye(n)
    rhs = np.zeros_like(ys)
    for i in range(1, n - 1):
        A[i, i - 1:i + 2] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        rhs[i] = 6 * ((ys[i + 1] - ys[i]) / h[i] - (ys[i] - ys[i - 1]) / h[i - 1])
    m = np.linalg.solve(A, rhs.reshape(n, -1)).reshape(ys.shape)
    q = np.clip(np.asarray(q, float), xs[0], xs[-1])
    i = np.clip(np.searchsorted(xs, q) - 1, 0, n - 2)
    e = (slice(None),) + (None,) * (ys.ndim - 1)
    a, b, hh = (xs[i + 1] - q)[e], (q - xs[i])[e], h[i][e]
    return (m[i] * a ** 3 + m[i + 1] * b ** 3) / (6 * hh) + (ys[i] / hh - m[i] * hh / 6) * a + (ys[i + 1] / hh - m[i + 1] * hh / 6) * b


# ---------- 等値面をメッシュにする ----------
def axis(parts):
    out = [parts[0][0]]
    for a, b, h in parts:
        n = max(1, int(round((b - a) / h)))
        out += list(np.linspace(a, b, n + 1)[1:])
    return np.array(out, F)


def mesh(fn, X, Y, Z, thr=1.0, step=6):
    nx, ny, nz = len(X), len(Y), len(Z)
    cx, cy, cz = [np.unique(np.r_[np.arange(0, n, step), n - 1]) for n in (nx, ny, nz)]
    G = np.stack(np.meshgrid(X[cx], Y[cy], Z[cz], indexing='ij'), -1).reshape(-1, 3)
    c = fn(G).reshape(len(cx), len(cy), len(cz))
    act = np.zeros([s - 1 for s in c.shape], bool)
    lo = np.full(act.shape, 1e9, F); hi = -lo
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                s = c[i:i + act.shape[0], j:j + act.shape[1], k:k + act.shape[2]]
                lo = np.minimum(lo, s); hi = np.maximum(hi, s)
    act = (lo < thr) & (hi > -thr)
    V = np.full((nx, ny, nz), np.nan, F)
    need = np.zeros((nx, ny, nz), bool)
    for i, j, k in np.argwhere(act):
        need[cx[i]:cx[i + 1] + 1, cy[j]:cy[j + 1] + 1, cz[k]:cz[k + 1] + 1] = True
    I = np.argwhere(need)
    out = np.empty(len(I), F)
    for s in range(0, len(I), 2000000):
        q = I[s:s + 2000000]
        out[s:s + 2000000] = fn(np.stack([X[q[:, 0]], Y[q[:, 1]], Z[q[:, 2]]], 1))
    V[need] = out
    neg = V < 0
    ok = ~np.isnan(V)
    cnt = np.zeros((nx - 1, ny - 1, nz - 1), np.int8); vo = np.ones_like(cnt, bool)
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                sl = (slice(i, nx - 1 + i), slice(j, ny - 1 + j), slice(k, nz - 1 + k))
                cnt += neg[sl]; vo &= ok[sl]
    cell = (cnt > 0) & (cnt < 8) & vo
    C = np.argwhere(cell)
    idx = np.full(cell.shape, -1, np.int64); idx[cell] = np.arange(len(C))
    ax_ = [X, Y, Z]
    acc = np.zeros((len(C), 3)); w = np.zeros(len(C))
    for a in range(3):
        b, c_ = [(1, 2), (0, 2), (0, 1)][a]
        for u in (0, 1):
            for v in (0, 1):
                p = C.copy(); p[:, b] += u; p[:, c_] += v
                q = p.copy(); q[:, a] += 1
                va, vb = V[tuple(p.T)], V[tuple(q.T)]
                m = (va < 0) != (vb < 0)
                t = np.where(m, va / np.where(m, va - vb, 1), 0)
                pos = np.stack([ax_[i][p[:, i]] for i in range(3)], 1).astype(float)
                pos[:, a] += t * (ax_[a][q[:, a]] - ax_[a][p[:, a]])
                acc[m] += pos[m]; w[m] += 1
    P = acc / w[:, None]
    faces = []
    for a in range(3):
        b, c_ = [(1, 2), (2, 0), (0, 1)][a]
        sh = [nx, ny, nz]
        lo_ = [slice(1, s - 1) for s in sh]; lo_[a] = slice(0, sh[a] - 1)
        hi_ = list(lo_); hi_[a] = slice(1, sh[a])
        s0, s1 = neg[tuple(lo_)], neg[tuple(hi_)]
        E = np.argwhere((s0 != s1) & ok[tuple(lo_)] & ok[tuple(hi_)])
        flip = s0[tuple(E.T)]
        E = E + np.array([l.start for l in lo_])
        q = []
        for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
            e = E.copy(); e[:, b] -= u; e[:, c_] -= v
            q.append(idx[tuple(e.T)])
        q = np.stack(q, 1)
        q[~flip] = q[~flip][:, ::-1]
        faces.append(q[(q >= 0).all(1)])
    return P, np.concatenate(faces)


def grad(fn, P, e=0.01):
    P = np.asarray(P, F)
    g = np.stack([fn(P + np.eye(3, dtype=F)[i] * e) - fn(P - np.eye(3, dtype=F)[i] * e) for i in range(3)], 1) / (2 * e)
    return g


def relax(fn, P, Q, it=3):
    """隣の点の平均へ寄せてから面の上に戻す。四角形の並びを整える。"""
    n = len(P)
    a = np.concatenate([Q[:, i] for i in range(4)] + [Q[:, (i + 1) % 4] for i in range(4)])
    b = np.concatenate([Q[:, (i + 1) % 4] for i in range(4)] + [Q[:, i] for i in range(4)])
    deg = np.bincount(a, minlength=n)
    for _ in range(it):
        avg = np.stack([np.bincount(a, P[b, i], n) for i in range(3)], 1) / np.maximum(deg, 1)[:, None]
        P = P + 0.5 * (avg - P)
        g = grad(fn, P); gg = (g * g).sum(1) + 1e-3
        s = fn(P) / gg
        P = P - np.clip(s, -0.05, 0.05)[:, None] * g
    return P


# ---------- 物を作るときの形 ----------
def revolve(x, y, z, prof, cx=0, cy=0, soft=.025):
    """縦の軸のまわりに回した形 (つぼ, コップ, 皿)。prof = [[高さ, 半径], ...] 下から上へ。soft = 点と点の間の角をならす幅 (全体の高さに対する割合。角を残すなら 0)。"""
    h, r = np.array(prof, float).T; h = h + np.arange(len(h)) * 1e-5  # 同じ高さの点が続いてもよいように
    if soft:
        g = np.linspace(h[0], h[-1], 401); v = np.interp(g, h, r); k = np.exp(-.5 * (np.arange(-60, 61) / (soft * 400)) ** 2); k /= k.sum()
        h, r = g, np.convolve(np.r_[2 * v[0] - v[60:0:-1], v, 2 * v[-1] - v[-2:-62:-1]], k, 'valid')
    q = np.hypot(x - cx, y - cy); R = np.interp(z, h, r); s = np.gradient(r, h); k = np.sqrt(1 + np.clip(np.interp(z, h, s), -6, 6) ** 2)
    return np.maximum((q - R) / k, np.maximum(h[0] - z, z - h[-1])).astype(F)


def tube(x, y, z, pts, rad, k=0.0):
    """曲がった管 (取っ手, 注ぎ口, 枝, 脚)。pts = 通る点, rad = 点ごとの太さ (半径)。"""
    n = len(pts); t = np.linspace(0, n - 1, max(24, n * 8)); P = spline(np.arange(n), np.array(pts, float), t); R = np.interp(t, np.arange(n), np.broadcast_to(rad, (n,))); d = None
    for i in range(len(t) - 1):
        c = cone(x, y, z, P[i], P[i + 1], R[i], R[i + 1]); d = c if d is None else np.minimum(d, c)
    return d.astype(F)


def box(x, y, z, c, half, r=0.0):
    """角の丸い箱。half = 中心からの半分の大きさ, r = 角の丸み。"""
    q = [np.abs(v - m) - h + r for v, m, h in zip((x, y, z), c, half)]
    return (np.sqrt(sum(np.maximum(v, 0) ** 2 for v in q)) + np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0) - r).astype(F)


def slab(x, y, z, poly, y0, y1, r=0.0):
    """正面から見た輪郭 (x, z の多角形) を奥行き方向にのばした板。trace.py の outline をそのまま使える。"""
    p = np.array(poly, float); d = np.full(len(x), 1e9); s = np.ones(len(x)); b = np.roll(p, 1, 0)
    for (ax, az), (bx, bz) in zip(p, b):
        ex, ez, wx, wz = bx - ax, bz - az, x - ax, z - az; t = np.clip((wx * ex + wz * ez) / (ex * ex + ez * ez + 1e-12), 0, 1)
        d = np.minimum(d, (wx - ex * t) ** 2 + (wz - ez * t) ** 2); c1, c2, c3 = z >= az, z < bz, ex * wz > ez * wx
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return smax((s * np.sqrt(d)).astype(F), np.maximum(y0 - y, y - y1).astype(F), max(r, 1e-3))


def build(fn, lo, hi, fine):
    """式 fn(x, y, z) を, 箱 lo〜hi の中で fine cm の細かさのメッシュにする。"""
    f = lambda P: fn(*np.asarray(P, F).T).astype(F); A = [axis([(a - 3 * fine, b + 3 * fine, fine)]) for a, b in zip(lo, hi)]
    P, Q = mesh(f, *A); return relax(f, P, Q), Q
