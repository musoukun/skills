"""数字を測る道具（目安。形はこの数字で直さず、並べた絵を目で見て直す）
  python measure.py color 30 肌=560,200 影=700,600     見本のその点の色 (r,g,b)。11x11 の真ん中の値
  python measure.py sky 0,24,40                        画面の左右の端で、高さごとの背景の色
  python measure.py band 0-39:4                        背景の明るい帯。project.json の band に貼れる形で出す（帯が 1 本の背景だけ）
  python measure.py motion                             見本と自作で、動きの大きさが違うコマと、絵が違うコマ"""
import sys,os,json,cv2,numpy as np
C=json.load(open('project.json',encoding='utf8'));W,H,N=C['width'],C['height'],C['frames'];OUT='out/'+os.environ.get('KOUT','frames')
L=lambda f:cv2.imread(f'reference/frames/{f:05d}.png')[:,:,::-1]
m=sys.argv[1] if len(sys.argv)>1 else sys.exit(__doc__)
if m=='color':
    a=L(int(sys.argv[2]))
    for q in sys.argv[3:]:
        k,p=q.split('=');x,y=map(int,p.split(','));print(k,[int(v) for v in np.median(a[max(0,y-5):y+6,max(0,x-5):x+6].reshape(-1,3),0)])
elif m=='sky':
    e=max(6,W//30)
    for f in map(int,sys.argv[2].split(',')):
        a=L(f);print(f,{y:[int(v) for v in np.median(np.concatenate([a[y-5:y+6,4:e],a[y-5:y+6,W-e:W-4]],1).reshape(-1,3),0)] for y in range(H//12,H-6,H//12)})
elif m=='band':
    from sheet import fr
    e=max(6,W//30);o=[];fs=fr(sys.argv[2])
    for f in fs:
        a=L(f).astype(float).mean(2);v=np.median(np.concatenate([a[:,4:e],a[:,W-e:W-4]],1),1);v=np.convolve(np.pad(v,H//40,mode='edge'),np.ones(2*(H//40)+1)/(2*(H//40)+1),'valid')
        q=slice(H//14,H-H//14);c=q.start+int(np.argmax(v[q]));up,dn=v[q.start:c+1].min(),v[c:q.stop].min();hu=c-next((y for y in range(c,q.start,-1) if v[y]<(v[c]+up)/2),q.start);hd=next((y for y in range(c,q.stop) if v[y]<(v[c]+dn)/2),q.stop)-c
        o.append([f,c,hu/.486,hd/.486,v[c]-min(up,dn)])
    k=max(z[4] for z in o)
    for z in o:print('  [%d, %d, %d, %d, %.2f],'%(z[0],z[1],z[2],z[3],z[4]/k),'  明るさの差 %.1f'%z[4])
elif m=='motion':
    s=(W//4,H//4);g=lambda d,f:cv2.resize(cv2.imread(f'{d}/{f:05d}.png',0),s).astype(float)
    F=[g('reference/frames',i) for i in range(N)];R=[g(OUT,i) for i in range(N)]
    d=sorted((abs(R[i]-R[i-1]).mean()-abs(F[i]-F[i-1]).mean(),i) for i in range(1,N));k=sorted(((abs(a-b).mean(),i) for i,(a,b) in enumerate(zip(F,R))),reverse=True)
    f=lambda z:' '.join(f'{i}({v:+.1f})' for v,i in z);print('自作だけ動きが大きい:',f(d[::-1][:12]));print('見本だけ動きが大きい:',f(d[:12]));print('絵の差が大きい:',f(k[:15]),' 平均',round(np.mean([v for v,_ in k]),2))
