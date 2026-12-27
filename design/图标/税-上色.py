from PIL import Image,ImageFilter,ImageEnhance
import os
G='D:/steam/steamapps/common/Victoria 3/game/gfx/interface/icons/goods_icons/'
m=Image.new('RGB',(1300,680),'#2b2e29')
def fin(n):
    i=Image.open(n+'.png').convert('RGBA');a=i.getchannel('A');r=i.convert('RGB');r=Image.blend(r,r.filter(ImageFilter.MedianFilter(5)),.6);r=ImageEnhance.Contrast(r).enhance(1.08)
    sh=Image.new('RGBA',i.size);sh.putalpha(a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(5)).point(lambda v:int(v*.75)));r.putalpha(a);sh.alpha_composite(r);bb=sh.getbbox();s=sh.crop(bb);w=max(s.size);o=Image.new('RGBA',(w+12,w+12));o.paste(s,((w+12-s.width)//2,(w+12-s.height)//2));return o.resize((128,128),Image.LANCZOS)
for k,n in enumerate('tian guan yan xf cao li qi dt sd yy mc yh yc'.split()):
    if not os.path.exists(n+'.png'):continue
    i=fin(n);i.save('out_'+n+'.png');b=i.resize((180,180));m.paste(b,(k%7*184+4,k//7*240+4),b);s=i.resize((40,40),Image.LANCZOS);m.paste(s,(k%7*184+70,k//7*240+190),s)
for k,n in enumerate('tobacco liquor sugar glass grain'.split()):
    i=Image.open(G+n+'.dds').convert('RGBA').resize((180,180));m.paste(i,(k*184+4,490),i)
m.save('sheet.png')
