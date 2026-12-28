"""最後の絵をお手本に重ねる。左から お手本 / 今 / 半分ずつ重ねた絵 / 今の絵にお手本の輪郭線(緑)。python over.py フォルダ 今の絵 出力 [左,上,幅,高さ(cm)] [列の幅 640]"""
import sys,json,cv2,numpy as np
P,now,out=sys.argv[1:4]; f=json.load(open(P+'/frame.json')); b=[float(v) for v in sys.argv[4].split(',')] if len(sys.argv)>4 else [f['cx']-f['w_cm']/2,f['cz']+f['h_cm']/2,f['w_cm'],f['h_cm']]; W=int(sys.argv[5]) if len(sys.argv)>5 else 640; H=int(W*b[3]/b[2])
def cut(p):
    I=cv2.imread(p); h,w=I.shape[:2]; K=w/f['w_cm']; x=(b[0]-f['cx'])*K+w/2; y=h/2-(b[1]-f['cz'])*K; s=W/(b[2]*K); return cv2.warpAffine(I,np.float32([[s,0,-x*s],[0,s,-y*s]]),(W,H),flags=cv2.INTER_AREA if s<1 else cv2.INTER_CUBIC)
A,B=cut(P+'/ref/canvas.png'),cut(now); g=cv2.bilateralFilter(cv2.cvtColor(A,cv2.COLOR_BGR2GRAY),9,40,9); e=cv2.dilate(cv2.Canny(g,30,80),np.ones((2,2))); C=B.copy(); C[e>0]=(0,255,0)
M=cv2.addWeighted(A,.5,B,.5,0); cm=W/b[2]
for I in (A,B,M,C):
    for v in np.arange(np.ceil(b[1]-b[3]),b[1]): y=int((b[1]-v)*cm); cv2.line(I,(0,y),(8,y),(255,255,0),1); cv2.putText(I,str(int(v)),(10,y+4),0,.4,(255,255,0),1)
    for v in np.arange(np.ceil(b[0]),b[0]+b[2]): x=int((v-b[0])*cm); cv2.line(I,(x,0),(x,8),(255,255,0),1)
from common import board; board(out,[('ref',A),('now',B),('mix',M),('line',C)])
