"""お手本 (ref/canvas.png) と今の絵 (out/now.png) を比べる。shoot.sh と final.sh が呼ぶ。
書き出すもの: out/result.png (人に見せる用: お手本と 3D モデルを名前付きで並べた絵), out/grid/all.png と A1.png … (粗いマス), out/tiles/*.png (顔の部位, cm の目盛り付き), 数字の表 (画面)"""
import sys, os, json, cv2, numpy as np
from common import Frame, W, board, detect
proj = sys.argv[1]; fr = Frame(proj); out = proj + '/out'; A, B = cv2.imread(proj + '/ref/canvas.png'), cv2.imread(out + '/now.png'); H = A.shape[0]
B = cv2.resize(B, (W, H), interpolation=cv2.INTER_AREA); cv2.imwrite(out + '/now780.png', B)
D = detect(out, proj + '/ref/canvas.png', out + '/now780.png'); r, c = D.get('canvas.png', {}), D.get('now780.png', {}); mm = 10 / fr.K
person = fr.d['kind'] == 'person'
if person and 'eyeL' in r and 'eyeL' in c:
    print('部位\t右へ\t下へ\t幅\t高さ\t傾き  (お手本との差, mm と 度)')
    for n, j in dict(eyeL='目 左', eyeR='目 右', pupL='瞳 左', pupR='瞳 右', browL='眉 左', browR='眉 右', nose='鼻', lipsO='唇', lipsI='唇の合わせ目').items():
        o = (c[n].mean(0) - r[n].mean(0)) * mm; s = (np.ptp(c[n], 0) - np.ptp(r[n], 0)) * mm
        def tilt(q): q = q[:, :2]; u = q[q[:, 0].argmax()] - q[q[:, 0].argmin()]; return np.degrees(np.arctan2(-u[1], u[0]))
        t = f'{tilt(c[n]) - tilt(r[n]):+.0f}' if len(r[n]) > 1 else ''
        print(f'{j}\t{o[0]:+.1f}\t{o[1]:+.1f}\t{s[0]:+.1f}\t{s[1]:+.1f}\t{t}' + ('   ← 2mm 以上' if np.abs(np.r_[o, s]).max() >= 2 else ''))
    a, b = r['contour'], c['contour']; m = (r['eyeL'].mean(0) + r['eyeR'].mean(0)) / 2; print('顔の輪郭 (左右の端の差 mm, + は外側)')
    for t in (1, 3, 5, 7, 9):
        e = []
        for s in (-1, 1):
            v = [np.interp(m[1] + t * fr.K, h[:, 1], h[:, 0]) for q in (a, b) for h in [q[(q[:, 0] - m[0]) * s > 0]] for h in [h[h[:, 1].argsort()]]]; e.append((v[1] - v[0]) * s * mm)
        print(f'目から下へ {t}cm\t左 {e[0]:+.1f}\t右 {e[1]:+.1f}')
    print(f'あごの先\t下へ {(b[:, 1].max() - a[:, 1].max()) * mm:+.1f}')
elif person: print('顔の点が取れなかった: ' + ('お手本' if 'eyeL' not in r else '今の絵') + '。位置は out/grid と out/tiles を目で見て直す')
# 切り抜きの形
Ma, Mb = cv2.imread((out if person else proj + '/ref') + '/mask_canvas.png', 0), cv2.imread(out + '/mask_now780.png', 0)
if Ma is not None and Mb is not None:
    Ma, Mb = Ma > 127, Mb > 127; print(f'\n切り抜きの重なり {(Ma & Mb).sum() / max((Ma | Mb).sum(), 1) * 100:.0f}%  外形の差 (mm, + は外側)\n高さcm\t左\t右')
    for y in np.linspace(H * .03, H * .97, 20).astype(int):
        i, j = np.where(Ma[y])[0], np.where(Mb[y])[0]
        if len(i) and len(j): print(f'{fr.cm(0, y)[1]:+.1f}\t{(i[0] - j[0]) * mm:+.0f}\t{(j[-1] - i[-1]) * mm:+.0f}')
# 粗いマス
lab = lambda M: cv2.cvtColor(cv2.GaussianBlur(M, (0, 0), 6).astype(np.float32) / 255, cv2.COLOR_BGR2LAB); dL = lab(B) - lab(A); dE = np.linalg.norm(dL, axis=2)
G = out + '/grid'; os.makedirs(G, exist_ok=True); [os.remove(f'{G}/{f}') for f in os.listdir(G) if f.endswith('.png')]
mix = cv2.addWeighted(A, .5, B, .5, 0); O = [A.copy(), B.copy(), mix.copy()]; n = max(1, round(H / 260)); g = H / n; print('\nマスごとの色の差 (大きいほど違う。かっこ内は明るさの差)')
for y in range(n):
    row = []
    for x in range(3):
        k = chr(65 + y) + str(x + 1); y0, y1, x0 = int(y * g), int((y + 1) * g), x * 260; s = (slice(max(y0 - 20, 0), min(y1 + 20, H)), slice(max(x0 - 20, 0), min(x0 + 280, W)))
        P = [cv2.resize(M[s], None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC) for M in (A, B, mix)]
        for I, t in zip(P, ('REF', 'NOW', 'OVERLAY')): cv2.putText(I, k, (8, 26), 0, .8, (0, 0, 255), 2, cv2.LINE_AA)
        board(f'{G}/{k}.png', list(zip(('ref', 'now', 'mix'), P))); row.append(f'{k} {dE[y0:y1, x0:x0 + 260].mean():.0f} ({dL[y0:y1, x0:x0 + 260, 0].mean():+.0f})')
        for I in O: cv2.rectangle(I, (x0, y0), (x0 + 260, y1), (0, 255, 255), 1); cv2.putText(I, k, (x0 + 6, y0 + 24), 0, .7, (0, 0, 255), 2, cv2.LINE_AA)
    print('\t'.join(row))
board(f'{G}/all.png', list(zip(('ref', 'now', 'mix'), O))); board(out + '/result.png', [('ref', A), ('now', B)])  # result.png = 人に見せる用 (マス目なし)
cv2.imwrite(f'{G}/ref_full.png', A); cv2.imwrite(f'{G}/now_full.png', B)
# 顔の部位の拡大
if person:
    T = {'eye_left': (-5.4, -.6, 2.6, -1.8, .5), 'eye_right': (.6, 5.4, 2.6, -1.8, .5), 'nose': (-2.4, 2.4, -.4, -5.4, .5), 'nostril': (-1.7, 1.7, -3.0, -5.2, .2), 'mouth': (-3.4, 3.4, -4.8, -8.8, .5), 'jaw': (-6.6, 6.6, -5.5, -12.0, 1), 'face': (-7.5, 7.5, 7.5, -12, 1), 'body': (-12, 12, -8, -26, 2)}
    os.makedirs(out + '/tiles', exist_ok=True)
    for n_, (x0, x1, z1, z0, st) in T.items():
        s = min(760 / ((x1 - x0) * fr.K), 900 / ((z1 - z0) * fr.K)); X0, Y0 = fr.px(x0, z1); M = np.float32([[s, 0, -X0 * s], [0, s, -Y0 * s]]); w, h = int((x1 - x0) * fr.K * s), int((z1 - z0) * fr.K * s)
        a, b = (cv2.warpAffine(I, M, (w, h), flags=cv2.INTER_CUBIC) for I in (A, B)); P = [a, b, cv2.addWeighted(a, .5, b, .5, 0)]
        for I, t in zip(P, ('REF', 'NOW', 'OVERLAY')):
            o = I.copy()
            for v in np.arange(np.ceil(x0 / st) * st, x1, st): X = int((v - x0) * fr.K * s); cv2.line(o, (X, 0), (X, h), (255, 255, 255), 1); cv2.putText(o, f'{v:.1f}', (X + 2, h - 4), 0, .36, (0, 255, 255), 1, cv2.LINE_AA)
            for v in np.arange(np.ceil(z0 / st) * st, z1, st): Y = int((z1 - v) * fr.K * s); cv2.line(o, (0, Y), (w, Y), (255, 255, 255), 1); cv2.putText(o, f'{v:.1f}', (2, Y - 2), 0, .36, (0, 255, 255), 1, cv2.LINE_AA)
            cv2.addWeighted(o, .45, I, .55, 0, I); 
        board(f'{out}/tiles/{n_}.png', list(zip(('ref', 'now', 'mix'), P)))
