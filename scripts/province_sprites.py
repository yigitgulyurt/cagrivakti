"""Render the city grid and Android widget atlas from provinces.svg with Playwright."""
from base64 import b64decode, b64encode
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
assets = ROOT / 'android-widget/assets'
ui = ROOT / 'app/static/ui'
source = (ui / 'provinces.svg').read_text()
places = ET.fromstring(source)[-1]
names = {}
locations = {}
for row in (assets / 'cities.txt').read_text().splitlines():
    key, country, label, *_ = row.split('|')
    if country == 'TR':
        locations[key] = label.split(' › ')[0]
        if ' › ' not in label:
            names[key] = label
assert len(places) == 81 and set(names) == {g.attrib['id'] for g in places}
alphabet = 'abcçdefgğhıijklmnoöprsştuüvyz'
keys = sorted(names, key=lambda k: [alphabet.index(c) for c in names[k].replace('İ','i').replace('I','ı').lower()])
defs = source.split('<defs>')[1].split('</defs>')[0]
art = source.split('translate(239 422)">')[1].rsplit('</g>', 1)[0]
header = source.split('viewBox')[0]
paint = 'fill="#102631" stroke="#ffda92" stroke-width="2.1" stroke-linejoin="round"'


def grid(labelled):
    height = 300 if labelled else 270
    out = [f'{header}viewBox="0 0 2430 {height*9}"><defs>{defs}<g {paint}>{art}</g>',
           '<clipPath id="tile"><rect x="10" y="5" width="250" height="260"/></clipPath><radialGradient id="sky" cx="50%" cy="85%" r="78%"><stop stop-color="#95644d"/><stop offset=".58" stop-color="#244858"/><stop offset="1" stop-color="#102533"/></radialGradient></defs>']
    if labelled:
        out.append('<rect width="100%" height="100%" fill="#081923"/>')
    for i, key in enumerate(keys):
        out.append(f'<g transform="translate({270*(i%9)} {height*(i//9)})">')
        if labelled:
            out.append('<rect x="4" y="4" width="262" height="292" rx="21" fill="url(#sky)"/>'
                       '<path fill="#ffe6aa" d="M209 27l2 6 6 2-6 2-2 6-2-6-6-2 6-2ZM48 63l1 4 4 1-4 1-1 4-1-4-4-1 4-1Z"/>'
                       f'<text x="135" y="280" fill="#fff2d7" font-family="sans-serif" font-size="21" font-weight="bold" text-anchor="middle">{escape(names[key])}</text>')
        out.append(f'<g clip-path="url(#tile)"><use {paint} xlink:href="#{key}" transform="translate(135 {227 if labelled else 230}) scale({.87 if labelled else .86})"/></g></g>')
    return ''.join(out) + '</svg>'


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    for labelled in (False, True):
        svg = grid(labelled)
        (ui / ('sehirler-81.svg' if labelled else 'sehirler-81-sprite.svg')).write_text(svg)
        image = page.evaluate("""async ([data, labelled]) => {
            const img = new Image();
            img.src = 'data:image/svg+xml;base64,' + data;
            await img.decode();
            const canvas = document.createElement('canvas');
            canvas.width = labelled ? 2430 : 1080;
            canvas.height = labelled ? 2700 : 1080;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
            return canvas.toDataURL(labelled ? 'image/png' : 'image/webp', .95).split(',')[1];
        }""", [b64encode(svg.encode()).decode(), labelled])
        target = ui / 'sehirler-81.png' if labelled else assets / 'provinces.webp'
        target.write_bytes(b64decode(image))
    browser.close()
indexes = {names[key]: i for i, key in enumerate(keys)}
(assets / 'provinces.txt').write_text(''.join(f'{key}={indexes[name]}\n' for key, name in locations.items()))
