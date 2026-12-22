# 点滅の安全チェック(場所ごと):画面を 64×36 のマスに分け、同じマスが1秒に3回をこえて点滅する所が、画面の25%をこえないか(WCAG 2.3.1)
import sys,subprocess,numpy as np
W,H=64,36;fps=30
raw=subprocess.run(['ffmpeg','-loglevel','error','-i',sys.argv[1],'-an','-vf',f'scale={W}:{H}:flags=area','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE).stdout
v=np.frombuffer(raw,np.uint8).reshape(-1,H,W,3).astype(np.float32)/255;n=len(v)
if n<2: sys.exit('コマが読めません')
lin=np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4);L=lin@np.array([.2126,.7152,.0722],np.float32);red=(lin[...,0]/np.maximum(lin.sum(-1),1e-4)>=.8)&(lin[...,0]>.04);RV=np.maximum(0,(lin[...,0]-lin[...,1]-lin[...,2]))*320
def tr(x,th,ok2=None):
    out=np.zeros(x.shape,np.uint8);ext=x[0].copy();dr=np.zeros(x[0].shape,np.int8);src=np.zeros(x[0].shape,bool)
    for i in range(1,len(x)):
        d=x[i]-ext;lo=np.minimum(x[i],ext);ok=(np.abs(d)>=th)&((lo<.80) if ok2 is None else ok2[i]|ok2[i-1]);s=np.sign(d).astype(np.int8);new=ok&(s!=dr);out[i][new]=1;same=(s==dr)&(np.abs(d)>0);upd=new|same;ext=np.where(upd,x[i],ext);dr=np.where(new,s,dr)
    return out
print(n,'コマ')
for name,t in (('明るさ',tr(L,.10)),('赤',tr(RV,20,red))):
    c=np.cumsum(np.concatenate([np.zeros((1,H,W)),t]),0);w=c[fps:]-c[:-fps];a=(w>=8).mean((1,2));b=(w>6).mean((1,2));print(f'{name}: 1秒に4回以上点滅する場所 最大 {a.max()*100:.0f}%({a.argmax()/fps:.2f}秒から) / 3回をこえる場所 最大 {b.max()*100:.0f}%({b.argmax()/fps:.2f}秒から) → 25%以下なら OK')
