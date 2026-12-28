"""物の形。画像ごとに書きかえるのはこのファイル。単位 cm。x = 見る人の右, -y = カメラ側, z = 上, 原点は足元の中央。
PARTS に部品を並べる: 名前 = (式, 箱の下の角, 箱の上の角, 細かさ, 材質の名前)。式は sdf.py の部品を smin (なめらかに足す) と smax(a, -b) (削る) で組む。"""
import json, os
import numpy as np
from sdf import *

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_t = os.path.join(PROJ, 'ref', 'trace.json'); T = json.load(open(_t)) if os.path.exists(_t) else dict(profile=[[0, -4, 4], [10, -4, 4]], outline=[])  # trace.py が測った外形 (cm)

# 最初の 1 枚: 外形の左右の幅から, 回した形を作る。ここから部品に分けていく
PROF = [[z, (r - l) / 2] for z, l, r in T['profile']]
W, H = max(r for _, r in PROF), PROF[-1][0]


def body(x, y, z): return revolve(x, y, z, PROF)


PARTS = dict(
    body=(body, (-W, -W, 0), (W, W, H), H / 160, 'main'),
)

# 材質: 色 (0〜1, 明るさは見た目より小さい値になる), ざらつき (0 = 鏡, 1 = つや消し), 金属か, 透けるか, 表面のつや, 細かい凹凸の大きさ cm と強さ, 反射の強さ
MATERIALS = dict(
    main=dict(color=(.5, .5, .5), rough=.4, metal=0, glass=0, coat=0, bump=(.1, .0), spec=.5),
)

CAMERA = dict(azim=0, dist=120)   # 見下ろす角度は align.py --elev が frame.json に書く。azim = 物を回した角度, dist = 距離 cm (近いほど遠近が強い)
LIGHT = dict(
    key=(-60, -70, 90, 90000, 50),   # 一番強い光: 位置 x, y, z, 強さ, 大きさ (大きいほど影がぼける)
    extra=[],                        # 2 つ目からの光。key と同じ書き方で並べる (映り込みや補助)
    fill=.45,                        # まわり全体からの光
    bounces=4,                       # 光がはね返る回数。白い器の中が暗いときは 8
    floor=True, floor_color=(.80, .80, .80), wall_y=90,
    view='AgX', look='AgX - Medium High Contrast', exposure=0.0,   # view='Standard' にすると, 白い背景の商品写真のような明るく色の濃い絵になる
)
