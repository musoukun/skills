"""見本の動画から、作業フォルダを用意する。作業フォルダにしたい空のフォルダで実行する。
  python prep.py 動画.mp4 [--crop 幅:高さ:x:y] [--from 秒] [--to 秒]
  python prep.py --timing          project.json の cuts を直した後に、timing.txt だけ作り直す
作るもの: reference/original.mp4, reference/frames/00000.png…, project.json, timing.txt, diff.txt, sheet/overview.png, sheet/cuts.png"""
import sys,os,json,subprocess,argparse,glob,cv2,numpy as np
def probe(p):
    j=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=codec_type,width,height,r_frame_rate,avg_frame_rate,nb_read_frames,duration','-of','json',p]))['streams']
    return next(s for s in j if s['codec_type']=='video'),any(s['codec_type']=='audio' for s in j)
def diffs(n,skip):
    p=None;d=[]
    for f in range(n):
        a=cv2.imread(f'reference/frames/{f:05d}.png').astype(np.int16)[skip:];d.append(0. if p is None else float(np.abs(a-p).mean()));p=a
    return d
def timing(C,d):
    """止まっているコマの雑音（still）より大きく、隣のコマに比べても小さすぎない差を「絵の切り替わり」とみなす"""
    cut=set(C['cuts'][:-1]);n=C['frames'];g=lambda f:0 if f in cut or f<0 or f>=n else d[f]
    v=[f for f in range(n) if f in cut or (d[f]>C['still'] and d[f]>=.3*max(g(f-1),g(f+1)))]
    v=sorted((set(v)|set(C.get('timing_add',[])))-set(C.get('timing_drop',[])))
    small=[f for f in range(n) if f not in v and d[f]>C['still']]
    if small:print('小さく変わったコマ（しずくだけが動いた、または圧縮の雑音）:',small,'\n  並べて見て、動いていれば project.json の timing_add に足す')
    open('timing.txt','w',encoding='utf8').write('# 見本の絵が新しくなるコマの番号。間のコマは同じ絵で止まる\n'+' '.join(map(str,v))+'\n');return v
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('video',nargs='?');a.add_argument('--crop');a.add_argument('--from',dest='ss');a.add_argument('--to');a.add_argument('--timing',action='store_true');a=a.parse_args()
    if a.timing:
        C=json.load(open('project.json',encoding='utf8'));d=[float(l.split()[1]) for l in open('diff.txt')];v=timing(C,d);print('切り替わり',len(v),'回');sys.exit()
    if not a.video:sys.exit(__doc__)
    if os.path.exists('project.json'):sys.exit('project.json がもうあります。上書きを防ぐため止めました。別の空のフォルダで実行してください')
    os.makedirs('reference/frames',exist_ok=True);[os.makedirs(p,exist_ok=True) for p in('shots','sheet','out')]
    cmd=['ffmpeg','-v','error','-y','-i',a.video]+(['-ss',a.ss] if a.ss else [])+(['-to',a.to] if a.to else [])+(['-vf','crop='+a.crop] if a.crop else [])
    subprocess.run(cmd+['-c:v','libx264','-crf','10','-preset','slow','-pix_fmt','yuv420p','-c:a','copy','reference/original.mp4'],check=True)
    subprocess.run(['ffmpeg','-v','error','-y','-i','reference/original.mp4','-fps_mode','passthrough','-start_number','0','reference/frames/%05d.png'],check=True)
    s,aud=probe('reference/original.mp4');n=len(glob.glob('reference/frames/*.png'))
    if s['r_frame_rate']!=s['avg_frame_rate']:print('注意: コマの間隔が一定でない動画の可能性があります',s['r_frame_rate'],s['avg_frame_rate'])
    d=diffs(n,int(s['height']*.07));open('diff.txt','w').write(''.join(f'{i} {v:.2f}\n' for i,v in enumerate(d)))
    med=float(np.median(d));cuts=[0]+[f for f in range(2,n-1) if d[f]>max(14,6*med) and d[f]>2.2*max(d[f-1],d[f+1])]+[n]
    C=dict(width=s['width'],height=s['height'],fps=s['r_frame_rate'],frames=n,audio=aud,cuts=cuts,still=.8,timing_add=[],timing_drop=[],sky=[[40,57,75],[37,51,69],[68,88,110]],band={},cloud=1.0,line={},hold={},nearest=[],offset={},materials={})
    cand=[f for f in range(1,n) if d[f]>10 and d[f]>2.2*d[f-1] and f not in cuts];cand=sorted(sorted(cand,key=lambda f:-d[f])[:40])
    v=timing(C,d);t=json.dumps(C,ensure_ascii=False,indent=1);import re
    open('project.json','w',encoding='utf8').write(re.sub(r'\[\s+([\d.,\s]+?)\s+\]',lambda m:'['+re.sub(r'\s+','',m[1]).replace(',',', ')+']',t)+'\n')
    st=max(1,n//60);subprocess.run([sys.executable,os.path.join(os.path.dirname(os.path.abspath(__file__)),'sheet.py'),'ref','overview',f'0-{n-1}:{st}','190'],check=True)
    if cand:
        import sheet;cv2.imwrite('sheet/cuts.png',sheet.wrap([np.hstack([sheet.tag(cv2.resize(sheet.load('reference/frames',f),(110,round(110*s['height']/s['width']))),str(f)) for f in(c-1,c)]+[np.full((round(110*s['height']/s['width']),14,3),255,np.uint8)]) for c in cand]))
    print(f"{s['width']}x{s['height']} {s['r_frame_rate']}fps {n}コマ {s['duration']}秒 音声{'あり' if aud else 'なし'}\nカットの候補（目で確かめて project.json の cuts を直す）: {cuts}\nほかにカットかもしれない所（sheet/cuts.png に、直前のコマと並べてある）: {cand}\n絵の切り替わり: {len(v)} 回")
