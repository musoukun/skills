#!/bin/zsh
# 撮らずに, 毛を線で描いて流れと外形を確かめる: hairlines.sh 作業フォルダ → out/hairlines.png
source ${0:a:h}/env.sh; cd ${1:a}/code && $PY drawhair.py
