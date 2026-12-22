"""Gemini-directed animated explainer. The model supplies data, never executable drawing code.

Each scene is a pair of actors with motion keyframes, an interaction and a reaction.
The continuous stage is drawn directly into FFmpeg; no downloaded footage or frame files.
"""
from __future__ import annotations

import math
import re
import random
import subprocess
from functools import lru_cache

from PIL import Image, ImageDraw, ImageOps

from . import ffmpeg
from .utils import check_cancel

OBJECTS = ("phone", "laptop", "battery", "chip", "cloud", "router", "wifi", "signal", "server",
           "satellite", "earth", "sun", "moon", "camera", "lens", "speaker", "headphones", "watch",
           "lightning", "bulb", "lock", "message", "photo", "clock", "heat", "rocket", "magnet", "gear",
           "folder", "timeline")
EFFECTS = ("transmit", "orbit", "charge", "drain", "scan", "repel", "pulse", "attract", "compare")
EMOTIONS = ("curious", "happy", "worried", "surprised", "confident")
PALETTES = {"aqua": "#48f5ed", "orange": "#ff9c43", "pink": "#ff66af", "lime": "#b3f66e", "violet": "#ba95ff"}


def enum(values):
    return {"type": "string", "enum": list(values)}


FIELDS = {"hero": enum(OBJECTS), "partner": enum(OBJECTS), "effect": enum(EFFECTS),
          "heading": {"type": "string"}, "focus": {"type": "string"},
          "emotion": enum(EMOTIONS), "accent": enum(PALETTES),
          "path": {"type": "array", "items": {"type": "integer"}}}
SCHEMA = {"type": "object", "properties": FIELDS, "required": list(FIELDS), "additionalProperties": False}
DIRECTION = f"""
Direct an original 3D tech tutorial for vertical Instagram Reels. Open with a concrete question or
result. Then show the mechanism or setup in order. End with a specific useful takeaway. No filler.
For EVERY scene include an animation object. Design a story in motion, showing cause and effect.
Give each scene a distinct heading (2-4 English words, maximum 22 characters) and focus (a short
English label of 1-3 words for a detail on the object). Use accurate, plain-language labels.
Show a single illustrative 3D product up close and then demonstrate how it interacts with another.
The model "timeline" is an editing laptop; never pair it with another laptop. Choose "folder" for project files.
Never round technical specs or convert them to number words: use identical digits in the Hindi
narration and English caption. Explain a specific action that a viewer could do, not a generic promise.
Choose hero and a DIFFERENT partner from {', '.join(OBJECTS)}. Choose effect from {', '.join(EFFECTS)}.
For transmit/charge, particles travel from hero to partner. For orbit, partner orbits hero.
Keep the direction scientifically correct. A satellite orbits Earth, and a GPS receiver
listens to satellites. Use charge only for energy transfer, not to illustrate data downloads.
Choose the mood from {', '.join(EMOTIONS)} as emotion. Pick accent from {', '.join(PALETTES)}.
Direct the hero's motion: path is exactly six integers [x0,y0,xMid,yMid,xEnd,yEnd] in percent
of the stage, x 0 left to 100 right, y 0 top to 100 bottom. Use expressive curved paths, change
the staging and effect between scenes. The partner is staged opposite. No stock imagery needed.
Use accurate concrete explanations. Never substitute a made-up physical mechanism or fake statistic.
Do not ask for comments without first delivering the answer. Keep each English subtitle concise.
"""


def direction(raw, index, *, gps=False):
    """Validate and bound model coordinates. Older custom scripts get an animated default."""
    raw = raw if isinstance(raw, dict) else {}
    defaults = {"hero": "phone", "partner": "chip", "effect": "pulse",
                "emotion": "curious", "accent": "aqua"}
    for key in defaults:
        if raw.get(key) in FIELDS[key]["enum"]:
            defaults[key] = raw[key]
    if defaults["hero"] == defaults["partner"]:
        defaults["partner"] = "lightning" if defaults["hero"] != "lightning" else "battery"
    if {defaults["hero"], defaults["partner"]} == {"laptop", "timeline"}:
        defaults.update(hero="timeline", partner="folder")
    if defaults["effect"] == "orbit" and defaults["partner"] == "earth" and defaults["hero"] in ("satellite", "moon"):
        defaults["hero"], defaults["partner"] = "earth", defaults["hero"]
    # A GPS fix is receive-only. Other satellite services can have an uplink.
    if (gps and defaults["effect"] in ("transmit", "charge", "drain")
            and {defaults["hero"], defaults["partner"]} == {"phone", "satellite"}):
        defaults.update(hero="satellite", partner="phone", effect="transmit")
    if defaults["effect"] == "charge" and "earth" in (defaults["hero"], defaults["partner"]):
        defaults["effect"] = "pulse"
    path = raw.get("path")
    if not isinstance(path, list) or len(path) != 6 or not all(type(v) is int for v in path):
        path = [90, 65, 65, 10, 80, 45] if index % 2 else [5, 55, 35, 10, 20, 50]
    for k, fallback, limit in (("heading", defaults["hero"], 27), ("focus", defaults["partner"], 20)):
        label = re.sub(r"[^A-Za-z0-9 '?&+%./:-]", "", str(raw.get(k) or "")).strip()
        if len(label) > limit:
            label = label[:limit+1].rsplit(" ", 1)[0][:limit]
        defaults[k] = label if re.search("[A-Za-z]", label) else fallback
    return {**defaults, "path": [max(0, min(100, v)) for v in path]}


W, H = 720, 1280
INK, STEEL, ICE, WHITE = "#101633", "#53669e", "#cdeaff", "#f8fdff"
BLUE, MINT, GOLD, PINK = "#5785ff", "#55fff5", "#ffbd40", "#ff587e"
sin, cos, TAU = math.sin, math.cos, math.tau


def circle(d, x, y, r, fill, edge=None, width=1):
    d.ellipse((x-r, y-r, x+r, y+r), fill, edge, width)


def box(d, rect, radius, fill, edge=None, width=1):
    d.rounded_rectangle(rect, radius, fill, edge, width)


def point(x, y, a, r):
    return x + r*cos(a), y + r*sin(a)


def star(d, x, y, r, color):
    d.polygon([point(x, y, i*TAU/8, r if i % 2 == 0 else r*.31) for i in range(8)], color)


@lru_cache(maxsize=12)
def glow(size, color):
    layer = Image.new("RGBA", (size, size), color)
    layer.putalpha(Image.radial_gradient("L").resize(layer.size).point(lambda v: int(155*(1-v/255)**3)))
    return layer


def paste(base, sprite, x, y, size=None, angle=0):
    if size is not None:
        sprite = sprite.resize((round(size), round(size)), Image.Resampling.BILINEAR)
    if angle:
        sprite = sprite.rotate(angle, Image.Resampling.BILINEAR, expand=True)
    base.paste(sprite, (round(x-sprite.width/2), round(y-sprite.height/2)), sprite)


def stage():
    bg = ImageOps.colorize(Image.linear_gradient("L"), "#080b23", "#242062").resize((W,H))
    paste(bg, glow(1060, "#4a71ff"), 300, 500)
    paste(bg, glow(880, "#9520b1"), 680, 640)
    d = ImageDraw.Draw(bg)
    for x in range(-2500, 3300, 230):
        d.line((360+(x-360)*.07, 961, x, H), "#3a3275", 2)
    for i in range(12):
        y = 961 + i*i*3
        d.line((0,y,W,y), "#413984", 2)
    d.line((0,960,W,960), "#6253a6", 2)
    for r in (200, 249, 335):
        circle(d, 360, 475, r, None, "#343d89", 2)
    return bg


def device(name, t, value, accent):
    """Draw moving components in normalized 320px object space."""
    im = Image.new("RGBA", (320,320))
    d = ImageDraw.Draw(im)
    phase = t*TAU
    def shell(bounds, r=26, fill=ICE):
        x,y,X,Y = bounds
        box(d,(x,y+8,X,Y+9),r,STEEL,INK,6)
        box(d,bounds,r,fill,INK,6)
        d.line((x+r,y+6,X-r,y+6),WHITE,4)
    def bolt(x,y,k):
        d.polygon([(x+a*k,y+b*k) for a,b in [(10,-60),(-44,8),(-9,8),(-19,60),(43,-13),(9,-13)]],GOLD)
    if name in ("phone","watch","laptop"):
        if name=="watch":
            box(d,(112,15,208,305),24,BLUE,INK,6)
            shell((65,65,255,249),49)
            box(d,(79,79,241,235),40,INK)
            d.arc((99,97,221,219),-90,25+240*value,accent,12)
            d.arc((118,116,202,200),-90,180+80*sin(phase),PINK,11)
            circle(d,160,158,14,GOLD)
        else:
            laptop = name=="laptop"
            x,y,X,Y = (37,60,283,226) if laptop else (80,14,240,293)
            shell((x,y,X,Y),20)
            box(d,(x+10,y+10,X-10,Y-10),14,INK)
            box(d,(135,y+14,185,y+21),4,STEEL)
            for j in range(3):
                yy = y+35+j*(33 if laptop else 48)
                box(d,(x+21,yy,X-21,yy+23),8,"#35478c")
                circle(d,x+33,yy+11,7,(accent,GOLD,PINK)[j])
                d.line((x+48,yy+11,X-48+14*sin(phase+j),yy+11),WHITE,4)
            if laptop:
                shell((17,220,303,246),11)
            else:
                for j in range(3):
                    circle(d,122+38*j,241,13,(accent,BLUE,PINK)[j])
                box(d,(127,270,193,274),2,WHITE)
    elif name=="battery":
        box(d,(268,129,302,191),10,STEEL,INK,5)
        shell((23,83,281,232))
        box(d,(38,99,266,216),14,INK)
        for i in range(5):
            color = ("#63ef86" if value>.35 else PINK) if value*5>i else "#273456"
            box(d,(47+43*i,109,84+43*i,206),6,color)
        bolt(158,159,.94)
    elif name in ("chip","gear"):
        if name=="chip":
            for i in range(6):
                a=75+i*34
                d.line((a,22,a,293),GOLD,13)
                d.line((22,a,293,a),GOLD,13)
            shell((46,45,274,269),30,"#5066bd")
            box(d,(77,76,243,242),20,INK,accent,5)
            for i in range(4):
                for j in range(4):
                    x,y=95+i*36,94+j*36
                    box(d,(x,y,x+22,y+22),5,accent if sin(i+j+phase)>0 else "#2c4384")
        else:
            for i in range(10):
                a=i*TAU/10+t*.8
                d.polygon([point(160,160,a+da,r) for da,r in [(-.2,95),(-.13,137),(.13,137),(.2,95)]],ICE)
            circle(d,160,160,107,ICE)
            circle(d,160,160,65,STEEL,WHITE,6)
            circle(d,160,160,42,INK,accent,7)
    elif name in ("router","wifi","signal"):
        if name=="router":
            for x in (51,269):
                box(d,(x-8,60,x+8,216),8,WHITE,INK,4)
            shell((20,193,300,260),22)
            box(d,(35,209,285,244),13,INK)
            for i in range(6):
                circle(d,62+i*30,226,6,MINT if sin(phase*2+i)>0 else STEEL)
        y=172 if name=="router" else 238
        if name=="signal":
            for i in range(5):
                x=37+51*i
                shell((x,211-41*i,x+42,252),10,accent if i<value*5 else STEEL)
        else:
            circle(d,160,y,17,WHITE)
            for i in range(3):
                r=(41+34*i)*(1 if name=="router" else 1.45)
                d.arc((160-r,y-r,160+r,y+r),222,318,accent if (t*2)%3>=i else BLUE,17)
    elif name in ("server","message","photo"):
        if name=="server":
            for i in range(3):
                y=40+i*79
                shell((40,y,280,y+65),16)
                box(d,(56,y+15,264,y+51),10,INK)
                for j in range(3):
                    circle(d,81+27*j,y+33,7,accent if sin(phase+i+j)>0 else GOLD)
                d.line((180,y+33,242,y+33),STEEL,7)
        elif name=="message":
            d.polygon([(72,210),(65,275),(155,207)],STEEL)
            shell((23,57,297,215),48,accent)
            for i in range(3):
                circle(d,105+i*55,139+11*sin(phase-i),14,INK)
        else:
            shell((28,44,292,267),15,WHITE)
            box(d,(44,60,276,226),7,BLUE)
            circle(d,205,119+15*cos(t),31,GOLD)
            d.polygon([(44,210),(119,121),(181,199),(218,156),(276,209),(276,226),(44,226)],MINT)
    elif name in ("satellite","rocket"):
        if name=="rocket":
            r=22+13*abs(sin(phase*3))
            d.polygon([(122,209),(160,265+r),(198,209)],"#ff633d")
            d.polygon([(139,209),(160,240+r),(181,209)],GOLD)
            d.polygon([(160,85),(79,179),(70,241),(160,208),(250,241),(241,179)],PINK,INK,5)
            d.ellipse((111,23,209,219),WHITE,INK,6)
            d.pieslice((112,23,208,219),220,320,PINK)
            circle(d,160,126,32,BLUE,INK,7)
            circle(d,151,116,10,MINT)
        else:
            d.line((34,158,285,158),WHITE,18)
            for x in (11,219):
                box(d,(x,95,x+89,222),9,"#3242aa",ICE,5)
                for i in range(1,4):
                    d.line((x+22*i,97,x+22*i,220),accent,2)
                    d.line((x,95+31*i,x+89,95+31*i),accent,2)
            shell((111,93,209,219),16,GOLD)
            d.line((160,89,160,36),WHITE,8)
            circle(d,160,33,12,PINK)
            d.pieslice((97,153,223,274),0,180,ICE,INK,4)
            circle(d,160,215,10,accent)
    elif name in ("earth","moon","sun","clock"):
        if name=="sun":
            for i in range(12):
                a=i*TAU/12+t*.42
                d.line((point(160,160,a,108),point(160,160,a,135+8*sin(phase+i))),GOLD,13)
            circle(d,160,160,89,"#ff803a",GOLD,8)
            circle(d,150,150,75,"#ffda59")
        elif name=="moon":
            circle(d,160,160,118,ICE,WHITE,6)
            for x,y,r in [(110,114,28),(207,188,37),(132,214,16),(208,92,13)]:
                circle(d,x,y,r,"#96b3dd")
        elif name=="earth":
            circle(d,160,160,124,"#2757c6",MINT,7)
            circle(d,150,148,105,"#398af8")
            shift=12*sin(t)
            for vertices in [[(53,109),(101,62),(160,80),(134,125),(105,128),(117,171),(86,153)],
                             [(111,165),(172,181),(151,216),(126,256),(119,214),(99,184)],
                             [(191,91),(221,80),(253,129),(221,154),(235,174),(198,218),(169,164),(184,140),(211,138)]]:
                d.polygon([(x+shift,y) for x,y in vertices],"#64efa4")
            for x,y in [(110,92),(198,183),(120,148)]:
                x+=23*cos(t+y)
                box(d,(x-28,y,x+28,y+8),4,WHITE)
        else:
            circle(d,160,160,126,WHITE,INK,7)
            for i in range(12):
                d.line((point(160,160,TAU*i/12,96),point(160,160,TAU*i/12,111)),STEEL,6)
            d.line(((160,160),point(160,160,t*.33,65)),INK,12)
            d.line(((160,160),point(160,160,t*2.4,87)),PINK,8)
            circle(d,160,160,13,INK)
    elif name in ("lens","camera"):
        if name=="camera":
            shell((88,46,212,113),14,STEEL)
            shell((18,79,302,245),29,BLUE)
            circle(d,57,113,12,WHITE if value>.65 else GOLD)
        r=72 if name=="camera" else 121
        for ratio,col in [(1,WHITE),(.9,STEEL),(.77,INK),(.61,BLUE),(.45+.08*sin(phase),INK)]:
            circle(d,160,162,r*ratio,col)
        circle(d,160-r*.26,162-r*.3,r*.19,MINT)
        circle(d,160+r*.3,162+r*.3,r*.08,WHITE)
    elif name in ("headphones","magnet"):
        d.arc((44,35,276,278),180,360,INK,48)
        d.arc((50,42,270,278),180,360,PINK if name=="magnet" else WHITE,35)
        for x in (67,253):
            shell((x-30,142,x+30,260),21,accent if name=="headphones" else PINK)
            if name=="magnet":
                box(d,(x-25,218,x+25,254),8,WHITE)
        for j in range(5):
            x=116+j*22
            r=9+22*abs(sin(phase+j))
            d.line((x,193-r,x,193+r),accent,9)
    elif name=="speaker":
        shell((75,21,245,289),28,STEEL)
        for y,r in [(91,43),(206,66)]:
            circle(d,160,y,r,INK,WHITE,4)
            circle(d,160,y,r*(.6+.1*sin(phase*3)),BLUE,accent,5)
            circle(d,160,y,r*.27,INK)
    elif name=="heat":
        for x in (84,160,236):
            d.line([(x+16*sin(y*.042-phase), y) for y in range(60,261,3)],"#ff7149",21,joint="curve")
            d.polygon([(x,24),(x-25,77),(x+25,77)],GOLD)
    elif name=="lock":
        y=48-30*value
        box(d,(86,y,234,212),64,None,ICE,25)
        shell((49,127,271,277),26,GOLD)
        circle(d,160,187,24,INK)
        box(d,(149,188,171,237),7,INK)
    elif name=="cloud":
        for x,y,r in [(92,165,69),(151,124,81),(220,162,73)]:
            circle(d,x,y+10,r,STEEL)
        for x,y,r in [(92,165,69),(151,124,81),(220,162,73)]:
            circle(d,x,y,r,WHITE)
        box(d,(67,161,245,235),36,WHITE)
        for j in range(3):
            x=111+j*49
            circle(d,x,170+sin(phase+j)*13,12,BLUE)
    elif name=="bulb":
        shell((122,187,198,279),14,STEEL)
        circle(d,160,125,97,GOLD,WHITE,7)
        circle(d,160,125,59+10*sin(phase),"#fff599")
        d.line([(131,125),(150,201),(170,201),(189,125)],INK,7)
        for y in (230,249):
            d.line((120,y,200,y),WHITE,7)
    else:
        circle(d,160,160,121,INK,accent,9)
        bolt(160,157,1.65)
    return im


def presenter(t, mood, look, talking):
    """Articulated host: independent gaze, eyelids, jaw, antenna, arms and hover jet."""
    im=Image.new("RGBA",(320,320))
    d=ImageDraw.Draw(im)
    tilt=sin(t*3.2)
    for i,col in enumerate((BLUE,MINT,WHITE)):
        r=29-i*8
        d.ellipse((160-r,243,160+r,301-i*13+8*sin(t*28)),col)
    box(d,(101,148,219,264),54,STEEL,INK,5)
    box(d,(105,146,215,249),50,WHITE)
    box(d,(117,179,203,231),25,ICE)
    circle(d,160,210,20,INK)
    circle(d,160,210,13+2*tilt,MINT)
    star(d,160,210,10,WHITE)
    for side in (-1,1):
        raised = side==look or mood=="surprised"
        x=160+side*(119+9*sin(4*t+side))
        y=(157+18*sin(t*5)) if raised else (226+9*tilt)
        d.line([(160+side*52,194),(160+side*89,207),(x,y)],INK,24,joint="curve")
        d.line([(160+side*52,190),(160+side*89,203),(x,y)],STEEL,11,joint="curve")
        if raised:
            box(d,(x-10,y-54,x+11,y),10,WHITE,INK,4)
        circle(d,x,y,27,ICE,INK,4)
        circle(d,x-4,y-5,17,WHITE)
        circle(d,x-side*19,y-6,10,WHITE,INK,3)
    head=Image.new("RGBA",(320,210))
    d=ImageDraw.Draw(head)
    x=160+tilt*16
    d.line((160,51,x,15),ICE,7)
    circle(d,x,15,12,GOLD,INK,3)
    for x in (53,267):
        box(d,(x-18,80,x+18,145),16,"#ed712c",INK,5)
        box(d,(x-12,86,x+12,134),12,GOLD)
    box(d,(50,34,270,187),65,"#95b6dc",INK,5)
    box(d,(54,37,266,171),60,WHITE)
    box(d,(66,55,254,164),49,STEEL)
    box(d,(69,60,251,160),47,"#0d1736")
    d.arc((77,66,243,150),204,309,"#3a4a75",6)
    blink=min(1,abs((t+.3)%3.4-1.7)*12)
    for side in (-1,1):
        x=160+side*44+look*7
        r=(24 if mood=="surprised" else 18)*blink+1
        if mood=="happy":
            d.arc((x-15,103-r*.6,x+15,104+r),180,360,MINT,7)
        else:
            box(d,(x-11,106-r,x+11,106+r),min(11,r),MINT)
        if mood in ("worried","confident","curious"):
            direction=-1 if mood=="worried" else 1
            d.line((x-12,79-5*side*direction,x+12,79+5*side*direction),MINT,4)
        box(d,(x-11,133,x+11,138),2,PINK)
    d.arc((142,116,178,140),15,165,MINT,4)
    if talking:
        r=3+5*abs(sin(t*14))
        d.ellipse((151,134-r,169,134+r),MINT)
    head=head.rotate(tilt*4+look*(7 if mood=="curious" else 2),Image.Resampling.BILINEAR)
    im.alpha_composite(head,(0,round(4+3*tilt)))
    return im


def frame(bg, stars, plan, t, u, talking):
    im=bg.copy()
    accent=plan["accent"]
    color=PALETTES[accent]
    paste(im,glow(760,color),350,451)
    d=ImageDraw.Draw(im)
    for x,y,r in stars:
        y=(y-t*r*6)%H
        if r>2:
            star(d,x,y,5+3*sin(t*3+x),ICE)
        else:
            circle(d,x,y,r,"#808ec4")
    for i in range(4):
        a=t*30+90*i
        d.arc((86,196,634,744),a,a+36,"#7178c0",2)
        circle(d,*point(360,470,math.radians(a),274),4,color)
    # Quadratic path keyframes written by Gemini, constrained to the title-safe stage.
    p=plan["path"]
    def curve(i):
        return p[i]*(1-u)**2+2*p[i+2]*u*(1-u)+p[i+4]*u**2
    side=1 if sum(p[::2])<150 else -1
    x=360-side*132+(curve(0)-50)*1.52
    # Reserve the opening title band, then open up the stage above the presenter.
    opening=min(1,max(0,(3.3-t)*2))
    y=380+opening*36+(curve(1)-50)*(1.36-opening*.92)+9*sin(3*t)
    X,Y=360+side*149,409+19*cos(2*t)
    effect=plan["effect"]
    val=.5-.5*cos(math.pi*u)
    if effect=="orbit":
        x,y=360,390+opening*12
        X,Y=point(x,y,t*1.6,207)
        radius=128-opening*45
        Y=y+(Y-y)*radius/207
        d.ellipse((x-207,y-radius,x+207,y+radius),outline=ICE,width=2)
    elif effect in ("attract","repel"):
        travel=(val if effect=="attract" else 1-val)*65
        X-=side*travel
        x+=side*travel
    if effect in ("transmit","charge","drain","attract","repel"):
        d.line((x,y,X,Y),STEEL,7)
        for k in range(9):
            v=(t*.57+k/9)%1
            cx,cy=x+(X-x)*v,y+(Y-y)*v
            circle(d,cx,cy,7,color)
            circle(d,cx,cy,3,WHITE)
    if effect=="pulse":
        for k in range(3):
            r=100+133*((t*.66+k/3)%1)
            circle(d,x,y,r,None,color,3)
    scale=min(1,u*12,(1-u)*14)
    scale=.13+.87*(1-(1-scale)**3)
    v=1-val if effect=="drain" else val
    actors = [(plan["hero"],x,y,296,v,8*sin(t*2)),
              (plan["partner"],X,Y,211 if effect!="compare" else 265,val,9*cos(t*2.6))]
    if effect=="orbit" and Y<y:
        actors.reverse()  # pass behind the central body on the far half of the orbit
    for name,cx,cy,size,level,angle in actors:
        sprite=device(name,t,level,color)
        paste(im,sprite,cx,cy,scale*size*(1+.045*sin(4*t)),angle+(1-scale)*55)
    if effect=="scan":
        sy=y+124*sin(t*3.3)
        d.line((x-139,sy,x+139,sy),MINT,9)
        d.line((x-139,sy,x+139,sy),WHITE,3)
    if effect=="compare":
        d.line((360,325,360,503),ICE,3)
    # The host follows the action from below; glide the gaze and hands even between shots.
    cx=355+60*sin(t*.91)
    cy=671+13*sin(3*t)
    d.ellipse((cx-86,778,cx+86,794),fill="#171642",outline=BLUE,width=2)
    paste(im,presenter(t,plan["emotion"],-side,talking),cx,cy,259+9*sin(t*2))
    return im


def animate(out, settings, seconds, shots, words, progress):
    """One unbroken shot with a persistent host; redraw at 30fps and encode through a pipe."""
    bg=stage()
    rng=random.Random(63)
    stars=[(rng.randrange(W),rng.randrange(H),rng.choice([1,1,2,3])) for _ in range(67)]
    count=round(seconds*settings.fps)
    cmd=[ffmpeg.ffmpeg_bin(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-video_size", f"{W}x{H}", "-framerate", str(settings.fps), "-i", "pipe:0",
         "-vf", f"scale={settings.width}:{settings.height}:flags=lanczos,format=yuv420p",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", str(out)]
    scene=word=0
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as process:
        for i in range(count):
            t=i/settings.fps
            while scene+1<len(shots) and t>=shots[scene][0].end:
                scene+=1
            while word<len(words) and t>=words[word].end:
                word+=1
            span,plan=shots[scene]
            u=min(1,max(0,(t-span.start)/max(.001,span.duration)))
            talking=word<len(words) and t>=words[word].start
            if i%settings.fps==0:
                check_cancel()
                progress(i/count)
            process.stdin.write(frame(bg,stars,plan,t,u,talking).tobytes())
        process.stdin.close()
        if process.wait():
            raise ffmpeg.FFmpegError("Could not encode the animated stage")
    return out
