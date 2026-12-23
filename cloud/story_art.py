"""Full-bleed sets, shot choreography and seven editing treatments."""
from math import cos, sin, pi, exp
from random import Random

from PIL import Image, ImageColor, ImageDraw
from purffle_shorts.studio3d import ease, fitted
from story_cast import Pen, person, pet, prop, INK, RED, MILK, YELLOW

PALETTES = {
    "street":("#235260","#ffb960","#ffdf91","#b15732"),
    "track":("#084d99","#39c9fe","#ffb134","#ea4331"),
    "snow":("#140f3a","#413579","#68b6d3","#e4ebff"),
    "wedding":("#651145","#fd4765","#ffb733","#9e2538"),
    "rain":("#130c3f","#572982","#e75191","#151740"),
    "roof":("#21104a","#de4171","#ffb251","#321856"),
    "bus":("#242538","#27717b","#ffca61","#713f31"),
    "park":("#114056","#2a9c9c","#ffebaf","#398261"),
}


def title(d,x,y,words,size,color,width,weight=850,stroke=0):
    d.text((x*2,y*2),words,anchor="mm",font=fitted(words,width*2,round(size*2),weight),
           fill=color,stroke_fill=INK,stroke_width=stroke)


def backdrop(place,seed):
    rng=Random(seed)
    strip=Image.new("RGB",(1,4))
    strip.putdata([ImageColor.getrgb(c) for c in PALETTES[place]])
    im=strip.resize((1080,1920),Image.Resampling.BILINEAR)
    d=ImageDraw.Draw(im,"RGBA")
    p=Pen(d)
    night=place in ("rain","snow")
    if place in ("street","roof","park","snow","rain","bus"):
        for j in range(8):
            p.oval(370,347,76+j*15,76+j*15,"#ffeabe10")
        p.oval(370,347,75,75,"#ffefd4" if night else "#fff1aa")
        for i in range(18):
            x,y = rng.randint(0,540),rng.randint(230,460)
            if night:
                p.sun(x,y,rng.randrange(2,7),4,MILK,.2)
            else:
                p.box(x,y,rng.randrange(22,71),rng.randrange(2,7),6,"#fff3cf50")
        for j in range(3):
            for x in range(-20,600,38+j*13):
                y=rng.randrange(367,510)+48*j
                base=("#765693","#503467","#31234c")[j] if night or place=="roof" else (
                    "#efa467","#d3774f","#995343")[j]
                p.box(x,y+170,31+j*9,170,1,base)
                if rng.random()<.6:
                    p.box(x+4,y-6,17,8,1,base)
                    p.line([(x,y-8),(x,y-38)],base,2)
                for h in range(5):
                    for a in (-13,5):
                        p.box(x+a,y+17+30*h,5,9,1,rng.choice(("#ffc677","#ef7779","#231c5166")))
        if place in ("street","snow","rain","park"):
            for j in range(2):
                p.poly([(-10+560*j,0),(140+270*j,0),(140+270*j,555),(-10+560*j,691)],
                       ("#723229" if not night else "#231939"))
                for i in range(3):
                    x=52+440*j
                    p.box(x,122+170*i,46,65,18,"#482537" if not night else "#114278",INK,6)
                    p.box(x,122+170*i,35,54,14,"#ffc754" if not night or i!=2 else "#515191")
                    p.line([(x,68+170*i),(x,177+170*i)],INK,6)
                    p.line([(x-38,122+170*i),(x+38,122+170*i)],INK,4)
            p.poly([(0,634),(180,536),(358,536),(540,634),(540,960),(0,960)],
                   "#cdcfe9" if place=="snow" else "#251e53" if night else "#e28c50")
            for j in range(120):
                x,y=rng.randint(0,540),rng.randint(567,966)
                p.box(x,y,rng.randint(10,50),rng.randint(1,5),2,
                      rng.choice(("#ffc79940","#fff6df35","#15162824","#ff366833")))
            if place=="street":
                for x in range(-22,565,58):
                    p.box(x,50,30,98,25,RED if x%116==36 else MILK,INK,2)
                    p.line([(x-27,111),(x+27,111)],"#81264140",4)
                p.poly([(0,150),(540,385),(540,486),(0,200)],"#ffe7a92d")
            if place=="rain":
                for x,col in [(18,"#02f6d5"),(498,"#ff3f98"),(376,"#ffda35")]:
                    for w in (26,18,12):
                        p.box(x,395,w,95,8,col+"23")
                    p.box(x,395,12,95,8,None,col,3)
                    for j in range(42):
                        p.box(x+rng.randint(-30,30),rng.randint(610,905),rng.randrange(7,55),2,2,col+"70")
            if place=="snow":
                for x in (25,114,425,511):
                    for j in range(3):
                        y=321+j*74+51*sin(x)
                        p.poly([(x,y),(x-65,y+156),(x+65,y+156)],"#06464c")
                        p.poly([(x,y),(x-49,y+111),(x+32,y+78)],"#d0eeff")
                        for a in range(7):
                            p.oval(x+rng.randrange(-35,35),y+rng.randrange(79,152),4,4,
                                   rng.choice((YELLOW,RED,MILK)))
            if place=="park":
                p.box(270,724,320,174,30,"#368551")
                for j in (0,1):
                    x=j*508+16
                    p.line([(x,405),(x,700)],"#583538",27)
                    for i in range(30):
                        p.oval(x+rng.randint(-110,110),rng.randint(234,495),54,51,
                               rng.choice(("#54a75b","#207565","#75ad4c")))
        if place=="roof":
            for j in range(3):
                p.poly([(x,543+65*j+47*sin(x/106+j*2)) for x in range(-3,550,6)]+[(550,955),(0,955)],
                       ["#764073","#492455","#321943"][j],"#ffad7c",2)
            for x in (0,540):
                p.box(x,847,217,158,8,"#291f47","#f08467",5)
                for a in range(5):
                    p.box(x+(-1 if x else 1)*(22+a*44),796,11,34,11,"#fc8e4f")
        if place=="bus":
            p.box(270,74,326,198,0,"#134854")
            for y in (55,114,176,248):
                p.line([(0,y),(540,y)],"#ffe9b32f",5)
            p.box(270,522,300,17,0,"#176575",INK,4)
            p.box(270,765,310,230,1,"#284054")
            p.poly([(219,534),(321,534),(472,960),(64,960)],"#985637")
            for side in (-1,1):
                for j in range(4):
                    x=270+side*(102+j*44)
                    y=556+24*j*j
                    p.box(x,y,52+j*27,55+j*27,18,"#0f424b","#faae3e",4)
                    p.box(x,y-5,43+j*27,37+j*27,18,"#297783")
                p.line([(270+side*173,55),(270+side*173,831)],"#bd8343",14)
                p.line([(270+side*173,55),(270+side*173,831)],"#ffe496",5)
    elif place=="track":
        for i in range(39):
            a=i*.164
            p.poly([(270,560),(270+sin(a)*890,560+cos(a)*890),
                    (270+sin(a+.073)*890,560+cos(a+.073)*890)],"#d2fbff30")
        p.box(270,528,310,110,3,"#16428c",INK,6)
        for i in range(500):
            p.oval(rng.randrange(540),rng.randrange(430,587),6,7,rng.choice((RED,MILK,YELLOW,"#0b2861")))
        p.box(270,779,305,191,1,"#e94c32")
        for i in range(7):
            y=596+11*i*i
            p.line([(0,y),(540,y)],MILK,4)
        p.poly([(393,591),(410,591),(505,959),(463,959)],MILK)
        for x in range(0,580,13):
            for y in range(0,420,13):
                p.oval(x,y,3,3,"#1511352a")
    else:
        for x in range(0,541,30):
            p.box(x,360,15,380,0,("#ff485142" if x%60 else "#71204151"))
        p.box(270,815,325,146,2,"#912243")
        for j in range(5):
            p.oval(270,529,235-14*j,300-12*j,["#7c2147",YELLOW,"#ff811a",YELLOW,"#b93658"][j])
        for x in (43,497):
            p.box(x,494,22,226,5,"#fa9324","#ffe4a6",4)
            for y in range(283,696,18):
                p.oval(x+13*sin(y*.03),y,12,12,rng.choice((YELLOW,"#ff8921",RED)))
        for j in range(3):
            for i in range(33):
                p.oval(i*17,72+j*44+130*sin(i*pi/32),10,10,rng.choice((YELLOW,"#ff8529",MILK)))
        for j in range(200):
            p.oval(rng.randrange(540),rng.randrange(675,949),6,3,rng.choice((YELLOW,RED,"#ff8861")))
    # Soft top falloff keeps the narration legible over the scenery.
    for a in range(0,344,4):
        p.box(270,a,274,2,0,(16,12,41,int(139*(1-a/344))))
    return im


def blocking(d,film,i,u,t,seed):
    p=Pen(d)
    v=ease(u)
    def actor(role,x,y,s,face="happy",act="stand",flip=1):
        p.oval(x,y+s*(180 if act=="sit" else 201 if role in ("girl","beanie") else 241),s*86,s*14,"#19102a50")
        person(d,role,x,y,s,t,face,act,flip,seed+sum(map(ord,role)))
    def dog(x,y,s,run=False,food=False,flip=1,fur="#ed9432"):
        p.oval(x-s*9,y+113*s,96*s,13*s,"#190e2c50")
        y-=s*abs(sin(t*14))*10 if run else 0
        pet(d,x,y,s,t,"happy",run,flip,color=fur)
        if food:
            prop(d,"bun",x+flip*10*s,y+35*s,.69*s)
    def show(name,x,y,k):
        prop(d,name,x,y,k,t)
    if film==0:
        if i==0:
            p.box(270,807,300,194,1,"#9a492c",INK,5)
            for x in (64,270,476):
                show("bun",x,570,1.87)
            if u<.54:
                dog(270,718-289*ease(u*3),1.84)
                show("bun",270,570,1.87)
            else:
                dog(270+380*ease((u-.54)*2.2),430,1.84,True,True)
        elif i==1:
            actor("baker",209,510,1.94,"shock" if u<.35 else "angry","point")
            title(d,426,361,"!",93,YELLOW,84,950,6)
        elif i==2:
            actor("baker",56+110*v,407,1.03,"angry","run")
            dog(300+138*v,554,1.16,True,True)
        elif i==3:
            dog(150+120*v,493,2,True,True)
        elif i==4:
            dog(142,442,1.23,False,u<.25)
            for j,fur in enumerate(("#c87b42","#eeae5b","#e3c7ac")):
                dog(92+164*j,640-22*abs(sin(t*6+j)),.82,False,False,-1,fur)
            if u>=.25:
                show("bun",153+100*v,483+93*v,.94)
        else:
            actor("baker",257,454,1.26,"happy","wave")
            dog(100,643,.79)
            for j in range(3):
                dog(221+105*j,689,.55,False,False,-1)
            if i==6:
                p.box(270,557,240,43,24,"#964526",INK,3)
                for j in range(4):
                    show("bun",91+120*j,538-26*sin(pi*ease(u*5-j*.5)),1.09)
    elif film==1:
        if i in (0,1):
            actor("rival",108+50*v,428+(120*v if i else 0),1,"shock" if i else "angry","run" if not i or u<.3 else "sit")
            actor("runner",264+116*v,415,1.23,"angry","run")
        elif i==2:
            actor("rival",265,529,1.6,"sad","sit")
            p.sun(414,674,39,9,YELLOW,.42,t)
        elif i==3:
            actor("runner",241,512,2.18,"shock","stand",-1)
            title(d,267,772,"RUN!",82,YELLOW,360,970,9)
        elif i==4:
            actor("runner",435-339*v,409,1.26,"angry","run",-1)
        else:
            for j,name in enumerate(("rival","runner")):
                actor(name,130+231*j+(37*v if i==6 else 0),441+(77*(1-v) if i==5 and j==0 else 0),
                      1.08,"happy" if i==6 or u>.55 else "sad","sit" if i==5 and j==0 and u<.23 else "point",1 if j==0 else -1)
            if i==6:
                for j in range(13):
                    p.sun(j*45,339+48*cos(t*4+j),13,4,MILK,.27,t)
    elif film==2:
        if i==0:
            for j in range(3):
                p.poly([(270,383+j*119),(25,740+j*120),(515,740+j*120)],"#05605a",INK,4)
                for a in range(6):
                    p.oval(132+a*55,639+j*125+24*sin(a),12,12,RED if a%2 else YELLOW)
            show("star",270+353*ease(u*2-1),355+125*v,1.35)
        elif i==1:
            actor("beanie",140+160*v,435,1.46,"calm","run")
            show("star",205+160*v,570,1.14)
        elif i in (2,3):
            p.box(270,570,202,219,31,"#221635","#aa6871",12)
            actor("grandma",267,524,1.18 if i==2 else 1.84,"sad")
            p.box(270,877,274,110,1,"#597197")
            p.box(270,770,229,21,6,MILK,"#387dc1",4)
        elif i==5:
            actor("grandma",277,503,1.94,"happy","point",-1)
            show("star",135,688,.92)
        else:
            actor("beanie",121,498,1.06,"happy","point")
            actor("grandma",389,455,1.04,"happy","point",-1)
            if i==4:
                show("star",183+108*v,565,1.16)
            else:
                show("star",274,340,.96)
                show("cake",255,616,1.56)
    elif film==3:
        if i==0:
            p.box(245,614,208,58,41,RED,YELLOW,6)
            show("shoe",240+367*ease(u*2-1),510-209*v,2.42)
        elif i==1:
            actor("groom",128,470,1.34,"shock","wave")
            actor("bride",399,477,1.22,"laugh","point",-1)
        elif i==2:
            actor("groom",214,570,1.7,"shock")
            show("flower",363-64*v,312+361*v,.89)
        elif i==3:
            pet(d,253,441,1.93,t,"laugh",monkey=True)
            show("shoe",278,597,1.56)
        else:
            actor("groom",147,560,1.18,"happy" if i==5 else "shock","point")
            p.box(421,511,122,15,12,"#85342f",YELLOW,3)
            pet(d,395,383+12*sin(t*5),1.08,t,"happy",monkey=True)
            if i==4:
                title(d,152,337,"500?" if u<.52 else "1,000?",62,YELLOW,222,940,5)
                show("shoe",401,477,1)
                show("coin",286,655,.71)
            else:
                show("banana",270+132*v,634-158*v,.88)
                show("shoe",390-142*v if i==5 else 236,502+149*v if i==5 else 666,.92)
                if i==6:
                    show("shoe",395,448,.93)
    elif film==4:
        if i==0:
            actor("specs",266,501,1.6,"sad")
        elif i in (1,2):
            actor("specs",379,452,1.1,"happy","stand",-1)
            actor("braid",60+105*v if i==1 else 161,467,1.08,"happy","point")
            show("umbrella",145+113*v if i==1 else 254,363,2.24)
            if i==2:
                show("bag",435,626,.75)
                show("blue",390,618+165*v,.52)
        elif i==3:
            show("blue",272,580,2.32*ease(u*3)+.3)
        elif i==4:
            show("umbrella",218,302,2.93)
            actor("braid",256,525,2.04,"angry")
        elif i==5:
            show("blue",314,307,2.9)
            actor("specs",268,530,1.99,"happy","wave",-1)
        else:
            show("umbrella",124,367,1.39)
            show("blue",401,369,1.39)
            actor("braid",145,480,1,"happy","point")
            actor("specs",399,485,1,"happy","point",-1)
            show("cup",249,581,.71)
            show("heart",261,455-48*v,.42+.06*sin(t*4))
    elif film==5:
        if i in (0,3):
            actor("girl",178,548,1.26,"sad" if i==3 else "shock","point")
            if i==0:
                p.line([(313,653),(339,522)],MILK,2)
                show("kite",337+240*v,393-95*v,1.07)
        elif i in (1,5):
            show("kite",56+410*u,503+96*sin(t*2.5) if i==1 else 640-283*v,1.26)
        elif i in (2,4):
            actor("grandpa",339,524,1.27,"angry" if i==2 else "happy","point",-1)
            show("kite",90+40*v,440+129*v,1.09)
            if i==4:
                p.line([(122,601),(221,625)],MILK,2)
                p.box(220,634,31,19,5,"#ff8244",INK,3)
                for j in range(5):
                    p.line([(202+8*j,618),(202+8*j,651)],MILK,4)
        else:
            actor("grandpa",420,507,.79,"happy","wave",-1)
            actor("girl",111,533,.8,"happy","jump")
            p.line([(371,583),(264+69*sin(t*2),358)],MILK,2)
            show("kite",264+69*sin(t*2),353,.82)
    elif film==6:
        if i==0:
            actor("driver",157,593,1.04,"sad")
        elif i in (1,4):
            actor("driver",260,496,1.8,"sad" if i==1 else "shock")
            p.oval(260+5*sin(t*30),751,149,112,None,INK,25)
            for x in (121,400):
                p.oval(x,713+3*cos(t*36),24,23,"#e8945e",INK)
        elif i==2:
            show("ticket",267,531,1.6+v)
            p.arm([(522,886),(390,604)],"#ab6143",89)
        elif i==3:
            p.box(270,407,232,127,27,"#323349",INK,8)
            actor("dad",276,419,1.08,"happy")
            p.box(270,690,180,80,2,"#284054")
            p.box(270,593,244,67,6,"#226875",INK,5)
            actor("driver",363,717,1.04,"shock")
        elif i==5:
            actor("dad",264,521,1.96,"happy","wave")
        else:
            actor("dad",392,437,1.0,"happy","wave",-1)
            actor("driver",139,572,1.39,"happy")
            show("ticket",308,661,.88)
            show("heart",276,427-37*v,.5+.07*cos(t*5))


def scene(item,d,i,u,t,volume):
    _,_,place,actor,mood,obj,action=item["shots"][i]
    p=Pen(d)
    if actor!="prop":
        for j,role in enumerate(item["roles"]):
            if actor not in ("both","ab"[j]):
                continue
            x=139+254*j if actor=="both" else 251
            if action=="run":
                x+=(u-.5)*(98 if actor=="both" else 215)*(1-2*j)
            k=1.14 if actor=="both" else 1.46+(.42 if i%3==1 else 0)
            y=451 if k<1.8 else 517
            p.oval(x,y+242*k,85*k,14*k,"#190c2850")
            person(d,role,x,y,k,t,mood,action,1-2*j,item["seed"]+j*885,
                   volume if item.get("dialogue") and actor=="ab"[j] else 0,custom=True)
    if obj!="none":
        close=actor=="prop"
        s=(2.08 if close else 1.03)*(.88+.12*ease(u*5))
        prop(d,obj,262, (486 if close else 624)+12*sin(t*4),s,t)


def captions(d,chunk,t,edit):
    words=chunk.words
    active=max((i for i,w in enumerate(words) if t>=w.start),default=0)
    groups=[]
    for j,word in enumerate(words):
        if not groups or len(groups[-1])>=4 or len(" ".join(words[k].text for k in groups[-1]))+len(word.text)>20:
            groups.append([])
        groups[-1].append(j)
    if len(groups)>1 and len(groups[-1])==1 and len(groups[-2])>2:
        groups[-1].insert(0,groups[-2].pop())
    group=next(g for g in groups if active in g)
    tokens=[words[j].text for j in group]
    loud=edit in ("comic","masala")
    if loud:
        tokens=[w.upper() for w in tokens]
    face=fitted(" ".join(tokens),851,88 if loud else 78,940 if loud else 785)
    widths=[face.getlength(w) for w in tokens]
    gap=face.getlength(" ")
    span=sum(widths)+gap*(len(tokens)-1)
    x=513-span/2
    y=390 if edit!="comic" else 354
    accent={"neon":"#68fff1","paper":"#ffbd63","snow":"#ffe392","retro":"#ffeeac"}.get(edit,YELLOW)
    if loud or edit=="retro":
        d.rounded_rectangle((x-25,y-60,x+span+25,y+64),12,INK)
    for j,word,w in zip(group,tokens,widths):
        hop=round(13*exp(-max(0,t-words[j].start)*12)) if j==active else 0
        d.text((x,y-hop),word,font=face,anchor="lm",fill=accent if j==active else "white",
               stroke_width=3 if loud else 5,stroke_fill=INK)
        x+=w+gap


def optics(im,edit,i,t,local,u,seed,panels=False):
    # The scene moves on a different cadence in each cut. Keep captions screen-locked.
    if edit=="comic":
        zoom=1+.22*exp(-local*7)+.1*(u>.61)
    elif edit=="masala":
        zoom=1+.14*ease(16*(u-.45))+.16*exp(-local*6)
    elif edit=="snow":
        zoom=1+.03*int(u*4)
    elif edit=="retro":
        zoom=1.025+.09*ease(u)
    else:
        zoom=1.03+.13*ease(u if (i+seed)%2 else 1-u)
    if panels:
        zoom=1+(zoom-1)*.22
    w,h=1080/zoom,1920/zoom
    x=(1080-w)*(.49+.20*sin(t*.9))
    y=(1920-h)*.55
    im=im.resize(im.size,Image.Resampling.BILINEAR,box=(x,y,x+w,y+h))
    d=ImageDraw.Draw(im,"RGBA")
    p=Pen(d)
    if edit=="retro":
        for a in (10,530):
            p.box(a,480,12,486,0,INK)
            for b in range(20):
                p.box(a,((b*53+int(t*12)*3)%1010)-33,5,11,2,"#ffdfa9")
        for j in range(48):
            p.oval((j*827+int(t*19)*167)%540,(j*721+int(t*14)*103)%960,1,1,"#fffaf085")
        if local<.13 and i:
            p.box(270,480,270,490*(1-local/.13),2,INK)
    if edit=="comic":
        for j in range(51):
            a=j*2.4
            r=(292 if panels else 200)+65*cos(j+12*t)
            p.poly([(271+sin(a)*r,530+cos(a)*r*1.5),(271+sin(a)*700,530+cos(a)*700),
                    (271+sin(a+.028)*700,530+cos(a+.028)*700)],"#fff9d779" if j%3 else "#2316339f")
        if i and local<.13:
            x=900*local/.13-234
            p.poly([(x-131,0),(x+50,0),(x+211,960),(x,960)],YELLOW)
    if edit=="neon":
        for j in range(161):
            x=(j*397-621*t)%610-35
            y=(j*673+t*(1248+j%4*141))%1020-66
            p.line([(x,y),(x-9,y+26)],"#bcf5ff62",1)
        for j in range(14):
            x=(j*313+int(t)*30)%590
            y=716+j*17
            p.oval(x,y,18+12*sin(t*6+j),5,None,"#97e7f956",1)
        if i and local<.34:
            x=860*local/.34-157
            for j in range(21):
                p.box(x,480,j*7+1,480,1,"#75fffd12")
    if edit in ("snow","masala","cinema"):
        for j in range(85):
            x=(j*341+26*sin(t*1.3+j))%540
            speed={"snow":52,"cinema":-29,"masala":183}[edit]
            y=(j*743+t*speed*(.5+.32*(j%5)))%960
            if edit=="masala":
                p.box(x,y,2+2*abs(cos(j+t*7)),4,1,(YELLOW,"#f67f79",MILK)[j%3])
            elif edit=="snow":
                p.oval(x,y,1+j%4,1+j%4,"#fffdf8bb")
            else:
                p.oval(x,y,1+j%2,1+j%2,"#ffdd8170")
        if edit=="cinema" and i and local<.31:
            r=620*ease(local/.31)
            for j in range(48):
                a,b=j*pi/24,(j+1)*pi/24
                p.poly([(270+sin(q)*s,470+cos(q)*s) for q,s in ((a,r),(b,r),(b,750),(a,750))],INK)
        if edit=="snow" and i and local<.3:
            p.box(270,480,270,480,1,(255,246,218,int(192*(1-local/.3))))
    if edit=="paper":
        for j in range(13):
            x=(j*321+t*95)%620-40
            y=692+j*21+13*sin(t*2+j)
            p.poly([(x,y),(x+30,y-12),(x+12,y+3)],"#ffdf9999")
        if i and local<.32:
            x=870*ease(local/.32)-327
            p.poly([(x,0),(x+167,0),(x+311,960),(x+110,960)],MILK)
    return im


class Director:
    def __init__(self,item,times,chunks,mouth):
        self.item,self.times,self.chunks,self.mouth=item,times,chunks,mouth
        self.place=self.bg=None

    def frame(self,t):
        item=self.item
        i=max(k for k,start in enumerate(self.times[:-1]) if t>=start)
        local=t-self.times[i]
        u=local/(self.times[i+1]-self.times[i])
        edit=item["edit"]
        film=item.get("film")
        place=("street","track","snow","wedding","rain","roof","bus")[film] if film is not None else item["shots"][i][2]
        if place!=self.place:
            self.bg=backdrop(place,item["seed"])
            self.place=place
        im=self.bg.copy()
        d=ImageDraw.Draw(im,"RGBA")
        clock=int(t*10)/10 if edit in ("snow","paper") else t
        if film is None:
            scene(item,d,i,u,clock,float(self.mouth[min(round(t*30),len(self.mouth)-1)]))
        else:
            blocking(d,film,i,u,clock,item["seed"])
        im=optics(im,edit,i,clock,local,u,item["seed"])
        d=ImageDraw.Draw(im)
        captions(d,self.chunks[i],t,edit)
        if i==len(self.chunks)-1 and self.times[-1]-t<2.22:
            p=Pen(d)
            y=(311 if film==0 else 713)+23*(1-ease((2.22-self.times[-1]+t)*4))
            p.box(244,y,205,32,27,INK,YELLOW,2)
            title(d,244,y,item["ask"],27,MILK,376)
        return im

    def close(self):
        self.bg=None
