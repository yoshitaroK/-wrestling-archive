import numpy as np,cv2
from PIL import Image
P=[(1130,190),(1085,168),(1040,162),(990,163),(945,152),(925,175),(905,192),(880,206),(858,232),(842,262),(828,300),(819,330),(818,352),(820,370),(808,392),(793,418),(785,436),(788,448),(801,460),(801,474),(794,490),(797,503),(796,518),(803,538),(810,560),(820,581),(838,595),(868,600),(904,594),(918,610),(931,634),(939,660),(943,688),(915,693),(886,703),(857,722),(839,750),(829,780),(825,808),(817,838),(802,882),(789,920),(779,960),(774,1000),(776,1040),(784,1075),(800,1103),(812,1120),(760,1140),(690,1142),(620,1165),(540,1175),(486,1201),(1330,1201),(1300,1000),(1268,850),(1228,725),(1200,672),(1155,632),(1122,590),(1118,565),(1150,530),(1172,490),(1190,450),(1197,410),(1186,340),(1166,262)]
p=np.array(P,float);n=len(p);out=[]
for i in range(n):
    a,b,c,d=p[(i-1)%n],p[i],p[(i+1)%n],p[(i+2)%n]
    for t in np.linspace(0,1,8,endpoint=False):out.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
m=np.zeros((1201*2,1600*2),np.uint8);cv2.fillPoly(m,[np.round(np.array(out)*2).astype(np.int32)],255);m=cv2.GaussianBlur(cv2.resize(m,(1600,1201),interpolation=cv2.INTER_AREA),(0,0),1.6)
raw=np.asarray(Image.open('m76_raw.png')).astype(np.float32)/255   # 光った毛先
raw=np.clip((raw-.25)/.5,0,1);raw[:, :770]=0;raw[980:1100,:800]=0
a=np.maximum(m/255.,raw);rgb=np.asarray(Image.open('web/img/p76.jpg').convert('RGB'))
Image.fromarray(np.dstack([rgb,(a*255).astype(np.uint8)])).save('web/img/cut76.png')
bg=Image.new('RGBA',(1600,1201),(200,60,60,255));bg.alpha_composite(Image.open('web/img/cut76.png'));bg.convert('RGB').crop((650,100,1350,800)).save('m76.jpg')
