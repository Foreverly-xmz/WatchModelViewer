"""Draws the gold app icon. Needs Pillow and numpy; run in the venv in /tmp/iconvenv.

    python3 -m venv /tmp/iconvenv && /tmp/iconvenv/bin/pip install -q pillow numpy
    /tmp/iconvenv/bin/python tools/make_icon.py WatchModelViewer/Assets.xcassets/AppIcon.appiconset/AppIcon.png
"""
import sys; OUT=sys.argv[1] if len(sys.argv)>1 else "AppIcon.png"
import math, numpy as np
from PIL import Image, ImageDraw, ImageFilter
S=1024; c=S/2
# background: radial amber -> deep bronze
y,x=np.mgrid[0:S,0:S]; r=np.hypot(x-c,y-c)/(S/2)
t=np.clip(r,0,1)[...,None]
inner=np.array([255,214,90.]); outer=np.array([150,84,8.])
bg=(inner*(1-t**1.6)+outer*(t**1.6)).clip(0,255).astype(np.uint8)
img=Image.fromarray(bg,'RGB').convert('RGBA')
lines=Image.new('RGBA',(S,S),(0,0,0,0)); d=ImageDraw.Draw(lines)
gold=(255,236,160,255); white=(255,250,225,255)
def arc(rad,start,end,w,col):
    d.arc([c-rad,c-rad,c+rad,c+rad],start,end,fill=col,width=w)
# segmented HUD rings
for i in range(12):
    a=i*30; arc(430,a+4,a+22,10,gold)
arc(395,200,340,5,white); arc(395,20,160,5,white)
for i in range(60):
    a=math.radians(i*6); r0=360; r1=372 if i%5 else 384
    d.line([c+r0*math.cos(a),c+r0*math.sin(a),c+r1*math.cos(a),c+r1*math.sin(a)],fill=gold,width=3)
# swirl: three spiral arms of dots
for arm in range(3):
    for k in range(140):
        th=k*0.05+arm*2*math.pi/3; rr=60+k*2.1
        if rr>340: break
        px,py=c+rr*math.cos(th),c+rr*math.sin(th); s=2+k/40
        d.ellipse([px-s,py-s,px+s,py+s],fill=(255,240,180,int(120+k*0.9)))
# wireframe cube (isometric), the "model"
R=150
def P(v):
    X,Y,Z=v; ax,ay=math.radians(-30),math.radians(35)
    x1=X*math.cos(ax)-Z*math.sin(ax); z1=X*math.sin(ax)+Z*math.cos(ax)
    y1=Y*math.cos(ay)-z1*math.sin(ay)
    return (c+x1*R, c-y1*R)
V=[(x,y,z) for x in(-1,1) for y in(-1,1) for z in(-1,1)]
E=[(a,b) for a in range(8) for b in range(a+1,8) if sum(V[a][i]!=V[b][i] for i in range(3))==1]
for a,b in E: d.line([P(V[a]),P(V[b])],fill=white,width=18)
for v in V:
    px,py=P(v); d.ellipse([px-18,py-18,px+18,py+18],fill=white)
# glow: blur at quarter size; dark shadow under the lines for contrast
small=lines.resize((S//4,S//4),Image.BILINEAR).filter(ImageFilter.GaussianBlur(6)).resize((S,S),Image.BILINEAR)
a=np.array(lines)[...,3]
sh=np.zeros((S,S,4),np.uint8); sh[...,0]=80; sh[...,1]=36; sh[...,2]=0; sh[...,3]=a
shadow=Image.fromarray(sh,'RGBA').resize((S//4,S//4),Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)).resize((S,S),Image.BILINEAR)
img=Image.alpha_composite(img,shadow); img=Image.alpha_composite(img,shadow)
img=Image.alpha_composite(img,small)
img=Image.alpha_composite(img,lines)
img.convert('RGB').save(OUT)
