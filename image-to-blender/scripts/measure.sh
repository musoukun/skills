#!/bin/zsh
# お手本と三面図から, 横顔の輪郭・肌の色・髪の生える所・毛の向きを測る: measure.sh 作業フォルダ [scalp]
# scalp を付けると, 短い髪の生え際も絵から決める。look.json に髪の外形 (EZ) が無ければ, それも測る。形を直したら, もう一度流す。2 分ほどかかる
source ${0:a:h}/env.sh; P=${1:a}; cd $P/code; $PY prebuild.py head || exit 1
$PY prof.py > $P/out/prof_fit.log 2>&1 || { tail -3 $P/out/prof_fit.log; exit 1; }; head -3 $P/out/prof_fit.log; $PY photo.py init; $PY photo.py side; [[ $2 == scalp ]] && { grep -q '"EZ"' $P/look.json || $PY hairfit.py; $PY scalp.py; }; $PY scalp.py map; ls $P/cache
