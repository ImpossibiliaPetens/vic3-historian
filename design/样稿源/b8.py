import re,json,os,io,base64
from PIL import Image,ImageDraw
exec(open('b.py',encoding='utf-8').read().split("t=open(")[0])
t=open('v2.html',encoding='utf-8').read(); open('x8.js','w',encoding='utf-8').write(t[t.index('<script>{')+8:t.index('</script></body>')].replace('@@ICO@@','new Proxy({},{get:()=>1})'))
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
U={'back':(BI+'back.dds',48),'close':(BI+'close.dds',48),'tl':(LW+'land_based_taxation.dds',72),'tp':(LW+'per_capita_based_taxation.dds',72),'tc':(LW+'consumption_based_taxation.dds',72),'tg':(LW+'graduated_taxation.dds',72),'ht':(LW+'proportional_taxation.dds',72),'po':(BB+'building_port.dds',72),'tr':(BB+'building_trade_center.dds',72),'mh':(BB+'building_manor_houses.dds',72),'uc':(BB+'urban_center.dds',72),**{a:(GD+c+'.dds',72) for a,c in dict(gr='grain',gl='glass',pa='paper',to='tobacco',lq='liquor',su='sugar').items()}}
D={k:uri(*v) for k,v in U.items()}
t=t.replace('@@ICO@@',json.dumps(D));t=re.sub(r'@@(\w+)@@',lambda m:uri(f'backgrounds/{m[1]}.dds'),t)
open('D:/claude/vic3-historian/design/税页样稿.html','w',encoding='utf-8',newline='\n').write(t);print(len(t)//1024,'KB')
