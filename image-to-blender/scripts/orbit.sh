#!/bin/zsh
# カメラが人のまわりを回り込む動画を作る (人は動かさない): orbit.sh 作業フォルダ [左右に回る角度 90] [秒 7] [大きさ .5] [細かさ 16]
# 正面から始まり, 片側, 反対側と回って正面に戻る。out: out/orbit.mp4 (左 = お手本, 右 = 3D モデル)。コマは毎回新しいフォルダ out/orbit-日時 に残る
source ${0:a:h}/env.sh
P=${1:a}; DEG=${2:-90}; N=$(( ${3:-7} * 12 )); O=$P/out/orbit-$(date +%m%d-%H%M%S)
mkdir -p $O; cd $P/code || exit 1; parts
for j in 0 1 2 3; do  # 同じ角度は 1 回だけ撮り, 行きと帰りで使い回す。4 つに分けて同時に撮る
  a=$(( (N + 1) * j / 4 )); b=$(( (N + 1) * (j + 1) / 4 ))
  L=$($PY $SCRIPTS/orbit.py angles $DEG $N $a $b)
  $B -b --python scene.py -- --orbit="$L" --first $a --out $O/%04d.png --res ${4:-.5} --spp ${5:-16} > $O/$j.log 2>&1 &
done
wait
$PY $SCRIPTS/orbit.py movie $P $O $N
