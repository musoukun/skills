"""どのコマに、どの原画を使うかを決めて、コマを描く。作業フォルダ（project.json がある所）で実行する。
  python film.py 0,5,10-40      そのコマを描く（out/frames/ に出る。10-40:3 なら 3 コマおき）
  python film.py stale          描画データより古いコマだけを描き直す
  python film.py which 370-390  各コマが使う原画の番号を表示する（描かない）
環境変数 KOUT=別の名前 で、出力先を out/別の名前/ に変える（作業を分けるとき用）"""
import sys,os,re,glob,json,bisect,functools,importlib.util,numpy as np,cv2
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import engine as G
if not os.path.exists('project.json'):sys.exit('project.json がありません。作業フォルダで実行してください')
C=json.load(open('project.json',encoding='utf8'));G.setup(C)
CUTS=C['cuts'];N=C['frames'];OUT='out/'+os.environ.get('KOUT','frames')
num=lambda d:{int(k):v for k,v in (d or {}).items()}
HOLD=num(C.get('hold'));LINE=num(C.get('line'));OFF=num(C.get('offset'));BAND=num(C.get('band'));NEAR=C.get('nearest',[])
hooks=None
if os.path.exists('hooks.py'):
    _s=importlib.util.spec_from_file_location('hooks','hooks.py');hooks=importlib.util.module_from_spec(_s);_s.loader.exec_module(hooks)
def frames_of(a):
    o=[]
    for q in a.split(','):
        if '-' in q:
            r,*st=q.split(':');u,v=map(int,r.split('-'));o+=range(u,min(v,N-1)+1,int(st[0]) if st else 1)
        else:o.append(int(q))
    return o
def shot_of(f):return max(1,bisect.bisect_right(CUTS,f)) if f<CUTS[-1] else len(CUTS)-1
def libs():return [p for p in('shots/lib.txt','shots/lib2.txt') if os.path.exists(p)]
def read(p):
    """原画を読み、「& ファイル 区画」の行を、別ファイルの同じコマの区画の中身に置き換える"""
    o=[];k=None
    for l in open(p,encoding='utf8').read().split('\n'):
        if l.startswith('@'):k=re.match(r'@(\d+)',l)[1]
        if l.startswith('& '):
            nm,sec=(l.split()+[''])[1:3];o+=section(f'shots/{nm}.txt').get((k,sec),[]);continue
        o.append(l)
    return '\n'.join(o)
@functools.lru_cache(None)
def section(p):
    d={};c=None
    for l in open(p,encoding='utf8').read().split('\n') if os.path.exists(p) else []:
        if l.startswith('@'):h=l[1:].split();c=d.setdefault((h[0],h[1] if len(h)>1 else ''),[]);continue
        if c is not None:c.append(l)
    return d
@functools.lru_cache(None)
def keys(n):
    for q in libs():G.parse(open(q,encoding='utf8').read(),q)
    p=f'shots/s{n:02d}.txt'
    return G.parse(read(p),p) if os.path.exists(p) else {0:[]}
@functools.lru_cache(None)
def changes():
    """見本の絵が切り替わるコマの番号（timing.txt）。無ければ毎コマ動く"""
    if not os.path.exists('timing.txt'):return list(range(N))
    v=[int(x) for l in open('timing.txt',encoding='utf8') if not l.startswith('#') for x in l.split()];return sorted(set(v)|set(CUTS[:-1]))
def rep(f):
    """同じ絵で止まっている区間 [a,b) の代表。区間の中に原画があれば最後の原画、無ければ区間の最初のコマ"""
    T=changes();i=bisect.bisect_right(T,f);a=T[i-1];b=T[i] if i<len(T) else CUTS[-1]
    k=[q for q in keys(shot_of(f)) if a<=q<b];return k[-1] if k else a
def source(f):
    """(補間に使う番号, 近い原画をそのまま使うか)"""
    n=shot_of(f);g=HOLD.get(f,rep(f))
    if any(a<=f<=b for a,b in NEAR):return min(keys(n),key=lambda q:(abs(q-g),-q)),True
    return g,False
def stops(f,n):
    """背景の縦の色。project.json の sky（上・下・明るい帯の色）と band（帯の動き）から作る"""
    T,L,I=[np.array(c,float) for c in C.get('sky',[[40,57,75],[37,51,69],[68,88,110]])]
    B=np.array(BAND.get(n) or [[0,G.H*.65,G.H*.23,G.H*.12,0]],float);c,u,d,a=[np.interp(f,B[:,0],B[:,i]) for i in range(1,5)];o=[]
    for y in range(-200,G.H+220,20):
        x=(y-c)/(u if y<c else d);k=np.exp(-2.2*abs(x)**1.6)*a;b=T+(L-T)*np.clip((y-c)/d+.2,0,1);o.append((y,tuple(b+(I-b)*k)))
    return o,c
def frame(f):
    n=shot_of(f);g,near=source(f);G.LW[0]=LINE.get(n,1.);G.SC[0]=num(C.get('blur')).get(n,1.)
    els=keys(n)[g] if near else G.tween(keys(n),g)
    if f in OFF:els=[e.xf(lambda p:np.asarray(p,float)+OFF[f]) for e in els]
    if hooks and hasattr(hooks,'els'):els=hooks.els(els,f,g,G)      # 部品の差し替えなど、そのコマだけの処理
    glow=hooks.glow(f) if hooks and hasattr(hooks,'glow') else None  # [(x,y,半径,強さ,(r,g,b)の比)]
    st,bc=stops(f,n);return G.render(els,st,f,glow,bc=bc,cloud=C.get('cloud',1.))
def job(f):
    cv2.imwrite(f"{OUT}/{f:05d}.png",np.clip(frame(f)[:,:,::-1]+.5,0,255).astype(np.uint8));return f
def stale():
    """描画データ・設定・エンジンより古い（または無い）コマ"""
    m=lambda p:os.path.getmtime(p) if os.path.exists(p) else 0
    h=os.path.dirname(os.path.abspath(__file__));base=max(m(p) for p in ['project.json','timing.txt','hooks.py',h+'/engine.py',h+'/film.py']+libs())
    return [f for f in range(N) if m(f"{OUT}/{f:05d}.png")<max([base]+[m(p) for p in glob.glob(f"shots/s{shot_of(f):02d}*.txt")])]
if __name__=="__main__":
    if len(sys.argv)<2:sys.exit(__doc__)
    if sys.argv[1]=='which':
        for f in frames_of(sys.argv[2]):
            g,near=source(f);k=sorted(keys(shot_of(f)));lo=[q for q in k if q<=g][-1:];hi=[q for q in k if q>=g][:1]
            print(f"{f}: カット{shot_of(f)} ← "+(f"原画 {g}" if g in k else f"{g}（原画 {lo or '無し'} と {hi or '無し'} の間を補間）")+(' hold' if f in HOLD else ''))
        sys.exit()
    os.makedirs(OUT,exist_ok=True);fs=stale() if sys.argv[1]=='stale' else frames_of(sys.argv[1])
    for n in sorted({shot_of(f) for f in fs}):keys(n)   # 書き間違いを、描き始める前にまとめて知らせる
    if len(fs)<4:[job(f) for f in fs]
    else:
        from concurrent.futures import ProcessPoolExecutor as X
        with X(max(2,min(10,(os.cpu_count() or 4)-2))) as ex:list(ex.map(job,fs,chunksize=2))
    print('描いたコマ数',len(fs),'→',OUT)
