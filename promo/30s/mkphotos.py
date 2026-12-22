# シーンで使う写真を web/img/p<番号>.jpg に写す(番号は sel.json の i)
import json,shutil
S=json.load(open('sel.json'))
for i in [76,72,104,92,116,130,165,171,46,6,43,34,29,119,109,100,187,217,389,140,305,83,311]:
    shutil.copy('/home/user/-wrestling-archive/assets/photos/'+S[i]['stem']+'.jpg',f'web/img/p{i}.jpg')
