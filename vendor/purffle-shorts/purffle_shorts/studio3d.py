"""Portrait tutorial art direction: camera, chapter cards, highlights and single-pass output."""
from __future__ import annotations

import math
import os
import random
import subprocess
from functools import lru_cache, partial

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import ffmpeg, sfx
from .meshes import Studio3D, pose
from .products import COLORS, GOLD, IVORY, display, font, product
from .render import mix_audio, pick_music
from .utils import check_cancel

W, H = 1080, 1920
CREAM, WINE, RED = "#fff3df", "#210f18", "#a33343"
sin, cos, pi = math.sin, math.cos, math.pi


def ease(x):
    x = min(1., max(0., x))
    return x*x*(3-2*x)


def fitted(text, width, size, weight=880):
    f = font(size, weight)
    return font(max(12, int(size*width/f.getlength(text))), weight) if f.getlength(text)>width else f


def tracked(d, center, text, size, color, spacing=5):
    f = font(size, 700)
    x, y = center
    x -= (sum(f.getlength(c) for c in text)+spacing*(len(text)-1))/2
    for c in text:
        d.text((x, y), c, font=f, fill=color, anchor="lm")
        x += f.getlength(c)+spacing


def background():
    y, x = np.mgrid[:H, :W].astype("f4")
    x, y = x/W, y/H
    shade = np.exp(-((x-.51)**2*5.7+(y-.435)**2*14))
    streak = np.exp(-((x+y*.57-.56)**2*210))*np.maximum(.49-y, 0)
    streak += np.exp(-((x+y*.5-1.19)**2*300))*np.maximum(y-.3, 0)
    grain = np.random.default_rng(15).normal(0, 1.6, shade.shape)
    values = [12+shade*99+streak*65, 8+shade*24+streak*37, 13+shade*33+streak*32]
    im = Image.fromarray(np.stack([np.clip(ch+grain, 0, 255) for ch in values], axis=-1).astype("uint8"))
    d = ImageDraw.Draw(im, "RGBA")
    for r in (311, 371, 432):
        d.ellipse((540-r, 888-r, 540+r, 888+r), outline=(255, 217, 176, 25), width=2)
    for i in range(96):
        a = i*pi/48
        d.line([(540+cos(a)*r, 888+sin(a)*r) for r in (430, 443 if i%4==0 else 436)],
               fill=(255, 212, 173, 57), width=2)
    return im


@lru_cache(maxsize=2)
def headline(text):
    words = text.upper().split()
    split = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i]))-len(" ".join(words[i:]))),
                default=0)
    top, bottom = " ".join(words[:split]), " ".join(words[split:])
    im = Image.new("RGBA", (1000, 275))
    d = ImageDraw.Draw(im)
    if top:
        d.text((500, 63), top, font=fitted(top, 907, 110), anchor="mm", fill=CREAM)
    f = fitted(bottom, 834, 108)
    tag = Image.new("RGBA", (int(f.getlength(bottom))+78, 132))
    t = ImageDraw.Draw(tag)
    t.rounded_rectangle((0, 0, tag.width-1, tag.height-1), 25, fill="#a02e40", outline="#e58a73", width=3)
    t.text((tag.width/2, 61), bottom, font=f, anchor="mm", fill=CREAM)
    tag = tag.rotate(2, Image.Resampling.BICUBIC, expand=True)
    im.alpha_composite(tag, ((1000-tag.width)//2, 117 if top else 56))
    return im


@lru_cache(maxsize=4)
def caption(tokens, active):
    text = " ".join(tokens)
    f = fitted(text, 801, 66, 790)
    widths = [f.getlength(w) for w in tokens]
    gap = f.getlength(" ")+11
    label = Image.new("RGBA", (round(sum(widths)+gap*(len(tokens)-1))+78, 109))
    d = ImageDraw.Draw(label)
    d.rounded_rectangle((0, 0, label.width-1, 108), 26, fill=CREAM)
    x = 39
    for j, word in enumerate(tokens):
        if j==active:
            d.rounded_rectangle((x-12, 10, x+widths[j]+12, 98), 16, RED)
        d.text((x, 50), word, font=f, anchor="lm", fill=CREAM if j==active else WINE)
        x += widths[j]+gap
    return label


def stamp(im, label, x, y, scale=1):
    if abs(scale-1)>.001:
        label = label.resize((max(1, round(label.width*scale)), max(1, round(label.height*scale))),
                             Image.Resampling.LANCZOS)
    im.paste(label, (round(x-label.width/2), round(y-label.height/2)), label)


def motion(g, plan, t, local, u, screens, idx, exit_fx):
    """Start on the hero, reveal the second object, then move in on the demonstration."""
    g.begin()
    effect, a, b = plan["effect"], plan["hero"], plan["partner"]
    accent = COLORS[plan["accent"]]
    side = 1 if idx%2==0 else -1
    reveal = ease((u-.2)/.19)
    punch = ease((u-.56)/.12)
    open_up = ease(local/.53)
    tilt = .56*(1-open_up)+.35*cos(local*1.4)
    path = plan["path"]
    def axis(i):
        return ((1-u)**2*path[i]+2*u*(1-u)*path[i+2]+u*u*path[i+4]-50)/50
    lift = .069*sin(t*2.5)+.075*axis(1)
    zoom = 1+.07*sin(u*pi)-.17*exit_fx
    angle = .12*sin(t*1.6)+.08*axis(0)
    phase = 1-u if effect=="drain" else u
    if effect == "orbit":
        orbit = pose(rx=1.23, rz=-.29)
        g.ring(orbit, (0,0,0), 1.51, .012, GOLD)
        q = 2*pi*u*1.22-.66
        hero = pose(0, .025, ry=tilt, scale=zoom*(1.29-.27*reveal))
        partner = orbit @ pose(1.51*cos(q), 1.51*sin(q), 0, rx=-1.08, rz=.21*sin(q), ry=-.4, scale=.416)
    else:
        dist = .94+(.22*(u-.5) if effect=="repel" else -.19*(u-.5) if effect=="attract" else 0)
        x = -side*dist*reveal+.09*axis(0)
        y = lift+reveal*.36
        scale = (1.19-.39*reveal-.124*punch)*zoom
        hero = pose(x, y, .12-.33*punch, rx=.17+.109*cos(t*1.38),
                    ry=side*(tilt+.33*reveal+exit_fx), rz=angle, scale=scale)
        partner = pose(side*(.97-.106*punch), -.41+.082*cos(t*2), .36*punch,
                       rx=.18, ry=-side*(.42+.17*sin(t*1.74)+1-reveal), rz=-angle,
                       scale=(.637+.18*punch)*max(.01, reveal))
        if reveal>.15 and effect in ("transmit", "charge", "drain", "attract", "repel"):
            for j in range(12):
                v = (local*.75+j/12)%1
                g.ball(pose(), (x+(side*1.01-x)*v, y-(y+.45)*v+.105*sin(pi*2*v), -.1),
                       .016+.026*v, accent if j%3 else GOLD, -1)
        elif effect=="scan":
            g.box(pose(x, y, 0), (0, .64*sin(t*3), .73), (1.49, .021, .014), accent, .006, -1)
        elif effect=="pulse":
            for i in range(2):
                q = (t*.6+i*.5)%1
                g.ring(pose(x, y, -.5, rx=.2, scale=.54+.98*q), (0,0,0), 1, .009, accent)
    product(g, hero, a, t, phase, accent, screens[0], open_up)
    if reveal>.008 or effect=="orbit":
        product(g, partner, b, t, phase, accent, screens[1], reveal)
    return g.finish()


class Director:
    def __init__(self, shots, chunks, brand):
        self.shots, self.chunks, self.brand = shots, chunks, brand
        self.scene = self.chunk = 0
        self.base = background()
        self.g = Studio3D(W, 968)
        self.screens = [[partial(display, p["focus"], COLORS[p["accent"]], p[k]) for k in ("hero","partner")]
                        for _, p in shots]
        rng = random.Random(8)
        self.sparks = [(rng.randrange(56, 1024), rng.randrange(470, 1270), rng.uniform(.5, 2.9))
                       for _ in range(49)]
        self.headers = []
        for j, (_, plan) in enumerate(shots):
            head = Image.new("RGBA", (W, 138))
            d = ImageDraw.Draw(head)
            tag = "TECH BRIEF" if j==0 else "TAKEAWAY" if j+1==len(shots) else "HOW IT WORKS"
            tracked(d, (540, 98), f"{j+1:02}   /   {tag}", 27, GOLD, 6)
            self.headers.append(head)

    def frame(self, t):
        while self.scene+1<len(self.shots) and t>=self.shots[self.scene][0].end:
            # Each display has a per-shot texture. Retire it before the next shot.
            for texture in self.g.textures.values():
                texture.release()
            self.g.textures.clear()
            self.scene += 1
        i = self.scene
        span, plan = self.shots[i]
        local = t-span.start
        u = local/max(.001, span.duration)
        exit_fx = ease(1-(span.end-t)/.22) if i+1<len(self.shots) else 0
        im = self.base.copy()
        d = ImageDraw.Draw(im, "RGBA")
        for x, y, r in self.sparks:
            y = 470+(y-470-r*t*6)%800
            d.ellipse((x-r, y-r, x+r, y+r), fill=(255, 217, 164, int(85+67*sin(t*3+x))))
        n = len(self.shots)
        for k in range(n):
            left, right = 78+924*k/n, 78+924*(k+1)/n-9
            d.line((left, 124, right, 124), "#603942", 5)
            if k<=i:
                d.line((left, 124, right if k<i else left+(right-left)*u, 124), GOLD, 5)
        stamp(im, self.headers[i], 540, 157)
        entry = ease(local/.23)
        stamp(im, headline(plan["heading"]), 540, 371-20*(1-entry), .89+.11*entry-.09*exit_fx)
        stage = motion(self.g, plan, t, local, u, self.screens[i], i, exit_fx)
        mask = stage.getchannel("A").resize((135, 121)).filter(ImageFilter.GaussianBlur(3)).point(lambda x:x*.6)
        im.paste((12, 4, 7), (0, 459, W, 1427), mask.resize(stage.size))
        im.paste(stage, (0, 412), stage)
        # The detail label is a separate beat after the camera move.
        if u>.37:
            label = plan["focus"].upper()
            f = fitted(label, 600, 35, 730)
            half = int(f.getlength(label)/2)+54
            cy = 1282+round(33*(1-ease((u-.37)/.074)))
            d.rounded_rectangle((540-half, cy-35, 540+half, cy+35), 35, fill="#27101b", outline="#eab274", width=2)
            d.text((540, cy-3), label, font=f, anchor="mm", fill=IVORY)
        while self.chunk<len(self.chunks) and t>=self.chunks[self.chunk].end:
            self.chunk += 1
        if self.chunk<len(self.chunks):
            c = self.chunks[self.chunk]
            if t>=c.start:
                active = max((j for j, w in enumerate(c.words) if w.start<=t), default=0)
                stamp(im, caption(tuple(w.text for w in c.words), active), 540, 1448,
                      .95+.05*ease((t-c.start)/.077))
        if self.brand:
            tracked(d, (540, 1638), self.brand[:32].upper(), 24, "#ba948a", 4)
        return im


def render(out, settings, seconds, shots, chunks, voice, work, progress):
    events = sfx.events_for(scene_starts=[s.start for s,_ in shots[1:]], hook=True)
    fx = sfx.track(events, seconds, work/"effects.wav") if settings.sound_effects and settings.sfx_volume>0 else None
    audio = mix_audio(settings, voice, seconds, pick_music(settings), work, fx)
    return encode(out, settings, seconds, audio, lambda: Director(shots, chunks, settings.watermark_text), progress)


def encode(out, settings, seconds, audio, make_director, progress):
    fps = settings.fps
    count = round(seconds*fps)
    # Bound the rate for Telegram's 50MB bot upload even on longer narrations.
    rate = min(12000, max(900, int(365000/seconds)-220))
    cmd = [ffmpeg.ffmpeg_bin(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-video_size", f"{W}x{H}", "-framerate", str(fps), "-i", "pipe:0", "-i", str(audio),
           "-vf", "scale=out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p",
           "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709",
           "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-profile:v", "high", "-level", "4.1",
           "-maxrate", f"{rate}k", "-bufsize", f"{rate*2}k", "-g", "60", "-sc_threshold", "0",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart",
            "-metadata", "comment=ReelFactory-Studio3D-v1", str(out)]
    if os.getenv("STUDIO3D_LOW_MEMORY") == "1":
        cmd[-1:-1] = ["-threads", "1", "-filter_threads", "1", "-x264-params",
                      "rc-lookahead=4:ref=2:bframes=2"]
    director = make_director()
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as process:
            for i in range(count):
                if i%fps==0:
                    check_cancel()
                    progress(i/count)
                process.stdin.write(director.frame(i/fps).tobytes())
            process.stdin.close()
            if process.wait():
                raise ffmpeg.FFmpegError("Could not encode 3D animation")
    finally:
        if hasattr(director, "close"):
            director.close()
        else:
            director.g.close()
    return out
