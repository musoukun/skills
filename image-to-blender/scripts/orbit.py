"""orbit.sh の中で使う。angles: カメラの角度の並びを出す。movie: 撮ったコマに, お手本と名前の帯を付けて動画にする。"""
import math, os, subprocess, sys

if sys.argv[1] == 'angles':  # 端でゆっくり折り返すように, 角度を cos で決める
    deg, n, a, b = float(sys.argv[2]), *map(int, sys.argv[3:6]); print(','.join('%.3f' % (deg * math.cos(math.pi * i / n)) for i in range(a, b))); sys.exit()

import cv2
from common import board
P, O, N = sys.argv[2], sys.argv[3] + '/', int(sys.argv[4]); no = [i for i in range(N + 1) if not os.path.exists(O + '%04d.png' % i)]
if no: sys.exit(f'撮れなかったコマ {no}: {O}*.log を見る')
r = cv2.imread(P + '/ref/canvas.png'); h = cv2.imread(O + '0000.png').shape[0]
for i in range(N + 1): board(O + 'b%04d.png' % i, ([('ref', r)] if r is not None else []) + [('now', cv2.imread(O + '%04d.png' % i))], h)
m = N // 2; order = [*range(m, N), *range(N, 0, -1), *range(0, m)]  # 正面, 片側, 反対側, 正面
open(O + 'list.txt', 'w').write(''.join(f"file 'b{i:04d}.png'\nduration {1 / 24:.6f}\n" for i in order))
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-i', O + 'list.txt', '-vf', 'crop=trunc(iw/2)*2:trunc(ih/2)*2', '-r', '24', '-pix_fmt', 'yuv420p', '-crf', '17', P + '/out/orbit.mp4'], check=True); print(P + '/out/orbit.mp4', len(order), 'コマ')
