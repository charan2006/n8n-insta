"""Joint and face landmarks for the three CC0 cutouts in cloud/art."""
from math import cos, sin, tau
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from cast_search import ART


def load(path):
    file=Path(path).resolve()
    if file.parent==ART and file.stem in ("storybook-wizard","storybook-robot","storybook-owl"):
        return Puppet(file)
    return None


class Puppet:
    def __init__(self,file):
        self.kind=file.stem.split("-")[1]
        with Image.open(file) as src:
            self.body=src.convert("RGBA")
        self.parts=[]
        if self.kind=="wizard":
            # The source has a static trail of sand. Replace it with live particles.
            ImageDraw.Draw(self.body).rectangle((620,390,740,810),fill=(0,0,0,0))
            self.joint([(392,336),(729,288),(740,438),(566,595),(383,590),(385,431)],(415,367))
        elif self.kind=="robot":
            self.joint([(0,365),(127,365),(112,739),(0,739)],(90,413))
            self.joint([(488,372),(586,371),(586,735),(489,735)],(514,416))
        elif self.kind=="owl":
            self.joint([(0,296),(35,310),(135,457),(174,594),(156,694),(0,682)],(55,343))
            self.joint([(740,296),(699,310),(605,457),(566,594),(583,694),(740,682)],(685,343))
            back=Image.new("RGBA",self.body.size)
            ImageDraw.Draw(back).ellipse((28,153,712,731),"#9b6d5b")
            self.body=Image.alpha_composite(back,self.body)

    def joint(self,points,pivot):
        mask=Image.new("L",self.body.size)
        ImageDraw.Draw(mask).polygon(points,fill=255)
        part=Image.new("RGBA",self.body.size)
        part.paste(self.body,mask=mask)
        self.body.paste((0,0,0,0),mask=mask)
        box=part.getbbox()
        self.parts.append((part.crop(box),box,pivot))

    def draw(self,canvas,x,y,k,flip,t,jaw,react,gesture,phase):
        # Padding allows limbs to travel outside the original image bounds.
        margin=148
        w,h=self.body.size
        layer=Image.new("RGBA",(w+2*margin,h+2*margin))
        body=self.body.copy()
        d=ImageDraw.Draw(body)
        blink=(t+(.9 if self.kind=="owl" else .2))%3.15<.115
        if self.kind=="robot":
            height=685*k
            angles=(-5-17*react,6+58*gesture+5*sin(phase))
            for cx in (254,376):
                d.ellipse((cx-36,181,cx+36,249),"#fffef5","#110e17",6)
                if blink:
                    d.ellipse((cx-35,182,cx+35,248),"#dc995b")
                    d.line((cx-35,215,cx+35,215),"#111322",7)
                else:
                    px=cx+9+4*sin(t*2.2)
                    d.ellipse((px-16,195,px+16,237),"#10121b")
                    d.ellipse((px-4,200,px+5,209),"white")
            d.rounded_rectangle((261,282,374,344),14,"#dc995b")
            aperture=round(4+24*jaw)
            d.rounded_rectangle((270,310-aperture,362,310+aperture),10,"#181323")
            if jaw>.32:
                d.line((284,316-aperture,348,316-aperture),"white",7)
            d.ellipse((402,425,430,451),"#acff4a" if sin(t*7)>0 else "#207b31")
            d.ellipse((398,492,430,525),"#ffbeba" if jaw>.1 else "#f1284d")
        elif self.kind=="owl":
            height=340*k
            y+=46+10*sin(t*3.5)
            flap=16+13*sin(phase*2.8)+24*gesture
            angles=(-flap,flap)
            for cx in (210,525):
                d.ellipse((cx-112,142,cx+112,369),"#d1b981" if blink else "#fffdf2")
                if blink:
                    d.arc((cx-94,192,cx+94,287),0,180,"#3b2430",13)
                else:
                    px=cx+17+9*sin(t*2.7)
                    py=258+7*sin(phase)
                    radius=76+13*react
                    d.ellipse((px-radius,py-radius,px+radius,py+radius),"#241c2c")
                    d.ellipse((px-38,py-52,px+5,py-9),"#fff")
            d.polygon([(327,309),(409,309),(367,378+jaw*67)],"#632939")
            d.polygon([(327,301),(367,282),(409,301),(367,367-jaw*36)],"#f7a32e")
            d.polygon([(343,362+jaw*40),(391,362+jaw*40),(367,380+jaw*65)],"#d77a21")
        else:
            height=688*k
            angles=(3+13*gesture+3*sin(phase),)
            d.ellipse((424,113,452,138),"#ffedc5")
            if blink:
                d.line((425,126,450,126),"#191423",5)
            else:
                d.ellipse((437,117,448,135),"#151422")
            d.line((416,113-11*react,453,108-11*react),"#1a1527",6)
            d.ellipse((429,184-9*jaw,455,190+14*jaw),"#381828")
        layer.alpha_composite(body,(margin,margin))
        for (limb,box,(cx,cy)),angle in zip(self.parts,angles):
            # Rotate the cropped limb around its own pivot to avoid cropping hands.
            tile=ImageOps.expand(limb,border=margin)
            tile=tile.rotate(angle,Image.Resampling.BILINEAR,
                             center=(cx-box[0]+margin,cy-box[1]+margin))
            layer.alpha_composite(tile,(box[0],box[1]))
        if self.kind=="wizard":
            pen=ImageDraw.Draw(layer)
            angle=angles[0]*tau/360
            hx=margin+415+276*cos(angle)-25*sin(angle)
            hy=margin+367-276*sin(angle)-25*cos(angle)
            for n in range(18):
                u=(n/18+t*.85)%1
                px=hx+24*sin(11*u+n)
                py=hy+430*u
                r=(1-u)*8+2
                pen.ellipse((px-r,py-r,px+r,py+r),"#ffdb69" if n%2 else "#fffcbb")
        scale=height/h
        layer=layer.resize((round(layer.width*scale),round(layer.height*scale)),Image.Resampling.BILINEAR)
        if flip<0:
            layer=ImageOps.mirror(layer)
        angle=flip*(2.1*sin(phase)+react*5-gesture*4)
        layer=layer.rotate(angle,Image.Resampling.BILINEAR)
        canvas.paste(layer,(round(2*x-layer.width/2),round(2*y-height*.16-margin*scale)),layer)
