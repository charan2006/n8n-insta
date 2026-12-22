"""Original articulated models for the tech explainer, in roughly two-unit bounding boxes."""
from __future__ import annotations

from functools import lru_cache
from math import cos, pi, sin, tau
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .meshes import pose

GOLD, IVORY, COPPER, RUBY = "#ffbf67", "#fff2db", "#cc7043", "#bc304e"
INK, GRAPHITE, STEEL, MINT = "#101325", "#303345", "#9faabb", "#5fe9bf"
COLORS = {"aqua": "#41dbdf", "orange": GOLD, "pink": "#ff6982", "lime": "#9aeaa9", "violet": "#bb98ff"}


@lru_cache(maxsize=160)
def font(size, weight=800):
    f = ImageFont.truetype(str(Path(__file__).parent/"type"/"Outfit.ttf"), size)
    f.set_variation_by_axes([weight])
    return f


def earth():
    # Stylized 1:110m public-domain Natural Earth land polygons.
    return Image.open(Path(__file__).with_name("earth.png"))


def display(title, accent, mode):
    """Draw an illustrative device interface, as a texture in model space."""
    mobile = mode == "phone"
    w, h = (600, 1200) if mobile else (1200, 700)
    im = Image.new("RGB", (w, h), "#131321")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((16, 16, w-16, h-16), 50, fill="#202132", outline="#3d3c53", width=3)
    for i, color in enumerate((RUBY, GOLD, MINT)):
        d.ellipse((56+i*39, 57, 77+i*39, 78), color)
    d.text((w-63, 66), "TECH  /  LAB", font=font(25), fill=IVORY, anchor="rm")
    d.line((54, 114, w-54, 114), "#454150", 2)
    title = title.upper().strip() or "OVERVIEW"
    size = 58
    while font(size).getlength(title) > w-130 and size > 20:
        size -= 2
    d.text((60, 166), title, font=font(size), fill=IVORY, anchor="lm")
    left, right = 56, 544
    base = 260
    d.rounded_rectangle((left, base-15, right, base+315), 28, fill="#101323")
    editing = mode == "timeline" or any(key in title for key in ("CLIP", "EDIT", "CUT", "FOLDER", "PROJECT"))
    exporting = any(key in title for key in ("EXPORT", "MP4", "1080", "FORMAT", "9:16", "RESOLUTION"))
    text_overlay = any(key in title for key in ("CAPTION", "SUBTITLE", "TEXT", "CONTRAST"))
    labels = ("INPUT", "PROCESS", "OUTPUT")
    if exporting:
        labels = ("9 : 16", "1080 x 1920", "MP4")
    elif text_overlay:
        labels = ("FONT", "CONTRAST", "POSITION")
    elif editing:
        labels = ("CLIPS", "TIMELINE", "EXPORT")
    if editing:
        for i, row in enumerate(((110, 180, 95), (183, 206), (90, 122, 170))):
            x = left+32
            for j, length in enumerate(row):
                y = base+46+i*76
                d.rounded_rectangle((x, y, x+length, y+52), 9, (RUBY, STEEL, COPPER)[(j+i)%3])
                x += length+14
        d.line((304, 260, 304, 546), IVORY, 4)
        d.polygon([(290, 263), (318, 263), (304, 282)], IVORY)
    elif text_overlay:
        d.rounded_rectangle((86, 358, 514, 471), 22, IVORY)
        d.rounded_rectangle((101, 370, 251, 458), 11, RUBY)
        d.text((176, 408), "Aa", font=font(69), fill=IVORY, anchor="mm")
        d.text((376, 409), "TEXT", font=font(60), fill=INK, anchor="mm")
    else:
        for i in range(36):
            a = i*tau/36
            d.line([(300+cos(a)*r, 411+sin(a)*r) for r in (92, 124)], accent if i < 27 else GRAPHITE, 10)
        d.line([(259, 409), (290, 440), (346, 378)], IVORY, 17, joint="curve")
    x, y = (56, 622) if mobile else (593, 245)
    for i, label in enumerate(labels):
        yy = y+i*(123 if mobile else 118)
        d.rounded_rectangle((x, yy, w-56, yy+94), 18, fill="#33344a")
        d.rounded_rectangle((x+19, yy+19, x+75, yy+75), 13, fill=accent if i==1 else INK)
        d.text((x+47, yy+45), str(i+1), font=font(32), anchor="mm", fill=INK if i==1 else IVORY)
        d.text((x+100, yy+46), label, font=font(31, 700), fill=IVORY, anchor="lm")
        d.ellipse((w-122, yy+34, w-99, yy+57), MINT)
    if mobile:
        d.rounded_rectangle((56, 1024, 544, 1122), 28, fill=accent)
        d.text((300, 1071), "READY", font=font(40), fill=INK, anchor="mm")
    else:
        d.rounded_rectangle((56, 622, 1144, 632), 5, fill=GRAPHITE)
        d.rounded_rectangle((56, 622, 804, 632), 5, fill=accent)
    return im


def product(g, model, name, t, phase, accent, screen, opening=1):
    """Draw mechanisms in their local coordinate spaces, then place in the moving scene."""
    p = model
    box, ball, disc, ring = g.box, g.ball, g.disc, g.ring
    o = (0, 0, 0)
    if name == "phone":
        box(p, o, (1.04, 2.02, .17), GOLD, .085, .95)
        box(p, (0, 0, .045), (1.016, 1.998, .12), INK, .06)
        g.screen(p, (0, 0, .107), (.96, 1.92), .09, screen)
        box(p, (0, .889, .115), (.32, .062, .02), "#06050c", .01)
        disc(p, (.109, .889, .132), .017, .009, STEEL)
        for y in (.31, .54):
            box(p, (-.531, y, .01), (.021, .175, .065), COPPER, .01)
        box(p, (0, -.908, .111), (.28, .016, .01), IVORY, .005, -1)
    elif name in ("laptop", "timeline"):
        base = p @ pose(0, -.57, .05, rx=.24)
        box(base, o, (2.32, .108, 1.27), STEEL, .05, .88)
        box(base, (0, .056, .36), (.7, .015, .38), GRAPHITE, .007)
        for row in range(4):
            for col in range(12):
                box(base, ((col-5.5)*.16, .066, row*.13-.48), (.145, .03, .107), INK, .012)
        lid = base @ pose(0, .04, -.58, rx=1.32*(1-opening)-.22) @ pose(0, .669)
        box(lid, o, (2.29, 1.38, .108), STEEL, .054, .9)
        box(lid, (0, 0, .051), (2.255, 1.35, .05), INK, .024)
        g.screen(lid, (0, 0, .08), (2.15, 1.25), .05, screen)
        disc(lid, (0, .652, .077), .016, .014, STEEL)
    elif name == "folder":
        box(p, (0, .01, -.17), (1.9, 1.22, .15), COPPER, .07)
        box(p, (-.56, .6, -.17), (.78, .32, .14), COPPER, .06)
        for i in range(3):
            page = p @ pose(.04*i, -.13+(.27+i*.11)*opening, -.07+i*.077, rz=(1-i)*.095)
            box(page, o, (1.39, 1.07, .05), (STEEL, GOLD, IVORY)[i], .025)
            for j in range(3):
                box(page, (-.12, .37-j*.12, .032), (.87-.13*j, .043, .014), GRAPHITE, .006)
        front = p @ pose(0, -.62, .17, rx=.09+.23*opening) @ pose(0, .515)
        box(front, o, (1.94, 1.12, .15), GOLD, .073, .56)
        box(front, (0, 0, .079), (.59, .23, .021), IVORY, .01)
        box(front, (0, 0, .096), (.36, .033, .015), COPPER, .007)
    elif name == "chip":
        for i in range(11):
            q = (i-5)*.137
            for edge in (-1, 1):
                box(p, (q, edge*.865, 0), (.078, .26, .088), GOLD, .019, .86)
                box(p, (edge*.865, q, 0), (.26, .078, .088), GOLD, .019, .86)
        box(p, o, (1.61, 1.61, .29), GRAPHITE, .117)
        box(p, (0, 0, .143), (1.34, 1.34, .061), COPPER, .03, .76)
        box(p, (0, 0, .188), (1.24, 1.24, .1), INK, .048)
        for i in range(5):
            for j in range(5):
                v = .5+.5*sin(i-j+t*4)
                box(p, ((i-2)*.209, (j-2)*.209, .239+.047*v), (.18, .18, .085),
                    accent if v>.64 else STEEL, .026, .69)
    elif name in ("camera", "lens"):
        if name == "camera":
            box(p, o, (2, 1.25, .53), GRAPHITE, .125)
            box(p, (0, .41, 0), (2.01, .362, .55), STEEL, .09, .83)
            box(p, (-.71, -.1, .244), (.4, .98, .33), INK, .11)
            box(p, (.1, .61, 0), (.78, .34, .44), STEEL, .11)
            disc(p, (-.65, .652, 0), .15, .123, RUBY, rx=pi/2)
            disc(p, (.785, .43, .285), .059, .04, GOLD, -1)
            p = p @ pose(.129, -.043, .25, scale=.716)
        for i, col in enumerate((STEEL, INK, COPPER, GRAPHITE, INK)):
            disc(p, (0, 0, .138*i), .884-.034*i, .17, col, .64)
        ring(p, (0, 0, .64), .65, .044, GOLD)
        ball(p, (0, 0, .653), (.59, .59, .155), "#183365", .98)
        for i in range(3):
            ring(p, (0, 0, .8-.013*i), .24+i*.082, .011, "#3e657a")
        disc(p, (0, 0, .806), .142+.064*sin(t*3), .03, INK)
    elif name == "satellite":
        box(p, o, (.67, .85, .66), GOLD, .08, .87)
        box(p, (0, 0, .342), (.55, .53, .08), GRAPHITE)
        for side in (-1, 1):
            panel = p @ pose(side*.8, 0, 0, rx=.43*sin(t*1.2))
            box(panel, o, (.73, .923, .094), IVORY, .04)
            box(p, (side*.4, 0, 0), (.32, .11, .1), STEEL)
            for i in range(3):
                for j in range(4):
                    box(panel, ((i-1)*.22, (j-1.5)*.214, .06), (.203, .2, .038), "#254d97", .012, .55)
        disc(p, (0, .514, 0), .09, .38, STEEL, rx=pi/2)
        dish = p @ pose(0, .682, 0, rx=-.83, ry=.26*sin(t))
        ball(dish, o, (.412, .412, .136), IVORY)
        disc(dish, (0, 0, .187), .023, .47, COPPER)
        ball(dish, (0, 0, .441), .055, accent)
    elif name in ("earth", "moon", "sun"):
        if name == "earth":
            ball(p @ pose(ry=t*.49, rz=-.28), o, .94, IVORY, .11, earth)
            ring(p, o, .98, .009, "#8ed2f1", -.1)
        elif name == "moon":
            ball(p, o, .878, IVORY)
            for i in range(9):
                ball(p @ pose(ry=2.4*i, rx=.7*sin(i*3)), (0, 0, .841), (.119, .149, .045), STEEL)
        else:
            ball(p, o, .667, GOLD, .14)
            for i in range(12):
                box(p @ pose(rz=t*.3+i*tau/12), (0, .89, 0), (.09, .229, .105), GOLD, .044)
    elif name == "battery":
        box(p, o, (1.87, 1.06, .63), STEEL, .133, .84)
        box(p, (.98, 0, 0), (.18, .46, .31), GRAPHITE)
        box(p, (0, 0, .293), (1.71, .91, .13), INK, .064)
        for i in range(5):
            on = i < phase*5
            col = (MINT if phase>.32 else RUBY) if on else GRAPHITE
            box(p, ((i-2)*.315, 0, .36), (.27, .726, .077), col, .038)
    elif name in ("wifi", "router", "signal"):
        if name == "router":
            box(p, (0, -.514, 0), (2, .442, 1.14), IVORY, .13)
            box(p, (0, -.514, .57), (1.761, .209, .027), INK, .013)
            for s in (-1, 1):
                box(p, (s*.82, .043, -.38), (.114, 1.46, .12), IVORY, .056, rz=-s*.11)
            for j in range(6):
                ball(p, (-.69+.146*j, -.51, .582), .04, MINT if sin(j+t*8)>0 else STEEL, -1)
            p = p @ pose(0, .43, scale=.56)
        if name == "signal":
            for i in range(5):
                h = .37 + .29*i
                box(p, ((i-2)*.369, -.779+h/2, 0), (.29, h, .347), accent if i<5*phase else STEEL, .11)
        else:
            ball(p, (0, -.619, 0), .166, GOLD)
            for i in range(3):
                ring(p, (0, -.619, 0), .434+.345*i, .112, IVORY if (t*2)%3>i else GOLD,
                     sweep=1.87, rz=pi/2-.935)
    elif name == "headphones":
        ring(p, o, .86, .107, IVORY, sweep=pi+.28, rz=-.14)
        ring(p, o, .748, .069, GRAPHITE, sweep=2.16, rz=.49)
        for s in (-1, 1):
            q = p @ pose(s*.77, -.337, 0, ry=pi/2*s, rz=s*.32)
            disc(q, o, .454, .315, STEEL, .77)
            disc(q, (0, 0, .16), .38, .13, GOLD)
            ring(q, (0, 0, -.18), .346, .149, INK)
            disc(q, (0, 0, .23), .154, .04, GRAPHITE)
    elif name in ("speaker", "server"):
        if name == "server":
            for i in range(3):
                q = p @ pose(0, (i-1)*.58, .146*sin(t+i))
                box(q, o, (1.82, .48, 1.12), STEEL, .095)
                box(q, (0, 0, .553), (1.66, .32, .075), GRAPHITE, .037)
                for j in range(3):
                    ball(q, (-.637+j*.18, 0, .596), .049, accent if sin(t*7+i+j)>0 else GOLD, -1)
                for j in range(7):
                    box(q, (.19+j*.084, 0, .598), (.04, .193, .026), INK, .013)
        else:
            box(p, o, (1.3, 1.89, .86), COPPER, .126)
            box(p, (0, 0, .408), (1.25, 1.82, .18), GRAPHITE, .079)
            for y, r in ((.499, .303), (-.295, .491)):
                disc(p, (0, y, .516), r, .076, INK)
                ring(p, (0, y, .566), r*.86, .04, GOLD)
                ball(p, (0, y, .582), (r*.619, r*.619, .103+.05*sin(t*18)), STEEL)
    elif name in ("clock", "watch"):
        if name=="watch":
            box(p, o, (.781, 2.08, .25), RUBY, .12)
            p = p @ pose(z=.191, scale=.756)
        disc(p, o, .933, .438, GOLD, .91)
        disc(p, (0, 0, .205), .85, .081, INK)
        for j in range(12):
            box(p @ pose(rz=j*tau/12), (0, .722, .265), (.043, .125, .047), IVORY, .017)
        for a, length, col in ((t*.19, .4, IVORY), (-t*1.4, .62, GOLD)):
            box(p @ pose(rz=a), (0, length/2, .291), (.066, length, .054), col, .026)
        ball(p, (0, 0, .332), .083, RUBY)
    elif name == "cloud":
        for x, y, r in ((-.584, -.137, .428), (.537, -.104, .48), (-.102, .146, .596)):
            ball(p, (x, y, 0), r, IVORY, .18)
        box(p, (0, -.28, 0), (1.328, .59, .77), IVORY, .257)
        for i in range(3):
            ball(p, ((i-1)*.199, -.067+.049*sin(t*5+i), .579), .068, RUBY)
    elif name == "gear":
        q = p @ pose(rz=t*.83)
        for i in range(10):
            box(q @ pose(rz=i*tau/10), (0, .79, 0), (.29, .381, .357), GOLD)
        disc(q, o, .803, .401, GOLD, .74)
        disc(q, (0, 0, .22), .579, .119, GRAPHITE)
        ring(q, (0, 0, .31), .321, .093, STEEL)
    elif name == "lock":
        ring(p, (0, .32+.2*phase, 0), .467, .119, STEEL, .9, sweep=pi)
        for s in (-1, 1):
            disc(p, (s*.467, .09+phase*.2, 0), .119, .5, STEEL, rx=pi/2)
        box(p, (0, -.316, 0), (1.6, 1.118, .62), GOLD, .14)
        disc(p, (0, -.246, .319), .179, .052, INK)
        box(p, (0, -.427, .318), (.17, .415, .052), INK, .026)
    elif name in ("photo", "message"):
        box(p, o, (1.89, 1.43, .219), IVORY, .103)
        if name == "photo":
            box(p, (0, .088, .111), (1.68, 1.04, .026), "#38597a", .013)
            disc(p, (.405, .29, .143), .201, .021, GOLD)
            for i in range(2):
                ball(p, ((i-.5)*.59, -.222, .125), (.526, .22+i*.063, .051), (accent, MINT)[i])
        else:
            for i in range(3):
                ball(p, ((i-1)*.41, .089*sin(i+t*5), .148), .133, RUBY)
            box(p, (-.411, -.675, 0), (.407, .407, .107), IVORY, .051, rz=pi/4)
    elif name == "magnet":
        ring(p, o, .666, .231, RUBY, sweep=pi)
        for s in (-1, 1):
            disc(p, (s*.666, -.278, 0), .231, .605, RUBY, rx=pi/2)
            disc(p, (s*.666, -.623, 0), .235, .265, STEEL, rx=pi/2)
    elif name == "rocket":
        ball(p, (0, .173, 0), (.404, .862, .404), IVORY)
        disc(p, (0, .25, .38), .212, .12, GOLD)
        disc(p, (0, .25, .46), .154, .08, "#254a87")
        for s in (-1, 1):
            box(p, (.333*s, -.322, 0), (.196, .687, .282), RUBY, .094, rz=.616*s)
        ball(p, (0, -.743, 0), (.154, .319+.089*sin(t*21), .146), GOLD, -.1)
    elif name == "heat":
        for j in range(3):
            for i in range(16):
                ball(p, ((j-1)*.56+.089*sin(i*.48-t*4), i*.092-.688, 0), .091, "#ff7342")
    elif name == "bulb":
        ball(p, (0, .225, 0), .697, GOLD)
        for j in range(4):
            disc(p, (0, -.407-j*.13, 0), .36-j*.031, .135, STEEL, rx=pi/2)
        for s in (-1, 1):
            box(p, (.111*s, -.13, .643), (.053, .493, .057), IVORY, .026, rz=-s*.31)
    elif name == "lightning":
        disc(p, o, .981, .261, COPPER)
        ring(p, (0, 0, .129), .92, .049, GOLD)
        for s in (-1, 1):
            box(p, (0, s*.299, .208), (.26, .881, .193), GOLD, .064, rz=-.637)
        box(p, (0, 0, .204), (.703, .217, .186), GOLD)
    else:
        raise ValueError(f"Unknown model: {name}")
