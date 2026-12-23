"""Jointed, resolution-independent puppets and small hand props for the anthology."""
from math import sin, cos, pi
from random import Random
from PIL import ImageColor

INK, MILK, YELLOW, RED = "#251933","#fff6de","#ffcf35","#f44345"
FABRIC = ("#ef4351","#148076","#f79227","#3570d2","#992d73","#ffb71c","#108bb2","#803db9")
SKIN = ("#ae5a37","#d88049","#eea465","#c4744b","#f4ba86","#975136")


def tint(color,factor):
    return tuple(max(0,min(255,round(x*factor))) for x in ImageColor.getrgb(color))


class Pen:
    def __init__(self,d,x=0,y=0,s=1,flip=1):
        self.d,self.x,self.y,self.s,self.flip = d,2*x,2*y,2*s,flip

    def pt(self,x,y):
        return self.x+x*self.s*self.flip,self.y+y*self.s

    def width(self,w):
        return max(1,round(w*self.s))

    def oval(self,x,y,a,b,c,edge=None,w=2):
        x,y=self.pt(x,y)
        a,b=a*self.s,b*self.s
        self.d.ellipse((x-a,y-b,x+a,y+b),c,edge,self.width(w))

    def box(self,x,y,a,b,r,c,edge=None,w=2):
        x,y=self.pt(x,y)
        a,b=a*self.s,b*self.s
        self.d.rounded_rectangle((x-a,y-b,x+a,y+b),r*self.s,c,edge,self.width(w))

    def poly(self,points,c,edge=None,w=2):
        self.d.polygon([self.pt(*p) for p in points],c,edge,self.width(w))

    def line(self,points,c,w=2):
        self.d.line([self.pt(*p) for p in points],c,self.width(w),joint="curve")

    def arm(self,pts,c,w):
        self.line(pts,c,w)
        for x,y in pts:
            self.oval(x,y,w/2,w/2,c)

    def curve(self,a,b,c,color,width=2):
        pts=[]
        for j in range(17):
            t=j/16
            pts.append(tuple((1-t)**2*x+2*t*(1-t)*y+t*t*z for x,y,z in zip(a,b,c)))
        self.line(pts,color,width)

    def sun(self,x,y,r,n,c,ratio=.52,angle=0,edge=None):
        points=[]
        for i in range(2*n):
            a=i*pi/n+angle
            v=r*(ratio if i%2 else 1)
            points.append((x+v*sin(a),y-v*cos(a)))
        self.poly(points,c,edge)


def eyes(p,x,y,mood,t,iris=1,blink=True):
    shut = blink and (t+.21)%3.2<.104
    for side in (-1,1):
        a = x+side*26
        if shut or mood=="laugh":
            p.curve((a-11,y+2),(a,y-10),(a+11,y+2),INK,4)
        else:
            h = 17 if mood=="shock" else 13
            p.oval(a,y,12,h,MILK,INK,1.25)
            p.oval(a+iris*3,y+1,8,h-2,INK)
            p.oval(a+iris*3-2,y-4,3,3,"white")
            p.oval(a+iris*3+1,y+5,1.5,1.5,"#d58954")
        r={"angry":-7,"sad":6}.get(mood,0)
        ey = y-(27 if mood=="shock" else 20)
        p.curve((a-side*11,ey-r),(a,ey-5),(a+side*10,ey+r),INK,4)


def smile(p,x,y,mood,mouth=0):
    if mood=="shock" or mouth>.18 or mood=="laugh":
        r = 10 if mood=="shock" else max(4,mouth*12,10 if mood=="laugh" else 0)
        p.oval(x,y+3,9 if mood=="shock" else 14,r,"#4c1731",INK,1.5)
        p.oval(x,y+3+r*.55,6,r*.36,"#ff797e")
    elif mood in ("sad","angry"):
        p.curve((x-11,y+3),(x,y-6),(x+11,y+3),INK,3)
    elif mood=="calm":
        p.line([(x-6,y),(x+7,y)],INK,3)
    else:
        p.curve((x-14,y-4),(x,y+11),(x+14,y-5),INK,3)


def person(d,role,x,y,k,t,mood="happy",action="stand",flip=1,seed=0,mouth=0,custom=False):
    """Face is the pivot. Legs follow the travel cycle, gaze leads the gesture."""
    rng=Random(seed)
    skin=rng.choice(SKIN)
    hair = "#e1d4be" if role in ("grandma","grandpa","dad") else rng.choice([INK,"#241626","#421c27","#462333"])
    cloth = {"runner":"#ffbf1e","rival":"#2b71db","baker":"#148479","groom":"#ffedb3",
             "grandma":"#954ea3","driver":"#c08a58","grandpa":"#79adbb","beanie":"#148998",
             "dad":"#ddeac5","bride":"#ea3046","specs":"#097273","braid":"#ffb824","girl":"#db4289"}.get(role,rng.choice(FABRIC))
    if custom:
        cloth=rng.choice(FABRIC)
        detail=rng.choice(("#edbb8b","#fff9d7","#8edada","#ffd525"))
    dark=tint(cloth,.65)
    shade=tint(skin,.78)
    small=role in ("boy","girl","beanie")
    cycle=t*14 if action=="run" else t*3
    bob=-abs(sin(cycle))*12 if action=="run" else sin(t*3+seed)*2.3
    if action=="jump":
        y-=abs(sin(t*5))*37
    p=Pen(d,x,y+k*bob,k,flip)
    length=189 if small else 232
    hem=135 if small else 150
    # Back layer: braids, veil, ponytail.
    if role in ("bride","woman","grandma","braid"):
        p.box(-15,42,66,102,48,RED if role=="bride" else hair,INK)
    if role in ("runner","rival","girl","braid"):
        for side in ((-1,1) if role=="girl" else (-1,)):
            for i in range(6):
                p.oval(side*(64+6*i+sin(cycle)*i),-30+16*i+sin(cycle)*i*2,23-i*2,23-i,hair)
            p.oval(side*67,-30,9,14,cloth)
    for j in (-1,1):
        stride=j*(sin(cycle)*49 if action=="run" else 5)
        ankle=(22*j+stride,length-bob-(max(0,cos(cycle)*j)*42 if action=="run" else 0))
        knee=(j*22+stride*.5+(24 if action=="run" else 0),hem+30)
        if action=="sit":
            knee=(j*45,hem+5)
            ankle=(j*72,hem+23)
        p.arm([(j*21,hem-5),knee,ankle],INK,25)
        p.arm([(j*21,hem-5),knee,ankle],skin if role in ("runner","rival") else "#354165",19)
        ax,ay=ankle
        p.box(ax+6,ay,20,10,8,cloth,INK,2)
        p.line([(ax-11,ay+6),(ax+24,ay+6)],MILK,4)
    w=53 if role in ("baker","grandma") else 43
    p.box(0,(hem+53)/2,w,(hem-53)/2,22,cloth,INK,3)
    p.box(-w+10,110,9,24,8,dark)
    p.line([(-w+5,hem-10),(w-5,hem-10)],dark,5)
    if custom:
        for n in range(3):
            if seed%2:
                p.line([(-w+8,99+n*12),(w-6,99+n*12)],detail,3)
            else:
                p.sun(-18+n*17,112,6,5,detail)
    p.poly([(-23,61),(3,96),(27,61)],MILK)
    if role=="baker":
        p.box(5,121,35,36,6,MILK)
        for i in (-21,28):
            p.line([(i,61),(i,111)],MILK,8)
        p.oval(6,118,16,10,"#cf7637")
        for i in (-5,4,13):
            p.line([(i,111),(i+4,117)],"#fff5ca",2)
    elif role in ("runner","rival"):
        p.box(6,110,19,15,2,MILK)
        for i in ([3,11] if role=="runner" else [6]):
            p.line([(i,102),(i,119)],INK,4)
    elif role in ("grandma","bride","braid","groom","beanie"):
        p.arm([(-35,70),(1,86),(36,69)],RED if role=="beanie" else dark,17)
        p.line([(-34,74),(1,90),(36,74)],YELLOW,3)
        p.line([(32,79),(-23,hem)],dark,15)
        p.line([(35,79),(-20,hem)],YELLOW,2)
    else:
        p.line([(4,90),(4,hem-4)],dark,2)
        for i in range(3):
            p.oval(8,94+i*17,2.7,2.7,MILK)
    for j in (-1,1):
        elbow=(j*(w+13),106)
        hand=(j*(w+16+3*sin(t*4)),hem-3)
        if action=="run":
            elbow=(j*w-25*j*sin(cycle),108)
            hand=(j*w-48*j*sin(cycle),100+26*j*cos(cycle))
        if action=="wave" and j==1 or action=="jump":
            elbow=(j*87,70)
            hand=(j*(98+16*sin(t*8)),20+5*sin(t*7))
        if action=="point" and j==1:
            elbow=(78,98)
            hand=(111+5*sin(cycle),77)
        p.arm([(j*(w-9),79),elbow,hand],INK,24)
        p.arm([(j*(w-9),79),elbow,hand],cloth,19)
        p.oval(*hand,13,13,skin,INK)
        if action=="point" and j==1:
            p.arm([hand,(hand[0]+20,hand[1]-7)],skin,8)
    # Forehead, rim light, cheek shadows.
    p=Pen(d,x+k*3*sin(t*2),y+k*(bob+3*sin(t*4)),k,flip)
    variant=rng.randrange(5)
    for j in (-1,1):
        p.oval(j*65,10,16,19,skin,INK,3)
        p.oval(j*66,10,8,10,shade)
    p.box(0,0,66,68,49,shade,INK,3)
    p.box(2,-4,62,65,48,skin)
    p.oval(0,-38,69,48,hair,INK,2)
    p.oval(7,-4,53,54,skin)
    if role=="grandpa":
        p.oval(6,-34,50,33,skin)
        p.oval(-51,-36,18,33,hair)
    elif role=="dad" or (role in ("man","boy","runner") and variant%2==0):
        for i in range(8):
            p.oval(-56+i*16,-48-15*sin(i*.48),19,18+5*cos(i*3),hair)
    else:
        p.oval(-26,-52,45,26,hair)
        p.oval(44,-52,25,27,hair)
        p.curve((-59,-5),(-47,-31),(16,-45),hair,8)
        p.curve((-46,-54),(-33,-66),(-5,-65),tint(hair,1.5),3)
    if role in ("woman","driver","grandma"):
        p.oval(-38,-78,33,33,hair,INK)
        p.oval(-58,-63,9,9,YELLOW)
    if role=="baker":
        p.box(0,-74,65,28,10,MILK,INK,3)
        for i in range(-1,2):
            p.oval(41*i,-105+abs(i)*9,36,36,MILK,INK,3)
        p.box(0,-90,60,17,9,MILK)
        p.line([(-59,-60),(54,-60)],"#dab798",4)
    if role in ("beanie","groom","driver","runner","rival") or (role=="boy" and variant in (1,2)):
        hat={"beanie":"#ff7634","groom":"#e33446","driver":"#60443b"}.get(role,cloth)
        if role not in ("runner","rival"):
            p.oval(-4,-58,70,47,hat,INK,3)
            p.oval(-29,-100,18,18,MILK if role=="beanie" else YELLOW,INK)
        p.box(0,-51,71,13,8,hat,INK,3)
        p.line([(-62,-46),(61,-46)],MILK,3)
        if role=="driver":
            p.box(29,-41,60,5,5,INK)
        if role=="groom":
            p.sun(20,-62,21,8,YELLOW)
            p.oval(20,-62,8,8,"#36c3a5")
    if role in ("grandma","bride","braid","driver"):
        p.oval(7,-25,4,4,RED)
        p.oval(-66,27,6,9,YELLOW)
    if custom and role in ("man","boy","woman","girl"):
        if variant==1:
            p.box(0,-53,72,13,9,cloth,INK)
            p.oval(-61,-51,12,14,detail)
        elif variant==2:
            p.oval(-61,-66,28,31,hair,INK)
            p.sun(-47,-56,18,6,detail)
        elif variant==4:
            for side in (-1,1):
                p.box(66*side,3,12,24,9,cloth,INK)
                p.oval(66*side,3,7,12,detail)
            p.curve((-74,1),(-11,-166),(72,1),cloth,7)
    for j in (-1,1):
        p.oval(6+j*41,24,10,5,tint(skin,.91))
    eyes(p,7,5,mood,t+seed%7)
    p.curve((9,13),(23,22),(7,22),shade,3)
    if role in ("grandma","grandpa","specs") or (role in ("woman","boy","man") and variant==3):
        for j in (-1,1):
            p.oval(7+j*28,6,22,23,None,INK,3)
        p.line([(1,6),(13,6)],INK,3)
    smile(p,7,39,mood,mouth)
    if role in ("baker","grandpa","groom","dad"):
        for j in (-1,1):
            p.curve((7,31),(7+j*21,44),(7+j*35,28),hair,10)
    if role=="dad":
        p.curve((-50,36),(0,103),(56,36),hair,14)
    if mood=="sad":
        p.oval(-27,23+(t*21)%25,3,6,"#8ddeff")


def pet(d,x,y,k,t,mood="happy",run=False,flip=1,monkey=False,color="#ed9432"):
    p=Pen(d,x,y,k,flip)
    fur="#8d432c" if monkey else color
    deep=tint(fur,.64)
    p.curve((-48,54),(-135,46),(-105,-10+25*sin(t*12)),deep,14)
    for j in range(4):
        a=-63+j*28
        r=sin(t*14+j*3.4) if run else 0
        p.arm([(a,68),(a+28*r,108-abs(r)*16)],deep if j%2 else fur,21)
        p.oval(a+28*r+3,108-abs(r)*16,14,9,MILK,INK)
    p.oval(-22,54,66 if not monkey else 45,42,fur,INK,3)
    p.oval(-5,62,28,32,"#ffdd9e")
    p.box(1,42,42,9,8,RED,INK)
    p.oval(7,54,7,9,YELLOW,INK)
    p=Pen(d,x,y+k*4*sin(t*5),k,flip)
    for j in (-1,1):
        if monkey:
            p.oval(63*j,-9,28,32,deep,INK,3)
            p.oval(63*j,-9,20,21,"#ffa46e")
        else:
            p.oval(j*52,-27,21,30,fur)
    p.box(0,-8,61,55,45,fur,INK,3)
    if monkey:
        for j in (-1,1):
            p.oval(23*j,-13,29,32,"#ffd29a")
        p.poly([(-25,-57),(-18,-80),(5,-64),(22,-74),(23,-53)],fur)
    else:
        p.oval(-53,-16+14*sin(t*7),22,38,INK)
        p.oval(53,-22+9*cos(t*8),16,29,deep)
        p.oval(-18,-5,21,25,"#ad5229")
    p.oval(6,22,36,27,"#ffe5bb",deep,1)
    eyes(p,4,-6,mood,t)
    p.oval(8,12,11,8,INK)
    p.oval(5,9,3,2,MILK)
    if not monkey and mood=="happy":
        p.box(9,34,8,11,7,"#fd6973",INK,2)
    smile(p,8,27,mood)


def prop(d,name,x,y,k=1,t=0,flip=1):
    p=Pen(d,x,y,k,flip)
    if name=="bun":
        p.oval(0,3,51,32,"#ae5120",INK,3)
        p.oval(0,-3,48,27,"#f39c36")
        p.oval(-4,-10,40,19,"#ffb94c")
        for a in (-23,-3,17):
            p.curve((a-5,-21),(a+6,-17),(a+9,-1),MILK,5)
        for a in range(11):
            p.oval(36*cos(a*4),sin(a*6)*10,2,1,"#ffdd82")
    elif name=="shoe":
        p.box(-16,0,38,24,12,"#c91a42",INK,3)
        p.oval(22,9,43,16,RED,INK)
        p.oval(-24,-16,27,9,INK,YELLOW,2)
        p.curve((25,11),(70,14),(61,-14),YELLOW,7)
        p.line([(-52,18),(44,18)],YELLOW,5)
        for i in range(5):
            p.sun(i*15-40,4,6,4,YELLOW)
    elif name=="banana":
        p.curve((-46,-22),(-8,73),(48,-17),INK,25)
        p.curve((-46,-22),(-8,73),(48,-17),YELLOW,19)
        p.line([(47,-12),(51,-31)],"#653525",6)
    elif name=="star":
        p.sun(0,0,55,5,"#fb9b24",edge=INK)
        p.sun(0,-2,46,5,"#ffe958")
        p.sun(-6,-4,26,5,"#fffbc4")
    elif name=="kite":
        p.curve((0,59),(14,88),(-29+sin(t*4)*18,127),MILK,2)
        for i in range(3):
            a=-i*7+sin(t*4)*i*3
            b=74+i*20
            p.poly([(a-10,b-7),(a+9,b+7),(a+9,b-7),(a-10,b+7)],"#40dba9")
        p.poly([(-48,0),(0,-52),(48,0),(0,61)],"#ff6a26",MILK,2)
        p.poly([(0,-51),(45,0),(0,58)],"#ffb323")
        p.line([(0,-51),(0,58)],MILK,2)
        p.curve((-47,0),(0,-20),(47,0),MILK,2)
    elif name in ("umbrella","blue"):
        shade,base=("#1350aa","#2ebcff") if name=="blue" else ("#af183b","#ff3749")
        p.line([(0,-56),(0,68)],INK,5)
        p.curve((0,67),(-6,86),(-18,64),INK,6)
        p.oval(0,-57,4,6,YELLOW)
        p.poly([(-96,0)]+[(a,-53*(1-(a/96)**2)**.62) for a in range(-96,97,4)],shade,INK,2)
        p.poly([(0,-53)]+[(a,-53*(1-(a/52)**2)**.7) for a in range(-52,53,2)],base)
        for i in (-72,-24,24,72):
            p.curve((i-24,0),(i,-13),(i+24,0),MILK,2)
    elif name=="cake":
        p.oval(0,32,76,12,MILK,INK)
        p.box(0,6,55,26,6,"#883c2c",INK)
        p.box(0,6,54,4,1,"#ffac9a")
        p.oval(0,-20,55,10,MILK)
        for a in range(-46,51,19):
            p.oval(a,-16,9,10,MILK)
            p.oval(a,-25,6,6,RED)
    elif name=="heart":
        p.oval(-19,-13,23,24,RED)
        p.oval(19,-13,23,24,RED)
        p.poly([(-39,-2),(39,-2),(0,41)],RED)
    elif name in ("letter","ticket","book"):
        p.box(0,0,61,35,5,MILK,INK,3)
        if name=="letter":
            p.line([(-60,-31),(0,7),(60,-31)],"#be774a",3)
            p.oval(0,6,8,8,RED)
        else:
            p.box(-46,0,11,31,3,RED)
            for i in range(4):
                p.line([(-25,-21+i*13),(45-i*6,-21+i*13)],INK,4)
    elif name=="flower":
        p.line([(0,0),(0,62)],"#126b48",5)
        for j in range(7):
            p.oval(22*sin(j*.898),22*cos(j*.898),13,13,RED)
        p.oval(0,0,16,16,YELLOW)
    elif name=="cup":
        p.oval(41,3,18,17,None,MILK,8)
        p.box(0,6,37,31,13,MILK,INK)
        p.oval(0,-19,36,9,"#a1532e",MILK,3)
        p.curve((4,-25),(-12,-48),(9,-62),MILK,3)
    elif name=="key":
        p.oval(-23,-12,19,19,None,YELLOW,10)
        p.line([(-5,-3),(43,32),(49,22)],YELLOW,10)
    elif name in ("bag","gift"):
        p.oval(0,-30,22,26,None,YELLOW,8)
        p.box(0,0,48,39,9,RED,INK)
        p.line([(0,-39),(0,39)],YELLOW,13)
        p.line([(-48,-8),(48,-8)],YELLOW,9)
    elif name in ("coin","medal","clock","ball"):
        p.oval(0,0,45,45,YELLOW,INK,3)
        p.oval(0,0,37,37,"#ff9828",MILK,2)
        if name=="clock":
            p.line([(0,-31),(0,0),(18,15)],INK,5)
        elif name=="ball":
            p.line([(0,-43),(0,43)],INK,4)
            p.line([(-43,0),(43,0)],INK,4)
        else:
            p.sun(0,0,28,5,MILK)
