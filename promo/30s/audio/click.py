# 音の切れ目の「プチッ」を探す:となりの点との差が、まわりとくらべて飛びぬけて大きい所
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
from scipy.ndimage import maximum_filter1d,median_filter
sr,x=wavfile.read('audio/mix.wav');m=x.astype(float)/32768
h=sosfilt(butter(4,9000,'high',fs=sr,output='sos'),m,axis=0);e=np.abs(h).max(1);B=48;n=len(e)//B;p=e[:n*B].reshape(n,B).max(1);loc=median_filter(p,41)+2e-4;r=p/loc
i=np.argsort(-r)[:14];print('飛びぬけた所(秒:倍率):',' '.join(f'{k*B/sr:.3f}:{r[k]:.0f}' for k in sorted(i)))
print('はじめ/終わりの値 %.4f %.4f'%(np.abs(m[:5]).max(),np.abs(m[-5:]).max()),' 直流のずれ %.5f'%m.mean())
for t in (4.90,5.992,6.75,7.12,14.698,16.494,20.99,25.12,25.492): k=int(t*sr);d=np.abs(np.diff(m[k-240:k+240],axis=0)).max(1);print(f'{t:>7} 最大の段差 {d.max():.3f} / その前後の普通の段差 {np.median(np.sort(d)[-60:]):.3f}')
