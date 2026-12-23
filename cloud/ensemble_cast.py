"""Jointed original action rigs and optional owner-supplied transparent sprite strips."""
from math import pi, sin, cos
import re

from PIL import Image, ImageDraw, ImageOps
from story_cast import Pen, tint
from stories import identity
from ensemble import ALIASES
import storybook

INK="#101328"
WHITE="#fff7e6"
COLORS={"cyan":"#14bfdb","amber":"#f09325","violet":"#9958ef","purple":"#9051d6",
        "green":"#36c18b","blue":"#3869d9","red":"#df4659","orange":"#e96526",
        "yellow":"#ffcf36","silver":"#b2cadb","pink":"#ee659f","teal":"#18b398"}


def design(name,desc,index):
    seed=identity(name.casefold())
    desc=desc.lower()
    kind=next((i for i,k in enumerate(("glider|wing|scout","engineer|heavy|goggle|mechanic",
                                        "mage|wizard|oracle|magic|crown","knight|guardian|helmet")) if re.search(r"\b(?:"+k+")",desc)),seed%4)
    paint=next((v for k,v in COLORS.items() if re.search(r"\b"+k+r"\b",desc)),
               list(COLORS.values())[seed%len(COLORS)])
    return dict(kind=kind,color=paint,seed=seed,desc=desc,
                skin=("#a55945","#ca724d","#914939","#e99866","#b66547","#f1ad7b")[seed%6],
                hair="#d7f9ff" if "white hair" in desc else ("#222044","#532541","#22152e","#412341")[seed%4],
                light=("#91fcff","#fff098","#ffafe4","#fcfea0")[kind])


def sprite_sheet(path):
    with Image.open(path) as src:
        if src.format!="PNG" or src.width*src.height>3_200_000 or src.height<96 or src.height>2000:
            raise ValueError("Use a PNG up to 3.2 megapixels and 96–2000 pixels tall.")
        im=src.convert("RGBA")
    if im.getchannel("A").getextrema()!=(0,255):
        raise ValueError("Use a transparent PNG with an opaque character.")
    # 4 equal cells: listening, small mouth, open mouth, reaction.
    count=4 if im.width>=im.height*1.4 else 1
    if im.width%count or not .22<=im.width/count/im.height<=1.15:
        raise ValueError("Send one portrait or four matching portrait cells.")
    w=im.width//count
    cells=[]
    for n in range(count):
        frame=im.crop((w*n,0,w*(n+1),im.height))
        if not frame.getbbox():
            raise ValueError("Every expression cell needs artwork.")
        frame.thumbnail((560,960),Image.Resampling.LANCZOS)
        cells.append(frame)
    return cells


def load_art(path):
    return storybook.load(path) or sprite_sheet(path)


def render_sprite(im,cells,x,y,k,flip,t,jaw,react,gesture):
    cell=0 if len(cells)==1 else (2 if jaw>.52 else 1 if jaw>.07 else 3 if react>.48 else 0)
    sprite=cells[cell]
    height=round(710*k)
    width=round(sprite.width*height/sprite.height)
    sprite=sprite.resize((width,height),Image.Resampling.BILINEAR)
    if flip<0:
        sprite=ImageOps.mirror(sprite)
    if len(cells)==1 and jaw>.12:
        # A small localized jaw displacement for a single front-facing illustration.
        top,base,end=int(.12*height),int(.17*height),int(.23*height)
        bend=base+int(jaw*.012*height)
        sprite=sprite.transform(sprite.size,Image.Transform.MESH,[
            ((0,a,width,b),(0,c,0,d,width,d,width,c)) for a,b,c,d in
            ((0,top,0,top),(top,bend,top,base),(bend,end,base,end),(end,height,end,height))],
            Image.Resampling.BILINEAR)
    sprite=sprite.rotate(flip*(gesture*4-react*5+sin(t)*1.5),Image.Resampling.BILINEAR)
    im.paste(sprite,(round(x*2-width/2),round(y*2-118*k)),sprite)


def rig(im,name,spec,cells,x,y,k,flip,t,active,jaw,rounded,emotion,action,beat,back=False):
    kind,c,light=spec["kind"],spec["color"],spec["light"]
    seed=spec["seed"]%311
    phase=t*(2.1+kind*.23)+seed
    emphasis=sin(pi*min(1,beat*1.6))
    gesture=(.36+.64*emphasis)*(.84+.16*sin(phase*2)) if active else 0
    react=(.2+.8*emphasis) if not active else 0
    aim=any(a in action for a in ("point","reach","cast","raise","wave","aim","lift"))
    if aim:
        gesture=max(gesture,.86*emphasis)
    if "step" in action or "run" in action or "advance" in action:
        x+=flip*22*emphasis
    if "jump" in action or "fly" in action:
        y-=46*emphasis
    x+=k*flip*(5*gesture-4*react+2*sin(phase*.8))
    y+=k*(3*sin(phase)+3*jaw-5*react)
    p=Pen(ImageDraw.Draw(im,"RGBA"),x,y,k,flip)
    p.oval(0,296,81,12,"#08081f90")
    if isinstance(cells,storybook.Puppet):
        cells.draw(im,x,y,k,flip,t,jaw,react,gesture,phase)
        return
    if cells:
        render_sprite(im,cells,x,y,k,flip,t,jaw,react,gesture)
        return
    if name in ALIASES:
        raise ValueError("Missing supplied actor artwork: "+name)
    dark=tint(c,.48)
    skin,hair=spec["skin"],spec["hair"]
    w=(48,65,44,55)[kind]
    sway=sin(t*3+seed)*12
    if kind==2 or "cape" in spec["desc"]:
        p.poly([(-39,46),(32,51),(54,191),(85+sway,264),(2,240),(-99+sway,275),(-76,141)],dark,INK,4)
        for j in (-1,1):
            p.poly([(j*41,77),(j*48,195),(j*79+sway,259),(j*49,226)],c)
            p.line([(j*42,80),(j*64,207),(j*80+sway,259)],light,2)
    if kind==0:
        for j in (-1,1):
            for n in range(3):
                h=-5+n*30+5*sin(phase+n)
                p.poly([(26*j,85),((87-8*n)*j,h),((78-5*n)*j,h+37),(39*j,118)],dark,INK,3)
                p.line([(39*j,89),((82-8*n)*j,h+10)],light,3)
    for j in (-1,1):
        a=j*(35+kind*2)+gesture*5
        foot=(a+j*7,282)
        p.arm([(j*20,154),(a,215),foot],INK,37)
        p.arm([(j*20,154),(a,215),foot],"#293054",28)
        p.poly([(a-18,209),(a-7,194),(a+17,205),(a+14,231),(a-12,223)],c,INK,3)
        p.poly([(a-14,232),(a+14,238),(foot[0]+14,283),(foot[0]-15,284)],dark,INK)
        p.line([(a-9,238),(a-6,267)],light,2)
        p.box(foot[0]+5,286,23,10,5,INK)
        p.line([(foot[0]-15,288),(foot[0]+21,288)],c,3)
    p.poly([(-w,63),(-23,41),(22,43),(w,62),(36,126),(34,168),(0,185),(-36,168),(-35,122)],INK,INK,3)
    p.poly([(-w+5,68),(0,56),(w-6,67),(30,119),(0,138),(-31,116)],dark)
    for j in (-1,1):
        z=j*2*sin(phase+gesture)
        p.poly([(j*(w-4),62+z),(j*22,50),(j*5,74),(j*4,114),(j*34,95+z)],c,INK,2)
        p.line([(j*6,81),(j*22,66),(j*(w-7),70+z)],light,2)
        for n in range(3):
            p.poly([(j*32,113+12*n),(j*4,127+11*n),(j*4,135+11*n),(j*30,126+12*n)],dark,INK,1)
    p.box(0,161,38,8,3,"#33395f",INK)
    p.box(0,161,12,9,3,light,INK)
    p.poly([(-14,89),(0,72),(13,90),(0,112)],INK)
    p.sun(0,91,11+sin(t*6),kind+4,light,.57,t*.44)
    for j in (-1,1):
        lift=gesture if j==1 else (.43*gesture if kind==2 else 0)
        if action=="guard" or "block" in action:
            lift=.8 if j<0 else .25
        ex=j*(w+8+lift*14)
        ey=117-36*lift+5*sin(phase+j)
        wrist=(j*(w+6+lift*(22 if kind==2 else 39)),163-lift*(129 if kind==2 or aim else 86)+5*sin(phase*1.7))
        p.arm([(j*(w-11),71),(ex,ey),wrist],INK,29)
        p.arm([(j*(w-11),71),(ex,ey),wrist],"#36426a",22)
        p.poly([(j*(w-30),61),(j*(w-3),46),(j*(w+14),56-gesture*4),(j*(w+21),84),
                (j*(w-4),93),(j*(w-18),82)],c,INK,3)
        p.line([(j*(w-25),63),(j*(w-2),50),(j*(w+11),59-gesture*4)],light,3)
        p.arm([(ex,ey),wrist],dark,21)
        for n in (.23,.48,.73):
            xx,yy=ex+(wrist[0]-ex)*n,ey+(wrist[1]-ey)*n
            p.line([(xx-8,yy-3),(xx+9,yy+2)],light if n==.48 else c,3)
        wx,wy=wrist
        p.box(wx,wy,12,13,6,c,INK,3)
        if lift>.36:
            for a in range(3):
                p.arm([(wx+j*6,wy-6+a*4),(wx+j*(21-a*3),wy-13+a*7)],light,4)
            if kind==2 or "cast" in action:
                for r in range(3):
                    p.oval(wx+9,wy-22,17+r*7,17+r*7,None,light,1.4)
                p.sun(wx+9,wy-22,18,6,light,.5,t*3)
    # Independent neck pivot: nod, eye contact, recoil and speaking jaw.
    nod=5*sin(beat*pi*3)*react
    head=Pen(p.d,x+flip*k*(4*gesture+3*sin(phase)+("shake" in action)*sin(t*12)*7),
             y+k*(nod+2*sin(phase*1.3)+jaw*2),k,flip)
    p=head
    p.poly([(-42,-27),(-22,-50),(16,-52),(45,-28),(40,25),(17,49),(-11,49),(-40,22)],hair,INK,4)
    if not back:
        p.poly([(-32,-19),(-13,-37),(30,-34),(42,-14),(36,24),(15,45),(-5,44),(-29,24)],skin,INK,2)
        p.poly([(-24,13),(-11,32),(11,44),(-6,44),(-30,25),(-34,-4)],tint(skin,.72))
        p.line([(38,-17),(39,10),(31,27)],"#ffce8e",2)
    if kind==0:
        for a in range(5):
            p.poly([(-39+16*a,-16),(-57+a*14,-42-15*sin(a*.85)),(-30+a*13,-49-12*sin(a*.85)),
                    (-12+a*14,-27),(-19+a*13,-11)],hair,INK,2)
        p.poly([(-43,-15),(-17,-16),(-28,19),(-40,29),(-51,-8)],c,INK,3)
        p.line([(-45,-9),(-36,13),(-29,3)],light,3)
    elif kind==1:
        p.box(-2,-32,45,24,13,c,INK,4)
        p.line([(-43,-24),(42,-24)],INK,12)
        for j in (-1,1):
            p.oval(4+j*20,-26,17,13,"#243a55",INK,3)
            p.line([(j*20-2,-25),(j*20+8,-34)],light,4)
        p.box(-39,0,10,19,4,dark,INK)
        if not back:
            p.poly([(-28,11),(-8,28),(13,33),(37,18),(29,42),(11,55),(-11,48),(-26,34)],hair,INK)
    elif kind==2:
        for n in range(5):
            p.oval(-41-n*3+sin(phase+n*.4)*n*2,-12+n*15,17-n,18,hair,INK)
        p.poly([(-46,-11),(-44,-46),(-12,-33),(3,-64),(20,-35),(43,-46),(40,-16),(8,-8)],c,INK,3)
        p.line([(-41,-19),(7,-12),(37,-22)],light,3)
        p.sun(7,-27,13,4,light,.45)
        p.oval(-36,23,5,13,light,INK)
    else:
        p.poly([(-42,18),(-48,-26),(-12,-58),(32,-48),(46,-19),(-8,-17),(-27,19)],c,INK,3)
        p.line([(-36,-25),(-11,-50),(25,-42)],light,3)
    if back:
        p.line([(-36,-5),(1,9),(36,-5)],dark,7)
        return
    blink=(t+seed*.041)%3.49<.11
    for j in (-1,1):
        ex=8+17*j
        h=1 if blink else 9 if emotion=="shock" else 6
        p.oval(ex,5,10,h,WHITE,INK,1.6)
        if not blink:
            p.oval(ex+3,5,4,h,INK)
            p.oval(ex+4,3,1.8,2,WHITE)
        arch=5 if emotion=="angry" else -4 if emotion=="shock" else 1
        p.line([(ex-10,-6+j*arch),(ex+10,-7-j*arch)],INK,3.4)
    p.line([(10,9),(15,16),(10,17)],tint(skin,.62),2)
    if jaw>.09:
        r=2+8*jaw
        p.oval(10,27,6 if rounded else 12,r,"#47182d",INK,1.4)
        p.oval(10,27+r*.58,4 if rounded else 7,r*.29,"#ed737d")
        if not rounded:
            p.line([(2,27-r*.56),(18,27-r*.56)],WHITE,2)
    else:
        p.curve((0,27),(10,32 if emotion=="smile" else 21),(20,27),INK,2.6)
