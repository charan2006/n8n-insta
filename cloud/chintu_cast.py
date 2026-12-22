"""Original dorm-room cast. Coordinates are head-centred; positive Z faces the camera."""
from math import sin, cos, pi

from purffle_shorts.meshes import pose, Studio3D
from purffle_shorts.studio3d import ease
from cast3d import Cast, CLAY, limb

SKIN, LIP, HAIR, INK = "#df895b", "#812f30", "#271b30", "#161426"
CREAM, ORANGE, TEAL, SEA = "#fff3d7", "#ff7921", "#097878", "#20dbca"
LED, GOLD = "#75fff4", "#ffc347"


def student(g, base, t, u, mood, action, look, talk):
    ball, box = g.ball, g.box
    panic = mood in ("panic", "blank", "shock")
    stressed = mood in ("panic", "blank", "angry", "worry")
    joy = mood in ("grin", "dance", "smug")
    dance = mood == "dance"
    bob = .025*sin(t*4) + (.16*abs(sin(t*8)) if dance else .028*talk)
    recoil = sin(min(1, u*3.8)*pi) if panic else 0
    tremble = .013*sin(t*48) if stressed else 0
    b = base @ pose(.14*sin(t*8) if dance else tremble, bob+.08*recoil,
                    rz=.18*sin(t*8) if dance else .022*sin(3*t))
    # Retro varsity jacket, striped ribbing, tee, headphone cups around his neck.
    ball(b, (0,-1.44,-.1), (.76,.92,.46), TEAL)
    ball(b, (0,-1.15,.122), (.34,.63,.26), CREAM)
    ball(b, (0,-.71,0), (.27,.46,.28), SKIN)
    g.ring(b, (0,-.89,0), .32,.042, ORANGE, rx=1.28)
    for s in (-1,1):
        ball(b@pose(.36*s,-1.38,.165,rz=-s*.1), (0,0,0), (.288,.7,.24), TEAL)
        limb(g,b,(s*.192,-.91,.355),(s*.144,-1.83,.395),.019,CREAM)
        ear = b@pose(.385*s,-.94,.387,ry=s*.39,rz=-s*.36)
        for z,r,col in [(0,.239,INK),(.069,.213,ORANGE),(.117,.139,GOLD),(.133,.078,ORANGE)]:
            g.disc(ear,(0,0,z),r,.093,col)
    for i in range(3):
        ball(b, (.14,-1.32-i*.22,.421), .033, GOLD)
    box(b,(-.405,-1.38,.403),(.289,.16,.035),CREAM,.016)
    for s in (-1,1):
        for k in (-1,1):
            ball(b@pose(-.405+s*.074,-1.38+k*.022,.423,rz=s*k*.64),(0,0,0),(.048,.014,.008),INK)
    # Eye dart precedes the head turn. A raised chin and asymmetrical tilt signal confidence.
    roll = (.135 if mood=="smug" else -.09 if mood=="worry" else .042)*cos(t*2.15)+tremble
    h = b@pose(0,0,-.12*recoil,ry=look*.46+.027*sin(3*t),
               rx=(.137 if action in ("type","write") else -.095 if joy else 0)+.065*talk-.16*recoil,rz=roll)
    for s in (-1,1):
        ball(h, (.668*s,-.096,0),(.16,.214,.118),SKIN)
        ball(h, (.706*s,-.088,.081),(.088,.131,.044),"#b75339")
        ball(h, (.68*s,-.156,.113),(.054,.069,.028),SKIN)
    ball(h, (0,.016,0),(.712,.756,.633),SKIN,.21)
    # A dark, high curly quiff with a contrasting copper streak.
    ball(h,(0,.425,-.146),(.775,.58,.6),HAIR)
    for s in (-1,1):
        ball(h@pose(.612*s,.358,.077,rz=s*.24),(0,0,0),(.153,.396,.282),HAIR)
    for i in range(8):
        x = -.637+.18*i
        lock = h@pose(x,.575+.165*cos(x*2.7)+.049*sin(i*5)+.022*bob,
                      .157+.257*cos(2.5*x),rz=-.65+.25*sin(i))
        ball(lock,(0,0,0),(.195+.03*sin(i),.31+.036*cos(i*3),.218),HAIR,.64)
        if i in (1,2,5):
            ball(lock,(.039,.051,.196),(.037,.166,.027),"#673136" if i==5 else "#412034")
    for i in range(3):
        ball(h@pose(-.43+.13*i,.531+.047*i,.495,rz=-.54),(0,0,0),(.104,.237,.111),HAIR)
    blink = 1-.975*max(0,cos((t+.56)*2*pi/2.86))**155
    eyes = (1.17 if panic else .75 if mood=="smug" else .89 if stressed else 1)*blink
    for s in (-1,1):
        eye = h@pose(.254*s,.01,.574,ry=s*.35)
        if dance:
            g.ring(eye,(0,-.037,.087),.115,.023,INK,sweep=pi)
        else:
            ball(eye,(0,.008,0),(.181,.216*eyes,.067),LIP)
            ball(eye,(0,-.004,.007),(.177,.204*eyes,.072),"#fffbee")
            iris = eye@pose(.053*look+.007*sin(7*t),(-.038 if action in ("type","write") else .005)*eyes,
                            .064,scale=(.68 if panic else 1,eyes*(.68 if panic else 1),1))
            for y,z,r,c in [(0,0,.11,INK),(-.005,.009,.097,"#803d23"),(.012,.02,.081,INK)]:
                ball(iris,(0,y,z),(r,r*1.19,.023),c)
            for x,y,r in [(-.034,.061,.031),(.044,-.027,.014)]:
                ball(iris,(x,y,.043),(r,r,.009),CREAM,-1)
        tilt = (.46 if mood=="angry" else -.39 if stressed else -.14)*s
        height = (.33 if panic else .20 if mood=="angry" else .264)+.024*sin(5*t+s)+.024*talk
        if mood in ("smug","worry") and s==1:
            height += .067
        ball(eye@pose(0,height,-.02,rz=tilt),(0,0,0),(.16,.041,.044),HAIR)
        for j in range(3):
            ball(eye,(s*(.103+.048*j),-.245+.02*(j%2),-.04-.024*j),.014,"#a44d36")
    ball(h,(0,-.136,.608),(.102,.078,.094),"#e27d50")
    mouth = h@pose(.027 if mood=="smug" else 0,-.316,.566,rx=.416)
    size = .024+.087*talk+(.067 if panic else .024 if joy else 0)
    width = .083 if panic else .195 if joy else .143
    ball(mouth,(0,0,0),(width,size,.022),"#521526")
    if not panic:
        for s in (-1,1):
            sign = -1 if stressed else 1
            ball(mouth@pose(s*width*.86,sign*.021,.005,rz=s*sign*.51),(0,0,0),(.054,.017,.016),LIP)
    if talk>.19 or joy or panic:
        ball(mouth,(0,-size*.48,.021),(width*.61,size*.32,.008),"#fd7c82")
        ball(mouth,(0,size*.56,.019),(width*.81,size*.32,.008),CREAM)
    if stressed:
        for i,s in enumerate((-1,1,-1)):
            v = (t*1.29+i*.37)%1
            drop = h@pose(s*(.606+.09*v),.299-.89*v,.382,rz=s*.21,scale=.15+sin(v*pi))
            ball(drop,(0,0,0),(.047,.099,.048),"#58dffc",1)
            ball(drop,(-.018,.02,.042),(.01,.035,.012),"#ffffff",-1)
    # Two-link sleeves; hands converge on the paper before separating during the rip.
    for s in (-1,1):
        x,y,z = s*.71,-1.56,.435
        if action=="type":
            x,y,z = s*.39,-1.474+.048*sin(31*t+s),.806
        if action=="tear":
            pull = ease((u-.25)*5)
            x,y,z = s*(.453+.54*pull),-.991+s*.24*pull,.826
        if action=="write" and s==1:
            x,y,z = .38+.15*sin(t*11),-.97+.075*cos(t*23),.802
        if action=="cheer" or dance:
            x,y,z = s*(.92+.12*sin(t*7)), -.39+s*.33*sin(t*8), .3
        if action=="shrug" or (action=="point" and s==1):
            x,y,z = s*.926,-.924+.08*sin(t*5),.538
        if action=="head":
            x,y,z = s*.708,.061+tremble,.356
        elbow = (s*(.827 if y<-.8 else 1.027),-1.34 if y<-.72 else -.839,.218)
        limb(g,b,(s*.555,-1.072,0),elbow,.199,TEAL)
        limb(g,b,elbow,(x,y,z),.147,CREAM)
        hand = b@pose(x,y,z,rz=-s*.21+sin(t*5)*.085)
        ball(hand,(0,.059,.06),(.151,.136,.11),SKIN)
        for k in range(4):
            raised = action=="shrug" or (action=="point" and s==1 and k==0)
            ball(hand,((k-1.5)*.067,.20 if raised else .116,.115),
                 (.043,.144 if raised else .07,.063),SKIN)
        ball(hand,(-s*.129,.057,.122),(.066,.087,.073),SKIN)
        if action=="write" and s==1:
            pencil = hand@pose(0,.124,.174,rz=-.32)
            box(pencil,(0,0,0),(.05,.568,.051),GOLD,.01)
            box(pencil,(0,.286,0),(.055,.067,.054),"#ff626c",.01)
            ball(pencil,(0,-.301,0),(.018,.039,.018),INK)


def robot(g, base, t, mood, talk, gesture):
    ball, box = g.ball, g.box
    scared = mood=="worry"
    shell = "#edf4fb"
    glow = GOLD if scared else LED
    b = base@pose(0,.063*sin(4*t),rz=.05*cos(3*t))
    ball(b,(0,-.812,-.05),(.321,.402,.289),shell,.76)
    g.ring(b,(0,-1.095,-.05),.217,.044,TEAL,rx=pi/2)
    for i in range(3):
        ball(b,(0,-1.18-i*.092,-.05),(.165-.047*i,.034,.12),SEA,-1)
    g.disc(b,(0,-.797,.216),.136,.044,INK)
    g.disc(b,(0,-.797,.247),.09,.032,SEA,-1)
    h = b@pose(0,.022*talk,ry=-.32+.129*sin(2.1*t),rz=(.158 if scared else -.087)+.058*sin(5*t))
    for s in (-1,1):
        g.disc(h,(s*.719,0,0),.236,.184,TEAL,ry=pi/2)
        g.disc(h,(s*.817,0,0),.164,.038,ORANGE,ry=pi/2)
        up = gesture=="point" and s==-1 or gesture=="shrug"
        arm = b@pose(s*(.602 if up else .437),-.595 if up else -.939+.064*sin(t*6+s),.15,rz=-s*(.65 if up else .26))
        ball(arm,(0,0,0),(.118,.222,.156),shell,.95)
        ball(arm,(0,.025,.142),(.052,.105,.026),ORANGE)
    aerial = h@pose(.33,.43,0,rz=-.23+.1*sin(8*t))
    box(aerial,(0,.133,0),(.047,.34,.047),INK,.02)
    ball(aerial,(0,.309,0),.096,ORANGE,1)
    ball(aerial,(-.026,.338,.082),.027,CREAM,-1)
    box(h,(0,0,0),(1.473,1.022,.832),shell,.35,.72)
    box(h,(0,0,.31),(1.319,.882,.332),"#253454",.16,.68)
    box(h,(0,0,.394),(1.241,.798,.202),"#0d1e36",.097,.25)
    blink = .045+.955*(1-max(0,cos((t-.37)*pi*2/3.7))**140)
    for s in (-1,1):
        eye = h@pose(s*.257-.028,.066,.503,rz=s*(-.39 if scared else .074))
        tired = mood=="dry" and s==1
        ball(eye,(0,0,0),(.109 if tired else .081,(.046 if tired else .145)*blink,.022),glow,-1)
        if scared:
            ball(eye,(0,.215,0),(.125,.021,.015),glow,-1)
        for j in range(3):
            ball(h,(s*(.371+.047*j),-.128,.504),(.013,.036,.009),"#ff9c76",-1)
    for i in range(-3,4):
        length = .014+.078*talk*(.65+.35*cos(t*30+i*1.57))
        ball(h,(.039*i,-.175+(.005*i*i if mood=="happy" else -.004*i*i if scared else 0),.509),
             (.014,length,.013),glow,-1)


# Chintu mood, gesture and Bot's expression follow the dialogue, not the speaker index.
ACTING = [
    ("grin:point", "smug:idle", "worry:shrug", "shock:head", "angry:tear", "panic:head"),
    ("worry:type", "smug:idle", "angry:point", "grin:idle", "smug:point", "blank:shrug"),
    ("grin:type", "smug:idle", "dance:cheer", "panic:type", "blank:idle", "panic:shrug"),
    ("smug:type", "shock:idle", "angry:shrug", "worry:type", "grin:cheer", "blank:idle"),
    ("grin:idle", "smug:type", "panic:head", "angry:point", "worry:idle", "blank:shrug"),
    ("grin:cheer", "worry:idle", "shock:idle", "blank:idle", "worry:point", "smug:idle"),
    ("smug:point", "panic:write", "worry:write", "dance:cheer", "grin:idle", "smug:point"),
]


class Duo(Cast):
    def __init__(self):
        Studio3D.__init__(self,1080,1296,CLAY)

    def play(self, part, i, t, u, speaker, level, acting=None):
        self.begin()
        mood, gesture = acting or ACTING[part-1][i].split(":")
        solo = (part==6 and i in (1,2,3)) or (part==7 and i in (1,2,3))
        close = (part,i) in {(1,2),(2,2),(3,2),(4,2),(5,2),(6,3),(7,2)}
        if part==1 and i==4 and u>.49:
            mood, gesture = "panic","head"
        if part==2 and i==4 and u>.53:
            mood, gesture = "shock","idle"
        if part==1 and i==3 and u<.22:
            mood, gesture = "smug","idle"
        if part==3 and i==3 and u<.33:
            mood = "grin"
        if part==4 and i==4 and u<.21:
            mood, gesture = "worry","type"
        size = (1.52 if close else 1.27 if solo else 1.06)+.044*sin(pi*u)
        x = -.17 if close or solo else -.837
        y = .05 if close else .182
        look = .62 if speaker=="bot" else .22+.29*sin(t*1.9)
        if part==3 and i==4:
            look = -.58+1.65*ease((u-.39)*1.77)
        if part==1 and i==4:
            look = .34-1.43*ease((u-.41)*5)
        if part==6 and i==3:
            look = .05
        if part==7 and i==4:
            look = .85
        student(self,pose(x,y,scale=size),t,u,mood,gesture,look,level if speaker=="chintu" else 0)
        if not solo and not close:
            worried = part==7 and i==4
            scale = (.98 if speaker=="bot" else .837)+.035*cos(3*t)
            ox = 1.02+(.86*(1-ease(u*3.6)) if worried else 0)
            expression = "worry" if worried else "dry" if i==5 or mood=="angry" else "happy"
            robot(self,pose(ox,.087+.041*sin(t*3),scale=scale),t,expression,
                  level if speaker=="bot" else 0,"shrug" if i==5 else "point" if speaker=="bot" else "idle")
        return self.finish()
