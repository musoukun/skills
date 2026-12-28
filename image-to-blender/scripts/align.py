"""画像を「比べるための画面」にそろえ, 写る範囲を frame.json に書く。最初に 1 回だけ使う。
人物: align.py <作業フォルダ> <画像> [--crop x,y,幅,高さ] [--eyes 左x,左y,右x,右y] [--yaw 度]
物:   align.py <作業フォルダ> <画像> --object --height-cm 12 [--crop …] [--box x,y,幅,高さ] [--elev 見下ろす角度 4] [--depth-cm 奥行き] [--axis-x 胴の軸の横の位置 px]
--crop は画像の中で使う部分 (px)。三面図なら正面の 1 人分。--eyes は顔が自動で見つからないとき (イラストなど) の瞳の位置。"""
import argparse, json, os, sys, cv2, numpy as np
from common import W, detect, project
a = argparse.ArgumentParser(); a.add_argument('proj'); a.add_argument('image'); a.add_argument('--crop'); a.add_argument('--eyes'); a.add_argument('--yaw', type=float)
a.add_argument('--object', action='store_true'); a.add_argument('--height-cm', type=float); a.add_argument('--box'); a.add_argument('--elev', type=float, default=4); a.add_argument('--depth-cm', type=float); a.add_argument('--axis-x', type=float); a = a.parse_args()
I = cv2.imread(a.image); assert I is not None, '画像が読めない: ' + a.image
if a.crop: x, y, w, h = map(int, a.crop.split(',')); I = I[max(y, 0):y + h, max(x, 0):x + w]
ref = os.path.join(a.proj, 'ref'); os.makedirs(ref, exist_ok=True); p = os.path.join(ref, 'source.png'); cv2.imwrite(p, I); h, w = I.shape[:2]
D = detect(ref, p).get('source.png', {}); look_p = os.path.join(a.proj, 'look.json'); extra = {}
if a.object:
    if a.box: x, y, bw, bh = map(float, a.box.split(','))
    else:
        m = cv2.imread(os.path.join(ref, 'mask_source.png'), 0); assert m is not None and (m > 127).any(), '物を切り抜けなかった。--box で物を囲む四角を渡す'
        x, y, bw, bh = cv2.boundingRect((m > 127).astype(np.uint8))
    # 見下ろす絵の縦の長さには, 高さと奥行きが混ざる
    c, sn = np.cos(np.radians(a.elev)), np.sin(np.radians(a.elev)); s = (a.height_cm * c + a.depth_cm * sn) / bh if a.depth_cm else a.height_cm * c / max(bh - bw * sn, bh * .3)
    ox, oy, mx, mz = a.axis_x or x + bw / 2, y + bh, 0, -(a.depth_cm or bw * s) / 2 * sn
    print(f'物: 画像の中で {bw:.0f} x {bh:.0f}px → 幅 {bw * s:.2f}cm, 高さ {a.height_cm:.2f}cm。原点は足元の中央')
else:
    if a.eyes: e = np.array(a.eyes.split(','), float).reshape(2, 2); pose = np.array([a.yaw or 0, 0, 0.0])
    else:
        assert 'pupL' in D, '顔が見つからない。--crop で顔を大きくするか, --eyes で瞳の位置を渡す'
        e = np.array([D['pupL'].mean(0), D['pupR'].mean(0)]); e = e[e[:, 0].argsort()]; pose = np.array([D['pose'][0][0], 0, 0.0])
        if a.yaw is not None: pose[0] = a.yaw
    d = e[1] - e[0]; roll = np.degrees(np.arctan2(d[1], d[0])); yaw = pose[0] if abs(pose[0]) >= 5 else 0.0
    P = dict(yaw=round(float(yaw), 1), pitch=0, roll=round(float(roll), 1) if abs(roll) >= 1 else 0)
    q, _ = project(np.array([[-3.05, -6.255, 0], [3.05, -6.255, 0]]), P); s = np.linalg.norm(q[1] - q[0]) / np.linalg.norm(d)  # 瞳の間を 6.1cm とみなす
    (ox, oy), (mx, mz) = e.mean(0), q.mean(0) + [0, .13]; extra['pose'] = P
    print(f'顔: 瞳の間隔 {np.linalg.norm(d):.0f}px, 1cm = {1 / s:.1f}px, 頭の向き yaw {P["yaw"]} 度 (+ は見る人の右), roll {P["roll"]} 度')
    if np.linalg.norm(d) < 60: print('注意: 顔が小さい。瞳の間隔が 60px より小さいと, 目鼻の形を測りきれない')
    if abs(yaw) > 25: print('注意: 顔が大きく横を向いている。正面の絵を用意できるなら, そちらで形を作ってから向きを変えるほうが合う')
k = 1664 / max(w, h); out = [int(round(w * k / 2)) * 2, int(round(h * k / 2)) * 2]
json.dump(dict(w_cm=w * s, h_cm=h * s, cx=mx + (w / 2 - ox) * s, cz=mz - (h / 2 - oy) * s, out=out, kind='object' if a.object else 'person', **(dict(elev=a.elev) if a.object else extra)), open(os.path.join(a.proj, 'frame.json'), 'w'), indent=1)
if not os.path.exists(look_p): open(look_p, 'w').write('{}')
C = cv2.resize(I, (W, int(round(W * h / w))), interpolation=cv2.INTER_AREA if w > W else cv2.INTER_CUBIC); cv2.imwrite(os.path.join(ref, 'canvas.png'), C); detect(ref, os.path.join(ref, 'canvas.png'))
if a.box:  # 四角の中から物を切り抜き直す
    m = np.zeros(C.shape[:2], np.uint8); r = W / w; cv2.grabCut(C, m, tuple(int(v * r) for v in (x, y, bw, bh)), np.zeros((1, 65)), np.zeros((1, 65)), 5, cv2.GC_INIT_WITH_RECT); cv2.imwrite(os.path.join(ref, 'mask_canvas.png'), np.where(m & 1, 255, 0).astype(np.uint8))
print(f'写る範囲 {w * s:.1f} x {h * s:.1f}cm, 出力 {out[0]}x{out[1]}。ref/canvas.png を開いて, 使いたい部分が入っているか見る')
# 目盛りを引いたお手本: 撮る前に, 襟や髪の毛先の位置を cm で読むための絵
s_ = 2; R = cv2.resize(C, None, fx=s_, fy=s_, interpolation=cv2.INTER_CUBIC); T = R.copy(); f = json.load(open(os.path.join(a.proj, 'frame.json'))); q = W * s_ / f['w_cm']; st = 1 if f['h_cm'] < 60 else 5
for v in range(int(np.ceil((f['cx'] - f['w_cm'] / 2) / st)) * st, int(f['cx'] + f['w_cm'] / 2) + 1, st): X = int((v - f['cx']) * q + R.shape[1] / 2); cv2.line(T, (X, 0), (X, R.shape[0]), (255, 255, 0), 3 if v == 0 else 1); cv2.putText(T, str(v), (X + 3, 18), 0, .6, (0, 0, 255), 2)
for v in range(int(np.ceil((f['cz'] - f['h_cm'] / 2) / st)) * st, int(f['cz'] + f['h_cm'] / 2) + 1, st): Y = int(R.shape[0] / 2 - (v - f['cz']) * q); cv2.line(T, (0, Y), (R.shape[1], Y), (255, 255, 0), 3 if v == 0 else 1); cv2.putText(T, str(v), (3, Y - 4), 0, .6, (0, 0, 255), 2)
cv2.imwrite(os.path.join(ref, 'ruler.png'), cv2.addWeighted(T, .6, R, .4, 0)); print('目盛り付きのお手本 ref/ruler.png (1 目盛り', st, 'cm)')
