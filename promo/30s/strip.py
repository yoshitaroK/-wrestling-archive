# 動画から等間隔のコマをならべた一覧を作る: python strip.py 動画 出力.jpg 開始 終わり 1秒のコマ数 列 幅
import sys,subprocess,numpy as np
from PIL import Image,ImageDraw
f,o,a,b,r,c,w=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4]),float(sys.argv[5]),int(sys.argv[6]),int(sys.argv[7]);h=w*9//16
raw=subprocess.run(['ffmpeg','-loglevel','error','-ss',str(a),'-t',str(b-a),'-i',f,'-an','-vf',f'fps=30,scale={w}:{h}:flags=area','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE).stdout
v=np.frombuffer(raw,np.uint8).reshape(-1,h,w,3);st=30/r;ids=[int(i*st) for i in range(int(len(v)/st+.99)) if int(i*st)<len(v)];R=-(-len(ids)//c);im=Image.new('RGB',(c*w,R*h));d=ImageDraw.Draw(im)
for k,i in enumerate(ids): x,y=k%c*w,k//c*h;im.paste(Image.fromarray(v[i]),(x,y));d.rectangle((x,y,x+44,y+12),fill=(255,220,0));d.text((x+2,y),f'{a+i/30:.2f}',fill=(0,0,0))
im.save(o,quality=88)
