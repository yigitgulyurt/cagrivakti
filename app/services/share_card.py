"""Namaz vakti paylaşım kartının ortak çizim bileşenleri."""
from functools import lru_cache
from math import cos, sin, pi
from pathlib import Path
import re
from random import Random

from PIL import Image, ImageDraw, ImageFont
from .locations import CITY_DISPLAY_NAME_MAPPING, DISTRICT_PARENT

STATIC = Path(__file__).resolve().parents[1] / 'static'
PRAYERS = [('imsak','İmsak'),('gunes','Güneş'),('ogle','Öğle'),
           ('ikindi','İkindi'),('aksam','Akşam'),('yatsi','Yatsı')]
GOLD, WHITE = "#ffd38a", "#f5fafb"


@lru_cache(maxsize=6)
def artwork(name, width):
    with Image.open(STATIC / 'ui' / f'share-{name}.png') as src:
        return src.convert('RGBA').resize((width, round(width*src.height/src.width)), Image.Resampling.LANCZOS)


def label(draw, xy, text, size, color=WHITE, anchor='lm', limit=940, bold=True):
    path = STATIC / 'fonts/print' / ('Bold.ttf' if bold else 'Body.ttf')
    font = ImageFont.truetype(str(path), size)
    width = draw.textlength(text, font=font)
    if width > limit:
        font = font.font_variant(size=max(1,int(size*limit/width)))
    draw.text(xy, text, font=font, fill=color, anchor=anchor)


def symbol(draw, x, y, key, color, bg):
    if key in ('imsak','yatsi'):
        draw.ellipse((x-21,y-21,x+21,y+21),fill=color)
        draw.ellipse((x-9,y-26,x+25,y+8),fill=bg)
        draw.regular_polygon((x+14,y-12,5),4,fill=color)
        return
    horizon = key in ('gunes','aksam')
    cy = y+6 if horizon else y
    for i in range(8):
        a = i*pi/4
        if horizon and sin(a)>0.01:
            continue
        draw.line([(x+cos(a)*r,cy+sin(a)*r) for r in (19,25)],color,4)
    draw.ellipse((x-14,cy-14,x+14,cy+14),outline=color,width=4)
    if horizon:
        draw.rectangle((x-28,cy+1,x+28,cy+16),fill=bg)
        draw.line((x-25,cy,x+25,cy),color,4)
        draw.line((x-12,cy+10,x+12,cy+10),color,3)


INK = '#0b1a2c'


def mosque(d, x, base, scale, color):
    def point(a,b):
        return round(x+a*scale),round(base-b*scale)

    def block(a,b,w,h,fill=color):
        d.rectangle([point(a,b+h),point(a+w,b)],fill)

    def dome(a,b,r):
        d.ellipse([point(a-r,b+r),point(a+r,b-r)],color)
        block(a-r,b-r,2*r,r)
        block(a-1,b+r,2,13,GOLD)
        d.ellipse([point(a-3,b+r+16),point(a+3,b+r+10)],GOLD)

    for a in (-146,-108,108,146):
        height = 257 if abs(a)==146 else 220
        block(a-5,0,10,height)
        d.polygon([point(a-6,height),point(a,height+49),point(a+6,height)],color)
        for level in (height-14,height-59):
            block(a-9,level,18,3)
            block(a-8,level+3,16,1,GOLD)
    dome(0,99,75)
    for a in (-72,72):
        dome(a,61,42)
    block(-119,0,238,60)
    for a in range(-96,97,32):
        dome(a,42,17)
        for offset in (-6,0,6):
            block(a+offset,18,2,8,GOLD)
    for a in range(-54,55,12):
        block(a,76,3,10,GOLD)


@lru_cache(maxsize=1)
def backdrop():
    image = Image.new('RGB',(1080,1920),INK)
    d = ImageDraw.Draw(image)
    rng = Random(13)
    stops = [(0,(9,21,42)),(342,(30,53,84)),(520,(102,89,121)),
             (645,(222,134,113)),(743,(255,208,135))]
    for (a,start),(b,end) in zip(stops,stops[1:]):
        for y in range(a,b):
            rgb = tuple(round(i+(j-i)*(y-a)/(b-a)) for i,j in zip(start,end))
            d.line((0,y,1080,y),rgb)
    for _ in range(145):
        x,y = rng.randrange(1080),rng.randrange(550)
        if 90<x<990 and 95<y<455:
            continue
        r = rng.choice([1,1,2])
        d.ellipse((x-r,y-r,x+r,y+r),'#ffebc4')
    d.ellipse((417,518,663,764),'#ffe6af')
    for level, color in [(672,'#995e67'),(705,'#593f58'),(730,'#2b2944')]:
        ridge = [(x,level+int(19*sin(x/114+level))+rng.randrange(-4,5)) for x in range(0,1081,8)]
        d.polygon(ridge+[(1080,750),(0,750)],color)
        for _ in range(45):
            x = rng.randrange(1080)
            d.rectangle((x,level+rng.randrange(-30,8),x+22,750),color)
    for x in (86,994):
        mosque(d,x,751,.48,'#352e47')
    mosque(d,540,753,.94,INK)
    for x in range(0,1080,6):
        y = 709+int(36*sin(pi*x/1080))+rng.randrange(-7,8)
        d.rectangle((x,y,x+6,760),INK)
        if rng.random()<.3:
            d.rectangle((x,y+7,x+3,y+9),'#f6b775')
    for _ in range(95):
        x,y = rng.randrange(340,740),rng.randrange(756,808)
        d.line((x,y,x+rng.randrange(4,41),y),rng.choice(['#534352','#935e50','#334059']),2)
    return image


def make_story_vakit(sehir, vakitler, tarih_str=''):
    image = backdrop().copy()
    draw = ImageDraw.Draw(image)
    city = sehir[:60]
    parent = DISTRICT_PARENT.get(city)
    place = CITY_DISPLAY_NAME_MAPPING.get(city,city.replace('-',' '))
    if parent:
        place += ' · '+CITY_DISPLAY_NAME_MAPPING.get(parent,parent)
    label(draw,(540,164),'N A M A Z   V A K İ T L E R İ',30,GOLD,'mm')
    label(draw,(540,277),place,132,WHITE,'mm',902)
    label(draw,(540,395),tarih_str[:50],41,'#fff0dd','mm',930,False)
    for i,(key,name) in enumerate(PRAYERS):
        y = 900+134*i
        if i:
            draw.line((105,y-67,975,y-67),'#29384b',2)
        symbol(draw,150,y,key,GOLD,INK)
        label(draw,(221,y),name,52,WHITE,bold=False)
        time = vakitler.get(key,'')
        if not re.fullmatch(r'(?:[01]?\d|2[0-3]):[0-5]\d',time):
            time = '--:--'
        label(draw,(957,y),time,76,WHITE,'rm')
    mark = artwork('mark',62)
    image.paste(mark,(367,1671),mark)
    label(draw,(445,1702),'Çağrı Vakti',44,GOLD)
    label(draw,(540,1770),'cagrivakti.com.tr',34,'#b8c8da','mm',bold=False)
    return image
