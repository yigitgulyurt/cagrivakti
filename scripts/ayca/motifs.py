"""Ayça Simge, U+E006 to U+E00D."""
from math import pi, cos, sin
from fontTools.pens.ttGlyphPen import TTGlyphPen

def motif(index):
    pen = TTGlyphPen(None)
    def shape(points,rotation=0):
        pts=[(round(450+x*cos(rotation)-y*sin(rotation)),round(350+y*cos(rotation)+x*sin(rotation))) for x,y in points]
        pen.moveTo(pts[0])
        for pt in pts[1:]:pen.lineTo(pt)
        pen.closePath()
    def ring(radius,reverse=False):
        shape([(radius*cos(i*pi/32),radius*sin(i*pi/32)) for i in range(64)][::1 if reverse else -1])
    if index==0: # lale
        shape([(-225,290),(-92,170),(0,340),(92,170),(225,290),(170,26),(28,-60),(28,-215),(240,-94),(116,-268),(0,-337),(-116,-268),(-240,-94),(-28,-215),(-28,-60),(-170,26)])
    if index==1: # güneş
        ring(186);ring(136,True)
        for i in range(12):shape([(223,0),(255,41),(353,0),(255,-41)],i*pi/6)
    if index==2: # yön
        ring(298);ring(274,True)
        for i in range(4):shape([(34,0),(103,57),(364,0),(103,-57)],i*pi/2)
    if index==3: # kilim
        for i in range(4):shape([(16,16),(16,342),(165,193),(92,120),(92,197),(60,229),(60,60),(220,60),(182,95),(107,95),(185,166),(337,16)],i*pi/2)
    if index==4: # çiçek
        ring(65)
        for i in range(8):shape([(95,0),(238,80),(347,0),(238,-80)],i*pi/4)
    if index==5: # ok
        shape([(-36,-336),(-36,177),(-212,24),(0,342),(212,24),(36,177),(36,-336)])
        for i in [-1,1]:shape([(i*60,-196),(i*232,-45),(i*232,-120),(i*60,-274)])
    if index==6: # kubbe
        shape([(-310,-206),(-310,-33),(-249,75),(-25,210),(0,342),(25,210),(249,75),(310,-33),(310,-206),(251,-206),(251,-50),(210,35),(0,148),(-210,35),(-251,-50),(-251,-206)])
        shape([(-345,-240),(345,-240),(310,-291),(-310,-291)])
    if index==7: # baklava
        for i in range(4):shape([(24,0),(165,125),(339,0),(165,-125)],i*pi/2)
    return pen.glyph(),900
