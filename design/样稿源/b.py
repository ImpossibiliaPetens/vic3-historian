import re,io,base64,json
from PIL import Image
G='D:/steam/steamapps/common/Victoria 3/game/gfx/interface/'
def uri(p,sz=None):
    i=Image.open(G+p).convert('RGBA')
    if sz: i.thumbnail((sz,sz),Image.LANCZOS)
    o=io.BytesIO(); i.save(o,'WEBP',quality=80); return 'data:image/webp;base64,'+base64.b64encode(o.getvalue()).decode()
t=open('t2.html',encoding='utf-8').read()
ic=sorted(set(re.findall(r"\['[^']+','([a-z_]+)',\d+\]",t))|{'services'})
t=t.replace('@@ICONS@@',json.dumps({k:uri(f'icons/goods_icons/{k}.dds',72) for k in ic}))
t=re.sub(r'@@(\w+)@@',lambda m:uri(f'backgrounds/{m[1]}.dds'),t)
open('D:/claude/vic3-historian/design/交易所样稿.html','w',encoding='utf-8',newline='\n').write(t); print(len(t)//1024,'KB',len(ic))
