#!/bin/zsh
# 完成の大きさで撮り, その絵そのものをお手本と比べる: final.sh 作業フォルダ [細かさ 64] [blend]
# blend を付けると out/model.blend も保存する。人物は 400MB を超えることがある
source ${0:a:h}/env.sh; P=${1:a}; cd $P/code || exit 1; [[ -f prebuild.py ]] && parts
take $P/out/final.png --res 1 --spp ${2:-64} ${3:+--save} ${3:+$P/out/model.blend} || exit 1
cp $P/out/final.png $P/out/now.png; report $P $P/out/final.png $P/out/final_over.png
