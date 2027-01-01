"""Self-contained type specimen. Requires Playwright and Chromium."""
from base64 import b64encode
from html import escape
from playwright.sync_api import sync_playwright
from build import OUT, TTFont, FONTS

styles = [
 ('-Regular','Regular','Gün ışığı','Göl kıyısında'),
 ('-Thin','Thin','İnce bir çizgi','İlk ışık'),
 ('-Light','Light','Hafif dokunuş','Sessiz kıyılar'),
 ('-Bold','Bold','Güçlü başlık','Çağrı Vakti'),
 ('-Italic','İtalik','Akıcı metin','Rüzgârın izi'),
 ('Tamga-Bold','Tamga','Köşeli uçlar','GÖK TÜRK'),
 ('TamgaPro-Bold','Tamga Pro','Kesimli gövdeler','BOZKIR'),
 ('TamgaMono-Bold','Tamga Mono','Eşit genişlik','06:32:48'),
 ('Hat-Regular','Hat','Kalem izi','Gönül bağı'),
 ('Serif-Regular','Serif','Kitap sayfası','Bir varmış…'),
 ('Variable-Regular','Variable','100 — 900','Değişim'),
 ('Simge-Regular','Simge','14 motif','     '),
 ('Orhun-Bold','Orhun','Eski Türkçe','𐰚𐰇𐰛 𐱅𐰇𐰼𐰰')]
css = """
*{box-sizing:border-box}body{margin:0;background:#091f28;color:#ffefd0;font:18px/1.45 f0,sans-serif}
main,header,footer{max-width:1060px;margin:auto}header,footer{padding:40px}
h1,h2,h3,p{margin:0;font-weight:400}h1{font:clamp(68px,13vw,150px)/1.2 f5;color:#ffd291}
small,button,select,input,label{font:16px/1.4 f0}small{color:var(--accent);letter-spacing:.035em}
header small,footer small{color:#90ddca}nav{display:flex;gap:8px;flex-wrap:wrap;margin:24px 0}
a,button,select,input{background:#123640;color:#cdf6ea;border:1px solid #44636b;padding:9px 13px;border-radius:9px;text-decoration:none}
a:hover,button:hover{background:#276256}input{width:100%;accent-color:#ffcb83}
section{padding:46px 54px;--accent:#92decd;--line:#325059;background:#102d37;margin:18px auto;overflow-wrap:anywhere}
section:nth-child(even){background:#fff3d9;color:#142c32;--accent:#16675f;--line:#d4c8ac}
.top,.line,.row{display:flex;align-items:center;justify-content:space-between;gap:16px}
.top{border-bottom:1px solid var(--line);padding-bottom:18px}
h2{font:32px f3}.hero{font-size:clamp(43px,9vw,103px);line-height:1.45;margin:18px 0}
.face{font-family:var(--face);font-synthesis:none}
.line{padding:18px 0;border-top:1px solid var(--line)}
.line small{width:140px;flex:none}
.line p{flex:1;font-size:clamp(20px,3vw,34px);line-height:1.52}
.line .text{font-size:23px;line-height:1.6}
.tiles{display:grid;grid-template-columns:repeat(7,1fr);gap:7px}
.tiles div{text-align:center;font-size:44px;border:1px solid var(--line);border-radius:9px;padding:6px}
.tiles small{display:block;font-size:13px}
summary{cursor:pointer;padding:18px 0}
details div{display:grid;grid-template-columns:repeat(auto-fill,minmax(60px,1fr));gap:3px}
details span{text-align:center;border:1px solid var(--line);font-size:28px}
details small{display:block;font-size:10px}
.strip{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;font-size:30px}
.strip small{display:block}
#edit{font-size:21px;margin:16px 0}
#cover{padding:40px;max-width:1060px;margin:auto;background:#0c2631;color:#fff2d8}
#cover .row{border-top:1px solid #31505b;padding:12px 0}
#cover .row small{width:26%;color:#98e2d4}
#cover .face{width:74%;font-size:41px}
#cover .top{color:#ffce88;font:36px f5}
@media screen and (max-width:760px){header,section,footer,#cover{padding:20px}.line,.top{align-items:start;flex-direction:column;gap:6px}.tiles{grid-template-columns:repeat(4,1fr)}.strip{font-size:20px}#cover .face{font-size:5vw}#cover .row small{font-size:12px}h2{font-size:24px}.line .text{font-size:18px}}
#s12 .tiles{grid-template-columns:repeat(auto-fit,minmax(88px,1fr))}.strip{margin:16px 0}.line:has(.live){color:var(--accent)}
@page{size:1060px 1320px;margin:0}
@media print{header,footer,details,.line:has(.live){display:none}section,#cover{margin:0;break-after:page;height:1320px}section:last-child{break-after:auto}#s12 .tiles{grid-template-columns:repeat(9,1fr)}#cover .row{padding:14px 0}body{print-color-adjust:exact;-webkit-print-color-adjust:exact}.line{padding:24px 0}}
"""
nav,cover,pages='','',''
for i,(stem,name,caption,title) in enumerate(styles):
    path=OUT/('Ayca'+stem+'.woff2')
    f=TTFont(path)
    encoded=b64encode(path.read_bytes()).decode()
    css+=f"@font-face{{font-family:f{i};src:url(data:font/woff2;base64,{encoded}) format('woff2');font-weight:100 900;}}"
    number=f'{i+1:02}'
    nav+=f'<a href="#s{i}">{name}</a>'
    sample=title if i>=11 else 'Çağrı Vakti · Gök'
    cover+=f'<div class="row"><small>{number}　{name}</small><p class="face" style="--face:f{i}" dir="auto">{sample}</p></div>'
    def line(label,txt,cls=''):
        return f'<div class="line"><small>{label}</small><p class="face {cls}">{txt}</p></div>'
    page=f'<section id="s{i}" style="--face:f{i}"><div class="top"><h2>Ayça {name}</h2><small>{caption}　 /　 {number} · 13</small></div><p class="hero face" dir="auto">{title}</p>'
    if i<11:
        page+=line('Kendi metnin','Çağrı Vakti','live')
        page+=line('Büyük harf','ABCÇDEFGĞHIİJKLMNOÖ<br>PRSŞTUÜVYZ　QWX')
        page+=line('Küçük harf','abcçdefgğhıijklmnoö<br>prsştuüvyz　qwx')
        page+=line('Türkçe','Çç Ğğ Iı İi Öö Şş Üü Ââ Îî Ûû')
        page+=line('Sayı ve saat','0123456789　06:32　19:04')
        page+=line('İşaretler','.,:;!? “ ” ‘ ’ ( ) [ ] + − × ÷ = % ₺ € $ @','text')
        if i==10:
            page+='<div class="strip">'+''.join(f'<div><small>{w}</small><span class="face" style="font-weight:{w}">Ayça</span></div>' for w in range(100,901,100))+'</div>'
        elif i==7:
            page+=line('Vakitler','İmsak　05:48<br>Güneş　07:12<br>Akşam　18:36')
        else:
            page+=line('Harf çiftleri','AV VA AY Ta Te To Va Yo · k t i')
            page+=line('Birleşimler','<span style="font-feature-settings: &quot;dlig&quot; 1">TR　TÜRK　AY　CV</span>')
        page+=line('Metin','İğde ağacının gölgesinde çay içtik. Güneş dağların ardından yükselirken küçük köyün taş sokakları ışıkla doldu.','text')
    elif i==11:
        page+='<div class="tiles">'+''.join(f'<div class="face">{chr(0xe000+n)}<small>{label}<br>E00{n:X}</small></div>' for n,label in enumerate('Ay-yıldız Yıldız Ayraç Köşe Damga-I Damga-II Lale Güneş Yön Kilim Çiçek Ok Kubbe Baklava'.split()))+'</div>'
        page+='<p class="hero face" style="text-align:center">　　</p>'
        page+=line('Bordür','      ')+line('Gökyüzü','　　　')
    else:
        page+='<div class="tiles">'+''.join(f'<div class="face">{chr(cp)}<small>{cp:X}</small></div>' for cp in sorted(f.getBestCmap()) if cp>=0x10c00)+'</div>'
    chars=[cp for cp in sorted(f.getBestCmap()) if chr(cp).isprintable() or cp>=0xe000]
    page+=f'<details><summary>Tüm karakterler · {len(chars)}</summary><div>'+''.join(f'<span class="face">{escape(chr(cp))}<small>U+{cp:04X}</small></span>' for cp in chars)+'</div></details>'
    pages+=page+'</section>'
html=f"""<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ayça 2.0 · Harf kataloğu</title><style>{css}</style>
<header id="home"><small>ÇAĞRI VAKTİ　 /　 YAZI AİLESİ</small><h1>Ayça 2.0</h1><p>13 yazı tipini incele. Her bölümün sonunda tüm karakterleri açabilirsin.</p><nav>{nav}</nav><label>Kendi metninle karşılaştır<input id="edit" maxlength="140" value="Çağrı Vakti"></label><label>Ayça Variable kalınlığı　<output>400</output><input type="range" min="100" max="900" value="400"></label></header>
<div id="cover"><div class="top">Ayça 2.0 <small>ÇAĞRI VAKTİ　 /　 13 YAZI TİPİ</small></div>{cover}</div><main>{pages}</main><footer><a href="#home">Başa dön ↑</a></footer>
<script>
document.querySelector('#edit').oninput=e=>document.querySelectorAll('.live,#cover .row:nth-child(-n+12) p').forEach(p=>p.textContent=e.target.value||'Çağrı Vakti');
document.querySelector('[type=range]').oninput=e=>{{document.querySelector('output').value=e.target.value;document.querySelectorAll('#s10 .live,#cover .row:nth-child(12) p').forEach(p=>p.style.fontWeight=e.target.value)}};
</script></html>"""
licenses='\n'.join((FONTS/file).read_text() for file in ('Montserrat-OFL.txt','OldTurkic-OFL.txt'))
html=html.replace('</footer>','<details><summary>Lisanslar · SIL OFL 1.1</summary><pre style="white-space:pre-wrap">'+escape("\n".join(line.rstrip() for line in licenses.splitlines()))+'</pre></details></footer>')
target=OUT/'Ayca-Katalog.html'
target.write_text(html)
with sync_playwright() as pw:
    b=pw.chromium.launch(args=['--no-sandbox'])
    t=b.new_page(viewport={'width':1060,'height':1320})
    t.goto(target.as_uri())
    t.evaluate('document.fonts.ready')
    print(t.evaluate('[...document.fonts].map(f=>f.status)'))
    t.locator('#cover').screenshot(path=OUT/'Ayca-Aile.png')
    t.emulate_media(media='print')
    assert t.evaluate('[...document.querySelectorAll("section,#cover")].every(x=>x.scrollHeight<=1320)')
    t.pdf(path=OUT/'Ayca-Katalog.pdf',prefer_css_page_size=True,print_background=True)
    t.emulate_media(media='screen')
    t.set_viewport_size({'width':360,'height':780})
    t.fill('#edit','İstanbul')
    print(t.evaluate('[document.documentElement.scrollWidth,document.querySelector("#s10 .live").textContent]'))
    b.close()

# Publish a smaller online edition using the same font files as the site.
from shutil import copyfile
from hashlib import sha256
online = html.replace('<title>', '<meta name="robots" content="noindex"><title>')
for stem, _, _, _ in styles:
    face = OUT / ('Ayca' + stem + '.woff2')
    data = face.read_bytes()
    online = online.replace('data:font/woff2;base64,' + b64encode(data).decode(),
                            face.name + '?v=' + sha256(data).hexdigest()[:12])
(FONTS / target.name).write_text(online)
copyfile(OUT/'Ayca-Katalog.pdf', FONTS/'Ayca-Katalog.pdf')
