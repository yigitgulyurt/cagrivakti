"""Native Rainmeter settings. Only predefined city values become bang arguments."""
import re
import json
import unicodedata


def settings(cities, refresh):
    rows = sorted(cities, key=lambda row: (row[1] != 'TR', row[0]))
    parts = ["""[Rainmeter]
Update=400
AccurateText=1
@Include=#@#Variables.inc

[Panel]
Meter=Shape
Shape=Rectangle 0,0,388,510,18 | Fill Color 14,26,48,255 | StrokeWidth 0
AntiAlias=1

[Style]
FontFace=Segoe UI
FontSize=10
FontColor=240,246,255
AntiAlias=1
ClipString=1
H=20
Padding=8,6,8,6
SolidColor=30,47,71
"""]

    def button(name, text, x, y, width, action='', group='', gold=False):
        parts.append(f"""
[{name}]
Meter=String
MeterStyle=Style
X={x}
Y={y}
W={width-16}
Text={text}
""")
        if group:
            parts.append(f'Group={group}\nHidden=1\n')
        if gold:
            parts.append('FontColor=255,211,138\n')
        if action:
            parts.append(f'LeftMouseUpAction={action}\n')

    def save(**values):
        return ''.join(f'[!WriteKeyValue Variables {key} "{value}" "#@#Variables.inc"]'
                       for key, value in values.items()) + refresh + '[!Refresh]'

    button('Title', 'Şehir ve boyut   •   Seçince kaydedilir', 14, 12, 316, gold=True)
    button('Close', ' ×', 336, 12, 38, '[!DeactivateConfig]')
    button('Current', '#Sehir#  ·  #Ulke#     /     #Width# × #Height# px', 14, 50, 360)
    parts.append("""
[Input]
Measure=Plugin
Plugin=InputText
X=14
Y=90
W=260
H=32
SolidColor=30,47,71
FontColor=255,211,138
FontFace=Segoe UI
FontSize=11
FocusDismiss=1
DefaultValue=

[Search]
Measure=Script
ScriptFile=#@#Search.lua
""")
    button('Find','Şehir ara...',14,90,260,'[!CommandMeasure Input "Query"]',gold=True)
    button('Clear','Temizle',280,90,94,'[!SetVariable Query ""][!UpdateMeasure Search]',gold=True)
    keys = []
    for index, (city, country, display, _) in enumerate(rows, 1):
        if not re.fullmatch(r'[A-Za-z0-9._-]+', city) or not re.fullmatch('[A-Z]{2}', country):
            raise ValueError(city)
        def fold(value):
            return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD',value.lower().replace('ı','i')))
        keys.append(fold(city)+' '+fold(display))
        button(f'City{index}',f'{display} · {country}',14,134,178,save(Sehir=city,Ulke=country),'Cities')
    button('Prev','‹ Önceki',14,355,98,'[!CommandMeasure Search "Page(-1)"]',gold=True)
    button('Count','',118,355,152)
    button('Next','Sonraki ›',276,355,98,'[!CommandMeasure Search "Page(1)"]',gold=True)
    for j, (label, w, h) in enumerate([('Küçük',340,190),('Orta',420,228),('Büyük',520,280)]):
        button(f'Size{j}',label,14+j*122,405,116,save(Width=w,Height=h),gold=True)
    for j, (label, key, delta, low, high) in enumerate([
        ('En −','Width',-10,320,1100),('En +','Width',10,320,1100),
        ('Boy −','Height',-10,170,650),('Boy +','Height',10,170,650)]):
        expr = f'(Min({high},Max({low},#{key}#{delta:+d})))'
        button(f'Adjust{j}',label,14+j*91,445,87,save(**{key:expr}))
    return ''.join(parts), 'local names = {' + ','.join(map(json.dumps, keys)) + '}\n'
