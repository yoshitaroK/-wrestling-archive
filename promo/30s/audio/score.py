# 30秒の曲と効果音(160BPM・ホ短調 → 最後にホ長調)。使い方: python audio/score.py(音符→ audio/seg.pkl)→ python audio/mix.py(→ audio/mix.wav)
import sys,os;sys.path.insert(0,os.path.dirname(__file__))
import numpy as np,time
from synth import *
from scipy.io import wavfile
B=.375;S16=B/4;BAR=1.5;DUR=30.0;N=int((DUR+4)*SR);t0_=time.time()
KEYS=('dr','im','bs','st','br','ch','pd','fx','ui');SK=('hall','room','arena')
# 場面の区切り:(始まり, 終わり, 終わったあと元の音が消える速さ, 残響が消える速さ, 残響の残し方)
SEGS=[(0,4.90,14,3.0,1.0),(4.90,5.992,120,14,.5),(5.992,6.75,90,7,.45),(6.75,7.120,120,12,.6),(7.120,14.698,60,4.5,.5),(14.698,16.494,140,20,.5),(16.494,20.990,70,4.0,.5),(20.990,25.120,120,9,.45),(25.120,25.492,200,30,.4),(25.492,DUR+4,0,0,1)]
SEG=[]
for a,b,kd,kw,fl in SEGS:
    i=int(a*SR);n=int((min(b+2.5,DUR+4)-a)*SR);SEG.append(dict(a=a,b=b,i=i,n=n,kd=kd,kw=kw,fl=fl,bus={k:np.zeros((2,n),np.float32) for k in KEYS},snd={k:np.zeros((2,n),np.float32) for k in SK}))
def put(b,x,t,g=1.0,p=0.0,hall=0,room=0,arena=0,seg=None):
    x=np.asarray(x);x=pan(x,p) if x.ndim==1 else x
    s=seg if seg is not None else next(q for q in SEG[::-1] if t>=q['a']-.004 or q is SEG[0])
    i=int(round(t*SR))-s['i']
    if i<0: x=x[:,-i:];i=0
    n=min(x.shape[1],s['n']-i)
    if n<=0: return
    x=x[:,:n]*g;s['bus'][b][:,i:i+n]+=x
    for k,v in (('hall',hall),('room',room),('arena',arena)):
        if v: s['snd'][k][:,i:i+n]+=x*v
KICKS=[]
C_={}
def once(k,f):
    if k not in C_: C_[k]=f()
    return C_[k]
def K(t,g=1.0): KICKS.append((t,g));put('dr',once('k',lambda:kick()),t,.80*g,0,room=.10)
def SN(t,g=1.0,big=True):
    put('dr',once('s',lambda:snare()),t,.50*g,.03,room=.35,hall=.10 if big else .03)
    if big: put('dr',once('c',lambda:clap()),t,.42*g,-.05,room=.3,hall=.12)
def TK(t,g=1.0,f=60,v=0,hard=1.0): put('dr',once(('t',f,v%4,hard),lambda:taikos(f,5,.006,1.5,hard,v%4)),t,.72*g,0,hall=.22,room=.12)
def H(t,g=1.0,op=False): put('dr',once(('h',op),lambda:hat(.22,15) if op else hat()),t,.16*g*R.uniform(.8,1.1),R.uniform(-.35,.35),room=.06)
def CR(t,g=1.0,v=0): put('dr',once(('cr',v),lambda:crash(3.4,1.5,v)),t,.17*g,0,hall=.15)
def IMP(t,g=1.0,size=1.0,m=28,v=0):
    """大きな衝撃:低い落ち+太鼓+ノイズ+金属"""
    KICKS.append((t,1.3*g));put('im',once(('sd',size),lambda:subdrop(1.2+1.0*size,104,m2f(m) if m2f(m)<44 else m2f(m-12),2.6-.9*size)),t,.62*g)
    put('im',once('ik',lambda:kick(.6,45,1.4,3.5)),t,.70*g,room=.2);put('im',once(('it',v),lambda:taikos(52,8,.008,2.0,1.4,v+20)),t,.75*g,hall=.38,arena=.15*size)
    put('im',once(('bl',size),lambda:blast(.7+1.1*size,max(1.4,7.0-2.9*size),6500,150)),t,.42*g,hall=.25);put('im',once(('mt',v),lambda:metal(m2f(m+24),1.8,2.8,v)),t,.12*g,-.1,hall=.5)
def TICK(t,g=1.0,hi=True,p=0): put('fx',once(('tk',hi),lambda:tick(2750 if hi else 2050,.05,150,820 if hi else 610)),t,.40*g,p,room=.22,hall=.05)

# ---------- 和音 ----------
CH={'Em':(28,[52,59,64,67,71],3,-2),'C':(24,[48,55,64,67,72],4,-1),'G':(31,[55,59,62,67,71],4,-1),'D':(26,[50,57,62,66,69],4,-2),'Am':(33,[45,52,60,64,69],3,-2),'Bm':(35,[47,54,59,62,66],3,-2),'E':(28,[52,59,64,68,71],4,-1),'EmG':(31,[55,59,64,67,71],3,-2)}
def ost(t,n,ch,g=1.0,octv=0,bright=1.0,g1=None):
    """弦の16分のきざみ"""
    r,_,th,sv=CH[ch];r=r+24 if r+24>=50 else r+36-(12 if r+36>=60 else 0);P=[0,0,7,0,th,0,2,0,0,7,0,th,2,0,sv,-5]
    for i in range(n):
        gg=g if g1 is None else g+(g1-g)*i/max(1,n-1);a=(1.0 if i%4==0 else .72 if i%2==0 else .6)*gg;m=r+P[i%16]+octv
        put('st',once(('sp',m,round(bright,1),i%3),lambda:spic(m,.15,6,i%3+m,12,bright)),t+i*S16+R.uniform(-.002,.002),.40*a,0,hall=.12,room=.10)
def BRM(t,d,ch,g=1.0,bright=1.0): put('br',braam(CH[ch][0]+(12 if CH[ch][0]<24 else 0),d,.45,int(t*10),bright),t,.62*g,0,hall=.28)
def CHO(t,d,ch,g=1.0,vow=AH,att=.08,rel=.35,up=0,bright=1.0,extra=()): put('ch',choir([m+up for m in CH[ch][1]]+list(extra),d,vow,5,att,rel,int(t*100),.03,bright),t,.40*g,0,hall=.42)
def STR(t,d,ch,g=1.0,att=.08,rel=.35,up=0,bright=1.0,trem=0,extra=()): put('st',strings([m+up for m in CH[ch][1]]+list(extra),d,4,att,rel,int(t*100),bright,trem),t,.30*g,0,hall=.30)
def BRS(t,d,m,g=1.0,bright=1.0,oct_=True):
    put('br',brass(m,d,4,.16,.03,bright,int(t*50)),t,.40*g,.08,hall=.30)
    if oct_: put('br',brass(m-12,d,4,.16,.03,bright*.9,int(t*50)+7),t,.36*g,-.12,hall=.28)
def BASS(t,d,ch,g=1.0,cut=900,drive=2.2,k=0,up=0):
    m=CH[ch][0]+(12 if CH[ch][0]<26 else 0)+up;put('bs',bass(m,d,drive,int(t*10),cut,k),t,.50*g)

# ========== 0.0–4.5 試合は、6分で終わる。 ==========
put('fx',whistle(.30,1),0.0,.34,.1,room=.35,hall=.5,arena=.5)
IMP(0.0,.50,.8);put('fx',crowd(4.6,50,3,.9,.05),0.0,.055,arena=.3)
put('pd',strings([28,40,47],4.4,4,.9,.1,3,.35),0.05,.30,hall=.2)                                    # 低い持続音
for i in range(4): TICK(i*B+.0,.85 if i else .4,i%2==0,(-1)**i*.12)
put('fx',suck(.55,2),1.5-.55,.20,hall=.1)
for i in range(4):
    t=1.5+i*B;IMP(t,.52+.05*i,.45,28,i);TK(t,.55,66,i);put('fx',whoosh(.26,500,5200,.55,(-1)**i*.7,-(-1)**i*.7),t-.12,.16,room=.1)
for i in range(8): TICK(1.5+i*B/2,.62,i%2==0,(-1)**i*.15)
ost(1.5,16,'Em',.22,0,.6,.42);put('fx',riser(2.95,180,6500),1.52,.20,hall=.15);put('fx',pitchriser(1.45,40,64,2.4),3.03,.16,hall=.2)
for i in range(6):
    t=3.0+i*B/2;TK(t,.62+.07*i,58,i,1.1);SN(t,.22+.05*i,False);put('im',once('ik',None),t,.38);KICKS.append((t,.6))
    if i%2: put('fx',whoosh(.20,700,6500,.6,.6,-.6),t-.10,.13)
IMP(3.0,.45,.4,28,5);ost(3.0,12,'Em',.48,0,1.0,.78);BASS(3.0,1.1,'Em',.35,500)
for i in range(12): TICK(3.0+i*S16,.5+.02*i,i%2==0,(-1)**i*.2)
for i in range(24): put('dr',once('s',None),3.375+i*S16/2 if i<8 else 3.75+(i-8)*S16/2,.05+.012*min(i,20),R.uniform(-.2,.2),room=.2) if 3.375+i*S16/2<4.12 else None
for i in range(4): put('fx',beep(988 if i<3 else 1318,.075),4.125+i*S16,.30,0,room=.3);TK(4.125+i*S16,.45+.12*i,64,i);SN(4.125+i*S16,.30+.08*i,False)
# ========== 4.5–6.0 ブザー/記録は、終わらない。 ==========
put('fx',buzzer(.42),4.5,.46,0,room=.25,hall=.35,arena=.35);IMP(4.5,.60,.9,28,2)
put('pd',strings([28,35],1.1,3,.35,.1,5,.25),4.92,.16)
put('fx',once('hb',lambda:lp(kick(.5,40,.1,1.5),160)),4.97,.50);put('fx',once('hb',None),5.16,.36)                                # 心臓の音
put('pd',piano(64,2.2,.45),4.9,.20,-.1,hall=.6);put('pd',piano(71,2.2,.45),5.06,.18,.15,hall=.6)
for i,(a,m) in enumerate(zip((5.475,5.625,5.749,5.8725),(64,67,71,76))):
    put('fx',metal(m2f(m),.7,7,i+3),a,.20,-.3+.2*i,room=.3,hall=.2);put('fx',once('lk',lambda:tick(1500,.07,90,300)),a,.62,-.3+.2*i,room=.3);put('im',once('hb2',lambda:taiko(74,.6,1.2,5)),a,.30+.05*i,room=.2)
x=5.25
while x<5.87: put('ui',once('rt',lambda:tick(4200,.018,420,1500)),x,.11,R.uniform(-.3,.3),room=.15);x+=1/ (44-26*max(0,(x-5.25)/.62))
put('fx',suck(.42,4),6.0-.42,.34,hall=.1);put('fx',pitchriser(.6,28,52,3),5.4,.10)
# ========== 6.0–9.0 歴代王者の回廊 ==========
IMP(6.0,1.0,1.4,28,3);BRM(6.0,.72,'Em',1.0);CR(6.0,1.1);ost(6.0,8,'Em',.85,0,1.2);BASS(6.0,.74,'Em',.85,1100);STR(6.0,.70,'Em',.5,.02,.1);BRS(6.0,.7,64,.55)
for x in (3,6): K(6.0+x*S16,.85)
for x in (2,4,5,6,7): H(6.0+x*S16,.9)
put('fx',whoosh(.7,300,2600,.5,-.9,.9),6.02,.20)
put('fx',once('pd1',lambda:np.sin(2*np.pi*np.cumsum(np.exp(np.linspace(np.log(420),np.log(38),int(.34*SR))))/SR)*np.linspace(1,0,int(.34*SR))**1.3),6.75,.20,room=.3)  # 明かりが落ちる
put('pd',strings([28],.36,3,.12,.05,8,.2),6.78,.12);TICK(6.9375,.5,True)
put('fx',suck(.24,5),7.125-.24,.28)
IMP(7.125,.85,.8,28,4);SN(7.125,.9);CR(7.125,.7,1);BRM(7.125,.34,'Em',.8);ost(7.125,4,'Em',.9,0,1.3);BASS(7.125,.36,'Em',.8);K(7.3125,.6);SN(7.40625,.4,False)
for i,(ch,mm) in enumerate((('C',67),('C',72),('D',69),('D',74))):
    t=7.5+i*B;IMP(t,.55+.06*i,.5,CH[ch][0]+12,i);TK(t,.55,62,i);BRS(t,.30,mm,.62+.06*i,1.1);BASS(t,.34,ch,.85);K(t+3*S16,.55)
    for q in range(4): H(t+q*S16,.8 if q%2==0 else .55)
STR(7.5,.72,'C',.55,.03,.05);STR(8.25,.72,'D',.65,.03,.05);CHO(7.5,.72,'C',.45,AH,.05,.08);CHO(8.25,.72,'D',.60,AH,.05,.05);ost(7.5,8,'C',.8,0,1.3);ost(8.25,8,'D',.95,0,1.5);SN(8.25,.8)
for i in range(8): SN(8.25+.375+i*S16/2,.22+.07*i,False)
put('fx',riser(1.5,250,9000),7.5,.26);put('fx',pitchriser(1.45,52,76,2.6),7.52,.15,hall=.1);put('fx',suck(.35,6),8.65,.30)
# ========== 9.0–12.0 6,476枚の板 ==========
IMP(9.0,1.12,1.6,31,5);CR(9.0,1.3,2);BRM(9.0,1.0,'G',.95,1.2);put('im',blast(2.4,1.7,9000,220,3),9.0,.34,hall=.3,arena=.3);put('fx',crowd(2.6,60,5,.05,1.2),9.0,.10,arena=.5)
put('fx',debris(1.25,900,lambda u:.9*np.exp(-u*3)+.25*u**3*3,1),9.02,.16,hall=.12);STR(9.0,1.05,'G',.6,.02,.1);CHO(9.0,1.05,'G',.55,AH,.03,.1);BASS(9.0,.9,'G',.7,1200,2.2,1.5)
for i in range(12): put('ui',blip([67,71,74,79][i%4]+12*(i//4%2),.08),9.0+i*S16,.05+.008*i,(-1)**i*.6,hall=.2,room=.1)
put('fx',whoosh(.62,300,5200,.93,.8,-.1,1.0,2.4),10.125-.60,.34,hall=.1);put('fx',suck(.4,7),10.125-.4,.26)
IMP(10.125,.92,1.0,31,6);SN(10.125,.8);CR(10.125,.8,1);BRS(10.125,.34,74,.8,1.2);BRS(10.125,.34,67,.5,1.1,False);put('fx',debris(.5,260,lambda u:np.exp(-u*9),3),10.125,.16);BASS(10.125,.36,'G',.8);ost(10.125,4,'G',.8,0,1.3)
K(10.5);TK(10.5,.5,60,1)
for x,g in ((3,.8),(6,.9),(10,.75)): K(10.5+x*S16,g)
SN(11.25,1.0)
for x in range(12): H(10.5+x*S16,.95 if x%2==0 else .6)
for x in (9.67,10.33,11): H(10.5+x*S16,.5)
ost(10.5,12,'D',.85,0,1.3);BASS(10.5,.52,'D',.85);BASS(11.0625,.54,'D',.8);STR(10.5,1.1,'D',.45,.05,.05);BRS(10.5,.55,69,.55);BRS(11.0625,.55,66,.5)
put('fx',whoosh(.66,260,3400,.55,-.95,.95),10.92,.30,hall=.12);put('fx',debris(.6,320,lambda u:np.sin(np.pi*u)**2,4),10.95,.10)
IMP(11.625,.78,.9,26,7);put('fx',once('press',lambda:np.concatenate([tick(900,.05,80,240),np.zeros(10)])),11.625,.7,0,room=.2);put('fx',suck(.36,8),12.0-.36,.30);put('fx',ding(86,1.0,5),11.625,.16,hall=.4);SN(11.8125,.5,False);SN(11.90625,.6,False);TK(11.8125,.5,70,2);TK(11.90625,.6,64,3)
# ========== 12.0–15.0 1,483人の名前 ==========
IMP(12.0,.85,1.0,28,8);CR(12.0,.9,2);CHO(12.0,1.46,'Em',.95,AH,.06,.12);STR(12.0,1.46,'Em',.6,.04,.1);ost(12.0,16,'Em',.75,0,1.2);BRM(12.0,.6,'Em',.6)
for x,g in ((3,.8),(6,.9),(10,.8),(11,.5)): K(12.0+x*S16,g)
SN(12.75,1.0);SN(13.40625,.4,False)
for x in range(16): H(12.0+x*S16,.95 if x%2==0 else .55,x in(4,12))
BASS(12.0,.54,'Em',.9);BASS(12.5625,.54,'Em',.85);BASS(13.125,.36,'Em',.85)
for a,d,m in ((12.0,.54,71),(12.5625,.54,76),(13.125,.35,78),(13.5,.73,79),(14.25,.45,76)): BRS(a,d,m,.92,1.15)
put('fx',riser(1.1,220,7000),12.4,.20);put('fx',whoosh(1.1,180,2400,.92,.0,.0,.9,2.6),12.42,.22);put('fx',suck(.3,9),13.2,.2)
IMP(13.5,1.0,1.1,36,9);CR(13.5,1.0,1);CHO(13.5,1.18,'C',1.15,AH,.03,.10,0,1.1,(76,));STR(13.5,1.18,'C',.8,.03,.08,0,1.1);ost(13.5,12,'C',.85,0,1.4);BASS(13.5,.54,'C',.95);BASS(14.0625,.60,'C',.85)
for x,g in ((3,.8),(6,.9),(10,.75)): K(13.5+x*S16,g)
SN(14.25,1.0)
for x in range(12): H(13.5+x*S16,.95 if x%2==0 else .55)
put('fx',whoosh(1.0,900,3800,.5,-.9,.9,.8,1.2),13.55,.16)
put('fx',once('pd2',lambda:np.sin(2*np.pi*np.cumsum(np.exp(np.linspace(np.log(520),np.log(30),int(.42*SR))))/SR)*np.linspace(1,0,int(.42*SR))**1.2),14.70,.26,room=.3,hall=.15);put('fx',tick(700,.09,50,150),14.70,.50,0,room=.4,hall=.3);put('im',lp(taiko(48,1.2,.5,9),300),14.70,.45)
# ========== 15.0–16.5 静寂・タップ ==========
put('pd',np.stack([lp(noise(int(1.5*SR)),420),lp(noise(int(1.5*SR)),420)])*.05*np.hanning(int(1.5*SR)),15.0,.5)
put('fx',once('hb',None),15.02,.34);put('fx',once('hb',None),15.77,.34)
for i,a in enumerate((15.323,15.434,15.506,15.584,15.711)): put('ui',once('row',lambda:tick(3400,.022,330,1200)),a,.30,-.1+.05*i,room=.25)
put('ui',blip(76,.30,12),16.03,.10,0,hall=.35,room=.2)
put('ui',tick(1250,.06,95,210),16.3125,.85,0,room=.3,hall=.12);put('ui',ding(88,1.2,5),16.3125,.17,.1,hall=.5);put('ui',ding(95,1.0,6),16.3125,.09,-.1,hall=.5);put('fx',once('hb',None),16.3125,.55);put('fx',suck(.19,10),16.31,.42)
# ========== 16.5–18.0 決勝が、始まる。 ==========
IMP(16.5,1.18,1.6,28,10);CR(16.5,1.3,2);BRM(16.5,.75,'Em',1.05,1.35);put('fx',crowd(4.6,85,11,.05,.32),16.5,.13,arena=.45);put('fx',blast(1.0,5,12000,900,9),16.5,.20)
def full(t,n=16,sn=(4,12),kk=((0,1),(3,.7),(6,.9),(8,.95),(10,.8),(11,.55))):
    for x,g in kk:
        if x<n: K(t+x*S16,g)
    for x in sn:
        if x<n: SN(t+x*S16,1.0)
    for x in range(n): H(t+x*S16,1.0 if x%4==2 else .7,x%4==2)
full(16.5);ost(16.5,16,'Em',.8,12,1.4);ost(16.5,16,'Em',.6,0,1.5);STR(16.5,1.48,'Em',.8,.02,.05,0,1.2);CHO(16.5,1.48,'Em',1.0,AH,.03,.06,0,1.15)
for i in range(8): BASS(16.5+i*B/2,.17,'Em',.95,1500,2.8)
for a,d,m in ((16.5,.54,76),(17.0625,.54,79),(17.625,.35,78)): BRS(a,d,m,1.0,1.3)
for i in range(8): put('dr',taiko(118+7*i,.35,1.4,i),16.6875+i*.0469,.20+.02*i,-.6+.17*i,room=.3)
put('fx',whoosh(.42,400,7000,.85,.9,-.9),18.0-.38,.34);SN(17.90625,.6,False)
# ========== 18.0–19.5 組・崩・投・勝 ==========
for i,(ch,mm) in enumerate((('Am',69),('Bm',71),('C',72),('D',74))):
    t=18.0+i*B;IMP(t,.98+.05*i,.7,CH[ch][0]-(12 if CH[ch][0]>32 else 0),11+i);TK(t,.9,56,i,1.3);BRM(t,.24,ch,.85,1.4);BRS(t,.26,mm+(0 if i<2 else 0),.95,1.35);CHO(t,.24,ch,1.05,AH,.015,.06,0,1.2);STR(t,.24,ch,.8,.01,.05,0,1.3);BASS(t,.30,ch,1.0,1500,3.0)
    put('fx',whoosh(.17,900,8000,.62,(-1)**i*.95,0),t+S16-.09,.34);SN(t+S16+.012,.95);TK(t+S16+.012,.6,84,i,1.4);put('fx',metal(330*(1+.12*i),.5,9,i+30),t+S16+.012,.16,(-1)**i*.4,room=.3)
    H(t+2*S16,.8);H(t+3*S16,.8);K(t+3*S16,.45)
for i in range(4): SN(19.125+S16*2+i*S16/2,.45+.1*i,False)
for i in range(4): put('fx',shout(.26,56,i,1+.06*i),18.0+i*B-.012,.36+.03*i,0,hall=.25,arena=.25)
put('fx',suck(.25,12),19.25,.24)
# ========== 19.5–21.0 6,668の成績 ==========
IMP(19.5,1.05,1.0,31,15);CR(19.5,1.1,1);full(19.5,16,(4,12));ost(19.5,8,'G',.8,12,1.5);ost(20.25,8,'D',.85,12,1.6);ost(19.5,8,'G',.6,0,1.5);ost(20.25,8,'D',.6,0,1.5)
STR(19.5,.73,'G',.8,.02,.04,0,1.2);STR(20.25,.73,'D',.85,.02,.05,0,1.3);CHO(19.5,.73,'G',1.1,AH,.02,.05,0,1.2,(74,));CHO(20.25,.73,'D',1.15,AH,.02,.05,0,1.2,(74,))
for i in range(4): BASS(19.5+i*B/2,.17,'G',.95,1500,2.8);BASS(20.25+i*B/2,.17,'D',1.0,1500,2.8)
for a,d,m in ((19.5,.36,74),(19.875,.36,79),(20.25,.54,81),(20.8125,.17,78)): BRS(a,d,m,1.0,1.35)
r=np.random.default_rng(5)
for i in range(30): put('ui',blip([79,83,86,91,86,83][i%6],.06,50),19.5+i*S16/2,.07,r.uniform(-.9,.9),room=.2,hall=.12)
put('fx',riser(.8,300,9000),20.2,.24);put('fx',whoosh(.9,250,2600,.5,-1,1,1,1.2),19.55,.22)
for i in range(4): TK(20.625+i*S16,.45+.1*i,72-4*i,i)
# ========== 21.0–22.5 勝った日も、負けた日も。 ==========
put('im',lp(taikos(46,6,.01,2.4,.3,40),420),21.0,.62,hall=.6);put('im',lp(taikos(42,6,.01,2.4,.3,41),380),21.75,.60,hall=.6)
for j,(t,ns,top) in enumerate(((21.0,(36,43,52,59),(76,79)),(21.75,(33,40,48,55),(72,71)))):
    for i,m in enumerate(ns): put('pd',piano(m,2.4,.62,j),t+i*.004,.36,-.3+.15*i,hall=.55)
    put('pd',piano(top[0],2.2,.72,j),t+.006,.52,.1,hall=.6);put('pd',piano(top[1],2.0,.60,j),t+.375,.42,.18,hall=.6)
put('ch',choir([52,55,59,64],.70,OH,6,.12,.35,501,.05,.8),21.0,.26,hall=.7);put('ch',choir([45,52,57,60],.80,OH,6,.12,.45,502,.05,.7),21.75,.26,hall=.7)
put('pd',strings([48,55,64],.70,4,.10,.3,31,.5),21.0,.16,hall=.5);put('pd',strings([45,52,60],.80,4,.10,.3,32,.4),21.75,.16,hall=.5)
put('pd',np.stack([bp(noise(int(1.6*SR)),300,1400),bp(noise(int(1.6*SR)),300,1400)])*np.hanning(int(1.6*SR))*.10,21.6,.30,hall=.3)
# ========== 22.5–25.5 あの6分は、ここにある。 ==========
IMP(22.5,.42,.9,33,16);put('fx',crowd(3.0,80,21,1.6,-.25),22.45,.045,arena=.5)
STR(22.5,.74,'Am',.62,.10,.12,0,.8);STR(23.25,.74,'EmG',.74,.06,.12,0,.95);CHO(22.5,.74,'Am',.62,OH,.12,.12);CHO(23.25,.74,'EmG',.85,AH,.06,.12)
for a,d,m in ((22.5,.36,69),(22.875,.36,72),(23.25,.36,71),(23.625,.36,76)): BRS(a,d,m,.50+.1*(a-22.5),.7);put('st',strings([m,m+12],d,4,.04,.12,int(a*9),.9),a,.17,hall=.35)
put('bs',bass(33,.72,1.5,1,350),22.5,.42);put('bs',bass(31,.72,1.7,2,500),23.25,.50)
inv=lambda v:(v/4)**(1/3) if v<.5 else 1-((2-2*v)**(1/3))/2
for i in range(1,37): TICK(22.62+1.38*inv(i/36),.30+.30*(i/36),i%2==0,np.sin(i*.55)*.7)                                     # 時計がもどる
for i in range(16): TK(22.5+i*S16,(.14+.46*(i/15)**1.4)*(1 if i%4==0 else .72),60+(i%2)*6,i,.8)
for i in range(16): put('dr',once('s',None),23.25+i*S16/2,.05+.022*i,.1*np.sin(i),room=.3)
put('fx',riser(1.5,200,8000),22.5,.20);put('fx',debris(1.3,600,lambda u:.2+u*.8,8),22.6,.07,hall=.2);put('fx',suck(.4,13),23.6,.26)
IMP(24.0,1.0,1.3,36,17);CR(24.0,1.2,2);STR(24.0,.74,'C',1.0,.02,.05,0,1.2,0,(76,));STR(24.75,.37,'D',1.0,.02,.02,0,1.3,0,(78,));CHO(24.0,.74,'C',1.30,AH,.03,.05,0,1.2,(76,79));CHO(24.75,.37,'D',1.40,AH,.02,.02,0,1.25,(78,81))
BRS(24.0,.74,79,1.0,1.3);BRS(24.75,.37,81,1.05,1.4);BRS(24.0,.74,72,.6,1.1,False);BRS(24.75,.37,74,.6,1.2,False);BRM(24.0,.70,'C',.7,1.2);BRM(24.75,.36,'D',.8,1.3);BASS(24.0,.74,'C',1.0,1100);BASS(24.75,.37,'D',1.0,1300);ost(24.0,8,'C',.75,12,1.5);ost(24.75,4,'D',.85,12,1.6)
for x in (0,4,8): TK(24.0+x*S16,.9,56,x,1.2);K(24.0+x*S16,.9)
SN(24.375,.8);SN(24.75,.9);IMP(24.75,.6,.5,38,18)
for i in range(12): SN(24.75+i*S16/3,.22+.05*i,False)
for x in range(12): H(24.0+x*S16,.9)
put('fx',crowd(1.3,80,23,.05,.1),24.0,.13,arena=.4)
put('fx',whistle(.345,5,36),25.125,.40,0,room=.3,hall=.35,arena=.4);put('fx',suck(.345,14),25.125,.36);put('fx',whoosh(.345,220,6000,.96,.7,0,1,2.0),25.125,.34)
# ========== 25.5–30.0 ロゴ ==========
IMP(25.5,1.35,2.0,28,19);CR(25.5,1.5,2);CR(25.5,.9,1);put('im',blast(3.0,1.3,11000,140,12),25.5,.40,hall=.35,arena=.4);BRM(25.5,1.36,'E',1.05,1.4);CHO(25.5,1.46,'E',1.45,AH,.02,.10,0,1.25,(76,83));STR(25.5,1.46,'E',1.05,.02,.08,0,1.3,0,(76,83))
BRS(25.5,1.42,83-12,1.0,1.3);BRS(25.5,1.42,68,.6,1.1,False);BRS(25.5,1.42,76,.7,1.2,False);BASS(25.5,1.42,'E',1.05,1000,2.4,.4);ost(25.5,16,'E',.65,12,1.5);ost(25.5,16,'E',.5,0,1.4);put('fx',crowd(4.4,95,31,.05,.42),25.5,.15,arena=.5)
TK(25.5,1.0,50,3,1.3)
for x,g in ((6,.6),(8,1.0),(11,.55),(12,.7),(14,.8),(15,.85)): TK(25.5+x*S16,g*.85,58,x,1.2)
SN(26.25,1.0);K(26.25,.9);K(26.0625,.7)
for i in range(25): put('ui',once(('kb',i%3),lambda:tick(2300+300*(i%3),.03,240,900)),26.625+i*.0375,.17,-.5+i*.04,room=.2)
IMP(27.0,.95,1.0,36,20);CR(27.0,.9,1);CHO(27.0,.74,'C',1.35,AH,.02,.05,0,1.2,(76,84));STR(27.0,.74,'C',1.0,.02,.05,0,1.2,0,(76,84));BRS(27.0,.73,72,1.0,1.3);BRS(27.0,.73,79,.6,1.2,False);BRM(27.0,.7,'C',.7,1.2);BASS(27.0,.74,'C',1.0,1100);ost(27.0,8,'C',.7,12,1.5)
IMP(27.75,.95,.9,38,21);CHO(27.75,.72,'D',1.45,AH,.02,.04,0,1.25,(78,86));STR(27.75,.72,'D',1.05,.02,.04,0,1.3,0,(78,86));BRS(27.75,.70,74,1.05,1.35);BRS(27.75,.70,81,.65,1.25,False);BRM(27.75,.68,'D',.8,1.3);BASS(27.75,.72,'D',1.0,1200);ost(27.75,8,'D',.8,12,1.6)
SN(27.375,.8);SN(28.125,.9);K(27.28,.7);K(27.5625,.8);K(28.03,.7)
for i in range(6): TK(28.125+i*S16/1.5,.4+.09*i,70-3*i,i,1.2);SN(28.125+i*S16/1.5,.25+.06*i,False)
put('fx',suck(.4,15),28.1,.28)
IMP(28.5,1.30,1.8,28,22);CR(28.5,1.3,2);CHO(28.5,.62,'E',1.40,AH,.02,.65,0,1.2,(76,80));STR(28.5,.55,'E',1.1,.02,.60,0,1.2,0,(76,80,88));BRS(28.5,.50,76,1.05,1.3);BRS(28.5,.50,80,.7,1.2,False);BRM(28.5,.50,'E',.95,1.3);BASS(28.5,.7,'E',1.05,900,2.2,1.2)
put('fx',ding(88,1.6,2.6),28.5,.13,.25,hall=.5);put('fx',ding(92,1.6,3),28.5,.08,-.2,hall=.5)
for i,t in enumerate((27.0,27.75,28.5)): put('fx',shout(.30,64,i+9,1.0+.08*i),t-.012,.30,0,hall=.3,arena=.35)
put('fx',shout(.30,64,20,1.0),24.0-.012,.26,0,hall=.3,arena=.3);put('fx',shout(.26,64,21,1.12),24.75-.012,.28,0,hall=.3,arena=.3)
print('notes %.1fs'%(time.time()-t0_))

import pickle
pickle.dump(dict(SEG=SEG,KICKS=KICKS),open('audio/seg.pkl','wb'));print('seg.pkl %.1fs'%(time.time()-t0_))
