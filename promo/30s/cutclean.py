# 切り抜きの手直し:うっすら残った人(審判など)を消し、輪郭の色のにじみを取り、余白を切る
import numpy as np,cv2,json,sys
from PIL import Image
from concurrent.futures import ProcessPoolExecutor
# 消す四角(元の写真の座標 x0,y0,x1,y1)
ERASE={140:[(0,0,330,420),(760,0,1201,420),(0,560,330,1400)],305:[],355:[],298:[(1060,780,1600,1066)],72:[(1390,0,1600,900)],130:[(1325,0,1600,760)],35:[],148:[],178:[(0,0,330,1000),(330,0,640,250),(640,0,760,170)],292:[(0,0,300,900),(1000,850,1600,1066)],311:[(430,0,690,330)],217:[(1000,500,1600,900)],56:[(1060,800,1600,1200)]}
USE=[140,305,355,298,29,34,35,46,56,72,76,83,92,100,109,116,119,130,142,148,165,168,171,187,217,24,389,6,3,8]
def go(i):
    try:im=np.asarray(Image.open(f'cut/out/{i}.png').convert('RGBA')).astype(np.float32)/255
    except FileNotFoundError:return i,None
    org=np.asarray(Image.open(f'cut/in/{i}.jpg').convert('RGB')).astype(np.float32)/255
    a=im[...,3].copy()
    for x0,y0,x1,y1 in ERASE.get(i,[]):a[y0:y1,x0:x1]=0
    if i!=76:
        a=np.clip((a-.38)/.5,0,1)
        n,lab,st,_=cv2.connectedComponentsWithStats((a>.5).astype(np.uint8),connectivity=8)
        big=st[1:,4].max();keep=np.isin(lab,[k for k in range(1,n) if st[k,4]>max(900,big*.012)]).astype(np.uint8)
        keep=cv2.dilate(keep,np.ones((7,7),np.uint8));a=a*keep
    core=(a>.97).astype(np.float32)
    if i!=76:core=cv2.erode(core,np.ones((3,3),np.uint8))
    rgb=org.copy();num=rgb*core[...,None];den=core.copy()
    fill=np.zeros_like(rgb);w=np.zeros_like(a)
    for s in (2,5,12,40):
        k=cv2.GaussianBlur(den,(0,0),s);c=cv2.GaussianBlur(num,(0,0),s)/np.maximum(k,1e-4)[...,None]
        m=(k>.02)&(w<.5);fill[m]=c[m];w[m]=1
    out=rgb*core[...,None]+fill*(1-core[...,None])
    ys,xs=np.where(a>.02);p=6;y0,y1,x0,x1=max(ys.min()-p,0),min(ys.max()+p,a.shape[0]),max(xs.min()-p,0),min(xs.max()+p,a.shape[1])
    o=(np.dstack([out,a])[y0:y1,x0:x1]*255).round().astype(np.uint8);Image.fromarray(o).save(f'web/img/cut/{i}.png',compress_level=3)
    return i,[int(x0),int(y0),int(x1),int(y1),a.shape[1],a.shape[0]]
if __name__=='__main__':
    import os;os.makedirs('web/img/cut',exist_ok=True)
    with ProcessPoolExecutor(4) as ex:r={i:b for i,b in ex.map(go,USE) if b}
    json.dump(r,open('web/img/cut/box.json','w'));print(len(r),r)
