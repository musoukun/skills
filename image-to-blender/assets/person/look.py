"""この人物だけの値。ここにあるのは初期値で, 変えるときは look.json に変える項目だけを書く (同じ形で上書きされる)。
frame.json = 画像の写る範囲 (align.py が書く), warp.json = 頭を画像の顔へ寄せる動かし方 (points.sh, measure.sh, depth.sh が書く)。"""
import json, os

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAULT = dict(
    base=None,                                # 頭の元の形。None = 25 歳くらいの女性の式, "male" / "female" = Blender 公式の人体モデル
    # 色の倍率 (R, G, B)。fit.py color が画像と比べて書きかえる
    tint=dict(skin=[1, 1, 1], lips=[1, 1, 1], iris=[1, 1, 1], sclera=[1, 1, 1], hair=[1, 1, 1], brow=[1, 1, 1], wall=[1, 1, 1], cloth=[1, 1, 1]),
    relief={},                                # 彫り。{"cheekbone": .1, "trough": -.08} のように, 盛る量を cm で書く。名前は head_shape.py の SPOTS
    sculpt=[],                                # 名前の無い場所の彫り。[x, z, 横の広がり, 縦の広がり, 盛る量 cm] を並べる
    tone={},                                  # 場所ごとの色の倍率 (お手本の肌を写した所では, 効き目が小さい) {"under_mid": [.9,.8,.85]}。名前は paint.py の TONES
    pose=dict(yaw=0, pitch=0, roll=0),        # 頭の向き (度)。yaw + = 見る人の右を向く
    gaze=dict(yaw=0, pitch=0),                # 目の向き (度)
    pupil=1.0,                                # 瞳孔の大きさの倍率。明るい目で黒目が大きく見えるときは .75
    chin_drop=0.0,                            # あご先の下を下げる量 (cm)
    eye_round=1.0,                            # 横から見た目を丸く保つ強さ 0〜1。depth.sh を流した頭で効く
    asym=1.0,                                 # 自然な左右差の強さ
    ears=None,                                # 耳。base を書かない頭: {"z":-2.9,"size":1.0,"open":28} (z = 中心の高さ, open = 開き 度)。書かなければ耳は付かない。base を書いた頭: {"dz":0,"size":1.0,"out":0} (dz = 上下にずらす量, out = 外へ出す量, cm)
    lips=dict(upper=1.0, lower=1.0),          # 上唇と下唇の厚みの倍率
    body=dict(neck=1.0, neck_low=None, shoulder=0.0, shoulder_w=0.0, slope=0.0),   # neck, neck_low = 首の上と下の太さの倍率, shoulder = 肩から首への線を上げる量 (cm), shoulder_w = 肩幅を広げる量 (cm), slope = なで肩の強さ。neck_low は base を書いた頭で効く
    skin=dict(freckles=1.0, moles=1.0, pores=1.0, blush=1.0, under_eye=1.0, wrinkles=0.0, rough=0.0, shade=None, jaw_shade=0.0, mole_at=[]),
    brows=dict(span=4.10, z=[1.29, 1.58, 1.83, 2.01, 1.83, 1.43], w=[.28, .34, .35, .34, .28, .12],   # 眉頭から眉尻までの, 中心の高さと太さの半分 (位置は 0, .2, .45, .7, .85, 1 と 0, .08, .3, .65, .85, 1)
               n=860, boost=[1, 1], width=1.0, length=1.0, thick=1.0, melanin=.96, red=.05, color=None, gray=0.0),
    # skin.mole_at = [[x, z, 半径cm], …] 決まった場所のほくろ
    lashes=dict(length=1.0, thick=1.0),
    beard=dict(n=0, length=.35, zone="full", color=[.02, .014, .010], thick=1.0, gray=0.0, neck=0.0, shade=.62),  # gray = 白い毛の割合, neck = 首まで生える強さ, shade = ひげの下の肌の暗さ. 無精ひげは n 7000, length .28 前後
    # zone の値  # zone: full / mustache / chin
    hair=dict(edge=.16,       # 生え際のぼかし (cm)。大きいほど, まばらに始まる
        n=96000, seed=3,
        flow="part",          # part = 分け目から左右へ, short = お手本の外形と向きに沿う短い髪, crown = つむじから放射状に
        part_side=False,      # 短い髪の横分け。true にすると part_x より右は右へ, 左は頭の上を左へ流れる
        side_even=0.0,        # 横の髪の明暗をならす強さ 0〜1。白髪や金髪では measure.sh が 1 にする
        part_x=2.2,           # 分け目の x (cm)。mirror を使うと左右が逆になる
        mirror=False,         # true = 初期値の髪を左右に返す (前髪が見る人の右へ流れる)
        tip_z=-10.0,          # 毛先の高さ (cm)
        map=None, scalp=None,           # scalp.py が書く印。あれば生え際を絵から決める
        len_top=99.0, len_side=99.0,   # 毛の長さの上限 (cm)。短い髪で使う
        front_dir=[0, -1.0, -.2],      # flow=crown のとき, 額の生え際の毛が向かう向き
        fringe=[[-6.6, -10], [-6.2, -7.5], [-5.7, -2.8], [-5.2, -.1], [-4.5, 1.3], [-3.8, 2.0], [-1.0, 2.1]],  # 前髪の毛先 [x, 高さ]。前髪が無ければ null
        clear=[[-5.5, -1.7], [-4.7, -.1], [-3.7, 1.0], [-1.4, 1.7]],  # 顔の前で, これより下へ垂れた毛は切る [x, 高さ]
        hairline=[[0, 7.0], [22, 6.6], [36, 4.9], [46, 3.1], [56, 1.4], [66, -.2], [80, -1.9], [100, -2.6], [130, -5.0], [180, -7.0]],  # 生え際 [正面から横への角度, 高さ]。60〜80 度を下げるともみあげになる
        wave=1.0,             # うねりの倍率
        mess=0.0,             # 毛束の向きのばらつき。0 = そろう, 0.5 = 無造作 (flow=crown のとき)
        inner=None,           # 顔と首の両わきで髪が始まる線 [[高さ, 左, 右], …] (左右とも + の数)。前髪の無い長い髪では measure.sh が測って書く
        s_wave=None,          # 横から下の大きな波 [振れ幅, 1 周の長さ, 始まる高さ] (cm)。例: [1.0, 7.5, 2]
        part_gap=None,        # 分け目に見える地肌 [[高さ, 幅の半分], …]。例: [[6.8,.25],[8.5,.12],[11.5,0]]
        front_az=None,        # 顔の両わきの毛を前へ回す角度。高さ -9.5, -2.5, 0, 2.8, 6.4 の 5 つ。小さいほど前
        bend=None,            # 毛束を曲げる長さの倍率
        lum_z=None,           # 高さ -16, -8, 2, 8 での明るさの足し引き
        curl=dict(r=0.0, pitch=2.5),   # 巻き毛の半径と 1 周の長さ (cm)
        fly=1.0,              # 飛び毛の倍率
        EZ=[-11.0, -10.3, -9.4, -8.0, -6.7, -4.5, -3.0, -1.5, 0.5, 2.2, 4.8, 6.4, 8.0, 9.3, 10.6, 11.6, 12.3, 12.6],   # 髪の外形を決める高さ
        EL=[3.2, 5.2, 7.9, 9.7, 10.6, 11.1, 11.35, 11.4, 11.0, 10.35, 9.2, 8.5, 7.7, 6.5, 5.2, 3.6, 1.7, 0.4],        # 左の端
        ER=[2.8, 4.6, 6.8, 8.4, 9.6, 11.3, 11.2, 10.5, 9.4, 8.8, 8.0, 7.3, 6.6, 5.9, 5.0, 4.4, 2.6, 0.5],             # 右の端
        EF=[4.0, 6.5, 8.5, 9.6, 10.0, 10.3, 10.6, 10.9, 11.4, 11.8, 12.2, 12.0, 11.3, 10.1, 8.4, 5.9, 2.8, 0.5],      # 前
        EB=[4.0, 6.4, 8.4, 9.6, 10.2, 10.8, 10.8, 10.7, 10.5, 10.3, 9.8, 9.3, 8.7, 7.9, 6.3, 4.4, 2.2, 0.4],          # 後ろ
        tweaks="bob",         # bob = あご丈ボブだけの手直しを使う, "" = 使わない
        color=[.0066, .0055, .0052], light=None,   # 束の暗い所と明るい所の色。light を書かなければ, measure.sh がお手本から決めて両方を書く
        contrast=1.0,         # お手本から読んだ明暗の強さ。まだらに見えたら .55〜.7
        follow=.7,            # お手本の毛の向きに沿わせる強さ 0〜1
        side_wave=1.0,        # 横の髪のうねりの倍率
        ragged=1.0,           # 毛先の不ぞろいの倍率
        thick=1.0, rough=.27, ior=1.42),
    streak=None,              # 差し色の束。例: {"color":[.46,.045,.020],"dark":[.09,.010,.007]} (通り道は hair.py の streak)
    clip=None,                # 髪留めの星。例: {"color":[.86,.19,.008],"at":[4.4,-3.6,6.2]}
    cloth=dict(kind="tank", color=[1, 1, 1], neck=-22.6, neck_w=7.35, neck_p=4.2, rib=True),   # kind: tank / tee / none。neck = 襟の前の一番低い高さ, neck_w = 襟の幅の半分, neck_p = 襟の線の丸さ (2 = 丸い, 大きいほど四角い), rib = 縦の筋
    light=dict(flash=70000, flash_at=[-2, -78, 24], flash_size=[45, 30], fill=.34, bounce=6000, exposure=.30, wall_y=14, look="AgX - Medium High Contrast"),
)


def merge(a, b):
    out = dict(a)
    for k, v in (b or {}).items(): out[k] = merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return out


def load(name, default):
    p = os.path.join(PROJ, name)
    return json.load(open(p)) if os.path.exists(p) else default


_user = load('look.json', {}); _h = DEFAULT['hair']
if _user.get('hair', {}).get('mirror'):  # 初期値の髪を左右に返す。look.json に書いた値は, 見る人から見たままの左右で読む
    _h['part_x'] *= -1; _h['fringe'], _h['clear'] = (sorted([-x, z] for x, z in _h[k]) for k in ('fringe', 'clear')); _h['EL'], _h['ER'] = _h['ER'], _h['EL']
LOOK = merge(DEFAULT, _user)
if LOOK['ears'] and not LOOK['base']: LOOK['ears'] = dict(dict(z=-2.9, size=1.0, open=28), **LOOK['ears'])
FRAME = load('frame.json', dict(h_cm=32.442, w_cm=24.33, cx=0.0, cz=-1.2, out=[1248, 1664]))
if 'pose' not in _user and 'pose' in FRAME: LOOK['pose'] = FRAME['pose']  # align.py が読んだ向き。look.json に pose を書けばそちらを使う
WARP = load('warp.json', None)
