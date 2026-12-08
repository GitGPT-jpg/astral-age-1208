#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic.

Procedurally renders a 60-second vertical (1080x1920) 80s New Age space
magic fantasy short with PIL + numpy, synthesises an original ambient
soundtrack with numpy, and muxes both into video.mp4 with ffmpeg.

Everything is original: the hooded traveller, the star whale, the nebula
skies, the sigils, the crystals and the music are all generated here.
Rendering is deterministic: fixed seeds, same frame in -> same frame out.
"""
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 12
DURATION = 60
NFRAMES = FPS * DURATION
SHOT_LEN = DURATION / 8.0
FRAMES_DIR = "/tmp/astral_frames"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

rng = np.random.default_rng(20261208)

# ---------------------------------------------------------------- nebula ---
def make_nebula(seed, palette):
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32)
    # deep space base: vertical gradient indigo -> near black violet
    t = (yy / H)
    img[..., 0] = 14 + 26 * (1 - t)
    img[..., 1] = 6 + 10 * (1 - t)
    img[..., 2] = 38 + 40 * (1 - t)
    for (cx, cy, rad, col, amp) in palette:
        d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (rad * rad)
        g = np.exp(-d2 * 2.2) * amp
        for c in range(3):
            img[..., c] += g * col[c]
    # airbrush grain: soft random clouds
    cloud = r.random((48, 27)).astype(np.float32)
    cloud = np.array(Image.fromarray((cloud * 255).astype(np.uint8))
                     .resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(30)),
                     np.float32) / 255.0
    img[..., 0] += cloud * 26
    img[..., 2] += cloud * 40
    img[..., 1] += cloud * 10
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")

PALETTES = [
    [(300, 420, 620, (150, 40, 180), 0.85), (820, 300, 520, (20, 160, 190), 0.7),
     (560, 900, 700, (90, 30, 160), 0.6), (150, 1300, 480, (200, 60, 140), 0.4)],
    [(760, 380, 600, (30, 190, 200), 0.8), (240, 700, 560, (170, 50, 190), 0.7),
     (600, 1250, 640, (40, 80, 190), 0.55), (900, 1500, 420, (210, 90, 60), 0.3)],
    [(540, 520, 720, (190, 60, 170), 0.8), (180, 250, 460, (30, 170, 210), 0.65),
     (880, 1050, 560, (100, 40, 180), 0.6), (420, 1600, 520, (20, 140, 160), 0.4)],
]
NEBULAS = [make_nebula(100 + i, p) for i, p in enumerate(PALETTES)]

# stars: three parallax layers, fixed positions
STARS = []
for layer, (n, size, speed) in enumerate([(420, 1, 2.0), (220, 2, 5.0), (90, 3, 10.0)]):
    xs = rng.random(n) * W
    ys = rng.random(n) * H
    br = 0.45 + rng.random(n) * 0.55
    tw = rng.random(n) * math.tau
    STARS.append((xs, ys, br, tw, size, speed))

# glow sprite
def make_glow(size=256):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    d = np.sqrt((xx - size / 2) ** 2 + (yy - size / 2) ** 2) / (size / 2)
    a = np.clip(1 - d, 0, 1) ** 2.2
    arr = np.zeros((size, size, 4), np.uint8)
    arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")

GLOW = make_glow()

def paste_glow(img, cx, cy, radius, color, alpha=160):
    s = int(radius * 2)
    g = GLOW.resize((s, s), Image.BICUBIC)
    solid = Image.new("RGBA", (s, s), color + (0,))
    solid.putalpha(g.split()[3].point(lambda v: v * alpha // 255))
    img.alpha_composite(solid, (int(cx - radius), int(cy - radius)))

def draw_stars(d, t, drift=1.0):
    for (xs, ys, br, tw, size, speed) in STARS:
        off = (t * speed * drift) % H
        for x, y, b, ph in zip(xs, ys, br, tw):
            yy = (y + off) % H
            twk = 0.65 + 0.35 * math.sin(t * 2.2 + ph)
            v = int(255 * b * twk)
            col = (v, v, min(255, int(v * 1.05)))
            if size == 1:
                d.point((x, yy), fill=col)
            else:
                r = size * 0.6
                d.ellipse([x - r, yy - r, x + r, yy + r], fill=col)
                if size == 3:
                    d.line([x - 6, yy, x + 6, yy], fill=(v // 2, v // 2, v // 2))
                    d.line([x, yy - 6, x, yy + 6], fill=(v // 2, v // 2, v // 2))

def shooting_star(d, t, seed_off=0):
    # deterministic meteors: each lives 0.9s, staggered
    for k in range(3):
        cyc = 4.7 + k * 1.3
        lt = (t + seed_off + k * 1.9) % cyc
        if lt < 0.9:
            p = lt / 0.9
            r = np.random.default_rng(500 + k * 17 + int((t + seed_off) // cyc) * 31)
            sx = 150 + r.random() * 700
            sy = 120 + r.random() * 500
            x = sx + p * 340
            y = sy + p * 210
            for i in range(14):
                f = i / 14
                a = int(230 * (1 - f) * (1 - p * 0.4))
                d.line([x - f * 190, y - f * 118, x - (f + 0.07) * 190, y - (f + 0.07) * 118],
                       fill=(a, a, 255), width=3)
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(255, 255, 255))

# ---------------------------------------------------------------- shapes ---
def draw_planet(img, cx, cy, rad, t, ring=True):
    d = ImageDraw.Draw(img, "RGBA")
    paste_glow(img, cx, cy, rad * 1.9, (120, 90, 220), 90)
    # planet body with horizontal airbrush bands
    body = Image.new("RGBA", (int(rad * 2), int(rad * 2)), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    bands = [(70, 40, 140), (120, 60, 190), (60, 150, 190), (190, 90, 160),
             (90, 70, 180), (150, 120, 210), (50, 110, 170), (170, 80, 200),
             (80, 130, 200), (130, 50, 170)]
    bh = rad * 2 / len(bands)
    for i, c in enumerate(bands):
        bd.rectangle([0, i * bh, rad * 2, (i + 1) * bh + 2], fill=c + (255,))
    body = body.filter(ImageFilter.GaussianBlur(rad * 0.045))  # airbrushed bands
    bd = ImageDraw.Draw(body)
    r = np.random.default_rng(42)
    for _ in range(60):  # sparkle flecks on the surface
        x, y = r.random() * rad * 2, r.random() * rad * 2
        bd.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255, 90))
    mask = Image.new("L", body.size, 0)
    ImageDraw.Draw(mask).ellipse([0, 0, rad * 2, rad * 2], fill=255)
    # soft terminator shading
    shade = Image.new("RGBA", body.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.ellipse([-rad * 0.4, -rad * 0.2, rad * 1.6, rad * 2.2], fill=(255, 240, 255, 70))
    sd.ellipse([rad * 1.05, rad * 0.3, rad * 2.8, rad * 2.4], fill=(5, 0, 25, 110))
    shade = shade.filter(ImageFilter.GaussianBlur(rad * 0.12))
    body.alpha_composite(shade)
    body.putalpha(mask)
    img.alpha_composite(body, (int(cx - rad), int(cy - rad)))
    if ring:
        rd = ImageDraw.Draw(img, "RGBA")
        tilt = 0.32
        for i, (rr, col, wd) in enumerate([(1.45, (200, 230, 255, 200), 7),
                                           (1.62, (255, 170, 230, 170), 5),
                                           (1.8, (140, 220, 255, 140), 4),
                                           (2.0, (220, 200, 255, 100), 3)]):
            box = [cx - rad * rr, cy - rad * rr * tilt, cx + rad * rr, cy + rad * rr * tilt]
            rd.arc(box, 15, 345, fill=col, width=wd)
        # front arc over planet
        for rr, col, wd in [(1.45, (230, 245, 255, 235), 7), (1.62, (255, 190, 240, 210), 5)]:
            box = [cx - rad * rr, cy - rad * rr * tilt, cx + rad * rr, cy + rad * rr * tilt]
            rd.arc(box, 5, 175, fill=col, width=wd)

def draw_crystal(d, x, base_y, h, wdt, color, lit=1.0, lean=0.0):
    tip = (x + lean * h, base_y - h)
    pts = [(x - wdt, base_y), (x - wdt * 0.45, base_y - h * 0.55), tip,
           (x + wdt * 0.5, base_y - h * 0.5), (x + wdt, base_y)]
    fill = tuple(int(c * (0.25 + 0.55 * lit)) for c in color)
    d.polygon(pts, fill=fill)
    edge = tuple(min(255, int(c * (0.6 + 0.7 * lit))) for c in color)
    d.line([pts[0], pts[2], pts[4]], fill=edge, width=3)
    d.line([pts[1], pts[2]], fill=edge, width=2)
    d.line([(x, base_y), tip], fill=edge, width=2)

def crystal_cluster(d, cx, base_y, scale, t, color=(90, 220, 255)):
    specs = [(-70, 150, 26, -0.06), (-28, 230, 34, 0.03), (18, 190, 30, 0.1),
             (58, 120, 22, 0.14), (0, 90, 18, -0.12)]
    for dx, h, wdt, lean in specs:
        lit = 0.75 + 0.25 * math.sin(t * 1.6 + dx)
        draw_crystal(d, cx + dx * scale, base_y, h * scale, wdt * scale, color, lit, lean)

def ground_ridge(d, y_base, color=(16, 10, 38), rim=(120, 230, 255)):
    pts = [(0, H), (0, y_base + 90), (180, y_base + 30), (360, y_base + 70),
           (540, y_base), (720, y_base + 55), (900, y_base + 20), (1080, y_base + 80),
           (1080, H)]
    d.polygon(pts, fill=color)
    d.line(pts[1:-1], fill=rim, width=3)

def sigil(d, cx, cy, rx, ry, rot, alpha=220, color=(110, 240, 255), rings=3, runes=12):
    for i in range(rings):
        f = 1 - i * 0.22
        box = [cx - rx * f, cy - ry * f, cx + rx * f, cy + ry * f]
        d.ellipse(box, outline=color + (alpha - i * 40,), width=4 - min(i, 2))
    for i in range(runes):
        a = rot + i * math.tau / runes
        x = cx + math.cos(a) * rx * 0.89
        y = cy + math.sin(a) * ry * 0.89
        s = 9
        d.polygon([(x, y - s), (x + s * 0.7, y), (x, y + s), (x - s * 0.7, y)],
                  outline=(255, 190, 240, alpha), width=2)
    # inner triangle
    tri = [(cx + math.cos(rot * 0.7 + i * math.tau / 3) * rx * 0.55,
            cy + math.sin(rot * 0.7 + i * math.tau / 3) * ry * 0.55) for i in range(3)]
    d.line(tri + [tri[0]], fill=color + (alpha,), width=3)

def draw_traveller(img, x, y, s, t, orb_raised=False, walk=0.0, facing=1):
    """Hooded traveller silhouette. (x, y) = ground point under feet, s = height px."""
    d = ImageDraw.Draw(img, "RGBA")
    bob = math.sin(t * 3.2) * 4 * (1 if walk else 0.3)
    sway = math.sin(t * 1.7) * 10
    hip_y = y - s * 0.42 + bob
    sh_y = y - s * 0.78 + bob
    head_y = y - s * 0.92 + bob
    hw = s * 0.16  # half cloak width at hem
    # cloak body
    cloak = [(x - hw * 0.55, sh_y), (x - hw * 1.15, hip_y), (x - hw * 1.5 + sway, y),
             (x - hw * 0.4 + sway * 0.5, y - s * 0.02), (x + hw * 0.5 - sway * 0.4, y),
             (x + hw * 1.35 - sway, y - s * 0.03), (x + hw * 0.95, hip_y), (x + hw * 0.5, sh_y)]
    d.polygon(cloak, fill=(10, 8, 30, 255))
    # neon rim: cyan left, magenta right (80s chrome-neon edge)
    d.line(cloak[0:4], fill=(90, 235, 255, 255), width=max(3, int(s * 0.012)))
    d.line(cloak[4:8], fill=(255, 110, 220, 255), width=max(3, int(s * 0.012)))
    # hood with a soft pointed peak
    hr = s * 0.115
    peak = [(x - hr * 1.05, head_y + hr * 0.5), (x - hr * 0.35, head_y - hr * 1.15),
            (x + hr * 0.55, head_y - hr * 1.55), (x + hr * 1.05, head_y + hr * 0.5)]
    d.polygon(peak, fill=(12, 10, 34, 255))
    d.line(peak[0:3], fill=(120, 240, 255, 255), width=max(3, int(s * 0.012)))
    d.line(peak[2:4], fill=(255, 110, 220, 255), width=max(3, int(s * 0.012)))
    d.ellipse([x - hr, head_y - hr, x + hr, head_y + hr * 1.25], fill=(12, 10, 34, 255))
    d.arc([x - hr, head_y - hr, x + hr, head_y + hr * 1.25], 180, 360,
          fill=(120, 240, 255, 255), width=max(3, int(s * 0.014)))
    # shadowed face + glowing eyes
    d.ellipse([x - hr * 0.62, head_y - hr * 0.4, x + hr * 0.62, head_y + hr * 0.75],
              fill=(4, 2, 12, 255))
    for ex in (-0.3, 0.3):
        d.ellipse([x + ex * hr - 4, head_y + hr * 0.05, x + ex * hr + 4, head_y + hr * 0.05 + 5],
                  fill=(150, 250, 255, 255))
    # staff
    staff_x = x + facing * hw * 1.05
    if orb_raised:
        orb = (staff_x + facing * s * 0.06, head_y - s * 0.34)
        hand = (x + facing * hw * 0.8, sh_y - s * 0.12)
    else:
        orb = (staff_x + facing * s * 0.05, sh_y - s * 0.16 + bob * 0.5)
        hand = (x + facing * hw * 0.75, hip_y - s * 0.08)
    d.line([hand, (staff_x, y - s * 0.02)], fill=(60, 50, 90, 255), width=max(4, int(s * 0.016)))
    d.line([hand, orb], fill=(80, 70, 120, 255), width=max(4, int(s * 0.016)))
    # arm
    d.line([(x + facing * hw * 0.45, sh_y + s * 0.05), hand], fill=(10, 8, 30, 255),
           width=max(6, int(s * 0.045)))
    # orb: pulsing cyan star-orb
    pulse = 0.85 + 0.3 * math.sin(t * 2.6)
    paste_glow(img, orb[0], orb[1], s * 0.16 * pulse, (80, 230, 255), 200)
    r_orb = s * 0.045 * pulse
    d.ellipse([orb[0] - r_orb, orb[1] - r_orb, orb[0] + r_orb, orb[1] + r_orb],
              fill=(190, 250, 255, 255))
    d.ellipse([orb[0] - r_orb * 0.45, orb[1] - r_orb * 0.45, orb[0] + r_orb * 0.45,
               orb[1] + r_orb * 0.45], fill=(255, 255, 255, 255))
    return orb

def draw_whale(img, cx, cy, s, t):
    d = ImageDraw.Draw(img, "RGBA")
    paste_glow(img, cx, cy, s * 0.85, (70, 180, 220), 70)
    wob = math.sin(t * 0.9) * 14
    body = []
    for i in range(41):
        f = i / 40
        x = cx - s + f * 2 * s
        y = cy + math.sin(f * math.pi) * -s * 0.16 + math.sin(t * 1.3 + f * 5) * 8 + wob * f
        body.append((x, y))
    top = [(x, y - s * 0.17 * math.sin(math.pi * (i / 40)) ** 0.6 - 6) for i, (x, y) in enumerate(body)]
    bot = [(x, y + s * 0.13 * math.sin(math.pi * (i / 40)) ** 0.6 + 6) for i, (x, y) in enumerate(body)]
    d.polygon(top + bot[::-1], fill=(14, 22, 58, 235))
    d.line(top, fill=(140, 240, 255, 255), width=4)
    d.line(bot, fill=(255, 140, 225, 200), width=3)
    # tail fluke
    tx, ty = body[0]
    d.polygon([(tx, ty), (tx - s * 0.34, ty - s * 0.3), (tx - s * 0.16, ty),
               (tx - s * 0.34, ty + s * 0.28)], fill=(14, 22, 58, 235),
              outline=(140, 240, 255, 255), width=3)
    # fin
    fx, fy = body[16]
    d.polygon([(fx, fy + s * 0.08), (fx - s * 0.16, fy + s * 0.42), (fx + s * 0.12, fy + s * 0.12)],
              fill=(14, 22, 58, 235), outline=(255, 140, 225, 255), width=3)
    # glowing belly dots + eye
    for i in range(4, 38, 3):
        x, y = body[i]
        d.ellipse([x - 4, y + s * 0.06, x + 4, y + s * 0.06 + 8], fill=(160, 250, 255, 255))
    ex, ey = body[36]
    d.ellipse([ex - 5, ey - 5, ex + 5, ey + 5], fill=(200, 255, 255, 255))
    # star trail
    for i in range(26):
        r = np.random.default_rng(900 + i)
        x = cx - s - r.random() * s * 1.1
        y = cy + (r.random() - 0.5) * s * 0.5 + math.sin(t * 2 + i) * 6
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(170, 240, 255, 200))

# ---------------------------------------------------------------- shots ----
def base_frame(neb_idx, t, drift=1.0):
    img = NEBULAS[neb_idx].convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    draw_stars(d, t, drift)
    return img

def shot1(p, t):
    img = base_frame(0, t)
    d = ImageDraw.Draw(img, "RGBA")
    cy = 700 - p * 180
    draw_planet(img, 560, cy, 300, t)
    shooting_star(d, t, 1)
    ground_ridge(d, 1560)
    crystal_cluster(d, 150, 1720, 1.1, t)
    crystal_cluster(d, 940, 1700, 1.3, t, (255, 140, 230))
    crystal_cluster(d, 760, 1780, 0.8, t)
    sigil(d, 430, 1660, 210, 60, t * 0.4, alpha=170)
    draw_traveller(img, 430, 1660, 520, t)
    return img

def shot2(p, t):
    img = base_frame(1, t)
    d = ImageDraw.Draw(img, "RGBA")
    draw_planet(img, 830, 330, 150, t)
    # portal stone arch
    px, py = 760, 1500
    paste_glow(img, px, py - 260, 300, (150, 90, 255), 120)
    d.ellipse([px - 170, py - 480, px + 170, py], outline=(190, 160, 255, 255), width=14)
    d.ellipse([px - 130, py - 440, px + 130, py - 40], outline=(110, 240, 255, 230), width=6)
    for i in range(10):
        a = i * math.tau / 10 + t * 0.3
        x = px + math.cos(a) * 150
        y = py - 240 + math.sin(a) * 220
        d.polygon([(x, y - 12), (x + 8, y), (x, y + 12), (x - 8, y)], fill=(255, 200, 250, 255))
    ground_ridge(d, 1500)
    # ground sigils light ring by ring
    for i in range(3):
        if p > i * 0.22:
            a = min(255, int(255 * (p - i * 0.22) * 3))
            sigil(d, 500, 1660, 150 + i * 110, 42 + i * 30, t * (0.3 + i * 0.1), alpha=a, rings=1)
    # light path dots
    for i in range(12):
        f = i / 12
        x = 240 + f * 470
        y = 1690 - f * 120 + math.sin(t * 3 + i) * 5
        d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(160, 250, 255, 220))
    tx = 240 + p * 220
    draw_traveller(img, tx, 1690 - p * 60, 460, t, walk=1)
    crystal_cluster(d, 120, 1760, 0.9, t)
    return img

def shot3(p, t):
    img = base_frame(2, t, drift=0.4)
    # big traveller first: the rune rings centre on its raised orb
    orb = draw_traveller(img, 330, 1930, 980, t, orb_raised=True)
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = orb
    paste_glow(img, cx, cy, 460, (80, 220, 255), 170)
    # concentric rotating rune rings (full circles: close-up)
    for i, rr in enumerate([330, 262, 196]):
        col = [(110, 240, 255), (255, 160, 235), (190, 170, 255)][i]
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col + (230,), width=5)
        n = 16 - i * 3
        for j in range(n):
            a = t * (0.25 + i * 0.14) * (1 if i % 2 == 0 else -1) + j * math.tau / n
            x = cx + math.cos(a) * rr
            y = cy + math.sin(a) * rr
            s = 12 - i * 2
            d.polygon([(x, y - s), (x + s * 0.7, y), (x, y + s), (x - s * 0.7, y)],
                      outline=col + (255,), width=2)
    tri = [(cx + math.cos(-t * 0.2 + i * math.tau / 3) * 150,
            cy + math.sin(-t * 0.2 + i * math.tau / 3) * 150) for i in range(3)]
    d.line(tri + [tri[0]], fill=(200, 250, 255, 220), width=3)
    # orb core
    pulse = 0.9 + 0.18 * math.sin(t * 3)
    d.ellipse([cx - 74 * pulse, cy - 74 * pulse, cx + 74 * pulse, cy + 74 * pulse],
              fill=(190, 250, 255, 255))
    d.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], fill=(255, 255, 255, 255))
    # spiralling particles
    for i in range(70):
        a = t * 0.9 + i * 0.62
        rr = 120 + (i * 37) % 300
        x = cx + math.cos(a) * rr
        y = cy + math.sin(a) * rr * 0.92
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(180, 245, 255, 220))
    ground_ridge(d, 1760)
    crystal_cluster(d, 960, 1830, 1.0, t, (255, 140, 230))
    return img

def shot4(p, t):
    img = base_frame(1, t)
    d = ImageDraw.Draw(img, "RGBA")
    draw_planet(img, 200, 240, 110, t, ring=False)
    wx = 150 + p * 780
    wy = 620 + math.sin(p * math.pi) * -120
    draw_whale(img, wx, wy, 330, t)
    ground_ridge(d, 1580)
    crystal_cluster(d, 140, 1740, 1.2, t)
    crystal_cluster(d, 930, 1720, 1.0, t, (255, 140, 230))
    sigil(d, 540, 1680, 240, 66, t * 0.35, alpha=150)
    draw_traveller(img, 540, 1680, 500, t, orb_raised=True)
    return img

def shot5(p, t):
    img = base_frame(0, t)
    d = ImageDraw.Draw(img, "RGBA")
    # expanding sky sigil
    rr = 200 + p * 260
    sigil(d, 540, 620, rr, rr * 0.86, t * 0.3, alpha=230, rings=3, runes=14)
    paste_glow(img, 540, 620, rr * 1.2, (140, 120, 255), 90)
    draw_planet(img, 900, 250, 105, t, ring=False)
    ground_ridge(d, 1520)
    # crystal forest lighting up in sequence
    spots = [(90, 1700, 1.4), (210, 1780, 1.1), (320, 1680, 0.9), (760, 1680, 0.9),
             (880, 1780, 1.15), (990, 1700, 1.45), (430, 1800, 0.7), (650, 1800, 0.7)]
    for i, (x, y, s) in enumerate(spots):
        lit = max(0.12, min(1.0, (p * 1.25 - i * 0.09) * 3))
        col = (90, 220, 255) if i % 2 == 0 else (255, 140, 230)
        crystal_cluster(d, x, y, s, t, col)
        if lit > 0.5:
            d.line([(540, 1120), (x, y - 200 * s)], fill=(170, 240, 255, int(120 * lit)), width=2)
    sigil(d, 540, 1640, 300, 84, -t * 0.4, alpha=220)
    draw_traveller(img, 540, 1640, 560, t, orb_raised=True)
    return img

def draw_bridge(d, x0, y0, x1, y1, p, t):
    n = 16
    for i in range(n):
        f = i / n
        if f > p * 1.15:
            break
        bx = x0 + (x1 - x0) * f
        by = y0 + (y1 - y0) * f - math.sin(f * math.pi) * 60
        wdt = 130 * (1 - f * 0.72)
        a = int(235 * (0.5 + 0.5 * math.sin(t * 2 + i)))
        d.polygon([(bx - wdt, by), (bx + wdt, by), (bx + wdt * 0.92, by + 16), (bx - wdt * 0.92, by + 16)],
                  fill=(120, 220, 255, a), outline=(230, 250, 255, 255))
    d.line([(x0 - 140, y0), (x1 - 30, y1 - 40)], fill=(150, 240, 255, 200), width=4)
    d.line([(x0 + 140, y0), (x1 + 30, y1 - 40)], fill=(255, 160, 235, 200), width=4)

def shot6(p, t):
    img = base_frame(2, t)
    d = ImageDraw.Draw(img, "RGBA")
    draw_planet(img, 700, 430, 260, t)
    shooting_star(d, t, 3)
    ground_ridge(d, 1580)
    crystal_cluster(d, 130, 1740, 1.2, t)
    crystal_cluster(d, 950, 1760, 0.9, t, (255, 140, 230))
    draw_bridge(d, 430, 1600, 700, 700, p, t)
    tx = 430 + p * 60
    ty = 1600 - p * 55
    draw_traveller(img, tx, ty, 470, t, walk=1)
    sigil(d, 430, 1660, 190, 54, t * 0.4, alpha=160)
    return img

def shot7(p, t):
    img = base_frame(0, t, drift=1.6)
    d = ImageDraw.Draw(img, "RGBA")
    draw_planet(img, 540, 520, 330, t)
    for off in (0, 2.1, 4.3):
        shooting_star(d, t + off, int(off * 3))
    # bridge running down the centre toward the viewer
    draw_bridge(d, 540, 1980, 540, 900, 1.0, t)
    ground_ridge(d, 1800)
    crystal_cluster(d, 110, 1880, 1.0, t)
    crystal_cluster(d, 970, 1880, 1.0, t, (255, 140, 230))
    ty = 1560 - p * 200
    draw_traveller(img, 540, ty, 500, t, walk=1)
    return img

def chrome_text(img, text, cy):
    font = ImageFont.truetype(FONT_BOLD, 104)
    spacing = 14
    widths = []
    for ch in text:
        bb = font.getbbox(ch)
        widths.append(bb[2] - bb[0])
    total = sum(widths) + spacing * (len(text) - 1)
    x = (W - total) // 2
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for ch, wdt in zip(text, widths):
        if ch != " ":
            ld.text((x, cy), ch, font=font, fill=(255, 255, 255, 255),
                    stroke_width=3, stroke_fill=(20, 10, 50, 255))
        x += wdt + spacing
    # vertical chrome gradient through the glyphs
    mask = layer.split()[3]
    grad = np.zeros((H, W, 3), np.uint8)
    stops = [(0.0, (240, 250, 255)), (0.35, (150, 220, 255)), (0.5, (70, 90, 180)),
             (0.62, (255, 170, 235)), (1.0, (200, 240, 255))]
    ys = np.linspace(0, 1, H)
    for c in range(3):
        grad[..., c] = np.interp(ys, [s[0] for s in stops], [s[1][c] for s in stops])[:, None]
    chrome = Image.fromarray(grad, "RGB").convert("RGBA")
    chrome.putalpha(mask)
    glow = chrome.filter(ImageFilter.GaussianBlur(6))
    img.alpha_composite(glow)
    img.alpha_composite(chrome)

def shot8(p, t):
    img = base_frame(1, t)
    d = ImageDraw.Draw(img, "RGBA")
    draw_planet(img, 540, 560, 340, t)
    shooting_star(d, t, 5)
    ground_ridge(d, 1500)
    crystal_cluster(d, 120, 1680, 1.4, t)
    crystal_cluster(d, 960, 1680, 1.4, t, (255, 140, 230))
    crystal_cluster(d, 300, 1760, 0.8, t)
    crystal_cluster(d, 790, 1760, 0.8, t)
    sigil(d, 540, 1580, 320, 90, t * 0.3, alpha=230, rings=3)
    orb = draw_traveller(img, 540, 1580, 600, t, orb_raised=True)
    paste_glow(img, orb[0], orb[1], 200, (120, 235, 255), 150)
    if p > 0.18:
        chrome_text(img, "ASTRAL AGE", 1630)
    return img

SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8]

def render_frame(idx):
    t = idx / FPS
    shot = min(7, int(t // SHOT_LEN))
    p = (t - shot * SHOT_LEN) / SHOT_LEN
    img = SHOTS[shot](p, t)
    # slow push-in
    zoom = 1.0 + 0.045 * p
    cw, ch = int(W / zoom), int(H / zoom)
    x0, y0 = (W - cw) // 2, (H - ch) // 2
    img = img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BICUBIC)
    # 0.5s crossfade into the shot
    local = t - shot * SHOT_LEN
    if shot > 0 and local < 0.5:
        prev = SHOTS[shot - 1](1.0, t)
        img = Image.blend(prev, img, local / 0.5)
    return img.convert("RGB")

# ---------------------------------------------------------------- audio ----
def make_audio(path):
    sr = 44100
    n = sr * DURATION
    tt = np.arange(n) / sr
    out = np.zeros(n)
    # slow New Age pad: A minor -> F -> C -> G, one chord per shot pair
    chords = [[110.0, 164.81, 220.0, 261.63], [87.31, 130.81, 174.61, 220.0],
              [130.81, 164.81, 196.0, 261.63], [98.0, 146.83, 196.0, 246.94]]
    for ci, chord in enumerate(chords):
        start = ci * 15.0
        seg = (tt >= start) & (tt < start + 17)
        lt = tt[seg] - start
        env = np.clip(lt / 3.0, 0, 1) * np.clip((17 - lt) / 3.0, 0, 1)
        for f in chord:
            out[seg] += 0.055 * env * (np.sin(2 * np.pi * f * lt)
                                       + 0.4 * np.sin(2 * np.pi * f * 2 * lt + 0.7))
            out[seg] += 0.02 * env * np.sin(2 * np.pi * f * 1.005 * lt)  # gentle detune shimmer
    # sparse bell arpeggio, A minor pentatonic
    bells = [440.0, 523.25, 659.25, 783.99, 880.0, 659.25, 523.25, 587.33]
    r = np.random.default_rng(77)
    bt = 1.2
    k = 0
    while bt < DURATION - 1:
        f = bells[k % len(bells)] * (2 if k % 5 == 4 else 1)
        seg = (tt >= bt) & (tt < bt + 2.4)
        lt = tt[seg] - bt
        env = np.exp(-lt * 2.2)
        out[seg] += 0.11 * env * (np.sin(2 * np.pi * f * lt)
                                  + 0.35 * np.sin(2 * np.pi * f * 2.76 * lt)
                                  + 0.12 * np.sin(2 * np.pi * f * 5.4 * lt))
        bt += 1.7 + r.random() * 1.6
        k += 1
    # fade in/out
    fade = np.clip(tt / 1.5, 0, 1) * np.clip((DURATION - tt) / 2.5, 0, 1)
    out *= fade
    out /= max(1e-6, np.max(np.abs(out)))
    stereo = np.stack([out * 0.92, out], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

# ----------------------------------------------------------------- main ----
def main():
    os.makedirs(FRAMES_DIR, exist_ok=True)
    for i in range(NFRAMES):
        frame = render_frame(i)
        frame.save(os.path.join(FRAMES_DIR, f"frame_{i:04d}.jpg"), quality=93)
        if i % 120 == 0:
            print(f"frame {i}/{NFRAMES}", flush=True)
    wav = "/tmp/astral_audio.wav"
    make_audio(wav)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video.mp4")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y",
         "-framerate", str(FPS), "-i", os.path.join(FRAMES_DIR, "frame_%04d.jpg"),
         "-i", wav,
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
         "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out],
        check=True)
    print(out)

if __name__ == "__main__":
    main()
