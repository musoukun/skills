#!/bin/zsh
# 撮って, お手本と比べる。式や値を直すたびに使う: shoot.sh 作業フォルダ [--n 回数] [--spp 細かさ] [--res 大きさの倍率]
# 人物は, 撮るたびに肌の色をお手本へ近づけるので 3 回くり返す。形だけを見たいときは --n 1 にする
source ${0:a:h}/env.sh; P=${1:a}; shift; cd $P/code || exit 1; mkdir -p $P/{out,cache}
person=$([[ -f photo.py ]] && echo 1); N=${person:+3}; N=${N:-1}; SPP=${person:+20}; SPP=${SPP:-24}; RES=${person:+.45}; RES=${RES:-.5}
while (( $# )); do case $1 in --n) N=$2;; --spp) SPP=$2;; --res) RES=$2;; *) echo "知らない指定: $1"; exit 1;; esac; shift 2; done
[[ -n $person ]] && parts
for i in $(seq $N); do take $P/out/now.png --res $RES --spp $SPP || exit 1; [[ -n $person && -f $P/cache/photo.npz ]] && $PY photo.py match; done
report $P $P/out/now.png $P/out/over.png
