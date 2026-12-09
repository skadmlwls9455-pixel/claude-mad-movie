"""Pixel 'achievement' backdrops on a 180x180 logical canvas (x6 -> 1080).

Colour rule: backdrops stay dark and luminance-matched so the orange Clawd is the only warm
accent and beat-cuts never read as luminance flashes.  palette(im, 'hue', name) grades every
scene onto its own isoluminant hue family (HUE) so that, with the sound off, each cut is still
a visible colour change (critique 20, H2) while window luminance stays <= 0.10.

Motion rule (critique 21, B3/B8): every scene animates on 10 fps steps (3 frames at 30 fps,
2 at 20 fps, 5 per beat at 120 BPM); moving elements travel about 1 art pixel per step
(<= 60 px/s at 1080); blinking elements are tiny and toggle at <= 3 Hz.
"""
from PIL import Image, ImageDraw, ImageFont
import math, random, os
from functools import lru_cache

N = 180
HERE = os.path.dirname(__file__)
FONT9 = ImageFont.truetype(os.path.join(HERE, 'fonts', 'Galmuri9.ttf'), 10)
FONT11 = ImageFont.truetype(os.path.join(HERE, 'fonts', 'Galmuri11.ttf'), 12)
FONT11B = ImageFont.truetype(os.path.join(HERE, 'fonts', 'Galmuri11-Bold.ttf'), 12)
IVORY = (240, 238, 230)
FPS = 10                     # animation step rate for every scene

# accent keys: scenes draw these exact colours; palette 'hue' swaps them for the scene's accent
# (everything else is graded onto the scene's hue ramp)
RED = (196, 84, 84)          # chalkboard X, typo '-' line
TIE = (180, 60, 60)          # vending: the red tie
METAL = (150, 154, 166)      # vending: tungsten cubes
METAL_HI = (200, 204, 214)
EARTH = (120, 160, 220)      # mars: the earth dot
FLAME = (250, 226, 150)      # space: rocket flame
SMOKE = (138, 140, 158)      # space: smoke column (ivory-grey in 'hue')
SMOKE_DK = (96, 100, 124)
BRIDGE = (150, 66, 62)       # golden gate
BRIDGE_DK = (110, 56, 60)
ADD_HI = (90, 170, 110)      # typo: the inserted character highlight
ADD = (190, 240, 200)        # typo: '+' line text and the result line (~Clawd's luminance in 'hue', not above)
ADD_BG = (22, 54, 36)
DEL_BG = (52, 26, 32)        # typo: '-' line background
WOOD = (70, 56, 46)          # chalkboard frame


def step(t, fps=FPS):
    return math.floor(t * fps + 1e-6) / fps


def tick(t, fps=FPS):
    """integer step counter (1 tick = 1/fps s); motion of 1 art px per tick = 10 px/s"""
    return int(math.floor(t * fps + 1e-6))


def new(col):
    im = Image.new('RGB', (N, N), col)
    return im, ImageDraw.Draw(im)


def bands(d, top, bot, n=6, y0=0, y1=N):
    """posterised vertical gradient (pixel-art style bands)"""
    h = (y1 - y0) / n
    for i in range(n):
        f = i / (n - 1)
        c = tuple(int(top[k] + (bot[k] - top[k]) * f) for k in range(3))
        d.rectangle([0, y0 + int(i * h), N, y0 + int((i + 1) * h)], fill=c)


def stars(d, t, seed, n=60, cols=((200, 210, 255), (120, 130, 180)), area=(0, 0, N, N)):
    """twinkle ~0.8 Hz per star, 1-px stars: far below the flash thresholds"""
    rnd = random.Random(seed)
    for i in range(n):
        x = rnd.randrange(area[0], area[2]); y = rnd.randrange(area[1], area[3])
        ph = rnd.random() * 6.28
        on = math.sin(step(t) * 5 + ph) > -0.3
        c = cols[i % len(cols)] if on else cols[-1]
        d.point((x, y), fill=c)
        if i % 9 == 0 and on:
            d.point((x - 1, y), fill=cols[-1]); d.point((x + 1, y), fill=cols[-1])
            d.point((x, y - 1), fill=cols[-1]); d.point((x, y + 1), fill=cols[-1])


def check(d, x, y, c, s=1):
    """pixel check mark, 7x5 cells of s px, top-left at (x, y)"""
    for i, j in ((0, 2), (1, 3), (2, 4), (3, 3), (4, 2), (5, 1), (6, 0)):
        d.rectangle([x + i * s, y + j * s, x + i * s + s - 1, y + j * s + 2 * s - 1], fill=c)


# ---------------------------------------------------------------- scenes
def space(t):
    """rocket launch: one tall smoke column on the right margin (reads as a silhouette at any crop)"""
    im, d = new((10, 14, 34))
    bands(d, (8, 10, 28), (24, 30, 66), 7)
    stars(d, t, 1, 80)
    # ringed planet, top left
    cx, cy, r = 34, 34, 16
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(78, 98, 150))
    d.ellipse([cx - r + 5, cy - r, cx + r, cy + r - 5], fill=(98, 122, 178))
    d.line([cx - 27, cy + 6, cx + 27, cy - 6], fill=(170, 180, 210), width=2)
    # moon surface + launch pad
    d.ellipse([-60, 150, 240, 260], fill=(52, 58, 84))
    for x, y, r in ((30, 166, 6), (90, 172, 4), (120, 164, 5)):
        d.ellipse([x - r, y - r // 2, x + r, y + r // 2], fill=(40, 44, 66))
    # rocket climbs 1 art px per step; its smoke column stays put in world space (it only grows)
    rx = 146
    ry = 92 - tick(t) % 140                       # loops every 14 s (off the top long before)
    smoke, smoke_dk = SMOKE, SMOKE_DK
    base = 152
    rnd = random.Random(31)
    jit = [rnd.randint(-2, 2) for _ in range(40)]
    ys = [y for y in range(ry + 12, base + 1) if (base - y) % 5 == 0]
    for y in ys:                                  # billows: wide at the pad, thin near the rocket
        r = max(3, 9 - (base - y) // 12)
        x = rx + jit[(base - y) // 5 % 40]
        d.ellipse([x - r + 2, y - r + 1, x + r + 2, y + r + 1], fill=smoke_dk)
        d.ellipse([x - r, y - r, x + r, y + r], fill=smoke)
    for dx in (-20, -10, 10, 20):                 # launch cloud on the pad
        r = 7 if abs(dx) > 10 else 8
        d.ellipse([rx + dx - r + 2, base - r + 3, rx + dx + r + 2, base + r + 3], fill=smoke_dk)
        d.ellipse([rx + dx - r, base - r + 2, rx + dx + r, base + r + 2], fill=smoke)
    d.rectangle([rx - 3, ry - 12, rx + 3, ry + 6], fill=IVORY)
    d.polygon([(rx - 3, ry - 12), (rx + 3, ry - 12), (rx, ry - 18)], fill=(180, 190, 220))
    d.rectangle([rx - 6, ry + 2, rx - 4, ry + 8], fill=(150, 160, 200)); d.rectangle([rx + 4, ry + 2, rx + 6, ry + 8], fill=(150, 160, 200))
    d.rectangle([rx - 1, ry - 7, rx + 1, ry - 5], fill=(60, 90, 160))
    fl = 5 + tick(t) % 2 * 2                      # tiny flame flicker (< 0.1% of the frame)
    d.polygon([(rx - 3, ry + 7), (rx + 3, ry + 7), (rx, ry + 7 + fl)], fill=FLAME)
    return im


def _code_lines(seed=7, n=40, cols=((120, 170, 150), (150, 140, 200), (200, 200, 190), (110, 150, 190), (90, 110, 110))):
    rnd = random.Random(seed)
    lines = []
    for i in range(n):
        ind = rnd.choice([0, 0, 6, 6, 12, 18])
        segs = []
        x = ind
        for _ in range(rnd.randint(1, 4)):
            w = rnd.randint(6, 26)
            segs.append((x, w, rnd.choice(cols)))
            x += w + 3
        lines.append(segs)
    return lines


def terminal(t):
    im, d = new((14, 20, 22))
    bands(d, (10, 16, 18), (22, 34, 36), 5)
    d.rectangle([14, 22, 166, 158], fill=(24, 28, 30), outline=(70, 80, 84))
    d.rectangle([14, 22, 166, 32], fill=(46, 52, 56))
    for i, c in enumerate(((150, 90, 90), (160, 150, 90), (90, 150, 110))):
        d.rectangle([19 + i * 7, 26, 22 + i * 7, 29], fill=c)
    lines = _code_lines()
    # smooth scroll: the code moves up 1 art px per step (no line-content swapping)
    off = tick(t)
    vp = Image.new('RGB', (151, 106), (24, 28, 30))        # viewport x 15..165, y 34..139
    vd = ImageDraw.Draw(vp)
    first, sub = off // 8, off % 8
    for row in range(15):
        y = 4 + row * 8 - sub
        for x, w, c in lines[(row + first) % len(lines)]:
            if x + w < 138:
                vd.rectangle([7 + x, y, 7 + x + w, y + 3], fill=c)
    im.paste(vp, (15, 34))
    d.rectangle([15, 140, 165, 157], fill=(20, 40, 32))
    ck = (150, 220, 170)
    check(d, 20, 145, ck)
    d.text((31, 143), "ALL TESTS PASSED", font=FONT9, fill=ck)
    if tick(t) // 3 % 2:                                     # cursor, ~1.7 Hz, 40 px
        d.rectangle([150, 145, 154, 152], fill=ck)
    return im


def typo(t):
    """the most trivial achievement: a one-character typo fix, celebrated like a moon landing.
    Key text sits in the top band (y < 27, above even Clawd's raised arms at the largest size)
    and the bottom band (y > 132): Clawd covers the middle."""
    im, d = new((14, 20, 22))
    bands(d, (10, 16, 18), (22, 34, 36), 5)
    d.rectangle([3, -1, 176, 177], fill=(24, 28, 30), outline=(70, 80, 84))
    # the diff
    d.rectangle([4, 1, 175, 13], fill=DEL_BG)
    d.text((8, 0), "- Helo, world!", font=FONT11, fill=RED)
    d.rectangle([4, 14, 175, 26], fill=ADD_BG)
    hx = 8 + int(FONT11.getlength("+ Hel"))
    hw = int(FONT11.getlength("l"))
    d.rectangle([hx - 2, 14, hx + hw + 1, 26], fill=ADD_HI)            # the one inserted character
    d.text((8, 13), "+ Hello, world!", font=FONT11, fill=ADD)
    d.text((hx, 13), "l", font=FONT11, fill=(14, 30, 20))
    # dim context lines (mostly behind Clawd; texture for the margins)
    for row, segs in enumerate(_code_lines(3, 12, ((62, 70, 74), (54, 62, 70), (70, 76, 80)))):
        y = 32 + row * 8
        for x, w, c in segs:
            if 8 + x + w < 170:
                d.rectangle([8 + x, y, 8 + x + w, y + 3], fill=c)
    # the result
    d.rectangle([4, 132, 175, 146], fill=(20, 44, 32))
    check(d, 8, 137, ADD)
    d.text((18, 135), "1 file changed, 1 insertion(+)", font=FONT9, fill=ADD)
    grey = (170, 176, 176)
    d.text((8, 149), "$ git push", font=FONT9, fill=grey)
    d.text((8, 162), "$", font=FONT9, fill=grey)
    if tick(t) // 3 % 2:                                     # cursor, ~1.7 Hz, 45 px
        d.rectangle([16, 163, 20, 171], fill=grey)
    return im


def dna(t):
    im, d = new((10, 26, 32))
    bands(d, (8, 20, 28), (16, 44, 52), 6)
    off = tick(t)                         # the helix translates up 1 art px per step (reads as a turn)
    for yw in range(off - 6, off + N + 6):
        if yw % 3:
            continue
        y = yw - off
        a = yw * 0.07
        x1 = 90 + math.sin(a) * 34; x2 = 90 + math.sin(a + math.pi) * 34
        z1 = math.cos(a)
        if yw % 9 == 0:
            d.line([x1, y, x2, y], fill=(60, 110, 118), width=1)
        c1 = (130, 210, 210) if z1 > 0 else (70, 130, 140)
        c2 = (160, 170, 230) if z1 <= 0 else (90, 100, 160)
        d.rectangle([x1 - 2, y - 1, x1 + 2, y + 1], fill=c1)
        d.rectangle([x2 - 2, y - 1, x2 + 2, y + 1], fill=c2)
    stars(d, t, 3, 30, cols=((120, 200, 200), (40, 80, 90)))
    return im


def mars(t):
    im, d = new((40, 26, 40))
    bands(d, (24, 16, 34), (70, 46, 58), 6, 0, 110)
    stars(d, t, 4, 25, cols=((220, 200, 220), (90, 70, 90)), area=(0, 0, N, 60))
    d.ellipse([20, 18, 26, 24], fill=EARTH)                    # earth dot
    d.polygon([(0, 110), (40, 84), (70, 100), (110, 78), (150, 98), (180, 88), (180, 120), (0, 120)], fill=(66, 42, 46))
    d.rectangle([0, 110, N, N], fill=(80, 50, 46))
    bands(d, (80, 50, 46), (52, 34, 36), 4, 110, N)
    for x, y in ((20, 150), (60, 170), (140, 160), (170, 140)):
        d.rectangle([x, y, x + 5, y + 2], fill=(130, 84, 74))
    # rover drives right, 1 art px per step
    rx = 40 + tick(t) % 60; ry = 128
    d.rectangle([rx, ry, rx + 34, ry + 10], fill=(190, 190, 200))
    d.rectangle([rx + 2, ry - 4, rx + 32, ry], fill=(80, 90, 130))  # solar panel
    d.rectangle([rx + 24, ry - 20, rx + 26, ry], fill=(170, 170, 180))
    d.rectangle([rx + 20, ry - 26, rx + 31, ry - 20], fill=(200, 200, 210))
    d.rectangle([rx + 27, ry - 24, rx + 29, ry - 22], fill=(40, 40, 60))
    for wx in (rx + 2, rx + 14, rx + 26):
        d.rectangle([wx, ry + 10, wx + 7, ry + 17], fill=(40, 40, 46))
        d.rectangle([wx + 2, ry + 12, wx + 5, ry + 15], fill=(100, 100, 110))
    # the AI-planned route: dotted waypoints weaving between rocks ahead of the rover
    for i, (wx, wy) in enumerate(((rx + 44, 150), (rx + 58, 142), (rx + 72, 152), (rx + 88, 144), (rx + 104, 150), (rx + 120, 141))):
        if wx < N - 2 and (i <= tick(t) // 2 % 7):
            d.rectangle([wx, wy, wx + 2, wy + 2], fill=(236, 226, 200))
    # tracks
    for x in range(10, rx, 6):
        d.rectangle([x, ry + 19, x + 3, ry + 20], fill=(80, 50, 46))
    return im


def chalkboard(t):
    """lore: 2026-07 Jacobian conjecture counterexample ('hello there the jacobian conjecture is false thanx')"""
    im, d = new((26, 30, 26))
    d.rectangle([8, 14, 172, 150], fill=WOOD)
    d.rectangle([12, 18, 168, 146], fill=(24, 48, 40))
    chalk = (215, 222, 210)
    # key content kept in the top third and bottom band: Clawd covers the middle
    d.text((20, 24), "JACOBIAN", font=FONT11B, fill=chalk)
    d.text((20, 40), "CONJECTURE", font=FONT11B, fill=chalk)
    d.text((20, 116), "det J(F) = 1", font=FONT11, fill=(170, 186, 170))
    d.text((20, 130), "⇒ F invertible ?", font=FONT11, fill=(170, 186, 170))
    n = min(26, 8 + 2 * tick(t))                # the big red X draws itself, 2 px per step (done by 0.9 s)
    k = n / 26.0
    for i in range(n):
        for w in range(3):
            d.point((122 + i + w, 26 + i), fill=RED); d.point((148 - i + w, 26 + i), fill=RED)
    if k >= 1.0:
        d.text((134, 118), "thanx", font=FONT9, fill=(190, 200, 190))
    d.rectangle([20, 152, 60, 156], fill=(200, 200, 200)); d.rectangle([140, 152, 150, 156], fill=(240, 240, 240))
    d.rectangle([0, 156, N, N], fill=(40, 34, 30))
    return im


def golden_gate(t):
    im, d = new((30, 30, 52))
    bands(d, (20, 22, 44), (64, 56, 86), 7, 0, 120)
    d.rectangle([0, 120, N, N], fill=(30, 40, 66))
    bands(d, (38, 50, 80), (20, 26, 46), 5, 120, N)
    red = BRIDGE
    for tx in (40, 130):
        d.rectangle([tx, 30, tx + 7, 128], fill=red)
        for yy in (40, 62, 84): d.rectangle([tx - 1, yy, tx + 8, yy + 3], fill=red)
    d.rectangle([0, 104, N, 109], fill=red)
    for x in range(0, N):
        def cab(xx):
            if xx < 43: return 32 + (43 - xx) * 1.7
            if xx < 133: return 32 + 46 * (1 - ((xx - 88) / 45) ** 2)
            return 32 + (xx - 133) * 1.7
        y = min(104, cab(x))
        y = max(30, y)
        d.point((x, int(y)), fill=red)
        if x % 6 == 0:
            d.line([x, int(y), x, 104], fill=BRIDGE_DK)
    # drifting fog bands: the fastest band moves 1 art px per step
    k = tick(t)
    for i, yy in enumerate((86, 112, 126)):
        off = k * (i + 1) // 3
        for x in range(-40, N, 50):
            xx = (x + off) % (N + 60) - 40
            d.rectangle([xx, yy, xx + 36, yy + 4], fill=(96, 96, 124))
    for i in range(10):
        gx = (i * 23 + k // 2) % N
        d.rectangle([gx, 140 + (i % 4) * 8, gx + 8, 141 + (i % 4) * 8], fill=(70, 86, 120))
    return im


def vending(t):
    im, d = new((26, 22, 40))
    bands(d, (22, 18, 36), (44, 36, 66), 6)
    d.rectangle([0, 160, N, N], fill=(34, 30, 48))
    x0, y0 = 50, 20
    d.rectangle([x0, y0, x0 + 80, y0 + 142], fill=(70, 86, 120), outline=(110, 126, 160))
    d.rectangle([x0 + 6, y0 + 8, x0 + 56, y0 + 112], fill=(24, 30, 44))
    cols = [(120, 170, 200), (160, 140, 200), (130, 190, 160)]
    for r in range(4):
        for c in range(3):
            cx = x0 + 10 + c * 16; cy = y0 + 14 + r * 25
            if r == 2:   # the tungsten cubes
                d.rectangle([cx, cy + 6, cx + 10, cy + 16], fill=METAL)
                d.rectangle([cx, cy + 6, cx + 10, cy + 8], fill=METAL_HI)
            else:
                d.rectangle([cx + 2, cy + 2, cx + 8, cy + 16], fill=cols[(r + c) % 3])
            d.rectangle([x0 + 6, cy + 18, x0 + 56, cy + 19], fill=(90, 100, 120))
    d.rectangle([x0 + 62, y0 + 10, x0 + 74, y0 + 24], fill=(30, 40, 50))
    d.text((x0 + 63, y0 + 12), "$", font=FONT9, fill=(150, 220, 170))
    for i in range(6):
        d.rectangle([x0 + 63 + (i % 2) * 6, y0 + 30 + (i // 2) * 6, x0 + 66 + (i % 2) * 6, y0 + 33 + (i // 2) * 6], fill=(150, 160, 190))
    d.rectangle([x0 + 10, y0 + 118, x0 + 52, y0 + 130], fill=(16, 18, 26))
    # 'blue blazer & red tie' on a coat hanger next to the machine
    hx, hy = 146, 52
    d.line([hx - 10, hy, hx, hy - 6, hx + 10, hy], fill=(170, 170, 180))
    d.rectangle([hx - 1, hy - 10, hx + 1, hy - 6], fill=(170, 170, 180))
    d.polygon([(hx - 12, hy), (hx + 12, hy), (hx + 14, hy + 40), (hx - 14, hy + 40)], fill=(58, 82, 140))
    d.polygon([(hx - 4, hy), (hx + 4, hy), (hx, hy + 12)], fill=(220, 220, 225))
    d.polygon([(hx - 2, hy + 2), (hx + 2, hy + 2), (hx + 3, hy + 22), (hx, hy + 26), (hx - 3, hy + 22)], fill=TIE)
    blink = tick(t) // 3 % 2                    # ~1.7 Hz, ~1.5% of the frame
    d.text((x0 + 4, y0 - 14), "TUNGSTEN", font=FONT9, fill=(200, 200, 220) if blink else (120, 120, 150))
    return im


def handheld(t):
    p = [(10, 30, 20), (24, 52, 34), (52, 84, 50), (104, 128, 76)]   # dim 4-shade green
    im, d = new(p[0])
    for y in range(0, N, 12):
        for x in range(0, N, 12):
            d.rectangle([x, y, x + 11, y + 11], fill=p[1])
            if (x // 12 + y // 12) % 3 == 0:
                d.point((x + 3, y + 4), fill=p[2]); d.point((x + 7, y + 8), fill=p[2])
    d.rectangle([72, 0, 96, 130], fill=p[2])
    for tx, ty in ((20, 20), (130, 30), (24, 80), (140, 90), (40, 40)):
        d.ellipse([tx, ty, tx + 18, ty + 18], fill=p[0]); d.ellipse([tx + 3, ty + 2, tx + 14, ty + 12], fill=p[2])
    d.rectangle([110, 50, 150, 76], fill=p[3]); d.polygon([(106, 50), (130, 34), (154, 50)], fill=p[0])
    d.rectangle([126, 64, 134, 76], fill=p[0])
    hy = 100 - tick(t) % 36                     # the player walks up the path, 1 art px per step
    d.rectangle([80, hy, 88, hy + 10], fill=p[0]); d.rectangle([81, hy + 2, 87, hy + 5], fill=p[3])
    d.rectangle([6, 134, 174, 174], fill=p[3], outline=p[0], width=2)
    s = "CLAUDE is thinking..."
    n = min(len(s), tick(t) * 3)
    d.text((12, 142), s[:n], font=FONT9, fill=p[0])
    if tick(t) // 4 % 2: d.polygon([(162, 162), (168, 162), (165, 166)], fill=p[0])
    return im


def galaxy(t):
    im, d = new((14, 10, 30))
    bands(d, (12, 8, 26), (36, 22, 62), 6)
    stars(d, t, 9, 50, cols=((200, 190, 240), (80, 70, 120)))
    rot = step(t) * 0.1                         # 0.1 rad/s (~6 deg/s): no vortex
    rnd = random.Random(11)
    for i in range(420):
        arm = i % 3
        r = 4 + (i / 420) * 80
        a = arm * 2.094 + r * 0.06 + rot + rnd.uniform(-0.25, 0.25)
        x = 90 + math.cos(a) * r; y = 90 + math.sin(a) * r * 0.62
        c = (210, 200, 250) if r < 20 else ((150, 140, 220) if r < 50 else (100, 90, 170))
        d.point((x, y), fill=c)
    d.ellipse([82, 85, 98, 95], fill=(230, 224, 250))
    return im


def chart(t):
    im, d = new((18, 22, 34))
    bands(d, (16, 20, 32), (34, 40, 62), 6)
    for y in range(30, 150, 20):
        d.line([20, y, 166, y], fill=(40, 48, 70))
    vals = [22, 30, 36, 48, 58, 80, 118]
    for i, v in enumerate(vals[:-1]):
        x = 26 + i * 20
        d.rectangle([x, 150 - v, x + 12, 150], fill=(100, 110, 150))
    # the SOTA bar is nearly there and ticks up 1 art px per step, label riding on top
    x = 26 + 6 * 20
    h = min(vals[-1], vals[-1] - 8 + tick(t))     # full height at 0.8 s
    d.rectangle([x, 150 - h, x + 12, 150], fill=IVORY)
    d.line([20, 150, 166, 150], fill=(140, 150, 180))
    d.text((x - 14, 150 - h - 16), "SOTA", font=FONT9, fill=IVORY)
    if h >= vals[-1] and tick(t) // 3 % 2:     # sparkles, ~1.7 Hz, 12 px
        for sx, sy in ((x - 6, 20), (x + 18, 26), (x + 20, 10)):
            d.rectangle([sx, sy, sx + 1, sy + 1], fill=IVORY)
    return im


def atom(t):
    im, d = new((14, 18, 36))
    bands(d, (12, 14, 30), (30, 34, 66), 6)
    stars(d, t, 21, 30, cols=((170, 180, 230), (60, 66, 110)))
    ph = step(t)
    for k, (rx, ry, rot) in enumerate(((70, 22, 0.0), (70, 22, 1.05), (70, 22, 2.1))):
        pts = []
        for i in range(90):
            a = i / 90 * 6.283
            x, y = math.cos(a) * rx, math.sin(a) * ry
            pts.append((90 + x * math.cos(rot) - y * math.sin(rot), 90 + x * math.sin(rot) + y * math.cos(rot)))
        for i, p in enumerate(pts):
            if i % 2 == 0:
                d.point(p, fill=(100, 120, 190))
        a = ph * (0.10 + k * 0.02) + k * 2.1     # electrons: <= 70 * 0.14 = 10 px/s = 1 art px per step
        x, y = math.cos(a) * rx, math.sin(a) * ry
        ex, ey = 90 + x * math.cos(rot) - y * math.sin(rot), 90 + x * math.sin(rot) + y * math.cos(rot)
        d.rectangle([ex - 2, ey - 2, ex + 2, ey + 2], fill=(190, 220, 255))
    d.ellipse([82, 82, 98, 98], fill=(150, 160, 220)); d.ellipse([86, 84, 96, 92], fill=(200, 210, 250))
    return im


def datacenter(t):
    im, d = new((14, 18, 24))
    bands(d, (12, 14, 20), (30, 36, 48), 6)
    d.polygon([(0, 150), (180, 150), (180, 180), (0, 180)], fill=(24, 28, 38))
    rnd = random.Random(5)
    for r in range(5):
        x = 8 + r * 35
        d.rectangle([x, 26, x + 28, 150], fill=(36, 42, 56), outline=(60, 70, 90))
        for u in range(14):
            y = 32 + u * 8
            d.rectangle([x + 3, y, x + 25, y + 5], fill=(26, 30, 40))
            for l in range(3):
                on = (math.sin(step(t) * (6 + rnd.random() * 8) + rnd.random() * 9) > 0)   # 1-2.2 Hz, 2x2 px LEDs
                c = [(100, 200, 170), (120, 160, 230), (200, 200, 120)][l] if on else (40, 50, 60)
                d.rectangle([x + 17 + l * 3, y + 2, x + 18 + l * 3, y + 3], fill=c)
    return im


def _tagged(name, fn):
    """scene images carry their name in im.info['scene'], so palette(im, 'hue') works without a name"""
    def scene(t):
        im = fn(t)
        im.info['scene'] = name
        return im
    scene.__name__ = name
    scene.__doc__ = fn.__doc__
    return scene


SCENES = {n: _tagged(n, f) for n, f in (
    ('space', space), ('terminal', terminal), ('dna', dna), ('mars', mars), ('chalkboard', chalkboard),
    ('golden_gate', golden_gate), ('vending', vending), ('handheld', handheld), ('galaxy', galaxy),
    ('chart', chart), ('atom', atom), ('datacenter', datacenter), ('typo', typo),
)}

# the B-prime beat-cut order (galaxy loops back to typo)
ORDER_BPRIME = ['typo', 'handheld', 'vending', 'chalkboard', 'dna', 'atom', 'chart', 'space', 'mars', 'galaxy']


# ---------------------------------------------------------------- palettes
MONO_RAMP = [(20, 20, 19), (38, 40, 48), (62, 66, 80), (104, 110, 128), (176, 180, 194)]
MONO_TH = [30, 52, 80, 125]


def unify(im, ramp=MONO_RAMP, th=MONO_TH):
    """Magnus-style palette unification: posterise luminance onto one cool-grey ramp,
    so every backdrop shares a palette and orange stays Clawd-only."""
    import numpy as np
    L = np.asarray(im.convert('L'))
    idx = np.digitize(L, th)
    pal = np.array(ramp, dtype=np.uint8)
    return Image.fromarray(pal[idx])


def mute(im, sat=0.45, dark=0.92):
    """middle ground: keep each scene's hue identity but pull saturation down so orange stays the loudest colour"""
    import numpy as np
    a = np.asarray(im.convert('RGB')).astype(np.float32)
    L = (a * [0.3, 0.59, 0.11]).sum(2, keepdims=True)
    return Image.fromarray(np.clip((L + (a - L) * sat) * dark, 0, 255).astype(np.uint8))


# 'hue' mode: each scene's luminance (PIL 'L') is mapped through a 7-step ramp of its own hue family.
# All ramps share the same luminance at each step (HUE_Y, WCAG relative luminance), so a cut changes
# hue but not light: the input anchors are HUE_AT.  Ramps were built in OKLCH at those luminances
# with a small pixel-art hue shift along the ramp, then frozen here as plain sRGB.  Mars' light end
# desaturates toward sand so no level lands near Clawd orange (CIE76 dE >= 25 everywhere).
# Accent keys (RED, TIE, METAL, ...) are exact colours drawn by the scenes; they map to the
# scene's accent colours instead of the ramp (small areas only).
HUE_AT = (0, 24, 48, 80, 128, 190, 255)
HUE_Y = (0.002, 0.008, 0.019, 0.040, 0.085, 0.17, 0.30)


def _hue(family, ramp, accents=None):
    """ramp: 7 sRGB colours at HUE_Y (dark -> light); accents: {key colour drawn by the scene: output colour}.
    swatch = the scene's typical backdrop colour (ramp[2]) for mosaic tiles / grout."""
    return {'family': family, 'ramp': ramp, 'at': HUE_AT, 'accents': dict(accents or {}), 'swatch': ramp[2]}


# neighbours in ORDER_BPRIME never share a family (galaxy -> typo closes the loop)
HUE = {
    'typo': _hue('green', [(0, 9, 2), (1, 27, 7), (1, 45, 12), (0, 67, 12), (42, 93, 40), (89, 124, 82), (135, 155, 128)],
                 {RED: (173, 60, 95), DEL_BG: (57, 13, 23)}),
    'handheld': _hue('olive', [(7, 7, 0), (23, 23, 0), (38, 39, 0), (56, 59, 0), (80, 87, 0), (111, 119, 67), (145, 152, 121)]),
    'vending': _hue('indigo', [(6, 3, 28), (22, 12, 64), (39, 26, 90), (58, 45, 115), (85, 72, 141), (117, 107, 161), (151, 145, 178)],
                    {TIE: (163, 27, 65), METAL: (120, 122, 130), METAL_HI: (176, 178, 186)}),
    'chalkboard': _hue('bottle green', [(0, 9, 1), (1, 27, 1), (6, 45, 0), (22, 65, 0), (52, 92, 26), (95, 123, 74), (138, 154, 124)],
                       {RED: (163, 27, 65), WOOD: (58, 40, 30)}),
    'dna': _hue('teal', [(0, 8, 12), (2, 25, 30), (4, 42, 49), (7, 63, 71), (8, 91, 101), (43, 125, 135), (113, 156, 161)]),
    'atom': _hue('blue-violet', [(6, 2, 34), (19, 7, 75), (29, 23, 105), (42, 45, 131), (62, 75, 158), (95, 111, 175), (135, 148, 188)]),
    'chart': _hue('magenta', [(20, 1, 16), (49, 0, 40), (72, 9, 59), (97, 29, 79), (126, 58, 104), (152, 98, 130), (174, 139, 158)]),
    'space': _hue('navy', [(0, 6, 25), (0, 21, 54), (0, 37, 81), (9, 57, 107), (40, 84, 133), (83, 117, 155), (129, 151, 175)],
                  {FLAME: (236, 216, 150), SMOKE: (120, 121, 128), SMOKE_DK: (72, 80, 104)}),
    'mars': _hue('rust', [(19, 3, 3), (46, 10, 7), (67, 24, 14), (84, 47, 33), (102, 77, 64), (127, 112, 102), (159, 147, 137)],
                 {EARTH: (31, 100, 162)}),
    'galaxy': _hue('violet', [(12, 2, 27), (35, 5, 60), (55, 18, 85), (76, 38, 109), (103, 66, 135), (132, 103, 156), (160, 142, 175)]),
    # mosaic-thumbnail-only scenes
    'terminal': _hue('green', [(0, 9, 2), (1, 27, 7), (1, 45, 12), (0, 67, 12), (42, 93, 40), (89, 124, 82), (135, 155, 128)]),
    'datacenter': _hue('steel blue', [(0, 8, 14), (1, 25, 34), (2, 42, 54), (3, 62, 77), (0, 90, 110), (70, 122, 136), (123, 154, 162)]),
    'golden_gate': _hue('plum dusk', [(19, 2, 12), (47, 5, 31), (70, 16, 48), (94, 35, 67), (123, 63, 91), (149, 101, 120), (172, 141, 152)],
                        {BRIDGE: (117, 31, 52), BRIDGE_DK: (82, 22, 36)}),
    '_default': _hue('slate', [(3, 7, 14), (10, 23, 37), (23, 39, 57), (39, 58, 77), (65, 84, 104), (101, 116, 131), (140, 150, 159)]),
}


def _hue_lut(ramp, at=HUE_AT):
    key = (tuple(map(tuple, ramp)), tuple(at))
    return _hue_lut_cached(key)


@lru_cache(maxsize=64)
def _hue_lut_cached(key):
    import numpy as np
    ramp, at = key
    x = np.arange(256)
    r = np.array(ramp, dtype=np.float64)
    lut = np.stack([np.interp(x, at, r[:, k]) for k in range(3)], 1)
    return np.round(lut).astype(np.uint8)


def hue_grade(im, name=None):
    """isoluminant hue-family grade: luminance -> the scene's tinted ramp; accent keys -> scene accents"""
    import numpy as np
    name = name or im.info.get('scene')
    spec = HUE.get(name, HUE['_default'])
    rgb = im.convert('RGB')
    L = np.asarray(rgb.convert('L'))
    out = _hue_lut(spec['ramp'], spec.get('at', HUE_AT))[L]
    acc = spec.get('accents', {})
    if acc:
        a = np.asarray(rgb)
        for key, col in acc.items():
            m = (a[..., 0] == key[0]) & (a[..., 1] == key[1]) & (a[..., 2] == key[2])
            out[m] = col
    res = Image.fromarray(out)
    if name:
        res.info['scene'] = name
    return res


def palette(im, mode=False, name=None):
    """mode: False = full colour, 'muted' = desaturated, True/'mono' = unified mono ramp,
    'hue' = per-scene isoluminant hue family (name = scene name; defaults to im.info['scene'])."""
    if mode == 'hue':
        return hue_grade(im, name)
    if mode == 'muted':
        return mute(im)
    return unify(im) if mode else im


def render(name, t, size=1080, mono=False):
    return palette(SCENES[name](t), mono, name).resize((size, size), Image.NEAREST)
