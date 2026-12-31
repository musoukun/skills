"""手書きの制御点 → 曲線 → セル塗り＋墨線 で 1 コマを描くエンジン。見本の画素は一切読まない。
描画データ（shots/*.txt）の書き方は references/format.md にある。
サイズ・色は、作業フォルダの project.json から読む（film.py が setup() を呼ぶ）。
"""
import re,math,functools,numpy as np,skia
W,H=720,1280
# 材質の色は (地, 影, 濃い影, 明るい面)。project.json の "materials" で足す・上書きする
MAT={
 'tan':((200,160,139),(161,124,106),(134,102,87),(226,190,170)),
 'tand':((168,130,112),(136,104,89),(112,86,73),(198,160,140)),
 'tanin':((150,117,101),(126,96,83),(105,80,70),(170,135,118)),
 'sole':((118,88,73),(95,70,60),(80,58,50),(140,108,92)),
 'skin':((254,230,217),(246,203,183),(232,176,155),(255,244,236)),
 'skind':((246,205,186),(236,184,163),(222,162,142),(254,228,214)),
 'white':((250,245,238),(222,212,202),(196,186,176),(255,254,250)),
 'whsh':((222,213,204),)*4,'frl':((150,138,132),)*4,
 'coat':((180,187,201),(149,155,169),(120,126,140),(204,212,226)),
 'coatd':((119,125,134),(100,107,117),(84,90,100),(140,148,158)),
 'grey':((190,184,180),(162,155,151),(140,134,130),(222,216,210)),
 'belt':((222,156,124),(184,114,86),(142,80,58),(252,208,176)),
 'beltd':((170,104,76),(140,82,60),(116,66,48),(200,130,100)),
 'pouch':((166,104,80),(132,79,61),(100,56,43),(206,152,128)),
 'gold':((226,186,118),(192,148,88),(160,116,58),(255,238,178)),
 'goldglow':((250,218,130),(226,178,88),(194,142,62),(255,248,210)),
 'grip':((236,217,180),(200,176,138),(170,146,110),(250,238,212)),
 'cors':((121,95,84),(94,71,62),(64,45,40),(196,156,140)),
 'hair':((253,234,205),(233,207,170),(208,178,140),(255,250,234)),
 'hairb':((214,178,128),(190,152,106),(160,124,84),(236,204,158)),
 'eyew':((250,248,246),(222,214,214),(200,190,190),(255,255,255)),
 'iris':((132,152,184),(84,100,132),(52,62,88),(180,196,220)),
 'ink':((34,24,26),(34,24,26),(20,14,16),(80,60,60)),
 'glint':((255,255,255),)*4, 'blush':((250,190,172),)*4, 'peach':((236,216,205),)*4,
 'lace':((180,152,136),(150,122,108),(120,96,84),(210,186,170)),
 'laced':((74,52,46),(60,42,38),(50,36,32),(100,76,68)),
 'eyelet':((232,200,176),(200,160,138),(160,124,104),(250,226,206)),
 'milk':((254,247,240),(246,218,200),(230,190,170),(255,255,255)),
 'floor':((24,36,54),)*4,
 'irisk':((58,52,60),)*4,'irisd':((104,122,150),(80,96,122),(66,78,100),(136,152,176)),'irisl':((166,180,200),(134,150,174),(110,126,148),(196,206,220)),'pupil':((78,90,110),)*4,'eyewd':((226,220,222),)*4,'blushl':((226,160,142),)*4,
 'lash':((60,46,46),(46,34,34),(40,30,30),(122,88,78)),'brow':((230,212,180),(206,184,150),(180,160,130),(240,226,200)),
 'skinl':((190,136,118),)*4,'hairl':((150,120,92),)*4,'shine':((255,254,250),)*4,
 'cuff':((122,127,136),(102,108,118),(86,92,102),(140,148,158)),
 'wet':((184,190,204),(152,157,172),(128,133,148),(236,240,248)),
 'eye':((112,136,176),(66,84,122),(40,50,78),(170,196,226)),
 'shadow':((22,30,48),)*4,
}
INK=(26,18,20);LW=[1.];SC=[1.]
FIN={'soft':.45,'grain':.45,'blotch':2.5,'hatch':.2}   # 仕上げ: 全体のぼかし px / 細かいざらつき / 大きいむら / 背景の斜めの筆目
SOFT={'floor':((20,30,47),105,10),'blush':((250,170,150),112,None),'shine':((255,254,250),220,2.5)}
NOAUTO={'whsh','frl','irisk','irisd','irisl','pupil','lash','brow','tanin','sole','iris','ink','glint','blush','peach','shadow','eyew','coatd','grey','cuff','eye','lace','laced','eyelet'}
AUTO={'skin':.75,'hair':.8,'white':.9}
def setup(cfg):
    """project.json の中身を受け取って、サイズと材質を差し替える"""
    global W,H,INK
    W,H=cfg['width'],cfg['height'];paper.cache_clear()
    FIN.update(cfg.get('finish',{}))
    if 'ink' in cfg:INK=tuple(cfg['ink']);MAT['ink']=(INK,)*4
    for k,(c,a,b) in cfg.get('soft',{}).items():SOFT[k]=(tuple(c),a,b);MAT[k]=(tuple(c),)*4;NOAUTO.add(k)
    for k,v in cfg.get('materials',{}).items():
        v=[tuple(c) for c in v] if isinstance(v[0],list) else [tuple(v)]
        if len(v)==1:MAT[k]=tuple(v*4);NOAUTO.add(k)      # 1色だけなら、影を付けない平らな塗り
        else:MAT[k]=tuple(v+[v[-1]]*(4-len(v)));NOAUTO.discard(k)
    NOAUTO.update(cfg.get('flat',[]))
def col(c,a=255): return skia.Color(int(c[0]),int(c[1]),int(c[2]),int(a))
# ---------- spline ----------
def spline(P,C,closed,step=3.0):
    P=np.asarray(P,float);n=len(P)
    if n<3:return P
    if -1 in C:     # o の付いた点は、両脇に点を足して丸い端にする
        Q=[];K=[]
        for i in range(n):
            if C[i]==-1 and (closed or 0<i<n-1):
                l,r=P[i-1],P[(i+1)%n];m=P[i]-(l+r)/2;Q+=[P[i]-m*.1-(r-l)*.22,P[i],P[i]-m*.1+(r-l)*.22];K+=[-1]*3
            else:Q.append(P[i]);K.append(C[i])
        P=np.array(Q);C=K
    a=P-np.roll(P,1,0);b=np.roll(P,-1,0)-P;an=np.degrees(np.abs(np.angle((b[:,0]+1j*b[:,1])*np.conj(a[:,0]+1j*a[:,1]))))
    per=np.hypot(*a.T).sum();C=[int(c==1 or (c==0 and t>72 and per>70 and n>6)) for c,t in zip(C,an)]   # c=1 角 / 0 おまかせ / -1 角にしない
    if closed:
        if any(C):
            k=[i for i in range(n) if C[i]][0];P=np.roll(P,-k,0);C=list(C[k:])+list(C[:k])
            P=np.vstack([P,P[:1]]);C=C+[1]
        else:
            q=np.vstack([P[-1:],P,P[:2]]);return _cr(q,step)
    else: C=list(C);C[0]=C[-1]=1
    out=[];i=0;m=len(P)
    while i<m-1:
        j=i+1
        while j<m-1 and not C[j]:j+=1
        seg=P[i:j+1]
        if len(seg)==2: a=seg
        else:
            q=np.vstack([2*seg[0]-seg[1],seg,2*seg[-1]-seg[-2]]);a=_cr(q,step)
        out.append(a if i==0 else a[1:]);i=j
    return np.vstack(out)
def _cr(q,step):
    out=[]
    for i in range(1,len(q)-2):
        p0,p1,p2,p3=q[i-1:i+3]
        d1=max(np.hypot(*(p1-p0))**.5,1e-3);d2=max(np.hypot(*(p2-p1))**.5,1e-3);d3=max(np.hypot(*(p3-p2))**.5,1e-3)
        m1=((p1-p0)/d1-(p2-p0)/(d1+d2)+(p2-p1)/d2)*d2;m2=((p2-p1)/d2-(p3-p1)/(d2+d3)+(p3-p2)/d3)*d2
        n=max(3,min(40,int(d2*d2/step)));u=np.linspace(0,1,n,endpoint=False)[:,None]
        out.append((2*u**3-3*u**2+1)*p1+(u**3-2*u**2+u)*m1+(-2*u**3+3*u**2)*p2+(u**3-u**2)*m2)
    out.append(q[-2:-1]);return np.vstack(out)
def resample(a,n,closed):
    if closed and np.hypot(*(a[0]-a[-1]))>.01:a=np.vstack([a,a[:1]])
    s=np.r_[0,np.cumsum(np.hypot(*np.diff(a,axis=0).T))]
    if s[-1]<1e-6:return np.repeat(a[:1],n,0)
    u=np.linspace(0,s[-1],n,endpoint=not closed)
    return np.c_[np.interp(u,s,a[:,0]),np.interp(u,s,a[:,1])]
def align(a,b):
    """閉じた形bを、aといちばん自然に対応する始点と向きに並べ替える"""
    ca=a-a.mean(0);cb0=b-b.mean(0);best=None
    ar=lambda q:np.sum(q[:,0]*np.roll(q[:,1],-1)-q[:,1]*np.roll(q[:,0],-1))
    if ar(ca)*ar(cb0)<0:b=b[::-1];cb0=cb0[::-1]
    za=ca[:,0]+1j*ca[:,1];zb=cb0[:,0]+1j*cb0[:,1]
    cc=np.fft.ifft(np.conj(np.fft.fft(za))*np.fft.fft(zb)).real
    return np.roll(b,-int(np.argmax(cc)),0)
# ---------- parse ----------
class E:
    __slots__=('k','w','pts','cor','name','mat','par')
    def __init__(s,k,w,pts,cor,name,mat,par): s.k,s.w,s.pts,s.cor,s.name,s.mat,s.par=k,w,pts,cor,name,mat,par
    def xf(s,f):
        if s.k=='D':
            p=s.pts.copy();sc=f(np.array([[0,0],[1,0.]]));v=sc[1]-sc[0];g=np.hypot(*v)
            p[:,:2]=f(p[:,:2]);p[:,2:4]*=g;p[:,4]+=math.degrees(math.atan2(v[1],v[0]));return E(s.k,s.w,p,s.cor,s.name,s.mat,s.par)
        q=f(np.array([[0,0],[1,0],[0,1.]]));g=math.sqrt(abs(np.linalg.det(np.array([q[1]-q[0],q[2]-q[0]]))))
        return E(s.k,s.w*(g**.75 if s.w<4.5 and s.k in 'PlLkRS' else g),f(s.pts),s.cor,s.name,s.mat,s.par)
def pts(t):
    t=t.replace(';',' ')
    P=[];C=[]
    for q in t.split():
        c={'c':1,'o':-1}.get(q[-1],0);x,y=q.rstrip('co').split(',');P.append((float(x),float(y)));C.append(c)
    return np.array(P,float).reshape(-1,2),C
def sim(s,rot,cx,cy,tx,ty,sx=1):
    r=math.radians(rot);R=np.array([[math.cos(r),-math.sin(r)],[math.sin(r),math.cos(r)]])*s
    return lambda p:(np.asarray(p,float)-[cx,cy])*[sx,1]@R.T+[cx+tx,cy+ty]
def quad(src,dst):
    (x0,y0,x1,y1),d=src,np.array(dst,float)
    A=[];B=[]
    for (x,y),(u,v) in zip([(x0,y0),(x1,y0),(x1,y1),(x0,y1)],d):
        A+=[[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]];B+=[u,v]
    h=np.linalg.solve(np.array(A,float),np.array(B,float))
    def f(p):
        p=np.asarray(p,float);w=h[6]*p[:,0]+h[7]*p[:,1]+1
        return np.c_[(h[0]*p[:,0]+h[1]*p[:,1]+h[2])/w,(h[3]*p[:,0]+h[4]*p[:,1]+h[5])/w]
    return f
def pen(nm,mat,w,p,c,flag='',n=26):
    """入りと抜きのある線を、細長い閉じた形として作る。flag: - 両端そのまま / < 始まりだけ細い / > 終わりだけ細い"""
    a=resample(spline(p,c,False),n,False);L=max(np.hypot(*np.diff(a,axis=0).T).sum(),1e-3)
    g=np.gradient(a,axis=0);g/=np.hypot(*g.T)[:,None]+1e-6;q=np.c_[-g[:,1],g[:,0]];s=np.linspace(0,L,n);T=min(70,L*.5);r=np.ones(n)
    if flag in('','<'):r=np.minimum(r,.22+.78*np.clip(s/T,0,1)**.7)
    if flag in('','>'):r=np.minimum(r,.22+.78*np.clip((L-s)/T,0,1)**.7)
    r=r*(1+.10*np.sin(s*.045+hash_(nm)%7))*w/2;z=np.vstack([a+q*r[:,None],(a-q*r[:,None])[::-1]]);k=[0]*(2*n)
    k[0]=k[n-1]=k[n]=k[-1]=1;return [E('P',0,z,k,nm,mat,None)]
def tuft(nm,mat,W0,p,c,r0=.5,edge=1.8):
    """先の尖った毛束。中心線（根元→毛先）と幅から、塗りと左右の細い線を作る。根元は開いたまま"""
    a=resample(spline(p,c,False),16,False);g=np.gradient(a,axis=0);g/=np.hypot(*g.T)[:,None]+1e-6;q=np.c_[-g[:,1],g[:,0]];u=np.linspace(0,1,16)
    w=W0/2*(r0+(1-r0)*np.sin(np.pi/2*np.clip(u/.4,0,1)))*(1-u**2.2);A=a+q*w[:,None];B=a-q*w[:,None]
    o=[E('P',0,np.vstack([A[:-1],a[-1:],B[:-1][::-1]]),[1]+[0]*14+[1]+[0]*14+[1],nm,mat,None)]
    if edge:o+=pen(nm+'_a','ink',edge,A,[0]*16)+pen(nm+'_b','ink',edge*.85,B,[0]*16)
    return o
GROUPS={}
def parse(text,name='shots'):
    """描画データを読む。書き間違いは、ファイル名・行番号・その行を付けて知らせる"""
    at=[0,'']
    try:return _parse(text,at)
    except Exception as e:raise ValueError(f"{name} の {at[0]} 行目が読めません（{type(e).__name__}: {e}）\n  → {at[1][:160]}") from e
def _parse(text,at):
    keys={};cur=None;par=None;cnt={};stash=None
    for no,ln in enumerate(text.splitlines(),1):
        at[:]=[no,ln];ln=ln.split('#')[0].strip()
        if not ln:continue
        if ln[0] in '@' or ln.startswith('G '):
            if stash:stash[0].extend(stash[1]);stash=None
            cnt={};par=None
            if ln[0]=='G': cur=GROUPS[ln[2:].strip()]=[]; continue
            m=re.match(r'@(\d+)(?:\s*=\s*@(\d+)\s*([-\d.,]*))?(\s*\+)?',ln);f=int(m[1])
            if m[2]:
                v=[float(x) for x in m[3].split(',')] if m[3] else [1,0,0,0,0,0]
                g=sim(*v);keys[f]=[e.xf(g) for e in keys[int(m[2])]]
            else: keys[f]=[]
            cur=keys[f];
            for e in cur: cnt[(e.par or '',e.k)]=cnt.get((e.par or '',e.k),0)+1
            continue
        if ln[0]=='^':   # ^ name : この部品より後ろ（奥）に差し込む / ^ だけで最前面へ戻る
            nm=ln[1:].strip();
            if nm:
                i=[j for j,e in enumerate(cur) if e.name==nm][0];tail=cur[i:];del cur[i:];stash=(cur,tail)
            else:
                stash[0].extend(stash[1]);stash=None
            continue
        if ln[0]=='-':   # 部品を消す: - name*
            pat=ln[1:].strip().rstrip('*');cur[:]=[e for e in cur if not (e.name.startswith(pat) or (e.par or '').startswith(pat))];continue
        hd,_,bd=ln.partition(':');h=hd.split();k=h[0][0]
        if k=='U':
            g=GROUPS[h[1]];pre=(h[2] if len(h)>2 else h[1])+'.'
            if len(h)>3 and h[3]=='2': # U group pre 2 ax,ay,bx,by [太さ]: A B  二点を合わせて置く
                q=[float(v) for v in h[4].split(',')];a,b=complex(*q[:2]),complex(*q[2:]);d=pts(bd)[0];A,B=complex(*d[0]),complex(*d[1]);z=(B-A)/(b-a);kx=float(h[5]) if len(h)>5 else 1.;ax=(b-a)/abs(b-a)
                def fn(p,a=a,A=A,z=z,kx=kx,ax=ax):
                    p=np.asarray(p,float);w=(p[:,0]+1j*p[:,1]-a)/ax;w=(w.real+1j*w.imag*kx)*ax*z+A;return np.c_[w.real,w.imag]
            elif len(h)>3: # U group pre q x0,y0,x1,y1: 四隅
                fn=quad([float(v) for v in h[4].split(',')],pts(bd)[0])
            else:
                v=[float(x) for x in bd.split(',')];fn=sim(v[0],v[1],0,0,v[2],v[3],v[4] if len(v)>4 else 1)
            for e in g:
                e2=e.xf(fn);e2.name=pre+e.name;e2.par=pre+e.par if e.par else None;cur.append(e2)
            continue
        if k in 'FHX' and not h[0][1:]:
            p,_=pts(bd) if k!='X' else (None,None)
            def add(kk,w,q,nm,mt,pr): cur.append(E(kk,w,np.asarray(q,float),[0]*len(q),nm,mt,pr))
            if k=='F':      # F name mat amp n [seed]: 付け根の線。進む向きの左へフリルを立てる
                nm,mt,amp,nn=h[1],h[2],float(h[3]),int(h[4]);sd=int(h[5]) if len(h)>5 else hash_(nm)%97;rg=np.random.default_rng(sd)
                M=8;b0=resample(spline(p,[0]*len(p),False),400,False);wj=rg.uniform(.6,1.45,nn);cw=np.r_[0,np.cumsum(wj)]/wj.sum()*399;ux=np.interp(np.arange(nn*M+1)/M,np.arange(nn+1),cw);b=np.c_[np.interp(ux,np.arange(400),b0[:,0]),np.interp(ux,np.arange(400),b0[:,1])];g=np.gradient(b,axis=0);L=np.hypot(*g.T)[:,None]+1e-6;g=g/L;nr=np.c_[g[:,1],-g[:,0]]
                wd=float(L.mean())*M;ra=rg.uniform(.6,1.3,nn+1);ph=(np.arange(nn*M+1)%M)/M;ix=np.minimum(np.arange(nn*M+1)//M,nn-1);rr=ra[ix]*np.where(ph==0,1,1)
                en=np.clip(np.minimum(ux,399-ux)/60,0,1)*.4+.6;hgt=amp*en*(.58+.42*np.sin(np.pi*ph)**.42*rr);sh=(-.3*np.sin(2*np.pi*ph)*np.where(ix%3==1,.55,1)+.1*np.sin(np.pi*ph)*np.where(ix%2==0,1,-1))*np.hypot(*np.gradient(b,axis=0).T)*M
                o=b+nr*hgt[:,None]+g*sh[:,None];lw=float(h[6]) if len(h)>6 else 2.6;bi=b-nr*max(amp*.26,lw*1.2)
                add('P',lw,np.vstack([bi,o[::-1]]),nm,mt,None)
                add('n',lw*5,bi,f'{nm}/n0',None,nm)
                add('c',lw*.62,resample(b,nn*3+1,False),f'{nm}/c0','frl',nm)
                for i in range(nn+1):
                    j=min(i*M,nn*M);r1=rg.uniform(.0,.2);H=amp*en[j]*.58
                    s2=1 if i%2 else -1;j2=int(np.clip(j+s2*M*.3,0,nn*M))
                    add('q',0,[o[j],b[j]+nr[j]*H*.5+g[j]*wd*.05*s2,b[j]+nr[j]*H*.08,b[j2]+nr[j2]*H*.12,b[j2]+nr[j2]*H*.6-g[j2]*wd*.08*s2],f'{nm}/qs{i}','whsh',nm)
                    add('L',lw*.62,[o[j],b[j]+nr[j]*H*.55+g[j]*wd*.05*s2,b[j]+nr[j]*H*r1],f'{nm}/La{i}',None,nm)
                    if i<nn and i%2==0:
                        m=j+M//2;add('L',lw*.45,[b[m],b[m]+nr[m]*amp*rg.uniform(.2,.42)+g[m]*wd*rg.uniform(-.1,.1)],f'{nm}/Lb{i}',None,nm)
                par=nm
            elif k=='H':    # H len n [seed] [w]: 付け根の線。直前のPに、進む向きの右へギャザーの短い線と影を入れる
                ln,nn=float(h[1]),int(h[2]);sd=int(h[3]) if len(h)>3 else 5;lw=float(h[4]) if len(h)>4 else 1.8;rg=np.random.default_rng(sd)
                b=resample(spline(p,[0]*len(p),False),nn*4+1,False);g=np.gradient(b,axis=0);g/=np.hypot(*g.T)[:,None]+1e-6;nr=np.c_[-g[:,1],g[:,0]];ce=b.mean(0)+nr.mean(0)*ln*1.6
                for i in range(nn):
                    j=i*4+int(rg.integers(0,4));l=ln*rg.uniform(.45,1.15);u=nr[j]*.55+(ce-b[j])/max(np.hypot(*(ce-b[j])),1)*.1+np.array([0,.35*np.sign(nr[j][1]+1e-6)]);cv=np.array([-u[1],u[0]])*np.sign(b[j][0]-ce[0])*-.12*np.sign(u[1]+1e-6)
                    l*=.72;A=b[j]+nr[j]*l*.06;cx=cv*l*rg.uniform(.5,1.2);sd2=np.array([-u[1],u[0]])*l*rg.uniform(.09,.17)*(1 if i%2 else -1)
                    if i%3!=2:add('q',0,[A,A+u*l*.45+cx+sd2,A+u*l,A+u*l*.5+cx-sd2*.3],f'{par}/qh{sd}_{i}','whsh',par)
                    add('L',lw*.7,[A,A+u*l*.5+cx-sd2*.3,A+u*l*1.03],f'{par}/H{sd}_{i}',None,par)
            else:           # X name w: cx,cy,横,縦 ... 編み上げのひも
                nm,lw=h[1],float(h[2])
                for i,q in enumerate(bd.split()):
                    x,y,a,b=[float(v) for v in q.split(',')];a/=2;b/=2
                    for t,sg in enumerate((1,-1)):
                        d=np.array([a*sg*2,b*2]);d/=np.hypot(*d);n=np.array([-d[1],d[0]])*lw/2;A=np.array([x-a*sg,y-b]);B=np.array([x+a*sg,y+b])
                        cur.append(E('P',max(1.2,lw*.28),np.array([A+n,A-n,B-n,B+n]),[1]*4,f'{nm}{i}{t}','lace' if lw>4 else 'laced',None))
                    if lw>4:
                        for t,(u,v) in enumerate([(-a,-b),(a,-b),(-a,b),(a,b)]):
                            z=np.linspace(0,2*np.pi,9)[:-1];cur.append(E('P',lw*.32,np.c_[x+u+np.cos(z)*lw*.62,y+v+np.sin(z)*lw*.62],[0]*8,f'{nm}{i}e{t}','eyelet',None))
            continue
        if h[0] in('I','T'):
            p,c=pts(bd);cur+=(pen(h[1],h[2],float(h[3]),p,c,h[4] if len(h)>4 else '') if k=='I' else tuft(h[1],h[2],float(h[3]),p,c,*[float(v) for v in h[4:6]]));par=h[1];continue
        m=re.match(r'([a-zA-Z])(?:\[(\w+)\])?([\d.]*)$',h[0]);w=float(m[3]) if m[3] else None
        if k in 'PRDS':
            if k=='P': name,mat=h[1],h[2];w=float(h[3]) if len(h)>3 else 3.0;par=name
            elif k in 'RS': name,mat=h[1],h[2];w=float(h[3])
            else: mat=h[1];name=f"D{mat}{cnt.get(('D',mat),0)}";cnt[('D',mat)]=cnt.get(('D',mat),0)+1;w=0
            if k=='D': p=np.array([[float(v) for v in q.split(',')] for q in bd.split()]);c=[]
            else: p,c=pts(bd)
            cur.append(E(k,w,p,c,name,mat,None));continue
        dw={'l':2.2,'L':2.2,'k':1.8,'n':20,'t':8,'w':5,'c':6}.get(k,0)
        n=cnt.get((par,k),0);cnt[(par,k)]=n+1
        p,c=pts(bd);cur.append(E(k,w if w else dw,p,c,f"{par}/{k}{n}",m[2],par))
    if stash:stash[0].extend(stash[1])
    return keys
# ---------- tween ----------
def cr1(a,b,c,d,ta,tb,tc,td,t):
    u=(t-tb)/(tc-tb);h=tc-tb
    m1=(c-a)/(tc-ta)*h if ta!=tb else (c-b);m2=(d-b)/(td-tb)*h if tc!=td else (c-b)
    return (2*u**3-3*u**2+1)*b+(u**3-2*u**2+u)*m1+(-2*u**3+3*u**2)*c+(u**3-u**2)*m2
def tween0(keys,f,hold=()):
    ks=sorted(keys)
    if f in keys:return keys[f]
    if f<=ks[0]:return keys[ks[0]]
    if f>=ks[-1]:return keys[ks[-1]]
    i=[j for j in range(len(ks)-1) if ks[j]<f<ks[j+1]][0]
    b,c=ks[i],ks[i+1];a=ks[i-1] if i else b;d=ks[i+2] if i+2<len(ks) else c;t=(f-b)/(c-b)
    M={k:{e.name:e for e in keys[k]} for k in {a,b,c,d}}
    order=keys[b] if t<.5 else keys[c];out=[]
    for e0 in order:
        n=e0.name;eb,ec=M[b].get(n),M[c].get(n)
        if eb is None or ec is None or eb.k!=ec.k:
            if e0.k=='D':
                q=e0.pts.copy();s=abs(t-.5)*2;q[:,2:4]*=s;out.append(E('D',0,q,[],n,e0.mat,None))
            else: out.append(e0)
            continue
        ea,ed=M[a].get(n,eb),M[d].get(n,ec)
        if ea.k!=eb.k:ea=eb
        if ed.k!=ec.k:ed=ec
        w=eb.w+(ec.w-eb.w)*t
        ta=a if ea is not eb else b;td=d if ed is not ec else c
        if e0.k=='D':
            if eb.pts.shape!=ec.pts.shape:out.append(e0);continue
            q=eb.pts+(ec.pts-eb.pts)*t;da=(ec.pts[:,4]-eb.pts[:,4]+180)%360-180;q[:,4]=eb.pts[:,4]+da*t
            out.append(E('D',0,q,[],n,e0.mat,None));continue
        if len(eb.pts)==len(ec.pts) and eb.cor==ec.cor:
            A=ea.pts if len(ea.pts)==len(eb.pts) else eb.pts;D=ed.pts if len(ed.pts)==len(ec.pts) else ec.pts
            ta2=ta if A is not eb.pts else b;td2=td if D is not ec.pts else c
            out.append(E(e0.k,w,cr1(A,eb.pts,ec.pts,D,ta2,b,c,td2,f),e0.cor,n,e0.mat,e0.par))
        else:
            cl=e0.k in 'Psdbq';N=160
            q=[resample(spline(x.pts,x.cor,cl),N,cl) for x in (ea,eb,ec,ed)]
            if cl:q[2]=align(q[1],q[2]);q[0]=align(q[1],q[0]);q[3]=align(q[2],q[3])
            r=cr1(*q,ta,b,c,td,f)
            u,v=q[1]-q[1].mean(0),q[2]-q[2].mean(0);bad=np.sqrt(((u-v)**2).sum(1).mean())/max(1,np.sqrt(min((u**2).sum(1).mean(),(v**2).sum(1).mean())))
            if cl and e0.k!='P' and bad>.4:r=q[1 if t<.5 else 2];r=r-r.mean(0)+q[1].mean(0)*(1-t)+q[2].mean(0)*t
            x=E(e0.k,w,r,None,n,e0.mat,e0.par);out.append(x)
    return out
def _area(e):
    if len(e.pts)<3:return 0.
    q=spline(e.pts,e.cor,True) if e.cor is not None else e.pts
    x,y=q[:,0],q[:,1];return abs(float(np.dot(x,np.roll(y,1))-np.dot(y,np.roll(x,1))))/2
HELD=[]
def tween(keys,f,hold=()):
    """補間で形がつぶれた部品を見つけ、その部品と中の線を、近いほうの原画の形に戻す（位置だけつなぐ）"""
    out=tween0(keys,f,hold);ks=sorted(keys)
    if f in keys or f<=ks[0] or f>=ks[-1]:return out
    b=max(k for k in ks if k<f);c=min(k for k in ks if k>f);t=(f-b)/(c-b);B={e.name:e for e in keys[b]};C={e.name:e for e in keys[c]};N=B if t<.5 else C
    res=[];par=None
    for e in out:
        eb,ec=B.get(e.name),C.get(e.name)
        if e.k=='P':
            par=None
            if eb is not None and ec is not None:
                A,Ab,Ac=_area(e),_area(eb),_area(ec);L=Ab*(1-t)+Ac*t
                if L>300 and A<.74*min(L,max(Ab,Ac)) and A<.9*min(Ab,Ac):
                    par=eb.pts.mean(0)*(1-t)+ec.pts.mean(0)*t-N[e.name].pts.mean(0);HELD.append((f,e.name))
        elif e.k in 'sq' and par is None and eb is not None and ec is not None and _area(e)<.6*min(_area(eb),_area(ec)):
            n=N[e.name];res.append(n.xf(lambda p,d=eb.pts.mean(0)*(1-t)+ec.pts.mean(0)*t-n.pts.mean(0):np.asarray(p,float)+d));continue
        if par is not None and e.k not in 'DSR':
            n=N.get(e.name)
            if n is None:continue
            res.append(n.xf(lambda p,d=par:np.asarray(p,float)+d))
        else:res.append(e)
    return res
# ---------- draw ----------
def poly(a,close=True):
    p=skia.Path();p.addPoly([skia.Point(float(x),float(y)) for x,y in a],close);return p
def rnoise(s,seed):
    return .5*np.sin(s*.021+seed)+.3*np.sin(s*.053+seed*2.3)+.2*np.sin(s*.11+seed*4.1)
def ribbon(a,w,seed=0,taper=True,closed=False,var=.22,tp=.28,head=False):
    a=np.asarray(a,float)
    if closed and np.hypot(*(a[0]-a[-1]))>.01:a=np.vstack([a,a[:1]])
    d=np.hypot(*np.diff(a,axis=0).T);keep=np.r_[True,d>1e-3];a=a[keep]
    if len(a)<2:return skia.Path()
    if len(a)<8:
        q=np.r_[0,np.cumsum(np.hypot(*np.diff(a,axis=0).T))];z=np.linspace(0,q[-1],16);a=np.c_[np.interp(z,q,a[:,0]),np.interp(z,q,a[:,1])]
    s=np.r_[0,np.cumsum(np.hypot(*np.diff(a,axis=0).T))]
    g=np.gradient(a,axis=0) if len(a)>2 else np.repeat(a[1:]-a[:1],2,0)
    if closed: g[0]=g[-1]=a[1]-a[-2]
    g/=np.maximum(np.hypot(*g.T),1e-6)[:,None];nrm=np.c_[-g[:,1],g[:,0]]
    r=w/2*(1+var*rnoise(s,seed))
    if head: u=s/s[-1];r=r*np.clip(np.minimum((1-u)**.8*1.25,np.sqrt(np.clip(u*s[-1]/(w*.55+1e-3),0,1))),0,1)
    elif taper: u=s/s[-1];r=r*np.clip(np.minimum(u,1-u)/tp,.0,1)**.6
    L=a+nrm*r[:,None];R=a-nrm*r[:,None]
    p=skia.Path();p.setFillType(skia.PathFillType.kWinding)
    if closed or len(a)<220:
        for i in range(len(a)-1):
            q=[L[i],L[i+1],R[i+1],R[i]]
            x=np.array(q);ar=np.sum(x[:,0]*np.roll(x[:,1],-1)-x[:,1]*np.roll(x[:,0],-1))
            if ar<0:q=q[::-1]
            p.addPoly([skia.Point(float(u),float(v)) for u,v in q],True)
            if r[i]>.6:p.addCircle(float(a[i,0]),float(a[i,1]),float(r[i]))
    else: p=poly(np.vstack([L,R[::-1]]))
    return p
def seed(n): return (hash_(n)%1000)*.01
@functools.lru_cache(None)
def hash_(n):
    h=2166136261
    for ch in n:h=((h^ord(ch))*16777619)&0xffffffff
    return h
def paint(c,a=255,blur=0):
    if blur is None:blur=16*SC[0]
    p=skia.Paint(AntiAlias=True,Color=col(c,a))
    if blur:p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,blur))
    return p
def drop(c,mat,x,y,L,w,ang):
    if L<.8 or w<.4:return
    r=math.radians(ang);u=(1-np.cos(np.linspace(0,math.pi,64)))/2
    h0=min(.32,w*.75/L);prof=np.sqrt(np.clip(1-((u-h0)/h0)**2,0,1))*(u<h0)+(1-np.clip((u-h0)/(1-h0),0,1)**1.35)*(u>=h0)
    X=L*(.5-u);Y=prof*w/2
    q=np.r_[np.c_[X,Y],np.c_[X,-Y][::-1]];R=np.array([[math.cos(r),math.sin(r)],[-math.sin(r),math.cos(r)]])
    f=lambda z:z@R+[x,y]
    P=poly(f(q));b,s,_,h=MAT[mat]
    st=paint(INK);st.setStyle(skia.Paint.kStroke_Style);st.setStrokeWidth(min(2.6,max(1.,w*.22)));st.setStrokeJoin(skia.Paint.kRound_Join)
    c.drawPath(P,st);c.drawPath(P,paint(b))
    if w>5:
        c.save();c.clipPath(P,True);sg=1 if math.cos(r)>=0 else -1
        c.drawPath(poly(f(q*[.98,1]+[0,sg*w*.3])),paint(s,0));c.drawPath(ribbon(f(np.c_[X[4:52],sg*Y[4:52]*.62]),w*.36),paint(s))
        c.drawPath(ribbon(f(np.c_[X[6:38],-sg*Y[6:38]*.45]),w*.26),paint((255,240,230) if mat!='coat' else (240,246,255)));c.restore()
def draw(c,els):
    i=0;els=list(els);clip=None;pend=None
    def finish():
        nonlocal clip,pend
        if clip is not None:c.restore();clip=None
        if pend is not None and pend[1]>0:
            c.save()
            for m in pend[3]:c.clipPath(m,skia.ClipOp.kDifference,True)
            c.drawPath(ribbon(pend[0],pend[1],seed(pend[2]),False,True),paint(INK));c.restore()
        pend=None
    loose=[]
    def flush():
        for x in loose:x()
        loose.clear()
    mat='tan'
    masks={}
    for e in els:
        if e.k=='n':masks.setdefault(e.par,[]).append(ribbon(spline(e.pts,e.cor,False) if e.cor is not None else e.pts,e.w*2,taper=False,var=0))
    grp={};run=[]
    for e in els+[None]:
        if e is not None and e.k in 'PRDS':
            if e.k=='P' and '+' in e.name:run.append(e);continue
        elif e is not None:continue
        for q in run:grp[id(q)]=run
        run=[]
    gp={};done=set()
    for e in els:
        k=e.k
        if k=='n':continue
        if k=='P' and id(e) in grp and id(e) not in done:
            finish();flush();R=grp[id(e)]
            for q in R:
                a=spline(q.pts,q.cor,True) if q.cor is not None else q.pts;done.add(id(q));gp[id(q)]=poly(a)
                if len(a)>2 and q.w>0:c.drawPath(ribbon(a,q.w*2.0*LW[0],seed(q.name),False,True),paint(INK))
        if k in 'PRDS':
            finish();flush()
            if k=='D':
                for v in e.pts:drop(c,e.mat,*v)
                continue
            a=spline(e.pts,e.cor,k=='P') if e.cor is not None else e.pts
            if len(a)<3 and k=='P':continue
            if k in 'RS' and len(a)<16:a=resample(a,16,False)
            if k=='S':      # 両端の細い液体の筋
                sd=seed(e.name);c.drawPath(ribbon(a,e.w+3.4,sd,var=.3,tp=.55),paint(INK));c.drawPath(ribbon(a,e.w,sd,var=.3,tp=.5),paint(MAT[e.mat][0]))
                n=np.gradient(a,axis=0);n/=np.maximum(np.hypot(*n.T),1e-6)[:,None];n=np.c_[-n[:,1],n[:,0]];n*=np.where(n[:,1:]<0,-1,1);c.drawPath(ribbon((a+n*e.w*.2)[len(a)//8:],e.w*.32,sd,tp=.5),paint(MAT[e.mat][1]));continue
            if e.mat in SOFT:c.drawPath(poly(a),paint(*SOFT[e.mat]));continue
            if k=='R' and e.mat in('skinl','ink','hairl'):c.drawPath(ribbon(a,max(1.2,e.w*7),0),paint(MAT[e.mat][0]));continue
            if k=='R':
                c.drawPath(ribbon(a,e.w+4.4,0,head=True,var=.1),paint(INK));c.drawPath(ribbon(a,e.w,0,head=True,var=.1),paint(MAT[e.mat][0]))
                n=np.gradient(a,axis=0);n/=np.maximum(np.hypot(*n.T),1e-6)[:,None];n=np.c_[-n[:,1],n[:,0]];n*=np.where(n[:,1:]<0,1,-1)
                c.drawPath(ribbon(a[2:]-n[2:]*e.w*.22,e.w*.4,0,head=True),paint(MAT[e.mat][1]));c.drawPath(ribbon((a+n*e.w*.18)[3:max(6,len(a)*2//3)],e.w*.22),paint(MAT[e.mat][3]));continue
            mat=e.mat;P=poly(a);c.drawPath(P,paint(MAT[mat][0]));c.save();c.clipPath(P,True);clip=P;pend=(a,0 if id(e) in grp else e.w*1.12*LW[0],e.name,masks.get(e.name,[])+[gp[id(q)] for q in grp.get(id(e),[]) if q is not e])
            if mat=='cuff':c.drawPath(ribbon(a,11,3,False,True,var=.5),paint((206,214,226)))
            # セルの自動の影: 左上の光に対して、形を左上へずらした残りを影にする
            if mat not in NOAUTO and e.w>0:
                ar=abs(np.sum(a[:,0]*np.roll(a[:,1],-1)-a[:,1]*np.roll(a[:,0],-1)))/2;o=min(9.5,.05*math.sqrt(ar))*AUTO.get(mat,1)
                Q=skia.Path(P);Q.offset(-o,-o*.55);dff=skia.Op(P,Q,skia.PathOp.kDifference_PathOp)
                if dff is not None:
                    c.save()
                    for m in pend[3]:c.clipPath(m,skia.ClipOp.kDifference,True)
                    c.drawPath(dff,paint(MAT[mat][1]));c.restore()
            continue
        cl=k in 'sdbq'
        a=spline(e.pts,e.cor,cl) if e.cor is not None else e.pts
        M=MAT[mat]
        if k=='s':c.drawPath(poly(a),paint(M[1]))
        elif k=='q':c.drawPath(poly(a),paint(MAT[e.mat][0]))
        elif k=='d':c.drawPath(poly(a),paint(M[2]))
        elif k=='b':c.drawPath(poly(a),paint(M[3]))
        elif k=='t':c.drawPath(ribbon(a,e.w*1.45,seed(e.name),var=.2,tp=.36),paint(M[1]))
        elif k=='w':
            g=.95 if mat in('belt','pouch','cors') else .42;hc=tuple(int(v*g+255*(1-g)) for v in M[3]);c.drawPath(ribbon(a,e.w,seed(e.name),var=.15,tp=.45),paint(hc))
        elif k=='c':
            nm=e.mat or 'ink'
            if nm=='blush':c.drawPath(ribbon(a,e.w,0,var=.0,tp=.5),paint(MAT[nm][0],150,e.w*.28))
            else:c.drawPath(ribbon(a,e.w,seed(e.name),var=.1,tp=.3),paint(MAT[nm][0]))
        elif k=='L':c.drawPath(ribbon(a,e.w*LW[0],seed(e.name)),paint(INK))
        elif k=='l':
            path=ribbon(a,e.w,seed(e.name));loose.append(lambda p=path:c.drawPath(p,paint(INK)))
        elif k=='k':
            s=np.r_[0,np.cumsum(np.hypot(*np.diff(a,axis=0).T))];u=0;j=0
            while u<s[-1]:
                ln=e.w*(17+11*math.sin(j*2.1));q=np.linspace(u,min(u+ln,s[-1]),5)
                c.drawPath(ribbon(np.c_[np.interp(q,s,a[:,0]),np.interp(q,s,a[:,1])],e.w,tp=.2),paint(INK,205));u+=ln+e.w*3.2;j+=1
    finish();flush()
# ---------- background & paper ----------
def vnoise(h,w,cx,cy,seed,ox=0,oy=0):
    r=np.random.default_rng(seed);G=r.random((64,64))
    y=(np.arange(h)+oy)/cy;x=(np.arange(w)+ox)/cx;yi=np.floor(y).astype(int);xi=np.floor(x).astype(int);fy=y-yi;fx=x-xi
    fy=fy*fy*(3-2*fy);fx=fx*fx*(3-2*fx);g=lambda a,b:G[np.ix_(a%64,b%64)]
    return ((g(yi,xi)*(1-fx)+g(yi,xi+1)*fx)*(1-fy)[:,None]+(g(yi+1,xi)*(1-fx)+g(yi+1,xi+1)*fx)*fy[:,None])-.5
def fbm(h,w,cx,cy,seed,ox=0,oy=0,o=4):
    a=np.zeros((h,w));k=1.
    for i in range(o):a+=k*vnoise(h,w,cx,cy,seed+i,ox*1.,oy*1.);cx/=2;cy/=2;k*=.55
    return a
@functools.lru_cache(None)
def paper():
    import cv2
    r=np.random.default_rng(7);g=cv2.GaussianBlur(r.normal(0,1,(H,W)),(0,0),1.1);g/=g.std()
    m=fbm(H,W,46,46,31,o=3);d=cv2.warpAffine(cv2.GaussianBlur(r.normal(0,1,(H+800,W+800)),(0,0),sigmaX=9,sigmaY=.8),cv2.getRotationMatrix2D(((W+800)/2,(H+800)/2),52,1),(W+800,H+800))[400:400+H,400:400+W];d/=d.std()
    return g,m/m.std(),d
def background(stops,f,bc=600,cloud=1.,drift=(0.6,0.),zoom=1.):
    """stops: [(y,(r,g,b)),...] 縦の色。雲と紙目はノイズで作る"""
    ys=[s[0] for s in stops];y=np.arange(H)
    n1=fbm(H,W,260*zoom,110*zoom,3,f*drift[0]+200,f*drift[1]+100,o=5);n2=fbm(H,W,420*zoom,300*zoom,17,f*drift[0]*.5,50,o=3)
    m0=(np.clip((bc+40-y)/160,0.06,1)*(.28+.72*np.exp(-((y-bc)/330.)**2)))[:,None]*cloud
    yy=np.clip(y[:,None]+n1*120*m0,-200,H+219)
    im=np.stack([np.interp(yy,ys,[s[1][c] for s in stops]) for c in range(3)],-1)
    im+=(n1*m0)[...,None]*np.array([10,12,14])+n2[...,None]*np.array([7,2,6])
    g,m,d=paper();im+=(d*.55*FIN['hatch']+g*.6*FIN['grain'])[...,None];return im
def render(els,stops,f,glow=None,**kw):
    import cv2
    bg=background(stops,f,**kw)
    sf=skia.Surface(W,H)
    c=sf.getCanvas();c.clear(0);draw(c,els)
    a=sf.toarray(colorType=skia.kRGBA_8888_ColorType).astype(np.float32);al=a[...,3:]/255
    g,m,d=paper();fg=a[...,:3]
    # toarray は非乗算済み
    k=1+(.011*g*FIN['grain']+.004*m*FIN['blotch'])[...,None];lum=fg.mean(-1,keepdims=True)/255
    fg=fg*(1+(k-1)*np.clip(1.5-lum,.35,1.2))
    im=bg*(1-al)+fg*al
    if glow:
        for (x,y,r,s,cl) in glow:
            Y,X=np.mgrid[0:H,0:W];im+=s*np.exp(-((X-x)**2+(Y-y)**2)/(2*r*r))[...,None]*np.array(cl)*(1-im/300)
    im=np.clip(im,0,255).astype(np.float32)
    if FIN['soft']>.05:im=cv2.GaussianBlur(im,(0,0),FIN['soft'])
    return im
