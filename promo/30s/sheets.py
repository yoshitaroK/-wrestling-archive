import json,re
from PIL import Image,ImageDraw,ImageFont
from concurrent.futures import ProcessPoolExecutor
R='/home/user/-wrestling-archive/'
p=json.load(open(R+'photos.json'))['photos']
M=json.load(open(R+'assets/photos/manifest.json'))['files']
ADULT=['tenno-cup/2025','meiji-cup/2026','meiji-cup/2025','x-world-championships','x-asian-championships','intercollegiate/2026','intercollegiate/2025','university-championship/2026','university-championship/2025','university-greco/2026','university-greco/2025','east-league/2026','east-league/2025','east-spring/2026','east-spring/2025','east-autumn/2025','shakaijin/2026','shakaijin/2025','shakaijin-open/2026','shakaijin-open/2025','u23-selection/2025']
sel=[x for a in ADULT for x in p if x['page']==a and not x.get('hidden')]
json.dump([dict(i=i,file=x['file'],stem=M[x['file']]['stem'],fs=M[x['file']]['full_size'],page=x['page'],caption=x.get('caption','')) for i,x in enumerate(sel)],open('sel.json','w'),ensure_ascii=False)
print(len(sel))
def sheet(k):
    W,H=252,189;c=Image.new('RGB',(W*8,H*8),'black');d=ImageDraw.Draw(c)
    for j,x in enumerate(sel[k*64:(k+1)*64]):
        im=Image.open(R+'assets/photos/'+M[x['file']]['stem']+'-t.jpg').convert('RGB');im.thumbnail((W-4,H-4))
        X=j%8*W;Y=j//8*H;c.paste(im,(X+(W-im.width)//2,Y+(H-im.height)//2));d.rectangle((X,Y,X+34,Y+13),fill='yellow');d.text((X+3,Y+1),str(k*64+j),fill='black')
    c.save(f'sheets/s{k}.jpg',quality=82);return k
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex:print(list(ex.map(sheet,range((len(sel)+63)//64))))
