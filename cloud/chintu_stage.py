"""The student flat, practical props, reaction shots and English dialogue track."""
from functools import lru_cache
from math import cos, sin, pi, exp

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from purffle_shorts.studio3d import ease, fitted, stamp
from purffle_shorts.products import font

from chintu import EPISODES
from chintu_cast import Duo, GOLD, LED, CREAM
from stage import star

NIGHT, INK, RED, MINT = "#14152f", "#261935", "#ff6269", "#74ffe0"


def label(d, x, y, text, size=54, color=CREAM, width=840, anchor="mm", stroke=0):
    if text:
        d.text((x,y), text, font=fitted(text,width,size,835), fill=color, anchor=anchor,
               stroke_width=stroke, stroke_fill=NIGHT)


def room(part, campus):
    # Soft-focus bookshelf, hanging bulbs, city lights and a warm pool of desk light.
    rng = np.random.default_rng(77)
    sky = ["#c76270","#ff9961","#272563","#c56aa8","#813657","#f29765","#ff7452"][part-1]
    im = Image.new("RGB",(1080,1920),NIGHT)
    d = ImageDraw.Draw(im)
    d.rectangle((0,0,1080,1260),"#575485" if not campus else "#a2b5ba")
    d.rectangle((524,60,1120,1130),"#302034")
    for j in range(4):
        for k in range(9):
            x = 553+k*60
            y = 315+262*j
            d.rounded_rectangle((x,y-int(rng.integers(97,233)),x+52,y),8,
                                rng.choice(["#a74a51","#c58a5e","#275476","#3c8272","#725170"]))
            d.rectangle((x,y-39,x+52,y-27),"#ffc985")
        d.rectangle((502,y,1080,y+28),"#895046")
    win = Image.new("RGB",(1,3))
    for k,col in enumerate(["#1f2769",sky,"#ffae5f"] if not campus else ["#567fa5","#5ecffa","#ffddaa"]):
        win.putpixel((0,k),Image.new("RGB",(1,1),col).getpixel((0,0)))
    im.paste(win.resize((496,936),Image.Resampling.BILINEAR), (0,67))
    for x in range(0,500,71):
        y = int(rng.integers(470,830))
        d.rectangle((x,y,x+71,998),"#343961")
        for k in range(13):
            d.rectangle((x+19,y+15+42*k,x+36,y+36+42*k),rng.choice(["#343961","#ffcd86","#7884bc"]))
    for x in (123,474):
        d.rectangle((x,5,x+30,1020),"#342d56")
    d.rectangle((0,404,494,428),"#342d56")
    d.rectangle((0,965,511,1027),"#73384c")
    if campus:
        d.rounded_rectangle((436,216,1181,997),19,"#1c5556","#ffe3ac",24)
        for k in range(4):
            label(d,755,356+144*k,["x = 0","for i in range(n)","  x += i", "return x"][k],55,"#abc9ae")
    else:
        d.line([(x,200+143*sin(pi*x/1080)) for x in range(0,1090,10)],INK,7)
        glow=Image.new("RGBA",im.size)
        for x in range(25,1080,124):
            y = 213+143*sin(pi*x/1080)
            d.ellipse((x-14,y-21,x+14,y+21),"#fff9c7")
            ImageDraw.Draw(glow).ellipse((x-44,y-44,x+44,y+44),"#ff973eb5")
        im.paste(glow.filter(ImageFilter.GaussianBlur(29)),(0,0),glow.filter(ImageFilter.GaussianBlur(29)))
    d.rectangle((0,1120,1080,1510),"#af604b")
    for k in range(35):
        y = int(rng.integers(1129,1502))
        d.line((0,y,1080,y-10),"#ce8462",3)
    im = im.filter(ImageFilter.GaussianBlur(8))
    # Vignette and caption-safe foreground.
    y,x = np.mgrid[:480,:270]
    x,y = x/270,y/480
    alpha = (np.maximum(0,.29-y)*2.9+np.maximum(y-.606,0)*6+.52*(x-.5)**2+.12)
    mask = Image.fromarray((np.clip(alpha,0,1)*255).astype("uint8")).resize(im.size)
    im.paste(NIGHT,(0,0,1080,1920),mask)
    return im


@lru_cache(maxsize=4)
def strip(title, value):
    paper = Image.new("RGBA",(604,322))
    d = ImageDraw.Draw(paper)
    d.rectangle((32,22,577,309),"#9f644c")
    d.rectangle((28,22,571,302),"#ffedbc")
    for y in range(52,300,22):
        d.line((52,y,546,y),"#ebcf93",2)
    label(d,298,105,title,37,"#975041",490)
    label(d,298,190,value,75,INK,489)
    for y in (1,269):
        d.rounded_rectangle((0,y+7,598,y+45),19,"#bd794c")
        d.rounded_rectangle((0,y,598,y+35),17,"#ffdfa3")
        d.rounded_rectangle((17,y+4,572,y+11),4,"#fff2c7")
        d.ellipse((560,y,597,y+35),"#7e4341","#ffc06b",7)
    return paper


def wrapped(im, i, u, t, back):
    if back:
        if i==5 or (i==4 and u>.39):
            for j in range(5):
                shift = (1-ease((u-.39-j*.033)*3.7))*1220 if i==4 else 0
                x = j*266-14
                for k in range(5):
                    stamp(im,strip("TOP TOPIC", "fix this error"),x,shift+313+k*199+(t*258)%199,.62)
        return
    paper = strip(*[("CHINTU’S YEAR","AI Wrapped"),("TOP TOPIC","fix this error"),
                    ("EXPLANATIONS","Read how often?"),("EXPLANATIONS READ","3 times"),
                    ("EXPLANATIONS READ","3 times"),("YEAR IN REVIEW","Page 1 of 847")][i])
    if i==4:
        split = ease((u-.25)*5)
        for s in (-1,1):
            half = paper.crop((0,0,302,322) if s<0 else (302,0,604,322))
            stamp(im,half.rotate(-s*split*39,expand=True),312+s*(133+split*217),
                  1100+split*90*s+ease((u-.53)*4)*1080,.88)
    else:
        d = ImageDraw.Draw(im)
        x = 506+22*sin(t*2)
        y = 1148+14*sin(t*4)
        scale = .83 if i==0 else 1.08 if i==3 else .99
        if i==1:
            sweep = 1-ease(u*3)
            scale *= 1.12-.69*sweep
            x += 244*sweep
            y -= 164*sweep
        half = 261*scale
        d.rectangle((x-half,y,x+half,1400),"#ffe8b0")
        for k in range(6):
            yy = y+((t*201+k*42)%237)
            d.line((x-207*scale,yy,x+172*scale,yy),"#be815d",7)
        stamp(im,paper,x,y,scale)


def assignment(d, i, u, t):
    # The scissors move across the page with each cut. The last pass erases the byline.
    cut = ease((u-.12)*4)
    n = round([12,12-6*cut,6,6-6*cut,0,0][i])
    y = 1018
    d.rounded_rectangle((185,y+12,851,y+334),11,"#906443")
    d.rounded_rectangle((180,y,843,y+324),11,"#fff4d5")
    label(d,510,y+48,"DATA STRUCTURES",47,INK)
    label(d,510,y+109,"by Chintu",41,"#a8403d")
    for j in range(n):
        x = 225+289*(j//6)
        yy = y+156+(j%6)*25
        d.rounded_rectangle((x,yy,x+248-(j*37)%113,yy+8),4,"#95867c")
    if i==0:
        typed = "make it shorter"[:1+int(22*u)]
        d.rounded_rectangle((230,1190,785,1309),46,NIGHT)
        label(d,508,1245,typed+"|",51,MINT)
    if i in (1,3) and cut<1:
        x,y = 245+498*cut,1200
        for s in (-1,1):
            dy = s*(20+21*abs(sin(t*19)))
            d.line((x-54,y-dy,x+102,y+dy),"#779aae",16)
            d.ellipse((x-96,y-dy-22,x-50,y-dy+22),outline=RED,width=13)
    if i>=4:
        v = 1 if i==5 else ease((u-.47)*4)
        d.rectangle((380,1095,380+264*v,1155),"#fff4d5")
        if 0<v<1:
            d.rounded_rectangle((345+264*v,1090,419+264*v,1161),9,RED,INK,5)


def laptop(d):
    d.rounded_rectangle((154,994,876,1349),37,"#393752","#ada7c6",8)
    d.rounded_rectangle((176,1016,854,1324),24,"#10152c")
    for j,col in enumerate([RED,GOLD,MINT]):
        d.ellipse((205+29*j,1045,222+29*j,1062),col)
    d.rounded_rectangle((110,1340,920,1376),17,"#ada7c6")


def click(d, x, y, t):
    d.polygon([(x,y),(x+5,y+79),(x+24,y+57),(x+45,y+94),(x+60,y+85),
               (x+39,y+49),(x+74,y+44)],CREAM,INK,4)
    r = (t*88)%55
    d.ellipse((x-r,y-r,x+r,y+r),outline=CREAM,width=3)


def screen(im, part, i, u, t):
    d = ImageDraw.Draw(im)
    laptop(d)
    if part==3:
        label(d,515,1093,["2:00 AM","Notes in one click","CEO • CHINTU","CLASS DEMO","CLASS DEMO","INSTALL LOG"][i],43,MINT)
        if i==5:
            label(d,515,1202,"Accepted all",66,GOLD)
            label(d,515,1276,"Tests run: 0",37,RED)
        else:
            d.rounded_rectangle((291,1151,739,1268),34,"#665aff")
            label(d,515,1203,"Accept all" if i==1 else "Make notes",53)
            if i in (1,3,4):
                click(d,620+14*sin(t*7),1220+12*cos(t*6),t)
    elif part==4:
        if i in (1,2):
            label(d,367,1171,"CALCULATOR",44,GOLD,314)
            for j,c in enumerate("789+456-123=0.*/"):
                x,y = 573+(j%4)*68,1071+(j//4)*68
                d.rounded_rectangle((x-28,y-28,x+28,y+28),10,"#38506f" if j%4<3 else "#df612e")
                label(d,x,y,c,37)
        elif i==3:
            for j,line in enumerate(["React login page","Using Firebase","Button won’t click"]):
                label(d,514,1107+j*78,line[:max(0,int(63*u)-j*17)],51,[CREAM,MINT,GOLD][j])
        elif i==0:
            label(d,514,1167,"give code"[:1+int(u*16)]+"|",76,MINT)
        else:
            label(d,514,1114,"Welcome, Chintu!",62)
            d.rounded_rectangle((292,1180,735,1283),31,MINT)
            label(d,514,1228,"Signed in",54,NIGHT)
    elif part==5:
        if i==2:
            d.rounded_rectangle((176,1016,854,1324),24,"#b32344")
            label(d,512,1117,"CRASH!",83)
            label(d,512,1232,"Function not found",48)
        else:
            label(d,514,1112,"100% CONFIDENT" if i==0 else "RUN" if i==1 else "TRY THIS INSTEAD",39,GOLD)
            fn = "quickSortMagic()" if i<2 else "superFixBug()"
            label(d,514,1220,fn[:1+int(u*25)] if i==1 else fn,64,MINT,635)
    elif part==6:
        label(d,514,1124,["PRACTICE","INTERVIEW","PRINT 1 TO 10","PRINT 1 TO 10","HINTS ONLY","HINT #1"][i],44,MINT)
        label(d,514,1220,["10 / 10","Just you.","1, 2, 3 … 10","1"+("."*int(t*4%4)),"No answers.","Think loops."][i],72,GOLD)
    else:
        label(d,514,1116,["THE BET","DEBUG","DEBUG","ALL TESTS PASSED","ALL TESTS PASSED","VIDEO EDITOR"][i],41,MINT)
        label(d,514,1222,["24h without AI","i = i - 1","i = i + 1","1 2 3 4 5","1 2 3 4 5","Delete screen"][i],64,RED if i in (1,5) else GOLD)
        if i==5 and u>.47:
            click(d,790-148*ease((u-.48)*3),1226,t)


def book(d, u):
    spread = ease(u*4)
    for s in (-1,1):
        edge = 517+s*(242+143*spread)
        d.polygon([(517,1064),(edge,1006),(edge,1308),(517,1366)],"#fff4d5","#a4684e",11)
        for k in range(6):
            y = 1167+26*k
            d.line((517+s*30,y,edge-48*s,y-37),"#a6897c",6)
    label(d,341,1100,"OFFICIAL",47,INK,267)
    label(d,676,1100,"DOCS",47,INK,237)
    for x,s in [(146,1),(884,-1)]:
        for k in range(6):
            a = k*pi/10
            d.line((x,1019,x+s*173*cos(a),1019+173*sin(a)),"#beb4b7",4)
        for r in (50,99,147):
            d.arc((x-r,1019-r,x+r,1019+r),0 if s==1 else 90,90 if s==1 else 180,"#b0a7b3",4)


@lru_cache(maxsize=4)
def subtitle(words, active, speaker):
    col = {"chintu":GOLD,"bot":LED}.get(speaker,"#ffadc3")
    im = Image.new("RGBA",(930,229))
    d = ImageDraw.Draw(im)
    label(d,465,24,speaker.upper(),30,col)
    for size in range(61,31,-2):
        f = font(size,785)
        lines = [[]]
        for j,w in enumerate(words):
            if f.getlength(" ".join(words[k] for k in lines[-1]+[j]))>855:
                lines.append([])
            lines[-1].append(j)
        if len(lines)<=2:
            break
    for row,line in enumerate(lines):
        x = 465-f.getlength(" ".join(words[k] for k in line))/2
        for k in line:
            d.text((x,92+row*(size+10)),words[k],font=f,fill=col if active==k else CREAM,anchor="lm")
            x += f.getlength(words[k]+" ")
    return im


class Sketch:
    def __init__(self, part, times, mouth, chunks):
        self.part, self.times, self.mouth, self.chunks = part, times, mouth, chunks
        self.g = Duo()
        self.room = room(part, False)
        self.campus = room(part, True) if part in (3,6) else None

    def frame(self, t):
        p = self.part
        i = max(j for j,start in enumerate(self.times[:-1]) if start<=t)
        local = t-self.times[i]
        u = local/(self.times[i+1]-self.times[i])
        item = EPISODES[p-1]
        role = item["lines"][i][0]
        campus = p==3 and i>=3 or p==6 and 1<=i<=3
        im = (self.campus if campus else self.room).copy()
        d = ImageDraw.Draw(im,"RGBA")
        if p==1:
            wrapped(im,i,u,t,True)
        if p==3 and i==2 or p==7 and i==3:
            for k in range(38):
                x,y = (k*311+82*sin(t*3+k))%1080,(k*251+t*405)%1240
                if p==3:
                    d.ellipse((x-33,y-33,x+33,y+33),GOLD,"#f6771d",5)
                    label(d,x,y,"$",46,INK)
                else:
                    star(d,x,y,13+12*abs(sin(k+t*6)),[MINT,RED,GOLD][k%3])
        if p==7 and i==4:
            d.rectangle((674,246,1080,1138),NIGHT)
        people = self.g.play(p,i,t,u,role,float(self.mouth[round(t*30)]))
        im.paste(people,(0,140),people)
        if p==7 and i==4:
            x = 1054-123*ease(u*3)
            d.rectangle((x,218,1080,1144),"#823f34","#e5965a",10)
            d.ellipse((x+27,897,x+101,971),GOLD,INK,8)
        d.rectangle((0,1176,1080,1400),"#42273a")
        d.rectangle((0,1175,1080,1191),"#ec9965")
        d.rectangle((0,1392,1080,1920),NIGHT)
        if p==1:
            wrapped(im,i,u,t,False)
        elif p==2:
            assignment(d,i,u,t)
        elif p==5 and i>=4:
            book(d,u if i==4 else 1)
        elif p==7 and i in (1,2):
            d.polygon([(152,1124),(854,1085),(902,1333),(189,1370)],"#fff6c9")
            label(d,510,1200,"i = i - 1" if i==1 else "i = i + 1",68,INK)
            count = int(86*u)
            if count>1:
                d.line([(246+j*6,1297+21*sin(j*.63)+7*cos(j*4)) for j in range(count)],"#5b4d7e",5)
        else:
            screen(im,p,i,u,t)
        if p==6 and i==3:
            for j in range(12):
                a = j*pi/6+t*5
                x,y = 485+63*cos(a),341+63*sin(a)
                d.ellipse((x-13,y-13,x+13,y+13),(85+14*j,147+9*j,235))
        if i==0:
            label(d,511,184,f"CHINTU & BOT    /    EP. 0{p}",36,MINT,774,stroke=3)
            label(d,511,282,item["title"],round(98+6*exp(-local*6)*sin(local*19)),GOLD,888,stroke=7)
        elif (i==5 and p!=7) or (i==4 and p==7):
            d.rounded_rectangle((85,132,948,324),44,NIGHT)
            label(d,516,190,"Like & share if you enjoyed this!",46,CREAM,778)
            label(d,516,261,"Follow for more parts",58,MINT,776)
        else:
            tag = "DEMO DAY" if p==3 and i==3 else "BACK HOME" if p==6 and i==4 else "CHINTU & BOT"
            label(d,515,184,f"{tag}    /    EP. 0{p}",37,MINT,751,stroke=4)
        c = self.chunks[i]
        if t<c.end:
            active = max((k for k,w in enumerate(c.words) if w.start<=t),default=0)
            name = "interviewer" if p==6 and role=="teacher" else role
            stamp(im,subtitle(tuple(w.text for w in c.words),active,name),513,1533)
        if p==5 and i==2 and local<.33:
            im = im.transform(im.size,Image.Transform.AFFINE,(1,0,23*sin(t*105),0,1,15*cos(t*91)))
        if p==7 and i==5 and u>.84:
            v = ease((u-.84)*12)
            out = Image.new("RGB",im.size,"#050610")
            height = max(1,round(1920*(1-v)))
            if v<1:
                out.paste(im.resize((1080,height)),(0,(1920-height)//2))
            elif u<.96:
                r = int(490*(.96-u)/.04)
                ImageDraw.Draw(out).line((540-r,960,540+r,960),MINT,6)
            return out
        return im
