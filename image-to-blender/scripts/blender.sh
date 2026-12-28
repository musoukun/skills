#!/bin/zsh
# 作業フォルダの scene.py を Blender (Angelo があれば Angelo) で動かす: blender.sh 作業フォルダ [scene.py に渡す引数]
# .blend を開くときは: blender.sh 作業フォルダ --open 絶対パス.blend [Blender に渡す引数]
source ${0:a:h}/env.sh; cd ${1:a}/code || exit 1; shift
if [[ $1 == --open ]]; then f=$2; shift 2; exec $B -b $f $@; fi
exec $B -b --python scene.py -- $@
