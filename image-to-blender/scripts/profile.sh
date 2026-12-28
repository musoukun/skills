#!/bin/zsh
# 髪を外して真横から撮り, 三面図の横顔と同じ cm の目盛りで並べる: profile.sh 作業フォルダ
source ${0:a:h}/env.sh; P=${1:a}; cd $P/code; parts; take $P/out/prof.png --nohair --profile --spp 24 || exit 1
$PY - $P <<'Q'
import os,sys,cv2,json,numpy as np
sys.path.insert(0,os.environ['SCRIPTS']); from common import board
P=sys.argv[1]; q=90; wh=(13*q,17*q)
def grid(I):
    for y in range(-13,0): x=(y+13)*q; cv2.line(I,(x,0),(x,I.shape[0]),(255,255,0),1); cv2.putText(I,str(y),(x+2,12),0,.42,(0,0,255),1)
    for z in range(5,-13,-1): r=(5-z)*q; cv2.line(I,(0,r),(I.shape[1],r),(255,255,0),1); cv2.putText(I,str(z),(2,r-2),0,.42,(0,0,255),1)
    return I
d=json.load(open(P+'/warp.json'))['side']; w=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP; k=d['k']/q
A=cv2.warpAffine(cv2.imread(P+'/ref/turn_side.png'),np.float32([[k,0,d['col0']-13*d['k']],[0,k,d['row0']-5*d['k']]]),wh,flags=w); k=40/q
B=cv2.warpAffine(cv2.imread(P+'/out/prof.png'),np.float32([[k,0,0],[0,k,80]]),wh,flags=w); board(P+'/out/profile_grid.png',[('turn',grid(A)),('side',grid(B))])
Q
echo $P/out/profile_grid.png
