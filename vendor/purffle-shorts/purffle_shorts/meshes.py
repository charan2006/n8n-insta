"""Small headless 3D product studio. Model units are world coordinates, +Z towards the lens."""
from __future__ import annotations

import math
from functools import lru_cache

import moderngl as gl
import numpy as np
from PIL import Image


VERTEX = """
#version 330
uniform mat4 model;
uniform mat3 normals;
uniform float aspect;
in vec3 position;
in vec3 normal;
in vec2 uv;
out vec3 p;
out vec3 n;
out vec2 tex;
void main(){
    p=(model*vec4(position,1.)).xyz;
    n=normals*normal;
    tex=uv;
    gl_Position=vec4(p.x*3.8,p.y*3.8*aspect,-p.z,8.-p.z);
}
"""

FRAGMENT = """
#version 330
in vec3 p;
in vec3 n;
in vec2 tex;
out vec4 color;
uniform vec3 pigment;
uniform float polish;
uniform int surface;
uniform sampler2D label;
float strip(vec3 r, vec3 axis, float width){
    return 1.-smoothstep(width*.28,width,abs(dot(r,normalize(axis))));
}
void main(){
    vec3 N=normalize(n);
    vec3 V=normalize(vec3(0,0,8)-p);
    vec3 R=reflect(-V,N);
    float rim=pow(1.-clamp(dot(N,V),0.,1.),3.);
    float key=max(dot(N,normalize(vec3(-.6,.86,.72))),0.);
    float bounce=max(dot(N,normalize(vec3(.9,-.22,.4))),0.);
    vec3 albedo=pigment;
    if(surface>0) albedo=texture(label,tex).rgb;
    vec3 studio=vec3(1.,.95,.88)*strip(R,vec3(.88,0.2,.64),.33)*smoothstep(-.02,.52,R.y)
              +vec3(.94,.76,.51)*strip(R,vec3(.94,.1,-.64),.17)
              +vec3(.9,.95,1.)*strip(R,vec3(-.1,.92,-.73),.22)
              +vec3(1.,.35,.21)*smoothstep(.64,.97,-R.y);
    vec3 diffuse=vec3(.39,.35,.4)+key*vec3(.81,.81,.8)+bounce*vec3(.5,.39,.36);
    vec3 rgb=albedo*diffuse*.93+studio*polish*(.37+.45*albedo)
             +rim*vec3(.98,.72,.51)*(.46+polish*.32);
    if(surface==1) rgb=albedo+.07*studio+.08*rim;
    if(polish<0.) rgb=albedo;
    vec3 excess=max(vec3(0.),rgb-.86);
    color=vec4(min(rgb,vec3(.86))+.14*excess/(.14+excess),1.);
}
"""


def pose(x=0, y=0, z=0, *, rx=0, ry=0, rz=0, scale=1):
    """Column-vector transform with local X, then Y, then Z rotations, in radians."""
    a, b, c = math.cos(rx), math.cos(ry), math.cos(rz)
    i, j, k = math.sin(rx), math.sin(ry), math.sin(rz)
    out = np.array([[c*b, c*j*i-k*a, c*j*a+k*i, x],
                    [k*b, k*j*i+c*a, k*j*a-c*i, y],
                    [-j, b*i, b*a, z], [0, 0, 0, 1]], dtype="f4")
    out[:3, :3] *= scale
    return out


def grid(points, normals, uv):
    v = np.concatenate((points, normals, uv), axis=-1)
    return np.stack((v[:-1, :-1], v[1:, :-1], v[1:, 1:], v[:-1, :-1], v[1:, 1:], v[:-1, 1:]),
                    axis=2).reshape(-1, 8)


def rounded(w, h, d, r):
    """A bevelled solid, made by projecting tessellated face edges onto a rounded box."""
    half = np.array([w, h, d]) / 2
    r = min(r, half.min() * .999)
    core = half - r
    faces = []
    for axis in range(3):
        a, b = (axis + 1) % 3, (axis + 2) % 3
        def edge(idx):
            end = np.linspace(core[idx], half[idx], 6)
            return np.r_[-end[::-1], end]
        x, y = np.meshgrid(edge(a), edge(b))
        for side in (-1, 1):
            p = np.zeros((*x.shape, 3))
            p[..., axis], p[..., a], p[..., b] = side * half[axis], x, y
            closest = np.clip(p, -core, core)
            n = p - closest
            n /= np.linalg.norm(n, axis=-1, keepdims=True)
            faces.append(grid(closest + r*n, n, np.zeros((*x.shape, 2))))
    return np.concatenate(faces)


def revolution(kind, radius=1, sweep=math.tau):
    """Spheres, rounded cylinders, arcs and rings about the Z axis."""
    if kind == "sphere":
        steps = int(radius) if radius > 1 else 96
        t, a = np.meshgrid(np.linspace(0, math.tau, steps+1), np.linspace(-math.pi/2, math.pi/2, steps//2+1))
        p = np.stack((np.cos(t)*np.cos(a), np.sin(a), np.sin(t)*np.cos(a)), axis=-1)
        uv = np.stack((t/math.tau, .5-a/math.pi), axis=-1)
        return grid(p, p, uv)
    if kind == "ring":
        t, a = np.meshgrid(np.linspace(0, sweep, 81), np.linspace(0, math.tau, 15))
        n = np.stack((np.cos(t)*np.cos(a), np.sin(t)*np.cos(a), np.sin(a)), axis=-1)
        p = np.stack((np.cos(t), np.sin(t), t*0), axis=-1) + n*radius
    else:
        steps = 8 if radius == 1 else 4
        angles = np.linspace(0, math.pi/2, steps)
        a = np.r_[-math.pi/2, -angles[::-1], angles, math.pi/2]
        t, a = np.meshgrid(np.linspace(0, math.tau, 73 if radius == 1 else 33), a)
        n = np.stack((np.cos(t)*np.cos(a), np.sin(t)*np.cos(a), np.sin(a)), axis=-1)
        r = .93 + .07*np.cos(a)
        r[[0, -1]] = 0
        z = np.repeat(np.array([[-.88]*(steps+1) + [.88]*(steps+1)]).T, t.shape[1], axis=1) + .12*np.sin(a)
        p = np.stack((r*np.cos(t), r*np.sin(t), z), axis=-1)
    return grid(p, n, np.zeros((*t.shape, 2)))


def panel(w, h, r):
    # A flat, rounded display with UVs in Pillow's top-down convention.
    edge = []
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for a in np.linspace(i*math.pi/2, (i+1)*math.pi/2, 13):
            x, y = sx*(w/2-r)+r*math.cos(a), sy*(h/2-r)+r*math.sin(a)
            edge.append([x, y, 0, 0, 0, 1, .5+x/w, .5-y/h])
    return np.array([[[0, 0, 0, 0, 0, 1, .5, .5], edge[i-1], v] for i, v in enumerate(edge)])


@lru_cache(maxsize=128)
def pigment(hexcode):
    return tuple(int(hexcode[i:i+2], 16)/255 for i in (1, 3, 5))


class Studio3D:
    def __init__(self, width, height, fragment=FRAGMENT):
        self.ctx = gl.create_standalone_context(backend="egl", require=330)
        self.ctx.enable(gl.DEPTH_TEST)
        self.program = self.ctx.program(vertex_shader=VERTEX, fragment_shader=fragment)
        self.program["aspect"].value = width/height
        self.size = width, height
        self.ms = self.ctx.simple_framebuffer(self.size, components=4, samples=4)
        self.image = self.ctx.simple_framebuffer(self.size, components=4)
        self.geometry = {}
        self.textures = {}
        self.white = self.ctx.texture((1, 1), 3, b"\xff\xff\xff")

    def begin(self):
        self.ms.use()
        self.ms.clear(0, 0, 0, 0)
        self.white.use()

    def finish(self):
        self.ctx.copy_framebuffer(self.image, self.ms)
        # MSAA resolves transparent edges to premultiplied alpha.
        pixels = self.image.read(components=4, alignment=1)
        return Image.frombytes("RGBa", self.size, pixels, "raw", "RGBa", 0, -1).convert("RGBA")

    def close(self):
        self.ctx.release()

    def draw(self, shape, matrix, color, shine, texture=None, surface=0):
        if shape not in self.geometry:
            kind, *params = shape
            if kind == "box":
                vertices = rounded(*params)
            elif kind == "screen":
                vertices = panel(*params)
            else:
                vertices = revolution(*shape)
            buf = self.ctx.buffer(vertices.astype("f4").tobytes())
            self.geometry[shape] = self.ctx.vertex_array(self.program, [(buf, "3f 3f 2f", "position", "normal", "uv")])
        if texture is not None:
            if texture not in self.textures:
                im = texture()
                tex = self.ctx.texture(im.size, 3, im.convert("RGB").tobytes(), alignment=1)
                tex.build_mipmaps()
                tex.repeat_x = tex.repeat_y = False
                self.textures[texture] = tex
            self.textures[texture].use()
        p = self.program
        p["model"].write(matrix.T.tobytes())
        p["normals"].write(np.linalg.inv(matrix[:3, :3]).tobytes())
        p["pigment"].value = pigment(color)
        p["polish"].value = shine
        p["surface"].value = surface
        self.geometry[shape].render()

    def box(self, parent, xyz, size, color, r=.05, shine=.34, **angles):
        self.draw(("box", *size, r), parent @ pose(*xyz, **angles), color, shine)

    def ball(self, parent, xyz, size, color, shine=.38, texture=None):
        self.draw(("sphere",), parent @ pose(*xyz, scale=size), color, shine, texture, 2 if texture else 0)

    def disc(self, parent, xyz, radius, depth, color, shine=.4, **angles):
        self.draw(("disc",), parent @ pose(*xyz, scale=(radius, radius, depth/2), **angles), color, shine)

    def ring(self, parent, xyz, radius, tube, color, shine=.5, sweep=math.tau, **angles):
        self.draw(("ring", tube/radius, sweep), parent @ pose(*xyz, scale=radius, **angles), color, shine)

    def screen(self, parent, xyz, size, radius, texture):
        self.draw(("screen", *size, radius), parent @ pose(*xyz), "#ffffff", 0, texture, 1)
