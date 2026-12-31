"""描画データの点検。描く前と、書き出す前に実行する。  python check.py [カット番号]
  1. 描く側のコードが見本を読んでいないか   2. 書き間違い   3. 補間でつぶれる部品
  4. 補間で作られるコマと、前後で部品が違いすぎる所   5. 使われていない原画   6. 描き直していないコマ"""
import sys,os,glob,re
import film,engine as G
bad=0;here=os.path.dirname(os.path.abspath(__file__))
for p in [here+'/engine.py',here+'/film.py']+glob.glob('*.py'):
    for i,l in enumerate(open(p,encoding='utf8'),1):
        if re.search(r'imread|imdecode|VideoCapture|Image\.open|reference/|MakeFromEncoded',l) and "'out/" not in l:bad+=1;print(f'見本や画像を読む命令 {p}:{i}: {l.strip()[:90]}')
only=int(sys.argv[1]) if len(sys.argv)>1 else None;used={};held={};pop={};mid={};weak=[]
for n in range(1,len(film.CUTS)):
    if only and n!=only:continue
    try:K=film.keys(n)
    except ValueError as e:print(e);bad+=1;continue
    if K=={0:[]}:print(f'カット{n}: 原画がまだありません（shots/s{n:02d}.txt）');bad+=1;continue
    ks=sorted(K);names={k:{e.name for e in K[k] if e.k in 'PR'} for k in ks}
    for f in range(film.CUTS[n-1],film.CUTS[n]):
        g,near=film.source(f)
        if g in K:used.setdefault(n,set()).add(g);continue
        a=max([k for k in ks if k<g],default=None);b=min([k for k in ks if k>g],default=None);used.setdefault(n,set()).update(k for k in(a,b) if k is not None)
        if a is None or b is None:continue
        mid.setdefault(n,[]).append(f)
        if len(names[a]&names[b])<.5*max(1,min(len(names[a]),len(names[b]))):weak.append((n,f,a,b))
        G.HELD.clear();G.tween(K,g)
        for _,x in set(G.HELD):held.setdefault((n,x),[]).append(f)
        for x in names[a]^names[b]:pop.setdefault((n,a,b),set()).add(x)
    z=set(ks)-used.get(n,set())
    if z:print(f'カット{n}: 使われていない原画 {sorted(z)}（timing.txt の区間に別の原画がある。hold で選ぶか、番号を直す）')
for n,f in mid.items():print(f'カット{n}: 原画が無く、補間で作るコマ {f}')
for n,f,a,b in weak:print(f'★ カット{n}: {f} コマ目は、部品が半分以上違う原画 {a} と {b} の間。崩れやすいので、{f} の原画を足すか hold で止める')
for (n,x),f in held.items():print(f'カット{n}: 部品 {x} が補間でつぶれる {f}（近い原画の形で止めた。目立つなら、そのコマの原画を足す）')
for (n,a,b),x in pop.items():print(f'カット{n}: 原画 {a} と {b} の片方にしか無い部品 {" ".join(sorted(x)[:14])}'+(' ほか' if len(x)>14 else ''))
s=film.stale()
if s:print(f'描き直していないコマ {len(s)} 枚: {s[:20]}（python film.py stale で描く）')
print('止める問題',bad,'件');sys.exit(1 if bad else 0)
