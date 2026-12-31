#!/bin/zsh
# 正面・斜め・真横・後ろを毎回同じ条件で撮り, 直す前と並べて, 輪郭と色の差を測る: check.sh 作業フォルダ [--keep] [--extra]
# --keep: 今の絵を「直す前」として残す (直し始める前に 1 回流す)。--extra: 直している間は見ない角度も撮る (最後の確かめ用)
source ${0:a:h}/env.sh; P=${1:a}; shift; C=$P/check; mkdir -p $C/now; cd $P/code; parts
[[ "$*" == *--extra* ]] && A=(-25 -65 40 -135) || A=(0 -45 180)
for t in $A; do take $C/now/v$t.png --turn $t --res .4 --spp 20 & done  # 5 枚まで同時に撮る
[[ "$*" == *--extra* ]] || { take $C/now/side.png --profile --tall --spp 20 & take $C/now/skin.png --profile --tall --nohair --spp 20 & }
wait; [[ "$*" == *--extra* ]] || A+=(side skin)
for t in $A; do [[ -f $C/now/v$t.png || -f $C/now/$t.png ]] || { echo "撮れなかった: $t"; exit 1; }; done
[[ "$*" == *--keep* ]] && { rm -rf $C/before; cp -R $C/now $C/before; }
$PY $SCRIPTS/check.py $P $@
