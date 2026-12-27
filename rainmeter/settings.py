"""Native Rainmeter settings. Only predefined city values become bang arguments."""
from collections import Counter
from pathlib import Path
import re
import json
import unicodedata


def settings(cities, refresh):
    provinces = {row[2].split(' › ')[0] for row in cities if ' › ' in row[2]}
    codes = {name: code for code, country, name, _ in cities if country == 'TR'}
    catalog = Path(__file__).resolve().parents[1] / 'android-widget/assets/countries.txt'
    countries = dict(line.split('|') for line in catalog.read_text(encoding='utf8').splitlines())
    order = {code: i for i, code in enumerate(countries)}
    counts = Counter(row[1] for row in cities)
    rows = sorted(cities, key=lambda row: (-1 if row[1]=='TR' else order[row[1]], ' › ' in row[2], row[0]))
    seen = set()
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

    button('Title', 'İl, ilçe ve boyut   •   Otomatik kayıt', 14, 12, 316, gold=True)
    button('Close', ' ×', 336, 12, 38, '[!DeactivateConfig]')
    button('Current', '#Konum#  ·  #Ulke#     /     #Width# × #Height# px', 14, 50, 360)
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
    button('Find','Şehir veya ülke ara...',14,90,260,'[!CommandMeasure Input "Query"]',gold=True)
    button('Clear','Temizle',280,90,94,'[!CommandMeasure Search "Clear()"]',gold=True)
    def fold(value):
        return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD',value.lower().replace('ı','i')))

    entries = []
    def option(label, query, group, action):
        entries.append([fold(query), group])
        button(f'City{len(entries)}', label, 14, 134, 178, action, 'Cities')
        parts.append(f'ToolTipText={label}\n')

    for city, country, display, _ in rows:
        if not re.fullmatch(r'[A-Za-z0-9._-]+', city) or not re.fullmatch('[A-Z]{2}', country):
            raise ValueError(city)
        province, _, district = display.partition(' › ')
        path = f'ilce/{codes[province]}/{city}' if district else f'sehir/{city}'
        action = save(Sehir=city, Ulke=country, Konum=display, VakitYolu=path)
        if country != 'TR':
            label = countries[country]
            if counts[country] > 1 and country not in seen:
                option(f'{label}  ·  {counts[country]} şehir  ›', label, 'country',
                       f'[!CommandMeasure Search "Country(\'{country}\')"]')
                seen.add(country)
            kind = country if counts[country] > 1 else 'city'
            option(f'{display} · {country}', f'{display} {city} {label} {country}', kind, action)
        elif display in provinces:
            option(display+'  ›  İlçeler', display, 'province',
                   f'[!SetVariable Query "{city}"][!UpdateMeasure Search]')
            option(display+' › Merkez', display+' Merkez', 'center', action)
        elif district:
            option(district+' · '+province, display, 'district', action)
        else:
            option(f'{display} · {country}', display, 'city', action)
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
    lua = ','.join('{'+json.dumps(key)+','+json.dumps(group)+'}' for key, group in entries)
    return ''.join(parts), 'local names = {' + lua + '}\n'
