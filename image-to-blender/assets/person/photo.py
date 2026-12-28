"""お手本の肌の色と模様を, 3D の顔に写すための画像を作る。
python photo.py init          お手本から肌だけを取り出し, 髪で隠れた所を三面図 (ref/turn_front.png) で埋める → cache/photo.npz
python photo.py match [絵]    撮った絵とお手本の明るさの差で, 写した色を直す (光と陰が二重に付くのを防ぐ)。撮るたびに 2〜3 回くり返す"""
import sys, os, json, subprocess, cv2, numpy as np
import head_shape as hs
from look import LOOK, FRAME, PROJ
F = np.float32; OUT = PROJ + '/cache/photo.npz'
lin = lambda I: np.where(I <= .04045, I / 12.92, ((I + .055) / 1.055) ** 2.4).astype(F)
W = 1560; H = int(round(W * FRAME['h_cm'] / FRAME['w_cm'])); K = W / FRAME['w_cm']; load = lambda p: cv2.resize(cv2.imread(p), (W, H), interpolation=cv2.INTER_CUBIC)
px = lambda p: np.stack([(p[..., 0] - FRAME['cx']) * K + W / 2, H / 2 - (p[..., 1] - FRAME['cz']) * K], -1)


def scr(P):
    q = hs.turned(hs.place(P), hs.neck_w(P), LOOK['pose']); k = (hs.LENS_Y - hs.CAM_Y) / (q[:, 1] - hs.CAM_Y); return px(np.stack([q[:, 0] * k, hs.CAM_Z + (q[:, 2] - hs.CAM_Z) * k], 1))


def eyes(grow=0.0):
    """まぶたの内側 (目玉の見える所)。"""
    import hair; m = np.zeros((H, W), np.uint8); x = np.linspace(hs.LID_A, hs.LID_B, 40); u, l = hs.lid_curves(x)
    for s in (-1, 1): p = np.r_[np.stack([s * (hs.EYE_X + x), u + grow], 1), np.stack([s * (hs.EYE_X + x), l - grow], 1)[::-1]].astype(F); cv2.fillPoly(m, [scr(hair.on_face(p)).round().astype(np.int32)], 255)
    return m


def dark(I, hair, skin):
    """髪らしさを明るさの形で返す (小さいほど髪)。暗い髪と明るい肌なら, 明るさそのもの。白髪・金髪・濃い肌では, 髪の色と肌の色のどちらに近いかを同じ目盛りに直す。"""
    A = cv2.cvtColor(I, cv2.COLOR_BGR2LAB)
    if hair[0] < 75 and skin[0] > 110: return A[..., 0]
    A = A.astype(F)
    w = np.array([1 if abs(hair[0] - skin[0]) > 40 else .35, 1.5, 1.5], F); v = (skin - hair) * w; n = float(v @ v)
    return np.full(A.shape[:2], 160, F) if n < 200 else np.clip(40 + 120 * (((A - hair) * w) @ v) / n, 0, 255).astype(F)  # 髪と肌の色が同じなら, 髪は無いとみなす


def hair_color(I, solid, k):
    """頭のてっぺんのすぐ下の色 = 髪の代表の色。"""
    A = cv2.cvtColor(I, cv2.COLOR_BGR2LAB).astype(F); r = np.where(solid.sum(1) > k)[0][0]; s = slice(r + int(.5 * k), r + int(2 * k)); return np.median(A[s][solid[s]], 0)


_R = []
def refs():
    """お手本の, 髪と肌の代表の色と, 人の輪郭の中。"""
    if not _R:
        I = load(PROJ + '/ref/canvas.png'); fg = cv2.resize(cv2.imread(PROJ + '/ref/mask_canvas.png', 0), (W, H)) > 128; A = cv2.cvtColor(I, cv2.COLOR_BGR2LAB).astype(F); (x0, y0), (x1, y1) = px(np.array([-4., -1.4])).astype(int), px(np.array([4., -4.4])).astype(int)
        _R.extend((hair_color(I, fg, K), np.median(A[y0:y1, x0:x1].reshape(-1, 3), 0), fg)); print('髪の色', _R[0].round(), '肌の色', _R[1].round(), '(LAB)')
    return _R


def plain(): return refs()[0][0] < 75 and refs()[1][0] > 110  # 暗い髪と明るい肌 = 明るさだけで見分けられる


def side_hair(I, solid, k, blur):
    """横顔の絵の髪らしさ。白髪や金髪は, 毛の筋の影で穴があくので, 広めにならす。"""
    return cv2.GaussianBlur(dark(I, hair_color(I, solid, k), refs()[1]), (0, 0), (blur if plain() else .22) * k)


def not_cloth(I):
    """首より下で, 髪より服の色に近い所を外す。"""
    h, s, fg = refs(); A = cv2.cvtColor(I, cv2.COLOR_BGR2LAB).astype(F); z = FRAME['cz'] + (H / 2 - np.arange(H)[:, None]) / K; c = np.median(A[-int(1.0 * K):, int(W * .35):int(W * .65)].reshape(-1, 3), 0); d = lambda v: np.linalg.norm(cv2.GaussianBlur((A - v) * np.array([1, 2.5, 2.5], F), (0, 0), .08 * K), axis=-1)
    return (z > -11.5) | (d(c) > d(h)) if np.abs(c - s).max() >= 30 else np.ones((H, W), bool)


def hairness(I):
    h, s, fg = refs(); L = dark(I, h, s); return L if plain() else np.where(fg, L, 160).astype(F)


def big_dark(I, thr, area):
    """髪のように, 暗くて大きくつながった所。眉・まつ毛・鼻の穴は小さいので残る。"""
    L = hairness(I); d = (cv2.GaussianBlur(L, (0, 0), .04 * K) < thr).astype(np.uint8); h, s, _ = refs(); ch = lambda v: float(np.hypot(v[1] - 128, v[2] - 128))
    if ch(s) - ch(h) > 15:  # あごの下と首の影は, 暗くても肌の色みが残る。髪と肌の色みの中間より濃い所は, 髪にしない (染めた束を巻き込まないように, 首のまわりだけ)
        (x0, y0), (x1, y1) = px(np.array([-6., -5.])).astype(int), px(np.array([6., -30.])).astype(int); y1 = min(y1, H); A = cv2.GaussianBlur(cv2.cvtColor(I, cv2.COLOR_BGR2LAB).astype(F), (0, 0), .08 * K)[y0:y1, x0:x1]
        d[y0:y1, x0:x1] &= (np.hypot(A[..., 1] - 128, A[..., 2] - 128) < (ch(s) + ch(h)) / 2).astype(np.uint8)
    d = cv2.morphologyEx(d, cv2.MORPH_OPEN, np.ones((5, 5))); n, lab, st, _ = cv2.connectedComponentsWithStats(d); up = set(np.unique(lab[:int(px(np.array([0., 3.0]))[1])])); return np.isin(lab, [i for i in range(1, n) if st[i, 4] > area * K * K and i in up])  # 額より上から続くものが髪。あごの下の影は残す


def fill(C, m, lo=1 / 32):
    """m の外を, 近くの色からなめらかに埋める。"""
    a, w = C * m[..., None], m.astype(F); R = np.zeros_like(C); T = np.zeros((H, W), F)
    for s in (.1, .3, .9, 2.7, 6): b, v = cv2.GaussianBlur(a, (0, 0), s * K), cv2.GaussianBlur(w, (0, 0), s * K); k = np.clip(v * 4, 0, 1) * (1 - T); R += (b / np.maximum(v, 1e-6)[..., None]) * k[..., None]; T += k
    return C * m[..., None] + (R / np.maximum(T, 1e-6)[..., None]) * (1 - m[..., None])


def points(p):
    sys.path.insert(0, os.environ['SCRIPTS']); from common import detect
    return next(iter(detect(PROJ + '/out', p).values()))


def init():
    I = load(PROJ + '/ref/canvas.png'); fg = cv2.resize(cv2.imread(PROJ + '/ref/mask_canvas.png', 0), (W, H)) > 128; A = cv2.cvtColor(I, cv2.COLOR_BGR2LAB).astype(F); e = eyes() > 0
    q = A[(np.abs(np.mgrid[0:H, 0:W][1] - px(np.array([0., 0]))[0]) < 4 * K) & fg & ~e]; q = q[q[:, 0] > (110 if (q[:, 0] > 110).mean() > .3 else np.percentile(q[:, 0], 40))]; med = np.median(q, 0)
    skin = fg & (np.abs(A[..., 1] - med[1]) < 26) & (A[..., 2] > 130) | cv2.dilate(e.astype(np.uint8), np.ones((3, 3)), iterations=int(.9 * K / 1)).astype(bool)
    ee = cv2.dilate(cv2.dilate(eyes(), np.ones((3, 3)), iterations=int(.35 * K)), np.ones((1, 3)), iterations=int(.1 * K)) > 0  # 目のまわりは, まつ毛が髪とつながって見えても残す
    bad = big_dark(I, 78, 6) & ~ee | ~fg; bad |= cv2.morphologyEx((~skin).astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9))) > 0; bad = cv2.dilate(bad.astype(np.uint8), np.ones((3, 3)), iterations=int(.10 * K)) > 0 ; bad |= cv2.dilate((~fg).astype(np.uint8), np.ones((3, 3)), iterations=int(.22 * K)) > 0; bad &= ~ee
    J = cv2.inpaint(I, cv2.dilate(eyes(.02), np.ones((3, 3))), 5, cv2.INPAINT_TELEA); C = lin(J[..., ::-1] / 255.); m = cv2.GaussianBlur((~bad).astype(F), (0, 0), .10 * K); m = np.clip(m * 2 - 1, 0, 1)
    t = PROJ + '/ref/turn_front.png'
    if os.path.exists(t):
        T = cv2.imread(t); a, b = points(t), points(PROJ + '/ref/canvas.png'); r = W / cv2.imread(PROJ + '/ref/canvas.png').shape[1]; s, d = [], []
        for n in ('eyeL', 'eyeR', 'nose', 'lipsO', 'contour', 'browL', 'browR'):
            if n in a and n in b and len(a[n]) == len(b[n]): s.append(a[n][:, :2]); d.append(b[n][:, :2] * r)
        s, d = np.concatenate(s), np.concatenate(d); n = len(d); u = d / K; M = np.sqrt(((u[:, None] - u[None]) ** 2).sum(-1) + 4) - np.eye(n) * .5; Z = np.c_[np.ones(n), u]; w = np.linalg.solve(np.block([[M, Z], [Z.T, np.zeros((3, 3))]]), np.r_[s, np.zeros((3, 2))])
        gy, gx = np.mgrid[0:H:8, 0:W:8]; g = np.stack([gx.ravel(), gy.ravel()], 1) / K; v = np.sqrt(((g[:, None] - u[None]) ** 2).sum(-1) + 4) @ w[:n] + np.c_[np.ones(len(g)), g] @ w[n:]; mp = [cv2.resize(v[:, i].reshape(gx.shape).astype(F), (W, H), interpolation=cv2.INTER_LINEAR) for i in (0, 1)]
        T = cv2.remap(T, *mp, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); L = cv2.cvtColor(T, cv2.COLOR_BGR2LAB).astype(F); ok = (np.abs(L[..., 1] - med[1]) < 22) & (L[..., 2] > 132) & (L[..., 0] > (95 if plain() else min(95, med[0] * .6))) & (plain() or cv2.GaussianBlur(dark(T, *refs()[:2]), (0, 0), .12 * K) > 100); ok = cv2.erode(cv2.morphologyEx(ok.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5))), np.ones((3, 3)), iterations=int(.15 * K)).astype(F); T = lin(T[..., ::-1] / 255.)
        ok = ok * cv2.erode(fg.astype(np.uint8), np.ones((3, 3)), iterations=int(.25 * K)); ok = np.clip(cv2.GaussianBlur(ok, (0, 0), .1 * K) * 2 - 1, 0, 1); lo = lambda X, k: fill(X, k); both = np.minimum(m, ok); G = cv2.GaussianBlur(fill(C, both), (0, 0), .5 * K) / cv2.GaussianBlur(fill(T, both), (0, 0), .5 * K); T = T * np.clip(G, .4, 2.5); cv2.imwrite(PROJ + '/out/turn_fit.png', cv2.addWeighted(I, .5, cv2.resize((np.clip(T, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)[..., ::-1], (W, H)), .5, 0))
        C = C * m[..., None] + T * (1 - m[..., None]); m = np.maximum(m, ok * (1 - m))
    C = np.clip(fill(C, m), .002, .95); ex = cloth(I, A, fg, med); np.savez(OUT, **ex, ref=C.astype(F), c=np.clip(C * 1.15, .004, .95).astype(F), m=m.astype(F)); show(C, m)


def cloth(I, A, fg, skin):
    """服の写っている所を取り出し, 外へ広げる。"""
    z = FRAME['cz'] + (H / 2 - np.arange(H)[:, None]) / K; low = fg & (z < -11.5); b = A[-int(1.0 * K):, int(W * .35):int(W * .65)].reshape(-1, 3); c = np.median(b, 0)
    if np.abs(c - skin).max() < 30: return {}  # 下の端まで肌
    m = low & (np.linalg.norm(A - c, axis=-1) < 45) & (np.linalg.norm(A - c, axis=-1) < np.linalg.norm(A - skin, axis=-1)); m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9))); m = cv2.erode(m, np.ones((3, 3)), iterations=int(.10 * K)).astype(F); print('服の広さ', round(float(m.mean()), 3))
    return dict(cl=np.clip(fill(lin(I[..., ::-1] / 255.), m), .002, .95).astype(F), clm=m, clg=np.ones(3, F))


def side():
    """三面図の横顔から, 横を向いた肌の色を取り出す → cache/side.npz (横 = 前後, 縦 = 高さ)"""
    p = PROJ + '/ref/turn_side.png'
    if not os.path.exists(p): return
    I = cv2.imread(p); d = json.load(open(PROJ + '/warp.json'))['side']; k = d['k']; A = cv2.cvtColor(I, cv2.COLOR_BGR2LAB).astype(F); g = A[int(d['row0'] + 1 * k):int(d['row0'] + 5 * k), int(d['col0'] - 5 * k):int(d['col0'] - 3 * k)].reshape(-1, 3); med = np.median(g[g[:, 0] > (90 if (g[:, 0] > 90).mean() > .3 else np.percentile(g[:, 0], 30))], 0)
    L = cv2.GaussianBlur(A[..., 0], (0, 0), .05 * k); bg = np.median(I[:60].reshape(-1, 3), 0); ok = (np.abs(A[..., 1] - med[1]) < 18) & (A[..., 2] > 130) & (L > (78 if plain() else min(78, med[0] * .5))) & (np.abs(I.astype(F) - bg).max(-1) > 22); solid = np.abs(cv2.GaussianBlur(I, (0, 0), 2).astype(float) - bg).max(-1) > 22; ok &= plain() or side_hair(I, solid, k, .05) > 100; beard = np.zeros(ok.shape, bool); beard[int(d['row0'] + 4.6 * k):int(d['row0'] + 14 * k), :int(d['col0'] - 0 * k)] = True
    ok = ok | (beard & (np.abs(A[..., 1] - med[1]) < 24) & (np.abs(I.astype(F) - bg).max(-1) > 22)); ok = cv2.morphologyEx(cv2.morphologyEx(ok.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9))), cv2.MORPH_OPEN, np.ones((15, 15))); m = np.clip(cv2.GaussianBlur(cv2.erode(ok, np.ones((3, 3)), iterations=int(.12 * k)).astype(F), (0, 0), .08 * k) * 2 - 1, 0, 1)
    r_ = lambda z: int(d['row0'] - z * k); m[r_(2.7):r_(-.95), :int(d['col0'] - 5.2 * k)] = 0  # 目と眉は正面の絵から写す
    global H, W, K; h = H, W, K; H, W = I.shape[:2]; K = k; C = np.clip(fill(lin(I[..., ::-1] / 255.), m), .002, .95); H, W, K = h; np.savez(PROJ + '/cache/side.npz', c=C.astype(F), k=k, row0=d['row0'], col0=d['col0']); cv2.imwrite(PROJ + '/out/side_skin.png', np.hstack([(C ** (1 / 2.2) * 255).astype(np.uint8)[..., ::-1], np.repeat((m * 255).astype(np.uint8)[..., None], 3, 2)]))


def show(C, m): cv2.imwrite(PROJ + '/out/photo.png', np.hstack([(np.clip(C, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)[..., ::-1], np.repeat((m * 255).astype(np.uint8)[..., None], 3, 2)]))


def match(p=PROJ + '/out/now.png'):
    d = dict(np.load(OUT)); N = lin(load(p)[..., ::-1] / 255.); R = lin(load(PROJ + '/ref/canvas.png')[..., ::-1] / 255.); a, b = cv2.GaussianBlur(R, (0, 0), .12 * K), cv2.GaussianBlur(N, (0, 0), .12 * K)
    dk = lambda X: cv2.GaussianBlur((X.mean(-1) < .02).astype(F), (0, 0), .06 * K); g = np.clip(a / np.maximum(b, 1e-3), .55, 1.8); ok = (np.load(OUT)['m'] > .5) & (big_dark(load(PROJ + '/ref/canvas.png'), 78, 6) == 0) & (big_dark(load(p), 78, 6) == 0); ok = cv2.erode(ok.astype(np.uint8), np.ones((3, 3)), iterations=int(.08 * K)).astype(F) * (cv2.dilate(eyes(.06), np.ones((3, 3))) == 0)
    hr = cv2.dilate((big_dark(load(p), 78, 6) | big_dark(load(PROJ + '/ref/canvas.png'), 78, 6)).astype(np.uint8), np.ones((3, 3)), iterations=int((.18 if LOOK['hair']['inner'] else .4) * K)); ok = ok * (hr == 0)  # 髪のそばは, 細い毛を肌の色で打ち消さないように, まわりの倍率で埋める
    print('肌の色の差 (0〜255, 平均)', round(float(np.abs(np.clip(a, 0, 1) ** (1 / 2.2) - np.clip(b, 0, 1) ** (1 / 2.2))[ok > 0].mean() * 255), 1)); lg = cv2.GaussianBlur(fill(np.log(g).astype(F), ok), (0, 0), .40 * K)  # 大まかな明るさだけを合わせる。細かい所まで打ち消すと, 小鼻のふちや毛の跡が二重に出る
    if 'cl' in d: q = d['clm'] > .5; d['clg'] = (d['clg'] * np.clip(np.median(R[q], 0) / np.maximum(np.median(N[q], 0), 1e-4), .4, 2.5)).astype(F)
    d['g'] = np.clip(d.get('g', np.zeros_like(lg)) + lg, np.log(.45), np.log(1.7)).astype(F); d['c'] = np.clip(d['ref'] * 1.15 * np.exp(d['g']), .004, .95).astype(F); np.savez(OUT, **d); show(d['c'], d['m'])


if __name__ == '__main__': dict(init=init, match=match, side=side)[sys.argv[1]](*sys.argv[2:])
