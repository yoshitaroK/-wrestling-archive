# 仕上げ:場面ごとの音(audio/seg.pkl)に残響をつけ、高さのつり合いと大きさを整えて audio/mix.wav にする
import sys,os;sys.path.insert(0,os.path.dirname(__file__))
import numpy as np,pickle,time
from synth import *
from scipy.io import wavfile
t0_=time.time();D=pickle.load(open('audio/seg.pkl','rb'));SEG,KICKS=D['SEG'],D['KICKS'];DUR=30.0;N=int((DUR+4)*SR)
KEYS=('dr','im','bs','st','br','ch','pd','fx','ui')
hall=ir(2.3,.016,1.2,.42,1.0,1);room=ir(.55,.004,.9,.7,.35,2);arena=ir(3.4,.045,1.3,.30,1.8,3)
WET=dict(hall=(150,hall,1.0),room=(130,room,1.25),arena=(200,arena,1.1))
duck=np.ones(N)                                                                               # バスドラムのたびに、ほかの音を少し下げる
for t,g in KICKS:
    i=int(t*SR);n=min(int(.30*SR),N-i);e=1-min(.62,.50*g)*np.exp(-np.arange(n)/SR/.070);duck[i:i+n]=np.minimum(duck[i:i+n],e)
duck=uniform_filter1d(duck,96)
LV=dict(dr=.86,im=.74,bs=.92,st=1.25,br=1.12,ch=.98,pd=.92,fx=1.05,ui=1.15);DK=dict(dr=0,im=0,bs=.70,st=.50,br=.45,ch=.50,pd=.3,fx=.2,ui=0)
def shape(k,x):
    if k in('dr','im'):                                                                       # 打楽器:低すぎる所をけずり、スマホでも聞こえる中くらいの高さを足す
        lo=lp(x,58,1);x=x-lo*(.42 if k=='im' else .30);md=bp(x,140,900,1);x=x+np.tanh(md*2.2)*.34
    if k=='ch': x=x-bp(x,560,900,1)*.38+bp(x,2200,5200,1)*.45
    if k=='br': x=x+bp(x,1300,3600,1)*.45
    if k=='st': x=x+hp(x,3000,1)*.35
    if k=='bs': x=x-lp(x,50,1)*.25+np.tanh(bp(x,120,700,1)*2.5)*.22
    return x
stem={k:np.zeros((2,N)) for k in KEYS+('wet',)}
SG=[1,1,1,1,1,1,1.03,.84,1,1.08]                                                              # 場面ごとの大きさ(最後のロゴがいちばん大きくなるように)
for s,sg in zip(SEG,SG):
    n=s['n'];i=s['i'];e=int((s['b']-s['a'])*SR);t=np.maximum(0,np.arange(n)-e)/SR;dk=duck[i:i+n]
    fd=np.exp(-t*s['kd']);fw=np.where(np.arange(n)<e,1,s['fl']+(1-s['fl'])*np.exp(-t*60))*np.exp(-t*s['kw'])
    if s['b']<DUR: z=int(.3*SR);fd[-z:]*=np.linspace(1,0,z);fw[-z:]*=np.linspace(1,0,z)
    for k in KEYS:
        x=s['bus'][k].astype(float)
        if np.abs(x).max()>0: stem[k][:,i:i+n]+=shape(k,x)*fd*(1-DK[k]+DK[k]*dk)*LV[k]*sg
    for k in WET:
        h,r_,g=WET[k];x=s['snd'][k]
        if np.abs(x).max()>0: stem['wet'][:,i:i+n]+=verb(hp(x.astype(float),h),r_)[:,:n]*fw*g*(.62+.38*dk)*sg
mix=hp(sum(stem.values()),28)
# 高さのつり合いを、手本の形(低音が太く、上へ向かってなだらかに下がる)に寄せる
C=np.array([42,85,170,340,680,1360,2720,5440,10880]);TG=np.array([-7.5,-5.0,-7.6,-9.6,-11.4,-13.2,-15.2,-18.4,-22.5])
F=np.fft.rfftfreq(SR,1/SR);busy=[(6,6.7),(7.2,14.6),(16.5,20.9),(24,25.1),(25.5,29)]
def octs(x):
    p=0
    for a,b in busy:
        for i in range(int(a*SR),int(b*SR)-SR//2,SR//2):
            for c in range(2): y=x[c,i:i+SR];p=p+np.abs(np.fft.rfft(y*np.hanning(len(y)),SR))**2
    v=np.array([10*np.log10(p[(F>=c/2**.5)&(F<c*2**.5)].sum()) for c in C]);return v-10*np.log10((10**(v/10)).sum())
g=np.zeros(9)
for _ in range(3):
    n=mix.shape[1];f=np.fft.rfftfreq(n,1/SR);G=np.interp(np.log(np.maximum(f,20)),np.log(C),g);y=np.fft.irfft(np.fft.rfft(mix)*10**(G/20),n);g=np.clip(g+(TG-octs(y))*.8,-6,6)
G=np.interp(np.log(np.maximum(f,20)),np.log(C),g*.85);mix=np.fft.irfft(np.fft.rfft(mix)*10**(G/20),n);print('EQ',np.round(g*.85,1))
mix=comp(mix/np.max(np.abs(mix)),-17,1.7,.040)
TARGET=float(next((a[6:] for a in sys.argv if a.startswith('--rms=')),-13.6))
i0,i1=int(6*SR),int(30*SR);q=db(TARGET)/np.sqrt(np.mean(mix[:,i0:i1]**2));mix=np.tanh(mix*q*.92)/.92
mix=limiter(mix,-1.3)[:,:int(DUR*SR)];n=int(.55*SR);mix[:,-n:]*=np.cos(np.linspace(0,np.pi/2,n))**1.5      # 最後は静かに消える
wavfile.write('audio/mix.wav',SR,(np.clip(mix,-1,1).T*32767).astype(np.int16))
if '--stems' in sys.argv:
    q=lambda v,a,b:20*np.log10(np.sqrt(np.mean(v[:,int(a*SR):int(b*SR)]**2))+1e-6);print('区間     '+' '.join(f'{k:>6}' for k in stem))
    for a,b in ((0,1.5),(1.5,4.5),(4.5,4.9),(6,6.75),(7.5,9),(9,10.1),(10.5,12),(12,13.5),(13.5,14.7),(15,16.4),(16.5,18),(18,19.5),(19.5,21),(21,21.7),(21.75,22.4),(22.5,24),(24,25.1),(25.5,27),(27,28.5),(28.5,29.5)): print(f'{a:>5}-{b:<5}'+' '.join(f'{q(v,a,b):6.1f}' for v in stem.values()))
print('mix %.1fs'%(time.time()-t0_))
