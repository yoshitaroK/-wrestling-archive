# サイトのページから、映像に出す名前と数字を取り出す(出典はサイトに載っているものと同じ)
import re,json,html,collections,sys
R='/home/user/-wrestling-archive/'
h=open(R+'champions/tenno-cup/index.html',encoding='utf-8').read()
out=collections.defaultdict(list)
for sid,style in (('fs','フリー'),('gr','グレコ'),('ww','女子')):
    a=h.index(f'id="{sid}"');b=h.find('<section',a+10);sec=h[a:b if b>0 else None]
    for tb in re.findall(r'<table class="champs">.*?</table>',sec,re.S):
        ths=[html.unescape(re.sub('<[^>]+>','',x)) for x in re.findall(r'<th scope="col">(.*?)</th>',tb,re.S)][1:]
        for tr in re.findall(r'<tr><th scope="row">.*?</tr>',tb,re.S):
            y=int(re.search(r'(\d{4})',re.sub('<[^>]+>','',re.search(r'<th scope="row">(.*?)</th>',tr,re.S).group(1))).group(1))
            for w,td in zip(ths,re.findall(r'<td[^>]*>(.*?)</td>',tr,re.S)):
                for cw in re.findall(r'<span class="cw">(.*?)</span>',td,re.S) or ([td] if td.strip() else []):
                    s=re.search(r'<small>(.*?)</small>',cw,re.S);n=html.unescape(re.sub('<[^>]+>','',re.sub(r'<small>.*?</small>','',cw,flags=re.S))).strip()
                    if n and n not in('—','-','―','－'):out[y].append([style,w,n,html.unescape(re.sub('<[^>]+>','',s.group(1))) if s else ''])
ys=sorted(out);print(ys[0],ys[-1],len(ys),'names',sum(len(v) for v in out.values()));print(ys[0],out[ys[0]]);print(ys[1],out[ys[1]][:4])
print('missing years',[y for y in range(ys[0],ys[-1]+1) if y not in out])
P=json.load(open(R+'assets/players.json'));D=json.load(open(R+'data.json'))
uw=int(re.search(r'UWW_N=(\d+)',open(R+'assets/uww-count.js').read()).group(1))
json.dump({'champs':{str(y):out[y] for y in ys},'players':[p['n'].replace(' ','').replace('　','') for p in P],'n':{'videos':len(D['videos'])+uw,'domestic':len(D['videos']),'uww':uw,'players':len(P),'results':6668,'photos':961,'years':len(ys)}},open('data.json','w'),ensure_ascii=False)
print(json.load(open('data.json'))['n'])
c=collections.Counter(len(p['n'].replace(' ','')) for p in P);print(c)
