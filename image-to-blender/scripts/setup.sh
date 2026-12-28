#!/bin/zsh
# 要る物がそろっているかを調べる。--install を付けると, 無い物を入れる。
# 入れる前に, 出てきた一覧 (名前, 入手元, 大きさ) をユーザーに見せて, 入れてよいか聞く。
C=~/.cache/image-to-blender; V=$C/venv; H=${0:a:h}; I=$1; n=0; mkdir -p $C/base
app(){ for B in $BLENDER /Applications/Angelo.app/Contents/MacOS/Angelo /Applications/Blender.app/Contents/MacOS/Blender; do [[ -x $B ]] && return; done; B=; }
need(){ n=$((n+1)); echo "無い  $1"; echo "      入れ方: $2   ($3)"; [[ $I == --install ]] && { echo "      入れています…"; eval $2 2>&1 | tail -3; }; }
ZIP=human-base-meshes-bundle-v1.4.1.zip; URL=https://download.blender.org/demo/asset-bundles/human-base-meshes/$ZIP; SHA=811f43accbb31a88266d932f8f5563b2d13586fca0ba2693aad1f5fe582b3515
base(){ local T=$C/base/dl; mkdir -p $T; curl -sfL -o $T/$ZIP $URL && [[ $(shasum -a 256 $T/$ZIP | cut -d' ' -f1) == $SHA ]] || { echo "ダウンロードしたファイルが, 確かめてある物と違う。使わずに止めた"; rm -rf $T; return 1; }
  unzip -oq $T/$ZIP -d $T && mv "$(find $T -name human_base_meshes_bundle.blend | head -1)" $C/base/ && rm -rf $T; }
[[ $(uname) == Darwin && $(uname -m) == arm64 ]] && echo "ある  Apple シリコンの Mac" || echo "注意  このスクリプトは Apple シリコンの Mac 用。顔の点を取る処理 (Vision) と GPU の設定 (METAL) を置き換える必要がある"
command -v brew >/dev/null && echo "ある  Homebrew" || echo "無い  Homebrew  https://brew.sh の手順をユーザーに実行してもらう (管理者のパスワードが要る)"
xcrun -f swiftc >/dev/null 2>&1 && echo "ある  swiftc" || echo "無い  Xcode Command Line Tools  ユーザーに xcode-select --install を実行してもらう (画面の確認が出る)"
app; [[ -n $B ]] && echo "ある  ${B:t}  $($B --version | head -1)" || { need "Blender" "brew install --cask blender" "download.blender.org, 約 360MB, 3D を作って絵にする"; app; }
[[ ${B:t} == Angelo ]] || echo "任意  Angelo は無い。Blender の代わりに使える (downloads.angelo.studio, 約 338MB)。絵の出来は Blender と変わらない"
command -v uv >/dev/null && echo "ある  uv" || need "uv" "brew install uv" "Homebrew, 約 20MB, Python の置き場所を作る"
$V/bin/python -c "import cv2, numpy" 2>/dev/null && echo "ある  OpenCV と numpy" || need "OpenCV と numpy" "uv venv -q --clear $V && uv pip install -q --python $V/bin/python opencv-python-headless numpy" "pypi.org, 約 50MB, $V の中にだけ入る"
M=$C/base/human_base_meshes_bundle.blend
[[ -f $M || ( -f $C/base/base_male.npz && -f $C/base/base_female.npz ) ]] && echo "ある  公式の人体モデル" || need "公式の人体モデル (人物を作るときに使う)" base "download.blender.org, 約 51MB, CC0, 骨格・耳・首の元の形"
command -v ffmpeg >/dev/null && echo "ある  ffmpeg" || echo "任意  ffmpeg は無い。動画を作るときだけ要る: brew install ffmpeg (Homebrew, 約 50MB)"
command -v codex >/dev/null && echo "ある  codex (横や後ろの絵を描かせるときに使う)" || echo "任意  codex は無い。三面図は, ふだん使っている画像生成のサービスで作ってもらう"
if [[ $I == --install || $n == 0 ]]; then
  [[ -x $C/vision && $C/vision -nt $H/vision.swift ]] || xcrun swiftc -O $H/vision.swift -o $C/vision 2>&1 | grep error
  [[ -x $C/vision ]] && echo "ある  顔の点を取るプログラム"
  for k in male female; do  # 人体モデルを, このスキルが使う形に変える (1 体 10 秒くらい, 最初の 1 回だけ)
    [[ -f $C/base/base_$k.npz ]] && continue; T=$(mktemp -d); cp $H/../assets/kit/*.py $H/../assets/person/*.py $T/; HS=$T $B -b $M --python $H/prep_base.py -- $k $C/base > $C/base/$k.log 2>&1; rm -rf $T
    [[ -f $C/base/base_$k.npz ]] || { echo "人体モデル ($k) を変えられなかった。$C/base/$k.log の終わり:"; tail -5 $C/base/$k.log; }
  done
  [[ -f $C/base/base_male.npz && -f $C/base/base_female.npz ]] && echo "ある  使える形にした人体モデル (男性, 女性)"
  $B -b --factory-startup --python-expr "import bpy;p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='METAL';p.get_devices();print('ある  GPU', [d.name for d in p.devices if d.type=='METAL'])" 2>&1 | grep GPU
fi
