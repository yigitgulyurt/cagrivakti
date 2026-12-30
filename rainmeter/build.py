"""Build from the bundled WebView DLLs or two explicitly supplied plugin files."""
from settings import settings
from release import VERSION, CODE, FILENAME
import io
import math
import wave
import struct
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

def chime():
    output = io.BytesIO()
    rate = 22050
    with wave.open(output, 'wb') as audio:
        audio.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        samples = []
        for i in range(rate * 2):
            sample = 0
            for start, frequency in ((0, 523.25), (0.24, 784)):
                t = i / rate - start
                if t > 0:
                    sample += min(1, t * 100) * math.exp(-4*t) * math.sin(math.tau*frequency*t)
            samples.append(int(sample * 12000))
        audio.writeframes(struct.pack(f'<{len(samples)}h', *samples))
    return output.getvalue()


root = Path(__file__).resolve().parents[1]
directory = root / 'app/static/data'
package = directory / FILENAME
cards = [
    ('Vakitler', 'vakitler', '/#VakitYolu#', 'Vakitleri aç'),
    ('GununIcerigi', 'icerik', '/', 'Siteyi aç'),
    ('DiniGunler', 'dini', '/dini-gunler', 'Takvimi aç'),
    ('MilliGunler', 'milli', '/milli-gunler', 'Takvimi aç'),
    ('Kible', 'kible', '/kible-pusulasi', 'Pusulayı aç'),
]
plugins = ['Plugins/32bit/WebView.dll', 'Plugins/64bit/WebView.dll']
if len(sys.argv) == 3:
    files = [Path(p).read_bytes() for p in sys.argv[1:]]
else:
    # A new release can reuse the previous package's bundled WebView DLLs.
    versions = directory.glob('CagriVakti-Rainmeter-*.rmskin')
    source = package if package.exists() else max(
        versions, key=lambda p: tuple(map(int, p.stem.split('-')[-1].split('.'))))
    with ZipFile(source) as previous:
        files = [previous.read(p) for p in plugins]
for data, machine in zip(files, [0x14c, 0x8664]):
    offset = struct.unpack_from('<I', data, 60)[0]
    assert struct.unpack_from('<4sH', data, offset) == (b'PE\0\0', machine)

out = package.with_suffix('.tmp')
with ZipFile(out, 'w', ZIP_DEFLATED) as archive:
    def write(path, text, encoding='utf-16'):
        archive.writestr(path, text.replace('\n', '\r\n').encode(encoding))

    write('RMSKIN.ini', rf"""[rmskin]
Name=Cagri Vakti - Rainmeter
Author=yigitgulyurt.net.tr
Version={VERSION}
VariableFiles=cagrivakti\@Resources\Variables.inc
LoadType=Skin
Load=cagrivakti\Menu\Menu.ini
MinimumRainmeter=4.5.28.3936
MinimumWindows=10.0
""", 'ascii')
    base = 'Skins/cagrivakti/'
    archive.writestr(base+'@Resources/Chime.wav', chime())
    write(base+'Bildirimler/Bildirimler.ini', (root/'rainmeter/alerts.ini').read_text(encoding='utf8'))
    write(base+'@Resources/Alerts.lua', (root/'rainmeter/alerts.lua').read_text(encoding='utf8'), 'utf8')
    write(base+'@Resources/AlertMenu.lua', (root/'rainmeter/alert_menu.lua').read_text(encoding='utf8'), 'utf8')
    for font in (root / 'android-widget/res/font').glob('ayca*.ttf'):
        archive.writestr(base+'@Resources/Fonts/'+font.name, font.read_bytes())
    for license_name in ('Montserrat-OFL.txt', 'OldTurkic-OFL.txt'):
        archive.writestr(base+'@Resources/Fonts/'+license_name,
                         (root / 'android-widget/assets' / license_name).read_bytes())
    logo = root / 'app/static/icons/android/android-launchericon-96-96.png'
    archive.writestr(base+'@Resources/CagriVakti.png', logo.read_bytes())
    write(base+'@Resources/Variables.inc', """[Variables]
Sehir=Ankara
Konum=Ankara
VakitYolu=sehir/Ankara
Ulke=TR
Width=420
Height=228
AlertMode=0
LastEvent=0
""")
    # Keep the command static. Never interpolate city names or web responses into it.
    command = ' '.join((root/'rainmeter/update.ps1').read_text(encoding='utf8').splitlines())
    menu = r"""[Rainmeter]
Update=1000
AccurateText=1
OnRefreshAction=[!CommandMeasure AlertMenu "OpenMenu()"]
@Include=#@#Variables.inc

[Variables]
Mode0=Bildirimler · Kapalı
Mode1=Bildirimler · Sessiz
Mode2=Bildirimler · Sesli

[AlertMenu]
Measure=Script
ScriptFile=#@#AlertMenu.lua
UpdateDivider=-1

[Panel]
Meter=Shape
Shape=Rectangle 0,0,300,488,18 | Fill Color 14,26,48,252 | StrokeWidth 0
Shape2=Rectangle 14,269,272,1 | Fill Color 68,85,106 | StrokeWidth 0
AntiAlias=1

[Type]
FontFace=Ayça
FontColor=238,244,255
FontSize=11
AntiAlias=1

[Release]
Measure=WebParser
URL=https://cagrivakti.com.tr/api/rainmeter-release
RegExp="^([0-9]+)"
UpdateRate=21600
LogSubstringErrors=0

[VersionCode]
Measure=WebParser
URL=[Release]
StringIndex=1
IfCondition=VersionCode > {code}
IfTrueAction=[!HideMeter Hint][!ShowMeter Upgrade][!Redraw]
IfFalseAction=[!HideMeter Upgrade][!ShowMeter Hint][!Redraw]

[InstallUpdate]
Measure=Plugin
Plugin=RunCommand
Program=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe
Parameter=-NoProfile -NonInteractive -Command "$installed={code}; {command}"
State=Hide
UpdateDivider=-1
FinishAction=[!SetOption Action7 Text "Güncellemeleri kontrol et"][!UpdateMeter Action7][!Redraw]

[Upgrade]
Meter=String
MeterStyle=Type
X=18
Y=46
FontSize=10
FontColor=255,211,138
Hidden=1
Text=Yeni sürüm hazır · Güncelle
LeftMouseUpAction={update}

[BrandIcon]
Meter=Image
ImageName=#@#CagriVakti.png
X=16
Y=9
W=34
H=34
PreserveAspectRatio=1

[Title]
Meter=String
FontFace=Ayça Tamga
StringStyle=Bold
MeterStyle=Type
X=58
Y=12
Text=Çağrı Vakti
FontSize=16
StringStyle=Bold
FontColor=255,211,138

[Close]
Meter=String
MeterStyle=Type
X=265
Y=12
FontSize=16
Text=×
ToolTipText=Menüyü kapat
LeftMouseUpAction=[!DeactivateConfig]

[Hint]
Meter=String
MeterStyle=Type
X=18
Y=46
FontSize=9
FontColor=181,203,229
Text=Kartları açmak veya kapatmak için tıkla
"""
    titles = ['Namaz vakitleri', 'Günün içeriği', 'Dinî günler', 'Millî günler', 'Kıble pusulası']
    actions = [(title, rf'[!ToggleConfig "cagrivakti\{card[0]}" "{card[0]}.ini"]')
               for title, card in zip(titles, cards)]
    refresh = ''.join(rf'[!Refresh "cagrivakti\{card[0]}"]' for card in cards)
    refresh += r'[!Refresh "cagrivakti\Bildirimler"]'
    cities = (root/'android-widget/assets/cities.txt').read_text(encoding='utf8').splitlines()
    panel, keys = settings([line.split('|') for line in cities], refresh)
    write(base+'Ayarlar/Ayarlar.ini', panel)
    script = (root/'rainmeter/search.lua').read_text(encoding='utf8')
    write(base+'@Resources/Search.lua', keys + script, 'utf8')
    update = ('[!SetOption Action7 Text "Güncelleme kontrol ediliyor…"]'
              '[!UpdateMeter Action7][!Redraw][!CommandMeasure InstallUpdate "Run"]')
    actions.extend([
        ('İl, ilçe ve boyut ayarları', r'[!ToggleConfig "cagrivakti\Ayarlar" "Ayarlar.ini"]'),
        ('Kartları yenile', refresh),
        ('Güncellemeleri kontrol et', update),
        ('Kurulum rehberi  ↗', '["https://cagrivakti.com.tr/rainmeter-rehber"]'),
        ('Bildirimler · Kapalı', r'[!CommandMeasure AlertMenu "Cycle()"]'),
    ])
    for index, (title, action) in enumerate(actions):
        meter = f'Action{index}'
        menu += f"""
[{meter}]
Meter=String
MeterStyle=Type
X=14
Y={72+38*index+(18 if index>=5 else 0)}
W=248
H=21
Padding=12,6,12,6
SolidColor=30,47,71
FontColor={'238,244,255' if index<5 else '255,211,138'}
Text={title}
MouseOverAction=[!SetOption {meter} SolidColor "49,78,102"][!UpdateMeter {meter}][!Redraw]
MouseLeaveAction=[!SetOption {meter} SolidColor "30,47,71"][!UpdateMeter {meter}][!Redraw]
LeftMouseUpAction={action}
"""
    write(base+'Menu/Menu.ini', menu.replace('{code}', str(CODE)).replace('{update}', update).replace('{command}', command))
    for folder, kind, path, label in cards:
        query = '?sehir=#Sehir#&ulke=#Ulke#' if kind == 'vakitler' else ''
        write(base+folder+'/'+folder+'.ini', f"""[Rainmeter]
Update=1000
AccurateText=1
@Include=#@#Variables.inc
ContextTitle=Ayarları aç
ContextAction=[!ActivateConfig "cagrivakti\\Ayarlar" "Ayarlar.ini"]

[Web]
Measure=Plugin
Plugin=WebView
URL=https://cagrivakti.com.tr/masaustu/{kind}{query}
X=0
Y=26
W=#Width#
H=#Height#
UpdateDivider=-1

[Canvas]
Meter=Image
W=#Width#
H=(#Height#+26)
SolidColor=12,22,46,255

[Drag]
Meter=String
X=12
Y=4
FontFace=Ayça Tamga
StringStyle=Bold
FontColor=183,202,224
FontSize=9
AntiAlias=1
Text=•••   Çağrı Vakti
ToolTipText=Taşımak için sürükleyin

[Menu]
Meter=String
StringAlign=Center
X=(#Width#/2)
Y=4
FontFace=Ayça
FontColor=255,211,138
FontSize=9
AntiAlias=1
Text=☰  Menü
LeftMouseUpAction=[!ToggleConfig "cagrivakti\\Menu" "Menu.ini"]

[Open]
Meter=String
StringAlign=Right
X=(#Width#-12)
Y=4
FontFace=Ayça
FontColor=255,211,138
FontSize=9
AntiAlias=1
Text={label}  ↗
LeftMouseUpAction=["https://cagrivakti.com.tr{path}"]
""")
    for name, data in zip(plugins, files):
        archive.writestr(name, data)
with out.open('ab') as stream:
    stream.write(struct.pack('<QB7s', stream.tell(), 0, b'RMSKIN\0'))
with ZipFile(out) as check:
    assert check.testzip() is None
out.replace(package)
# Keep old static links usable without storing the same archive twice.
alias = directory / 'cagrivakti-widget.rmskin'
if alias.is_symlink() or not alias.exists():
    tmp_link = alias.with_suffix('.link')
    tmp_link.symlink_to(package.name)
    tmp_link.replace(alias)
