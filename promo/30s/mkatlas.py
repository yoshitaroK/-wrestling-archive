# 6,476枚の板にはる写真(256枚)を1枚にまとめる → web/img/atlas.jpg
import json,random
from PIL import Image
S=json.load(open('sel.json'));R='/home/user/-wrestling-archive/assets/photos/';random.seed(7)
L=[]
for s in S:
    im=Image.open(R+s['stem']+'.jpg')
    if im.width>im.height*1.2: L.append(s['stem'])
random.shuffle(L);L=L[:256];out=Image.new('RGB',(4096,3072))
for i,st in enumerate(L):
    im=Image.open(R+st+'.jpg').convert('RGB');im=im.crop((0,0,im.width,int(im.height*.92)));w,h=im.size   # 下8%(透かしの行)は切る。クレジットは最後の画面に出す
    if w/h>4/3: d=int((w-h*4/3)/2);im=im.crop((d,0,w-d,h))
    else: d=int((h-w*3/4)/2);im=im.crop((0,d,w,h-d))
    out.paste(im.resize((256,192),Image.LANCZOS),(i%16*256,i//16*192))
out.save('web/img/atlas.jpg',quality=90)
