"""Build the companion kit after build.py, validate and publish to the project."""
from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile,ZIP_DEFLATED
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from build import FONTS,OUT,ROOT,alphabet

css = ''
html = '<!doctype html><html lang="tr"><meta charset="utf-8"><title>Ayça 2.0</title><link rel="stylesheet" href="ayca.css"><style>body{max-width:960px;margin:auto;padding:5%;background:#102531;color:#ffe0a3;font:18px Ayça}p{font-size:36px;color:white;overflow-wrap:anywhere}</style><h1>Ayça 2.0</h1>'
files=[]
for path in sorted(OUT.glob('*.ttf')):
    f=TTFont(path)
    web=path.with_suffix('.woff2')
    assert f.getBestCmap()==TTFont(web).getBestCmap()
    assert all(ord(c) in f.getBestCmap() for c in alphabet)
    family=f['name'].getDebugName(16) or f['name'].getDebugName(1)
    weight=f['OS/2'].usWeightClass
    style='italic' if 'Italic' in path.name else 'normal'
    if 'fvar' in f:
        spans=[instantiateVariableFont(f,{'wght':w})['hmtx']['u0041'][0] for w in (100,400,900)]
        assert spans[0]<spans[1]<spans[2]
        weight='100 900'
    desc=f"font-family:'{family}';font-style:{style};font-weight:{weight}"
    css+=f"@font-face{{{desc};font-display:swap;src:url('{web.name}') format('woff2')}}\n"
    sample='Çağrı Vakti · Güneş ve gökyüzü · 06:32'
    if 'Simge' in family: sample=' '.join(chr(0xe000+i) for i in range(14))
    if 'Orhun' in family: sample='𐰚𐰇𐰛 𐱅𐰇𐰼𐰰'
    html+=f"""<h3>{f['name'].getDebugName(4)}</h3><p dir="auto" style="{desc.replace('100 900','540')}">{sample}</p>"""
    files.extend([path,web])
assert len(files)==26
(OUT/'ayca.css').write_text(css)
(OUT/'Ornekler.html').write_text(html+'</html>')
(OUT/'Kullanim.txt').write_text("""Ayça 2.0 · Çağrı Vakti
TTF dosyalarını masaüstüne kurun. Web için ayca.css ve WOFF2 dosyalarını birlikte kullanın.
Ornekler.html dosyasını tarayıcıda açın. Ayça Variable için font-weight 100–900 aralığındadır.
TR, TÜRK, AY, CV özel birleşimleri için font-feature-settings: "dlig" 1. Mono'da birleşim yoktur.
Ayça Simge U+E000–E00D sırasıyla
 ay yıldız ·  yıldız ·  ayraç ·  köşe ·   damga ·  lale ·  güneş ·  yön ·  kilim ·  çiçek ·  ok ·  kubbe ·  baklava
Orhun için Eski Türkçe karakterler sağdan sola yazılır. Otomatik çeviri yapmaz.
Türkçe ve temel Latin harfleri ile rakamlar Çağrı Vakti için yeniden çizildi.
Diğer karakterlerde Ayça'nın önceki sürümü, Montserrat ve Noto Sans Old Turkic kaynakları kullanıldı.
SIL Open Font License 1.1 kapsamındadır. Kaynak lisansları ektedir.
""")
with ZipFile(OUT/'Ayca-Ailesi.zip','w',ZIP_DEFLATED) as z:
    for p in files+[OUT/'ayca.css',OUT/'Ornekler.html',OUT/'Kullanim.txt',FONTS/'Montserrat-OFL.txt',FONTS/'OldTurkic-OFL.txt']:
        z.write(p,p.name)
for p in files:
    if p.suffix=='.woff2':copyfile(p,FONTS/p.name)
    else:
        dest=ROOT/'android-widget/res/font'/(p.name.lower().replace('-','_'))
        if dest.exists():copyfile(p,dest)
copyfile(OUT/'Ayca-Ailesi.zip',FONTS/'Ayca-Ailesi.zip')
