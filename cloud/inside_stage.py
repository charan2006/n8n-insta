"""Seven hand-built sound demonstrations in the cel-shaded music-box studio."""
from bisect import bisect_right
from math import sin, cos, pi, tau, exp, acos, atan2
import random
import numpy as np
from PIL import ImageDraw
from musicbox_stage import (Bench, caption, pose, ease, W, H, GOLD, LIGHT, HONEY,
                            RED, TEAL, DEEP, SILVER, IRON, DARK, MINT)


class Studio(Bench):
    def __init__(self, data, events, low):
        self.data = data
        self.events = events
        self.starts = data["times"]
        self.size = (540, 960) if low else (W, H)
        super().__init__()

    def rod(self, start, end, radius, color, mat=1):
        a, b = np.array(start), np.array(end)
        x, y, z = b-a
        length = np.linalg.norm(b-a)
        if length > .0001:
            self.disc(pose(), (a+b)*.5, radius, length, color, mat,
                      ry=acos(np.clip(z/length,-1,1)), rz=atan2(y,x))

    def garden(self):
        scene = self.data["scene"]
        rng = random.Random(829+self.data["index"])
        root = pose()
        self.root = root
        # Raised sets leave the foreground free for both overheads and low angles.
        if scene == 0:
            for j in range(-17,18):
                x = 2.1*j
                h = rng.uniform(-2,1.8)
                self.box(root,(x,h-5,-18),(9,9,7),rng.choice(("#567e94","#759eaa","#67928d")), .5,4,rz=.77)
                self.box(root,(x,h-1.2,-17.8),(3.83,3.83,7.25),"#fafffa",.14,0,rz=.77)
                self.ball(root,(x,-4.2,-9),(3.5,3.7,3.6),rng.choice(("#639652","#538259","#5d9070")),4)
                self.ball(root,(x,4+sin(j*2),-24),(2.7,.64,1.2),"#fff9e8",0)
            for j in range(-12,13):
                self.box(root,(j*.82,-1.16,-4),(.13,4,.14),"#97523c",.025,2)
                self.box(root,(j*.82,-1.12,0),(.81,.15,15),"#bc8053",.024,2)
            self.box(root,(0,.89,-4),(24,.26,.47),"#b35232",.055,3)
            for x in (-3.83,3.83):
                self.box(root,(x,3.6,-2.6),(.44,10,.44),"#ab5b36",.04,2)
                for y in (.98,1.21,5.6):
                    self.box(root,(x,y,-2.6),(.51,.13,.51),GOLD)
                for j in range(30):
                    self.ball(root,(x+rng.uniform(-1.02,1.02),rng.uniform(.53,1.44),-3+rng.random()*.8),
                              (.39,.15,.14),rng.choice(("#4b883d","#85b643","#ec7667")),4,rz=j)
            # Strings of painted prayer flags.
            for j in range(-15,16):
                x = .67*j
                self.box(root,(x,4.25+.042*x*x,-5.35),(.623,.95,.016),
                         ("#da6250","#f6b843","#217b8f","#a5b858","#f0dbb2")[j%5],.01,0,rz=.084*x)
                self.box(root,(x,4.73+.042*x*x,-5.35),(.74,.037,.045),DEEP,.01,0,rz=.084*x)
        else:
            self.set_dressing(scene, rng)

    def set_dressing(self, scene, rng):
        root = self.root
        woods = ("#aaa58e","#708c8c","#975039","#9d6552","#905d87","#916449","#e3ac6d")
        for j in range(-11,12):
            self.box(root,(j*1.27,-.13,0),(1.252,.24,22),woods[scene],.024,2)
        if scene in (1,2,3,5):
            shade = [None,"#e8ae65","#724738","#24676c",None,"#ebc19b"][scene]
            self.box(root,(0,4,-6.5),(50,16,.2),shade,.02,3)
            for j in range(-12,13):
                self.box(root,(j*1.64,1,-6.28),(.092,5,.15),woods[scene],.01,3)
            self.box(root,(0,3.55,-6.25),(42,.21,.26),woods[scene],.03,3)
        if scene == 1:
            for x in (-3.75,3.75):
                hub = pose(x,2.43,-4.25)
                self.ring(hub,(0,0,0),2.21,.189,DARK,0)
                self.ring(hub,(0,0,0),2.01,.086,SILVER)
                self.disc(hub,(0,0,0),.24,.47,RED)
                for j in range(10):
                    self.box(hub,(0,0,0),(4,.025,.025),SILVER,.005,rz=j*pi/10)
            for j in range(8):
                x = (j-3.5)*.45
                self.ring(root,(x,3.25,-5.79),.13,.046,SILVER)
                self.box(root,(x,2.6,-5.79),(.11,1.2,.11),IRON)
                self.box(root,(x,2.22,-5.79),(.19,.68,.19),RED if j%2 else DEEP)
        if scene==2:
            self.box(root,(0,2.37,-5.91),(6.17,4.64,.14),"#254465",.023,0)
            for j in range(80):
                self.ball(root,(rng.uniform(-3,3),rng.uniform(.12,4.64),-5.81),rng.uniform(.021,.071),"#fffef9",5)
            for x in (-3,0,3):
                self.box(root,(x,2.39,-5.76),(.12,4.82,.13),LIGHT,.01,2)
            self.box(root,(0,2.37,-5.76),(6,.14,.13),LIGHT,.02,3)
            for x in (-3.62,3.62):
                for j in range(6):
                    self.ball(root,(x,.56+.61*j,-3.56),(1.64-j*.24,.85,1.16-.15*j),"#276647",4)
                    for k in range(5):
                        a = pi*k/5+.19
                        self.ball(root,(x+(1.57-j*.246)*cos(a),.53+.61*j,-3.54+(1.14-.15*j)*sin(a)),
                                  .14, [GOLD,"#f45141",LIGHT][(k+j)%3])
                self.star((x,4.39,-3.56))
            for j in range(-8,9):
                self.ball(root,(j*.59,3.48+.021*j*j,-3.68),.088,"#ffdc6a" if j%2 else "#ff7660",5)
        if scene==3:
            for x in (-3.62,3.62):
                self.box(root,(x,2.26,-3.62),(2.56,4.57,1.51),"#6d3928",.1,3)
                for y,r in [(1.41,1.02),(3.39,.66)]:
                    for dz,scale,c in [(0,1,DEEP),(.04,.9,IRON),(.07,.8,DARK),(.11,.36,GOLD)]:
                        self.disc(root,(x,y,-2.83+dz),r*scale,.11,c)
            for j in range(-2,3):
                for k in (1.3,3.99):
                    self.disc(root,(j*2.66,k,-6),1.237,.05,DARK)
                    self.disc(root,(j*2.66,k,-5.94),.44,.081,rng.choice([TEAL,GOLD,RED]))
        if scene == 4:
            for j in range(-18,19):
                h = rng.uniform(1.6,6.53)
                self.box(root,(j*1.59,h/2-1,-10.1),(1.581,h,1.95),rng.choice(["#594777","#705185","#374671"]),mat=0)
                for k in range(int(h/.64)):
                    for dx in (-.37,.37):
                        self.box(root,(j*1.59+dx,k*.64-.7,-9.091),(.4,.4,.05),rng.choice([LIGHT,"#e78e87",DEEP]),mat=5)
            for j in range(-18,19):
                self.ball(root,(j*.57,4.37+.014*j*j,-5),.126,["#ff7775",LIGHT,MINT][j%3],5)
                self.rod((j*.57,4.49+.014*j*j,-5),((j+1)*.57,4.49+.014*(j+1)**2,-5),.025,DARK)
            self.box(root,(0,.31,-5),(24,.61,.34),"#553e68")
        if scene==5:
            self.box(root,(0,1.2,-4.5),(11,2.4,1.25),DARK,.081,3)
            for j in range(27):
                self.box(root,((j-13)*.394,2.42,-3.87),(.386,.21,1.61),"#fff8e3",.021,0)
                if j%7 not in (2,6):
                    self.box(root,((j-12.5)*.394,2.6,-4.23),(.22,.24,.91),DARK)
            for j in (-1,1):
                book = pose(j*.87,3.72,-4.48,rx=-.2,ry=-.13*j)
                self.box(book,(0,0,0),(1.75,2.23,.11),"#fff1cc",mat=0)
                for k in range(3):
                    for m in range(5):
                        self.box(book,(0,k*.62-.84+m*.077,.067),(1.51,.018,.017),DARK)
                    for m in range(5):
                        self.ball(book,(m*.29-.55,k*.62-.74+rng.random()*.26,.07),(.08,.063,.02),DARK)
        if scene==6:
            self.box(root,(0,-.31,-14),(60,.35,23),"#36aeb4",mat=4)
            for j in range(-8,9):
                self.box(root,(j*1.44,.41,-4.96),(.175,1.46,.175),"#f6dec3",.03,2)
                self.box(root,(j*1.44,1.11,-4.96),(1.51,.17,.21),LIGHT,.021,3)
            for x in (-4.7,4.7):
                self.rod((x,0,-4.5),(.88*x,5.5,-4.5),.24,"#976344",2)
                for j in range(13):
                    leaf=pose(.88*x,5.47,-4.5,ry=j*2.4)
                    self.ball(leaf,(1.13,-.22,0),(1.75,.12,.36),"#459046",4,rz=-.43+.062*j)
            for j in range(52):
                self.ball(root,(rng.uniform(-18,18),-.1,rng.uniform(-21,-9)),(.77,.07,.1),"#d4fff7",0)

    def star(self, xyz):
        center=pose(*xyz)
        for j in range(5):
            self.ball(center@pose(rz=tau*j/5),(0,.172,0),(.118,.264,.092),LIGHT)

    def note(self, t, k=None):
        return min((t-a for a,_,b,_ in self.events if (k is None or b==k) and t>=a), default=77)

    def bell(self,t,i,u):
        b = self.root
        self.rod((-6,.81,0),(6,.81,0),.225,SILVER)
        for side in (-1,1):
            self.disc(b,(3.38*side,.81,0),.328,2.72,TEAL,0,ry=pi/2)
            for j in range(12):
                self.ring(b,((2.14+j*.21)*side,.81,0),.326,.029,DEEP,ry=pi/2)
        self.disc(b,(0,.82,0),.37,.59,DEEP,ry=pi/2)
        self.disc(b,(0,1.23,0),.4,.43,IRON,rx=pi/2)
        self.disc(b,(0,1.49,0),1.534,.22,RED,rx=pi/2)
        self.ring(b,(0,1.61,0),1.42,.064,LIGHT,rx=pi/2)
        self.disc(b,(0,1.67,0),1.345,.17,DEEP,rx=pi/2)
        lag = self.note(t)
        lift = ease((t-self.starts[1])/.94)-ease((t-self.starts[3]+.62)/.96)
        reach = ease((t-self.starts[2])/(self.starts[3]-self.starts[2]))-ease((t-self.starts[3]-.27)/.29)
        stem = pose(-.31,1.91,.06,ry=-.43*reach-.16*sin(34*lag)*exp(-lag*6))
        self.box(stem,(1.2,0,0),(2.85,.138,.258),SILVER)
        self.box(stem,(2.7,0,0),(.77,.24,.51),RED,.11)
        for j in range(4):
            self.box(stem,(2.48+j*.134,.123,0),(.044,.031,.36),HONEY)
        self.disc(stem,(1.637,0,0),.191,.514,IRON,rx=pi/2)
        for j in range(5):
            self.ring(stem,(0,.018*j,0),.213+j*.04,.033,GOLD,rx=pi/2)
        self.rod((-.31,1.97,.41),(-.75,1.97,.89),.036,GOLD)
        self.screw(b,(-.31,2.08,.06),.149)
        self.screw(b,(-.75,1.84,.89),.095)
        tilt = .056*sin(lag*52)*exp(-lag*(3 if i<6 else 31))
        dome = pose(0,1.99+lift*2.16,0,rz=tilt)
        self.ball(dome,(0,.51,0),(1.576,1.03,1.576),GOLD)
        self.disc(dome,(0,.229,0),1.523,.49,GOLD,rx=pi/2)
        self.ring(dome,(0,0,0),1.52,.067,HONEY,rx=pi/2)
        self.ring(dome,(0,.176,0),1.524,.028,RED,rx=pi/2)
        self.ring(dome,(0,1.29,0),1.012,.026,LIGHT,rx=pi/2)
        self.disc(dome,(0,1.512,0),.316,.159,TEAL,rx=pi/2)
        self.screw(dome,(0,1.61,0),.193)
        for k in range(12):
            a=k*tau/12
            self.ball(dome,(1.465*cos(a),.904,1.465*sin(a)),.061,RED)
        if lag<.44 and i<6:
            self.flashes.append((0,2.64,1.5,lag))
        if i>=6:
            pad = pose(-3.55+2*ease(u*2.9 if i==6 else 1),2.35,.36)
            self.box(pad,(-.236,0,0),(.54,.74,.68),DEEP,.09,0)
            self.box(pad,(-1.06,0,0),(1.26,.47,.43),TEAL,.08,0)
        return [
            [(.24,2,0,28,19,6.37),(.35,2.24,0,-16,27,4.79)],
            [(0,2.6,0,-17,11,4.89),(.19,2,0,21,24,4.46)],
            [(.69,1.9,0,28,23,4.39),(.04,1.91,.26,4,34,2.54)],
            [(1,2,.23,8,12,3.66),(.92,2.23,.41,49,22,3)],
            [(1.66,2,.28,33,2,2.43),(.64,2.37,0,-5,16,4.26)],
            [(0,2.39,0,-30,31,4.82),(0,2.25,0,25,11,4.05)],
            [(-.72,2.3,.58,-21,12,4.54),(-1.31,2.36,.39,-44,25,2.76)],
            [(-.67,2.16,0,-17,24,4.26),(0,2,0,28,19,6.25)]][i]

    def bars(self,t,i,u):
        b = self.root
        self.box(b,(0,.35,0),(4.34,.59,5.12),"#b23738",.13,3)
        self.box(b,(0,.55,0),(4.36,.043,5.09),GOLD)
        self.box(b,(0,.677,0),(4,.077,4.88),DEEP)
        for side in (-1,1):
            self.box(b,(0,.81,1.02*side),(3.95,.17,.31),TEAL,.06,0,ry=side*.103)
        for k,col in enumerate(("#f55445","#45b4a6","#ffa632")):
            x = (k-1)*1.265
            lag = self.note(t,k)
            length = (4.34,3.866,3.545)[k]
            dy=.072*sin(lag*49)*exp(-lag*4)
            self.box(b,(x,1+dy,0),(.994,.164,length),MINT if lag<.139 else col,.066)
            for side in (-1,1):
                z=.276*length*side
                self.disc(b,(x,1.096,z),.149,.077,DEEP,rx=pi/2)
                self.screw(b,(x,1.17,z),.112,GOLD)
                if i in (3,4):
                    self.ring(b,(x,1.2,z),.224+.043*sin(9*t),.021,MINT,5,rx=pi/2)
            if lag<.46:
                self.flashes.append((x,1.35,0,lag))
        times=[e[0] for e in self.events]
        pos=np.interp(t,times,[k for _,_,k,_ in self.events])
        height = min(1,min(abs(a-t) for a in times)/.168)
        mallet = pose((pos-1)*1.265,1.395+.892*ease(height),0,ry=.6+.13*cos(2*t),rx=-.27)
        self.ball(mallet,(0,0,0),.306,RED)
        self.disc(mallet,(0,0,1.39),.072,2.39,LIGHT,3)
        self.disc(mallet,(0,0,2.49),.109,.72,TEAL)
        self.ring(mallet,(0,0,.257),.151,.028,GOLD)
        return [
            [(0,1.28,0,-23,22,6.66),(0,1.23,0,12,48,5.22)],
            [(-.81,1.41,0,-31,47,4.28),(-1.26,1.33,0,12,32,2.45)],
            [(-1.17,1.12,0,-64,13,3.16),(-1.26,1.28,.34,-18,21,2.34)],
            [(-1.29,1.2,1.22,12,54,1.76),(-1.2,1,.12,5,74,3.74)],
            [(-.76,1,0,9,75,3.82),(.1,1,0,-7,60,4.74)],
            [(.52,1.3,0,21,58,4.42),(1.26,1.23,0,36,31,2.67)],
            [(0,1.25,0,17,50,5.49),(0,1.21,0,-15,34,5.66)],
            [(0,1.3,0,3,34,5.55),(0,1.28,0,-23,22,6.66)]][i]

    def vinyl(self,t,i,u):
        b = self.root
        self.box(b,(0,.59,0),(6.5,.85,5.25),"#b55738",.152,3)
        self.box(b,(0,1.036,0),(6.41,.1,5.15),"#fbce83",.05,3)
        for x in (-2.82,2.82):
            for z in (-2.21,2.21):
                self.disc(b,(x,.12,z),.294,.23,DEEP,rx=pi/2)
                self.screw(b,(x,1.093,z),.092)
        speed = max(0,t-self.starts[6])
        angle = 3.49*(t+.35*speed)
        platter = pose(-.539,1.29,0,ry=angle)
        for h,r,d,c in ((-.114,2.363,.216,DARK),(-.027,2.349,.054,SILVER),(.044,2.258,.099,"#263042"),
                        (.099,.726,.034,RED),(.127,.62,.017,"#f67955"),(.14,.286,.037,LIGHT),(.211,.106,.18,IRON)):
            self.disc(platter,(0,h,0),r,d,c,rx=pi/2)
        for k in range(18):
            self.ring(platter,(0,.095,0),.804+k*.078,.009,"#596076",rx=pi/2)
        for k in range(6):
            self.ball(platter,(.485*cos(k),.147,.485*sin(k)),.044,LIGHT)
        for k in range(44):
            self.ball(platter,(2.354*cos(tau*k/44),-.127,2.354*sin(tau*k/44)),.031,LIGHT)
        self.disc(b,(2.392,1.38,-1.76),.42,.55,DEEP,rx=pi/2)
        self.disc(b,(2.392,1.71,-1.76),.359,.182,IRON,rx=pi/2)
        arm = pose(2.392,1.81,-1.76,ry=-.426-.385*ease(t/30))
        self.disc(arm,(0,0,1.29),.079,3.64,SILVER)
        self.disc(arm,(0,0,-.415),.236,.53,DARK)
        self.disc(arm,(0,0,2.75),.136,.141,RED)
        head = arm@pose(0,0,3.08)
        self.box(head,(0,-.082,0),(.5,.254,.66),TEAL,.053)
        self.box(head,(0,-.239,0),(.364,.101,.433),RED,.021)
        self.disc(head,(.03*sin(t*40),-.353,0),.034,.151,LIGHT,rx=pi/2)
        self.screw(head,(0,.067,0),.061)
        for k in range(2):
            self.disc(b,(2.64,1.18,1.71-k*.68),.255,.235,TEAL if k else RED,rx=pi/2)
        if i in (2,4):
            pts=[]
            for j in range(93):
                a = j*.125
                r = 2.2-j*.0145
                pts.append((-.539+r*cos(a-t*.57),1.41,r*sin(a-t*.57)))
            for a,b in zip(pts,pts[1:]):
                self.rod(a,b,.019,MINT,5)
        x,_,z,_ = head@np.array([0.,0.,0.,1.])
        return [
            [(0,1.4,0,-19,32,8.27),(-.54,1.31,0,12,54,5.71)],
            [(-.23,1.29,.03,0,71,5.55),(-.33,1.38,1.4,-16,51,2.92)],
            [(-.54,1.37,0,20,66,5.63),(-.54,1.36,0,-5,82,5.23)],
            [(x,1.57,z,-33,41,3.41),(x,1.57,z,13,22,1.75)],
            [(x,1.54,z,17,12,1.63),(x,1.44,z,-18,21,1.32)],
            [(x,1.65,z,-11,31,1.75),(x,1.69,z,-29,51,3.91)],
            [(1.27,1.47,.28,19,50,4.96),(-.36,1.41,0,4,75,5.71)],
            [(-.39,1.36,0,12,55,5.93),(0,1.4,0,-19,32,8.27)]][i]

    def drum(self,t,i,u):
        b = self.root
        lag = self.note(t)
        force = next((f for a,_,_,f in self.events if abs(t-a-lag)<.0001),0)
        self.disc(b,(0,.91,0),1.994,1.69,"#cf493f",3,rx=pi/2)
        for j in range(12):
            side = pose(ry=j*tau/12)
            self.disc(side,(0,.98,2.073),.051,1.63,SILVER,rx=pi/2)
            for y in (.38,1.64):
                self.box(side,(0,y,2.032),(.24,.331,.23),GOLD,.056)
                self.disc(side,(0,y,2.156),.063,.044,DARK)
            self.screw(side,(0,1.98,2.035),.09)
        for h in (.15,.256,1.828,1.94):
            self.ring(b,(0,h,0),2.009,.075,SILVER,rx=pi/2)
        for h in (.635,1.361):
            self.ring(b,(0,h,0),1.994,.031,LIGHT,rx=pi/2)
        y = 1.889 - force*.113*cos(49*lag)*exp(-lag*3.9)
        self.disc(b,(0,y-.089,0),1.991,.178,"#d5a46d",0,rx=pi/2)
        if lag<.52:
            self.ring(b,(0,y+.013,0),.21+lag*3,.018,MINT,5,rx=pi/2)
        seed = random.Random(58)
        for j in range(53):
            a = seed.uniform(0,tau)
            r = seed.uniform(.27,1.67)
            height = force*seed.uniform(.43,1.69)*abs(sin(lag*7.9))*exp(-lag*1.78)
            if i<2:
                height += (1-ease((t-self.starts[1]-.5-j*.014)/.81))*7
            self.ball(b,(cos(a)*r,y+.047+height,sin(a)*r),(.094,.045,.04),"#fffdf0",0,
                      ry=a*3,rz=height*6)
        nearest = min(abs(t-a) for a,_,_,_ in self.events)
        pole = pose(.025,2.012+1.842*ease(nearest/.38),.12,ry=1.31+.33*sin(2*t),rx=-.44)
        self.disc(pole,(0,0,2.27),.073,4.23,"#dd995a",3)
        self.disc(pole,(0,0,3.51),.101,1.28,TEAL)
        self.ball(pole,(0,0,.06),(.112,.115,.21),GOLD)
        return [
            [(0,2.36,0,22,25,6.28),(0,2.03,0,-8,52,4.39)],
            [(0,2,0,13,66,4.2),(.11,2.07,.39,-12,33,3.23)],
            [(.17,2.09,.06,9,36,3.49),(0,2.18,0,-22,27,2.46)],
            [(0,2.17,0,-40,12,4.76),(0,2.1,0,-4,6,3.86)],
            [(0,2.14,0,-3,21,2.66),(0,2.14,0,35,23,2.76)],
            [(0,2.04,0,-23,34,4.78),(0,2.38,0,17,16,4.58)],
            [(0,2.28,0,8,14,3.87),(-.36,2.12,.64,-7,23,2.91)],
            [(0,2.2,0,2,53,4.81),(0,2.36,0,22,25,6.28)]][i]

    def metro(self,t,i,u):
        b = self.root
        self.box(b,(0,.21,0),(3.02,.389,2.35),DEEP,.06)
        self.box(b,(0,.42,0),(2.896,.073,2.24),GOLD)
        self.box(b,(0,1.36,-.25),(2.36,1.81,1.53),"#a84a35",.084,3)
        self.box(b,(0,3.41,-.22),(1.01,3.71,.93),"#753726",.04,3)
        self.box(b,(0,3.79,.275),(.865,2.74,.095),"#ffdda0",.039,0)
        for j in range(19):
            self.box(b,(0,2.6+j*.133,.336),(.75 if j%3==0 else .47,.024,.021),DARK)
        for side in (-1,1):
            self.box(b,(side*.912,2.874,-.15),(.23,4.9,1.61),"#b55231",.066,3,rz=side*.189)
            self.box(b,(side*.916,2.874,.671),(.047,4.89,.025),GOLD,.01,rz=side*.189)
            self.ball(b,(side*1.143,.083,.821),(.195,.102,.19),GOLD)
        self.box(b,(0,5.335,-.18),(1.255,.218,1.821),HONEY,.055,3)
        self.disc(b,(0,1.384,.535),.865,.095,DEEP)
        ticks = [a for a,_,_,_ in self.events]
        step = bisect_right(ticks,t)
        angle=.51*cos(pi*np.interp(t,ticks,range(len(ticks))))
        slide=ease((t-self.starts[4]-.45)/2)
        arm=pose(0,2.351,1.018,rz=angle)
        self.gear(pose(0,1.381,.65,rx=pi/2),.674,20,
                  (step-1+ease(self.note(t)/.095))*pi/10,GOLD)
        self.box(arm,(0,.684,0),(.112,3.876,.11),IRON,.026)
        self.box(arm,(0,-1.055,0),(.67,.45,.26),DEEP,.05)
        self.box(arm,(0,-1.055,.143),(.597,.294,.031),HONEY)
        h = 2.06-slide*1.25
        self.box(arm,(0,h,0),(.593,.431,.36),GOLD,.092)
        self.box(arm,(0,h,.185),(.412,.122,.043),RED)
        self.disc(b,(0,2.351,1.102),.222,.23,RED)
        self.disc(b,(0,2.351,1.233),.119,.076,LIGHT)
        if self.note(t)<.22:
            self.flashes.append((0,2.351,1.24,self.note(t)))
        return [
            [(0,2.64,0,-24,8,5.27),(0,2.82,.19,9,15,4.56)],
            [(0,2.61,.32,17,8,4.72),(0,2.63,.36,-21,6,4.13)],
            [(0,1.6,.89,-19,4,2.792),(0,3.76,.93,11,5,3.38)],
            [(0,1.71,.98,17,14,2.83),(0,1.42,.83,-19,3,2.27)],
            [(0,4.02,.87,11,9,3.18),(0,3.06,.94,-17,11,2.54)],
            [(0,2.76,.23,30,12,4.53),(0,2.77,.45,0,4,4.04)],
            [(0,2.35,.67,-7,5,3.66),(0,2.68,.23,18,7,4.27)],
            [(0,2.61,.16,2,7,4.18),(0,2.64,0,-24,8,5.27)]][i]

    def guitar(self,t,i,u):
        b=self.root
        # A cutaway acoustic with one highlighted string. The nut and bridge are
        # 6 units apart; fret n is one semitone higher than fret n-1.
        for z,w,d in [(2.071,1.74,1.545),(.624,1.362,1.17)]:
            for y,dy,c in [(.445,.418,"#ae4c31"),(.65,.256,"#f9b454")]:
                self.ball(b,(0,y,z),(w,dy,d),c,3)
        self.box(b,(0,.837,-1.659),(.74,.261,3.462),"#753c29",.053,3)
        self.box(b,(0,.829,-3.931),(1.01,.279,1.413),"#b45835",.113,3)
        self.box(b,(0,.954,-3.306),(.764,.128,.095),SILVER)
        self.box(b,(0,.923,2.694),(1.32,.188,.311),DEEP)
        self.box(b,(0,1.025,2.694),(.892,.065,.067),LIGHT)
        self.disc(b,(0,.932,1.19),.612,.04,DARK,rx=pi/2)
        for radius,col in [(.654,RED),(.714,LIGHT),(.748,DEEP)]:
            self.ring(b,(0,.937,1.19),radius,.018,col,rx=pi/2)
        for k in range(1,14):
            z = 2.694-6*2**(-k/12)
            self.box(b,(0,.984,z),(.74,.041,.033),MINT if k==12 and i in (3,4) else IRON,.014)
            if k in (3,5,7,9,12):
                self.disc(b,(0,.979,z-.074),.045,.01,LIGHT,rx=pi/2)
        for side in (-1,1):
            for j in range(3):
                z=-3.57-j*.39
                self.disc(b,(.293*side,1.009,z),.093,.18,IRON,rx=pi/2)
                self.ball(b,(.623*side,.835,z),(.123,.139,.09),SILVER)
        lag=self.note(t)
        pressing=ease((t-self.starts[4]-.39)/.87)
        if i==7:
            pressing=sum(1-ease((abs(t-a)-.161)/.181) for a,_,k,_ in self.events if k and a>self.starts[7])
        for k in range(6):
            x = (k-2.5)*.116
            self.rod((x,1.061,-3.31),((1 if x>0 else -1)*.293,1.033,-3.57-(k%3)*.39),.013,IRON)
            if k!=3:
                self.rod((x,1.061,-3.31),(x,1.061,2.694),.009,IRON)
        length = 6-3*pressing
        start = 2.694-length
        if pressing:
            self.rod((.058,1.061,-3.306),(.058,1.061-.06*pressing,start),.015,LIGHT)
        prev = None
        for j in range(37):
            v=j/36
            displacement=.155*sin(lag*(58+pressing*14))*exp(-lag*2.33)*sin(v*pi)
            cur = (.058+displacement,1.061-.06*pressing*(1-v),start+length*v)
            if prev:
                self.rod(prev,cur,.019,MINT if lag<.61 else LIGHT,5)
            prev=cur
        if i>=4:
            self.box(b,(0,1.121+2.4*(1-pressing),-.408),(.923,.191,.131),RED,.05)
        if i==3:
            self.ring(b,(0,1.097,-.306),.475+.026*sin(t*7),.024,MINT,5,rx=pi/2)
        nearest = min(abs(t-a) for a,_,_,_ in self.events)
        pick = pose(.09+.682*ease(nearest/.281),1.21+.18*ease(nearest/.281),1.07,rz=.56)
        self.ball(pick,(0,0,0),(.136,.239,.04),RED,0)
        self.ball(pick,(0,.127,.038),.046,LIGHT)
        return [
            [(0,1,-.45,12,31,7.31),(0,1,.38,-16,59,5.08)],
            [(0,1,1.61,31,47,3.86),(0,1,1.23,-8,61,2.37)],
            [(0,1,-.22,-8,73,4.75),(0,1,-.19,7,77,4.41)],
            [(0,1,-.49,16,55,2.36),(0,1,-.306,-4,72,1.51)],
            [(0,1,-.306,-37,31,2.06),(0,1,-.36,17,42,1.84)],
            [(0,1,.51,-14,59,3.52),(0,1,1.1,11,75,2.86)],
            [(0,1,1.09,31,48,3.83),(0,1,-.31,-6,71,4.82)],
            [(0,1,.76,12,66,4.79),(0,1,-.45,12,31,7.31)]][i]

    def chimes(self, t, i, u):
        root = self.root
        x = .08*sin(t*2.6)
        for h, radius, col in [(4.91,1.58,HONEY),(5.02,1.64,TEAL),(5.115,1.55,GOLD)]:
            self.disc(root, (0,h,0),radius,.135,col,rx=pi/2)
        self.disc(root,(0,5.22,0),.49,.16,RED,rx=pi/2)
        self.ring(root,(0,5.55,0),.31,.065,GOLD)
        self.rod((0,5.87,0),(0,11,0),.038,DEEP)
        for j in range(24):
            a = tau*j/24
            self.ball(root,(1.64*cos(a),5.02,1.64*sin(a)),.039,LIGHT)
        offset = min(1, (1-ease((t-4.23)/.9))+ease((t-self.starts[6]-.21)/.94)
                     -ease((t-self.starts[7]-1.25)/1.18))
        # Solid tubes on an arc; the central striker travels to each in time with the score.
        anchors = [(-1.245,.13),(-.68,-.9),(.68,-.9),(1.245,.13)]
        px,pz = x,.09*cos(2.5*t)
        for a,_,k,_ in self.events:
            amt = 1-ease(abs(t-a)/.336)
            px += anchors[k][0]*amt*.49
            pz += anchors[k][1]*amt*.48
        for k,(ax,az) in enumerate(anchors):
            lag = self.note(t,k)
            length = 2.936-k*.4
            shade = (GOLD,"#dc8561",SILVER,"#edb35b")[k]
            sway = .021*sin(t*2+k)+.064*exp(-lag*3)*sin(36*lag)
            tube = pose(ax,4.42,az,rz=sway)
            self.rod((ax,4.9,az),(ax,4.15,az),.021,DARK)
            self.disc(tube,(0,-length*.5,0),.237,length,MINT if lag<.18 else shade,rx=pi/2)
            self.disc(tube,(0,-length,0),.202,.013,DEEP,rx=pi/2)
            for y in (-.07,-.143,-length+.16,-length+.063):
                self.ring(tube,(0,y,0),.234,.018,TEAL if y<-.1 else LIGHT,rx=pi/2)
            self.ball(tube,(0,-.266,.216),.061,DARK)
            if lag<.41:
                self.flashes.append((ax,2.98,az+.25,lag))
        self.rod((0,4.93,0),(px,3,pz),.021,DEEP)
        disc = pose(px+offset*3.45,3+.29*offset,pz+offset*1.41,rz=.08*sin(t*2.65)+.78*offset)
        self.disc(disc,(0,0,0),.423,.2,"#c35e31",3,rx=pi/2)
        self.disc(disc,(0,0,0),.429,.054,LIGHT,rx=pi/2)
        self.ball(disc,(0,.13,0),.116,RED)
        lx = .54*sin(3.08*t)+.1*cos(t*2.1)+.23*px
        self.rod((px,3,pz),(lx,1.5,.24),.022,"#bd4431")
        self.ring(root,(lx,1.455,.24),.117,.024,GOLD)
        leaf = pose(lx,1.394,.24,ry=.78*sin(t*4.5),rz=.48*sin(t*3.08))
        self.ball(leaf,(0,-.49,0),(.345,.636,.061),TEAL,0)
        self.box(leaf,(0,-.49,.064),(.027,1.08,.016),LIGHT)
        for j in range(4):
            for side in (-1,1):
                self.box(leaf,(.118*side,-.29-j*.174,.062),(.274,.026,.016),LIGHT,.007,rz=.57*side)
        self.ball(leaf,(0,-1.145,0),.107,RED)
        if i in (0,2,6):
            self.wind = (lx,.92,.3)
        return [
            [(0,2.96,0,-18,4,5.32),(0,2.75,0,16,13,4.16)],
            [(0,3.31,0,24,18,3.63),(0,3,0,-17,23,2.39)],
            [(0,1.79,0,-31,2,3.23),(0,1.09,0,18,11,2.42)],
            [(0,2.43,0,10,7,3.83),(0,3,0,-21,28,2.55)],
            [(-1,3,0,-12,4,2.66),(1,3.38,0,15,6,2.62)],
            [(0,3.2,0,17,14,3.82),(0,2.9,0,-19,7,4.36)],
            [(0,3,0,-22,11,3.7),(0,2.61,0,13,6,5.36)],
            [(0,2.46,0,20,5,4.55),(0,2.96,0,-18,4,5.32)]
        ][i]

    def frame(self,t):
        i = bisect_right(self.starts,t)-1
        u = (t-self.starts[i])/(self.starts[i+1]-self.starts[i])
        self.objects = self.fixed.copy()
        self.flashes = []
        self.wind = None
        obj = self.data["obj"]
        method = ("chimes","bell","bars","vinyl","drum","metro","guitar")[obj]
        a,b = getattr(self,method)(t,i,u)
        v = ease((u-.29)/.3) if obj==0 and i==4 else ease(u)
        q = np.array(a)+(np.array(b)-a)*v
        q[3] += sin(t*1.52)*1.25
        if self.data["index"]>=7:
            q[3] += 7*sin(.43*t+self.data["index"])
            q[4] += 3*cos(.88*t+self.data["index"])
            q[5] *= 1.046+.043*cos(pi*u)
        im = self.photograph(q[:3], *q[3:])
        d = ImageDraw.Draw(im)
        scale = self.size[0]/W
        for x,y,z,lag in self.flashes:
            px,py = self.project([x,y,z,1])
            for side in (-1,1):
                for j in range(2):
                    dx = px+side*(57+lag*211+j*27)
                    bounds = tuple(v*scale for v in (dx-34,py-76,dx+34,py+76))
                    angle = -64 if side>0 else 116
                    d.arc(bounds,angle,angle+128,DEEP,int(13*scale))
                    d.arc(bounds,angle,angle+128,MINT,int(9*scale))
        if self.wind:
            x,y = self.project([*self.wind,1])
            for j in range(3):
                px = x-600+((t*511+j*71)%871)
                py = y-123+j*129
                pts = [((px+k)*scale,(py+23*sin((px+k)*.019))*scale) for k in range(0,242,4)]
                d.line(pts,DEEP,int(10*scale))
                d.line(pts,MINT,int(7*scale))
        end = self.data["ends"][i]
        if t<end+.08:
            parts = [s.strip() for s in self.data["lines"][i][1].split("/")]
            weights = np.cumsum([len(p.replace("*",""))**.9 for p in parts])
            f = (t-self.starts[i])/(end-self.starts[i])
            label = caption(parts[min(len(parts)-1,bisect_right(weights,f*weights[-1]))])
            if scale!=1:
                label=label.resize((self.size[0],round(label.height*scale)))
            im.paste(label,(0,round(249*scale)),label)
        return im
