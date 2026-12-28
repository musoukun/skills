#!/bin/zsh
# 正面の見え方を変えずに, 目・口・頬の前後を三面図の横顔に合わせる: depth.sh 作業フォルダ [--yaw 度] [名前=横顔の絵での位置 …]
# 位置を渡さなければ, 今の位置を表示する。渡したら warp.json を書きかえ, 横の肌と髪の地図を読み直す。続けて shoot.sh と profile.sh を流す
source ${0:a:h}/env.sh; P=${1:a}; shift; cd $P/code; $PY prebuild.py head || exit 1; $PY depth.py $@ || exit 1; [[ "$*" == *=* ]] || exit 0
$PY prebuild.py head; $PY photo.py side; grep -q '"scalp"' $P/look.json && $PY scalp.py; $PY scalp.py map
