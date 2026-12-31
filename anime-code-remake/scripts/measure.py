"""数字を測る道具（目安。形はこの数字で直さず、並べた絵を目で見て直す）
  python measure.py color 30 肌=560,200 影=700,600     見本のその点の色 (r,g,b)。11x11 の真ん中の値
  python measure.py sky 0,24,40                        画面の左右の端で、高さごとの背景の色
  python measure.py band 0-39:4                        背景の明るい帯。project.json の band に貼れる形で出す（帯が 1 本の背景だけ）
  python measure.py ink 30                             線の色と、細かいざらつき・大きいむらを、見本と自作で比べる。ink と finish を決めるのに使う
  python measure.py where [0-39] [個数]                 見本と違う場所を、大きい順に。そのまま使える拡大の命令も出す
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
elif m=='ink':
    f=int(sys.argv[2]);r=L(f);p=f'{OUT}/{f:05d}.png';A=[('見本',r)]+([('自作',cv2.imread(p)[:,:,::-1])] if os.path.exists(p) else [])
    for k,a in A:
        a=a[H//14:].astype(np.float32);g=a.mean(2);d=g<=np.percentile(g,.3);s=cv2.GaussianBlur(g,(0,0),1.5);b=cv2.GaussianBlur(g,(0,0),12)
        e=cv2.blur(np.abs(cv2.Sobel(s,cv2.CV_32F,1,0))+np.abs(cv2.Sobel(s,cv2.CV_32F,0,1)),(9,9));q=e<np.percentile(e,50)
        print(k,'線の色',[int(v) for v in np.median(a[d],0)],' 暗い線の面積 %.2f%%'%(100*(g<45).mean()),' 細かいざらつき %.2f'%(g-s)[q].std(),' 大きいむら %.2f'%(s-b)[q].std())
elif m=='where':
    from sheet import fr
    fs=[f for f in fr(sys.argv[2] if len(sys.argv)>2 else f'0-{N-1}') if os.path.exists(f'{OUT}/{f:05d}.png')];n=int(sys.argv[3]) if len(sys.argv)>3 else 12;z=[];s=max(W//5,8)
    for f in fs:
        a,b=[cv2.GaussianBlur(x[:,:,::-1].astype(np.float32),(0,0),2) for x in(L(f)[:,:,::-1],cv2.imread(f'{OUT}/{f:05d}.png'))];q=cv2.boxFilter(np.abs(a-b).mean(2),-1,(s,s))[s//2:H-s//2:s//4,s//2:W-s//2:s//4]
        for _ in range(3):
            j,i=np.unravel_index(q.argmax(),q.shape);z.append((q[j,i],f,i*(s//4),j*(s//4)));q[max(0,j-3):j+4,max(0,i-3):i+4]=0
    o=[]
    for v,f,x,y in sorted(z,reverse=True):
        if all(abs(f-g)>2 or abs(x-X)+abs(y-Y)>s for _,g,X,Y in o):o.append((v,f,x,y))
        if len(o)==n:break
    for v,f,x,y in o:print(f'{f:4d} コマ目 x={x}〜{x+s} y={y}〜{y+s} 差 {v:.1f}   sheet.py cmp w{f} {f} 900 {x},{y},{x+s},{y+s}')
elif m=='motion':
    s=(W//4,H//4);g=lambda d,f:cv2.resize(cv2.imread(f'{d}/{f:05d}.png',0),s).astype(float)
    F=[g('reference/frames',i) for i in range(N)];R=[g(OUT,i) for i in range(N)]
    d=sorted((abs(R[i]-R[i-1]).mean()-abs(F[i]-F[i-1]).mean(),i) for i in range(1,N));k=sorted(((abs(a-b).mean(),i) for i,(a,b) in enumerate(zip(F,R))),reverse=True)
    f=lambda z:' '.join(f'{i}({v:+.1f})' for v,i in z);print('自作だけ動きが大きい:',f(d[::-1][:12]));print('見本だけ動きが大きい:',f(d[:12]));print('絵の差が大きい:',f(k[:15]),' 平均',round(np.mean([v for v,_ in k]),2))
