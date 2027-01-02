#!/bin/zsh
# 正面・斜め・真横を撮り, 三面図の横顔と並べる: views.sh 作業フォルダ [大きさ .5] [spp 28]
source ${0:a:h}/env.sh; P=${1:a}; cd $P/code; parts
for t in 0 -45 -90; do take $P/out/v$t.png --turn=$t --bust --res ${2:-.5} --spp ${3:-28} & done; wait  # 3 枚を同時に撮る
for t in 0 -45 -90; do [[ -f $P/out/v$t.png ]] || exit 1; done
$PY -c "
import sys,cv2; sys.path.insert(0,'$SCRIPTS'); from common import board
board('$P/out/views.png',[(n,cv2.imread('$P/'+p)) for n,p in (('ref','ref/canvas.png'),('front','out/v0.png'),('half','out/v-45.png'),('side','out/v-90.png'),('turn','ref/turn_side.png'))],760)"; echo $P/out/views.png
