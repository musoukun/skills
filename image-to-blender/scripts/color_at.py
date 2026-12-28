"""決めた場所の色を, お手本と今の絵で比べる。使い方: color_at.py <作業フォルダ> 名前:x,z[,半径cm] …  (cm)
倍率 = 式の中の色 (リニア) に掛けると近づく数。明るい所と暗い所の両方を測ると, 色の違いか光の違いかが分かる"""
import sys, cv2, numpy as np
from common import Frame
p = sys.argv[1]; fr = Frame(p); A, B = (cv2.imread(f)[..., ::-1] for f in (p + '/ref/canvas.png', p + '/out/now780.png')); print('場所\tお手本 RGB\t今 RGB\t倍率')
for q in sys.argv[2:]:
    n, v = q.split(':'); v = [float(t) for t in v.split(',')] + [.2]; s = fr.box(v[0] - v[2], v[0] + v[2], v[1] + v[2], v[1] - v[2]); a, b = (np.median(I[s].reshape(-1, 3), 0) for I in (A, B)); g = ((a + 2) / (b + 2)) ** 2.2; print(n, a.astype(int), b.astype(int), g.round(2), sep='\t')
