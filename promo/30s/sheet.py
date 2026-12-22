import sys,glob
from PIL import Image,ImageDraw
out,cols,w=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);DR=sys.argv[5] if len(sys.argv)>5 else 'out';fs=[f'{DR}/still_{float(t):.3f}.png' for t in sys.argv[4].split(',')]
ims=[Image.open(f).convert('RGB') for f in fs];h=round(w*ims[0].height/ims[0].width);R=(len(ims)+cols-1)//cols;c=Image.new('RGB',(cols*w,R*h));d=ImageDraw.Draw(c)
for i,im in enumerate(ims):
    x,y=i%cols*w,i//cols*h;c.paste(im.resize((w,h),Image.LANCZOS),(x,y));d.rectangle((x,y,x+44,y+13),fill=(255,220,0));d.text((x+3,y+1),sys.argv[4].split(',')[i],fill=(0,0,0))
c.save(out,quality=90)
