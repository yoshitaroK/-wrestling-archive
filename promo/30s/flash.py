# 光の点滅の安全チェック。WCAG 2.3.1 / テレビの自主基準の考え方:
#  画面の25%より広い所が「いっせいに」明るくなって暗くなる(またはその逆)が、1秒に3回をこえないか。赤の強い点滅も同じ。
import sys,subprocess,numpy as np
fps=30;W,H=64,36;v=[]
for f in sys.argv[1:]:
    raw=subprocess.run(['ffmpeg','-loglevel','error','-i',f,'-an','-vf',f'scale={W}:{H}:flags=area','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE).stdout;v.append(np.frombuffer(raw,np.uint8).reshape(-1,H,W,3))
v=np.concatenate(v).astype(np.float32)/255;n=len(v)
if n<2: sys.exit('コマが読めません(未完成のファイル?)')
print(n,'コマ');lin=np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4);L=lin@np.array([.2126,.7152,.0722],np.float32)
RV=np.maximum(0,(lin[...,0]-lin[...,1]-lin[...,2]))*320;red=(lin[...,0]/np.maximum(lin.sum(-1),1e-4)>=.8)&(lin[...,0]>.04)
def events(x,th,ok2=None,win=3):
    """直前 win コマの間に th 以上変わった場所の広さ(上がる・下がる別)。25%をこえたら1回の変化と数え、向きが変わるたびに数える"""
    ev=[];last=0
    for i in range(1,len(x)):
        up=dn=0.
        for k in range(1,win+1):
            if i-k<0: break
            d=x[i]-x[i-k];lo=np.minimum(x[i],x[i-k]);ok=(lo<.80) if ok2 is None else (ok2[i]|ok2[i-k]);up=max(up,float(((d>=th)&ok).mean()));dn=max(dn,float(((d<=-th)&ok).mean()))
        s=1 if up>=.25 and up>=dn else -1 if dn>=.25 else 0
        if s and s!=last: ev.append((i,s,max(up,dn)));last=s
    return ev
for name,ev in (('明るさ',events(L,.10)),('赤',events(RV,20,red))):
    t=np.array([e[0] for e in ev]);cnt=[(int(((t>=a)&(t<a+fps)).sum()),a) for a in range(0,n)];m=max(cnt) if cnt else (0,0);bad=sorted({a for c,a in cnt if c>6})
    print(f'{name}: 変化 {len(ev)}回 / 1秒の中の最大 {m[0]}回 = 点滅 {m[0]/2:.1f}回({m[1]/fps:.2f}秒から) → 基準(1秒に3回まで): {"こえる "+str([(round(bad[0]/fps,2),round(bad[-1]/fps+1,2))]) if bad else "OK"}')
    if '-v' in sys.argv or bad: print('   ',' '.join(f'{i/fps:.2f}{"+" if s>0 else "-"}{int(a*100)}' for i,s,a in ev))
