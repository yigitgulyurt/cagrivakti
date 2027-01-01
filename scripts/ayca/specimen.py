"""Render a sample from the actual release archive with Pillow."""
import io
import zipfile
from PIL import Image, ImageDraw, ImageFont
from build import OUT

z = zipfile.ZipFile(OUT/'Ayca-Ailesi.zip')
assert z.testzip() is None
im = Image.new('RGB',(1200,910),'#091c27')
d = ImageDraw.Draw(im)
def line(x,y,t,file,size,color):
    f=ImageFont.truetype(io.BytesIO(z.read('Ayca'+file+'.ttf')),size)
    assert d.textlength(t,font=f)<1200-x
    d.text((x,y),t,font=f,fill=color)
line(54,36,'AYÇA   /   2.0', 'TamgaPro-Bold',38,'#ffd18a')
line(870,47,'ÇAĞRI VAKTİ','-Bold',23,'#94dfd0')
for i,(name,file) in enumerate([('01    Ayça','-Regular'),('02    Ayça Tamga','Tamga-Bold'),('03    Ayça Hat','Hat-Regular')]):
    y=120+i*228
    d.line((54,y,1146,y),fill='#294751')
    line(55,y+18,name,'-Bold',21,'#94dfd0')
    line(50,y+46,'Göğe açılan bir ışık',file,87,'#ffefda')
    line(56,y+161,'ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ   ·   0123456789',file,28,'#ffd18a')
d.line((54,807,1146,807),fill='#294751')
line(54,840,'AYÇA SİMGE','-Bold',21,'#94dfd0')
line(292,827,' '.join(chr(0xe000+i) for i in range(14)),'Simge-Regular',46,'#ffd18a')
im.save(OUT/'Ayca-2.png')
im.thumbnail((600,455))
im.save(OUT/'preview.png')
