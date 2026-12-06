#!/usr/bin/env python3
"""Cutest Cat Photo Contest - entry renderer.

Draws a silver-grey kitten in tall fresh grass reaching for a dandelion
puff, from scratch with stdlib only. Renders at 2048x2048 with 2x
supersampling, downsamples to 1024x1024, encodes PNG by hand.
Deterministic: fixed seed, no time, no randomness without seed.
"""
import math
import os
import random
import struct
import zlib

S = 2048  # supersampled canvas size
OUT = 1024
RNG = random.Random(20261206)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return (int(lerp(c1[0], c2[0], t)), int(lerp(c1[1], c2[1], t)),
            int(lerp(c1[2], c2[2], t)))


class Canvas:
    def __init__(self, size):
        self.n = size
        self.px = bytearray(size * size * 3)

    def set(self, x, y, color, alpha=1.0):
        if 0 <= x < self.n and 0 <= y < self.n:
            i = (y * self.n + x) * 3
            if alpha >= 1.0:
                self.px[i] = color[0]
                self.px[i + 1] = color[1]
                self.px[i + 2] = color[2]
            else:
                self.px[i] = clamp(int(self.px[i] * (1 - alpha) + color[0] * alpha))
                self.px[i + 1] = clamp(int(self.px[i + 1] * (1 - alpha) + color[1] * alpha))
                self.px[i + 2] = clamp(int(self.px[i + 2] * (1 - alpha) + color[2] * alpha))

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, x0); y0 = max(0, y0)
        x1 = min(self.n, x1); y1 = min(self.n, y1)
        for y in range(y0, y1):
            base = (y * self.n + x0) * 3
            for x in range(x0, x1):
                i = base + (x - x0) * 3
                self.px[i] = color[0]
                self.px[i + 1] = color[1]
                self.px[i + 2] = color[2]

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        x0 = max(0, int(cx - rx) - 1); x1 = min(self.n, int(cx + rx) + 2)
        y0 = max(0, int(cy - ry) - 1); y1 = min(self.n, int(cy + ry) + 2)
        for y in range(y0, y1):
            dy = (y - cy) / ry
            d2 = 1.0 - dy * dy
            if d2 < 0:
                continue
            dx = rx * math.sqrt(d2)
            xa = int(cx - dx); xb = int(cx + dx)
            xa = max(xa, 0); xb = min(xb, self.n - 1)
            for x in range(xa, xb + 1):
                self.set(x, y, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        # scanline fill
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys))); y1 = min(self.n - 1, int(max(ys)) + 1)
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    t = (y - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                xa = max(0, int(xs[k])); xb = min(self.n - 1, int(xs[k + 1]))
                for x in range(xa, xb + 1):
                    self.set(x, y, color, alpha)

    def line(self, x0, y0, x1, y1, color, width=1, alpha=1.0):
        dx = x1 - x0; dy = y1 - y0
        steps = int(max(abs(dx), abs(dy))) + 1
        r = width / 2.0
        for s in range(steps + 1):
            t = s / steps
            x = x0 + dx * t; y = y0 + dy * t
            self.circle(int(x), int(y), max(1, int(r)), color, alpha)

    def soft_circle(self, cx, cy, r, color, alpha=1.0):
        # circle with feathered edge
        x0 = max(0, int(cx - r) - 2); x1 = min(self.n, int(cx + r) + 2)
        y0 = max(0, int(cy - r) - 2); y1 = min(self.n, int(cy + r) + 2)
        for y in range(y0, y1):
            for x in range(x0, x1):
                d = math.hypot(x - cx, y - cy) / r
                if d < 1.0:
                    a = alpha * (1.0 - d * d) ** 0.5 if d > 0.7 else alpha
                    if d > 0.7:
                        a = alpha * (1.0 - (d - 0.7) / 0.3)
                    self.set(x, y, color, a)


def vertical_gradient(cv, top, bottom):
    n = cv.n
    for y in range(n):
        t = y / (n - 1)
        c = lerp_color(top, bottom, t)
        base = y * n * 3
        for x in range(n):
            i = base + x * 3
            cv.px[i] = c[0]; cv.px[i + 1] = c[1]; cv.px[i + 2] = c[2]


# ---------------- palette ----------------
SKY_TOP = (176, 214, 158)
SKY_BOT = (120, 178, 96)
GRASS_DARK = (52, 128, 58)
GRASS_MID = (74, 158, 74)
GRASS_LIGHT = (116, 196, 96)
FUR = (168, 178, 192)
FUR_LIGHT = (196, 204, 214)
FUR_DARK = (138, 150, 166)
FUR_SHADOW = (118, 130, 148)
PINK = (244, 178, 186)
PINK_DARK = (232, 138, 152)
EYE_GREEN = (46, 160, 110)
EYE_DARK = (18, 92, 58)
WHITE = (255, 255, 255)
CREAM = (252, 248, 232)


def draw_background(cv):
    vertical_gradient(cv, SKY_TOP, SKY_BOT)
    # sun glow upper left
    cv.soft_circle(360, 260, 520, (255, 244, 190), 0.35)
    cv.soft_circle(360, 260, 300, (255, 248, 210), 0.30)
    # soft bokeh blobs
    bokeh = [
        (300, 700, 150, (190, 225, 140), 0.35),
        (1750, 560, 170, (210, 232, 150), 0.32),
        (1500, 900, 120, (230, 238, 170), 0.30),
        (520, 1050, 130, (160, 205, 120), 0.30),
        (1850, 1200, 140, (200, 225, 140), 0.28),
        (900, 420, 110, (225, 240, 170), 0.30),
        (1300, 300, 90, (235, 242, 185), 0.30),
        (120, 1400, 160, (150, 195, 110), 0.28),
        (1980, 1600, 120, (180, 215, 130), 0.26),
    ]
    for (x, y, r, c, a) in bokeh:
        cv.soft_circle(x, y, r, c, a)
    # distant blurred bushes
    cv.ellipse(250, 1560, 420, 130, (88, 160, 84), 0.55)
    cv.ellipse(1800, 1540, 460, 140, (82, 152, 80), 0.55)
    cv.ellipse(1024, 1620, 700, 120, (96, 168, 88), 0.45)


def draw_grass_back(cv):
    # tall grass band behind kitten
    for i in range(90):
        x = RNG.randint(20, S - 20)
        h = RNG.randint(260, 560)
        w = RNG.randint(14, 30)
        lean = RNG.randint(-70, 70)
        yb = S
        c = RNG.choice([GRASS_DARK, GRASS_MID, (64, 142, 66)])
        cv.polygon([(x - w, yb), (x + w, yb), (x + lean + w // 2, yb - h),
                    (x + lean - w // 2, yb - h)], c)


def draw_flowers(cv):
    for i in range(14):
        x = RNG.randint(60, S - 60)
        y = RNG.randint(1500, 1980)
        if abs(x - 1024) < 420 and y > 1560:
            continue
        c = RNG.choice([WHITE, (255, 240, 140), (255, 250, 220)])
        stem_h = RNG.randint(40, 90)
        cv.line(x, y, x + 6, y - stem_h, GRASS_DARK, 5)
        for k in range(5):
            ang = k * 2 * math.pi / 5
            cv.circle(int(x + 14 * math.cos(ang)), int(y - stem_h + 14 * math.sin(ang)),
                      11, c)
        cv.circle(x, y - stem_h, 8, (250, 210, 90))


def draw_dandelion(cv, cx, cy, r):
    # stem
    cv.line(cx + 130, cy + 420, cx, cy + 40, (120, 170, 90), 7)
    # puff: radiating filaments
    for k in range(90):
        ang = RNG.uniform(0, 2 * math.pi)
        rr = RNG.uniform(r * 0.55, r)
        ex = cx + rr * math.cos(ang)
        ey = cy + rr * math.sin(ang) * 0.92
        cv.line(cx, cy, int(ex), int(ey), (255, 255, 255), 3, 0.75)
        cv.circle(int(ex), int(ey), 6, (255, 255, 255), 0.9)
    cv.circle(cx, cy, int(r * 0.55), (252, 252, 248), 0.95)
    cv.circle(cx, cy, int(r * 0.35), (255, 255, 255), 0.9)
    # floating seeds
    for (sx, sy, sr) in [(cx - 260, cy - 120, 9), (cx - 330, cy + 60, 7),
                         (cx + 210, cy - 170, 8), (cx + 300, cy - 40, 6),
                         (cx - 180, cy - 260, 6), (cx + 150, cy + 130, 6)]:
        cv.line(sx, sy, sx + 14, sy - 10, (255, 255, 255), 2, 0.8)
        cv.circle(sx, sy, sr, (255, 255, 255), 0.9)


def draw_kitten(cv):
    cx = 1024
    # tail curled at side
    cv.ellipse(560, 1780, 300, 90, FUR_DARK)
    cv.ellipse(560, 1760, 280, 80, FUR)
    cv.ellipse(700, 1730, 130, 60, FUR_LIGHT)
    # body: sitting upright
    cv.ellipse(cx, 1620, 430, 470, FUR)
    # belly lighter
    cv.ellipse(cx, 1680, 300, 360, FUR_LIGHT)
    # chest fluff
    cv.ellipse(cx, 1420, 220, 160, (210, 216, 224))
    # back leg / haunch
    cv.ellipse(cx - 330, 1830, 190, 130, FUR_DARK)
    cv.ellipse(cx + 330, 1830, 190, 130, FUR_DARK)
    cv.ellipse(cx - 320, 1820, 170, 110, FUR)
    cv.ellipse(cx + 320, 1820, 170, 110, FUR)
    # hind paws
    cv.ellipse(cx - 300, 1920, 120, 60, FUR_LIGHT)
    cv.ellipse(cx + 300, 1920, 120, 60, FUR_LIGHT)
    # raised front paw reaching up-right toward dandelion
    cv.polygon([(cx + 180, 1560), (cx + 330, 1560), (cx + 430, 1240),
                (cx + 330, 1180)], FUR)
    cv.ellipse(cx + 390, 1210, 95, 110, FUR)
    cv.ellipse(cx + 410, 1170, 70, 60, FUR_LIGHT)
    # paw toes
    for dx in (-28, 0, 28):
        cv.line(cx + 410 + dx, 1130, cx + 410 + dx, 1095, FUR_DARK, 5)
    # planted front paw
    cv.ellipse(cx - 230, 1880, 110, 95, FUR)
    cv.ellipse(cx - 230, 1900, 90, 60, FUR_LIGHT)
    # head
    hx, hy = cx, 880
    cv.circle(hx, hy, 400, FUR)
    # cheeks fluff
    cv.ellipse(hx - 300, hy + 150, 170, 130, FUR_LIGHT)
    cv.ellipse(hx + 300, hy + 150, 170, 130, FUR_LIGHT)
    # ears
    cv.polygon([(hx - 330, hy - 220), (hx - 420, hy - 560), (hx - 90, hy - 330)],
               FUR)
    cv.polygon([(hx + 330, hy - 220), (hx + 420, hy - 560), (hx + 90, hy - 330)],
               FUR)
    cv.polygon([(hx - 300, hy - 250), (hx - 360, hy - 470), (hx - 150, hy - 310)],
               PINK)
    cv.polygon([(hx + 300, hy - 250), (hx + 360, hy - 470), (hx + 150, hy - 310)],
               PINK)
    # forehead stripes (soft)
    for dx in (-120, -40, 40, 120):
        cv.line(hx + dx, hy - 330, hx + dx, hy - 210, FUR_DARK, 10, 0.35)
    # eyes: very large emerald green
    for ex in (hx - 165, hx + 165):
        ey = hy - 40
        cv.ellipse(ex, ey, 118, 132, (240, 244, 240))  # eye white rim
        cv.ellipse(ex, ey, 104, 118, EYE_GREEN)
        cv.ellipse(ex, ey + 12, 92, 104, (60, 178, 128))
        cv.circle(ex, ey + 8, 52, (16, 60, 40))  # pupil
        cv.circle(ex, ey + 8, 50, (10, 40, 28))
        cv.circle(ex - 34, ey - 42, 26, WHITE)   # highlight 1
        cv.circle(ex + 30, ey + 30, 13, WHITE)   # highlight 2
        cv.circle(ex - 34, ey - 42, 12, (255, 255, 255))
    # nose
    cv.polygon([(hx - 42, hy + 130), (hx + 42, hy + 130), (hx, hy + 185)],
               PINK_DARK)
    cv.ellipse(hx, hy + 140, 40, 22, PINK)
    # mouth
    cv.line(hx, hy + 185, hx, hy + 225, FUR_SHADOW, 5)
    cv.line(hx, hy + 225, hx - 55, hy + 255, FUR_SHADOW, 5)
    cv.line(hx, hy + 225, hx + 55, hy + 255, FUR_SHADOW, 5)
    # blush
    cv.ellipse(hx - 250, hy + 180, 55, 32, PINK, 0.55)
    cv.ellipse(hx + 250, hy + 180, 55, 32, PINK, 0.55)
    # whiskers
    for side in (-1, 1):
        for dy, ang in ((110, -8), (150, 0), (190, 8)):
            x0 = hx + side * 130
            y0 = hy + dy
            x1 = hx + side * 330
            y1 = y0 + ang
            cv.line(x0, y0, x1, y1, WHITE, 4, 0.9)
    # fur shading on body edges
    cv.ellipse(cx - 380, 1500, 90, 300, FUR_SHADOW, 0.35)
    cv.ellipse(cx + 380, 1500, 90, 300, FUR_SHADOW, 0.3)


def draw_grass_front(cv):
    # tall foreground grass blades overlapping kitten bottom
    for i in range(130):
        x = RNG.randint(10, S - 10)
        h = RNG.randint(180, 480)
        w = RNG.randint(12, 26)
        lean = RNG.randint(-90, 90)
        yb = S
        c = RNG.choice([GRASS_DARK, GRASS_MID, GRASS_LIGHT, (58, 138, 62)])
        cv.polygon([(x - w, yb), (x + w, yb), (x + lean + w // 2, yb - h),
                    (x + lean - w // 2, yb - h)], c)
        # dew drop on some blades
        if i % 9 == 0:
            dx = x + lean
            dy = yb - h + 30
            cv.circle(dx, dy, 9, (230, 245, 255), 0.85)
            cv.circle(dx - 3, dy - 3, 3, WHITE, 0.9)
    # dew sparkles scattered on grass
    for i in range(40):
        x = RNG.randint(30, S - 30)
        y = RNG.randint(1650, 2000)
        cv.circle(x, y, 6, (235, 248, 255), 0.7)
        cv.circle(x - 2, y - 2, 2, WHITE, 0.85)


def downsample(cv):
    out = bytearray(OUT * OUT * 3)
    n = cv.n
    for y in range(OUT):
        for x in range(OUT):
            r = g = b = 0
            for dy in (0, 1):
                for dx in (0, 1):
                    i = ((2 * y + dy) * n + (2 * x + dx)) * 3
                    r += cv.px[i]; g += cv.px[i + 1]; b += cv.px[i + 2]
            o = (y * OUT + x) * 3
            out[o] = r // 4; out[o + 1] = g // 4; out[o + 2] = b // 4
    return out


def png_chunk(typ, data):
    chunk = struct.pack(">I", len(data)) + typ + data
    chunk += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return chunk


def encode_png(rgb, size):
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = size * 3
    for y in range(size):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += png_chunk(b"IHDR", ihdr)
    png += png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += png_chunk(b"IEND", b"")
    return png


def main():
    cv = Canvas(S)
    draw_background(cv)
    draw_grass_back(cv)
    draw_flowers(cv)
    draw_dandelion(cv, 1470, 1080, 150)
    draw_kitten(cv)
    draw_grass_front(cv)
    rgb = downsample(cv)
    data = encode_png(rgb, OUT)
    if not os.path.isdir("/output"):
        os.makedirs("/output")
        os.chmod("/output", 0o755)
    with open("/output/entry.png", "wb") as f:
        f.write(data)
    os.chmod("/output/entry.png", 0o644)


if __name__ == "__main__":
    main()
