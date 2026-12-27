from PIL import Image,ImageFilter,ImageDraw,ImageEnhance,ImageChops
import random
S=768;i=Image.open('tie/raw.png').convert('RGB')
# 油画感：色块收拢，再把边线找回来
p=i.filter(ImageFilter.ModeFilter(5)).filter(ImageFilter.MedianFilter(5)); p=Image.blend(i.filter(ImageFilter.GaussianBlur(1)),p,.65)
ln=i.convert('L').filter(ImageFilter.GaussianBlur(1.6)).filter(ImageFilter.FIND_EDGES).point(lambda v:255-min(150,int(v*1.6)))
p=Image.composite(p,ImageChops.multiply(p,Image.merge('RGB',[ln]*3)),Image.new('L',(S,S),120))
random.seed(3);n=Image.effect_noise((S//3,S//3),38).resize((S,S),Image.BICUBIC);p=Image.blend(p,ImageChops.overlay(p,Image.merge('RGB',[n]*3)),.10)
p=ImageEnhance.Color(p).enhance(.9);p=ImageEnhance.Contrast(p).enhance(1.08);p=ImageEnhance.Brightness(p).enhance(1.14)
K=1024;q=p.resize((K,K),Image.LANCZOS)
def rr(m,r,f=255):
    a=Image.new('L',(K,K),0);ImageDraw.Draw(a).rounded_rectangle([m,m,K-1-m,K-1-m],r,fill=f);return a
inn=rr(36,60);sh=ImageChops.subtract(Image.new('L',(K,K),255),rr(52,60).filter(ImageFilter.GaussianBlur(26)));q=Image.composite(Image.new('RGB',(K,K),(12,9,7)),q,sh.point(lambda v:int(v*.85)))
fr=Image.new('RGB',(K,K));d=ImageDraw.Draw(fr)
for y in range(K):
    t=abs(y/K-.25)*1.1;d.line([(0,y),(K,y)],fill=tuple(int(a+(b-a)*min(1,t)) for a,b in zip((128,112,86),(78,64,44))))
o=Image.new('RGBA',(K,K),(0,0,0,0));o.paste((16,13,11),(0,0),rr(8,82).filter(ImageFilter.GaussianBlur(2)));o.paste(fr,(0,0),rr(16,76));o.paste((20,16,13),(0,0),rr(32,64));o.paste(q,(0,0),inn)
a=rr(8,82).filter(ImageFilter.GaussianBlur(2));o.putalpha(a)
o.resize((256,256),Image.LANCZOS).filter(ImageFilter.UnsharpMask(1,60,1)).save('hegongju.png')
G='D:/steam/steamapps/common/Victoria 3/game/gfx/interface/'
m=Image.new('RGB',(1200,900),'#333')
for k,x in enumerate(['panama_canal','','building_port']):
    im=Image.open('hegongju.png') if not x else Image.open(G+f'icons/building_icons/{x}.dds').convert('RGBA');im=im.resize((396,396),Image.LANCZOS);m.paste(im,(k*400,0),im);s=im.resize((104,104),Image.LANCZOS);m.paste(s,(k*400+20,410),s)
for k in range(1,14):
    c=Image.open(G+f'icons/generic_icons/coin_icon_{k:02}.dds').convert('RGBA').resize((80,80));m.paste(c,((k-1)*90,540),c)
for k,x in enumerate(['buttons/default_button_bg','buttons/default_button_frame','backgrounds/entry_bg_simple','progressbar/progressbar_default','progressbar/progressbar_empty','progressbar/progressbar_frame','backgrounds/header_color','backgrounds/header_borders','backgrounds/header_bg_dec','backgrounds/header_bg_shading','backgrounds/default_bg','tooltip/stacked_barchart_small_item']):
    c=Image.open(G+x+'.dds').convert('RGBA');print(x,c.size);c.thumbnail((180,110));m.paste(c,(k%6*195,650+k//6*120),c)
m.save('cmp.png')
