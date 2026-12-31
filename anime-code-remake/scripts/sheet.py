"""見るための道具。見本を開くのは、ここと prep.py・measure.py・export.py だけ。描画側（engine.py・film.py）は見本を読まない。
  python sheet.py view 名前 24,30 [x0,y0,x1,y1] [倍率] [方眼の間隔]   見本に方眼を重ねる（座標を読む）
  python sheet.py cmp  名前 24,30,40-60:5 [1コマの幅] [x0,y0,x1,y1]     上=見本 下=自作 で並べる
  python sheet.py ref  名前 0-495:12 [1コマの幅]                       見本だけを並べる（全体を見る）
  python sheet.py mine 名前 0-495:12 [1コマの幅]                       自作だけを並べる
view の数字は倍率、ほかの 3 つの数字は 1 コマの幅（px）。
絵は sheet/名前.png に出る。"""
import cv2,sys,os,json,numpy as np
C=json.load(open('project.json',encoding='utf8'));W,H,N=C['width'],C['height'],C['frames'];OUT='out/'+os.environ.get('KOUT','frames')
def fr(a):
    o=[]
    for q in a.split(','):
        if '-' in q:
            r,*st=q.split(':');u,v=map(int,r.split('-'));o+=range(u,min(v,N-1)+1,int(st[0]) if st else 1)
        else:o.append(int(q))
    return o
def load(d,f):
    a=cv2.imread(f"{d}/{f:05d}.png")
    if a is None:a=np.full((H,W,3),60,np.uint8);cv2.putText(a,'NOT DRAWN',(W//8,H//2),0,W/400,(80,80,255),3)
    return a
def tag(a,t):cv2.putText(a,t,(5,a.shape[0]-8),0,.6,(0,0,0),4);cv2.putText(a,t,(5,a.shape[0]-8),0,.6,(0,255,255),2);return a
def grid(a,x0,y0,step,z):
    h,w=a.shape[:2]
    for x in range(-(-x0//step)*step,x0+int(w/z)+1,step):
        X=int((x-x0)*z);cv2.line(a,(X,0),(X,h),(0,255,0) if x%(step*5) else (0,0,255),1);cv2.putText(a,str(x),(X+2,10),0,.38,(0,255,255),1)
    for y in range(-(-y0//step)*step,y0+int(h/z)+1,step):
        Y=int((y-y0)*z);cv2.line(a,(0,Y),(w,Y),(0,255,0) if y%(step*5) else (0,0,255),1);cv2.putText(a,str(y),(1,Y-2),0,.38,(0,255,255),1)
    return a
def wrap(cells,limit=1950):
    k=max(1,limit//cells[0].shape[1]);rows=[cells[i:i+k] for i in range(0,len(cells),k)];b=np.zeros_like(cells[0])
    return np.vstack([np.hstack(r+[b]*(min(k,len(cells))-len(r))) for r in rows])
if __name__=="__main__":
    if len(sys.argv)<4:sys.exit(__doc__)
    m,out,fs=sys.argv[1],sys.argv[2],fr(sys.argv[3]);A=sys.argv[4:];box=[0,0,W,H]
    if m=='view':
        q=[v for v in A if ',' in v];A=[v for v in A if ',' not in v]     # 範囲は、倍率の前でも後でもよい
        if q:box=[int(v) for v in q[0].split(',')]
        z=float(A[0]) if A else 1.
        if z>12:sys.exit(f'view の数字は倍率です（{z:g} 倍になっています）。幅ではなく、1〜6 くらいで指定してください')
        st=int(A[1]) if len(A)>1 else (100 if z<1.6 else 50 if z<2.6 else 20);t=[]
        for f in fs:
            a=load('reference/frames',f)[box[1]:box[3],box[0]:box[2]];t.append(tag(grid(cv2.resize(a,None,fx=z,fy=z,interpolation=cv2.INTER_CUBIC),box[0],box[1],st,z),f'f{f}'))
    else:
        w=int(A[0]) if A else 300
        if len(A)>1:box=[int(v) for v in A[1].split(',')]
        h=round(w*(box[3]-box[1])/(box[2]-box[0]))
        c=lambda d,f,n:tag(cv2.resize(load(d,f)[box[1]:box[3],box[0]:box[2]],(w,h),interpolation=cv2.INTER_AREA if w<box[2]-box[0] else cv2.INTER_CUBIC),f'{n} {f}')
        t=[np.vstack([c('reference/frames',f,'ref'),c(OUT,f,'mine')]) if m=='cmp' else c(OUT,f,'mine') if m=='mine' else c('reference/frames',f,'ref') for f in fs]
    os.makedirs('sheet',exist_ok=True);im=wrap(t);cv2.imwrite(f'sheet/{out}.png',im);print(f'sheet/{out}.png',im.shape[1],'x',im.shape[0])
    if max(im.shape[:2])>2000:print('大きいので、開くと縮んで見えます。細部を見るときは、コマ数か範囲を減らしてください')
