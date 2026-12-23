"""Kinetic type, animated diagrams and original illustrated phone screens."""
from bisect import bisect_right
from functools import lru_cache
from math import sin, pi
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import purffle_shorts

from creator_hour import HANDLE

FONT = str(Path(purffle_shorts.__file__).parent/"type/Outfit.ttf")
W, H = 720, 1280
CREAM, GOLD, MUTE, INK, LINE = "#f6efdf", "#cfad70", "#a19580", "#110f0d", "#534633"


def ease(x):
    return 1-(1-max(0,min(1,x)))**3


@lru_cache(maxsize=85)
def font(size, weight):
    f=ImageFont.truetype(FONT,size)
    f.set_variation_by_name(weight)
    return f


def text(d,x,y,s,size,c=CREAM,wide=610,weight="Bold",anchor="mm",spacing=0):
    f=font(size,weight)
    width=f.getlength(s)+spacing*(len(s)-1)
    if width>wide:
        size=max(8,int(size*wide/width))
        f=font(size,weight)
    if not spacing:
        d.text((x,y),s,font=f,fill=c,anchor=anchor)
        return
    widths=[f.getlength(k)+(spacing if k!=" " else max(0,spacing)) for k in s]
    x-=(sum(widths)-spacing)/2
    for char,dx in zip(s,widths):
        d.text((x,y),char,font=f,fill=c,anchor="lm")
        x+=dx


def box(d,xy,r,fill,border=None,width=1):
    d.rounded_rectangle(tuple(round(v) for v in xy),r,fill,border,width)


def pill(d,y,label):
    label=label.upper()
    w=font(19,"SemiBold").getlength(label)+3*len(label)+39
    box(d,(360-w/2,y-18,360+w/2,y+18),18,"#211c14",GOLD)
    text(d,360,y-1,label,19,GOLD,weight="SemiBold",spacing=3)


def backdrop(seed):
    y,x=np.mgrid[0:H,0:W].astype("f4")
    rng=np.random.default_rng(seed)
    level=18+21*np.exp(-((x-300)/460)**2-((y-642)/750)**2)
    level+=rng.normal(0,1.21,(H,W))
    rgb=level[:,:,None]*np.array([1,.849,.623],dtype="f4")
    return Image.fromarray(np.clip(rgb,0,255).astype("uint8"))


def bookmark(d,x,y,r,fill):
    pts=[(x-r,y-r*1.28),(x+r,y-r*1.28),(x+r,y+r*1.28),(x,y+r*.68),(x-r,y+r*1.28)]
    d.polygon(pts,fill)
    d.line(pts+[pts[0]],GOLD if fill else CREAM,3,joint="curve")


def landscape(d,x,y,w,h,k):
    # Gold-hour miniature posts for the example account.
    for row in range(0,h,3):
        u=row/h
        col=tuple(int(v) for v in (72+u*110+k%3*7,55+u*83+k%4*7,41+u*51+k%2*18))
        d.rectangle((x,y+row,x+w-1,y+min(h-1,row+2)),col)
    cx,cy,r=x+w*(.29+.19*(k%3)),y+h*.33,w*.089
    d.ellipse((cx-r,cy-r,cx+r,cy+r),CREAM)
    for j,color in enumerate(("#766040","#4b3b2a","#241e16")):
        pts=[(x+q*w/22,y+h*(.62+.098*j+.081*sin(q*.29+k+j*2))) for q in range(23)]
        d.polygon([(x,y+h-1)]+pts+[(x+w-1,y+h-1)],color)


def avatar(d,x,y,r):
    d.ellipse((x-r,y-r,x+r,y+r),"#885e35",GOLD,1)
    d.ellipse((x-r*.39,y-r*.77,x+r*.39,y+.04*r),CREAM)
    d.pieslice((x-.67*r,y+.05*r,x+.67*r,y+1.13*r),180,360,CREAM)


def phone(screen,u,custom=None):
    p=Image.new("RGBA",(348,654))
    d=ImageDraw.Draw(p)
    box(d,(8,5,340,649),48,"#0b0b09",GOLD,2)
    box(d,(132,19,216,40),11,"#030301")
    text(d,53,31,"9:41",13)
    for j in range(4):
        d.line((268+j*4,36,268+j*4,33-2*j),CREAM,3)
    box(d,(292,25,309,34),2,CREAM)
    focus=None
    if screen in ("feed","post","bookmark","reel"):
        text(d,31,72,"Instagram",24,anchor="lm")
        for j in range(5):
            avatar(d,54+j*60,123,22)
        avatar(d,39,182,12)
        text(d,59,181,HANDLE[1:],14,anchor="lm")
        text(d,307,181,"...",18)
        landscape(d,19,205,309,249,1)
        for j,label in enumerate(["Like","Reply","Share"]):
            text(d,31+54*j,478,label,13,CREAM,anchor="lm")
        bookmark(d,302,478,9,GOLD if screen=="bookmark" and u>.42 else None)
        text(d,32,516,"View insights" if screen=="reel" else "A quiet morning in the hills.",15,
             GOLD if screen=="reel" else CREAM,anchor="lm")
        text(d,32,542,"View comments",13,MUTE,anchor="lm")
        d.line((21,572,326,572),"#3e392f")
        for x in [46,109,173,235]:
            box(d,(x-9,595,x+9,613),4,None,CREAM,2)
        d.line((164,604,182,604),CREAM,2)
        d.line((173,595,173,613),CREAM,2)
        avatar(d,299,604,13)
        focus={"feed":(299,604),"bookmark":(302,478),"post":(185,329),"reel":(115,516)}[screen]
    elif screen in ("grid","profile"):
        text(d,31,70,HANDLE[1:],18,anchor="lm")
        for y in (61,69,77):
            d.line((288,y,309,y),CREAM,2)
        avatar(d,71,145,37)
        for j,(n,label) in enumerate([("12","posts"),("248","followers"),("180","following")]):
            text(d,151+j*65,139,n,16)
            text(d,151+j*65,160,label,11,MUTE)
        text(d,32,203,"Creator  •  Short guides",13,anchor="lm")
        for j,s in enumerate(["Edit profile","Share profile"]):
            box(d,(28+j*148,228,170+j*148,261),8,"#252420")
            text(d,99+j*148,244,s,13)
        text(d,174,282,"P O S T S       /       R E E L S",12,GOLD)
        for j in range(9):
            landscape(d,21+(j%3)*102,304+(j//3)*99,100,97,j)
        focus=(299,69) if screen=="profile" else (172,354)
    else:
        options={
            "status":("Settings and activity",["Your activity","Notifications","Time management","Account privacy",
                        "Close Friends","Content preferences","Media quality","Help","Account Status","About"],8),
            "quality":("Settings and activity",["Your activity","Notifications","Time management","Account privacy",
                        "Close Friends","Content preferences","Media quality","Help","Account Status","About"],6),
            "checks":("Account Status",["Removed content","Recommendations","Features you can't use"],1),
            "reach":("Reel insights",["Example Reel","Views                 1,000","Accounts reached      620",
                                     "Watch time","Interactions","Profile activity"],2),
            "toggle":("Media quality",["Use less mobile data","Upload at highest quality"],1),
            "collections":("Save to collection",["+    New collection","Travel","Recipes","Ideas"],0),
            "name":("New collection",["Collection name","Hooks","Save"],1),
        }
        title,rows,select=custom or options[screen]
        text(d,33,71,"<",23)
        text(d,175,70,title,19,wide=244)
        shift=50*(1-ease(u*2.14)) if len(rows)>8 else 0
        for j,row in enumerate(rows):
            y=139+j*48+shift
            if y>592:
                break
            if j==select:
                focus=(277,y)
                if u>.26:
                    box(d,(22,y-19,325,y+19),7,"#312a1d",GOLD)
            text(d,34,y,row,15,CREAM,wide=231,anchor="lm",weight="Medium")
            if screen=="toggle":
                on=j==1 and u>.46
                box(d,(266,y-10,306,y+10),10,GOLD if on else "#4e4b44")
                x=296 if on else 276
                d.ellipse((x-8,y-8,x+8,y+8),CREAM)
            else:
                text(d,305,y,">",16,MUTE)
        if screen=="checks":
            text(d,174,348,"Check the details shown",16,GOLD)
            text(d,174,371,"for your own account.",16)
        if custom:
            box(d,(29,338,319,596),16,"#201c15",LINE)
            text(d,174,361,"CREATOR NOTES",13,GOLD,spacing=2)
            landscape(d,44,386,260,128,sum(map(ord,title))%12+select)
            text(d,174,541,rows[select],20,CREAM,wide=248)
            for j in range(4):
                x=49+j*64
                box(d,(x,570,x+57,574),2,LINE)
                f=1 if j<select else ease(u) if j==select else 0
                if f:
                    box(d,(x,570,x+57*f,574),2,GOLD)
    if focus and u>.28:
        x,y=focus
        v=((u-.28)*2.14)%1
        r=10+int(v*17)
        d.ellipse((x-r,y-r,x+r,y+r),outline=GOLD,width=2)
        d.ellipse((x-6,y-6,x+6,y+6),fill=CREAM)
    return p


class Cards:
    def __init__(self,item,times,ends,number):
        self.item,self.times,self.ends=item,times,ends
        self.bg=backdrop(number+845)
        self.labels={}
        self.words=[]
        for line in item["lines"]:
            groups=[[]]
            for word in line[1].split():
                if groups[-1] and (len(groups[-1])>=5 or font(33,"Bold").getlength(" ".join(groups[-1]+[word]))>539):
                    groups.append([])
                groups[-1].append(word)
            if len(groups)>1 and len(groups[-1])==1 and len(groups[-2])>=3:
                groups[-1].insert(0,groups[-2].pop())
            self.words.append(groups)

    def headline(self,im,y,value,sz,col,t,delay=0,wide=616):
        a=ease((t-delay)/.34)
        if not a:
            return
        key=(value,sz,col,wide)
        if key not in self.labels:
            layer=Image.new("RGBA",(720,int(sz*1.35)+24))
            text(ImageDraw.Draw(layer),360,layer.height/2-4,value,sz,col,wide,"Black",spacing=-max(1,round(min(sz,wide/len(value)*1.5)*.028)))
            self.labels[key]=layer
        layer=self.labels[key]
        if a<1:
            layer=layer.crop((0,0,720,max(1,round(layer.height*a))))
        im.paste(layer,(0,round(y-self.labels[key].height/2+46*(1-a))),layer)

    def subtitle(self,d,i,u):
        groups=self.words[i]
        weights=np.cumsum([len(" ".join(group)) for group in groups])
        j=min(bisect_right(weights,u*weights[-1]),len(groups)-1)
        start=weights[j-1] if j else 0
        words=groups[j]
        focus=int((u*weights[-1]-start)*len(words)/(weights[j]-start))
        face=font(33,"Bold")
        widths=[face.getlength(w) for w in words]
        length=sum(widths)+8*(len(words)-1)
        x=360-length/2
        box(d,(x-22,970,720-x+22,1032),18,"#17140f","#5e5240")
        for k,(word,w) in enumerate(zip(words,widths)):
            c=MUTE if k>focus else GOLD if any(ch.isdigit() for ch in word) or k==focus else CREAM
            text(d,x,998,word,33,c,anchor="lm")
            x+=w+8

    def frame(self,t):
        item=self.item
        i=min(9,bisect_right(self.times,t)-1)
        local=t-self.times[i]
        u=local/(self.times[i+1]-self.times[i])
        im=self.bg.copy()
        d=ImageDraw.Draw(im)
        if i in (1,4,5,6,7):
            for j in range(13):
                r=round(35*j+17*sin(t*.64))
                box(d,(224-r,327-r,496+r,946+r),max(12,34+r),"#221e17" if j==0 else None,"#342c20")
        else:
            x=112+int(37*sin(t*.86)) if i%2==0 else 690
            y=262 if i%2==0 else 991
            for j in range(16):
                r=round(59+j*62+18*sin(.68*t))
                d.ellipse((x-r,y-r,x+r,y+r),outline="#352d22")
        text(d,360,104,HANDLE,24,GOLD,weight="SemiBold")
        hero=lambda y,s,z,c=CREAM,delay=0:self.headline(im,y,s,z,c,local,delay)
        if i==0:
            a,b,c=item["headline"]
            pill(d,201,"Instagram Growth")
            text(d,360,275,a,26,wide=568,spacing=5)
            hero(413,b,219,CREAM if u<.71 else MUTE)
            if u>.28:
                y=546+int(8*sin(5*t))
                d.line((360,y-25,360,y+5),GOLD,4)
                d.line([(348,y-7),(360,y+6),(372,y-7)],GOLD,4)
            hero(695,c,154,GOLD,(self.times[1]-self.times[0])*.38)
        elif i==1:
            a,b,c=item["panel"]
            pill(d,191,"Reality Check")
            for j in range(3):
                box(d,(84-j*18,272+j*19,636+j*18,650+j*17),26,"#292319",LINE)
            text(d,90,360,a,21,GOLD,wide=500,anchor="lm")
            hero(459,b,104,CREAM,.12)
            box(d,(91,587,628,597),5,"#4a4031")
            stop=99+523*ease(u*1.63)
            box(d,(91,587,stop,597),5,CREAM)
            d.line((stop,568,stop,615),GOLD,3)
            hero(792,c,137,GOLD,.58)
        elif i==2:
            box(d,(293,228,427,362),32,"#30281c",GOLD)
            bookmark(d,360,296,22,GOLD if u>.26 else None)
            hero(506,"IS TIP KO",65)
            hero(653,"SAVE",172,GOLD,.14)
            hero(801,"KAR LO.",124,CREAM,.38)
        elif i==3:
            pill(d,192,"The difference")
            for j,s in enumerate(item["contrast"]):
                y=405+323*j
                if j and u<.34:
                    continue
                box(d,(62,y-104,658,y+104),24,"#272118",LINE if not j else GOLD)
                text(d,360,y-61,["NOT JUST","LOOK AT"][j],18,MUTE,spacing=4)
                self.headline(im,y+19,s,100,GOLD if j else CREAM,local,.0 if not j else .42,539)
                if not j and u>.17:
                    d.line((102,y+24,106+512*ease((u-.17)*5),y+24),GOLD,4)
            if u>.29:
                text(d,360,565,"V E R S U S",20,GOLD)
        elif 4<=i<=7:
            _,_,a,b,kind=item["lines"][i]
            pill(d,180,"Step "+str(i-3))
            hero(232,a,46)
            hero(283,b,46,GOLD,.09)
            custom=item.get("screens",{}).get(kind)
            p=phone(kind,u,custom)
            h=round(620+26*ease(u))
            p=p.resize((round(h*.53),h),Image.Resampling.BILINEAR)
            im.paste(p,((720-p.width)//2,309+int(45*(1-ease(local*4)))),p)
        elif i==8:
            a,b,c=item["action"]
            pill(d,204,"Takeaway")
            hero(377,a,153,GOLD)
            hero(553,b,79,CREAM,.21)
            hero(665,c,93,CREAM,.43)
            if u>.23:
                box(d,(144,786,576,856),35,GOLD)
                text(d,360,819,"TRY IT ON YOUR NEXT REEL",23,INK,spacing=2)
        else:
            end={"Stuck at 500 views?":("REPORT","TEMPLATE","CAPTION MEIN HAI"),
                 "Views are not people":("KITNA","FARK HAI?","ABHI CHECK KARO"),
                 "One clean upload":("ASLI","FILE SE","UPLOAD KARO"),
                 "Find that saved Reel":("FOLDER","KA NAAM?","COMMENT KARO")}.get(
                     item["title"], ("SAVE","KAR LO.","AUR TRY KARO"))
            hero(344,end[0],169,GOLD)
            hero(513,end[1],113,CREAM,.22)
            hero(646,end[2],61,CREAM,.45)
            box(d,(115,775,605,855),40,"#261f16",GOLD)
            bookmark(d,173,815,12,GOLD)
            text(d,385,812,HANDLE,30,CREAM)
        self.subtitle(d,i,min(.999,local/max(.1,self.ends[i]-self.times[i])))
        return im
