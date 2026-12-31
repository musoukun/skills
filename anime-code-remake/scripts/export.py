"""描いたコマを mp4 にまとめて、見本と仕様が同じかを確かめる。
  python export.py                 output/remake.mp4
  python export.py compare         左=見本 右=再現 の動画も作る（評価用）
  python export.py label "名前" "技術の説明" ["手順1" "手順2" ...]   名前と描き方の説明を重ねた版を作る（元の remake.mp4 は変えない）"""
import subprocess,sys,os,json
import film
C=film.C;N=C['frames'];V='output/remake.mp4';REF='reference/original.mp4';os.makedirs('output',exist_ok=True)
ENC=['-c:v','libx264','-preset','slow','-crf','14','-r',C['fps'],'-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart']
run=lambda *a:subprocess.run(['ffmpeg','-y','-v','error',*a],check=True)
def spec(p):return json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v','-show_entries','stream=width,height,r_frame_rate,nb_read_frames,duration','-of','json',p]))['streams'][0]
def label(name,tech,steps):
    import skia
    W,H=C['width'],C['height'];u=min(W,H)/720;os.makedirs('out/label',exist_ok=True)
    def font(sz,b):
        for n in('Yu Gothic','Hiragino Sans','Noto Sans CJK JP','Noto Sans JP','Meiryo'):
            t=skia.Typeface.MakeFromName(n,skia.FontStyle.Bold() if b else skia.FontStyle.Normal())
            if t and t.unicharToGlyph(ord('描')):return skia.Font(t,sz*u)
        sys.exit('日本語の字が入ったフォントが見つかりません')
    def fit(sz,b,ts):
        f=font(sz,b);w=max(f.measureText(t) for t in ts);lim=W-84*u
        if w>lim:f.setSize(f.getSize()*lim/w)
        return f
    def text(c,s,y,f,k):c.drawString(s,(W-f.measureText(s))/2,y,f,skia.Paint(Color=k,AntiAlias=True))
    def pill(c,y,w,h,r):
        q=skia.RRect.MakeRectXY(skia.Rect.MakeXYWH((W-w)/2,y,w,h),r,r);c.drawRRect(q,skia.Paint(Color=skia.Color(18,22,32,205),AntiAlias=True))
        c.drawRRect(q,skia.Paint(Color=skia.Color(196,186,140,200),AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=1.4*u))
    a=fit(28,True,[name]);b=fit(25,True,[tech]);L=[f'{i+1}. {s}' for i,s in enumerate(steps)] or [''];e=fit(23,False,L);bw=max([b.measureText(tech)]+[e.measureText(t) for t in L])+56*u;bh=(96 if steps else 56)*u;y=H-24*u-bh
    for i,t in enumerate(L):
        sf=skia.Surface(W,H);c=sf.getCanvas();c.clear(0);pill(c,24*u,a.measureText(name)+56*u,52*u,26*u);text(c,name,60*u,a,skia.Color(246,244,236))
        pill(c,y,bw,bh,18*u);text(c,tech,y+(40 if steps else 37)*u,b,skia.Color(246,244,236));text(c,t,y+78*u,e,skia.Color(222,214,184));sf.makeImageSnapshot().save(f'out/label/{i}.png',skia.kPNG)
    k=len(L);cut=[round(N*i/k) for i in range(k+1)];g=''.join(f"[{'0:v' if i==0 else f'v{i}'}][{i+1}:v]overlay=enable='between(n,{cut[i]},{cut[i+1]-1})'[v{i+1}];" for i in range(k))
    run('-i',V,*sum([['-i',f'out/label/{i}.png'] for i in range(k)],[]),'-filter_complex',g+f'[v{k}]format=yuv420p[o]','-map','[o]','-frames:v',str(N),*ENC,'output/remake_labeled.mp4');return 'output/remake_labeled.mp4'
if __name__=="__main__":
    if sys.argv[1:2]==['label']:
        if len(sys.argv)<4:sys.exit(__doc__)
        ps=[REF,label(sys.argv[2],sys.argv[3],sys.argv[4:])]
    else:
        s=film.stale()
        if s:sys.exit(f'描き直していないコマが {len(s)} 枚あります: {s[:20]}\n先に python film.py stale を実行してください')
        run('-framerate',C['fps'],'-i','out/frames/%05d.png','-frames:v',str(N),'-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',*ENC,V);ps=[REF,V]
        if 'compare' in sys.argv:run('-i',REF,'-i',V,'-filter_complex','[0:v][1:v]hstack=inputs=2,format=yuv420p','-an',*ENC,'output/compare.mp4')
    if not os.path.exists(REF):print('見本なしの作品です',ps[1],spec(ps[1]));sys.exit()
    a,b=map(spec,ps);print(ps[0],a);print(ps[1],b);print('仕様は一致しています' if a==b else '仕様が一致していません');sys.exit(a!=b)
