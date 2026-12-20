#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

A single-frame cartoon drawn from scratch with a tiny scanline
rasteriser (standard library only, so it runs in any sandbox):
a dramatically guilty orange tabby sits frozen beside a freshly
knocked-over coffee mug, one coffee-dripping paw still raised,
brown paw-prints trailing from the spill straight to the cat,
insisting it was like that when it got here.

Rendered at 2x and box-filtered down to 1024x1024 for clean edges.
Writes /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).
"""
import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
W = H = 1024
CW, CH = W * SS, H * SS
px = bytearray(CW * CH * 3)

# ---------------------------------------------------------------- palette
INK      = (58, 36, 28)     # warm dark-brown outline
CREAM    = (250, 231, 199)
WALL_TOP = (252, 222, 178)
WALL_BOT = (238, 192, 138)
TILE     = (226, 176, 124)
SKY      = (168, 216, 232)
SKY_LOW  = (214, 240, 244)
SUN      = (255, 214, 92)
WOOD     = (166, 106, 62)
WOOD_D   = (128, 76, 42)
WOOD_L   = (196, 136, 84)
CAT      = (244, 150, 62)   # orange tabby
CAT_D    = (214, 110, 38)
CAT_L    = (255, 190, 110)
WHITE    = (255, 250, 240)
PINK     = (244, 138, 150)
PINK_D   = (222, 104, 122)
GREEN    = (84, 168, 96)
RED      = (205, 52, 48)    # the mug
RED_D    = (160, 34, 34)
COFFEE   = (92, 50, 26)
COFFEE_D = (64, 32, 16)
COFFEE_L = (150, 94, 52)
TEAL     = (64, 140, 140)


def _blend_row(y, x0, x1, col, alpha):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    base = y * CW * 3
    if alpha >= 255:
        seg = bytes(col) * (x1 - x0 + 1)
        px[base + x0 * 3: base + (x1 + 1) * 3] = seg
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = col
        for x in range(x0, x1 + 1):
            i = base + x * 3
            px[i] = int(px[i] * ia + r * a)
            px[i + 1] = int(px[i + 1] * ia + g * a)
            px[i + 2] = int(px[i + 2] * ia + b * a)


def rect(x, y, w, h, col, alpha=255):
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
    for yy in range(y0, y1 + 1):
        _blend_row(yy, x0, x1, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=255):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0, y1 = int(cy - ry), int(cy + ry)
    for yy in range(y0, y1 + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _blend_row(yy, int(cx - dx), int(cx + dx), col, alpha)


def polygon(points, col, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for yy in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x1, y1e = pts[i]
            x2, y2e = pts[(i + 1) % n]
            if (y1e <= yy < y2e) or (y2e <= yy < y1e):
                nodes.append(x1 + (yy - y1e) / (y2e - y1e) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _blend_row(yy, int(nodes[i]), int(nodes[i + 1]), col, alpha)


def line(x1, y1, x2, y2, width, col, alpha=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist / max(1.0, width * 0.35)))
    r = width / 2.0
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, col, alpha)


def polyline(points, width, col, alpha=255):
    for a, b in zip(points, points[1:]):
        line(a[0], a[1], b[0], b[1], width, col, alpha)


def bezier(p0, p1, p2, p3, width, col, alpha=255):
    pts = []
    for i in range(41):
        t = i / 40.0
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    polyline(pts, width, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=255):
    pts = []
    steps = 48
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, width, col, alpha)


def outlined_ellipse(cx, cy, rx, ry, col, ow=5):
    ellipse(cx, cy, rx + ow, ry + ow, INK)
    ellipse(cx, cy, rx, ry, col)


def outlined_polygon(points, col, ow=5):
    polygon(points, col)
    polyline(points + [points[0]], ow * 2, INK)


def rounded_rect(x, y, w, h, r, col, alpha=255):
    rect(x + r, y, w - 2 * r, h, col, alpha)
    rect(x, y + r, w, h - 2 * r, col, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, col, alpha)


# ------------------------------------------------------------- tiny font
# 5x7 bitmaps, only the glyphs the caption needs.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    ".": [".....", ".....", ".....", ".....", ".....", ".....", "..#.."],
    " ": ["....."] * 7,
}


def draw_text(text, cx, y, sx, sy, col):
    spacing = sx + 1
    total = len(text) * (5 * sx + spacing) - spacing
    x = cx - total / 2
    for ch in text:
        glyph = FONT[ch]
        for row_i, row in enumerate(glyph):
            for col_i, bit in enumerate(row):
                if bit == "#":
                    rect(x + col_i * sx, y + row_i * sy, sx + 1.6, sy + 1, col)
        x += 5 * sx + spacing


# ------------------------------------------------------------------ scene
def background():
    # warm kitchen wall, vertical gradient
    for yy in range(0, 640):
        t = yy / 640.0
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        rect(0, yy, W, 1, col)
    # faint wall tiles
    for x in range(0, W + 1, 128):
        line(x, 0, x, 640, 3, TILE, 90)
    for y in range(64, 640, 128):
        line(0, y, W, y, 3, TILE, 90)

    # window, morning light, top-left
    rounded_rect(48, 52, 252, 322, 18, INK)
    rounded_rect(60, 64, 228, 298, 12, SKY)
    for yy in range(64, 362):
        t = (yy - 64) / 298.0
        col = tuple(int(SKY[i] + (SKY_LOW[i] - SKY[i]) * t) for i in range(3))
        rect(62, yy, 224, 1, col)
    ellipse(238, 128, 40, 40, SUN)
    ellipse(238, 128, 54, 54, SUN, 60)
    ellipse(120, 150, 52, 22, WHITE, 220)
    ellipse(158, 138, 40, 20, WHITE, 220)
    ellipse(110, 268, 46, 18, WHITE, 180)
    polygon([(60, 362), (150, 292), (230, 362)], (140, 190, 140))
    polygon([(170, 362), (250, 306), (288, 362)], (116, 172, 122))
    line(174, 64, 174, 362, 10, INK)
    line(60, 212, 288, 212, 10, INK)
    # gingham curtains
    for x0 in (48, 252):
        polygon([(x0, 44), (x0 + 52, 44), (x0 + 40, 250), (x0 + 8, 250)], RED)
        for i in range(5):
            line(x0 + 4, 70 + i * 42, x0 + 48, 70 + i * 42, 7, WHITE, 110)
    line(36, 44, 316, 44, 9, INK)
    # light shaft across the table
    polygon([(90, 380), (300, 380), (560, 940), (120, 940)], (255, 240, 200), 46)

    # crooked picture frame (something just happened here)
    cx, cy, ang = 512, 132, math.radians(7)
    def rot(x, y):
        dx, dy = x - cx, y - cy
        return (cx + dx * math.cos(ang) - dy * math.sin(ang),
                cy + dx * math.sin(ang) + dy * math.cos(ang))
    frame = [rot(428, 58), rot(596, 58), rot(596, 206), rot(428, 206)]
    outlined_polygon(frame, (120, 78, 44), 5)
    inner = [rot(446, 76), rot(578, 76), rot(578, 188), rot(446, 188)]
    polygon(inner, (250, 244, 224))
    # little fish in the frame
    fx, fy = rot(512, 132)
    ellipse(fx - 8, fy, 44, 24, TEAL)
    polygon([rot(548, 132), rot(582, 106), rot(582, 158)], TEAL)
    ellipse(fx - 34, fy - 6, 6, 6, WHITE)
    ellipse(fx - 34, fy - 6, 3, 3, INK)

    # shelf with jars, top-right
    rect(700, 238, 282, 16, WOOD_D)
    rect(700, 238, 282, 6, WOOD_L)
    for jx, jw, jh, jc in ((716, 54, 86, TEAL), (786, 44, 64, RED),
                           (846, 58, 96, (232, 168, 64)), (920, 42, 58, GREEN)):
        rounded_rect(jx, 238 - jh, jw, jh, 8, jc)
        rect(jx - 3, 238 - jh - 12, jw + 6, 14, INK)
        ellipse(jx + jw / 2, 238 - jh / 2, jw * 0.26, jh * 0.2, WHITE, 130)
    # hanging plant
    line(958, 0, 958, 66, 5, INK)
    polygon([(922, 66), (994, 66), (980, 122), (936, 122)], (196, 96, 60))
    for dx, dy in ((-34, 44), (-12, 62), (14, 58), (36, 40), (0, 78)):
        bezier((958, 70), (958 + dx, 96), (958 + dx, 110),
               (958 + dx * 1.2, 70 + dy + 40), 7, (74, 150, 84))
        ellipse(958 + dx * 1.2, 74 + dy + 40, 13, 8, (92, 172, 100))

    # wooden table
    polygon([(0, 636), (W, 612), (W, H), (0, H)], WOOD)
    for i, y in enumerate(range(690, 1024, 74)):
        line(0, y + (i % 2) * 4, W, y - 18, 5, WOOD_D, 150)
    for x in (140, 420, 700, 930):
        line(x, 632, x - 90, 1024, 4, WOOD_D, 80)
    for gx, gy in ((180, 760), (880, 680), (620, 900), (90, 900)):
        arc(gx, gy, 34, 10, 0, 360, 4, WOOD_D, 90)
    line(0, 636, W, 612, 8, WOOD_D)


def spill_and_mug():
    # glossy coffee puddle spreading from the mug toward the viewer
    ellipse(812, 858, 238, 74, COFFEE_D, 120)          # soft shadow edge
    for cx, cy, rx, ry in ((800, 846, 232, 70), (690, 876, 128, 44),
                           (918, 892, 118, 40), (770, 798, 150, 42),
                           (640, 832, 74, 26)):
        ellipse(cx, cy, rx, ry, COFFEE)
    for cx, cy, rx, ry in ((760, 836, 150, 40), (880, 868, 80, 24)):
        ellipse(cx, cy, rx, ry, COFFEE_L, 120)
    arc(800, 846, 200, 56, 30, 120, 6, (255, 226, 190), 110)   # gloss
    arc(690, 876, 96, 32, 35, 115, 5, (255, 226, 190), 90)
    # drips running off the front edge of the table
    for dx, ln in ((742, 74), (884, 52)):
        line(dx, 902, dx, 902 + ln, 15, COFFEE)
        ellipse(dx, 906 + ln, 11, 15, COFFEE)
    # splash droplets
    for dx, dy, r in ((596, 780, 9), (622, 812, 7), (566, 824, 6),
                      (968, 788, 8), (992, 830, 6), (700, 756, 6),
                      (540, 786, 5), (1010, 884, 7)):
        ellipse(dx, dy, r, r * 0.75, COFFEE)
    # brown paw-prints: a trail of evidence from spill to cat
    for px_, py_, s, flip in ((586, 902, 1.05, 1), (516, 922, 0.9, -1)):
        ellipse(px_, py_, 17 * s, 13 * s, COFFEE_D, 210)
        for ox in (-16, -6, 5, 15):
            ellipse(px_ + ox * s, py_ - 16 * s + abs(ox) * 0.28 * s,
                    5.5 * s, 7 * s, COFFEE_D, 210)

    # the knocked-over mug, lying on its side, mouth toward the spill
    ellipse(792, 806, 150, 30, (70, 40, 22), 110)      # shadow
    # handle, flipped up in the air
    arc(736, 632, 66, 60, 150, 395, 22, INK)
    arc(736, 632, 66, 60, 150, 395, 14, RED_D)
    # body: a tapered cylinder lying sideways
    body = [(676, 668), (848, 640), (876, 724), (852, 796), (690, 800),
            (656, 738)]
    outlined_polygon(body, RED, 5)
    polygon([(676, 668), (848, 640), (858, 682), (688, 706)], (232, 92, 84))
    polygon([(690, 800), (852, 796), (848, 764), (694, 768)], RED_D)
    # white paw-print logo on the mug (the culprit's signature)
    ellipse(762, 730, 24, 18, WHITE)
    for ox in (-24, -9, 8, 23):
        ellipse(762 + ox, 706 + abs(ox) * 0.3, 8, 10, WHITE)
    # base ring at the left end
    ellipse(674, 734, 26, 66, INK)
    ellipse(674, 734, 19, 58, RED_D)
    ellipse(674, 734, 11, 44, (140, 28, 28))
    # open mouth at the right end, coffee still sloshing out
    ellipse(862, 718, 42, 80, INK)
    ellipse(862, 718, 35, 72, WHITE)
    ellipse(866, 722, 27, 62, COFFEE_D)
    ellipse(858, 690, 13, 26, COFFEE_L, 160)
    bezier((884, 760), (916, 792), (920, 820), (906, 852), 17, COFFEE)
    ellipse(906, 856, 13, 10, COFFEE)
    # steam curls rising off the fresh spill (kept clear of the mug body)
    for sx, ph in ((930, 0), (978, 30)):
        pts = []
        for i in range(31):
            t = i / 30.0
            pts.append((sx + 16 * math.sin(t * 5.2 + ph), 806 - t * 132))
        polyline(pts, 6, (248, 240, 228))


def cat():
    # tail curled around the front, striped, tip dipped in coffee
    bezier((268, 806), (150, 856), (196, 946), (392, 946), 52, INK)
    bezier((268, 806), (150, 856), (196, 946), (392, 946), 40, CAT)
    for tx, ty in ((206, 886), (252, 922), (316, 938)):
        line(tx - 8, ty - 20, tx + 10, ty + 18, 13, CAT_D)
    ellipse(408, 944, 30, 21, COFFEE)                  # coffee-dipped tip
    ellipse(396, 936, 12, 7, COFFEE_L, 160)

    # sitting body
    outlined_ellipse(432, 742, 208, 212, CAT, 6)
    ellipse(300, 842, 104, 96, CAT)                    # haunches
    ellipse(566, 842, 100, 94, CAT)
    arc(300, 842, 104, 96, 90, 300, 9, INK)
    arc(566, 842, 100, 94, 240, 95, 9, INK)
    for sx, sy, ln in ((272, 760, 66), (262, 812, 58), (592, 758, 62),
                       (604, 810, 54)):
        line(sx - ln / 2, sy, sx + ln / 2, sy + 10, 15, CAT_D)
    # white chest with one incriminating brown paw-print on it
    ellipse(432, 786, 104, 142, WHITE)
    ellipse(432, 668, 78, 62, WHITE)
    ellipse(470, 762, 19, 15, COFFEE, 225)
    for ox in (-18, -7, 6, 17):
        ellipse(470 + ox, 740 + abs(ox) * 0.3, 6, 8, COFFEE, 225)
    # front leg planted innocently on the table
    outlined_ellipse(356, 878, 44, 74, CAT, 5)
    ellipse(356, 940, 52, 26, CAT_L)
    arc(356, 940, 52, 26, 0, 180, 7, INK)
    for tx in (330, 356, 382):
        line(tx, 928, tx, 948, 5, INK)
    # back feet peeking out
    for fx in (238, 626):
        ellipse(fx, 934, 58, 27, CAT_L)
        arc(fx, 934, 58, 27, 0, 180, 7, INK)
        for tx in (fx - 24, fx, fx + 24):
            line(tx, 922, tx, 944, 5, INK)

    # raised paw, still hovering over the scene of the crime
    bezier((566, 716), (648, 668), (688, 624), (706, 572), 74, INK)
    bezier((566, 716), (648, 668), (688, 624), (706, 572), 60, CAT)
    for tx, ty in ((628, 648), (664, 614)):
        line(tx - 22, ty + 14, tx + 18, ty - 20, 13, CAT_D)
    outlined_ellipse(714, 548, 52, 46, CAT_L, 5)       # the guilty paw
    for tx, ty in ((678, 520), (706, 506), (736, 512), (758, 532)):
        outlined_ellipse(tx, ty, 15, 17, CAT_L, 4)     # toes
        ellipse(tx, ty + 2, 7, 8, PINK)                # toe beans
    ellipse(714, 556, 21, 16, PINK)                    # main pad
    ellipse(692, 584, 16, 11, COFFEE)                  # coffee on the paw
    line(688, 590, 688, 632, 8, COFFEE)                # ...and dripping
    ellipse(688, 646, 8, 12, COFFEE)
    ellipse(688, 684, 6, 9, COFFEE, 210)

    # ---- head: airplane ears, huge side-eye, tiny wobbling mouth
    # flattened ears first (behind the head)
    left_ear = [(300, 300), (128, 352), (104, 420), (238, 472), (322, 420)]
    right_ear = [(564, 300), (730, 338), (762, 412), (626, 472), (542, 420)]
    outlined_polygon(left_ear, CAT, 5)
    outlined_polygon(right_ear, CAT, 5)
    polygon([(282, 340), (168, 378), (160, 416), (252, 442)], PINK)
    polygon([(582, 340), (694, 366), (704, 408), (612, 442)], PINK)
    # head
    outlined_ellipse(432, 452, 238, 206, CAT, 6)
    ellipse(432, 548, 150, 104, CAT_L, 150)            # muzzle glow
    ellipse(432, 586, 104, 66, WHITE)                  # chin / muzzle
    # forehead stripes
    for sx, ln in ((382, 62), (432, 76), (482, 62)):
        line(sx, 268, sx + (sx - 432) * 0.16, 268 + ln, 17, CAT_D)
    for sx, sy in ((238, 470), (246, 524), (626, 470), (618, 524)):
        line(sx - 34, sy, sx + 30, sy + 12, 14, CAT_D)
    # worried eyebrows: inner ends hauled up, outer ends drooping
    bezier((268, 368), (322, 344), (372, 324), (408, 318), 14, INK)
    bezier((596, 368), (542, 344), (492, 324), (456, 318), 14, INK)
    # enormous guilty eyes, pupils slid sideways toward the mug
    for ex in (338, 526):
        outlined_ellipse(ex, 448, 66, 82, WHITE, 5)
        ellipse(ex + 30, 472, 34, 44, GREEN)           # iris, looking right-down
        ellipse(ex + 34, 476, 18, 30, (24, 18, 16))    # pupil
        ellipse(ex + 24, 458, 10, 13, WHITE)           # highlights
        ellipse(ex + 44, 492, 5, 6, WHITE)
        arc(ex, 448, 66, 82, 195, 345, 10, INK)        # heavy upper lid line
    # sweat drop of pure panic
    ellipse(648, 372, 13, 19, (120, 200, 235))
    polygon([(648, 338), (636, 366), (660, 366)], (120, 200, 235))
    ellipse(643, 366, 4, 7, WHITE)
    # blush of shame
    ellipse(262, 556, 40, 22, PINK, 130)
    ellipse(602, 556, 40, 22, PINK, 130)
    # nose and the smallest possible mouth, wobbling
    polygon([(414, 548), (450, 548), (432, 570)], PINK_D)
    polyline([(414, 548), (450, 548), (432, 570), (414, 548)], 6, INK)
    line(432, 570, 432, 584, 6, INK)
    pts = [(404 + i * 4, 592 + (7 if (i // 2) % 2 else -3)) for i in range(15)]
    polyline(pts, 7, INK)
    # drooping whiskers
    for sgn in (-1, 1):
        for wy, droop in ((540, 26), (572, 44), (604, 62)):
            bezier((432 + sgn * 92, wy), (432 + sgn * 190, wy + droop * 0.3),
                   (432 + sgn * 268, wy + droop), (432 + sgn * 322, wy + droop + 26),
                   6, (255, 252, 246), 235)


def foreground():
    # visible tail curl wrapping the front-left of the cat, tip in coffee
    bezier((252, 830), (132, 862), (150, 934), (318, 938), 46, INK)
    bezier((252, 830), (132, 862), (150, 934), (318, 938), 35, CAT)
    for tx, ty in ((182, 892), (222, 922)):
        line(tx - 6, ty - 17, tx + 9, ty + 15, 12, CAT_D)
    ellipse(330, 937, 27, 17, COFFEE)
    ellipse(320, 931, 10, 6, COFFEE_L, 160)
    # a spoon that also did not survive, and scattered coffee beans
    bezier((108, 756), (142, 776), (168, 792), (192, 802), 9, (170, 176, 184))
    ellipse(94, 748, 27, 15, (196, 202, 210))
    ellipse(94, 748, 17, 9, (150, 158, 168))
    for bx, by, a in ((120, 820, 20), (168, 856, -30), (96, 884, 50)):
        ellipse(bx, by, 15, 10, COFFEE_D)
        line(bx - 9, by, bx + 9, by, 4, COFFEE_L)
    # one clear coffee paw-print on the wood, leading away from the spill
    ellipse(704, 930, 18, 13, COFFEE_D, 225)
    for ox in (-17, -6, 6, 16):
        ellipse(704 + ox, 913 + abs(ox) * 0.28, 6, 7.5, COFFEE_D, 225)
    # caption strip: the official statement
    rect(0, 952, W, 72, (46, 28, 20))
    rect(0, 952, W, 5, COFFEE_L)
    draw_text("IT WAS LIKE THAT WHEN I GOT HERE.", 512, 966, 4, 6, CREAM)


def render():
    background()
    ellipse(452, 936, 330, 46, (70, 40, 22), 90)       # cat shadow
    spill_and_mug()
    cat()
    foreground()
    # gentle vignette
    for i in range(90):
        a = int(70 * (1 - i / 90.0))
        rect(0, i, W, 1, (60, 34, 20), a // 3)
        rect(0, H - 1 - i, W, 1, (40, 22, 14), a // 2)
        rect(i, 0, 1, H, (60, 34, 20), a // 3)
        rect(W - 1 - i, 0, 1, H, (60, 34, 20), a // 3)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        src0 = (2 * y) * CW * 3
        src1 = (2 * y + 1) * CW * 3
        dst = y * W * 3
        for x in range(W):
            i0 = src0 + 6 * x
            i1 = src1 + 6 * x
            o = dst + 3 * x
            out[o] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            out[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    render()
    rgb = downsample()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        write_png(os.path.join(out_dir, "entry.png"), rgb)
    except OSError:
        os.makedirs("out", exist_ok=True)
        write_png(os.path.join("out", "entry.png"), rgb)


if __name__ == "__main__":
    main()
