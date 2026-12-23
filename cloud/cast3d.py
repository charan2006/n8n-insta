"""Niko and Tara: original articulated clay presenters. +Z points toward the viewer."""
from math import sin, cos, pi
import numpy as np
from purffle_shorts.meshes import Studio3D, pose

CLAY = """
#version 330
in vec3 p;
in vec3 n;
in vec2 tex;
out vec4 color;
uniform vec3 pigment;
uniform float polish;
uniform int surface;
uniform sampler2D label;
void main() {
    vec3 N=normalize(n), V=normalize(vec3(0.,0.,8.)-p);
    vec3 key=normalize(vec3(-.64,.83,.8));
    float diff=dot(N,key)*.5+.5;
    float rim=pow(1.-clamp(dot(V,N),0.,1.),3.);
    float spec=pow(max(dot(N,normalize(key+V)),0.),24.);
    vec3 base=surface==0?pigment:texture(label,tex).rgb;
    vec3 rgb=base*mix(vec3(.46,.34,.43),vec3(1.13,1.08,1.02),smoothstep(.07,1.,diff));
    rgb+=vec3(.22,.18,.17)*spec*polish+vec3(1.,.74,.52)*rim*.14;
    rgb+=vec3(1.,.74,.46)*pow(max(dot(N,normalize(vec3(.83,.5,-.25))),0.),5.)*.39;
    color=vec4(polish<0.?base:rgb,1.);
}
"""

HAIR, DARK, WHITE, GOLD = "#2c1c33", "#1a1326", "#fff9ee", "#ffbc36"


def limb(g, parent, a, b, radius, color):
    delta = np.subtract(b, a)
    length = np.linalg.norm(delta)
    axis = delta/length
    u = np.cross(axis, (0, 0, 1))
    u /= np.linalg.norm(u)
    rot = pose()
    rot[:3, :3] = np.column_stack([u, np.cross(axis, u), axis])
    rot[:3, 3] = np.add(a, b)/2
    g.disc(parent @ rot, (0,0,0), radius, length, color)
    for p in (a, b):
        g.ball(parent, p, radius, color)


def character(g, base, female, t, speaking, mouth, turn, gesture, cloth):
    skin = "#d98358" if female else "#f2a06a"
    shade = "#b84f40" if female else "#d96750"
    hair = "#301d37" if female else "#321e28"
    look=getattr(g,"look",0)
    variant=0
    if look:
        code=look >> (12 if female else 0)
        variant=1+code%5
        skin=("#bd6544","#f2a469","#95543b","#ee9351","#d38054")[(code//5)%5]
        hair=("#251c26","#603324","#993f2a","#462342","#201937")[(code//25)%5]
        cloth=("#187960","#c23d49","#eabb27","#742ab0","#0c5499","#ca456f")[(code//125)%6]
    glasses=(not female) if not look else variant in (2,4)
    ball, ring, box = g.ball, g.ring, g.box
    side = 1 if female else -1
    nod = sin(5*t)*.036 + (.035*sin(12*t) if speaking else .02)
    body = base @ pose(y=.025*sin(t*4), rz=.032*sin(t*2))
    # Crewneck, jacket, collar and two little drawstrings.
    ball(body, (0,-.98,-.035), (.69,.85,.47), cloth)
    ball(body, (0,-.53,0), (.55,.26,.45), cloth)
    ball(body, (0,-.365,.015), (.25,.36,.25), skin)
    ring(body, (0,-.49,0), .315,.065, WHITE, rx=1.29)
    if not female:
        for s in (-1,1):
            limb(g,body,(s*.1,-.55,.409),(s*.14,-.91,.46),.019,WHITE)
            ball(body,(s*.14,-.93,.46),.033,GOLD)
    else:
        for i in range(3):
            ball(body, (0,-.69-i*.201,.438), .041, GOLD)
    h = body @ pose(0,.386,0, rx=nod+.025, ry=turn, rz=.055*sin(t*2.63)+side*.028)
    if female and variant not in (1,3):
        ball(h,(0,.01,-.285),(.816,.90,.625),hair)
        for s in (-1,1):
            ball(h@pose(s*.572,-.307,-.22,rz=s*.19),(0,0,0),(.266,.56,.31),hair)
        ball(h,(.34,.70,-.21),(.4,.366,.39),hair)
        ring(h,(.323,.62,-.175),.322,.046,GOLD,rx=1.23)
    for s in (-1,1):
        ball(h,(s*.668,-.068,0),(.155,.203,.132),skin)
        ball(h,(s*.709,-.066,.095),(.075,.112,.036),shade)
        if female:
            ball(h,(s*.706,-.201,.102),.061,GOLD,1)
    ball(h,(0,0,0),(.705,.751,.619),skin,.29)
    ball(h,(0,.353,-.116),(.734,.522,.585),hair)
    # Overlapping swept locks; rooted behind the forehead.
    for s in (-1,1):
        ball(h@pose(s*.607,.29,.103,rz=s*.28),(0,0,0),(.129,.341,.198),hair)
    if variant==1:
        ball(h,(0,.541,.044),(.755,.424,.666),cloth)
        ball(h,(0,.431,.544),(.711,.059,.411),cloth)
        ball(h,(0,.63,.656),.085,GOLD)
    elif variant==2:
        for i in range(7):
            ball(h,(-.618+i*.201,.493+.18*sin(i*.54),.31),(.187,.222,.204),hair)
    elif variant==3:
        for s in (-1,1):
            ball(h,(s*.688,.041,-.025),(.177,.257,.245),cloth)
            ball(h,(s*.793,.041,.041),(.078,.168,.178),GOLD)
        ring(h,(0,.083,-.076),.717,.064,cloth)
        ball(h,(0,.565,.238),(.654,.248,.326),hair)
    elif variant==4:
        ball(h,(0,.651,.029),(.748,.392,.648),cloth)
        ball(h,(0,.462,.059),(.761,.149,.669),cloth)
        ball(h,(0,.988,0),.15,WHITE)
    elif female:
        for s in (-1,1):
            ball(h@pose(s*.353,.492,.302,rz=-s*.627),(0,0,0),(.426,.215,.254),hair)
        for x in (.407,.52):
            box(h @ pose(x,.461,.554,rz=.47), (0,0,0), (.068,.219,.054), GOLD,.03)
    else:
        for i in range(5):
            ball(h @ pose(-.46+i*.225,.546+.086*sin(i*.87),.26+.134*sin(i*.87),rz=-.41),
                 (0,0,0),(.262,.234+.053*sin(i),.238),hair,.6)
    # Blinks, tracking pupils, catchlights, brows, nose, blush and smile.
    blink = 1-.957*max(0,cos(2*pi*(t+(.49 if female else 0))/3.07))**165
    for s in (-1,1):
        eye = h @ pose(s*.248,.008,.566,ry=s*.28)
        ball(eye,(0,0,0),(.131,.158*blink,.045),WHITE)
        gaze = turn*.118
        ball(eye,(gaze,0,.035),(.084,.111*blink,.035),"#432332")
        ball(eye,(gaze,.002,.061),(.063,.086*blink,.017),DARK)
        ball(eye,(gaze-.023,.041*blink,.079),(.023,.025*blink,.01),WHITE,-1)
        ball(eye,(gaze+.026,-.038*blink,.079),(.009,.009*blink,.009),WHITE,-1)
        brow = .225+.027*sin(6*t+s) + (.028 if speaking else 0)
        ball(eye@pose(0,brow,-.024,rz=-s*.13+nod),(0,0,0),(.121,.033,.04),HAIR)
        ball(h@pose(s*.419,-.165,.482,ry=s*.63,rx=.21),(0,0,0),(.103,.055,.024),shade,.2)
        if glasses:
            ring(eye,(0,0,.101),.205,.021,DARK)
    if glasses:
        ball(h,(0,.028,.68),(.082,.021,.019),DARK)
    ball(h,(0,-.116,.61),(.085,.078,.081),skin)
    lips = h @ pose(0,-.266,.581,rx=.36)
    opening = .026 + .073*mouth
    ball(lips,(0,0,0),(.129+.014*mouth,opening,.021),"#631f2b",.18)
    if mouth>.18:
        ball(lips,(0,-opening*.54,.018),(.071,opening*.27,.008),"#ff8c8e")
        ball(lips,(0,opening*.55,.019),(.099,opening*.255,.008),WHITE)
    for s in (-1,1):
        ball(lips @ pose(s*.111,.017,0,rz=s*.49),(0,0,0),(.034,.014,.013),"#732630")
    # The arm nearest the centre holds the phone, points, or waves.
    for s in (-1,1):
        inner = s == -side
        wave = inner and gesture == "wave"
        point = inner and gesture == "point"
        phone = inner and gesture == "phone"
        shoulder = (s*.469,-.69,.012)
        elbow = (s*(.76 if wave or point else .637),-.967,.249)
        wrist = (s*(.861+.1*sin(t*10) if wave else .946 if point else .367 if phone else .67),
                 -.425+.064*sin(t*5) if wave else -.594+.049*sin(t*5) if point else -.79 if phone else -1.37,
                 .508 if wave or point else .649 if phone else .306)
        limb(g,body,shoulder,elbow,.199,cloth)
        limb(g,body,elbow,wrist,.151,cloth)
        hand = body @ pose(*wrist,rz=.23*sin(t*10) if wave else -.38*s if point else 0)
        ball(hand,(0,.094,.04),(.154,.174,.114),skin)
        if wave or point:
            for j in range(4):
                raised = wave or j == (3 if s < 0 else 0)
                height = .262 if raised else .128
                ball(hand@pose((j-1.5)*.074,height,.036,rz=(1.5-j)*.09),(0,0,0),
                     (.044,.131 if raised else .072,.062),skin)
            ball(hand,(-s*.151,.127,.055),(.079,.107,.074),skin)
        if phone:
            mobile = hand @ pose(s*.081,.12,.083,rx=-.21,rz=-s*.16)
            box(mobile,(0,0,0),(.296,.513,.075),"#283269",.037)
            box(mobile,(0,0,.035),(.272,.488,.027),"#798afe",.013)
            for y in (.10,.18):
                ball(mobile,(-.075,y,.059),(.036,.036,.017),DARK)
            ball(mobile,(-s*.127,-.067,.053),(.052,.089,.051),skin)


class Cast(Studio3D):
    def __init__(self):
        super().__init__(1080, 940, CLAY)

    def ball(self, parent, xyz, size, color, shine=.38):
        # Preserve round silhouettes on closeups without tessellating tiny highlights like a globe.
        r = max(size) if isinstance(size,tuple) else size
        n = 64 if r>.51 else 40 if r>.23 else 26 if r>.10 else 16
        self.draw(("sphere", n), parent @ pose(*xyz,scale=size), color, shine)

    def disc(self, parent, xyz, radius, depth, color, shine=.4, **angles):
        self.draw(("disc", 2), parent @ pose(*xyz,scale=(radius,radius,depth/2),**angles),color,shine)

    def shot(self, t, scene, u, volume, palette, part):
        self.begin()
        for i in (0,1):
            speaking = scene%2 == i
            side = 1 if i else -1
            large = scene in (0,3)
            x = (1.00 if large else 1.086)*side
            scale = (1.16 if speaking else 1.01) if large else (.94 if speaking else .79)
            scale *= 1+.032*sin(pi*u)
            y = (-.104 if large else -.475)+(.058 if speaking else -.05)
            if scene==1:
                listen = sin(pi*u)**2
                if not speaking:
                    scale += .142*listen
                    y += .062*listen
                x -= side*.103*listen
            face = -side*(.055+.256*max(0,1-u*3) if speaking else .388)
            gesture = (("phone" if part%2 else "point") if scene == 0 else "point" if scene==1
                       else "phone" if scene==2 else "wave") if speaking else "phone" if scene==1 else "idle"
            character(self, pose(x,y,scale=scale), i, t, speaking, volume if speaking else 0,
                      face+.025*sin(t*4), gesture, palette[i])
        if scene == 0 and part:
            prop(self, part, t, u)
        return self.finish()


def prop(g, part, t, u):
    """A different foreground visual cue for each step of the trip."""
    m = pose(0,-.674+.05*sin(5*t),1.51,ry=.35*sin(3*t),rz=-.11+.09*sin(5*t),scale=.79+.065*sin(u*pi))
    ink, red, blue = "#172859","#ff493c","#435ef1"
    if part == 1:
        g.box(m,(0,.29,0),(.335,.22,.1),ink,.045)
        g.box(m,(0,0,0),(.827,.55,.32),GOLD,.087)
        for s in (-1,1):
            g.box(m,(s*.254,0,0),(.087,.587,.341),red,.031)
            g.ball(m,(s*.266,-.29,0),.064,ink)
        g.box(m,(0,0,.172),(.239,.133,.024),WHITE,.012)
    elif part == 2:
        for i in range(4):
            g.disc(m,(.011*i,-.219+i*.128,0),.342,.12,GOLD,rx=pi/2)
        g.ring(m,(0,.232,0),.218,.023,"#fff6b4",rx=pi/2)
    elif part == 3:
        g.ring(m,(0,.131,0),.229,.116,red)
        for s in (-1,1):
            limb(g,m,(s*.18,-.019,0),(0,-.346,0),.082,red)
        g.ring(m,(0,-.436,0),.254,.027,blue,rx=pi/2)
    elif part == 4:
        g.disc(m,(0,0,0),.389,.163,blue)
        g.disc(m,(0,0,.082),.328,.024,WHITE)
        for a,l in [(t*2,.238),(-.92,.159)]:
            limb(g,m,(0,0,.124),(sin(a)*l,cos(a)*l,.124),.024,ink)
        g.ball(m,(0,0,.143),.044,red)
    else:
        limb(g,m,(0,-.387,0),(0,.202,0),.029,ink)
        g.ring(m,(.095,-.387,0),.095,.028,ink,sweep=pi,rz=pi)
        for i in range(5):
            g.ball(m,((i-2)*.159,.13+.083*sin(i*pi/4),0),(.16,.177,.279),red if i%2==0 else GOLD)
