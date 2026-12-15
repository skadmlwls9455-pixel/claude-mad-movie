"""B' animatic: V2 rebuilt from two critiques (20 meme-ability, 21 motion) and a 3-lens review round.

120 BPM, 6 bars = 24 beats = 12.0 s = 360 frames (15 frames a beat, all integers).
f0 = f344..f359  the poster: giant Clawd (standard side-arm silhouette) made of achievement tiles, orange
                 duotone = thumbnail = last frame, so the loop is seamless
drop (f1)        the texture peels off, the first backdrop (a one-character typo fix) cuts in, and Clawd
                 throws both arms up (held an 8th): three things on one frame, the 'bli-blip' logo in the audio
bars 0-2         a backdrop every 2 beats, desk -> lab -> space, each in its own hue family at the same low
                 luminance (visible with the sound off, never a flash); Clawd shrinks 48 -> 29 px per art pixel
bar 3            peak: a cut every beat, arms up on every beat, double-time arms and 4-leg tap; 29 -> 24
bar 4            the only camera move: a trapezoid pull-back (x5.6) shows the last frame was the 4x4 belly
                 block of a giant Clawd; other tiles are simple icon tiles with thin orange grout
bar 5            the click: tiles turn orange, arms up; hops on beats 21 and 22, a blink, then the poster
Every visual beat event (cut, pose snap) lands on the beat frame - 1, except the drop (f1: f0 is the poster).
usage: python3 render3.py <out.mp4> [--palette hue|muted|mono] [--song KEY] [--shades]
"""
import math, os, argparse, subprocess
import numpy as np
from PIL import Image, ImageDraw
import clawd as C
import bgs
from render import Anim, BG0

SCHED3 = [(0, 'typo'), (2, 'vending'), (4, 'handheld'), (6, 'dna'), (8, 'chalkboard'), (10, 'atom'),
          (12, 'chart'), (13, 'space'), (14, 'mars'), (15, 'galaxy')]
FROZEN = {'galaxy'}             # shown for 0.5 s right before the pull: no rotation (no zoom + spin vortex)
TOTAL = 24                      # beats
PEAK, PULL0, PULL1, CLICK = 12, 16, 20, 20
U0, UPEAK, U1, GIANT = 48, 29, 24, 48   # px per art pixel at 1080: start, peak start, montage end, poster
HERO = [(r, c) for r in range(4, 8) for c in range(4, 8)]     # the 4x4 belly block around the body centre
RAMP_IN, RAMP_OUT = 0.6, 0.4    # s, trapezoid velocity ramps for the pull-back
GROUT = 1 / 12                  # of a cell: 4 px at the poster
OTHER = ['datacenter', 'golden_gate', 'terminal']
HOLD_HOPS = (20, 21, 22)        # giant arms-up hops in the hold (beat 20 = the click)
BLINK = (336, 338)              # frames with the giant's eyes shut
SETTLE = 344                    # from this frame on, every frame is the poster (== f0)


def trapezoid(t, T, a, b):
    """position 0..1 for a trapezoid velocity profile on [0, T] with ramp-in a, ramp-out b"""
    t = min(max(t, 0.0), T)
    vmax = 1.0 / (T - 0.5 * a - 0.5 * b)
    if t < a:
        return 0.5 * vmax * t * t / a
    p = 0.5 * vmax * a
    if t < T - b:
        return p + vmax * (t - a)
    p2 = p + vmax * (T - a - b)
    u = t - (T - b)
    return min(1.0, p2 + vmax * u - 0.5 * vmax * u * u / b)


def rel_lum(arr):
    c = arr / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return lin, lin @ np.array([0.2126, 0.7152, 0.0722])


class Anim3(Anim):
    def __init__(self, song_key='A3_chipfunk_loop6_120', palette='hue', shades=False, size=1080, fps=30):
        super().__init__(song_key, 'mosaic', size, fps, False, None, False, True)
        self.pal = palette
        self.shades = shades
        self.total_beats = TOTAL
        self.dur = TOTAL * self.spb
        self.k = size / 1080
        self.fpb = self.spb * fps
        self._tiles = {}
        self._poster = None
        self._masks = {}
        side, _, _ = C.front('mid', 'mid', 'stand', self.eyes())
        up, _, _ = C.front('raise', 'raise', 'stand', self.eyes())
        self.names = self._tile_names(side, up)

    # ------------------------------------------------------------ timing
    def bv(self, f):
        """visual beat: events drawn one frame before the audio beat"""
        return (f + 1) / self.fpb

    def unit(self, b):
        if b < PEAK:
            return self.k * U0 * (UPEAK / U0) ** (max(b, 0.0) / PEAK)
        x = min((b - PEAK) / (PULL0 - PEAK), 1.0)
        return self.k * UPEAK * (U1 / UPEAK) ** x

    def scene(self, b):
        cur = None
        for st, name in SCHED3:
            if b >= st:
                cur = (name, None, st)
        return cur

    # ------------------------------------------------------------ choreography
    def eyes(self):
        return 'shades' if self.shades else 'open'

    def pose(self, b):
        e = self.eyes()
        k = int(math.floor(b)); fr = b - k
        if b >= CLICK:                                  # (only used for the belly mini-Clawd in the hold)
            b = PULL0 + (b - CLICK)
            k = int(math.floor(b)); fr = b - k
        up = (k % 4 == 0 or PEAK <= b < PULL0) and fr < 0.5 and b < PULL0
        if up:      # both arms up for an 8th: every bar downbeat, every beat of the peak ('bli-blip')
            rows, anc, ex = C.front('raise', 'raise', 'tap_a' if b >= PEAK else 'stand', e)
            return rows, anc, ex, -(1.0 if b >= PEAK else 0.7) * math.sin(math.pi * min(fr / 0.25, 1.0)) * (fr < 0.25)
        flip = k % 2
        al, ar = ('up', 'down') if flip == 0 else ('down', 'up')
        if PEAK <= b < PULL0:                           # peak, second 8th: swap + 4-leg tap
            rows, anc, ex = C.front(al, ar, 'tap_b', e)
            return rows, anc, ex, 0.0
        if 2 <= b < 3.5:                                # 4-leg tap in 8ths at full size (bar 0)
            legs = 'tap_a' if int(b * 2) % 2 == 0 else 'tap_b'
            rows, anc, ex = C.front(al, ar, legs, e)
            return rows, anc, ex, 0.0
        legs = 'stand' if (fr < 0.5 or b >= PULL0) else 'squat'
        rows, anc, ex = C.front(al, ar, legs, e)
        dy = -0.7 * (1 - min(fr * 2, 1)) ** 2 if fr < 0.5 else 0.0
        return rows, anc, ex, dy

    # ------------------------------------------------------------ montage frame
    def bg(self, name, ts):
        im = (bgs.SCENES.get(name) or bgs.SCENES['terminal'])(ts)
        try:
            return bgs.palette(im, self.pal, name)
        except TypeError:
            return bgs.palette(im, 'muted' if self.pal == 'hue' else self.pal)

    def core(self, b, freeze_bg=None):
        s = self.size
        sc = self.scene(b)
        name, _, st = sc
        bt = b if freeze_bg is None else min(b, freeze_bg)
        if name in FROZEN:
            bt = st
        img = self.bg(name, (bt - st) * self.spb + 0.3).resize((s, s), Image.NEAREST).convert('RGBA')
        img = self.calm_behind(img, name, st)
        self.draw_clawd(img, b, self.unit(b), shadow=True)
        return img

    def calm_behind(self, img, name, st):
        """critique 21: keep backdrop detail behind Clawd darker than Clawd. The mask is fixed per scene
        (Clawd's box at the scene's first, largest size) so no halo follows the dance."""
        if (name, st) not in self._masks:
            s, u = self.size, self.unit(st)
            m = np.zeros((s, s), bool)
            x0, x1 = int(s / 2 - 6.25 * u), int(s / 2 + 6.25 * u)
            y0, y1 = int(s / 2 - 6.25 * u), int(s / 2 + 4.25 * u)
            m[max(y0, 0):y1, max(x0, 0):x1] = True
            self._masks[(name, st)] = m
        mask = self._masks[(name, st)]
        arr = np.asarray(img.convert('RGB')).astype(np.float64)
        lin, Y = rel_lum(arr)
        hot = mask & (Y > 0.2)
        if hot.any():
            lin[hot] *= (0.2 / Y[hot])[:, None]
            c = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
            arr[hot] = np.clip(c[hot] * 255 + 0.5, 0, 255)
            img = Image.fromarray(arr.astype(np.uint8)).convert('RGBA')
        return img

    # ------------------------------------------------------------ mosaic
    def _tile_names(self, *poses):
        recent = [n for _, n in reversed(SCHED3[:-1])] + OTHER
        cells = sorted({(r, c) for rows in poses for r, line in enumerate(rows) for c, ch in enumerate(line)
                        if ch == 'O' and (r, c) not in HERO},
                       key=lambda rc: (abs(rc[0] + 0.5 - 6) + abs(rc[1] + 0.5 - 6), rc))   # nearest the hero first
        return {rc: recent[i % len(recent)] for i, rc in enumerate(cells)}

    def tile(self, name, px):
        key = (name, px)
        if key not in self._tiles:
            base = self._tiles.get((name, 0))
            if base is None:
                if hasattr(bgs, 'tile'):
                    base = bgs.tile(name, 96).convert('RGB')
                else:
                    base = self.bg(name, 0.9).resize((96, 96), Image.BOX).convert('RGB')
                self._tiles[(name, 0)] = base
            self._tiles[key] = base.resize((px, px), Image.BOX if px < base.width else Image.NEAREST)
        return self._tiles[key]

    @staticmethod
    def duotone(tl, k=1.0):
        arr = np.asarray(tl.convert('RGB')).astype(np.float32) / 255
        L = (arr * [0.3, 0.59, 0.11]).sum(2, keepdims=True)
        tex = np.clip(np.array(C.ORANGE, np.float32) / 255 * (0.78 + 0.6 * L), 0, 1)
        return Image.fromarray(((arr * (1 - k) + tex * k) * 255 + 0.5).astype(np.uint8))

    def mosaic(self, cell, grout, tint, rows, hero_img, hero_duo=False, dy=0.0, blink=False, ss=2):
        """giant Clawd whose art pixels are achievement tiles; the hero 4x4 block is centred on the frame"""
        s = self.size * ss
        cell *= ss; grout *= ss; dy *= ss
        img = Image.new('RGB', (s, s), BG0)
        d = ImageDraw.Draw(img)
        ox = s / 2 - 6 * cell
        oy = s / 2 - 6 * cell + dy
        for r, line in enumerate(rows):          # the giant's orange body shows as grout between tiles
            for c, ch in enumerate(line):
                if ch == '.':
                    continue
                x, y = ox + c * cell, oy + r * cell
                if x > s or y > s or x + cell < 0 or y + cell < 0:
                    continue
                col = C.EYE if (ch == 'K' and not blink) else C.ORANGE
                d.rectangle([round(x), round(y), round(x + cell) - 1, round(y + cell) - 1], fill=col)
        g2 = grout / 2
        for r, line in enumerate(rows):
            for c, ch in enumerate(line):
                if ch != 'O' or (r, c) in HERO:
                    continue
                x0, y0 = round(ox + c * cell + g2), round(oy + r * cell + g2)
                x1, y1 = round(ox + (c + 1) * cell - g2), round(oy + (r + 1) * cell - g2)
                if x0 > s or y0 > s or x1 < 0 or y1 < 0 or x1 - x0 < 1:
                    continue
                tl = self.tile(self.names[(r, c)], x1 - x0)
                if tint > 0:
                    tl = self.duotone(tl, tint)
                img.paste(tl, (x0, y0))
        hx0, hy0 = round(ox + 4 * cell + g2), round(oy + 4 * cell + g2)
        hx1, hy1 = round(ox + 8 * cell - g2), round(oy + 8 * cell - g2)
        h = hero_img.convert('RGB')
        h = h.resize((hx1 - hx0, hy1 - hy0), Image.BOX if hx1 - hx0 < h.width else Image.NEAREST)
        if hero_duo:
            h = self.duotone(h)
        img.paste(h, (hx0, hy0))
        if self.shades:                           # giant shades over the eye row (cells, like the sprite)
            for (ex, ey, ew, eh, col) in C.shades_rects(3):
                d.rectangle([ox + ex * cell, oy + ey * cell, ox + (ex + ew) * cell - 1, oy + (ey + eh) * cell - 1], fill=col)
        return img.resize((self.size, self.size), Image.BOX).convert('RGBA') if ss > 1 else img.convert('RGBA')

    def pull_state(self, b):
        """returns cell px (1080 scale), grout px, progress 0..1"""
        T = (PULL1 - PULL0) * self.spb
        p = trapezoid((b - PULL0) * self.spb, T, RAMP_IN, RAMP_OUT)
        c0, c1 = self.size / 4, self.k * GIANT
        cell = c0 * (c1 / c0) ** p
        grout = GROUT * cell * min(1.0, p / 0.15)
        return cell, grout, p

    def side_rows(self):
        return C.front('mid', 'mid', 'stand', self.eyes())[0]

    def poster(self):
        if self._poster is None:
            hero = self.core(PULL1 - 1e-6, freeze_bg=PULL0)
            self._poster = self.mosaic(self.k * GIANT, self.k * GIANT * GROUT, 1.0, self.side_rows(), hero, True)
        return self._poster

    def hold_frame(self, f, b):
        if f >= SETTLE:
            return self.poster()
        k = int(math.floor(b)); fr = b - k
        up = k in HOLD_HOPS and fr < (0.5 if k == CLICK else 0.25)
        rows = C.front('raise', 'raise', 'stand', self.eyes())[0] if up else self.side_rows()
        dy = -0.5 * self.k * GIANT * math.sin(math.pi * min(fr / 0.25, 1.0)) if (k in HOLD_HOPS and fr < 0.25) else 0.0
        hero = self.core(b, freeze_bg=PULL0)       # the belly mini-Clawd keeps dancing until it settles
        return self.mosaic(self.k * GIANT, self.k * GIANT * GROUT, 1.0, rows, hero, True, dy=dy,
                           blink=BLINK[0] <= f < BLINK[1])

    # ------------------------------------------------------------ frames
    def frame_at(self, f):
        if f == 0:
            return self.poster()
        b = self.bv(f)
        if b < PULL0:
            return self.core(b)
        if b >= CLICK:
            return self.hold_frame(f, b)
        return self.pull_frame(b)

    def pull_raw(self, b):
        cell, grout, p = self.pull_state(b)
        return self.mosaic(cell, grout, 0.25 * p, self.side_rows(), self.core(b, freeze_bg=PULL0))

    def pull_frame(self, b):
        # shutter opens gradually with the edge speed (px/frame at the frame-edge midpoint): 0 deg below 10, 180 deg from 18
        cell, _, _ = self.pull_state(b)
        c2, _, _ = self.pull_state(b + 1 / self.fpb)
        edge = (self.size / 2) * abs(math.log(cell / c2)) / self.k
        angle = min(max((edge - 10) / 8, 0.0), 1.0) * 0.5          # fraction of the frame interval
        if angle <= 0:
            return self.pull_raw(b)
        n = 8
        acc = None
        for i in range(n):
            bb = b + ((i + 0.5) / n - 0.5) * angle / self.fpb
            im = np.asarray(self.pull_raw(bb).convert('RGB')).astype(np.float32)
            acc = im if acc is None else acc + im
        return Image.fromarray((acc / n + 0.5).astype(np.uint8)).convert('RGBA')

    def render(self, out, audio_path):
        n = int(round(self.dur * self.fps))
        cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', f'{self.size}x{self.size}', '-r', str(self.fps), '-i', '-', '-i', audio_path,
               '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p',
               '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '10', '-tune', 'animation',
               '-g', '60', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
               # ffmpeg 8/9 does not pass -color_primaries/-color_trc on to libx264 any more; without
               # this the mp4 carries colour_space=bt709 but primaries/transfer=unknown
               '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709',
               '-color_range', 'tv', '-c:a', 'aac', '-profile:a', 'aac_low', '-ar', '48000', '-b:a', '256k',
               '-t', f'{self.dur:.3f}', '-movflags', '+faststart', out]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        first = last = None
        for i in range(n):
            fr = self.frame_at(i).convert('RGB').tobytes()
            if i == 0:
                first = fr
            last = fr
            p.stdin.write(fr)
        p.stdin.close(); p.wait()
        return n, first == last


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--palette', default='hue')
    ap.add_argument('--song', default='A3_chipfunk_loop6_120')
    ap.add_argument('--shades', action='store_true')
    a = ap.parse_args()
    pal = {'mono': True, 'none': False}.get(a.palette, a.palette)
    A = Anim3(a.song, pal, a.shades)
    here = os.path.dirname(os.path.abspath(__file__))
    n, seam = A.render(a.out, os.path.join(here, '..', 'drafts', 'bgm', a.song + '.mp3'))
    print('frames', n, 'seam identical (RGB master):', seam)
