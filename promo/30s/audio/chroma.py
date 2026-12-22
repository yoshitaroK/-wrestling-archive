# 和音がねらいどおりか:区間ごとに、強く鳴っている音の名前を出す
import numpy as np
from scipy.io import wavfile
sr,x=wavfile.read('audio/mix.wav');m=x.astype(float).mean(1);NM='C C# D D# E F F# G G# A A# B'.split()
S=[(6.0,6.7,'Em'),(7.5,8.2,'C'),(8.25,8.95,'D'),(9.1,10.1,'G'),(10.5,11.6,'D'),(12.0,13.45,'Em'),(13.5,14.65,'C'),(16.5,17.9,'Em'),(18.0,18.3,'Am'),(18.375,18.7,'Bm'),(18.75,19.05,'C'),(19.125,19.45,'D'),(19.5,20.2,'G'),(20.25,20.95,'D'),(21.0,21.7,'Cmaj7'),(21.8,22.45,'Am9'),(22.5,23.2,'Am'),(23.25,23.95,'Em/G'),(24.0,24.7,'C'),(24.75,25.1,'D'),(25.5,26.9,'E'),(27.0,27.7,'C'),(27.75,28.45,'D'),(28.5,29.4,'E')]
for a,b,n in S:
    s=m[int(a*sr):int(b*sr)];N=1<<17;F=np.abs(np.fft.rfft(s*np.hanning(len(s)),N))**2;f=np.fft.rfftfreq(N,1/sr);k=(f>120)&(f<2200);c=np.zeros(12);p=69+12*np.log2(f[k]/440);w=np.exp(-((p-np.round(p))/.22)**2)*F[k]/f[k]**.5
    np.add.at(c,(np.round(p).astype(int))%12,w);c/=c.max();o=np.argsort(-c)[:5];print(f'{a:>6}-{b:<6}{n:>6}:',' '.join(f'{NM[i]}({c[i]:.2f})' for i in o))
