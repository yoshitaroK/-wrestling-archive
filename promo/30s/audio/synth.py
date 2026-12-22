# 音の部品(ぜんぶ計算で作る。録音された音は使わない)
import numpy as np
from scipy.signal import butter,sosfilt,fftconvolve,sosfiltfilt
from scipy.ndimage import maximum_filter1d,uniform_filter1d
SR=48000
R=np.random.default_rng(20261222)
def T(d): return np.arange(int(round(d*SR)))/SR
def m2f(m): return 440.0*2**((np.asarray(m,float)-69)/12)
def db(x): return 10**(x/20)
def bp(x,lo,hi,o=2): return sosfilt(butter(o,[max(10,lo),min(SR*.49,hi)],'band',fs=SR,output='sos'),x)
def lp(x,f,o=2): return sosfilt(butter(o,min(f,SR*.49),'low',fs=SR,output='sos'),x)
def hp(x,f,o=2): return sosfilt(butter(o,f,'high',fs=SR,output='sos'),x)
def noise(n): return R.standard_normal(n)
def norm(x,p=1.0): return x*(p/(np.max(np.abs(x))+1e-9))
def fade(x,a=.002,b=.01):
    x=x.copy();n=x.shape[-1];i=min(n,int(a*SR));j=min(n,int(b*SR))
    if i:x[...,:i]*=np.linspace(0,1,i)
    if j:x[...,-j:]*=np.linspace(1,0,j)
    return x
def tvlp(x,fc,o=2,bank=14):
    """時間で動くローパス(いくつかの固定フィルターをなめらかに混ぜる)"""
    fc=np.broadcast_to(fc,x.shape[-1:]).astype(float);a,b=np.log(max(30,fc.min())),np.log(min(SR*.45,max(fc.max(),fc.min()*1.02)))
    g=np.linspace(a,b,bank);pos=np.interp(np.log(np.clip(fc,30,SR*.45)),g,np.arange(bank));out=np.zeros_like(x);i0=np.floor(pos).astype(int);w=pos-i0
    for i in range(bank):
        k=np.where(i0==i,1-w,0)+np.where(i0==i-1,w,0)
        if k.any(): out+=lp(x,np.exp(g[i]),o)*k
    return out
def tvbp(x,fc,q=1.4,bank=16):
    fc=np.broadcast_to(fc,x.shape[-1:]).astype(float);a,b=np.log(max(40,fc.min())),np.log(min(SR*.42,max(fc.max(),fc.min()*1.02)));g=np.linspace(a,b,bank)
    pos=np.interp(np.log(fc),g,np.arange(bank));out=np.zeros_like(x);i0=np.floor(pos).astype(int);w=pos-i0
    for i in range(bank):
        k=np.where(i0==i,1-w,0)+np.where(i0==i-1,w,0);f=np.exp(g[i])
        if k.any(): out+=bp(x,f/2**(.5/q),min(f*2**(.5/q),SR*.48))*k
    return out
def saw(f,n=None,ph=None):
    """エイリアスの少ないのこぎり波(polyBLEP)"""
    f=np.broadcast_to(np.asarray(f,float),(n,)) if n else np.asarray(f,float)
    dt=f/SR;p=(np.cumsum(dt)+(R.random() if ph is None else ph))%1.0;y=2*p-1
    a=p<dt;t=p[a]/dt[a];y[a]-=t+t-t*t-1
    b=p>1-dt;t=(p[b]-1)/dt[b];y[b]-=t*t+t+t+1
    return y
def pan(x,p):  # -1..1
    a=(np.clip(p,-1,1)+1)*np.pi/4;return np.stack([x*np.cos(a),x*np.sin(a)])*1.2
# ---------- 残響 ----------
def ir(rt=2.2,pre=.018,lo=1.15,hi=.45,size=1.0,seed=1):
    r=np.random.default_rng(seed);n=int((rt*1.15+pre)*SR);t=np.arange(n)/SR;out=[]
    for c in range(2):
        x=r.standard_normal(n);y=np.zeros(n)
        for (a,b,k) in ((20,250,lo),(250,1200,1.0),(1200,4200,.78),(4200,14000,hi)):
            y+=(bp(x,a,b) if a>20 else lp(x,b))*np.exp(-6.91*t/(rt*k))
        y*=np.clip(t/(.03*size),0,1)**.6
        for _ in range(14):
            i=int(r.uniform(.004,.075*size)*SR);y[i]+=r.uniform(-1,1)*4.5*np.exp(-i/SR*14)
        z=np.zeros(n+int(pre*SR));z[int(pre*SR):]=y;out.append(z/np.sqrt(np.sum(z**2)))
    return np.stack(out)
def verb(x,h):
    x=np.atleast_2d(x);x=np.repeat(x,2,0) if x.shape[0]==1 else x
    return np.stack([fftconvolve(x[c],h[c]) for c in range(2)])
# ---------- 打楽器 ----------
def kick(d=.55,f=47,punch=1.0,drive=2.4):
    t=T(d);fr=f+150*np.exp(-t*30)+1100*np.exp(-t*260)*punch;x=np.sin(2*np.pi*np.cumsum(fr)/SR)*np.exp(-t*6.5)
    x+=bp(noise(len(t)),1500,6000)*np.exp(-t*240)*.30*punch;return fade(np.tanh(x*drive)/np.tanh(drive),.0005,.05)
def taiko(f=62,d=1.5,hard=1.0,seed=0):
    r=np.random.default_rng(seed);t=T(d);x=np.zeros(len(t));gl=1+.22*np.exp(-t*24)
    for ra,a,k in ((1,1,4.6),(1.52,.62,8),(2.02,.46,11),(2.51,.34,15),(2.96,.25,19),(3.55,.18,24),(4.3,.12,30)):
        x+=a*np.sin(2*np.pi*np.cumsum(f*ra*(1+r.uniform(-.012,.012))*gl)/SR+r.uniform(0,.5))*np.exp(-t*k)
    x+=(lp(noise(len(t)),2600)*np.exp(-t*70)*1.5+bp(noise(len(t)),700,3800)*np.exp(-t*34)*.42)*hard
    return fade(np.tanh(x*1.5)*.8,.0006,.1)
def taikos(f=60,n=5,spread=.007,d=1.6,hard=1.0,seed=0):
    r=np.random.default_rng(seed+91);L=int((d+.05)*SR);o=np.zeros((2,L))
    for i in range(n):
        x=taiko(f*r.uniform(.93,1.09),d,hard*r.uniform(.8,1.2),seed*13+i);k=int(abs(r.normal(0,spread))*SR);p=pan(x,(i/(max(1,n-1))*2-1)*.75);o[:,k:k+len(x)]+=p[:,:L-k]*r.uniform(.8,1)
    return o/np.max(np.abs(o))
def snare(d=.42,tone=185,seed=0):
    t=T(d);x=np.sin(2*np.pi*np.cumsum(tone*(1+.5*np.exp(-t*60)))/SR)*np.exp(-t*20)*.8+np.sin(2*np.pi*tone*1.78*t)*np.exp(-t*28)*.4
    n=hp(noise(len(t)),900);x+=n*np.exp(-t*13)*.42+hp(noise(len(t)),3500)*np.exp(-t*36)*.45;return fade(np.tanh(x*1.7),.0004,.05)
def clap(d=.34):
    t=T(d);x=np.zeros(len(t));n=bp(noise(len(t)),900,5200)
    for k,g in ((0,.7),(.011,.8),(.021,.9),(.033,1.0)):
        e=np.where(t>=k,np.exp(-(t-k)*(95 if k<.03 else 17)),0);x+=n*e*g
    return fade(np.tanh(x*.9),.0005,.05)
def hat(d=.07,k=70,f=8200):
    t=T(d);x=hp(noise(len(t)),f)*.7
    for q in (5321,6431,7543,8237,9311,10987): x+=np.sign(np.sin(2*np.pi*q*t+q))*.08
    return fade(hp(x,6500)*np.exp(-t*k),.0004,.01)
def crash(d=3.2,k=1.7,seed=0):
    r=np.random.default_rng(seed+7);t=T(d);o=[]
    for c in range(2):
        x=hp(r.standard_normal(len(t)),3200)*.55
        for i in range(46):
            f=np.exp(r.uniform(np.log(2300),np.log(13500)));x+=.055*np.sin(2*np.pi*f*t+r.uniform(0,6.28))*np.exp(-t*r.uniform(.2,2.4))
        o.append(x*(np.exp(-t*k)*.75+.6*np.exp(-t*14)))
    return fade(np.stack(o),.0008,.2)
def metal(f=196,d=1.6,k=3.2,seed=0):
    r=np.random.default_rng(seed+17);t=T(d);x=np.zeros(len(t))
    for ra,a in ((1,1),(1.483,.7),(2.217,.75),(2.905,.5),(3.71,.55),(4.93,.4),(6.21,.35),(7.88,.25),(9.9,.18)):
        x+=a*np.sin(2*np.pi*f*ra*t+r.uniform(0,6.28))*np.exp(-t*k*(.6+.28*ra))
    x+=hp(noise(len(t)),2500)*np.exp(-t*160)*.8;return fade(np.tanh(x*.8),.0004,.1)
def subdrop(d=1.6,f0=98,f1=33,k=2.0,glide=5.5):
    t=T(d);x=np.sin(2*np.pi*np.cumsum(f1+(f0-f1)*np.exp(-t*glide))/SR)*np.exp(-t*k);return fade(np.tanh(x*1.8)/1.05,.002,.2)
def blast(d=1.8,k=3.0,f0=5200,f1=160,seed=0):
    n=int(d*SR);t=T(d);o=[]
    for c in range(2): o.append(tvlp(noise(n),f1+(f0-f1)*np.exp(-t*7))*np.exp(-t*k))
    o=np.stack(o);return fade(np.tanh(o*1.6),.001,.2)
# ---------- 効果音 ----------
def whoosh(d,f0,f1,peak=.7,p0=-.6,p1=.6,q=1.1,sharp=2.2):
    n=int(d*SR);u=np.linspace(0,1,n);f=np.exp(np.interp(u,[0,peak,1],[np.log(f0),np.log(f1),np.log(f0*1.4)]));e=np.where(u<peak,(u/peak)**sharp,np.clip((1-u)/(1-peak),0,1)**1.4)
    x=tvbp(noise(n),f,q)*e;x=norm(x);a=(np.interp(u,[0,1],[p0,p1])+1)*np.pi/4;return np.stack([x*np.cos(a),x*np.sin(a)])
def suck(d,seed=0):
    """すい込まれる音(さかさまのシンバル+低い音)"""
    c=crash(d+.05,k=3.2/d,seed=seed)[:,::-1][:,-int(d*SR):];t=T(d);u=t/d;n=c.shape[1];c=c*u[:n]**1.6;s=np.sin(2*np.pi*np.cumsum(60+240*u**3)/SR)*u**4*.35;c=c+s[:n];return fade(norm(c),.005,.002)
def riser(d,f0=200,f1=7000):
    n=int(d*SR);u=np.linspace(0,1,n);o=[]
    for c in range(2): o.append(tvbp(noise(n),np.exp(np.log(f0)+(np.log(f1)-np.log(f0))*u**1.2),1.2)*u**2.2)
    return fade(norm(np.stack(o)),.01,.002)
def pitchriser(d,m0,m1,k=2.2):
    n=int(d*SR);u=np.linspace(0,1,n);o=np.zeros((2,n))
    for i in range(6):
        f=m2f(m0+(m1-m0)*u**1.6)*(1+(i-2.5)*.0035);o+=pan(saw(f),(i-2.5)/2.5)
    o=np.stack([tvlp(o[c],300+6000*u**2) for c in range(2)]);return fade(norm(o*u**k),.01,.002)
def whistle(d,seed=0,trill=34):
    """審判の笛(玉の入った笛)"""
    n=int(d*SR);t=T(d);r=np.random.default_rng(seed+3);e=np.clip(t/.012,0,1)*np.clip((d-t)/.03,0,1);wob=np.sin(2*np.pi*np.cumsum(trill*(1+.10*np.sin(2*np.pi*3.1*t)))/SR)
    am=.62+.38*np.clip(wob*1.6,-1,1);f=2890*(1-.05*np.exp(-t*60))*(1+.016*wob);ph=2*np.pi*np.cumsum(f)/SR
    x=np.sin(ph)+.42*np.sin(ph*1.071+1)+.16*np.sin(2*ph)+.06*np.sin(3*ph);x=x*am+bp(r.standard_normal(n),2200,5200)*.16*(.6+.4*am);return x*e*.6
def buzzer(d):
    t=T(d);x=np.zeros(len(t))
    for f,g in ((174.6,1),(176.1,.8),(220.4,.7),(349.7,.45),(87.2,.6)): x+=g*np.sign(np.sin(2*np.pi*f*t))*.5+g*.4*saw(f,len(t))
    x=np.tanh(lp(x,4200)*.8);return x*np.clip(t/.004,0,1)*np.clip((d-t)/.006,0,1)
def tick(f=2600,d=.045,k=170,body=720):
    t=T(d);x=bp(noise(len(t)),f*.8,f*1.5)*np.exp(-t*k*2.2)*1.6+np.sin(2*np.pi*f*t)*np.exp(-t*k*1.6)*.55+np.sin(2*np.pi*body*t)*np.exp(-t*k)*.5;return fade(norm(x),.0003,.004)
def beep(f=1046,d=.07): 
    t=T(d);x=np.sin(2*np.pi*f*t)+.3*np.sin(4*np.pi*f*t)+.15*np.sin(6*np.pi*f*t);return x*np.clip(t/.002,0,1)*np.clip((d-t)/.01,0,1)*.6
def ding(m=88,d=1.6,k=3.4):
    t=T(d);f=m2f(m);x=np.zeros(len(t))
    for ra,a,kk in ((1,1,1),(2.0,.45,1.5),(3.01,.22,2.3),(4.23,.18,3.2),(5.43,.10,4.4)): x+=a*np.sin(2*np.pi*f*ra*t)*np.exp(-t*k*kk)
    return fade(x*.6,.0008,.1)
# ---------- 楽器 ----------
def formant(x,F,o=1):
    y=np.zeros_like(x)
    for f,b,g in F: y+=sosfilt(butter(o,[f-b*.5,f+b*.5],'band',fs=SR,output='sos'),x)*g
    return y
AH=((780,130,1.0),(1150,140,.72),(2850,240,.30),(3700,300,.20),(4900,400,.07));OH=((460,110,1.0),(820,120,.55),(2700,220,.14),(3400,260,.10));EH=((560,110,1.0),(1750,180,.5),(2550,240,.35),(3600,300,.2))
def choir(notes,d,vow=AH,n=6,att=.10,rel=.30,seed=0,breath=.03,bright=1.0):
    r=np.random.default_rng(seed+41);L=int((d+rel)*SR);t=np.arange(L)/SR;o=np.zeros((2,L));e=np.clip(t/att,0,1)**1.3*np.where(t>d,np.exp(-(t-d)*7/rel*.9),1)
    for m in notes:
        for i in range(n):
            vr=r.uniform(4.7,5.9);dep=r.uniform(.10,.24)*np.clip((t-.12)/.35,0,1);jit=lp(r.standard_normal(L),6)*22
            f=m2f(m+r.normal(0,.055)+dep*np.sin(2*np.pi*vr*t+r.uniform(0,6.28))*.8+np.clip(jit,-1,1)*.06-.45*np.exp(-t*18)*r.random())
            sh=int(r.uniform(0,.022)*SR);x=saw(f,ph=r.random());x=np.concatenate([np.zeros(sh),x[:L-sh]]);x=lp(x,1500+m2f(m)*2.0,1)+r.standard_normal(L)*breath
            o+=pan(x*r.uniform(.8,1.1),r.uniform(-.95,.95))
    o=np.stack([formant(o[c],vow)*1.0+lp(o[c],600,1)*.05 for c in range(2)]);return o*e/np.sqrt(len(notes)*n)*2.4*bright
def brass(m,d,n=4,rel=.14,att=.035,bright=1.0,seed=0,vib=.12):
    r=np.random.default_rng(seed+61);L=int((d+rel)*SR);t=np.arange(L)/SR;o=np.zeros((2,L));e=np.clip(t/att,0,1)**.8*(.78+.22*np.exp(-t*7))*np.where(t>d,np.exp(-(t-d)*6/rel),1);f0=m2f(m)
    for i in range(n):
        f=m2f(m+r.normal(0,.045)+vib*np.clip((t-.22)/.3,0,1)*np.sin(2*np.pi*r.uniform(4.8,5.6)*t+r.random()*6)-.55*np.exp(-t*40)*r.random());sh=int(r.uniform(0,.012)*SR);x=saw(f,ph=r.random());x=np.concatenate([np.zeros(sh),x[:L-sh]]);o+=pan(x,(i/(max(1,n-1))*2-1)*.6)
    fc=np.clip(f0*(1.3+8.5*bright*e**1.6*(.75+.5*np.exp(-t*9))),200,9500);o=np.stack([tvlp(o[c],fc,2) for c in range(2)]);o=np.tanh(o/np.sqrt(n)*1.3);o+=.35*np.stack([bp(o[c],900,2100,1) for c in range(2)]);return o*e*.72
def spic(m,d=.16,n=6,seed=0,k=11,bright=1.0):
    """弦のきざみ"""
    r=np.random.default_rng(seed+5);L=int((d+.10)*SR);t=np.arange(L)/SR;o=np.zeros((2,L));f0=m2f(m)
    for i in range(n):
        x=saw(m2f(m+r.normal(0,.06)),L,r.random());sh=int(r.uniform(0,.009)*SR);x=np.concatenate([np.zeros(sh),x[:L-sh]]);o+=pan(x,(i/(max(1,n-1))*2-1)*.8)
    o/=np.sqrt(n);o+=np.stack([bp(r.standard_normal(L),1800,6500) for _ in range(2)])*.32*np.exp(-t*55);e=np.clip(t/.006,0,1)*(np.exp(-t*k)*.85+.15*np.exp(-t*3))*np.clip((L/SR-t)/.03,0,1)
    y=np.stack([tvlp(o[c],np.clip(700+f0*7*bright*np.exp(-t*7),400,9000),1) for c in range(2)]);y=y+.5*np.stack([bp(y[c],260,340,1)+bp(y[c],1000,1500,1)+.8*bp(y[c],2500,3400,1) for c in range(2)]);return y*e
def strings(notes,d,n=5,att=.09,rel=.30,seed=0,bright=1.0,trem=0):
    r=np.random.default_rng(seed+71);L=int((d+rel)*SR);t=np.arange(L)/SR;o=np.zeros((2,L));e=np.clip(t/att,0,1)**1.2*np.where(t>d,np.exp(-(t-d)*6/rel),1)
    for m in notes:
        for i in range(n):
            f=m2f(m+r.normal(0,.06)+.13*np.clip((t-.1)/.3,0,1)*np.sin(2*np.pi*r.uniform(5,6.3)*t+r.random()*6));x=saw(f,ph=r.random())
            if trem: x=x*(.55+.45*np.sign(np.sin(2*np.pi*trem*(1+r.uniform(-.06,.06))*t+r.random()*6)))
            o+=pan(x,r.uniform(-.95,.95))
    o/=np.sqrt(len(notes)*n);o=np.stack([lp(o[c],2600*bright+400,1) for c in range(2)]);o=o+.45*np.stack([bp(o[c],270,330,1)+bp(o[c],1000,1400,1)+.7*bp(o[c],2600,3400,1) for c in range(2)]);return o*e*.8
def braam(m,d,rel=.5,seed=0,bright=1.0):
    r=np.random.default_rng(seed+81);L=int((d+rel)*SR);t=np.arange(L)/SR;o=np.zeros((2,L));e=np.clip(t/.018,0,1)*(.70+.30*np.exp(-t*5))*np.where(t>d,np.exp(-(t-d)*7/rel),1)
    for dm,g in ((0,1),(12,.85),(19,.42),(24,.38),(31,.14)):
        for i in range(6):
            x=saw(m2f(m+dm+r.normal(0,.09)-.7*np.exp(-t*16)),ph=r.random());o+=pan(x*g,(i/5*2-1)*(.15 if dm==0 else .85))
    o/=3.2;fc=(260+3600*bright*np.clip(t/.03,0,1)*(.30+.70*np.exp(-t*3.0)));o=np.stack([tvlp(o[c],fc,2) for c in range(2)]);o=np.tanh(o*1.9);o=o+.55*np.stack([bp(o[c],380,520,1)+.8*bp(o[c],850,1250,1) for c in range(2)]);return np.tanh(o*1.1)*e*.8
def piano(m,d=2.6,vel=.7,seed=0):
    r=np.random.default_rng(seed+int(m));t=T(d);f=m2f(m);x=np.zeros(len(t));B=.0004
    for k in range(1,22):
        fk=k*f*np.sqrt(1+B*k*k)
        if fk>11000: break
        a=np.exp(-(k-1)*(.62-.30*vel))*(1 if k%7 else .25)
        for dt in (-.35,.35): x+=.5*a*np.sin(2*np.pi*(fk+dt*(1+k*.1))*t+r.uniform(0,6.28))*(.75*np.exp(-t*(1.6+k*.55+f*.0016))+.25*np.exp(-t*(.6+k*.2)))
    x+=lp(noise(len(t)),900)*np.exp(-t*70)*.12;return fade(x*np.clip(t/.002,0,1)*.7,.001,.3)
def bass(m,d,drive=2.2,seed=0,cut=900,k=0):
    r=np.random.default_rng(seed+111);L=int((d+.04)*SR);t=np.arange(L)/SR;f=m2f(m);s=np.sin(2*np.pi*f*t);x=sum(saw(f*(1+q),L,r.random()) for q in (-.006,.0,.007))/3
    x=tvlp(x,80+cut*(.35+.65*np.exp(-t*8)),2);y=np.tanh((s*.9+x*1.1)*drive)*.7;e=np.clip(t/.004,0,1)*np.clip((L/SR-t)/.03,0,1)*(np.exp(-t*k) if k else 1);return y*e
def blip(m,d=.09,k=34):
    t=T(d);f=m2f(m);return fade((np.sin(2*np.pi*f*t)+.35*np.sin(2*np.pi*f*2*t)+.12*np.sign(np.sin(2*np.pi*f*t)))*np.exp(-t*k)*.6,.001,.01)
def crowd(d,n=70,seed=0,rise=.12,k=.9):
    """会場の歓声(たくさんの声を合わせたもの)"""
    r=np.random.default_rng(seed+131);L=int(d*SR);t=np.arange(L)/SR;o=np.zeros((2,L));V=(AH,EH,OH)
    for i in range(n):
        base=r.uniform(170,520);f=base*(1+.22*np.sin(2*np.pi*r.uniform(.3,1.1)*t+r.random()*6)*r.random()+.05*np.sin(2*np.pi*r.uniform(4,7)*t))*(1+.5*np.exp(-t*3)*r.uniform(-.4,.4));x=saw(f,ph=r.random())*.7+r.standard_normal(L)*.5
        am=np.clip(.6+.6*np.sin(2*np.pi*r.uniform(.4,1.6)*t+r.random()*6),0,1);F=[(a*r.uniform(.9,1.15),b*1.4,g) for a,b,g in V[i%3]];o+=pan(formant(x,F)*am*r.uniform(.5,1.1),r.uniform(-1,1))
    nz=np.stack([bp(r.standard_normal(L),500,3200,1) for _ in range(2)])*2.2;o=o/np.sqrt(n)*3+nz*.35;return fade(o*np.clip(t/rise,0,1)*np.exp(-t*k),.005,.3)
def shout(d=.30,n=56,seed=0,lift=1.0):
    """大勢の「ヘイッ!」というかけ声"""
    r=np.random.default_rng(seed+171);L=int((d+.12)*SR);t=np.arange(L)/SR;o=np.zeros((2,L))
    for i in range(n):
        b=r.uniform(125,205) if i%3 else r.uniform(230,340);f=b*lift*(1+.16*np.exp(-((t-.05)/.05)**2)-.22*np.clip(t/d,0,1)**1.5+.012*np.sin(2*np.pi*r.uniform(5,8)*t));sh=int(abs(r.normal(0,.010))*SR);x=saw(f,ph=r.random())+r.standard_normal(L)*(.9*np.exp(-t*60)+.10)
        e=np.clip(t/.018,0,1)*np.where(t>d*.55,np.exp(-(t-d*.55)*18),1);k=r.uniform(.92,1.12);a=np.clip(t/(d*.8),0,1);y=formant(x,[(610*k,140,1.0),(1750*k,220,.62),(2600*k,300,.42),(3600*k,400,.2)])*(1-a)+formant(x,[(420*k,120,1.0),(2050*k,240,.55),(2750*k,300,.4),(3700*k,400,.2)])*a
        y=np.concatenate([np.zeros(sh),(y*e)[:L-sh]]);o+=pan(y*r.uniform(.5,1.1),r.uniform(-1,1))
    return fade(np.tanh(o/np.sqrt(n)*2.2)*.8,.002,.03)
def debris(d,n,dens,seed=0,fr=(2200,9500)):
    """こまかい板がぶつかる音。dens(u) = 時間ごとの多さ"""
    r=np.random.default_rng(seed+151);L=int(d*SR);o=np.zeros((2,L+4000));C=[]
    for i in range(18):
        f=np.exp(r.uniform(np.log(fr[0]),np.log(fr[1])));q=T(.03);C.append((np.sin(2*np.pi*f*q)*.6+bp(r.standard_normal(len(q)),f*.7,min(20000,f*1.4))*.8)*np.exp(-q*r.uniform(150,420)))
    u=np.linspace(0,1,400);w=np.array([dens(x) for x in u]);w/=w.sum()
    for x in r.choice(u,n,p=w): 
        k=int(min(.999,x+r.uniform(0,.0025))*L);c=C[r.integers(18)];o[:,k:k+len(c)]+=pan(c*r.uniform(.15,1)**1.5,r.uniform(-1,1))
    return o[:,:L]
# ---------- 仕上げ ----------
def env_follow(x,a=.004,r=.12):
    m=np.max(np.abs(x),0);m=maximum_filter1d(m,int(a*SR)*2+1);return uniform_filter1d(m,int(r*SR*.5))
def comp(x,th=-14,ratio=2.0,win=.030,makeup=0):
    p=np.sqrt(uniform_filter1d(np.mean(x**2,0),int(win*SR)))+1e-9;g=20*np.log10(p);red=np.where(g>th,(th-g)*(1-1/ratio),0);red=uniform_filter1d(red,int(.02*SR));return x*db(red+makeup)
def limiter(x,ceil=-1.2,look=.003,rel=.08):
    from scipy.signal import resample_poly
    up=np.max(np.abs(resample_poly(x,4,1,axis=-1)),0);m=up.reshape(-1,4)[:x.shape[1]].max(1) if up.size>=x.shape[1]*4 else np.max(np.abs(x),0)
    c=db(ceil);g=np.minimum(1,c/np.maximum(m,1e-9));w=int(look*SR)*2+1;g=-maximum_filter1d(-g,w)
    # ゆっくり戻す
    d=np.log(g);k=np.exp(-1/(rel*SR));from scipy.signal import lfilter
    y=d.copy();blk=64;n=len(d)//blk;dd=d[:n*blk].reshape(n,blk).min(1);o=np.empty(n);s=0.;kk=k**blk
    for i in range(n): s=min(dd[i],s*kk);o[i]=s
    y=np.interp(np.arange(len(d)),np.arange(n)*blk+blk/2,np.minimum(o,np.minimum(np.roll(o,1),np.roll(o,-1))));g=np.minimum(np.exp(uniform_filter1d(y,w)),1);return np.clip(x*g,-c,c)

# ---------- 一度作った音はファイルに取っておく(作り直しを速くする) ----------
import os,hashlib
CACHE=os.path.join(os.path.dirname(os.path.abspath(__file__)),'cache')
def _k(x): return np.round(x,6).tolist() if isinstance(x,np.ndarray) else round(float(x),6) if isinstance(x,(float,np.floating)) else repr(x)
def cached(f):
    src=hashlib.md5(open(os.path.abspath(__file__),'rb').read().split(('def '+f.__name__+'(').encode())[1].split(b'\ndef ')[0]).hexdigest()   # 作り方を変えたら作り直す
    def w(*a,**k):
        key=f.__name__+hashlib.md5(repr((src,[_k(x) for x in a],sorted((q,_k(v)) for q,v in k.items()))).encode()).hexdigest()[:16];p=os.path.join(CACHE,key+'.npy')
        if os.path.exists(p): return np.load(p).astype(float)
        y=f(*a,**k);os.makedirs(CACHE,exist_ok=True);np.save(p,np.asarray(y,np.float32));return y
    return w
for _n in ('choir','strings','brass','braam','spic','piano','bass','crowd','crash','whoosh','suck','riser','pitchriser','taikos','taiko','blast','metal','shout'): globals()[_n]=cached(globals()[_n])
