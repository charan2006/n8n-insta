"""Graphic sets, kinetic titles, prompt demonstrations and speaker-synced animation."""
from functools import lru_cache
from math import sin, cos, pi, exp

from PIL import Image, ImageDraw
from purffle_shorts.products import font
from purffle_shorts.studio3d import ease, fitted, stamp
from cast3d import Cast

W, H = 1080, 1920
PAPER = "#fff8e9"
THEMES = {
    # sky, floor, ink, highlight, jackets
    "postcard": ("#68cdff","#124888","#142b62","#ffdb56","#ff612e","#19b9a0"),
    "market": ("#fbc8a0","#135644","#123e32","#c7f254","#e53236","#479657"),
    "desk": ("#b6c6ff","#393467","#28215d","#92f3dd","#6255eb","#fa633f"),
    "arcade": ("#ff96dc","#52269f","#34125a","#eeff5d","#405bea","#fd543e"),
    "notebook": ("#ffedbc","#293e60","#193473","#ffb256","#328fbe","#e74755"),
    "cinema": ("#f8ac76","#331834","#31152f","#ffca40","#ff884f","#a870dd"),
    "confetti": ("#ffc0cc","#aa2158","#620e4b","#ffda79","#8548f3","#f6436a"),
    "newsroom": ("#9edbf4","#194788","#0a2458","#ffdf61","#e34b34","#5360e2"),
    "receipt": ("#aae3ca","#235546","#14362f","#e6ff6b","#0b9872","#f38239"),
    "detective": ("#edc9a1","#4e2430","#3a1823","#ffae82","#ce4440","#358a93"),
    "cafe": ("#ffd29b","#185153","#512434","#faff9c","#9063ea","#ea5436"),
    "park": ("#8bdff3","#165753","#153f43","#d1fc75","#1e99d6","#ff7861"),
    "creator": ("#a88cff","#1b1146","#201444","#c9ff5e","#ff6a5c","#2ec9b8"),
}


def text(d, xy, content, size, color, width=900, weight=810, anchor="mm"):
    d.text(xy, content, font=fitted(content, width, size, weight), fill=color, anchor=anchor)


def star(d, x, y, r, col):
    d.polygon([(x,y-r),(x+.21*r,y-.22*r),(x+r,y),(x+.23*r,y+.22*r),
               (x,y+r),(x-.22*r,y+.22*r),(x-r,y),(x-.22*r,y-.22*r)], col)


def skyline(d, x, y, scale, c, shadow, windows):
    """Original rose sandstone arches and domed pavilions."""
    def rect(a,b,e,f):
        return x+a*scale,y+b*scale,x+e*scale,y+f*scale
    d.rectangle(rect(-216,0,216,540),c)
    for k in range(-3,4):
        xx = k*60
        roof = -52 if abs(k) in (0,3) else -8
        d.rectangle(rect(xx-30,roof,xx+30,0),c)
        d.ellipse(rect(xx-30,roof-33,xx+30,roof+22),c)
        d.rectangle(rect(xx-2,roof-47,xx+2,roof),shadow)
        d.rectangle(rect(xx-33,roof-9,xx+33,roof-3),shadow)
        for j in range(5):
            yy = j*81+6
            d.rounded_rectangle(rect(xx-20,yy,xx+20,yy+65),int(20*scale),shadow)
            d.rectangle(rect(xx-20,yy+33,xx+20,yy+65),shadow)
            d.rectangle(rect(xx-28,yy+63,xx+28,yy+69),windows)
    for k in range(-1,2):
        xx = k*180
        d.polygon([(x+xx*scale,y-147*scale),(x+(xx+46)*scale,y-133*scale),
                   (x+xx*scale,y-118*scale)],windows)
        d.line(rect(xx,-151,xx,-52),shadow,3)


def backdrop(theme, part, palette):
    sky, bottom, ink, pop = palette[:4]
    gradient = Image.new("RGB", (1,4))
    from PIL import ImageColor
    grad = [sky,"#fff4cf" if theme=="postcard" else sky, bottom, bottom]
    gradient.putdata([ImageColor.getrgb(s) for s in grad])
    im = gradient.resize((W,H), Image.Resampling.BILINEAR)
    d = ImageDraw.Draw(im,"RGBA")
    if theme=="postcard":
        sx = 898 if part%2 else 154
        sy = 640 if part!=5 else 705
        for r, fill in [(225,"#ffec9846"),(194,"#fffacd7c"),(171,"#ffe576")]:
            d.ellipse((sx-r,sy-r,sx+r,sy+r),fill)
        for k in range(3):
            d.polygon([(x, 884+k*109+66*sin(x*.007+k*5)+42*cos(x*.013+k)) for x in range(0,1090,8)]
                      +[(1080,H),(0,H)], ["#98cbc2","#60b1ae","#458199"][k])
        for x,y,sz in [(-9,925,.92),(470,980,1.11),(1075,893,1.15)]:
            skyline(d,x,y,sz,"#f39772","#ba5461","#ffd484")
        for x,y in ((17,1395),(1050,1422)):
            for a in range(-72,75,20):
                ang = a*pi/180
                ex,ey = x+342*sin(ang),y-300*cos(ang)
                d.polygon([(x,y),((x+ex)/2-46*cos(ang),(y+ey)/2-46*sin(ang)),(ex,ey),
                           ((x+ex)/2+46*cos(ang),(y+ey)/2+46*sin(ang))],"#196576")
    elif theme == "market":
        for i in range(10):
            x=i*108
            col=PAPER if i%2 else "#ef524d"
            d.rounded_rectangle((x,-62,x+108,132),51,col)
        for y in range(840,1500,170):
            d.line((0,y,W,y),"#ffffff66",3)
            for x in range(0,W,170):
                d.line((x,y,x,y+170),"#ffffff66",3)
    elif theme == "desk":
        for x,y in [(-96,392),(687,630),(109,990)]:
            d.rounded_rectangle((x,y,x+536,y+394),37,"#ffffff39",ink,5)
            d.line((x,y+55,x+536,y+55),ink,4)
            for i in range(3):
                d.ellipse((x+23+33*i,y+18,x+41+33*i,y+36),[pop,ink,PAPER][i])
    elif theme=="arcade":
        for x in range(-2400,3500,135):
            d.line((540,790,x,H),"#ffffff77",3)
        for k in range(16):
            y=790+4*k*k
            d.line((0,y,W,y),"#ffffff88",3)
        for x in range(0,W,36):
            for y in range(0,750,36):
                d.ellipse((x,y,x+7,y+7),"#36144e22")
    elif theme=="notebook":
        for y in range(30,1280,58):
            d.line((0,y,W,y),"#4675ad41",3)
        d.line((114,0,114,1390),"#f2635caa",4)
        for y in range(67,1380,127):
            d.ellipse((30,y,67,y+37),ink)
    elif theme=="cinema":
        for x in (0,993):
            d.rectangle((x,0,x+90,H),ink)
            for y in range(0,H,87):
                d.rounded_rectangle((x+21,y,x+62,y+56),8,PAPER)
        for x in (0,W):
            d.polygon([(x,122),(362,1510),(682,1520)],"#fffcdd5c")
    elif theme=="confetti":
        for i in range(9):
            x=i*125
            d.polygon([(x,12),(x+119,12),(x+63,109)], [ink,pop,PAPER][i%3])
        for x,y in [(55,773),(945,830),(172,947),(1048,677)]:
            d.line((x,y,x+38,1515),PAPER,4)
            d.ellipse((x-94,y-155,x+94,y+61),[pop,"#fc739b"][x%2])
            d.ellipse((x-62,y-94,x-37,y-44),PAPER)
    elif theme=="newsroom":
        for x in range(-24,W,142):
            top=825+132*sin(x*8)
            d.rectangle((x,top,x+136,1520),"#306a9e")
            for y in range(6):
                d.rectangle((x+16,top+21+y*58,x+120,top+46+y*58),"#acf1ff80")
        for x in range(0,W,270):
            d.line((x,0,x,1560),"#ffffff4f",9)
    elif theme=="receipt":
        for x in range(0,W,10):
            d.rectangle((x,10,x+2+(x%7),96),ink)
        for x,y in ((9,827),(1010,947),(521,1093)):
            for j in range(6):
                d.rounded_rectangle((x-133,y-j*25,x+129,y+43-j*25),18,pop,ink,5)
    elif theme=="detective":
        pins=[(60,345),(1001,822),(757,678),(66,937),(952,360),(230,752)]
        d.line(pins,"#c13940",7)
        for x,y in pins:
            d.ellipse((x-14,y-17,x+14,y+16),ink)
        d.ellipse((722,615,1220,1113),"#ffffd652",ink,25)
        d.line((796,1044,568,1291),ink,64)
    elif theme=="cafe":
        for i in range(3):
            x=85+452*i
            d.line((x,0,x,664),ink,5)
            d.ellipse((x-52,689,x+52,793),PAPER)
            d.pieslice((x-122,601,x+122,841),180,360,ink)
        for y in range(1070,1510,62):
            d.line((0,y,W,y),"#ffeabc88",3)
    elif theme=="park":
        for i in range(3):
            d.ellipse((-350+i*451,831-i*53,773+i*451,1713),["#89c455","#51b889","#398a69"][i])
        for x,y in ((50,775),(1038,698),(528,1077)):
            d.rectangle((x-27,y,x+27,1461),"#94623d")
            for j in range(3):
                d.ellipse((x-215+j*90,y-163-77*(j%2),x+59+j*90,y+139),"#319775")
    elif theme=="creator":
        # A neon creator club: layered softboxes, floating vertical cards and a perspective runway.
        for r, alpha in [(760,"#ffffff13"),(560,"#ffffff1e"),(380,"#ffffff27")]:
            d.ellipse((540-r,590-r,540+r,590+r),alpha)
        for x,y,w,h,tone in [(52,548,174,250,"#6f50e8"),(844,585,174,250,"#17b8ac"),
                             (88,1024,163,224,"#e24f6a"),(828,1000,163,224,"#83a93b")]:
            d.rounded_rectangle((x+13,y+17,x+w+13,y+h+17),27,"#120b34aa")
            d.rounded_rectangle((x,y,x+w,y+h),27,tone,ink,4)
            d.rounded_rectangle((x+13,y+14,x+w-13,y+h-14),19,"#fffdf5")
            d.rounded_rectangle((x+21,y+64,x+w-21,y+h-57),12,"#201444")
            px=x+w/2
            d.polygon([(px-12,y+h*.5-15),(px-12,y+h*.5+15),(px+15,y+h*.5)],pop)
            d.ellipse((x+22,y+h-41,x+34,y+h-29),pop)
            d.rounded_rectangle((x+43,y+h-39,x+w-28,y+h-31),4,ink)
            d.ellipse((x+w-33,y+24,x+w-19,y+38),"#ff6a5c" if tone!="#e24f6a" else pop)
        # Soft 3D grid floor and glowing horizon.
        d.rectangle((0,757,1080,790),"#ffffff22")
        for i in range(-6,7):
            d.line((540+36*i,790,540+310*i,1515),"#ffffff24",3)
        for j,y in enumerate((842,914,1008,1130,1292,1490)):
            d.line((0,y,1080,y),"#ffffff22",3)
        for x in range(42,1080,96):
            d.rounded_rectangle((x,515+(x%3)*33,x+9,525+(x%3)*33),4,"#c9ff5e99")
    return im


def ticket(theme, prompt, label, rows, palette, reveal):
    ink, pop = palette[2:4]
    card = Image.new("RGBA",(922,458))
    d=ImageDraw.Draw(card)
    radius = {"notebook":8,"receipt":1,"arcade":5,"desk":22,"cinema":12,"newsroom":0}.get(theme,48)
    d.rounded_rectangle((8,12,913,455),radius,ink)
    d.rounded_rectangle((3,3,908,442),radius,PAPER,ink,5)
    if theme in ("postcard","receipt"):
        for x in range(46,888,32):
            d.line((x,109,x+15,109),ink,3)
        for x in (5,906):
            d.ellipse((x-13,95,x+13,123),ink)
    elif theme=="notebook":
        d.polygon([(336,1),(581,1),(578,33),(342,38)],"#ffcf54")
        for y in range(118,425,72):
            d.line((16,y,890,y),"#d1daf2",3)
    elif theme in ("desk","newsroom"):
        for x in (738,777,816):
            d.ellipse((x,45,x+25,70),ink)
    elif theme in ("arcade","confetti"):
        for x in range(44,870,48):
            d.rectangle((x,98,x+22,108),ink)
    elif theme=="cinema":
        for x in range(23,873,64):
            d.polygon([(x,6),(x+32,6),(x+19,21),(x-13,21)],ink)
    elif theme=="market":
        for x in range(40,865,68):
            d.rounded_rectangle((x,100,x+42,113),7,palette[4] if x%136==40 else palette[5])
    elif theme=="detective":
        d.ellipse((790,23,834,67),palette[4],ink,5)
    d.rounded_rectangle((40,25,109,92),21,ink)
    star(d,75,59,25,pop)
    labels = {"market":"RECIPE PROMPT", "desk":"MESSAGE TO AI", "arcade":"PLAYER INPUT",
              "cinema":"DIRECTOR'S PROMPT", "notebook":"PRACTICE PROMPT", "detective":"ASK FOR A CLUE",
              "receipt":"SHOPPING PROMPT","newsroom":"INTERVIEW PROMPT","creator":"THE MOVE"}
    text(d,(134,56),labels.get(theme,"TRY THIS PROMPT") if prompt else label.upper(),36,ink,579,820,"lm")
    if prompt:
        size = 63
        while True:
            f=font(size,720)
            lines=[""]
            for w in prompt.split():
                s=(lines[-1]+" "+w).strip()
                if f.getlength(s)>721:
                    lines.append(w)
                else:
                    lines[-1]=s
            if len(lines)<=4 or size<=30:
                break
            size-=2
        line_h=min(78,size+10)
        y=274-(len(lines)-1)*line_h/2
        count=0
        for line in lines:
            n=len(line.split())
            visible=" ".join(line.split()[:max(0,reveal-count)])
            if visible:
                d.text((56,y),visible,font=f,fill=ink,anchor="lm")
            if count < reveal <= count+n:
                x=56+f.getlength(visible)
                if reveal<len(prompt.split()):
                    d.rectangle((x+6,y-25,x+13,y+26),palette[4])
            y+=line_h
            count+=n
    else:
        for i,row in enumerate(rows[:reveal]):
            y=274+(i-(len(rows)-1)/2)*94
            if theme in ("receipt","market","notebook"):
                d.rounded_rectangle((55,y-32,120,y+33),9,pop,ink,4)
                d.line((67,y,84,y+17,116,y-24),ink,8)
            else:
                d.rounded_rectangle((48,y-35,133,y+35),19,pop)
                text(d,(90,y-3),f"0{i+1}",39,ink)
            text(d,(163,y-4),row,57,ink,685,780,"lm")
    return card


@lru_cache(maxsize=3)
def subtitle(tokens,active,ink,pop):
    f=fitted(" ".join(tokens),792,66,790)
    widths=[f.getlength(t) for t in tokens]
    w=int(sum(widths)+18*(len(tokens)-1))+72
    im=Image.new("RGBA",(w,115))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,w-1,114),31,ink)
    x=36
    for i,(s,n) in enumerate(zip(tokens,widths)):
        d.text((x,53),s,font=f,fill=pop if active==i else PAPER,anchor="lm")
        x+=n+18
    return im


class Stage:
    def __init__(self, name, theme, item, part, starts, seconds, mouth, chunks, total=5):
        self.theme,self.item,self.part=theme,item,part
        self.total=total
        self.times=starts+[seconds]
        self.chunks,self.mouth=chunks,mouth
        self.palette=THEMES[theme]
        if theme=="postcard":
            sky=["#67d5fc","#ffa981","#76c7ff","#eeb4fa","#a2c3e7"][part-1]
            self.palette=(sky,)+self.palette[1:]
        self.ink,self.pop=self.palette[2:4]
        self.bg=backdrop(theme,part,self.palette)
        self.g=Cast()
        d=ImageDraw.Draw(self.bg)
        d.rounded_rectangle((81,133,509,216),41,self.ink)
        star(d,130,174,26,self.pop)
        text(d,(166,171),name.upper(),38,PAPER,304,860,"lm")
        text(d,(943,168),f"PART  {part} / {total}",40,self.ink,315,900,"rm")
        step,width=(53,45) if total<=5 else (42,34)
        for i in range(total):
            d.rounded_rectangle((686+i*step,201,686+i*step+width,213),5,self.ink if i<part else PAPER)
        self.head=[]
        for i,line in enumerate(item["hook"].split("|")):
            if theme in ("arcade","cinema","newsroom","receipt","creator"):
                line=line.upper()
            im=Image.new("RGBA",(942,167))
            draw=ImageDraw.Draw(im)
            f=fitted(line,831,123 if i else 109,710 if theme in ("cafe","notebook","desk") else 910)
            fg=self.ink
            if i and theme in ("notebook","detective","cafe"):
                for j in range(3):
                    draw.line((30+j*12,76+j*19,894-j*15,57+j*21),self.pop,81)
            elif i and theme in ("cinema","arcade","newsroom","receipt","creator"):
                draw.rectangle((11,5,922,153),self.ink)
                fg=self.pop
            elif i:
                r=f.getlength(line)/2+38
                draw.rounded_rectangle((471-r,9,471+r,163),33,self.ink)
                draw.rounded_rectangle((466-r,0,466+r,152),33,self.pop,self.ink,4)
            draw.text((466,72),line,font=f,fill=fg,anchor="mm")
            tilt={"desk":0,"newsroom":0,"notebook":-3.2,"cafe":-2.5,"confetti":4.8,"arcade":0,
                  "detective":-3.5,"receipt":0,"cinema":0}.get(theme,2.8)
            self.head.append(im.rotate(tilt if i else 0,resample=Image.Resampling.BICUBIC,expand=True))
        self.last=None
        self.clouds=Image.new("RGBA",(341,136))
        for x,y,r in ((73,79,50),(136,61,60),(214,78,42),(252,94,31)):
            ImageDraw.Draw(self.clouds).ellipse((x-r,y-r,x+r,y+r),"#ffffffc0")
        ImageDraw.Draw(self.clouds).rounded_rectangle((42,78,300,129),25,"#ffffffc0")

    def frame(self,t):
        scene=max(i for i in range(4) if t>=self.times[i])
        local=t-self.times[scene]
        u=local/(self.times[scene+1]-self.times[scene])
        im=self.bg.copy()
        d=ImageDraw.Draw(im,"RGBA")
        if self.theme=="postcard":
            for x,y in ((-25,587),(1026,803)):
                stamp(im,self.clouds,x+89*sin(.45*t),y,.95)
            if self.part==5:
                for j in range(66):
                    x,y=(j*157-109*t)%1120,(j*259+637*t)%1370
                    d.line((x,y,x-6,y+21),"#ffffffa2",4)
        if self.theme=="confetti":
            for j in range(46):
                x,y=(j*175+sin(t*3+j)*48)%W,(j*237+334*t)%1480
                d.line((x,y,x+14*cos(j+t*7),y+22*sin(t*7+j)),[PAPER,self.ink,self.pop][j%3],10)
        if self.theme=="newsroom":
            for i in range(5):
                x=(192*i+157*t)%W
                d.line((x-117,618,x,618),self.pop,19)
        for i in range(9):
            x=(i*137+64)%1018
            y=570+74*sin(t*1.7+i)+i*52
            star(d,x,y,12+7*cos(5*t+i),PAPER)
        if scene in (0,3):
            if scene==0:
                for j,head in enumerate(self.head):
                    v=min(1,max(0,local*3.8-j*.34))
                    slide=0
                    if self.theme in ("desk","cinema","newsroom"):
                        slide=(1-ease(v))*(85 if j else -85)
                    stamp(im,head,522+slide,323+j*157+(1-v)*13,1-.09*cos(v*5)*exp(-4*v))
            else:
                text(d,(523,331),self.item["choice"],95,self.ink,890,900)
                line=("NEXT   /   " if self.part<self.total else f"{self.total} / {self.total}   •   ")+self.item["next"].upper()
                d.rounded_rectangle((126,427,917,531),31,self.pop,self.ink,4)
                text(d,(522,474),line,44,self.ink,735,850)
        else:
            prompt=self.item["prompt"] if scene==1 else ""
            n=len(prompt.split()) if prompt else len(self.item["rows"])
            count=min(n,1+int(u*n/(.62 if prompt else .51)))
            if self.last!=(scene,count):
                self.panel=ticket(self.theme,prompt,self.item["label"],self.item["rows"],self.palette,count)
                self.last=scene,count
            entry=1-ease(local/.37)
            x=523+entry*{"cinema":-690,"market":320,"notebook":-290,"newsroom":-886,"cafe":516}.get(self.theme,0)
            y=493-entry*{"arcade":-206,"receipt":426,"park":-330,"confetti":277}.get(self.theme,123)
            stamp(im,self.panel,x,y,1-.135*entry+.008*sin(3*local))
            if prompt and u>.67:
                v=ease((u-.67)*12)
                d.ellipse((816,604,895,683),self.ink)
                d.line((856,660,856,628),PAPER,7)
                d.line((839,642,856,624,873,642),PAPER,7)
                px=877+75*(1-v)
                py=658+87*(1-v)
                d.polygon([(px,py),(px+13,py+53),(px+24,py+34),(px+45,py+27)],PAPER,self.ink,4)
                if .74<u<.85:
                    r=48+286*(u-.74)
                    d.ellipse((856-r,644-r,856+r,644+r),outline=self.ink,width=4)
        volume=float(self.mouth[min(len(self.mouth)-1,int(t*30))]) if t*30<len(self.mouth) else 0.
        people=self.g.shot(t,scene,u,volume,self.palette[4:],self.part if self.theme=="postcard" else 0)
        im.paste(people,(0,549),people)
        d.rectangle((0,1489,1080,H),self.palette[1])
        for j in range(3):
            y=1708+j*91
            d.polygon([(x,y+41*sin(x*.008+j*.83+t*.68)) for x in range(0,W+16,16)]
                      +[(W,H),(0,H)],"#10163932")
        for j in range(7):
            star(d,78+j*147,1678+54*sin(j*14.6+t*.45),9+3*sin(t+j),"#ffffff35")
        for i in range(32):
            x=i*36
            d.ellipse((x-23,1461,x+23,1510),self.palette[1])
        # Horizontal progress rail, with a moving marker, above Instagram controls.
        d.rounded_rectangle((133,1555,907,1564),4,"#ffffff4d")
        pos=134+772*t/self.times[-1]
        d.rounded_rectangle((133,1555,max(142,pos),1564),4,self.pop)
        star(d,pos,1559,19,self.pop)
        for c in self.chunks:
            if c.start<=t<c.end:
                active=max((j for j,w in enumerate(c.words) if w.start<=t),default=0)
                stamp(im,subtitle(tuple(w.text for w in c.words),active,self.ink,self.pop),515,1405)
                break
        if getattr(self,"edit",None):
            from story_art import optics
            return optics(im,self.edit,scene,t,local,u,self.seed,panels=True)
        if scene and local<.26:
            # A short coloured wipe hides the cut between camera scales.
            v=local/.26
            if self.theme in ("postcard","desk","newsroom","park","creator"):
                x=1820*v-440
                d.polygon([(x,0),(x+220,0),(x-134,1920),(x-344,1920)],self.pop)
            elif self.theme in ("arcade","cinema","detective","cafe"):
                h=round((1-v)*590)
                d.rectangle((0,0,W,h),self.ink)
                d.rectangle((0,H-h,W,H),self.ink)
            else:
                y=round(2230*v-250)
                d.rectangle((0,y,W,y+195),self.pop)
        return im
