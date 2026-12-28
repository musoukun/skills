# ほかのスクリプトが読み込む。Angelo があれば使い, 無ければ Blender を使う
export SCRIPTS=${${(%):-%x}:a:h}; PY=~/.cache/image-to-blender/venv/bin/python
for B in $BLENDER /Applications/Angelo.app/Contents/MacOS/Angelo /Applications/Blender.app/Contents/MacOS/Blender; do [[ -x $B ]] && break; done
parts(){ for n in head cloth hair paint; do $PY prebuild.py $n > ../out/p_$n.log 2>&1 & done; wait; grep -l Error ../out/p_*.log | xargs -I{} tail -3 {}; }
take(){ local o=$1; shift; rm -f $o; $B -b --python scene.py -- --out $o $@ > ${o%.png}.log 2>&1; [[ -f $o ]] || { echo "絵が作れなかった: ${o%.png}.log"; grep -A4 -E "Error|Traceback" ${o%.png}.log | tail -8; return 1; }; }
# 数字の表は out/report.txt, 名前付きの比較は out/result.png, マスごとの拡大は out/grid
report(){ local P=$1; [[ -f $P/ref/canvas.png ]] || { echo "お手本が無いので, 比べる絵は作らない: $2"; return; }; (cd $SCRIPTS; $PY compare.py $P > $P/out/report.txt 2> $P/out/compare.log || tail -3 $P/out/compare.log; cat $P/out/report.txt; $PY over.py $P $2 $3); echo "人に見せる絵 $P/out/result.png  重ねた絵 $3 (左から お手本, 今, 半分ずつ重ねた絵, お手本の線)"; }
