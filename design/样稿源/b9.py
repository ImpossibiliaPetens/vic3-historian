import re,json,os,io,base64
from PIL import Image,ImageDraw
exec(open('b.py',encoding='utf-8').read().split("t=open(")[0])
t=open('v3.html',encoding='utf-8').read(); open('x9.js','w',encoding='utf-8').write(t[t.index('<script>{')+8:t.index('</script></body>')].replace('@@ICO@@','new Proxy({},{get:()=>1})'))
def enc(i):
    o=io.BytesIO();i.save(o,'WEBP',quality=88);return 'data:image/webp;base64,'+base64.b64encode(o.getvalue()).decode()
def flag():
    C='D:/steam/steamapps/common/Victoria 3/game/gfx/coat_of_arms/colored_emblems/';o=Image.new('RGBA',(256,256),(146,32,28,255));ImageDraw.Draw(o).ellipse((44,44,212,212),fill=(222,170,52,255))
    e=Image.open(C+'ce_dragon_china_circle.dds').convert('RGBA').resize((174,174));r,g,b,a=e.split();x=Image.new('RGB',e.size,(28,58,120));x=Image.composite(Image.new('RGB',e.size,(235,232,222)),x,g);x=Image.composite(Image.new('RGB',e.size,(90,150,200)),x,r);o.paste(x,(41,44),a)
    m=Image.new('L',(256,256),0);ImageDraw.Draw(m).ellipse((4,4,251,251),fill=255);o.putalpha(m);ImageDraw.Draw(o).ellipse((4,4,251,251),outline=(110,88,54,255),width=12);return enc(o.resize((64,64),Image.LANCZOS))
I='icons/';P=I+'production_method_icons/';GG=I+'generic_icons/';BI='buttons/button_icons/'
def ex(*a):
    for x in a:
        if os.path.exists(G+x):return x
    raise SystemExit('缺 '+str(a))
BB=I+'building_icons/';LW=I+'law_icons/';GD=I+'goods_icons/'
PP=I+'pops_icons/'
U={'back':(BI+'back.dds',48),'close':(BI+'close.dds',48),**{k:(PP+k+'.dds',80) for k in 'peasants laborers shopkeepers farmers aristocrats capitalists bureaucrats'.split()},'zy':(GD+'tobacco.dds',96),'zj':(GD+'liquor.dds',96),'tt':(GD+'sugar.dds',96)}
D={k:uri(*v) for k,v in U.items()}
for k in 'tian guan yan xf cao li qi dt sd yy mc yh yc'.split(): D[k]=enc(Image.open('../ic/out_'+k+'.png').resize((96,96),Image.LANCZOS))
D['gov']=enc(Image.open('gov.png').convert('RGB').crop((75,5,215,145)).resize((80,80),Image.LANCZOS))
t=t.replace('@@ICO@@',json.dumps(D));t=re.sub(r'@@(\w+)@@',lambda m:uri(f'backgrounds/{m[1]}.dds'),t)
open('D:/claude/vic3-historian/design/税页样稿.html','w',encoding='utf-8',newline='\n').write(t);print(len(t)//1024,'KB')
