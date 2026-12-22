# サイトのロゴ(小さい)を、輪郭をくっきりさせて8倍にする → web/img/logo.png
import numpy as np,cv2
from PIL import Image
a=np.asarray(Image.open('/home/user/-wrestling-archive/assets/logo.png').convert('RGBA')).astype(np.float32)/255
al=a[...,3];rgb=a[...,:3];pad=6;al=np.pad(al,pad);rgb=np.pad(rgb,((pad,pad),(pad,pad),(0,0)))
n=np.clip(al/np.percentile(al[al>.3],60),0,1);S=8;H,W=al.shape
up=cv2.GaussianBlur(cv2.resize(n,(W*S,H*S),interpolation=cv2.INTER_LANCZOS4),(0,0),S*.42)
A=cv2.GaussianBlur(np.clip((up-.47)/.10+.5,0,1),(0,0),1.1)
def nb(s): return cv2.GaussianBlur(rgb*al[...,None],(0,0),s)/np.maximum(cv2.GaussianBlur(al,(0,0),s),1e-4)[...,None]
c=nb(5.0);c2=nb(16.0);w=np.clip(cv2.GaussianBlur(al,(0,0),5)*4,0,1)[...,None];c=c*w+c2*(1-w)
C=cv2.resize(c,(W*S,H*S),interpolation=cv2.INTER_CUBIC)
Image.fromarray((np.dstack([np.clip(C,0,1),A])*255).astype(np.uint8)).save('web/img/logo.png')
