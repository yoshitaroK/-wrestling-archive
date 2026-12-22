# 耳で聞けないので、目で確かめる:音の大きさの移り変わり・高さの分布・映像の合図とのずれ
import sys,numpy as np
from scipy.io import wavfile
from scipy.signal import stft,butter,sosfilt
from PIL import Image,ImageDraw
f=sys.argv[1] if len(sys.argv)>1 else 'audio/mix.wav';out=sys.argv[2] if len(sys.argv)>2 else 'audio/look.png'
sr,x=wavfile.read(f);x=x.astype(float)/32768;m=x.mean(1);n=len(m)
k=sosfilt(butter(2,60,'high',fs=sr,output='sos'),x,axis=0);hs=sosfilt(butter(1,1500,'high',fs=sr,output='sos'),k,axis=0);k=k+.58*hs
def ml(a,b): s=k[int(a*sr):int(b*sr)];return -0.691+10*np.log10(np.mean(s**2)*2+1e-12)
W=1800;H1=230;H2=470;im=Image.new('RGB',(W,H1+H2+40),(16,16,20));d=ImageDraw.Draw(im)
X=lambda t:int(t/30*W)
env=np.abs(m)[:n//W*W].reshape(W,-1);
for i in range(W): v=env[i].max()*H1*.5;d.line((i,H1/2-v,i,H1/2+v),fill=(90,140,220));r=np.sqrt((env[i]**2).mean())*H1*.5;d.line((i,H1/2-r,i,H1/2+r),fill=(170,210,255))
pts=[(X(t),H1-(ml(t-.2,t+.2)+40)/40*H1) for t in np.arange(.2,29.8,.05)];d.line(pts,fill=(255,190,60),width=3)
for L in (-10,-20,-30): y=H1-(L+40)/40*H1;d.line((0,y,W,y),fill=(60,60,70));d.text((4,y-11),f'{L}',fill=(150,150,150))
fr,tt,S=stft(m,sr,nperseg=4096,noverlap=4096-800);P=20*np.log10(np.abs(S)+1e-7);fb=np.geomspace(30,18000,H2);idx=np.searchsorted(fr,fb);G=P[np.clip(idx,0,len(fr)-1)]+np.log2(fb/1000)[:,None]*3
G=np.clip((G+92)/62,0,1);sp=Image.fromarray((np.stack([np.clip(G*1.8,0,1),np.clip(G*1.6-.45,0,1),np.clip(.35*G+np.clip(G*2-1.3,0,1),0,1)],-1)[::-1]*255).astype(np.uint8)).resize((W,H2));im.paste(sp,(0,H1))
for q in (50,100,200,500,1000,2000,5000,10000): y=H1+H2-int(np.log(q/30)/np.log(18000/30)*H2);d.line((0,y,8,y),fill=(255,255,255));d.text((10,y-6),str(q),fill=(210,210,210))
EV=[(1.5,'A2'),(3,'A3'),(4.5,'ブザー'),(6,'C'),(6.75,'暗'),(7.125,''),(9,'D'),(10.125,''),(11.625,''),(12,'E'),(13.5,''),(14.7,'消'),(15,'F'),(16.31,''),(16.5,'G1'),(18,'G2'),(19.5,'G3'),(21,'G4'),(22.5,'H'),(24,''),(25.125,'笛'),(25.5,'I'),(27,''),(28.5,'')]
for t,s in EV: d.line((X(t),0,X(t),H1+H2),fill=(110,110,60));d.text((X(t)+3,H1+H2+6),f'{t:g}',fill=(230,230,160))
im.save(out)
print('区間ごとの大きさ(LUFSのめやす)');SEC=[(0,1.5),(1.5,3),(3,4.5),(4.5,4.9),(4.95,5.4),(5.45,6),(6,6.75),(6.8,7.1),(7.125,9),(9,10.1),(10.125,12),(12,13.5),(13.5,14.7),(15.05,16.3),(16.5,18),(18,19.5),(19.5,21),(21.05,21.7),(21.8,22.45),(22.5,24),(24,25.1),(25.13,25.46),(25.5,27),(27,28.5),(28.5,29.4)]
print('  '.join(f'{a:g}:{ml(a,b):.1f}' for a,b in SEC))
B=[(30,60),(60,120),(120,250),(250,500),(500,1000),(1000,2000),(2000,4000),(4000,8000),(8000,16000)]
F=np.fft.rfftfreq(sr,1/sr)
def bands(a,b):
    s=x[int(a*sr):int(b*sr)];p=0
    for c in range(2):
        for i in range(0,len(s)-sr//2,sr//2): p=p+np.abs(np.fft.rfft(s[i:i+sr,c]*np.hanning(len(s[i:i+sr])),sr))**2
    return [10*np.log10(p[(F>=lo)&(F<hi)].sum()+1e-9) for lo,hi in B]
print('高さごと(1オクターブ・全体との差 dB)',[f'{lo}' for lo,_ in B])
print('   手本の目安   -8.0   -5.0   -8.0  -10.0  -12.0  -14.0  -16.0  -19.0  -23.0')
for a,b in ((0,4.5),(6,9),(12,15),(16.5,18),(18,19.5),(19.5,21),(21,22.5),(25.5,28)):
    v=np.array(bands(a,b));v-=10*np.log10((10**(v/10)).sum());print(f'  {a:>5}-{b:<5}',' '.join(f'{q:6.1f}' for q in v))
L,Rr=x[:,0],x[:,1];print('左右の相関 %.2f'%np.corrcoef(L,Rr)[0,1],'peak %.3f'%np.abs(x).max(),'crest %.1f dB'%(20*np.log10(np.abs(x).max()/np.sqrt((x**2).mean()))))
