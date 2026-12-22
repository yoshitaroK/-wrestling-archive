# data.json に、切り抜きの位置(box)と、成績の輪に流す文字(サイトの選手ページに載っている大人の選手の成績だけ)を足す → web/data.json
import csv,json,random
R='/home/user/-wrestling-archive/'
pl={p['id']:p['n'].replace(' ','').replace('　','') for p in json.load(open(R+'assets/players.json'))}
rows=[r for r in csv.DictReader(open(R+'player_results.csv',encoding='utf-8-sig')) if r['選手ID'] in pl]
print(len(rows));random.seed(4)
SH=[('天皇杯','天皇杯'),('明治杯','明治杯'),('全日本学生選手権','インカレ'),('世界選手権','世界選手権'),('アジア選手権','アジア選手権'),('全日本大学','大学選手権'),('全日本社会人','社会人選手権')]
def short(n):
    if 'U23' in n:return 'U23世界選手権'
    for k,v in SH:
        if k in n:return v
o=[]
for r in rows:
    s=short(r['大会名']);pos=r['成績'].replace('1位','優勝')
    if not s or 'オリンピック' in r['大会名'] or pos not in('優勝','2位','3位'):continue
    o.append(f"{r['開催年']} {s} {r['スタイル'].replace('フリースタイル','フリー').replace('グレコローマン','グレコ')}{r['階級']} {pos} {pl[r['選手ID']]}")
random.shuffle(o);d=json.load(open('data.json'));d['lines']=o[:260];d['box']=json.load(open('web/img/cut/box.json'));json.dump(d,open('web/data.json','w'),ensure_ascii=False);print(len(o),o[:4])
