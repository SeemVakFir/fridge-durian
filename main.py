#!/usr/bin/env python3
"""The Durian Holds Court.

One flat-illustration frame, drawn procedurally with the Python standard
library only: a crowned durian sits alone and proud on the bottom shelf of
a fridge at 3 a.m. while every other food has fled, squeezed together, to
the top shelf. No text, no assets, no network, no randomness -- the same
pixels every run.

The picture is painted into a 2x supersampled framebuffer with scanline
span fills, box-downscaled for anti-aliasing, and encoded as PNG by hand
(zlib + struct). Output: /output/entry.png (falls back to ./entry.png
when /output does not exist, for local previews).
"""

import binascii
import math
import os
import struct
import sys
import zlib

SS = 2                # supersampling factor
SIZE = 1024           # final image is SIZE x SIZE
W = SIZE * SS
H = SIZE * SS

OUTLINE = (22, 32, 43)


def C(hexcode):
    """'#rrggbb' -> (r, g, b)."""
    h = hexcode.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """RGB framebuffer painted with opaque scanline span fills."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bytes(bg) * (w * h))

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        if x0 < 0:
            x0 = 0
        if x1 > self.w:
            x1 = self.w
        if x1 <= x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0), int(y1)):
            self.span(y, int(x0), int(x1), color)

    def vgrad(self, x0, y0, x1, y1, top, bottom, steps=48):
        """Vertical gradient as horizontal strips."""
        y0, y1 = int(y0), int(y1)
        for s in range(steps):
            ya = y0 + (y1 - y0) * s // steps
            yb = y0 + (y1 - y0) * (s + 1) // steps
            self.rect(x0, ya, x1, max(yb, ya + 1), mix(top, bottom, s / max(steps - 1, 1)))

    def polygon(self, pts, color):
        """Even-odd scanline fill of a polygon given in canvas coords."""
        ys = [p[1] for p in pts]
        y_lo = max(0, int(math.floor(min(ys))))
        y_hi = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                    nodes.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(math.ceil(nodes[i])), int(math.ceil(nodes[i + 1])), color)

    def ellipse(self, cx, cy, rx, ry, color):
        y_lo = max(0, int(math.floor(cy - ry)))
        y_hi = min(self.h - 1, int(math.ceil(cy + ry)))
        for y in range(y_lo, y_hi + 1):
            t = (y + 0.5 - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(y, int(math.ceil(cx - dx)), int(math.ceil(cx + dx)), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def thick_line(self, x1, y1, x2, y2, width, color):
        """A capsule: quad plus round caps."""
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
        self.circle(x1, y1, width / 2.0, color)
        self.circle(x2, y2, width / 2.0, color)

    def polyline(self, pts, width, color):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], width, color)

    def arc(self, cx, cy, r, a0, a1, width, color, steps=28):
        pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
                cy + r * math.sin(a0 + (a1 - a0) * i / steps)) for i in range(steps + 1)]
        self.polyline(pts, width, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)


def S(v):
    """Design-space (1024) coordinate -> canvas coordinate."""
    return v * SS


def pts(raw):
    return [(S(x), S(y)) for x, y in raw]


def rot(raw, cx, cy, deg):
    """Rotate design-space points around (cx, cy) by deg degrees."""
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa,
             cy + (x - cx) * sa + (y - cy) * ca) for x, y in raw]


def scaled(raw, cx, cy, k):
    return [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in raw]


# ---------------------------------------------------------------- faces

def eye_dot(cv, x, y, r=5.5):
    cv.circle(S(x), S(y), S(r), OUTLINE)


def eye_closed_happy(cv, x, y, r=13):
    """Proud closed eye: an upside-down U arc."""
    cv.arc(S(x), S(y), S(r), math.radians(195), math.radians(345), S(6), OUTLINE)


def eye_squeezed(cv, x, y, flip=1):
    """A > or < squeezed-shut eye."""
    p = [(x - 9 * flip, y - 9), (x + 8 * flip, y), (x - 9 * flip, y + 9)]
    cv.polyline(pts(p), S(6), OUTLINE)


def eye_wide(cv, x, y, r=11, look=0):
    cv.circle(S(x), S(y), S(r), (255, 255, 255))
    cv.circle(S(x + look), S(y + 1), S(r * 0.45), OUTLINE)


def mouth_o(cv, x, y, r=8):
    cv.ellipse(S(x), S(y), S(r * 0.8), S(r), OUTLINE)


def mouth_wavy(cv, x, y, w=30):
    p = [(x - w / 2 + w * i / 12.0, y + (5 if i % 2 else -5)) for i in range(13)]
    cv.polyline(pts(p), S(5.5), OUTLINE)


def mouth_smug(cv, x, y, w=44):
    p = [(x - w / 2 + w * i / 16.0, y + 10 * math.sin(math.pi * i / 16.0) - 4 * i / 16.0)
         for i in range(17)]
    cv.polyline(pts(p), S(6.5), OUTLINE)


def cheek(cv, x, y, r=13):
    cv.ellipse(S(x), S(y), S(r), S(r * 0.62), C('#f2a0a0'))


def sweat(cv, x, y, s=1.0):
    """A blue sweat drop flying off."""
    cv.polygon(pts([(x, y - 16 * s), (x - 8 * s, y + 4 * s), (x + 8 * s, y + 4 * s)]),
               C('#7fc4e8'))
    cv.circle(S(x), S(y + 5 * s), S(8 * s), C('#7fc4e8'))


def hand(cv, x, y, r=13, skin='#f7d9b0'):
    cv.circle(S(x), S(y), S(r + 3.5), OUTLINE)
    cv.circle(S(x), S(y), S(r), C(skin))


# ---------------------------------------------------------------- scene

WALL_TOP = C('#41617c')
WALL_BOT = C('#22384c')
WARM = C('#ffd98a')


def fridge(cv):
    cv.rect(0, 0, W, H, C('#0e141d'))
    # side / top / bottom panels (slight perspective)
    cv.polygon(pts([(44, 36), (120, 84), (120, 940), (44, 988)]), C('#1d2c3c'))
    cv.polygon(pts([(980, 36), (904, 84), (904, 940), (980, 988)]), C('#182635'))
    cv.polygon(pts([(44, 36), (980, 36), (904, 84), (120, 84)]), C('#2a3f55'))
    cv.polygon(pts([(120, 940), (904, 940), (980, 988), (44, 988)]), C('#141f2b'))
    # back wall with vertical falloff
    cv.vgrad(S(120), S(84), S(904), S(940), WALL_TOP, WALL_BOT)
    # bulb glow (pre-blended warm ellipses over the wall, many soft steps)
    for rx, ry, t in ((340, 220, 0.10), (290, 190, 0.18), (240, 160, 0.27),
                      (195, 130, 0.37), (150, 100, 0.48), (108, 74, 0.60)):
        cv.ellipse(S(512), S(135), S(rx), S(ry), mix(C('#3a5872'), WARM, t))
    # light cone, nested for falloff
    for half_bot, t in ((400, 0.10), (340, 0.16), (278, 0.22), (212, 0.29)):
        cv.polygon(pts([(486, 150), (538, 150),
                        (512 + half_bot, 905), (512 - half_bot, 905)]),
                   mix(C('#2c465e'), WARM, t))
    # inner shadow strips at the wall edges
    for i, t in enumerate((0.45, 0.30, 0.18)):
        c = mix(C('#2c465e'), C('#0e141d'), t)
        cv.rect(S(120 + i * 14), S(84), S(134 + i * 14), S(940), c)
        cv.rect(S(890 - i * 14), S(84), S(904 - i * 14), S(940), c)
    # crescent-moon and star magnets on the back wall (it is night in here)
    cv.circle(S(256), S(428), S(27), C('#f2d24b'))
    cv.circle(S(270), S(419), S(23), C('#2f4b61'))
    star = []
    for i in range(10):
        r = 24 if i % 2 == 0 else 10
        a = -math.pi / 2 + i * math.pi / 5
        star.append((818 + r * math.cos(a), 458 + r * math.sin(a)))
    cv.polygon(pts(star), C('#f2d24b'))
    # condensation dots on the side walls
    for x, y in ((82, 300), (70, 520), (88, 700), (76, 860),
                 (942, 340), (954, 560), (938, 730), (948, 880)):
        cv.circle(S(x), S(y), S(5), C('#4a6a86'))
    # shelves: top full width, two stubs, crisper front
    shelf(cv, 120, 904, 332)
    shelf(cv, 120, 340, 572)
    shelf(cv, 684, 904, 572)
    cv.rect(S(120), S(905), S(904), S(940), C('#33506b'))
    cv.rect(S(120), S(905), S(904), S(912), C('#476b8a'))
    cv.rrect(S(428), S(918), S(596), S(928), S(5), C('#1d2f42'))


def shelf(cv, x0, x1, y):
    cv.rect(S(x0), S(y), S(x1), S(y + 14), C('#a9c2d1'))          # top face
    cv.rect(S(x0), S(y + 14), S(x1), S(y + 32), C('#5f7688'))     # front edge
    cv.rect(S(x0), S(y + 32), S(x1), S(y + 44), C('#1d2f42'))     # shadow under


def contact_shadow(cv, x, y, rx):
    cv.ellipse(S(x), S(y), S(rx), S(8), C('#7e97a8'))


def arm(cv, points, color, width=13):
    cv.polyline(pts(points), S(width + 7), OUTLINE)
    cv.polyline(pts(points), S(width), color)


# ---- the crowd that fled to the top shelf (feet at y=332) ----

def egg(cv, x):
    contact_shadow(cv, x, 334, 40)
    cv.ellipse(S(x), S(286), S(39), S(51), OUTLINE)
    cv.ellipse(S(x), S(286), S(34), S(46), C('#fdf6ec'))
    eye_squeezed(cv, x - 13, 278, flip=1)
    eye_squeezed(cv, x + 13, 278, flip=-1)
    mouth_wavy(cv, x, 302, 26)
    cheek(cv, x - 24, 296, 9)
    cheek(cv, x + 24, 296, 9)
    arm(cv, [(x - 30, 300), (x - 52, 262)], C('#fdf6ec'), 10)
    arm(cv, [(x + 30, 300), (x + 50, 258)], C('#fdf6ec'), 10)
    hand(cv, x - 54, 258, 10)
    hand(cv, x + 52, 254, 10)
    sweat(cv, x - 48, 238)
    sweat(cv, x + 46, 230, 0.85)


def milk_carton(cv, x):
    contact_shadow(cv, x, 334, 48)
    body = [(x - 42, 332), (x - 42, 200), (x, 160), (x + 42, 200), (x + 42, 332)]
    cv.polygon(pts(scaled(body, x, 280, 1.05)), OUTLINE)
    cv.polygon(pts(body), C('#f4f7f9'))
    cv.polygon(pts([(x - 42, 200), (x, 160), (x + 42, 200)]), C('#dbe7ee'))
    cv.rect(S(x - 42), S(264), S(x + 42), S(296), C('#4a90c2'))
    cv.circle(S(x), S(280), S(11), C('#ffffff'))
    eye_wide(cv, x - 17, 228, 11, look=4)
    eye_wide(cv, x + 17, 228, 11, look=4)
    mouth_o(cv, x + 4, 252, 7)
    arm(cv, [(x + 38, 262), (x + 30, 240)], C('#f4f7f9'), 11)
    hand(cv, x + 27, 238, 12)                       # hand over its nose
    arm(cv, [(x - 38, 262), (x - 62, 214)], C('#f4f7f9'), 11)
    hand(cv, x - 64, 210, 11)
    sweat(cv, x - 52, 196)


def cheese(cv, x):
    """Hero reactor: wedge pointing at the stink, both hands on its nose."""
    contact_shadow(cv, x, 334, 66)
    body = [(x - 62, 332), (x - 62, 220), (x + 68, 332)]
    cv.polygon(pts(scaled(body, x, 296, 1.05)), OUTLINE)
    cv.polygon(pts(body), C('#f6c453'))
    for hx, hy, hr in ((x - 40, 314, 12), (x + 24, 322, 9), (x - 46, 246, 8)):
        cv.circle(S(hx), S(hy), S(hr), C('#e0a83a'))
    eye_squeezed(cv, x - 36, 262, flip=1)
    eye_squeezed(cv, x - 6, 262, flip=-1)
    arm(cv, [(x - 56, 300), (x - 8, 284)], C('#f6c453'), 11)
    arm(cv, [(x + 32, 322), (x + 14, 290)], C('#f6c453'), 11)
    hand(cv, x - 4, 283, 13)
    hand(cv, x + 16, 289, 13)
    sweat(cv, x - 60, 226)
    sweat(cv, x + 34, 256, 0.85)


def tomato(cv, x):
    contact_shadow(cv, x, 334, 46)
    cv.circle(S(x), S(290), S(47), OUTLINE)
    cv.circle(S(x), S(290), S(42), C('#e2483d'))
    cv.ellipse(S(x - 14), S(268), S(13), S(9), C('#ef7a6d'))
    stem = [(x + 16 * math.cos(i * math.pi / 3), 250 + 7 * math.sin(i * math.pi / 3))
            for i in range(6)]
    cv.polygon(pts(stem), C('#4c8a3f'))
    cv.thick_line(S(x), S(250), S(x + 4), S(234), S(7), C('#4c8a3f'))
    eye_wide(cv, x - 15, 284, 11, look=3)
    eye_wide(cv, x + 15, 284, 11, look=3)
    mouth_o(cv, x, 308, 10)
    hand(cv, x - 34, 302, 12)
    hand(cv, x + 34, 302, 12)
    sweat(cv, x + 48, 256)


def jar(cv, x):
    contact_shadow(cv, x, 334, 42)
    cv.rrect(S(x - 40), S(234), S(x + 40), S(332), S(14), OUTLINE)
    cv.rrect(S(x - 36), S(238), S(x + 36), S(332), S(12), C('#d7e8ee'))
    cv.rrect(S(x - 36), S(282), S(x + 36), S(332), S(12), C('#b03050'))
    cv.rect(S(x - 36), S(282), S(x + 36), S(296), C('#b03050'))
    cv.rrect(S(x - 42), S(218), S(x + 42), S(240), S(8), OUTLINE)
    cv.rrect(S(x - 38), S(222), S(x + 38), S(238), S(6), C('#d94f4f'))
    eye_squeezed(cv, x - 14, 262, flip=1)
    eye_squeezed(cv, x + 14, 262, flip=-1)
    hand(cv, x, 288, 14)                            # hand over its mouth
    sweat(cv, x - 50, 240, 0.9)


def cake(cv, x):
    contact_shadow(cv, x, 334, 54)
    layers = [([(x - 48, 332), (x + 48, 332), (x + 48, 296), (x - 48, 316)], '#f2a7bb'),
              ([(x - 48, 316), (x + 48, 296), (x + 48, 270), (x - 48, 288)], '#fff3e0'),
              ([(x - 48, 288), (x + 48, 270), (x + 48, 238), (x - 48, 252)], '#f2a7bb')]
    outline = [(x - 48, 332), (x + 48, 332), (x + 48, 238), (x - 48, 252)]
    cv.polygon(pts(rot(scaled(outline, x, 300, 1.06), x, 332, 7)), OUTLINE)
    for poly, col in layers:
        cv.polygon(pts(rot(poly, x, 332, 7)), C(col))
    cherry = rot([(x + 30, 228)], x, 332, 7)[0]
    cv.circle(S(cherry[0]), S(cherry[1]), S(16), OUTLINE)
    cv.circle(S(cherry[0]), S(cherry[1]), S(13), C('#c22f42'))
    cv.circle(S(cherry[0] - 4), S(cherry[1] - 4), S(4), C('#ef7a8d'))
    face = rot([(x + 16, 288)], x, 332, 7)[0]
    cv.arc(S(face[0] - 14), S(face[1]), S(8), 0, math.radians(300), S(5), OUTLINE)
    cv.arc(S(face[0] + 14), S(face[1]), S(8), 0, math.radians(300), S(5), OUTLINE)
    mouth_wavy(cv, face[0], face[1] + 20, 26)
    arm(cv, rot([(x + 44, 300), (x + 72, 262)], x, 332, 7), C('#f2a7bb'), 10)
    hand(cv, *rot([(x + 74, 258)], x, 332, 7)[0], 10)
    sweat(cv, x + 58, 238)


def carrot(cv, x):
    contact_shadow(cv, x, 334, 36)
    body = [(x - 34, 224), (x + 34, 224), (x, 332)]
    cv.polygon(pts(rot(scaled(body, x, 280, 1.07), x, 332, 10)), OUTLINE)
    cv.polygon(pts(rot(body, x, 332, 10)), C('#ef8434'))
    for dx, tilt in ((-16, -18), (0, 0), (16, 18)):
        leaf = [(x + dx, 228), (x + dx + tilt, 176), (x + dx + 12, 228)]
        cv.polygon(pts(rot(leaf, x, 332, 10)), C('#57a047'))
    face = rot([(x, 256)], x, 332, 10)[0]
    eye_wide(cv, face[0] - 13, face[1], 10, look=-3)
    eye_wide(cv, face[0] + 13, face[1], 10, look=-3)
    mouth_o(cv, face[0], face[1] + 22, 8)
    sweat(cv, face[0] + 40, face[1] - 26, 0.9)


def lemon(cv, x, y=302):
    contact_shadow(cv, x, y + 32, 40)
    cv.ellipse(S(x), S(y), S(41), S(35), OUTLINE)
    cv.ellipse(S(x), S(y), S(36), S(30), C('#f2d24b'))
    cv.circle(S(x - 38), S(y), S(8), C('#f2d24b'))
    cv.circle(S(x + 38), S(y), S(8), C('#f2d24b'))
    cv.ellipse(S(x + 14), S(y - 34), S(16), S(8), C('#57a047'))
    eye_squeezed(cv, x - 12, y - 6, flip=1)
    eye_squeezed(cv, x + 12, y - 6, flip=-1)
    hand(cv, x, y + 10, 12)
    sweat(cv, x + 40, y - 34, 0.85)


def onion_peek(cv, x, y):
    cv.circle(S(x), S(y), S(30), OUTLINE)
    cv.circle(S(x), S(y), S(26), C('#b388c7'))
    cv.thick_line(S(x), S(y - 24), S(x + 3), S(y - 40), S(6), C('#8e6aa8'))
    eye_wide(cv, x - 10, y - 2, 8, look=3)
    eye_wide(cv, x + 10, y - 2, 8, look=3)
    mouth_o(cv, x, y + 14, 6)


def fallen_bottle(cv):
    """Fainted on the right stub shelf from the smell."""
    contact_shadow(cv, 790, 574, 74)
    cv.rrect(S(716), S(532), S(836), S(572), S(16), OUTLINE)
    cv.rrect(S(720), S(536), S(836), S(572), S(14), C('#3f7d5a'))
    cv.rect(S(836), S(544), S(864), S(564), C('#3f7d5a'))
    cv.rect(S(864), S(546), S(882), S(562), C('#c9a06a'))
    cv.rect(S(748), S(536), S(792), S(572), C('#f4ead2'))
    cv.arc(S(762), S(554), S(8), 0, math.radians(300), S(5), OUTLINE)
    cv.arc(S(786), S(554), S(8), 0, math.radians(300), S(5), OUTLINE)
    sweat(cv, 730, 522, 0.9)


def stub_left(cv):
    contact_shadow(cv, 196, 574, 52)
    cv.rrect(S(158), S(486), S(216), S(572), S(12), OUTLINE)
    cv.rrect(S(162), S(490), S(216), S(572), S(10), C('#cfe0d8'))
    cv.rrect(S(162), S(526), S(216), S(572), S(10), C('#7a9a3d'))
    cv.rect(S(162), S(526), S(216), S(538), C('#7a9a3d'))
    cv.rrect(S(156), S(472), S(218), S(492), S(7), OUTLINE)
    cv.rrect(S(160), S(476), S(214), S(490), S(5), C('#8a97a5'))
    eye_wide(cv, 176, 510, 9, look=3)
    eye_wide(cv, 198, 510, 9, look=3)
    mouth_wavy(cv, 187, 528, 22)
    lemon(cv, 272, 542)


def crowd(cv):
    egg(cv, 168)
    milk_carton(cv, 258)
    cheese(cv, 348)
    tomato(cv, 466)
    jar(cv, 584)
    cake(cv, 668)
    carrot(cv, 782)
    lemon(cv, 866)
    stub_left(cv)
    fallen_bottle(cv)


# ---- the durian, holding court ----

def sparkle(cv, x, y, r, color):
    p = [(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y), (x + r * 0.28, y + r * 0.28),
         (x, y + r), (x - r * 0.28, y + r * 0.28), (x - r, y), (x - r * 0.28, y - r * 0.28)]
    cv.polygon(pts(p), color)


def durian(cv):
    cx, cy, rx, ry = 512, 700, 172, 205
    # cushion throne
    cv.ellipse(S(cx), S(914), S(232), S(24), C('#16242f'))
    cv.ellipse(S(cx), S(894), S(218), S(46), OUTLINE)
    cv.ellipse(S(cx), S(894), S(210), S(40), C('#b03a3a'))
    cv.ellipse(S(cx), S(884), S(192), S(34), C('#c24848'))
    piping = [(cx + 204 * math.cos(a), 894 + 38 * math.sin(a))
              for a in [math.radians(d) for d in range(8, 173, 6)]]
    cv.polyline(pts(piping), S(6), C('#f2c14e'))
    for tx in (cx - 212, cx + 212):
        cv.circle(S(tx), S(900), S(13), C('#f2c14e'))
    # feet
    cv.ellipse(S(cx - 66), S(892), S(34), S(16), OUTLINE)
    cv.ellipse(S(cx + 66), S(892), S(34), S(16), OUTLINE)
    cv.ellipse(S(cx - 66), S(890), S(29), S(13), C('#4f6d26'))
    cv.ellipse(S(cx + 66), S(890), S(29), S(13), C('#4f6d26'))
    # thick woody stem, leaning, behind the crown
    cv.thick_line(S(cx + 6), S(cy - ry + 26), S(cx + 34), S(cy - ry - 44), S(34), OUTLINE)
    cv.thick_line(S(cx + 6), S(cy - ry + 26), S(cx + 34), S(cy - ry - 44), S(25), C('#7a5a36'))
    cv.thick_line(S(cx + 12), S(cy - ry + 18), S(cx + 36), S(cy - ry - 38), S(8), C('#96703f'))
    # silhouette spikes (drawn before the body so their bases tuck under)
    steps = 72
    for i in range(steps):
        a = 2 * math.pi * i / steps
        deg = math.degrees(a) % 360
        if 246 < deg < 294:            # leave room for stem + crown
            continue
        spread = 0.062
        b1 = (cx + rx * math.cos(a - spread), cy + ry * math.sin(a - spread))
        b2 = (cx + rx * math.cos(a + spread), cy + ry * math.sin(a + spread))
        tip = (cx + (rx + 54) * math.cos(a), cy + (ry + 54) * math.sin(a))
        mid = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        cv.polygon(pts([b1, tip, mid]), C('#7d9c42') if i % 2 else C('#6d9040'))
        cv.polygon(pts([mid, tip, b2]), C('#4f6d26') if i % 2 else C('#55702c'))
    # body
    cv.ellipse(S(cx), S(cy), S(rx + 6), S(ry + 6), OUTLINE)
    cv.ellipse(S(cx), S(cy), S(rx), S(ry), C('#6d8f36'))
    cv.ellipse(S(cx - 40), S(cy - 92), S(112), S(132), C('#7fa047'))
    # husk texture: rows of two-tone spikes inside the silhouette
    row = 0
    y = cy - ry + 58
    while y < cy + ry - 36:
        x = cx - rx + 36 + (29 if row % 2 else 0)
        while x < cx + rx - 22:
            inside = ((x - cx) / (rx * 0.95)) ** 2 + ((y - cy) / (ry * 0.95)) ** 2 < 1.0
            on_face = ((x - cx) / 104) ** 2 + ((y - (cy + 2)) / 118) ** 2 < 1.0
            if inside and not on_face:
                cv.polygon(pts([(x - 19, y), (x, y), (x, y + 40)]), C('#87a848'))
                cv.polygon(pts([(x, y), (x + 19, y), (x, y + 40)]), C('#55702c'))
            x += 58
        y += 52
        row += 1
    # segment seams
    for off in (-100, 100):
        seam = []
        for i in range(25):
            t = -1 + 2 * i / 24.0
            seam.append((cx + off * math.sqrt(max(0.0, 1 - t * t)) * 1.32, cy + t * (ry - 30)))
        cv.polyline(pts(seam), S(5), C('#47611f'))
    # arms: one akimbo, one raised in a royal wave
    arm(cv, [(cx - 160, cy + 30), (cx - 212, cy + 78), (cx - 156, cy + 106)],
        C('#5f7f30'), 17)
    hand(cv, cx - 152, cy + 108, 16, skin='#7fa047')
    arm(cv, [(cx + 160, cy + 18), (cx + 218, cy - 40), (cx + 204, cy - 112)],
        C('#5f7f30'), 17)
    hand(cv, cx + 202, cy - 120, 16, skin='#7fa047')
    # face: proud closed eyes, smug smile, cream muzzle
    cv.ellipse(S(cx), S(cy + 36), S(64), S(46), C('#f0e3b0'))
    eye_closed_happy(cv, cx - 46, cy - 30, 16)
    eye_closed_happy(cv, cx + 46, cy - 30, 16)
    cv.thick_line(S(cx - 66), S(cy - 62), S(cx - 30), S(cy - 68), S(7), OUTLINE)
    cv.thick_line(S(cx + 30), S(cy - 68), S(cx + 66), S(cy - 62), S(7), OUTLINE)
    cv.ellipse(S(cx), S(cy + 12), S(11), S(8), C('#47611f'))
    mouth_smug(cv, cx, cy + 44, 56)
    cheek(cv, cx - 78, cy + 28, 15)
    cheek(cv, cx + 78, cy + 28, 15)
    # little tilted crown, perched left of the stem
    kx, ky = cx - 44, cy - ry + 6
    crown = [(kx - 58, ky), (kx - 58, ky - 62), (kx - 29, ky - 26),
             (kx, ky - 78), (kx + 29, ky - 26), (kx + 58, ky - 62),
             (kx + 58, ky)]
    cv.polygon(pts(rot(scaled(crown, kx, ky - 34, 1.10), kx, ky, -13)), OUTLINE)
    cv.polygon(pts(rot(crown, kx, ky, -13)), C('#f2c14e'))
    band = [(kx - 58, ky - 14), (kx + 58, ky - 14), (kx + 58, ky), (kx - 58, ky)]
    cv.polygon(pts(rot(band, kx, ky, -13)), C('#d9a83a'))
    for gx, gy, col in ((-34, -34, '#c22f42'), (0, -46, '#2fa8a0'), (34, -34, '#7a4fa3')):
        p = rot([(kx + gx, ky + gy)], kx, ky, -13)[0]
        cv.circle(S(p[0]), S(p[1]), S(9), C(col))
    sparkle(cv, cx - 132, cy - 210, 20, C('#ffe9b0'))
    sparkle(cv, cx + 128, cy - 178, 15, C('#ffe9b0'))
    sparkle(cv, cx - 204, cy - 60, 14, C('#ffffff'))
    sparkle(cv, cx + 196, cy + 122, 13, C('#ffe9b0'))


def stink(cv):
    """Wavy smell lines rising from the durian into the gap in the crowd."""
    for x, y0, phase, col in ((424, 528, 0.0, '#7fbf4a'), (512, 552, 1.6, '#95cc5e'),
                              (600, 528, 3.1, '#7fbf4a')):
        p = []
        for i in range(41):
            t = i / 40.0
            p.append((x + 14 * math.sin(phase + t * 9.5), y0 - t * (y0 - 382)))
        cv.polyline(pts(p), S(8), C(col))
        for dx, dy, r in ((-13, -4, 12), (11, -9, 15), (0, -20, 11)):
            cv.circle(S(x + dx), S(378 + dy), S(r), C('#b7e08e'))
    for x, flip in ((340, -1), (684, 1)):
        p = []
        for i in range(31):
            t = i / 30.0
            p.append((x + flip * (t * 42) + 9 * math.sin(t * 8.0), 612 - t * 116))
        cv.polyline(pts(p), S(8), C('#7fbf4a'))


def bulb(cv):
    cv.rect(S(490), S(84), S(534), S(106), C('#8a97a5'))
    cv.circle(S(512), S(128), S(29), OUTLINE)
    cv.circle(S(512), S(128), S(24), C('#ffe9b0'))
    cv.circle(S(504), S(120), S(8), C('#fff7dd'))


def render():
    cv = Canvas(W, H, C('#0e141d'))
    fridge(cv)
    crowd(cv)
    durian(cv)
    stink(cv)
    bulb(cv)
    # fridge door frame
    cv.rect(0, 0, W, S(36), C('#0a0f16'))
    cv.rect(0, H - S(36), W, H, C('#0a0f16'))
    cv.rect(0, 0, S(44), H, C('#0a0f16'))
    cv.rect(W - S(44), 0, W, H, C('#0a0f16'))
    return cv


# ---------------------------------------------------------------- output

def downscale(cv):
    """Box-downscale the supersampled framebuffer to SIZE x SIZE RGB rows."""
    src, w = cv.px, cv.w
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        r0 = (2 * y) * w * 3
        r1 = (2 * y + 1) * w * 3
        o = y * SIZE * 3
        for x in range(SIZE):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
            o += 3
    return out


def png_bytes(rgb, size):
    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data
                + struct.pack('>I', binascii.crc32(tag + data) & 0xffffffff))

    raw = bytearray()
    stride = size * 3
    for y in range(size):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr)
            + chunk(b'IDAT', zlib.compress(bytes(raw), 9))
            + chunk(b'IEND', b''))


def main():
    rgb = downscale(render())
    data = png_bytes(rgb, SIZE)
    out = '/output/entry.png' if os.path.isdir('/output') else 'entry.png'
    with open(out, 'wb') as f:
        f.write(data)
    print('wrote %s (%d bytes)' % (out, len(data)))


if __name__ == '__main__':
    sys.exit(main())
