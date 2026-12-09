"""Clawd sprite system.

Grid and colours are sampled from the user's reference frames
(front view 12x8 units, orange #D87454 measured / #D97757 brand, eyes are holes).
Poses are composed procedurally so a dance is just a list of pose parameters.
Turnaround views (3/4, side, back) follow the A-series pose sheet in
xixicc186/clawd-emotes-skill (MIT), redrawn on the reference grid.
"""
from PIL import Image, ImageDraw
import math

ORANGE = (217, 119, 87)      # #D97757
SHADE = (188, 104, 76)       # side-face shade measured from the walking frame
EYE = (20, 20, 19)           # #141413 (eyes are drawn, not holes, so they work on any BG)
INK = (20, 20, 19)
IVORY = (240, 238, 230)      # #F0EEE6

PAL = {'O': ORANGE, 'S': SHADE, 'K': EYE, 'W': IVORY, 'G': (150, 150, 150)}

FRONT = [
    "..OOOOOOOO..",
    "..OKOOOOKO..",
    "OOOOOOOOOOOO",
    "OOOOOOOOOOOO",
    "..OOOOOOOO..",
    "..OOOOOOOO..",
    "..O.O..O.O..",
    "..O.O..O.O..",
]


def front(arm_l='mid', arm_r='mid', legs='stand', eyes='open', torso_h=6):
    """Compose a front-facing pose. Returns (rows, anchor) where anchor is the
    feet line (row index just below the standing feet) so poses stay grounded."""
    W = 12
    top_pad = 2                       # head-room for raised arms
    H = top_pad + torso_h + 2
    g = [['.'] * W for _ in range(H)]
    t0 = top_pad
    leg_rows = 2
    if legs == 'squat':
        leg_rows = 1
    # torso
    for r in range(t0, t0 + torso_h):
        for c in range(2, 10):
            g[r][c] = 'O'
    # arms (2x2 blocks). offsets relative to torso top
    # 'up'/'down' move the 2x2 block one row (keeps the iconic silhouette);
    # 'raise' = victory arm: 1-wide column hugging the torso, reaching above the head
    arm_pos = {'up': 1, 'mid': 2, 'low': 3, 'down': 3}
    for side, a in (('l', arm_l), ('r', arm_r)):
        if a is None:
            continue
        if a == 'raise':
            col = 1 if side == 'l' else 10
            cells = [(r, col) for r in range(t0 - 2, t0 + 2)] + [(t0 + 1, 0 if side == 'l' else 11)]
            cells = [(r, col) for r in range(t0 - 2, t0 + 3)]
        else:
            r0 = t0 + arm_pos[a]
            cols = (0, 1) if side == 'l' else (10, 11)
            cells = [(r, c) for r in (r0, r0 + 1) for c in cols]
        for r, c in cells:
            if 0 <= r < H:
                g[r][c] = 'O'
    # eyes
    er = t0 + 1
    if eyes == 'open':
        g[er][3] = g[er][8] = 'K'
    elif eyes == 'look_l':
        g[er][2] = g[er][7] = 'K'
    elif eyes == 'look_r':
        g[er][4] = g[er][9] = 'K'
    elif eyes in ('shades', 'closed'):
        pass
    # legs
    legcols_l, legcols_r = (2, 4), (7, 9)
    if legs == 'splay':
        legcols_l, legcols_r = (1, 3), (8, 10)
    lr0 = t0 + torso_h
    for c in legcols_l + legcols_r:
        rows = leg_rows
        if legs == 'step_l' and c in legcols_l:
            rows = 1
        if legs == 'step_r' and c in legcols_r:
            rows = 1
        # 4-leg tap: body frozen, outer pair (tap_a) or inner pair (tap_b) lifted one row
        if legs == 'tap_a' and c in (legcols_l[0], legcols_r[1]):
            rows = 1
        if legs == 'tap_b' and c in (legcols_l[1], legcols_r[0]):
            rows = 1
        for r in range(lr0, lr0 + rows):
            g[r][c] = 'O'
    anchor = lr0 + leg_rows          # feet line
    extras = []
    if eyes == 'shades':
        extras = shades_rects(er)
    elif eyes == 'closed':
        extras = [(3, er + 0.4, 1, 0.3, EYE), (8, er + 0.4, 1, 0.3, EYE)]
    return [''.join(r) for r in g], anchor, extras


def shades_rects(er, dy=0.0):
    """'deal with it' pixel shades in unit coords (row er = eye row)"""
    y = er + dy
    return [(2.0, y - 0.25, 8.0, 0.5, EYE),          # bar
            (2.5, y, 3.0, 1.25, EYE), (6.5, y, 3.0, 1.25, EYE),   # lenses
            (2.75, y + 0.2, 0.75, 0.3, IVORY), (6.75, y + 0.2, 0.75, 0.3, IVORY)]


# --- turnaround views (same unit scale as FRONT) ---------------------------
THREE_Q_R = [   # turned toward viewer's right; left face shaded
    "..........",
    "..........",
    ".SOOOOOOO.",
    ".SOOKOOOK.",
    "OSOOOOOOOOO",
    "OSOOOOOOOOO",
    ".SOOOOOOO.",
    ".SOOOOOOO.",
    ".S.O..O.O..",
    ".S.O..O.O..",
]
SIDE_R = [
    "........",
    "........",
    ".SSOOOO.",
    ".SSOOKO.",
    ".SSOOOOOO",
    ".SSOOOOOO",
    ".SSOOOO.",
    ".SSOOOO.",
    ".S.O.O..",
    ".S.O.O..",
]
BACK = [
    "............",
    "............",
    "..SSSSSSSS..",
    "..SSSSSSSS..",
    "SSSSSSSSSSSS",
    "SSSSSSSSSSSS",
    "..SSSSSSSS..",
    "..SSSSSSSS..",
    "..S.S..S.S..",
    "..S.S..S.S..",
]


def mirror(rows):
    return [r[::-1] for r in rows]


def pad_rows(rows):
    w = max(len(r) for r in rows)
    return [r.ljust(w, '.') for r in rows]


def spin_frames():
    """front -> 3/4 -> side -> back -> side(L) -> 3/4(L) ; anchor = 10 for all"""
    f, a, _ = front()
    return [(f, a, []), (pad_rows(THREE_Q_R), 10, []), (pad_rows(SIDE_R), 10, []), (BACK, 10, []),
            (mirror(pad_rows(SIDE_R)), 10, []), (mirror(pad_rows(THREE_Q_R)), 10, [])]


# --- rendering ---------------------------------------------------------------

def sprite_rects(rows):
    out = []
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch != '.':
                out.append((c, r, PAL[ch]))
    return out


def draw_sprite(canvas, rows, anchor, cx, feet_y, unit, ss=4, outline=0.0,
                outline_col=INK, dx_units=0.0, dy_units=0.0, alpha=255, extras=()):
    """Draw a sprite onto `canvas` (RGBA, output resolution) with float unit size
    and float position, anti-aliased by supersampling just the sprite's bbox.
    cx: horizontal centre (px); feet_y: y of feet line (px).
    outline: outline thickness in *units* (e.g. 0.25)."""
    w = max(len(r) for r in rows)
    h = len(rows)
    x0 = cx - w * unit / 2 + dx_units * unit
    y0 = feet_y - anchor * unit + dy_units * unit
    pad = outline * unit + 2
    bx0 = int(math.floor(x0 - pad)); by0 = int(math.floor(y0 - pad))
    bx1 = int(math.ceil(x0 + w * unit + pad)); by1 = int(math.ceil(y0 + h * unit + pad))
    BW, BH = bx1 - bx0, by1 - by0
    if BW <= 0 or BH <= 0:
        return
    big = Image.new('RGBA', (BW * ss, BH * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    rects = sprite_rects(rows)
    u = unit * ss
    ox, oy = (x0 - bx0) * ss, (y0 - by0) * ss
    if outline > 0:
        o = outline * u
        for c, r, col in rects:
            d.rectangle([ox + c * u - o, oy + r * u - o, ox + (c + 1) * u + o - 1, oy + (r + 1) * u + o - 1],
                        fill=outline_col + (255,))
    for c, r, col in rects:
        d.rectangle([ox + c * u, oy + r * u, ox + (c + 1) * u - 1, oy + (r + 1) * u - 1], fill=col + (255,))
    for (ex, ey, ew, eh, col) in extras:
        d.rectangle([ox + ex * u, oy + ey * u, ox + (ex + ew) * u - 1, oy + (ey + eh) * u - 1], fill=col + (255,))
    small = big.resize((BW, BH), Image.BOX)
    if alpha < 255:
        a = small.getchannel('A').point(lambda v: v * alpha // 255)
        small.putalpha(a)
    canvas.alpha_composite(small, (bx0, by0)) if bx0 >= 0 and by0 >= 0 and bx1 <= canvas.width and by1 <= canvas.height \
        else _safe_paste(canvas, small, bx0, by0)


def _safe_paste(canvas, img, x, y):
    layer = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    layer.paste(img, (x, y), img)
    canvas.alpha_composite(layer)


def pose_sheet(poses, unit=24, gap=24, bg=(20, 20, 19)):
    """Debug/preview strip of poses [(rows, anchor, label)]"""
    H = 12 * unit + 40
    W = len(poses) * (13 * unit + gap) + gap
    im = Image.new('RGBA', (W, H), bg + (255,))
    for i, (rows, anchor, ex) in enumerate(poses):
        cx = gap + i * (13 * unit + gap) + 6.5 * unit
        draw_sprite(im, rows, anchor, cx, 10.5 * unit, unit, extras=ex)
    return im
