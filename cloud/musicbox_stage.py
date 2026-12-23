"""Cel-shaded miniature on a garden bench. Y points up; the cylinder turns around X."""
from bisect import bisect_right
from functools import lru_cache
from math import cos, sin, pi, tau, radians
from pathlib import Path
import random
import subprocess
import sys

import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import purffle_shorts
from purffle_shorts.meshes import pose, pigment, rounded, revolution, grid

W, H = 1080, 1920
GOLD, HONEY, LIGHT = "#eeb45f", "#cb7a34", "#ffdb83"
TEAL, DEEP, RED = "#307975", "#203f47", "#bd4e40"
SILVER, IRON, DARK = "#dddcd0", "#8398a3", "#34434e"
MINT = "#55ffcc"

VERTEX = """
#version 330
uniform mat4 camera, sun, model;
in vec3 position, normal;
out vec3 n, p, shade;
void main() {
    vec4 pos = model*vec4(position,1);
    p = pos.xyz;
    n = transpose(inverse(mat3(model)))*normal;
    shade = (sun*pos).xyz*.5+.5;
    gl_Position = camera*pos;
}
"""

PAINT = """
#version 330
uniform vec3 dye, eye;
uniform int material;
uniform sampler2D grain;
uniform sampler2DShadow shadows;
in vec3 n,p,shade;
layout(location=0) out vec4 color;
layout(location=1) out vec4 geom;
void main() {
    vec3 N=normalize(n), V=normalize(eye-p), L=normalize(vec3(-.63,1.,.39));
    float d=dot(N,L), lit=smoothstep(-.03,.12,d);
    vec3 R=reflect(-V,N);
    float s=0.;
    if(max(abs(shade.x-.5),abs(shade.y-.5))<.499) {
        for(int i=-1;i<2;i++) for(int j=-1;j<2;j++)
            s+=texture(shadows,vec3(shade.xy+vec2(i,j)*.00053,shade.z-.00034-.0006*(1.-d)))/9.;
    } else s=1.;
    vec3 base=dye;
    vec2 uv=p.xz+vec2(.25,.76)*p.y;
    vec3 paper=texture(grain,uv*.27).rgb;
    if(material==2 || material==3){
        vec2 q=material==2?uv:vec2(p.z+.6*p.y,p.x);
        q.x+=.017*sin(q.y*2.+q.x*8.)+.04*paper.g;
        vec3 g=texture(grain,q*vec2(.97,.25)).rgb;
        base*=.89+.14*g.r+.11*g.b;
        base*=1.-.07*smoothstep(.82,.91,sin(q.x*53.+g.r*5.));
    }
    if(material==4) base*=.72+.55*paper.g;
    vec3 c=base*(.76+.09*N.y+.055*d+.11*lit+.035*smoothstep(.86,.92,d));
    c*=mix(vec3(.79,.735,.745),vec3(1.),s);
    if(material==1) {
        float a=dot(R,vec3(.31,.78,-.5));
        float strip=smoothstep(.14,.16,a)*(1.-smoothstep(.37,.41,a));
        c*=.97+.11*a-.135*(1.-smoothstep(-.4,-.37,a));
        c+=vec3(1.,.968,.81)*(.135*strip+.25*smoothstep(.91,.97,dot(R,L))
           +.18*(1.-smoothstep(.02,.05,abs(a-.47)))+.08*pow(1.-max(0.,dot(N,V)),4.))*(.44+.56*s);
    }
    c*=.963+.073*paper.r;
    if(material==5)c=base;
    float far=smoothstep(8.,27.,length(p));
    color=vec4(mix(c,vec3(.88,.84,.69),.32*far),1.);
    geom=vec4(N*.5+.5,gl_FragCoord.w);
}
"""

# Ink narrow silhouettes and contact lines from normal and reciprocal depth.
INK = """
#version 330
uniform sampler2D picture, normals, grain;
in vec2 uv;
out vec4 frag;
void main(){
    vec4 a=texture(normals,uv);
    float edge=0.,ao=0.;
    for(int i=0;i<8;i++){
        float theta=float(i)*.785398;
        vec2 off=vec2(cos(theta),sin(theta))/vec2(textureSize(picture,0));
        vec4 b=texture(normals,uv+off*1.12);
        edge=max(edge,max(smoothstep(.012,.035,abs(b.a-a.a)/max(.0001,a.a)),
                          smoothstep(.37,.66,length(b.rgb-a.rgb))));
        float dz=texture(normals,uv+off*9.).a-a.a;
        ao+=smoothstep(.003,.021,dz/max(a.a,.001))*(1.-smoothstep(.03,.12,dz))*.016;
    }
    vec3 c=texture(picture,uv).rgb*(1.-ao);
    c=mix(c,vec3(.175,.092,.085),edge*.78*smoothstep(.025,.089,a.a));
    c=mix(c,vec3(.96,.78,.60),.054);
    c*=1.03-.21*dot(uv-.5,uv-.5);
    c+=.039*(texture(grain,uv*vec2(1.8,3.2)).r-.5);
    frag=vec4(c,1);
}
"""


def ease(v):
    v = max(0, min(1, v))
    return v*v*(3-2*v)


def view(direction, target, dist):
    w = np.array(direction)/np.linalg.norm(direction)
    u = np.cross((0, 1, 0), w)
    u /= np.linalg.norm(u)
    camera = np.eye(4)
    camera[:3, :3] = [u, np.cross(w, u), w]
    eye = np.array(target)+dist*w
    camera[:3, 3] = -camera[:3, :3]@eye
    return camera, eye


def grain():
    rng = np.random.default_rng(668)
    def layer(w, h):
        small = Image.fromarray(rng.integers(0, 256, (h, w), dtype=np.uint8))
        return small.resize((640, 640), Image.Resampling.BICUBIC)
    return Image.merge("RGB", (layer(640, 640), Image.blend(layer(11, 11), layer(55, 55), .39),
                               Image.blend(layer(153, 5), layer(380, 17), .4)))


class Bench:
    def __init__(self):
        size = getattr(self, "size", (W, H))
        shadow_size = 2048 if size[0] == W else 1024
        self.ctx = ctx = gl.create_standalone_context(**({} if sys.platform == "darwin" else {"backend": "egl"}))
        self.paint = ctx.program(vertex_shader=VERTEX, fragment_shader=PAINT)
        self.depth = ctx.program(vertex_shader=VERTEX, fragment_shader="#version 330\nvoid main(){}")
        self.ink = ctx.program(vertex_shader="""#version 330
            out vec2 uv;
            void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,0,1);}
        """, fragment_shader=INK)
        self.quad = ctx.vertex_array(self.ink, [])
        self.canvas = ctx.texture(size, 4)
        self.normals = ctx.texture(size, 4, dtype="f2")
        self.stage = ctx.framebuffer([self.canvas, self.normals], ctx.depth_renderbuffer(size))
        self.output = ctx.simple_framebuffer(size)
        self.shadow = ctx.depth_texture((shadow_size, shadow_size))
        self.shadow.repeat_x = self.shadow.repeat_y = False
        self.map = ctx.framebuffer(depth_attachment=self.shadow)
        self.paper = ctx.texture((640, 640), 3, grain().tobytes())
        self.paper.build_mipmaps()
        self.ink["picture"], self.ink["normals"], self.ink["grain"] = 0, 1, 2
        self.paint["grain"], self.paint["shadows"] = 2, 3
        sun = np.diag([.134, .134, -.055, 1])@view((-.63, 1., .39), (0, 0, 0), 0)[0]
        for prog, name in [(self.depth, "camera"), (self.paint, "sun")]:
            prog[name].write(sun.T.astype("f4").tobytes())
        self.objects = []
        self.garden()
        self.fixed = self.objects

    @lru_cache(maxsize=None)
    def mesh(self, shape):
        kind, *args = shape
        if kind == "box":
            arr = rounded(*args)
        elif kind == "spring":
            # One ribbon, with a constant number of vertices for all wind states.
            v = np.linspace(0, 1, 341)
            wind = args[0]/80
            a = v*tau*(3.34+wind*1.16)-.36
            r = .544-.45*v**(1-.34*wind)
            radial = np.stack([np.cos(a), np.zeros_like(a), -np.sin(a)], axis=1)
            center = r[:, None]*radial
            vert = np.broadcast_to((0., 1., 0.), radial.shape)
            faces = []
            for sign in (-1, 1):
                for n, w, h in [(radial, .015, .063), (vert, .063, .015)]:
                    side = vert if n is radial else radial
                    mid = center+n*sign*w
                    points = np.stack([mid-side*h, mid+side*h])
                    faces.append(grid(points, np.stack([sign*n]*2), np.zeros((2, len(v), 2))))
            arr = np.concatenate(faces)
        else:
            arr = revolution(kind, *args)
        buf = self.ctx.buffer(np.asarray(arr, "f4").tobytes())
        return (self.ctx.vertex_array(self.paint, [(buf, "3f 3f 8x", "position", "normal")]),
                self.ctx.vertex_array(self.depth, [(buf, "3f 20x", "position")]))

    def draw(self, shape, matrix, color, mat):
        self.objects.append((*self.mesh(shape), matrix.T.tobytes(), pigment(color), mat))

    def box(self, base, xyz, size, color, r=.03, mat=1, **rot):
        self.draw(("box", *size, r), base@pose(*xyz, **rot), color, mat)

    def disc(self, base, xyz, r, d, color, mat=1, **rot):
        self.draw(("disc", .9), base@pose(*xyz, scale=(r, r, d/2), **rot), color, mat)

    def ball(self, base, xyz, size, color, mat=1, **rot):
        self.draw(("sphere", 20), base@pose(*xyz, scale=size, **rot), color, mat)

    def ring(self, base, xyz, r, tube, color, mat=1, **rot):
        self.draw(("ring", tube/r), base@pose(*xyz, scale=r, **rot), color, mat)

    def screw(self, base, xyz, r=.08, color=SILVER, angle=.47):
        top = base@pose(*xyz, rx=-pi/2, rz=0)@pose(rz=angle)
        self.disc(top, (0, 0, 0), r, .039, color)
        for a in (0, pi/2):
            self.box(top, (0, 0, .02), (1.45*r, .25*r, .006), DARK, .003, rz=a)

    def garden(self):
        rng = random.Random(483)
        root = pose()
        self.box(root, (0, -2.8, 0), (65, .1, 65), "#98b461", mat=4)
        for i in range(-33, 34):
            x = i*.82
            self.box(root, (x, -.1, -10), (.794, 5.4+rng.random()*.25, .18),
                     rng.choice(["#92654c", "#754f3d", "#875943"]), .089, 2)
            self.ball(root, (x, 2.4+rng.random()*4, -14), (2.2, 2.3, 2.1),
                      rng.choice(["#618442", "#89a355", "#588052"]), 4)
        for y in (-1, 1.75):
            self.box(root, (0, y, -9.8), (52, .33, .16), "#684535", mat=3)
        for i in range(-8, 9):
            x = i*1.37+.18
            self.box(root, (x, -.175, .8), (1.35, .34, 12), rng.choice(
                ["#ba856c", "#ae7b64", "#bd9076", "#bd8b75"]), .052, 2)
            for z in (-4.7, -2.15, 2.41, 5.55):
                self.screw(root, (x, -.014, z), .08, "#928b81", rng.random()*3)
        # A pencil, striped screwdriver and loose brass hardware on the bench.
        for x, z, a, col in [(3.4, -2.72, 1.12, "#315b76"), (-2.2, 3.6, -1.29, "#edac41")]:
            tool = pose(x, .174, z, ry=a)
            self.disc(tool, (0, 0, .37), .059, 2.2, IRON)
            self.disc(tool, (0, 0, -.89), .178, 1.34, col, 0)
            self.box(tool, (0, 0, 1.49), (.15, .037, .19), SILVER)
            for p in (-1.43, -.59, -.4, -.26):
                self.disc(tool, (0, 0, p), .183, .08, "#ffdda3")
        for i in range(12):
            x, z = rng.choice([-1, 1])*rng.uniform(1.64, 3.88), rng.choice([-1, 1])*rng.uniform(2.22, 3.32)
            self.ring(root, (x, .036, z), .12, .032, GOLD if i%3 else IRON, rx=pi/2)
        pot = pose(-3.85, 0, -3.53)
        self.disc(pot, (0, .58, 0), .79, 1.15, "#bd6346", 0, rx=pi/2)
        self.disc(pot, (0, 1.05, 0), .9, .27, "#d98159", 0, rx=pi/2)
        self.disc(pot, (0, 1.19, 0), .81, .04, "#483127", 0, rx=pi/2)
        for i in range(40):
            stem = pot@pose(ry=2.4*i)
            self.ball(stem, (.51, rng.uniform(1.29, 1.93), 0), (.66, .13, .23),
                      rng.choice(["#548447", "#96b551", "#476f42"]), 4, rz=rng.uniform(-.42, 1.4))
        for i in range(7):
            petal = pot@pose(.66*cos(i), 2.12+.26*sin(i*4), .67*sin(i), rx=-.7, ry=.75*sin(i))
            for k in range(6):
                self.ball(petal@pose(rz=k*tau/6), (.18, 0, 0), (.17, .102, .053), "#fff0be", 0)
            self.ball(petal, (0, 0, .04), (.12, .12, .08), GOLD)

    def photograph(self, target, angle, elevation, width):
        alpha, beta = radians(angle), radians(elevation)
        direction = (sin(alpha)*cos(beta), sin(beta), cos(alpha)*cos(beta))
        camera, eye = view(direction, target, width*1.52)
        self.camera = np.array([[3.04, 0, 0, 0], [0, 1.71, 0, 0], [0, 0, -1.003, -.16],
                                [0, 0, -1, 0]])@camera
        self.paint["camera"].write(self.camera.T.astype("f4").tobytes())
        self.paint["eye"].value = tuple(eye)
        self.ctx.enable(gl.DEPTH_TEST)
        self.map.use()
        self.map.clear()
        for _, mesh, m, _, _ in self.objects:
            self.depth["model"].write(m)
            mesh.render()
        self.stage.use()
        self.stage.clear(.66, .82, .88, 0)
        self.paper.use(2)
        self.shadow.use(3)
        for mesh, _, m, color, material in self.objects:
            self.paint["model"].write(m)
            self.paint["dye"].value = color
            self.paint["material"].value = material
            mesh.render()
        self.ctx.disable(gl.DEPTH_TEST)
        self.output.use()
        self.canvas.use(0)
        self.normals.use(1)
        self.quad.render(vertices=3)
        return Image.frombytes("RGB", self.output.size, self.output.read(), "raw", "RGB", 0, -1)

    def gear(self, base, r, count, angle, color):
        g = base@pose(rx=-pi/2)@pose(rz=angle)
        self.disc(g, (0, 0, 0), r, .105, color)
        for j in range(count):
            self.box(g@pose(rz=tau*j/count), (r+.036, 0, 0), (.103, .1, .096), color, .014)
        for j in range(6):
            self.disc(g@pose(rz=tau*j/6), (.68*r, 0, .052), .165*r, .012, DEEP)
        self.disc(g, (0, 0, .065), r*.33, .09, HONEY)
        self.screw(base, (0, .114, 0), .08, SILVER, angle)

    def body(self, base):
        for x in (-2.62, 1.74):
            for z in (-1.51, 1.51):
                self.ball(base, (x, .15, z), (.22, .15, .22), HONEY)
                self.disc(base, (x, .235, z), .203, .064, GOLD, rx=pi/2)
        self.box(base, (-.435, .43, 0), (5.04, .407, 3.57), "#9e4e35", .104, 3)
        self.box(base, (-.435, .299, 0), (5.055, .045, 3.58), GOLD, .02)
        self.box(base, (-.435, .61, 0), (5.09, .093, 3.63), "#e1a062", .042, 3)
        self.box(base, (-.435, .663, 0), (4.84, .052, 3.38), HONEY)
        self.box(base, (-.435, .696, 0), (4.756, .067, 3.30), TEAL, .03, 0)
        self.box(base, (-.435, .741, 0), (4.50, .055, 3.08), DEEP)
        for x in (-2.71, 1.84):
            for z in (-1.54, 1.54):
                self.screw(base, (x, .733, z), .091, GOLD, x+z)
            self.box(base, (x, .443, 1.784), (.31, .281, .047), GOLD)
            self.disc(base, (x, .435, 1.824), .067, .047, HONEY)
        # Enamel inlay along the front of the case.
        self.box(base, (-.435, .44, 1.787), (3.82, .217, .022), DEEP)
        for j in range(-7, 8):
            self.box(base, (-.435+j*.241, .438, 1.81), (.085, .085, .014),
                     LIGHT if j%2 else RED, .008, rz=pi/4)

    def spring(self, base, t, i, u):
        p = base@pose(-2.213, 1.029, .815)
        self.disc(p, (0, -.108, 0), .64, .28, HONEY, rx=pi/2)
        self.disc(p, (0, .038, 0), .6, .027, DARK, rx=pi/2)
        self.ring(p, (0, .088, 0), .593, .053, LIGHT, rx=pi/2)
        wind = ease((t-self.starts[2]+.14)/1.88)-ease((t-self.starts[3])/3)
        spin = tau*1.52*wind
        self.gear(p@pose(0, -.136, 0), .62, 20, spin/4, GOLD)
        self.gear(base@pose(-2.213, .892, -.324), .427, 14, .17-spin*20/56, "#e88a55")
        self.gear(base@pose(-2.213, .889, -1.123), .279, 10, spin/2, LIGHT)
        # An exposed spiral of tempered steel winds in towards the spindle.
        self.draw(("spring", round(80*wind)), p@pose(0, .111, 0), SILVER, 1)
        self.disc(p, (0, .23, 0), .096, .49, HONEY, rx=pi/2)
        key = p@pose(0, .45, 0, ry=spin-.25)
        self.disc(key, (0, 0, 0), .14, .12, GOLD, rx=pi/2)
        self.box(key, (0, .239, 0), (.132, .44, .144), GOLD)
        for side in (-1, 1):
            self.ring(key, (side*.24, .411, 0), .236, .069, GOLD)
        self.disc(key, (0, .367, 0), .122, .16, GOLD)
        self.ball(key, (0, .367, .094), (.078, .078, .033), RED)

    @staticmethod
    def x(k):
        return (k-5)*.251

    def machine(self, t, i, u):
        self.objects = self.fixed.copy()
        base = pose()
        self.body(base)
        self.spring(base, t, i, u)
        lift = 1.24*(1-ease((t-.06)/1.03)) + .91*max(0, sin(pi*u))**2*(i == 4)
        if i == 12:
            lift = 1.24*ease((u-.83)/.17)
        drum = base@pose(0, 1.46+lift, -.448)
        for side in (-1, 1):
            x = side*1.65
            self.box(base, (x, 1.09, -.448), (.195, .665, .68), TEAL, .079)
            self.box(base, (x, .855, -.448), (.25, .18, 1.021), HONEY)
            self.disc(base, (x, 1.46, -.448), .342, .193, GOLD, ry=pi/2)
            self.disc(base, (x+.11*side, 1.46, -.448), .208, .08, DARK, ry=pi/2)
            self.screw(base, (x, .965, -.052), .078)
        self.disc(drum, (0, 0, 0), .127, 3.97, IRON, ry=pi/2)
        self.disc(drum, (0, 0, 0), .637, 2.89, GOLD, ry=pi/2)
        for side in (-1, 1):
            x = side*1.427
            self.disc(drum, (x, 0, 0), .668, .115, HONEY, ry=pi/2)
            self.disc(drum, (x*1.048, 0, 0), .652, .03, LIGHT, ry=pi/2)
            self.disc(drum, (x*1.062, 0, 0), .493, .065, RED, ry=pi/2)
            self.disc(drum, (x*1.073, 0, 0), .344, .04, GOLD, ry=pi/2)
            self.disc(drum, (x*1.39, 0, 0), .154, .078, GOLD, ry=pi/2)
        for k in range(12):
            self.ring(drum, (self.x(k-.5), 0, 0), .634, .005, HONEY, ry=pi/2)

        # Pose a fixed pattern on the drum; retime the rotation to the narration.
        # The centre line at angle zero is where a peg meets the tip.
        timeline = [e[0] for e in self.events]
        angles = [3.16, 3.72, 4.28, 4.84, 5.4, 8.9, 8.9+tau, 17.23, 18.32,
                  4*tau, 4*tau+.62, 4*tau+1.24, 4*tau+1.86,
                  5*tau, 5*tau+.62, 5*tau+1.24, 5*tau+1.86]
        timeline[0:0] = [0, self.starts[1]]
        angles[0:0] = [-1.91, .28]
        timeline.extend([self.starts[-1]])
        angles.append(7*tau-1.91)
        turn = np.interp(t, timeline, angles)
        edit_start = self.starts[10]
        if edit_start < t < self.events[-4][0]:
            left = np.interp(edit_start, timeline, angles)
            stop = 4*tau+2.41
            turn = left+(stop-left)*ease((t-edit_start)/.72)
            turn += (5*tau-stop)*ease((t-self.starts[11]+.44)/(self.events[-4][0]-self.starts[11]+.44))
        spin = drum@pose(rx=-turn-.15)
        # The drive wheel and the axle share a shaft.
        for j in range(25):
            self.box(spin@pose(rx=tau*j/25), (-1.794, .492, 0), (.115, .145, .062), HONEY, .012)
        self.disc(spin, (-1.794, 0, 0), .476, .112, GOLD, ry=pi/2)
        for j in range(6):
            self.disc(spin@pose(rx=tau*j/6), (-1.857, .31, 0), .082, .016, DEEP, ry=pi/2)

        delta = ease((t-edit_start-.99)/1.18)
        raise_pin = ease((t-edit_start-.35)/.48)-ease((t-edit_start-2.19)/.54)
        pins = [(0, 2), (.62, 6), (1.24, 4+2*delta), (1.86, 9), (2.617, 5),
                (3.16, 3), (3.72, 6), (4.28, 8), (4.664, 0), (4.84, 7), (5.754, 10), (5.4, 4),
                (2.91, 9), (3.51, 1), (5.12, 2), (5.67, 8), (3.83, 0)]
        for j, (angle, k) in enumerate(pins):
            pin = spin@pose(rx=angle)
            focus = j == 2 and i == 10
            h = .704+(.396*raise_pin if focus else 0)
            self.disc(pin, (self.x(k), 0, h), .032, .167, DARK)
            self.ball(pin, (self.x(k), 0, h+.069), .041, MINT if focus else SILVER, 5 if focus else 1)
            if focus:
                self.marker = pin@np.array([self.x(k), 0, h+.062, 1])
        # The tapered clamp shortens the free length from left to right.
        self.box(base, (0, .976, .978), (3.086, .42, 1.27), TEAL, .07)
        self.box(base, (0, 1.191, .946), (2.95, .066, 1.215), DEEP)
        self.flashes = []
        for k in range(11):
            lag = min((t-on for on, note in self.events if k == note and t >= on), default=100)
            lead = min((on-t for on, note in self.events if k == note and t < on), default=100)
            length = 1.106-.054*k
            y = 1.41
            anchor = length+.255
            lift = .145*(1-ease(lead/.144))+.145*cos((63+k*2.2)*lag)*np.exp(-lag*6)
            tone = MINT if lag < .36 else SILVER
            if lag < .47:
                self.flashes.append((self.x(k), y+lift, lag))
            self.box(base, (self.x(k), 1.309, (anchor+1.56)/2), (.247, .199, 1.56-anchor),
                     HONEY, .016)
            tine = base@pose(self.x(k), y, anchor, rx=lift/length)
            self.box(tine, (0, 0, -length/2), (.192, .059, length+.024), tone, .012, 5 if lag < .36 else 1)
            self.box(base, (self.x(k), y, (anchor+1.57)/2), (.208, .101, 1.57-anchor), GOLD, .01)
        self.box(base, (0, 1.471, 1.464), (2.92, .116, .267), GOLD, .022)
        for k in (-1, 0, 1):
            self.screw(base, (k*1.216, 1.547, 1.462), .095, IRON, k+.33)

    def project(self, point):
        q = self.camera@point
        return (W*.5*(1+q[0]/q[3]), H*.5*(1-q[1]/q[3]))

    def accents(self, image, i, t, u):
        d = ImageDraw.Draw(image)
        for x, y, lag in self.flashes:
            px, py = self.project([x, y, .38, 1])
            for sign in (-1, 1):
                for j in range(2):
                    r = 24+lag*177+j*25
                    a = (px+sign*r-22, py-42, px+sign*r+22, py+42)
                    start = -57 if sign > 0 else 123
                    width = max(1, int((1-lag/.47)*9))
                    d.arc(a, start, start+114, "#255953", width+3)
                    d.arc(a, start, start+114, MINT, width)
        if i == 10 and .045 < u < .91:
            px, py = self.project(self.marker)
            r = 42+5*sin(t*10)
            for col, width in [("#1a554c", 11), (MINT, 7)]:
                d.ellipse((px-r, py-r, px+r, py+r), outline=col, width=width)
        if i in (2, 3) and .07 < u < .87:
            direction = 1 if i == 2 else -1
            for j in range(2):
                a = j*pi+direction*t*3
                points = [self.project([-2.213+.793*cos(v), 1.37, .815-.793*sin(v), 1])
                          for v in np.linspace(a, a+direction*1.96, 40)]
                for col, width in [("#245a4d", 16), (MINT, 11)]:
                    d.line(points, col, width, joint="curve")
                p = np.array(points[-1])
                v = p-np.array(points[-3])
                v /= np.linalg.norm(v)
                wing = np.array([-v[1], v[0]])*19
                d.polygon([tuple(p+24*v), tuple(p-12*v-wing), tuple(p-12*v+wing)], MINT, "#245a4d", 2)

    def frame(self, t):
        i = bisect_right(self.starts, t)-1
        u = (t-self.starts[i])/(self.starts[i+1]-self.starts[i])
        self.machine(t, i, u)
        # Each pair describes a dolly: x,y,z of focus, azimuth, elevation, frame width.
        shots = [
            [(-.28, 1.94, 0, 31, 39, 6.96), (-.43, 1.22, 0, 12, 53, 6.02)],
            [(-.38, 1.21, 0, -4, 67, 6.26), (-.43, 1.14, .13, -28, 28, 6.53)],
            [(-1.82, 1.37, .74, -40, 24, 3.91), (-2.17, 1.34, .74, -6, 69, 2.33)],
            [(-2.15, 1.26, .55, -19, 79, 2.49), (-1.93, 1.25, -.33, -66, 44, 2.82)],
            [(-.7, 1.49, -.35, -40, 25, 4.66), (0, 1.58, -.31, 13, 38, 3.99)],
            [(-.74, 1.85, -.22, -23, 49, 2.37), (.48, 1.81, -.11, 16, 28, 1.79)],
            [(.28, 1.52, .3, 47, 33, 2.67), (0, 1.46, .29, 41, 25, 1.12)],
            [(0, 1.42, .49, 23, 50, 1.62), (0, 1.41, .54, -12, 68, 2.13)],
            [(-.88, 1.4, .72, -8, 76, 1.99), (.94, 1.4, .73, 12, 64, 1.95)],
            [(-.18, 1.29, .36, -21, 39, 4.76), (0, 1.42, .33, -5, 54, 3.52)],
            [(-.22, 1.9, -.36, -37, 43, 2.67), (.14, 1.91, -.46, 32, 48, 2.27)],
            [(0, 1.46, .29, 6, 52, 3.52), (.13, 1.35, .22, 16, 44, 3.81)],
            [(-.32, 1.37, .31, -25, 30, 5.46), (-.28, 1.25, 0, 31, 39, 6.96)],
        ]
        a, b = shots[i]
        v = ease((u-.32)/.3) if i == 8 else ease(u)
        if i == 0:
            v = ease(u*1.79)
        q = np.array(a)+(np.array(b)-a)*v
        if i == 4:
            q[1] += .58*sin(pi*u)**2
        if i == 12:
            q[1] += .69*ease((u-.83)/.17)
        q[0] += .024*sin(t*2)
        im = self.photograph(q[:3], *q[3:])
        self.accents(im, i, t, u)
        return im


@lru_cache(maxsize=128)
def caption(text):
    font_file = str(Path(purffle_shorts.__file__).parent/"type/Outfit.ttf")
    def font(weight):
        f = ImageFont.truetype(font_file, 77 if weight == "Bold" else 73)
        f.set_variation_by_name(weight)
        return f
    plain, bold = font("Medium"), font("Bold")
    lines = [[]]
    for word in text.split():
        face = bold if "*" in word else plain
        color = "#ffd508" if "*" in word else "#fffaf0"
        word = word.strip("*")
        w = face.getlength(word)+17
        if sum(e[-1] for e in lines[-1])+w > 888:
            lines.append([])
        lines[-1].append((word, face, color, w))
    base = Image.new("RGBA", (W, 230))
    shadow = base.copy()
    for j, line in enumerate(lines):
        x, y = (W+17-sum(e[-1] for e in line))/2, 114+(j-(len(lines)-1)/2)*82
        for word, f, color, w in line:
            ImageDraw.Draw(shadow).text((x, y+5), word, "#260e01", f, anchor="lm", stroke_width=6)
            ImageDraw.Draw(base).text((x, y), word, color, f, anchor="lm", stroke_fill="#4c3025aa", stroke_width=1)
            x += w
    return Image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(6)), base)


def render(root, starts, ends, events, lines, preview):
    stage = Bench()
    stage.starts, stage.events = starts, events
    # Align phrase changes with the pauses in the recorded Hindi takes.
    cuts = {1: (.86, 2.39), 3: (1.08, 2.29), 7: (1.37, 2.23), 8: (.93, 2.62), 12: (1.11, 3.26)}
    def frame(t):
        img = stage.frame(t)
        i = bisect_right(starts, t)-1
        if t < ends[i]+.045:
            phrases = lines[i][1].split(" / ")
            weights = np.cumsum([len(p.replace("*", ""))**.86 for p in phrases])
            f = (t-starts[i])/(ends[i]-starts[i])
            index = bisect_right(cuts[i], t-starts[i]) if i in cuts else bisect_right(weights, weights[-1]*f)
            label = caption(phrases[min(len(phrases)-1, index)])
            img.paste(label, (0, 249), label)
        return img
    if preview:
        board = Image.new("RGB", (5*270, 3*480))
        times = [s+.54*(e-s) for s, e in zip(starts, ends)]+[events[5][0]+.075, events[11][0]+.12]
        for i, t in enumerate(times):
            im = frame(t)
            im.save(root/f"shot-{i}.jpg", quality=93)
            board.paste(im.resize((270, 480)), ((i%5)*270, (i//5)*480))
        board.save(root/"board.jpg", quality=93)
    else:
        out = Path("data/out/musicbox")
        out.mkdir(exist_ok=True, parents=True)
        with subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", "1080x1920", "-r", "30", "-i", "-", "-i", str(root/"mix.wav"),
                               "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-maxrate", "5700k",
                               "-bufsize", "7400k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                               "-movflags", "+faststart", str(out/"A-Song-in-a-Pin.mp4")], stdin=subprocess.PIPE) as proc:
            for j in range(round(starts[-1]*30)):
                proc.stdin.write(frame(j/30).tobytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("Encoding failed")
    stage.ctx.release()
