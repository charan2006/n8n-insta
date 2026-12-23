"""Mira's illustrated explainer: paper, moving type, demo cards and a layered face rig."""
from math import cos, sin, pi, exp
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from purffle_shorts.studio3d import fitted, ease, stamp
from purffle_shorts.products import font

INK, BLUE, RED, GREEN, GOLD = "#12131c","#184ff0","#df334f","#05875b","#ffda43"
ART = Path(__file__).with_name("art")
CHANGES = [("1 voice note","3 tasks","No typing"),
           ("6:00 pm","5:15 pm","Back by 6? Leave 45 min earlier."),
           ("45 mins","30 mins","20 min travel + 10 min shopping"),
           ("Bring it!","Could you?","Turn an order into a favour"),
           ("Cake!","Home by 6?","No clues in the family chat")]


def txt(d,x,y,s,size,fill=INK,w=775,weight=800,anchor="mm"):
    d.text((x,y),s,font=fitted(s,w,size,weight),anchor=anchor,fill=fill)


def pop(t):
    return 1 - .18*exp(-9*t)*cos(t*19)


def icon(d,x,y,kind,ink=BLUE,r=32):
    def line(points,width=5):
        d.line([(x+a*r,y+b*r) for a,b in points],fill=ink,width=width,joint="curve")
    if kind=="time":
        d.ellipse((x-r,y-r,x+r,y+r),outline=ink,width=5)
        line([(0,-.55),(0,0),(.45,.27)],5)
    elif kind=="mic":
        d.rounded_rectangle((x-.39*r,y-r,x+.39*r,y+.25*r),.39*r,ink)
        d.arc((x-.74*r,y-.88*r,x+.74*r,y+.62*r),0,180,fill=ink,width=5)
        line([(0,.57),(0,1)],5)
        line([(-.38,1),(.38,1)],5)
    elif kind=="chat":
        d.rounded_rectangle((x-r,y-.82*r,x+r,y+.63*r),.3*r,outline=ink,width=5)
        line([(-.62,.56),(-.62,1.01),(-.08,.56)])
        for i in (-.52,0,.52):
            d.ellipse((x+i*r-4,y-7,x+i*r+4,y+1),ink)
    elif kind=="save":
        line([(-.7,-.9),(.7,-.9),(.7,.92),(0,.45),(-.7,.92),(-.7,-.9)],7)
    elif kind=="tick":
        line([(-.65,0),(-.15,.47),(.68,-.51)],7)
    elif kind=="plane":
        line([(-.95,-.1),(.9,-.92),(.43,.92),(-.12,.32),(.9,-.92),(-.12,.32),(-.95,-.1)],7)


def sticker(label):
    f=fitted(label,492,43,860)
    w=int(f.getlength(label))+82
    tag=Image.new("RGBA",(w,96))
    d=ImageDraw.Draw(tag)
    d.rounded_rectangle((4,8,w-1,95),46,INK)
    d.rounded_rectangle((0,0,w-6,87),44,GOLD,INK,5)
    d.text((w/2-3,40),label,anchor="mm",font=f,fill=INK)
    return tag.rotate(-6,Image.Resampling.BICUBIC,expand=True)


def wrap(s,width,size,maxlines):
    for n in range(size,25,-2):
        f=font(n,735)
        lines=[""]
        for word in s.split():
            trial=(lines[-1]+" "+word).strip()
            if f.getlength(trial)>width:
                lines.append(word)
            else:
                lines[-1]=trial
        if len(lines)<=maxlines:
            break
    return f,lines


def demo(item,part,scene,local,u,rescue):
    im=Image.new("RGBA",(864,444))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((13,15,862,442),45,INK)
    d.rounded_rectangle((1,1,849,427),45,"#fffefd",INK,6)
    before,after,hint=CHANGES[part-1] if rescue else (*item["hook"].split("|"),"Try it in chat")
    if scene==3:
        d.rounded_rectangle((48,67,237,255),40,BLUE,INK,6)
        icon(d,142,158,"save" if part<5 else "plane","white",56)
        txt(d,278,117,"Save this prompt" if part<5 else "Send to a friend",68,w=523,anchor="lm")
        txt(d,278,201,item["choice"],51,BLUE,519,730,"lm")
        d.line((49,291,791,291),"#d1d5df",4)
        txt(d,425,351,("NEXT: " if part<5 else "")+item["next"].upper(),49,w=736)
        return im
    icon(d,78,72,"chat" if scene==1 else "mic" if part==1 else "time")
    titles=["Forgot the candles?","When to leave","Running late","A better message","Surprise for Mum"]
    label=[titles[part-1] if rescue else "The challenge","Ask ChatGPT" if part==1 else "In the same chat",item["label"]][scene]
    txt(d,128,70,label,48,w=652,anchor="lm")
    if scene==0:
        if part==1 and rescue:
            for i in range(28):
                x=121+i*23
                r=8+32*abs(sin(i*.53+local*6))*abs(cos(i*.28+local*4))
                d.rounded_rectangle((x,190-r,x+13,190+r),6,BLUE if i<6+u*40 else "#bbc9ed")
            txt(d,271,309,before,76,INK,365,850)
            txt(d,662,309,after,79,GREEN,295,900)
            d.line((470,313,507,313),BLUE,8)
            d.line((492,293,512,313,492,333),BLUE,8)
        else:
            if u<.4:
                txt(d,425,241,before,123,RED,738,920)
            else:
                v=ease((u-.4)*6)
                txt(d,425-201*v,241,before,round(122-48*v),INK,round(736-395*v),890)
                d.line((57,282,57+347*v,282-71*v),RED,15)
                if v>.65:
                    txt(d,623,241,after,80,GREEN,358,900)
            txt(d,425,361,hint,39,"#565964",734,650)
    elif scene==1:
        f,lines=wrap(item["prompt"],673,63,4)
        n=min(len(item["prompt"]),2+int(u*len(item["prompt"])/.56))
        for j,line in enumerate(lines):
            y=251+(j-(len(lines)-1)/2)*(f.size+10)
            shown=line[:max(0,n)]
            d.text((55,y),shown,font=f,fill=INK,anchor="lm")
            if 0<n<=len(line) and u<.56:
                x=61+f.getlength(shown)
                d.rectangle((x,y-26,x+5,y+26),BLUE)
            n-=len(line)+1
        if u>.61:
            x=780
            d.ellipse((x-43,327,x+43,413),BLUE if u<.79 else GREEN)
            icon(d,x,370,"plane" if u<.79 else "tick","white",24)
    else:
        for j,line in enumerate(item["rows"]):
            y=255+(j-(len(item["rows"])-1)/2)*95
            v=ease((local-j*.6)*4.7)
            color=BLUE if v else "#dee1eb"
            d.rounded_rectangle((41,y-41,804,y+42),20,"#eff4ff" if v else "#fafafa",color,3)
            if v:
                d.ellipse((59,y-28,115,y+28),GREEN)
                icon(d,87,y,"tick","white",23)
                txt(d,142+35*(1-v),y-4,line,51,INK,637,740,"lm")
            else:
                d.ellipse((59,y-28,115,y+28),outline=color,width=4)
                d.rounded_rectangle((148,y-9,460,y+9),8,color)
    return im


class Paper:
    def __init__(self,name,theme,item,part,starts,seconds,mouth,chunks):
        self.item,self.part,self.mouth,self.chunks=item,part,mouth,chunks
        self.rescue=name=="AI Day Rescue"
        self.times=starts+[seconds]
        self.art={p.stem:Image.open(p).convert("RGBA") for p in ART.glob("*.png")}
        self.bg=Image.new("RGB",(1080,1920),"#faf7ef")
        d=ImageDraw.Draw(self.bg)
        for x in range(0,1080,48):
            d.line((x,0,x,1920),"#eae7df",2)
        for y in range(0,1920,48):
            d.line((0,y,1080,y),"#eae7df",2)
        d.rounded_rectangle((260,151,812,235),42,INK)
        d.rounded_rectangle((255,145,807,229),42,"white",INK,5)
        icon(d,309,186,"time",BLUE,23)
        txt(d,350,181,name,41,w=313,anchor="lm")
        d.rounded_rectangle((666,155,795,218),32,BLUE)
        txt(d,730,183,f"{part} / 5",36,"white",118)
        self.tags=[sticker(t) for t in ("No typing" if self.rescue and part==1 else "Quick fix", "Copy this", "Checklist" if self.rescue and part==1 else "Example", "Your turn")]
        self.subtitle_key=None
        self.card_key=None

    def presenter(self,t,scene,local):
        if getattr(self,"edit",None):
            from story_cast import person
            rig=Image.new("RGBA",(600,760))
            role=("woman","driver","grandma","braid","girl")[self.seed%5]
            level=float(self.mouth[min(int(t*30),len(self.mouth)-1)])
            person(ImageDraw.Draw(rig),role,143,112,1.07,t,"happy",("stand","point","wave","point")[scene],
                   seed=self.seed,mouth=level)
            return rig
        rig=self.art["body"].copy()
        face=self.art["head"].copy()
        blink=cos((t+.38)*pi*2/3.19)>.994
        eyes="smile" if scene==3 and local<1.07 else "blink" if blink else "looking"
        face.alpha_composite(self.art[eyes])
        d=ImageDraw.Draw(face)
        level=float(self.mouth[int(t*30)]) if int(t*30)<len(self.mouth) else 0
        h=round(3+13*level)
        if h>5:
            d.ellipse((284,340-h,326,340+h),"#80243d",INK,3)
            d.ellipse((293,340+h*.2,317,340+h*.86),"#f58884")
            d.ellipse((291,340-h*.83,319,340-h*.34),"#fffefb")
        else:
            d.arc((286,327,325,346),5,175,fill="#672834",width=4)
        tilt=(4 if scene==0 else -2)+2.4*sin(t*2.6)+.68*sin(t*7)
        face=face.crop((0,0,500,484)).rotate(tilt,Image.Resampling.BILINEAR,center=(301,373))
        rig.alpha_composite(face,(0,round(3*sin(t*5)-4*level)))
        if scene==0:
            rig.alpha_composite(self.art["think"])
        else:
            arm=self.art["thumb" if scene==3 else "point"].crop((380,234,600,760))
            rig.alpha_composite(arm.rotate(3.7*sin(t*4),Image.Resampling.BILINEAR,center=(98,437)),
                                (380,234+round(5*sin(t*6))))
        return rig

    def frame(self,t):
        im=self.bg.copy()
        scene=max(i for i in range(4) if t>=self.times[i])
        local=t-self.times[scene]
        u=local/(self.times[scene+1]-self.times[scene])
        chunk=next((c for c in self.chunks if c.start<=t<c.end),None)
        if not chunk:
            chunk=next((c for c in reversed(self.chunks) if c.start<=t),self.chunks[0])
        active=max((j for j,w in enumerate(chunk.words) if w.start<=t),default=0)
        if self.subtitle_key!=(chunk.start,active):
            self.subtitle_key=chunk.start,active
            self.sub=Image.new("RGBA",(968,222))
            d=ImageDraw.Draw(self.sub)
            f,lines=wrap(" ".join(w.text for w in chunk.words),921,88,2)
            index=0
            for j,line in enumerate(lines):
                x=(968-f.getlength(line))/2
                for word in line.split():
                    d.text((x,105+(j-(len(lines)-1)/2)*96),word,font=f,anchor="lm",
                           fill=BLUE if index==active else INK)
                    x+=f.getlength(word+" ")
                    index+=1
        stamp(im,self.sub,525,390+18*(1-ease((t-chunk.start)*8)))
        key=scene,round(local*30) if (scene==0 or scene==1 and u<.8 or scene==2 and local<1.5) else -1
        if key!=self.card_key:
            self.card_key=key
            self.card=demo(self.item,self.part,scene,local,u,self.rescue)
        stamp(im,self.card,520,777+round(35*exp(-local*13)),pop(local))
        if local>.44 and (scene!=2 or local>1.7):
            stamp(im,self.tags[scene],761,564,pop(local-.44))
        rig=self.presenter(t,scene,local)
        size=1.07+.013*sin(2*t)+.045*exp(-local*6)
        rig=rig.resize((int(600*size),int(760*size)),Image.Resampling.BILINEAR)
        im.paste(rig,(round(525-rig.width/2+6*sin(2.5*t)),round(1836-rig.height+6*cos(t*3))),rig)
        d=ImageDraw.Draw(im)
        for x,y,s in [(208,1173,1),(842,1135,-1)]:
            if (scene==0 and s==1) or (scene and s==-1):
                for j in range(3):
                    h=18+7*cos(t*6+j)
                    d.line((x,y+44*j,x-s*(27+h),y+44*j+(j-1)*28),BLUE,9)
        d.rounded_rectangle((87,1832,959,1843),5,INK)
        d.rounded_rectangle((87,1832,98+861*t/self.times[-1],1843),5,BLUE)
        if getattr(self,"edit",None):
            from story_art import optics
            return optics(im,self.edit,scene,t,local,u,self.seed,panels=True)
        return im

    def close(self):
        self.art.clear()
