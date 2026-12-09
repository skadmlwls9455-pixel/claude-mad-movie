"""Pixel 'achievement' backdrops on a 180x180 logical canvas (x6 -> 1080).

Colour rule: backdrops stay cool / desaturated and luminance-matched (mean L ~ 18-30%)
so the orange Clawd is the only warm accent and beat-cuts don't read as flashes.
Every scene takes t (seconds) and animates on 12 fps steps for a pixel feel.
"""
from PIL import Image, ImageDraw, ImageFont
import math, random, os

N = 180
HERE = os.path.dirname(__file__)
FONT9 = ImageFont.truetype(os.path.join(HERE, 'fonts', 'Galmuri9.ttf'), 10)
FONT11 = ImageFont.truetype(os.path.join(HERE, 'fonts', 'Galmuri11.ttf'), 12)
FONT11B = ImageFont.truetype(os.path.join(HERE, 'fonts', 'Galmuri11-Bold.ttf'), 12)
IVORY = (240, 238, 230)


def step(t, fps=12):
    return math.floor(t * fps) / fps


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


# ---------------------------------------------------------------- scenes
def space(t):
    im, d = new((10, 14, 34))
    bands(d, (8, 10, 28), (24, 30, 66), 7)
    stars(d, t, 1, 80)
    # ringed planet
    cx, cy, r = 138, 40, 18
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(78, 98, 150))
    d.ellipse([cx - r + 6, cy - r, cx + r, cy + r - 6], fill=(98, 122, 178))
    d.line([cx - 30, cy + 6, cx + 30, cy - 6], fill=(170, 180, 210), width=2)
    # rocket climbing diagonally (loops every 2 s)
    p = (step(t) % 2.0) / 2.0
    rx, ry = int(30 + p * 40), int(150 - p * 70)
    d.rectangle([rx - 3, ry - 12, rx + 3, ry + 6], fill=IVORY)
    d.polygon([(rx - 3, ry - 12), (rx + 3, ry - 12), (rx, ry - 18)], fill=(180, 190, 220))
    d.rectangle([rx - 6, ry + 2, rx - 4, ry + 8], fill=(150, 160, 200)); d.rectangle([rx + 4, ry + 2, rx + 6, ry + 8], fill=(150, 160, 200))
    d.rectangle([rx - 1, ry - 7, rx + 1, ry - 5], fill=(60, 90, 160))
    fl = 6 + int(step(t) * 12) % 3 * 2
    d.polygon([(rx - 3, ry + 7), (rx + 3, ry + 7), (rx, ry + 7 + fl)], fill=(250, 226, 150))
    # moon surface bottom
    d.ellipse([-60, 150, 240, 260], fill=(52, 58, 84))
    for x, y, r in ((40, 165, 6), (120, 160, 4), (150, 172, 7)):
        d.ellipse([x - r, y - r // 2, x + r, y + r // 2], fill=(40, 44, 66))
    return im


def terminal(t):
    im, d = new((14, 20, 22))
    bands(d, (10, 16, 18), (22, 34, 36), 5)
    d.rectangle([14, 22, 166, 158], fill=(24, 28, 30), outline=(70, 80, 84))
    d.rectangle([14, 22, 166, 32], fill=(46, 52, 56))
    for i, c in enumerate(((150, 90, 90), (160, 150, 90), (90, 150, 110))):
        d.rectangle([19 + i * 7, 26, 22 + i * 7, 29], fill=c)
    rnd = random.Random(7)
    lines = []
    for i in range(40):
        ind = rnd.choice([0, 0, 6, 6, 12, 18])
        segs = []
        x = 22 + ind
        for _ in range(rnd.randint(1, 4)):
            w = rnd.randint(6, 26)
            segs.append((x, w, rnd.choice([(120, 170, 150), (150, 140, 200), (200, 200, 190), (110, 150, 190), (90, 110, 110)])))
            x += w + 3
        lines.append(segs)
    off = int(step(t) * 24) % 40
    for row in range(14):
        segs = lines[(row + off) % 40]
        y = 38 + row * 8
        for x, w, c in segs:
            if x + w < 160:
                d.rectangle([x, y, x + w, y + 3], fill=c)
    d.rectangle([14, 140, 166, 158], fill=(20, 40, 32))
    ck = (150, 220, 170)
    for (px, py) in ((20, 148), (21, 149), (22, 150), (23, 149), (24, 148), (25, 147), (26, 146)):
        d.rectangle([px, py, px, py + 1], fill=ck)
    d.text((31, 143), "ALL TESTS PASSED", font=FONT9, fill=ck)
    if int(step(t) * 4) % 2:
        d.rectangle([150, 145, 154, 152], fill=(150, 220, 170))
    return im


def dna(t):
    im, d = new((10, 26, 32))
    bands(d, (8, 20, 28), (16, 44, 52), 6)
    ph = step(t) * 3.0
    for y in range(-4, N + 4, 3):
        a = y * 0.07 + ph
        x1 = 90 + math.sin(a) * 34; x2 = 90 + math.sin(a + math.pi) * 34
        z1 = math.cos(a)
        if y % 9 == 0:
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
    d.ellipse([20, 18, 26, 24], fill=(120, 160, 220))          # earth dot
    d.polygon([(0, 110), (40, 84), (70, 100), (110, 78), (150, 98), (180, 88), (180, 120), (0, 120)], fill=(66, 42, 46))
    d.rectangle([0, 110, N, N], fill=(80, 50, 46))
    bands(d, (80, 50, 46), (52, 34, 36), 4, 110, N)
    for x, y in ((20, 150), (60, 170), (140, 160), (170, 140)):
        d.rectangle([x, y, x + 5, y + 2], fill=(130, 84, 74))
    # rover drives right
    rx = int(40 + (step(t) * 10) % 60); ry = 128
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
        if wx < N - 2 and (i <= int(step(t) * 8) % 7):
            d.rectangle([wx, wy, wx + 2, wy + 2], fill=(236, 226, 200))
    # tracks
    for x in range(10, rx, 6):
        d.rectangle([x, ry + 19, x + 3, ry + 20], fill=(80, 50, 46))
    return im


def chalkboard(t):
    """lore: 2026-07 Jacobian conjecture counterexample ('hello there the jacobian conjecture is false thanx')"""
    im, d = new((26, 30, 26))
    d.rectangle([8, 14, 172, 150], fill=(70, 56, 46))
    d.rectangle([12, 18, 168, 146], fill=(24, 48, 40))
    chalk = (215, 222, 210)
    # key content kept in the top third and bottom band: Clawd covers the middle
    d.text((20, 24), "JACOBIAN", font=FONT11B, fill=chalk)
    d.text((20, 40), "CONJECTURE", font=FONT11B, fill=chalk)
    d.text((20, 116), "det J(F) = 1", font=FONT11, fill=(170, 186, 170))
    d.text((20, 130), "⇒ F invertible ?", font=FONT11, fill=(170, 186, 170))
    k = min(1.0, step(t) * 2.5)                 # the big red X draws itself
    red = (196, 84, 84)
    n = int(26 * k)
    for i in range(n):
        for w in range(3):
            d.point((122 + i + w, 26 + i), fill=red); d.point((148 - i + w, 26 + i), fill=red)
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
    red = (150, 66, 62)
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
            d.line([x, int(y), x, 104], fill=(110, 56, 60))
    # drifting fog bands
    off = int(step(t) * 8)
    for i, yy in enumerate((86, 112, 126)):
        for x in range(-40, N, 50):
            xx = (x + off * (i + 1)) % (N + 60) - 40
            d.rectangle([xx, yy, xx + 36, yy + 4], fill=(96, 96, 124))
    for i in range(10):
        d.rectangle([(i * 23 + off) % N, 140 + (i % 4) * 8, (i * 23 + off) % N + 8, 141 + (i % 4) * 8], fill=(70, 86, 120))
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
                d.rectangle([cx, cy + 6, cx + 10, cy + 16], fill=(150, 154, 166))
                d.rectangle([cx, cy + 6, cx + 10, cy + 8], fill=(200, 204, 214))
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
    d.polygon([(hx - 2, hy + 2), (hx + 2, hy + 2), (hx + 3, hy + 22), (hx, hy + 26), (hx - 3, hy + 22)], fill=(180, 60, 60))
    blink = int(step(t) * 4) % 2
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
    hy = 100 - int(step(t) * 6) % 3 * 12
    d.rectangle([80, hy, 88, hy + 10], fill=p[0]); d.rectangle([81, hy + 2, 87, hy + 5], fill=p[3])
    d.rectangle([6, 134, 174, 174], fill=p[3], outline=p[0], width=2)
    s = "CLAUDE is thinking..."
    n = min(len(s), int(step(t) * 30))
    d.text((12, 142), s[:n], font=FONT9, fill=p[0])
    if int(step(t) * 3) % 2: d.polygon([(162, 162), (168, 162), (165, 166)], fill=p[0])
    return im


def galaxy(t):
    im, d = new((14, 10, 30))
    bands(d, (12, 8, 26), (36, 22, 62), 6)
    stars(d, t, 9, 50, cols=((200, 190, 240), (80, 70, 120)))
    rot = step(t) * 0.8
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
    g = min(1.0, step(t) * 1.6)
    for i, v in enumerate(vals):
        x = 26 + i * 20
        h = int(v * (g if i == len(vals) - 1 else 1))
        c = (100, 110, 150) if i < len(vals) - 1 else IVORY
        d.rectangle([x, 150 - h, x + 12, 150], fill=c)
    d.line([20, 150, 166, 150], fill=(140, 150, 180))
    if g >= 1.0:
        x = 26 + 6 * 20
        d.text((x - 14, 150 - 118 - 16), "SOTA", font=FONT9, fill=IVORY)
        if int(step(t) * 6) % 2:
            for sx, sy in ((x - 6, 20), (x + 18, 26), (x + 20, 10)):
                d.rectangle([sx, sy, sx + 1, sy + 1], fill=IVORY)
    return im


def atom(t):
    im, d = new((14, 18, 36))
    bands(d, (12, 14, 30), (30, 34, 66), 6)
    stars(d, t, 21, 30, cols=((170, 180, 230), (60, 66, 110)))
    ph = step(t) * 2.2
    for k, (rx, ry, rot) in enumerate(((70, 22, 0.0), (70, 22, 1.05), (70, 22, 2.1))):
        pts = []
        for i in range(90):
            a = i / 90 * 6.283
            x, y = math.cos(a) * rx, math.sin(a) * ry
            pts.append((90 + x * math.cos(rot) - y * math.sin(rot), 90 + x * math.sin(rot) + y * math.cos(rot)))
        for i, p in enumerate(pts):
            if i % 2 == 0:
                d.point(p, fill=(100, 120, 190))
        a = ph * (1.3 + k * 0.4) + k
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
                on = (math.sin(step(t) * (6 + rnd.random() * 8) + rnd.random() * 9) > 0)
                c = [(100, 200, 170), (120, 160, 230), (200, 200, 120)][l] if on else (40, 50, 60)
                d.rectangle([x + 17 + l * 3, y + 2, x + 18 + l * 3, y + 3], fill=c)
    return im


SCENES = {
    'space': space, 'terminal': terminal, 'dna': dna, 'mars': mars, 'chalkboard': chalkboard,
    'golden_gate': golden_gate, 'vending': vending, 'handheld': handheld, 'galaxy': galaxy, 'chart': chart, 'atom': atom, 'datacenter': datacenter,
}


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
    a = np.asarray(im).astype(np.float32)
    L = (a * [0.3, 0.59, 0.11]).sum(2, keepdims=True)
    return Image.fromarray(np.clip((L + (a - L) * sat) * dark, 0, 255).astype(np.uint8))


def palette(im, mode=False):
    """mode: False = full colour, 'muted' = desaturated, True = unified mono ramp."""
    if mode == 'muted':
        return mute(im)
    return unify(im) if mode else im


def render(name, t, size=1080, mono=False):
    return palette(SCENES[name](t), mono).resize((size, size), Image.NEAREST)
