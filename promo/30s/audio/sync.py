# 映像の切りかわりの時刻に、音の立ち上がりが来ているかを数字で確かめる
import numpy as np,sys
from scipy.io import wavfile
from scipy.signal import stft
sr,x=wavfile.read('audio/mix.wav');m=x.astype(float).mean(1)/32768;hop=240
f,t,S=stft(m,sr,nperseg=1024,noverlap=1024-hop);A=np.log1p(60*np.abs(S));sel=f>200;fl=np.maximum(0,np.diff(A[sel],axis=1)).sum(0);tt=t[1:];th=np.percentile(fl,[50,80,90,95])
C=[1.5,1.875,2.25,2.625,3,3.1875,3.375,3.5625,3.75,3.9375,4.125,4.5,5.475,5.625,5.749,5.8725,6,7.125,7.5,7.875,8.25,8.625,9,10.125,11.625,12,13.5,16.3125,16.5,18,18.094,18.375,18.469,18.75,18.844,19.125,19.219,19.5,21,21.75,24,24.75,25.125,25.5,27,27.75,28.5]
bad=[]
for c in C:
    w=(tt>c-.035)&(tt<c+.045);i=np.argmax(np.where(w,fl,0));pct=(fl<fl[i]).mean()*100;d=(tt[i]-c)*1000
    if pct<85 or abs(d)>30: bad.append((c,round(d),round(pct)))
print('合図',len(C),'個 / 弱い・ずれている所:',bad or 'なし')
