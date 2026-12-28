#!/bin/zsh
# 正面を撮り, 目頭・目尻・口角・鼻・あごの線をお手本の位置へ動かす: points.sh 作業フォルダ [回数 2]
# warp.json を書きかえる。形が変わるので, 続けて measure.sh と shoot.sh を流す
source ${0:a:h}/env.sh; P=${1:a}; cd $P/code
for i in $(seq ${2:-2}); do parts; take $P/out/now.png --res .63 --spp 24 || exit 1; $PY known.py $SCRIPTS --wire > $P/out/known.log 2>&1 || { tail -3 $P/out/known.log; exit 1; }; head -3 $P/out/known.log; done; echo "$P/out/wire.png を開き, 赤い線がまぶたのふちと唇に乗っているか見る"
