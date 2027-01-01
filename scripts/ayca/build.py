"""Build Ayça. Run with Python 3, fonttools[woff] and the repository assets."""
import math
import unicodedata
from pathlib import Path
from zipfile import ZipFile
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.basePen import BasePen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from letters import LETTERS
from motifs import motif

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT/'app/static/fonts'
OUT = ROOT/'build/ayca'
OUT.mkdir(exist_ok=True, parents=True)
source = TTFont(Path(__file__).with_name('orhun-source.ttf'))
fallback = source.getBestCmap()
glyphset = source.getGlyphSet()
letters = {}
for row in LETTERS.strip().splitlines():
    char, w, path = row.split(' ',2)
    if path.startswith('='):
        path = letters[path[1]][1] + path[2:]
    letters[char] = (int(w),path)
letters['i'] = letters['ı']

class Paths(BasePen):
    def __init__(self):
        super().__init__(None)
        self.lines = []
    def _moveTo(self,p):
        self.lines.append([complex(*p)])
    def _lineTo(self,p):
        self.lines[-1].append(complex(*p))
    def _curveToOne(self,a,b,c):
        line = self.lines[-1]
        start = line[-1]
        for step in range(1,17):
            t = step/16
            u = 1-t
            line.append(start*u**3+3*complex(*a)*t*u*u+3*complex(*b)*t*t*u+complex(*c)*t**3)

def unit(v):
    return v/abs(v) if v else 0j

def draw(char,style,weight):
    tamga = style in ('Tamga','TamgaPro','TamgaMono','Orhun')
    hat = style == 'Hat'
    serif = style == 'Serif'
    italic = style == 'Italic'
    base,*marks = unicodedata.normalize('NFD',char)
    width,path = letters[base]
    if (italic or hat) and base == 'a':
        path = letters['q'][1].replace('V-202','V112 Q413 25 496 66')
        width = 496
    if italic and base in 'ıi':
        path = 'M-52 450 Q0 520 0 416 V104 Q0 16 90 76'
    if (italic or hat) and base == 'f':
        path = 'M-62 -160 Q91 -188 91 15 V563 Q91 751 280 689 M0 477 H245'
    # Echo the broad first-generation capitals and the domed clock zero.
    if base == '0':
        path = ('M216 665 Q0 609 0 350 Q0 40 216 40 Q432 40 432 350 '
                'Q432 609 216 665 Z')
    if base == 'A':
        width = 590
        path = 'M0 18 L276 642 Q295 681 314 642 L590 18 M91 200 H499'
    if base == 'V':
        width = 590
        path = 'M0 682 L279 60 L295 46 L311 60 L590 682'
    if tamga:
        path = {
            'U':'M0 700 V202 L257 44 L513 202 V700',
            'u':'M0 525 V152 L168 45 L390 158 M390 525 V0',
            'A':'M0 18 L268 640 L295 658 L322 640 L590 18 M90 195 L295 228 L500 195',
            'K':'M0 700 V0 M493 673 L0 240 M212 426 L500 24',
            'Y':'M0 676 L265 294 L530 676 M265 294 V32',
            'V':'M0 682 L295 45 L590 682',
            'v':'M0 507 L202 37 L404 507',
            'T':'M0 627 L264 665 L527 627 M264 665 V0',
            'H':'M0 700 V0 M0 344 L254 395 L509 344 M509 700 V0',
            'l':'M0 740 V117 L92 42',
        }.get(base,path)
    if style == 'TamgaPro':
        # Faceted shoulders, without added spurs.
        path = {
            'O':'M279 660 L473 574 Q558 525 558 411 V289 Q558 175 473 126 L279 40 L85 126 Q0 175 0 289 V411 Q0 525 85 574 Z',
            'o':'M205 485 L348 418 Q410 384 410 300 V225 Q410 141 348 107 L205 40 L62 107 Q0 141 0 225 V300 Q0 384 62 418 Z',
            'D':'M0 650 H228 L464 513 Q528 475 528 350 Q528 225 464 187 L228 50 H0 Z',
            'E':'M430 650 H0 V50 H430 M0 339 L360 382',
            'R':'M0 0 V650 H277 L465 533 V386 L277 265 H0 M252 265 L481 17',
            'P':'M0 0 V650 H277 L465 533 V386 L277 265 H0',
            'B':'M0 350 H276 L440 459 V549 L276 650 H0 V50 H287 L477 155 V245 L276 350',
        }.get(base,path)
    lines = Paths()
    parse_path(path,lines)
    radius = {100:13,300:30,400:43,700:69,900:82}[weight]
    if serif or hat: radius = 51
    slope = .19 if italic else .11 if hat else 0
    polys = []
    def polygon(points, reverse=False):
        area = sum((a.conjugate()*b).imag for a,b in zip(points,points[1:]+points[:1]))
        polys.append(points[::-1] if (area>0) != reverse else points)
    def dot(x,y,r):
        r *= min(1, .36 + radius/80)
        if base in 'ijI' and not hat:
            # Eight-point rosette. Keep the umlaut dots simple and distinct.
            polygon([complex(x,y) + r*(.73 if i%2 else 1.39) *
                     complex(math.cos(i*math.pi/8), math.sin(i*math.pi/8))
                     for i in range(16)])
            return
        count = 4 if hat or style=='TamgaPro' else 12
        polygon([complex(x+r*math.cos(i*math.tau/count), y+r*math.sin(i*math.tau/count)) for i in range(count)])
    def stroke(points,detail=True):
        points = [p for i,p in enumerate(points) if not i or abs(points[i-1]-p)>.001]
        closed = abs(points[0]-points[-1])<.01
        if closed:points.pop()
        left,right = [],[]
        for i,p in enumerate(points):
            a = unit(p-points[i-1]) if i or closed else unit(points[1]-p)
            b = unit(points[(i+1)%len(points)]-p) if i+1<len(points) or closed else a
            d = unit(a+b)
            n = d*1j
            r = radius/max(.62,(d.conjugate()*a).real)
            if hat:
                r *= .24+1.12*abs(.88*d.imag+.47*d.real)
            elif serif:r *= .52+.48*abs(d.imag)
            else:r *= .89+.11*abs(d.imag)
            if detail and not closed and i in (0,len(points)-1):
                if serif and abs(d.imag)>.68:
                    end = 1 if i else -1
                    q = p-d*end*4
                    polygon([q-92,q+92,q+92-d*end*21,q+50-d*end*44,q-50-d*end*44,q-92-d*end*21])
            left.append(p+n*r)
            right.append(p-n*r)
        if closed:
            # Preserve the counter independently of the direction of the skeleton.
            outer,inner = sorted([left,right],key=lambda arr:max(p.real for p in arr),reverse=True)
            polygon(outer)
            polygon(inner,True)
        else:polygon(left+right[::-1])
    for line in lines.lines:stroke(line)
    if base in 'Cc':
        polys.clear()  # The original crescent replaces the stroked bowl.
    mid = width/2
    if base in 'ij' and not marks:
        dot(width,700,60)
    top = 866 if base.isupper() else 703
    for mark in marks:
        if mark=='\u0307':dot(mid,top,63)
        if mark=='\u0308':
            for x in (mid-99,mid+99):dot(x,top,56)
        if mark=='\u0327':
            if tamga and base in 'Ss':
                polygon([mid-113-32j,mid-31-63j,mid-43+14j,mid+43+14j,
                         mid+31-63j,mid+113-32j,mid+82-130j,mid-193j,mid-82-130j])
                continue
            # Open crescent on Ç and Ş
            mid += 18
            polygon([mid-22+9j,mid+44+8j,mid+19-48j,mid+79-66j,mid+99-117j,mid+77-171j,mid+7-200j,mid-90-175j,mid-78-131j,mid-7-144j,mid+30-122j,mid+19-93j,mid-51-85j])
            scale = min(1, .55 + radius/100)
            polys[-1] = [mid+(p-mid)*scale for p in polys[-1]]
        if mark=='\u0306':
            p=Paths()
            parse_path('M-178 66 Q0 -107 178 66 Q143 -121 0 -121 Q-143 -121 -178 66 Z',p)
            polygon([mid+top*1j+complex(v.real,v.imag*min(.69,.25+radius/100)) for v in p.lines[0]])
        if mark=='\u0302':
            polygon([mid-154+(top-42)*1j,mid+(top+74)*1j,mid+154+(top-42)*1j,mid+70+(top-42)*1j,mid+(top+1)*1j,mid-70+(top-42)*1j])
    mono = style=='TamgaMono'
    pad = 54 if base in 'VWXYvwxy' else 64 if base in 'TZA' else 82
    if base in 'ijılI':pad=116
    advance = width+2*pad+2*radius
    if base.isdigit():advance=650
    if mono:advance=700
    sx = min(1,(advance-70)/(width+2*radius)) if mono else 1
    pen=TTGlyphPen(None)
    def xy(p):
        return round(advance/2+(p.real-mid)*sx+slope*(p.imag-260)),round(p.imag)
    if base in 'Cc':
        # First-generation Ayça curves. Interpolate the inner arc towards
        # the outer one for lighter weights, keeping both tips stationary.
        if base == 'C':
            outer = [710+524j,595+712j,412+712j,39+712j,39+350j,
                     39-12j,412-12j,612-12j,710+188j]
            inner = [710+524j,610+589j,482+589j,220+589j,220+350j,
                     220+129j,473+115j,603+105j,710+188j]
        else:
            outer = [573+394j,490+546j,320+546j,32+546j,32+269j,
                     32-8j,320-8j,489-8j,573+150j]
            inner = [573+394j,483+445j,378+445j,186+445j,186+269j,
                     186+111j,368+95j,479+83j,573+150j]
        arc = [a+(b-a)*radius/69 for a,b in zip(outer,inner)]
        def point(v):
            x = (v.real-outer[4].real)/(outer[0].real-outer[4].real)-.5
            return xy(mid+x*(width+2*radius)+v.imag*1j)
        pen.moveTo(point(arc[0]))
        for curve in (arc,outer[::-1]):
            for i in range(1,9,2):
                pen.qCurveTo(point(curve[i]),point(curve[i+1]))
        pen.closePath()
    for poly in polys:
        pen.moveTo(xy(poly[0]))
        for p in poly[1:]:pen.lineTo(xy(p))
        pen.closePath()
    return pen.glyph(),advance

alphabet = set(letters)|set('ÇçĞğİÖöŞşÜüÂâÎîÛû')
def make(style,weight,variable=False):
    family = 'Ayça'+{'Normal':'','Italic':'','TamgaPro':' Tamga Pro','TamgaMono':' Tamga Mono','Variable':' Variable'}.get(style,' '+style)
    face = 'Italic' if style=='Italic' else {100:'Thin',300:'Light',400:'Regular',700:'Bold',900:'Black'}[weight]
    file = family.replace('ç','c').replace(' ','')+'-'+face
    mono = style=='TamgaMono'
    glyphs,metrics,cmap = {},{},{}
    def put(name,glyph,advance):
        glyph.recalcBounds(None)
        glyphs[name]=glyph
        metrics[name]=(advance,getattr(glyph,'xMin',0))
    def copy(name,char=''):
        rec=DecomposingRecordingPen(glyphset)
        glyphset[name].draw(rec)
        pen=TTGlyphPen(None)
        w=glyphset[name].width
        sx = min(1,680/w) if mono and w else 1
        sy = 1
        dx,dy = max(0,(700-w)/2) if mono else 0,0
        if char and char in '.,:;·…':
            scale = {100:.46,300:.59,400:.72,700:1,900:1.08}[weight]
            dx += w*sx*(1-scale)/2
            sx *= scale
            if char != ':':
                sy = scale
                dy = (1-scale)*(270 if char == '·' else 58)
        rec.replay(TransformPen(pen,(sx,0,0,sy,dx,dy)))
        glyph=pen.glyph()
        if char == ':':
            # Shrink the two clock dots around their own centres.
            start=0
            for end in glyph.endPtsOfContours:
                ys=[glyph.coordinates[j][1] for j in range(start,end+1)]
                centre=(min(ys)+max(ys))/2
                for j in range(start,end+1):
                    x,y=glyph.coordinates[j]
                    glyph.coordinates[j]=x,round(centre+(y-centre)*scale)
                start=end+1
        return glyph,700 if mono and w else w
    put('.notdef',*copy('.notdef'))
    for cp in sorted(set(fallback)|set(map(ord,alphabet))):
        c=chr(cp)
        name='u%04X'%cp
        cmap[cp]=name
        if c in alphabet:
            put(name,*draw(c,style,weight))
        else:
            put(name,*copy(fallback[cp],c))
    if style=='Simge':
        for i in range(8):
            name='motif'+str(i)
            cmap[0xe006+i]=name
            put(name,*motif(i))
    features=''
    if not mono:
        for word in ('TR','TÜRK','AY','CV'):
            parts=[cmap[ord(c)] for c in word]
            p=TTGlyphPen(None)
            x=0
            for n in parts:
                glyphs[n].draw(TransformPen(p,(1,0,0,1,x,0)),None)
                x+=metrics[n][0]-47
            put('lig'+word.replace('Ü','U'),p.glyph(),x+47)
            features+='sub '+' '.join(parts)+' by lig'+word.replace('Ü','U')+';\n'
    fb=FontBuilder(1000,isTTF=True)
    fb.setupGlyphOrder(list(glyphs))
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=968,descent=-251)
    fb.setupNameTable(dict(familyName=family,styleName=face,fullName=family+' '+face,
        psName=file,version='Version 2.000',uniqueFontIdentifier='2.000;CVKT;'+file,
        designer='Çağrı Vakti',licenseDescription='SIL Open Font License 1.1',
        copyright=source['name'].getDebugName(0)+'; Ayça 2.0 © Çağrı Vakti'))
    if face in ('Thin','Light'):
        names=fb.font['name']
        for platform,enc,lang in ((3,1,1033),(1,0,0)):
            names.setName(family+' '+face,1,platform,enc,lang)
            names.setName('Regular',2,platform,enc,lang)
            names.setName(family,16,platform,enc,lang)
            names.setName(face,17,platform,enc,lang)
    flags=1 if face=='Italic' else 32 if weight==700 else 64 if weight==400 else 0
    fb.setupOS2(sTypoAscender=968,sTypoDescender=-251,usWinAscent=1080,usWinDescent=320,
                usWeightClass=weight,fsSelection=flags,sxHeight=525,sCapHeight=700)
    fb.font['head'].macStyle=2 if flags==1 else 1 if flags==32 else 0
    fb.font['head'].fontRevision=2
    fb.setupPost(italicAngle=-11 if face=='Italic' else 0,isFixedPitch=int(mono))
    if features:
        kern=''.join('pos %s %s -50;\n'%(cmap[ord(a)],cmap[ord(b)]) for a,b in ('AV','VA','TA','AT','To','Ta','Ya','Yo','Va','AY','Wa','LT','Te','Ve','Vo','Vy','Ty','Tu','Tr','Ye','Yu','Ka','Ko','Ay','Ça','ça','YA','LY','LV','Tü','Yü','Vü'))
        addOpenTypeFeaturesFromString(fb.font,'feature dlig { '+features+' } dlig; feature kern {'+kern+'} kern;')
    if variable:
        fb.setupFvar([('wght',100,400,900,'Weight')],[dict(location={'wght':w},stylename=n) for w,n in [(100,'Thin'),(300,'Light'),(400,'Regular'),(700,'Bold'),(900,'Black')]])
        variations={}
        for w,axis in ((100,(-1,-1,0)),(900,(0,1,1))):
            master,_=make(style,w)
            for n,g in glyphs.items():
                other=master['glyf'][n]
                if not g.numberOfContours:continue
                assert list(g.endPtsOfContours)==list(other.endPtsOfContours),n
                delta=[(u-x,v-y) for (x,y),(u,v) in zip(g.coordinates,other.coordinates)]
                delta.extend([(0,0),(master['hmtx'][n][0]-metrics[n][0],0),(0,0),(0,0)])
                if any(x or y for x,y in delta):variations.setdefault(n,[]).append(TupleVariation({'wght':axis},delta))
        fb.setupGvar(variations)
    return fb.font,file

if __name__=='__main__':
    for style,w in [('Normal',400),('Normal',700),('Normal',100),('Normal',300),('Italic',400),('Tamga',700),('TamgaPro',700),('TamgaMono',700),('Hat',400),('Serif',400),('Simge',400),('Orhun',700),('Variable',400)]:
        f,file=make(style,w,style=='Variable')
        for ext in ('ttf','woff2'):
            f.flavor=None if ext=='ttf' else ext
            f.save(OUT/(file+'.'+ext))
