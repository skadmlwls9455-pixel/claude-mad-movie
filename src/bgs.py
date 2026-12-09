"""Pixel 'achievement' backdrops on a 180x180 logical canvas (x6 -> 1080).

Colour rule: backdrops stay dark and luminance-matched so the orange Clawd is the only warm
accent and beat-cuts never read as luminance flashes.  palette(im, 'hue', name) grades every
scene onto its own isoluminant hue family (HUE) so that, with the sound off, each cut is still
a visible colour change (critique 20, H2) while window luminance stays <= 0.10.
Legibility rule (B-prime review, round 2): large fields stay dark (frame mean Y 0.01-0.05) but
line art, key text and each scene's identifying object are drawn at PIL luminance >= 225, which
the 'hue' ramps map to WCAG relative luminance 0.30-0.42 (>= 4.5:1 against the dark field).

Layout rule: Clawd stands in the middle of the canvas (CLAWD_BOX), so every scene's identifying
object sits beside him (left / right margin, top or bottom band), never behind him.

Motion rule (critique 21, B3/B8): every scene animates on 10 fps steps (3 frames at 30 fps,
2 at 20 fps, 5 per beat at 120 BPM); moving elements travel about 1 art pixel per step
(<= 60 px/s at 1080); blinking elements are tiny and toggle at <= 3 Hz.

tile(name, px) is the simplified mosaic tile for the giant Clawd: the scene's dark hue swatch
plus one bright centred pixel-art icon.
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
LIT = (236, 236, 228)        # key text / line art: PIL L ~235 -> relative luminance ~0.36 in 'hue'
FPS = 10                     # animation step rate for every scene

# Clawd's body box (art px, x0, y0, x1, y1) at the moment each B-prime scene appears (render3: 48 -> 25
# px per art unit, centred, raised-arm head-room included; he bobs about 1 unit).  Layout reference.
CLAWD_BOX = {
    'typo': (42, 42, 138, 122), 'vending': (46, 47, 134, 120), 'handheld': (50, 53, 130, 120),
    'dna': (53, 57, 127, 120), 'chalkboard': (56, 61, 124, 117), 'atom': (59, 64, 121, 116),
    'chart': (61, 66, 119, 114), 'space': (63, 67, 117, 112), 'mars': (63, 67, 117, 112),
    'galaxy': (63, 67, 117, 112),
}

# accent keys: scenes draw these exact colours; palette 'hue' swaps them for the scene's accent
# (everything else is graded onto the scene's hue ramp)
RED = (196, 84, 84)          # typo: '-' line text and '1 deletion(-)'
TIE = (180, 60, 60)          # vending: the red tie
METAL = (150, 154, 166)      # vending: tungsten cubes
METAL_HI = (200, 204, 214)
EARTH = (120, 160, 220)      # mars: the earth dot
FLAME = (250, 226, 150)      # space: rocket flame
SMOKE = (138, 140, 158)      # space: smoke column (ivory-grey in 'hue')
SMOKE_DK = (96, 100, 124)
BRIDGE = (150, 66, 62)       # golden gate
BRIDGE_DK = (110, 56, 60)
ADD_HI = (176, 250, 190)     # typo: the inserted character's highlight block (dark letter on it)
ADD = (204, 250, 214)        # typo: '+' line text and the result lines (PIL L ~233)
ADD_BG = (22, 54, 36)
DEL_BG = (52, 26, 32)        # typo: '-' line background
OK_BG = (20, 44, 32)         # typo: result panel
WOOD = (70, 56, 46)          # chalkboard frame
STAMP = (100, 190, 110)      # chalkboard: the QED stamp (stays green in 'hue')

# key text per scene: label -> (x, y, text, font).  The scenes draw exactly these, and the
# legibility check (scratchpad bgs_gates.py) measures their local WCAG contrast.
_HX = 8 + int(FONT11.getlength("+ Hel"))          # typo: the one inserted character
KEY_TEXT = {
    'typo': {
        '- Helo, world!': (8, 0, "- Helo, world!", FONT11),
        '+ Hel': (8, 13, "+ Hel", FONT11),
        'l (inserted)': (_HX, 13, "l", FONT11),
        'o, world!': (_HX + int(FONT11.getlength("l")), 13, "o, world!", FONT11),
        '1 file changed,': (18, 125, "1 file changed,", FONT9),
        '1 insertion(+),': (18, 137, "1 insertion(+),", FONT9),
        '1 deletion(-)': (18 + int(FONT9.getlength("1 insertion(+), ")), 137, "1 deletion(-)", FONT9),
    },
    'vending': {'TUNGSTEN': (131, 4, "TUNGSTEN", FONT9)},
    'handheld': {'CLAUDE is thinking...': (12, 143, "CLAUDE is thinking...", FONT9)},
    'chalkboard': {
        'JACOBIAN': (12, 8, "JACOBIAN", FONT11B),
        'CONJECTURE': (12, 23, "CONJECTURE", FONT11B),
        'QED': (135, 12, "QED", FONT11B),
        'thanx': (138, 37, "thanx", FONT9),
    },
    'chart': {'SOTA': (155, 17, "SOTA", FONT9)},     # at full bar height; it rides on the bar: see chart()
}


def _text(d, name, label, fill, dy=0):
    x, y, s, f = KEY_TEXT[name][label]
    d.text((x, y + dy), s, font=f, fill=fill)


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
    d.line([cx - 27, cy + 6, cx + 27, cy - 6], fill=(200, 210, 236), width=2)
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
    d.rectangle([rx - 3, ry - 12, rx + 3, ry + 6], fill=(250, 250, 246))
    d.polygon([(rx - 3, ry - 12), (rx + 3, ry - 12), (rx, ry - 18)], fill=(236, 240, 250))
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
    and the bottom band (y >= 124, below his feet): Clawd covers the middle."""
    im, d = new((14, 20, 22))
    bands(d, (10, 16, 18), (22, 34, 36), 5)
    d.rectangle([3, -1, 176, 177], fill=(24, 28, 30), outline=(70, 80, 84))
    # the diff
    d.rectangle([4, 1, 175, 13], fill=DEL_BG)
    _text(d, 'typo', '- Helo, world!', RED)
    d.rectangle([4, 14, 175, 26], fill=ADD_BG)
    hx, _, _, _ = KEY_TEXT['typo']['l (inserted)']
    hw = int(FONT11.getlength("l"))
    d.rectangle([hx - 2, 14, hx + hw + 1, 26], fill=ADD_HI)            # the one inserted character
    _text(d, 'typo', '+ Hel', ADD)
    _text(d, 'typo', 'l (inserted)', (14, 30, 20))
    _text(d, 'typo', 'o, world!', ADD)
    # dim context lines (mostly behind Clawd; texture for the margins)
    for row, segs in enumerate(_code_lines(3, 11, ((62, 70, 74), (54, 62, 70), (70, 76, 80)))):
        y = 32 + row * 8
        for x, w, c in segs:
            if 8 + x + w < 170:
                d.rectangle([8 + x, y, 8 + x + w, y + 3], fill=c)
    # the result, as git prints it for a '-'/'+' pair (two lines so it stays legible at 1080)
    d.rectangle([4, 124, 175, 150], fill=OK_BG)
    check(d, 8, 129, ADD)
    _text(d, 'typo', '1 file changed,', ADD)
    _text(d, 'typo', '1 insertion(+),', ADD)
    _text(d, 'typo', '1 deletion(-)', RED)
    grey = (200, 206, 206)
    d.text((8, 152), "$ git push", font=FONT9, fill=grey)
    d.text((8, 165), "$", font=FONT9, fill=grey)
    if tick(t) // 3 % 2:                                     # cursor, ~1.7 Hz, 45 px
        d.rectangle([16, 166, 20, 174], fill=grey)
    return im


def dna(t):
    """the helix on the left margin (a dim one on the right for balance); both scroll up 1 art px per step"""
    im, d = new((10, 26, 32))
    bands(d, (8, 20, 28), (16, 44, 52), 6)
    stars(d, t, 3, 30, cols=((120, 200, 200), (40, 80, 90)))
    off = tick(t)
    for cx, amp, lit in ((27, 18, True), (157, 11, False)):
        rung = (120, 190, 190) if lit else (50, 90, 98)
        front = (214, 252, 248) if lit else (96, 150, 156)
        front2 = (226, 236, 255) if lit else (110, 120, 170)
        back = (80, 140, 150) if lit else (40, 74, 84)
        back2 = (96, 104, 170) if lit else (46, 52, 92)
        for yw in range(off - 6, off + N + 6):
            if yw % 3:
                continue
            y = yw - off
            a = yw * (0.09 if lit else 0.12)
            x1 = cx + math.sin(a) * amp; x2 = cx + math.sin(a + math.pi) * amp
            z1 = math.cos(a)
            if yw % 9 == 0:
                d.line([x1, y, x2, y], fill=rung, width=1)
            c1 = front if z1 > 0 else back
            c2 = front2 if z1 <= 0 else back2
            w = 2 if lit else 1
            d.rectangle([x1 - w, y - 1, x1 + w, y + 1], fill=c1)
            d.rectangle([x2 - w, y - 1, x2 + w, y + 1], fill=c2)
    return im


def mars(t):
    """the rover drives in from the left margin (Clawd covers the middle)"""
    im, d = new((40, 26, 40))
    bands(d, (24, 16, 34), (70, 46, 58), 6, 0, 110)
    stars(d, t, 4, 25, cols=((220, 200, 220), (90, 70, 90)), area=(0, 0, N, 60))
    d.ellipse([20, 18, 26, 24], fill=EARTH)                    # earth dot
    d.polygon([(0, 110), (40, 84), (70, 100), (110, 78), (150, 98), (180, 88), (180, 120), (0, 120)], fill=(66, 42, 46))
    d.rectangle([0, 110, N, N], fill=(80, 50, 46))
    bands(d, (80, 50, 46), (52, 34, 36), 4, 110, N)
    for x, y in ((20, 160), (60, 170), (140, 160), (170, 140)):
        d.rectangle([x, y, x + 5, y + 2], fill=(130, 84, 74))
    # rover drives right, 1 art px per step
    rx = 6 + tick(t) % 60; ry = 128
    body = (232, 232, 236)
    d.rectangle([rx, ry, rx + 34, ry + 10], fill=body)
    d.rectangle([rx, ry + 8, rx + 34, ry + 10], fill=(150, 150, 160))
    d.rectangle([rx + 2, ry - 4, rx + 32, ry], fill=(80, 90, 130))  # solar panel
    d.rectangle([rx + 2, ry - 4, rx + 32, ry - 4], fill=(170, 180, 220))
    d.rectangle([rx + 24, ry - 20, rx + 26, ry], fill=(200, 200, 210))
    d.rectangle([rx + 20, ry - 26, rx + 31, ry - 20], fill=body)
    d.rectangle([rx + 27, ry - 24, rx + 29, ry - 22], fill=(40, 40, 60))
    for wx in (rx + 2, rx + 14, rx + 26):
        d.rectangle([wx, ry + 10, wx + 7, ry + 17], fill=(40, 40, 46))
        d.rectangle([wx + 2, ry + 12, wx + 5, ry + 15], fill=(190, 190, 200))
    # the AI-planned route: dotted waypoints weaving between rocks ahead of the rover
    for i, (wx, wy) in enumerate(((rx + 44, 150), (rx + 58, 142), (rx + 72, 152), (rx + 88, 144), (rx + 104, 150), (rx + 120, 141))):
        if wx < N - 2 and (i <= tick(t) // 2 % 7):
            d.rectangle([wx, wy, wx + 2, wy + 2], fill=(244, 238, 220))
    # tracks
    for x in range(0, rx, 6):
        d.rectangle([x, ry + 19, x + 3, ry + 20], fill=(110, 70, 60))
    return im


def chalkboard(t):
    """lore: 2026-07 Jacobian conjecture counterexample ('hello there the jacobian conjecture is false thanx').
    Title in the top band, formula in the bottom band, a 'QED' stamp lands top-right on the second beat
    (one frame, no stroke animation)."""
    im, d = new((34, 26, 20))
    d.rectangle([2, 2, 177, 160], fill=WOOD)
    d.rectangle([6, 6, 173, 156], fill=(40, 30, 22))
    for x, y, w in ((30, 60, 30), (120, 90, 36), (20, 100, 24), (130, 140, 30)):   # faint chalk smudges
        d.rectangle([x, y, x + w, y + 5], fill=(50, 40, 32))
    chalk = LIT
    _text(d, 'chalkboard', 'JACOBIAN', chalk)
    _text(d, 'chalkboard', 'CONJECTURE', chalk)
    d.text((12, 124), "det J(F) = 1", font=FONT11, fill=(226, 224, 214))
    d.text((12, 139), "⇒ F invertible ?", font=FONT11, fill=(226, 224, 214))
    if tick(t) >= 8:                            # the stamp lands on the scene's second beat (t 0.8)
        d.rectangle([125, 7, 169, 33], outline=STAMP, width=2)
        d.rectangle([129, 11, 165, 29], outline=STAMP, width=1)
        _text(d, 'chalkboard', 'QED', STAMP)
        _text(d, 'chalkboard', 'thanx', chalk)
    d.rectangle([22, 157, 44, 159], fill=(236, 236, 230)); d.rectangle([140, 157, 148, 159], fill=(236, 236, 230))
    d.rectangle([0, 161, N, N], fill=(30, 24, 20))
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
    """the machine stands on the right margin, the blazer & tie hang on the left; Clawd in between"""
    im, d = new((26, 22, 40))
    bands(d, (22, 18, 36), (44, 36, 66), 6)
    d.rectangle([0, 164, N, N], fill=(34, 30, 48))
    x0, x1, y0, y1 = 135, 178, 22, 164
    d.rectangle([x0, y0, x1, y1], fill=(70, 86, 120), outline=(150, 166, 200))
    d.rectangle([x0 + 3, y0 + 6, x0 + 29, y0 + 104], fill=(24, 30, 44))          # glass
    cols = [(120, 170, 200), (160, 140, 200), (130, 190, 160)]
    for r in range(4):
        for c in range(2):
            cx = x0 + 6 + c * 12; cy = y0 + 9 + r * 24
            if r == 2:   # the tungsten cubes
                d.rectangle([cx, cy + 6, cx + 8, cy + 14], fill=METAL)
                d.rectangle([cx, cy + 6, cx + 8, cy + 8], fill=METAL_HI)
            else:
                d.rectangle([cx + 1, cy + 2, cx + 6, cy + 14], fill=cols[(r + c) % 3])
            d.rectangle([x0 + 3, cy + 16, x0 + 29, cy + 17], fill=(90, 100, 120))
    d.rectangle([x0 + 32, y0 + 8, x0 + 41, y0 + 20], fill=(30, 40, 50))
    d.text((x0 + 34, y0 + 9), "$", font=FONT9, fill=(170, 236, 190))
    for i in range(6):
        d.rectangle([x0 + 33 + (i % 2) * 5, y0 + 26 + (i // 2) * 5, x0 + 35 + (i % 2) * 5, y0 + 28 + (i // 2) * 5], fill=(150, 160, 190))
    if tick(t) // 3 % 2:                        # coin-slot LED, ~1.7 Hz, 4 px
        d.rectangle([x0 + 36, y0 + 44, x0 + 37, y0 + 45], fill=(170, 236, 190))
    d.rectangle([x0 + 3, y0 + 112, x0 + 29, y0 + 126], fill=(16, 18, 26))        # tray, one cube dispensed
    d.rectangle([x0 + 12, y0 + 118, x0 + 19, y0 + 125], fill=METAL)
    d.rectangle([x0 + 12, y0 + 118, x0 + 19, y0 + 119], fill=METAL_HI)
    # the sign, steady (no blinking word)
    d.rectangle([129, 2, 179, 16], fill=(30, 26, 50))
    _text(d, 'vending', 'TUNGSTEN', LIT)
    # 'blue blazer & red tie' on a coat hanger, left margin
    hx, hy = 24, 56
    d.line([hx - 10, hy, hx, hy - 6, hx + 10, hy], fill=(200, 200, 210))
    d.rectangle([hx - 1, hy - 10, hx + 1, hy - 6], fill=(200, 200, 210))
    d.polygon([(hx - 12, hy), (hx + 12, hy), (hx + 14, hy + 40), (hx - 14, hy + 40)], fill=(58, 82, 140))
    d.polygon([(hx - 4, hy), (hx + 4, hy), (hx, hy + 12)], fill=(236, 236, 240))
    d.polygon([(hx - 2, hy + 2), (hx + 2, hy + 2), (hx + 3, hy + 22), (hx, hy + 26), (hx - 3, hy + 22)], fill=TIE)
    return im


def handheld(t):
    """Game Boy overworld: house top-right, the path down the right margin, the dialogue box in the
    bottom band (dark box, lit text)"""
    p = [(10, 30, 20), (24, 52, 34), (52, 84, 50), (104, 128, 76), (220, 244, 170)]   # 4 dim shades + lit
    im, d = new(p[0])
    for y in range(0, N, 12):
        for x in range(0, N, 12):
            d.rectangle([x, y, x + 11, y + 11], fill=p[1])
            if (x // 12 + y // 12) % 3 == 0:
                d.point((x + 3, y + 4), fill=p[2]); d.point((x + 7, y + 8), fill=p[2])
    d.rectangle([140, 44, 154, 132], fill=p[2])                                  # the path
    for tx, ty in ((4, 6), (28, 22), (6, 50), (24, 84), (6, 112), (60, 8), (160, 70), (158, 104)):
        d.ellipse([tx, ty, tx + 18, ty + 18], fill=p[0]); d.ellipse([tx + 3, ty + 2, tx + 14, ty + 12], fill=p[3])
    d.rectangle([127, 20, 167, 44], fill=p[3], outline=p[4])                      # the house
    d.polygon([(122, 21), (147, 4), (172, 21)], fill=p[0], outline=p[4])
    d.rectangle([143, 31, 151, 44], fill=p[0], outline=p[4])
    d.rectangle([131, 26, 137, 31], fill=p[4]); d.rectangle([157, 26, 163, 31], fill=p[4])
    hy = 120 - tick(t) % 72                     # the player walks up the path, 1 art px per step
    d.rectangle([143, hy, 151, hy + 10], fill=p[0]); d.rectangle([144, hy + 2, 150, hy + 5], fill=p[4])
    d.rectangle([4, 134, 176, 176], fill=p[0], outline=p[4], width=2)
    x, y, s, f = KEY_TEXT['handheld']['CLAUDE is thinking...']
    n = min(len(s), tick(t) * 3)
    d.text((x, y), s[:n], font=f, fill=p[4])
    if tick(t) // 4 % 2: d.polygon([(162, 163), (168, 163), (165, 167)], fill=p[4])
    return im


def galaxy(t):
    """spiral galaxy, core top-right of Clawd's head"""
    im, d = new((16, 12, 34))
    bands(d, (14, 10, 30), (40, 26, 68), 6)
    stars(d, t, 9, 70, cols=((220, 210, 250), (90, 80, 130)))
    rot = step(t) * 0.1                         # 0.1 rad/s (~6 deg/s): no vortex
    cx, cy = 126, 48
    rnd = random.Random(11)
    for i in range(420):
        arm = i % 3
        r = 4 + (i / 420) * 64
        a = arm * 2.094 + r * 0.075 + rot + rnd.uniform(-0.25, 0.25)
        x = cx + math.cos(a) * r; y = cy + math.sin(a) * r * 0.62
        c = (236, 230, 255) if r < 18 else ((170, 160, 236) if r < 42 else (110, 100, 180))
        d.point((x, y), fill=c)
    d.ellipse([cx - 8, cy - 5, cx + 8, cy + 5], fill=(200, 190, 240))
    d.ellipse([cx - 5, cy - 3, cx + 5, cy + 3], fill=(246, 242, 255))
    return im


def chart(t):
    """benchmark bars rising left -> right of centre; the SOTA bar on the right margin"""
    im, d = new((18, 22, 34))
    bands(d, (16, 20, 32), (34, 40, 62), 6)
    for y in range(30, 150, 20):
        d.line([8, y, 176, y], fill=(40, 48, 70))
    vals = [22, 30, 36, 48, 58, 80, 118]
    for i, v in enumerate(vals[:-1]):
        x = 86 + i * 13
        d.rectangle([x, 150 - v, x + 9, 150], fill=(110, 120, 160))
        d.rectangle([x, 150 - v, x + 9, 151 - v], fill=(190, 196, 220))
    # the SOTA bar is nearly there and ticks up 1 art px per step, label riding on top
    x = 86 + 6 * 13
    h = min(vals[-1], vals[-1] - 6 + tick(t))     # full height at 0.6 s
    d.rectangle([x, 150 - h, x + 9, 150], fill=(176, 172, 196))
    d.rectangle([x, 150 - h, x + 9, 150 - h + 2], fill=LIT)
    d.rectangle([x, 150 - h, x, 150], fill=LIT); d.rectangle([x + 9, 150 - h, x + 9, 150], fill=LIT)
    d.line([8, 150, 176, 150], fill=(150, 160, 190))
    _text(d, 'chart', 'SOTA', LIT, dy=vals[-1] - h)
    if h >= vals[-1] and tick(t) // 3 % 2:     # sparkles, ~1.7 Hz, 12 px
        for sx, sy in ((x - 8, 24), (x + 12, 40), (x - 14, 44)):
            d.rectangle([sx, sy, sx + 1, sy + 1], fill=LIT)
    return im


def atom(t):
    """the atom stands on the right margin; 2x2 orbit dots, nucleus drawn on top"""
    im, d = new((14, 18, 36))
    bands(d, (12, 14, 30), (30, 34, 66), 6)
    stars(d, t, 21, 40, cols=((170, 180, 230), (60, 66, 110)))
    ph = step(t)
    cx, cy, rx, ry = 150, 90, 27, 10
    orbit = (206, 224, 255)
    els = []
    for k, rot in enumerate((0.0, 1.05, 2.1)):
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(30):
            a = i / 30 * 6.283
            x, y = math.cos(a) * rx, math.sin(a) * ry
            px, py = round(cx + x * cr - y * sr), round(cy + x * sr + y * cr)
            d.rectangle([px, py, px + 1, py + 1], fill=orbit)
        a = ph * (0.30 + k * 0.03) + k * 2.1     # electrons: <= 27 * 0.36 = 10 px/s = 1 art px per step
        x, y = math.cos(a) * rx, math.sin(a) * ry
        els.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
    d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(14, 18, 36))     # clear the orbits behind the nucleus
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(150, 160, 220))
    for nx, ny in ((-2, -2), (2, -1), (-1, 2), (3, 3)):
        d.rectangle([cx + nx - 1, cy + ny - 1, cx + nx + 1, cy + ny + 1], fill=(244, 246, 255))
    for ex, ey in els:
        d.rectangle([ex - 2, ey - 2, ex + 2, ey + 2], fill=(250, 250, 255))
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
ORDER_BPRIME = ['typo', 'vending', 'handheld', 'dna', 'chalkboard', 'atom', 'chart', 'space', 'mars', 'galaxy']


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


# 'hue' mode: each scene's luminance (PIL 'L') is mapped through an 8-step ramp of its own hue family.
# All ramps share the same luminance at each step (HUE_Y, WCAG relative luminance), so a cut changes
# hue but not light: the input anchors are HUE_AT.  Fields are drawn at L <= ~110 (Y <= 0.07); line art,
# key text and icons at L >= 225 (Y 0.33-0.42).  Ramps were built in OKLCH at those luminances with a
# small pixel-art hue shift along the ramp and a pale light end (legible text), then frozen as sRGB.
# Mars' and the chalkboard's light ends desaturate toward sand / cream so no level lands near Clawd
# orange (CIE76 dE >= 36 everywhere).  Accent keys (RED, TIE, METAL, ...) are exact colours drawn by
# the scenes; they map to the scene's accent colours instead of the ramp (small areas only).
HUE_AT = (0, 24, 48, 80, 128, 176, 216, 255)
HUE_Y = (0.002, 0.008, 0.019, 0.040, 0.085, 0.16, 0.30, 0.42)


def _hue(family, ramp, accents=None, icon=None):
    """ramp: 8 sRGB colours at HUE_Y (dark -> light); accents: {key colour drawn by the scene: output colour};
    icon: the bright accent of the scene's mosaic tile icon (Y >= 0.3).
    swatch = the scene's typical backdrop colour (ramp[2]) for mosaic tiles / grout."""
    return {'family': family, 'ramp': ramp, 'at': HUE_AT, 'accents': dict(accents or {}), 'swatch': ramp[2],
            'icon': icon or ramp[-1]}


_GREEN = [(0, 9, 3), (0, 27, 11), (1, 45, 19), (0, 66, 27), (37, 93, 48), (78, 121, 80), (126, 157, 123), (158, 180, 153)]
# neighbours in ORDER_BPRIME never share a family (galaxy -> typo closes the loop)
HUE = {
    'typo': _hue('green', _GREEN, {RED: (249, 120, 155), DEL_BG: (57, 13, 23), ADD_HI: (150, 224, 160)}, icon=(92, 189, 117)),
    'vending': _hue('indigo', [(6, 5, 22), (21, 16, 56), (37, 29, 85), (56, 46, 112), (83, 73, 141), (112, 104, 164), (150, 144, 190), (175, 169, 205)],
                    {TIE: (190, 34, 74), METAL: (150, 152, 162), METAL_HI: (196, 198, 206)}, icon=(172, 159, 243)),
    'handheld': _hue('olive', [(7, 7, 0), (23, 23, 0), (39, 39, 0), (58, 59, 0), (84, 86, 2), (111, 115, 58), (148, 152, 110), (172, 176, 144)],
                     icon=(174, 180, 61)),
    'dna': _hue('teal', [(0, 8, 10), (1, 25, 28), (3, 42, 45), (6, 63, 66), (6, 92, 95), (35, 123, 125), (101, 159, 159), (139, 181, 181)],
                icon=(25, 188, 189)),
    'chalkboard': _hue('amber brown', [(16, 4, 0), (38, 17, 0), (59, 31, 0), (83, 48, 0), (107, 77, 39), (127, 108, 84), (159, 147, 130), (181, 173, 159)],
                       {WOOD: (74, 44, 22), STAMP: (91, 190, 98)}, icon=(91, 190, 98)),
    'atom': _hue('blue-violet', [(1, 6, 23), (2, 20, 57), (3, 35, 87), (14, 54, 115), (39, 82, 145), (74, 113, 167), (120, 151, 193), (151, 176, 208)],
                 icon=(116, 173, 244)),
    'chart': _hue('magenta', [(17, 2, 14), (44, 6, 37), (69, 15, 57), (95, 32, 78), (125, 59, 104), (152, 92, 130), (183, 135, 163), (201, 163, 183)],
                  icon=(234, 138, 203)),
    'space': _hue('navy', [(2, 7, 19), (4, 22, 48), (8, 38, 74), (21, 57, 100), (46, 84, 128), (80, 114, 152), (125, 152, 181), (154, 176, 199)],
                  {FLAME: (236, 216, 150), SMOKE: (120, 121, 128), SMOKE_DK: (72, 80, 104)}, icon=(170, 196, 226)),
    'mars': _hue('rust', [(17, 3, 2), (45, 11, 4), (69, 23, 5), (90, 43, 22), (113, 73, 52), (132, 106, 91), (163, 146, 134), (184, 171, 162)],
                 {EARTH: (31, 100, 162)}, icon=(244, 116, 151)),
    'galaxy': _hue('violet', [(10, 4, 21), (31, 12, 53), (51, 23, 81), (73, 40, 107), (100, 67, 136), (128, 99, 159), (163, 140, 186), (185, 167, 202)],
                   icon=(193, 152, 240)),
    # mosaic-thumbnail-only scenes
    'terminal': _hue('green', _GREEN, icon=(92, 189, 117)),
    'datacenter': _hue('steel blue', [(0, 8, 13), (0, 25, 33), (1, 42, 53), (2, 62, 77), (8, 90, 109), (63, 119, 135), (114, 156, 167), (148, 179, 187)],
                       icon=(80, 183, 206)),
    'golden_gate': _hue('plum dusk', [(16, 3, 10), (42, 10, 29), (66, 21, 47), (91, 38, 66), (121, 64, 92), (147, 97, 118), (179, 138, 154), (197, 165, 176)],
                        {BRIDGE: (117, 31, 52), BRIDGE_DK: (82, 22, 36)}, icon=(236, 118, 178)),
    '_default': _hue('slate', [(4, 7, 12), (14, 23, 34), (25, 39, 54), (41, 58, 76), (66, 84, 103), (97, 113, 129), (137, 151, 163), (164, 175, 184)]),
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


# ---------------------------------------------------------------- mosaic tiles
# one bright icon per scene on a 12x12 (or 16x16) grid: '#' = the scene's icon accent (HUE[name]['icon']),
# '+' / '*' = in-family detail shades, '.' = the scene's dark swatch
ICONS = {
    'typo': [            # check mark
        "............",
        "............",
        "..........#.",
        ".........##.",
        "........###.",
        ".##....###..",
        ".###..###...",
        "..#####.....",
        "...###......",
        "....#.......",
        "............",
        "............"],
    'terminal': [        # >_ prompt window
        "............",
        ".##########.",
        ".#++++++++#.",
        ".#........#.",
        ".#.#......#.",
        ".#..#.....#.",
        ".#...#....#.",
        ".#..#.....#.",
        ".#.#..###.#.",
        ".#........#.",
        ".##########.",
        "............"],
    'vending': [         # a tungsten cube
        "............",
        ".....##.....",
        "...######...",
        ".##########.",
        ".++######**.",
        ".++++##****.",
        ".+++++*****.",
        ".+++++*****.",
        ".+++++*****.",
        "..++++****..",
        "....++**....",
        "............"],
    'handheld': [        # Game Boy
        "...######...",
        "..########..",
        "..#......#..",
        "..#.++++.#..",
        "..#.++++.#..",
        "..#......#..",
        "..########..",
        "..#.######..",
        "..........#.",
        "..#.###.#.#.",
        "..#######.#.",
        "...######..."],
    'dna': [             # double helix
        "...#....#...",
        "...##++##...",
        "....####....",
        ".....##.....",
        "....####....",
        "...##++##...",
        "...#....#...",
        "...##++##...",
        "....####....",
        ".....##.....",
        "....####....",
        "...##++##..."],
    'chalkboard': [      # boxed QED stamp (16 grid)
        "................",
        "................",
        "................",
        "################",
        "#..............#",
        "#.###.###.##...#",
        "#.#.#.#...#.#..#",
        "#.#.#.##..#.#..#",
        "#.###.#...#.#..#",
        "#...#.###.##...#",
        "#..............#",
        "################",
        "................",
        "................",
        "................",
        "................"],
    'atom': [            # nucleus + three orbits
        "............",
        "....#..#....",
        "...#.##.#...",
        ".###.##.###.",
        "#...#..#...#",
        "#..#.##.#..#",
        "#..#.##.#..#",
        "#...#..#...#",
        ".###.##.###.",
        "...#.##.#...",
        "....#..#....",
        "............"],
    'chart': [           # rising bars, the last one SOTA
        "............",
        "..........#.",
        ".........###",
        "..........#.",
        ".........##.",
        "......##.##.",
        "......##.##.",
        "...##.##.##.",
        "...##.##.##.",
        "##.##.##.##.",
        "############",
        "............"],
    'space': [           # rocket
        ".....##.....",
        "....####....",
        "....####....",
        "....#..#....",
        "....#..#....",
        "....####....",
        "...######...",
        "..##.##.##..",
        "..#..##..#..",
        ".....**.....",
        ".....**.....",
        "......*....."],
    'mars': [            # red planet with craters
        "............",
        "....####....",
        "..########..",
        "..###++###..",
        ".####++#####",
        ".##########.",
        ".######++##.",
        ".#+####++##.",
        "..########..",
        "..#####+##..",
        "....####....",
        "............"],
    'galaxy': [          # spiral
        "............",
        "....#####...",
        "..##.....#..",
        ".#...###..#.",
        ".#..#...#.#.",
        "#..#.##..#..",
        "#..#.##.#...",
        "#..#...#....",
        ".#..###.....",
        ".#.......#..",
        "..##...##...",
        "....###....."],
    'datacenter': [      # server rack
        "............",
        "..########..",
        "..#++++.*#..",
        "..########..",
        "..#++++.*#..",
        "..########..",
        "..#++++.*#..",
        "..########..",
        "..#++++.*#..",
        "..########..",
        "..#......#..",
        "............"],
    'golden_gate': [     # suspension bridge
        "............",
        "..#......#..",
        "..#......#..",
        ".###....###.",
        "#.#.#..#.#.#",
        "..#..##..#..",
        "############",
        "..#......#..",
        "..#......#..",
        "..#......#..",
        "............",
        "............"],
}


def _icon_shades(name):
    """'#' icon accent, '+' mid shade, '*' light detail (flame / LED / lit face), '.' swatch"""
    spec = HUE.get(name, HUE['_default'])
    r = spec['ramp']
    acc = spec['icon']
    sh = {'#': acc, '.': spec['swatch'], '+': r[5], '*': r[4]}
    if name == 'space':
        sh['*'] = HUE['space']['accents'][FLAME]
    elif name == 'datacenter':
        sh['*'] = HUE['typo']['icon']
    elif name == 'vending':
        sh['+'] = r[5]; sh['*'] = r[4]
    elif name in ('typo', 'terminal'):
        sh['+'] = r[4]
    elif name == 'dna':
        sh['+'] = r[6]
    elif name == 'mars':
        sh['+'] = (176, 70, 96)
    elif name == 'handheld':
        sh['+'] = r[5]
    return sh


def tile(name, px):
    """simplified mosaic tile, an RGB px x px image: the scene's dark hue swatch plus one bright centred
    pixel-art icon in the scene's accent (Y >= 0.3), drawn on a 12x12 / 16x16 grid and nearest-scaled
    by the largest whole factor that fits (the rest is swatch margin, so cells never go uneven)."""
    pat = ICONS.get(name, ICONS['terminal'])
    g = len(pat)
    sh = _icon_shades(name if name in ICONS else 'terminal')
    small = Image.new('RGB', (g, g), sh['.'])
    pxs = small.load()
    for y, row in enumerate(pat):
        for x, ch in enumerate(row[:g]):
            pxs[x, y] = sh.get(ch, sh['.'])
    px = int(px)
    if px < g:
        return small.resize((px, px), Image.BOX)
    k = px // g
    out = Image.new('RGB', (px, px), sh['.'])
    out.paste(small.resize((g * k, g * k), Image.NEAREST), ((px - g * k) // 2, (px - g * k) // 2))
    out.info['scene'] = name
    return out


def tile_sheet(path, sizes=(48, 24), names=None, gap=8):
    """contact sheet of every tile at each size (rows), on Clawd-orange grout; returns path"""
    names = names or list(ORDER_BPRIME) + ['datacenter', 'golden_gate', 'terminal']
    big = max(sizes)
    col = big + gap
    W = Image.new('RGB', (gap + col * len(names), gap + (big + gap) * len(sizes) + 12), (20, 20, 19))
    d = ImageDraw.Draw(W)
    for i, n in enumerate(names):
        d.text((gap + i * col, 0), n[:8], font=FONT9, fill=(200, 200, 200))
        y = 12 + gap
        for s in sizes:
            x = gap + i * col
            d.rectangle([x - 2, y - 2, x + s + 1, y + s + 1], fill=(217, 119, 87))
            W.paste(tile(n, s), (x, y))
            y += big + gap
    W.save(path)
    return path
