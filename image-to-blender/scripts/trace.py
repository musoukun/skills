"""お手本の切り抜きから, 物の外形を cm で測って ref/trace.json に書く。使い方: trace.py <作業フォルダ> [点の数 60]
profile = [[高さ, 左端 x, 右端 x], ...] 下から上へ, outline = いちばん大きい輪郭の [[x, z], ...]"""
import sys, json, cv2, numpy as np
from common import Frame, W
p = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 60; fr = Frame(p); M = cv2.imread(p + '/ref/mask_canvas.png', 0); M = (cv2.GaussianBlur(M, (0, 0), 1) > 127).astype(np.uint8); y0, y1 = np.where(M.any(1))[0][[0, -1]]; prof = []
for y in np.linspace(y1, y0, n).round().astype(int):
    j = np.where(M[y])[0]
    if len(j): prof.append([round(float(fr.cm(0, y)[1]) / np.cos(np.radians(fr.d.get('elev', 0))), 3), round(float(fr.cm(j[0], 0)[0]), 3), round(float(fr.cm(j[-1], 0)[0]), 3)])
c = max(cv2.findContours(M, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0]; c = c[np.linspace(0, len(c) - 1, 160).astype(int)]; out = np.stack(fr.cm(c[:, 0], c[:, 1]), 1).round(3).tolist()
json.dump(dict(profile=prof, outline=out), open(p + '/ref/trace.json', 'w')); print('高さ\t左\t右'); [print(*v, sep='\t') for v in prof[::max(1, n // 20)]]
