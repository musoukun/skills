"""お手本・直す前・直した後を, 同じ範囲で名前を付けて並べる。
python tri.py 作業フォルダ 出力 左,上,幅,高さ(cm) [列の幅 620] [直す前の絵 (無ければ 作業フォルダ/before.png)]"""
import json, sys, cv2, numpy as np
P, out, b = sys.argv[1], sys.argv[2], [float(v) for v in sys.argv[3].split(',')]; W = int(sys.argv[4]) if len(sys.argv) > 4 else 620; bf = sys.argv[5] if len(sys.argv) > 5 else P + '/before.png'
f = json.load(open(P + '/frame.json')); H = int(W * b[3] / b[2]); O = []
from common import board
for t, p in (('ref', P + '/ref/canvas.png'), ('before', bf), ('after', P + '/out/now.png')):
    I = cv2.imread(p); h, w = I.shape[:2]; K = w / f['w_cm']; s = W / (b[2] * K); x, y = (b[0] - f['cx']) * K + w / 2, h / 2 - (b[1] - f['cz']) * K
    O.append((t, cv2.warpAffine(cv2.GaussianBlur(I, (0, 0), .4 / s) if s < .8 else I, np.float32([[s, 0, -x * s], [0, s, -y * s]]), (W, H), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)))
board(out, O)
