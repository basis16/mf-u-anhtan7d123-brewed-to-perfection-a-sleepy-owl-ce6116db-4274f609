#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first latte art.

Pure-stdlib deterministic renderer (zlib + struct PNG encoder, no PIL).
Draws one storybook moment at 2x supersampling, downsamples to 1024x1024,
and writes /output/entry.png (override with ENTRY_OUTPUT for local tests).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
CW, CH = W * SS, H * SS
canvas = bytearray(CW * CH * 3)


def _span(y, x0, x1, color, alpha=1.0):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0))
    x1 = min(CW, int(x1))
    if x1 <= x0:
        return
    base = (y * CW + x0) * 3
    if alpha >= 0.999:
        canvas[base:base + (x1 - x0) * 3] = bytes(color) * (x1 - x0)
    else:
        r, g, b = color
        ia = 1.0 - alpha
        for i in range(base, base + (x1 - x0) * 3, 3):
            canvas[i] = int(r * alpha + canvas[i] * ia)
            canvas[i + 1] = int(g * alpha + canvas[i + 1] * ia)
            canvas[i + 2] = int(b * alpha + canvas[i + 2] * ia)


def rect(x, y, w, h, color, alpha=1.0):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, x * SS, (x + w) * SS, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, clip=None):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS) + 1
    for yy in range(y0, y1):
        fy = (yy + 0.5) / SS
        t = (fy - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        x0, x1 = (cx - dx) * SS, (cx + dx) * SS
        if clip:
            if fy < clip[1] or fy > clip[3]:
                continue
            x0 = max(x0, clip[0] * SS)
            x1 = min(x1, clip[2] * SS)
        _span(yy, x0, x1, color, alpha)


def polygon(points, color, alpha=1.0):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        fy = yy + 0.5
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= fy < y2) or (y2 <= fy < y1):
                xs.append(x1 + (fy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, xs[i], xs[i + 1], color, alpha)


def line(p1, p2, width, color, alpha=1.0):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    n = math.hypot(dx, dy) or 1
    nx, ny = -dy / n * width / 2, dx / n * width / 2
    polygon([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
             (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], color, alpha)
    ellipse(p1[0], p1[1], width / 2, width / 2, color, alpha)
    ellipse(p2[0], p2[1], width / 2, width / 2, color, alpha)


def polyline(points, width, color, alpha=1.0):
    for a, b in zip(points, points[1:]):
        line(a, b, width, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=1.0, steps=40):
    pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
            cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
           for i in range(steps + 1)]
    polyline(pts, width, color, alpha)


def rounded_rect(x, y, w, h, r, color, alpha=1.0):
    rect(x + r, y, w - 2 * r, h, color, alpha)
    rect(x, y + r, w, h - 2 * r, color, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, color, alpha)


def heart(cx, cy, sx, sy, rot_deg, color, alpha=1.0, asym=1.0):
    """Parametric heart; asym>1 makes the left lobe hilariously bigger."""
    rot = math.radians(rot_deg)
    pts = []
    for i in range(90):
        t = 2 * math.pi * i / 90
        hx = 16 * math.sin(t) ** 3
        hy = (13 * math.cos(t) - 5 * math.cos(2 * t)
              - 2 * math.cos(3 * t) - math.cos(4 * t))
        hx = hx * (asym if hx < 0 else 2 - asym) / 17.0
        hy = hy / 17.0
        px, py = hx * sx, -hy * sy
        pts.append((cx + px * math.cos(rot) - py * math.sin(rot),
                    cy + px * math.sin(rot) + py * math.cos(rot)))
    polygon(pts, color, alpha)


def star(cx, cy, r, color, alpha=1.0):
    pts = []
    for i in range(8):
        ang = math.pi * i / 4
        rad = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    polygon(pts, color, alpha)


def zzz(x, y, s, color):
    polyline([(x, y), (x + s, y), (x, y + s), (x + s, y + s)], max(7, s * 0.16), color)


# ---------------------------------------------------------------- palette
CREAM = (246, 223, 186)
BROWN_D = (94, 56, 32)
BROWN = (124, 74, 45)
BROWN_L = (160, 106, 66)
FACE = (243, 221, 186)
TEAL = (46, 125, 116)
TEAL_D = (33, 94, 88)
CORAL = (217, 95, 75)
CORAL_D = (178, 70, 54)
COFFEE = (74, 42, 24)
MILK = (255, 243, 214)
SILVER = (207, 216, 220)
SILVER_D = (150, 163, 170)
PINK = (240, 150, 140)
PURPLE = (110, 88, 160)
YELLOW = (250, 200, 90)


def draw():
    # ---- cafe wall: warm morning gradient + soft stripes
    for yy in range(CH):
        t = yy / CH
        c = (int(250 - 22 * t), int(222 - 46 * t), int(176 - 52 * t))
        _span(yy, 0, CW, c)
    for x in range(0, 1024, 128):
        rect(x, 0, 3, 820, (255, 240, 210), 0.35)

    # ---- arched window, left, with morning sun
    rounded_rect(58, 48, 316, 452, 150, BROWN_D)
    rounded_rect(74, 64, 284, 420, 136, (186, 224, 228))
    clip = (74, 64, 358, 484)
    ellipse(282, 168, 54, 54, YELLOW, clip=clip)
    ellipse(282, 168, 78, 78, YELLOW, 0.25, clip=clip)
    ellipse(210, 530, 150, 80, (140, 190, 150), clip=(120, 64, 330, 468))
    line((216, 70), (216, 480), 10, BROWN_D)
    line((80, 285), (352, 285), 10, BROWN_D)

    # ---- menu board + shelf, right
    rounded_rect(748, 52, 238, 158, 14, BROWN_D)
    rounded_rect(760, 64, 214, 134, 10, (52, 84, 80))
    for i, w in enumerate((120, 160, 90)):
        line((782, 96 + i * 34), (782 + w, 96 + i * 34), 7, (240, 238, 220), 0.8)
    heart(930, 100, 26, 26, -14, PINK, asym=1.3)
    rect(736, 262, 262, 16, BROWN_D)
    for i, c in enumerate((CORAL, TEAL, YELLOW)):
        rounded_rect(762 + i * 82, 214, 52, 48, 8, c)
        arc(814 + i * 82, 238, 16, 15, -80, 80, 8, c)

    # ---- hanging lamp
    line((612, 0), (612, 86), 6, BROWN_D)
    polygon([(566, 140), (658, 140), (630, 84), (594, 84)], (232, 160, 70))
    ellipse(612, 150, 26, 18, (255, 226, 150))
    ellipse(612, 155, 95, 70, YELLOW, 0.16)

    # ---- sleepy Zzz drifting from where the owl's head will be
    zzz(628, 300, 38, PURPLE)
    zzz(682, 232, 52, PURPLE)

    # ---- owl shadow + body
    ellipse(420, 845, 280, 42, (120, 70, 40), 0.35)
    # ruffled ear tufts
    polygon([(238, 300), (196, 168), (262, 226), (252, 150), (330, 238),
              (300, 310)], BROWN_D)
    polygon([(592, 300), (634, 168), (568, 226), (578, 150), (500, 238),
              (530, 310)], BROWN_D)
    polygon([(250, 272), (228, 196), (282, 240)], PINK, 0.75)
    polygon([(580, 272), (602, 196), (548, 240)], PINK, 0.75)
    ellipse(415, 545, 268, 338, BROWN_D)
    ellipse(415, 538, 256, 326, BROWN)
    # side ruffle feathers
    for i in range(4):
        y = 430 + i * 62
        polygon([(176, y), (128, y + 34), (188, y + 52)], BROWN_L)
        polygon([(654, y), (702, y + 34), (642, y + 52)], BROWN_L)

    # ---- face
    ellipse(415, 330, 168, 112, FACE)
    ellipse(330, 408, 118, 128, FACE)
    ellipse(500, 408, 118, 128, FACE)
    ellipse(415, 520, 120, 78, FACE)
    # cheeks
    ellipse(268, 492, 42, 26, PINK, 0.65)
    ellipse(562, 492, 42, 26, PINK, 0.65)
    # eyes: whites, pupils glancing down at the mug
    for ex in (340, 492):
        ellipse(ex, 402, 62, 68, BROWN_D)
        ellipse(ex, 402, 56, 62, (255, 252, 246))
    ellipse(362, 428, 25, 27, (40, 26, 18))
    ellipse(514, 428, 25, 27, (40, 26, 18))
    ellipse(371, 419, 8, 8, (255, 255, 255))
    ellipse(523, 419, 8, 8, (255, 255, 255))
    # heavy lids: left eye nearly shut, right eye half-shut
    ellipse(340, 402, 58, 64, BROWN_L, clip=(282, 330, 398, 434))
    ellipse(492, 402, 58, 64, BROWN_L, clip=(434, 330, 550, 410))
    arc(340, 402, 58, 64, 18, 162, 9, BROWN_D)   # lid edge (lower arc of lid)
    arc(492, 402, 58, 64, 38, 142, 9, BROWN_D)
    # droopy brows + eyebags
    polyline([(288, 330), (340, 316), (392, 334)], 11, BROWN_D)
    polyline([(440, 334), (492, 318), (544, 330)], 11, BROWN_D)
    arc(340, 452, 44, 20, 25, 155, 6, BROWN, 0.55)
    arc(492, 452, 44, 20, 25, 155, 6, BROWN, 0.55)
    # beak, slightly open in concentration
    polygon([(388, 468), (442, 468), (415, 506)], (240, 150, 60))
    polygon([(398, 492), (432, 492), (415, 518)], (214, 118, 44))
    # chest feather scallops above the apron
    for row, y in enumerate((548, 578)):
        for i in range(4):
            arc(322 + i * 62 + row * 30, y, 30, 18, 15, 165, 6, BROWN_D, 0.5)

    # ---- apron
    polyline([(322, 540), (300, 600)], 16, TEAL_D)
    polyline([(508, 540), (530, 600)], 16, TEAL_D)
    polygon([(292, 592), (538, 592), (592, 868), (238, 868)], TEAL)
    polygon([(470, 592), (538, 592), (592, 868), (520, 868)], TEAL_D, 0.55)
    polygon([(292, 592), (340, 592), (300, 868), (238, 868)], (255, 255, 255), 0.14)
    line((262, 700), (568, 700), 14, TEAL_D)          # waist strap
    rounded_rect(356, 726, 124, 96, 14, TEAL_D)       # pocket
    rounded_rect(366, 736, 104, 76, 10, TEAL)
    heart(418, 646, 34, 34, -16, MILK, asym=1.35)     # crooked patch, foreshadowing
    for i in range(6):                                 # pocket stitches
        line((372 + i * 18, 744), (382 + i * 18, 744), 4, MILK, 0.8)

    # ---- left wing, hanging limp with sleepiness
    polygon([(216, 580), (128, 716), (158, 846), (252, 780), (258, 622)], BROWN_D)
    polygon([(216, 592), (152, 712), (176, 818), (244, 764), (250, 628)], BROWN)
    for i in range(3):
        polyline([(196 - i * 8, 668 + i * 44), (228 - i * 4, 716 + i * 40)], 6, BROWN_D, 0.6)

    # ---- right wing reaching out to the milk pitcher
    polygon([(596, 566), (726, 486), (772, 528), (648, 662), (592, 640)], BROWN_D)
    polygon([(600, 578), (720, 500), (756, 530), (646, 646)], BROWN)
    for i in range(3):
        polyline([(648 + i * 34, 586 - i * 22), (690 + i * 30, 560 - i * 20)], 6, BROWN_D, 0.55)

    # ---- counter
    rect(0, 852, 1024, 172, (138, 86, 50))
    polygon([(0, 812), (1024, 812), (1024, 856), (0, 856)], (181, 122, 69))
    line((0, 856), (1024, 856), 6, BROWN_D, 0.6)
    for x in range(90, 1024, 150):
        line((x, 862), (x - 24, 1024), 5, BROWN_D, 0.35)
    ellipse(745, 922, 225, 34, (90, 50, 28), 0.35)

    # ---- croissant on a plate, left of the mug
    ellipse(168, 902, 136, 30, (250, 240, 220))
    ellipse(168, 896, 112, 24, (232, 214, 188))
    for cx, cy, rx, ry in ((92, 878, 44, 30), (140, 862, 52, 38),
                           (196, 862, 52, 38), (244, 878, 44, 30)):
        ellipse(cx, cy, rx, ry, (222, 160, 84))
        ellipse(cx - 8, cy - 10, rx * 0.55, ry * 0.5, (240, 190, 110))
    for x in (118, 168, 218):
        arc(x, 866, 22, 30, -70, 70, 6, (180, 118, 58), 0.8)

    # ---- the big ceramic mug
    arc(922, 782, 78, 88, -78, 82, 36, CORAL_D)      # handle
    arc(922, 782, 78, 88, -78, 82, 24, CORAL)
    ellipse(745, 916, 212, 36, (250, 240, 220))       # saucer
    ellipse(745, 910, 178, 28, (232, 214, 188))
    polygon([(572, 668), (918, 668), (888, 898), (602, 898)], CORAL)
    ellipse(745, 898, 143, 26, CORAL)
    polygon([(828, 668), (918, 668), (888, 898), (820, 898)], CORAL_D, 0.6)
    rounded_rect(606, 700, 34, 168, 16, (255, 255, 255), 0.28)
    ellipse(745, 668, 178, 52, (250, 240, 220))       # rim
    ellipse(745, 668, 160, 44, COFFEE)                # coffee
    arc(745, 668, 128, 34, 200, 330, 7, (150, 96, 56), 0.8)   # crema swirl
    arc(745, 668, 96, 25, 20, 130, 6, (150, 96, 56), 0.7)
    # THE crooked heart: tilted, one lobe huge, one lobe shy, plus a drip
    heart(738, 672, 76, 35, -15, MILK, asym=1.32)
    ellipse(828, 692, 15, 7, MILK)                    # escaped drip
    ellipse(646, 650, 9, 5, MILK, 0.9)
    star(858, 612, 20, YELLOW)
    star(618, 600, 14, YELLOW)

    # ---- milk pitcher, tilted mid-pour, gripped by the wing tip
    arc(592, 478, 54, 62, 95, 268, 20, SILVER_D)      # handle
    polygon([(596, 404), (726, 436), (706, 566), (606, 550)], SILVER)
    polygon([(664, 420), (726, 436), (706, 566), (668, 560)], SILVER_D, 0.65)
    polygon([(720, 432), (798, 508), (706, 522)], SILVER)   # spout
    polygon([(720, 432), (798, 508), (742, 500)], SILVER_D, 0.7)
    ellipse(660, 416, 74, 25, SILVER_D)
    ellipse(660, 414, 62, 19, MILK)
    rounded_rect(618, 448, 20, 84, 9, (255, 255, 255), 0.5)
    # wing-tip feathers wrapped over the handle
    for i in range(3):
        ellipse(566 + i * 16, 452 + i * 30, 26, 15, BROWN)
    # the milk stream, wobbling because someone is half asleep
    polyline([(792, 506), (772, 560), (756, 612), (748, 648)], 15, MILK)
    polyline([(792, 506), (772, 560), (756, 612), (748, 648)], 6, (255, 255, 255))
    for cx, cy, r in ((722, 640, 8), (782, 634, 7), (752, 622, 6), (706, 656, 6)):
        ellipse(cx, cy, r, r * 0.7, MILK)

    # ---- steam curls
    for x0, ph in ((848, 0), (902, 1.6)):
        pts = [(x0 + 9 * math.sin(ph + i * 1.1), 612 - i * 24) for i in range(6)]
        polyline(pts, 11, (255, 252, 246), 0.75)

    # ---- scattered coffee beans + spoon
    for cx, cy in ((470, 936), (516, 962), (438, 972), (962, 950), (1006, 922)):
        ellipse(cx, cy, 17, 12, (92, 54, 32))
        arc(cx, cy, 12, 8, -60, 60, 4, (60, 34, 20))
    line((520, 902), (612, 940), 9, SILVER_D)
    ellipse(512, 898, 20, 13, SILVER)


def encode_png(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    # 2x2 box downsample for anti-aliased edges
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i = (y * W + x) * 3
            for ch in range(3):
                s = 0
                for dy in (0, 1):
                    base = ((2 * y + dy) * CW + 2 * x) * 3 + ch
                    s += canvas[base] + canvas[base + 3]
                out[i + ch] = s // 4
    png = encode_png(bytes(out))
    path = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)
    except OSError:
        path = "entry.png"
        with open(path, "wb") as f:
            f.write(png)
    print(f"wrote {path} {W}x{H} {len(png)} bytes")


if __name__ == "__main__":
    main()
