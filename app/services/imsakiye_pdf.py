"""Tek sayfalık, seçilebilir metinli A4 imsakiye."""
from datetime import timedelta
from io import BytesIO
from pathlib import Path

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from .imsakiye import TIMES, DAYS, date_label

STATIC = Path(__file__).resolve().parents[1] / 'static'
for face in ('Body', 'Bold', 'Title'):
    pdfmetrics.registerFont(TTFont(face, str(STATIC / 'fonts/print' / (face + '.ttf'))))

INK, GREEN, GOLD = '#0B2635', '#075B53', '#FFDA91'
WHITE, MUTED = '#FFFFFF', '#415A63'


def skyline(c):
    """Hilal, yıldızlar ve kubbeler."""
    def fill(color):
        c.setFillColor(HexColor(color))

    fill(GOLD)
    c.circle(457, 780, 17, 0, 1)
    fill(INK)
    c.circle(464, 786, 16, 0, 1)
    fill(GOLD)
    for x, y, r in [(392,771,2),(428,799,2),(485,787,3),(520,801,2),(555,768,2),
                    (415,750,1),(448,744,2),(542,782,1),(510,772,1),(369,788,1)]:
        c.ellipse(x-r, y-.45, x+r, y+.45, 0, 1)
        c.ellipse(x-.45, y-r*1.5, x+.45, y+r*1.5, 0, 1)
    for x, top in [(424,757),(473,770),(533,791),(552,752)]:
        fill('#29716F')
        c.rect(x-2, 690, 4, top-690, 0, 1)
        c.ellipse(x-4,top-7,x+4,top-5,0,1)
        fill(GOLD)
        p = c.beginPath()
        p.moveTo(x-2,top)
        p.lineTo(x,top+11)
        p.lineTo(x+2,top)
        c.drawPath(p,0,1)
        c.rect(x-3,top-5,6,1,0,1)
    for x,r in [(432,16),(502,33),(468,20),(541,14)]:
        fill('#154D53')
        c.wedge(x-r,710-r,x+r,710+r,0,180,stroke=0,fill=1)
        c.rect(x-r,690,r*2,20,0,1)
        fill(GOLD)
        c.rect(x-.45,710+r,1,6,0,1)
        c.circle(x,716+r,1.2,0,1)
        c.rect(x-r,710,2*r,.7,0,1)
        for dx in range(5-r,r-2,7):
            c.roundRect(x+dx,699,2.3,6,1.1,0,1)


def make_pdf(place, start, end, rows, source, link, hijri_year):
    buf = BytesIO()
    c = Canvas(buf, pagesize=A4, pageCompression=1)
    c.setTitle(f'{place} • {start.year} Ramazan İmsakiyesi')
    c.setAuthor('Çağrı Vakti')

    def box(x,y,w,h,color,r=0):
        c.setFillColor(HexColor(color))
        c.roundRect(x,y,w,h,r,stroke=0,fill=1)

    def text(x,y,value,size=10,color=INK,face='Body',center=False,limit=None):
        if limit:
            size = min(size, size*limit/pdfmetrics.stringWidth(value,face,size))
        c.setFont(face,size)
        c.setFillColor(HexColor(color))
        (c.drawCentredString if center else c.drawString)(x,y,value)

    box(22,686,551,134,INK,13)
    skyline(c)
    c.drawImage(str(STATIC / 'icons/android/android-launchericon-192-192.png'),
                39,784,24,24,mask='auto')
    text(69,792,'Çağrı Vakti',11,WHITE,'Bold')
    text(42,763,f'RAMAZAN İMSAKİYESİ   /   {start.year}   •   HİCRİ {hijri_year}',10,GOLD,'Bold')
    text(40,724,place,37,WHITE,'Title',limit=358)
    first = date_label(start) if start.year == end.year else f"{date_label(start)} {start.year}"
    text(42,701,f'{first} – {date_label(end)} {end.year}    /    {len(rows)} gün',11,WHITE)
    xs = (40,62,129,218,280,342,404,466,534)
    box(22,647,551,27,GREEN,6)
    for k, label in enumerate(('Gün','Tarih','Hafta günü','İmsak','Güneş','Öğle','İkindi','İftar','Yatsı')):
        text(xs[k],657,label,9,GOLD if k in (3,7) else WHITE,'Bold',k not in (1,2))
    height = 524 / len(rows)
    for i,row in enumerate(rows):
        day = start + timedelta(days=i)
        y = 646 - (i+1)*height
        box(22,y,551,height,('#FFFFFF','#F1F5F5')[i%2])
        box(187,y,62,height,('#E1F4EF','#D5EDE7')[i%2])
        box(435,y,62,height,('#FFF1D5','#FFEAC0')[i%2])
        baseline = y + height/2 - 3.3
        text(40,baseline,str(i+1),9,GREEN,'Bold',True)
        text(62,baseline,date_label(day),9.1)
        text(129,baseline,DAYS[day.weekday()],8.9,MUTED)
        for j,key in enumerate(TIMES):
            color = {'imsak':GREEN,'aksam':'#8D420D'}.get(key,INK)
            text(xs[j+3],baseline,row[key],10.5,color,'Bold' if j in (0,4) else 'Body',True)

    box(22,120,551,1,GREEN)
    eid = end + timedelta(days=1)
    text(25,99,'Ramazan Bayramı',12,GREEN,'Bold')
    text(157,99,f'{date_label(eid)} {eid.year} {DAYS[eid.weekday()]}',11)
    text(25,80,'İmsak, orucun başlangıcıdır. İftar saati akşam ezanı vaktidir.',9,MUTED)
    text(25,65,source,8.6,MUTED,limit=453)
    text(25,35,'cagrivakti.com.tr',12,GREEN,'Bold')
    text(162,35,'Güncel vakitler için QR kodunu okutun.',9,MUTED)
    # Süslemeler kodun dört modüllük boş kenarının dışında kalır.
    box(485,21,93,93,INK,9)
    box(487,23,89,89,GOLD,7)
    box(488,24,87,87,'#FFFAF0',6)
    for x in (489,574):
        for y in (25,110):
            c.saveState()
            c.translate(x,y)
            c.rotate(45)
            box(-2,-2,4,4,GOLD)
            c.restoreState()
    qr = QrCodeWidget(link,barWidth=83,barHeight=83,barLevel='M',barFillColor=HexColor(INK))
    drawing = Drawing(83,83)
    drawing.add(qr)
    renderPDF.draw(drawing,c,490,26)
    c.linkURL(link,(490,26,573,109),relative=0)
    c.showPage()
    c.save()
    return buf.getvalue()
