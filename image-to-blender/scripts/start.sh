#!/bin/zsh
# 人物の作業フォルダを作り, お手本と三面図を切り出す: start.sh 作業フォルダ 正面の絵 三面図 [align.py に渡す引数 (--crop など)]
# 三面図は, 人と人の間の背景で 3 つに切り, 左 = 正面, 右 = 左向きの真横として使う
source ${0:a:h}/env.sh; P=${1:a}; F=${2:a}; T=${3:a}; shift 3; $SCRIPTS/new.sh $P person || exit 1; cd $SCRIPTS; $PY align.py $P $F $@ || { rm -rf $P/{code,ref,out,cache} $P/look.json $P/frame.json; rmdir $P 2>/dev/null; echo '作業フォルダを片づけた。引数を直して, 同じ命令をもう一度流す'; exit 1; }
$PY - $T $P <<'Q'
import cv2,sys,numpy as np
I=cv2.imread(sys.argv[1]); h,w=I.shape[:2]; bg=np.median(I[:max(h//40,4)].reshape(-1,3),0); n=(np.abs(cv2.GaussianBlur(I,(0,0),2).astype(float)-bg).max(-1)>22)[:int(h*.6)].sum(0); C=[0]
for c in (w/3,w*2/3):  # 3 等分の線の近くで, 人が写っていない所のまん中を切る (3 等分だと鼻先が切れることがある)
    x=np.arange(int(c-.12*w),int(c+.12*w)); g=n[x]<=n[x].min()+2; r=np.split(x[g],np.where(np.diff(x[g])>1)[0]+1); r=max(r,key=len); C.append(int(r.mean()))
C.append(w); print('三面図を切った所 (幅 = 1)',[round(c/w,3) for c in C])
for i,k in ((0,'front'),(2,'side')): cv2.imwrite(sys.argv[2]+'/ref/turn_%s.png'%k, cv2.resize(I[:,C[i]:C[i+1]],None,fx=2,fy=2,interpolation=cv2.INTER_LANCZOS4))
Q
