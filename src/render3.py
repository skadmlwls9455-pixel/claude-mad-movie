"""B' animatic: V2 rebuilt from the two critiques (20 meme-ability, 21 motion/production).

120 BPM, 6 bars = 24 beats = 12.0 s = 360 frames (15 frames a beat, all integers).
f0          the textured poster (giant Clawd made of achievement tiles) = thumbnail = last frame
bar 0       the drop lands on f0: the texture peels off, Clawd snaps both arms up (the 'bli-blip' logo);
            first backdrop cut at beat 1 (0.5 s), second at beat 2 (1.0 s), 4-leg tap at full size
bars 0-2    backdrops every 2 beats, 'desk to space', each in its own hue family at the same low
            luminance (visible with the sound off, not a flash); Clawd shrinks 48 -> 24 px/unit
bar 3       peak: a cut every beat, 4-leg tap in 8ths, ends on the galaxy
bar 4       the only camera move: a trapezoid pull-back (x5.6) shows that frame was a 4x4 block of
            Clawd's belly; other tiles are static thumbnails with orange grout, no mini Clawds
bar 5       the click: tiles turn orange (one monotonic step), both arms up, poster hold -> loop
Every visual beat event (cut, pose snap) lands on the same frame: the beat frame - 1.
usage: python3 render3.py <out.mp4> [--palette hue|muted|mono] [--song KEY] [--shades]
"""
import math, os, argparse, subprocess
import numpy as np
from PIL import Image, ImageDraw
import clawd as C
import bgs
from render import Anim, BG0

SCHED3 = [(1, 'typo'), (2, 'handheld'), (4, 'vending'), (6, 'chalkboard'), (8, 'dna'), (10, 'atom'),
          (12, 'chart'), (13, 'space'), (14, 'mars'), (15, 'galaxy')]
TOTAL = 24          # beats
PULL0, PULL1 = 16, 20
CLICK = 20
U0, U1, GIANT = 48, 24, 48      # px per art pixel at 1080: start, end of montage, poster
HERO = [(r, c) for r in range(4, 8) for c in range(4, 8)]     # the 4x4 belly block around the body centre
RAMP_IN, RAMP_OUT = 0.6, 0.4    # s, trapezoid velocity ramps for the pull-back
OTHER = ['datacenter', 'golden_gate', 'terminal']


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
        self._thumbs = {}
        self._poster = None

    # ------------------------------------------------------------ timing
    def bv(self, f):
        """visual beat: events drawn one frame before the audio beat"""
        return (f + 1) / self.fpb

    def unit(self, b):
        x = min(max(b / PULL0, 0.0), 1.0)
        return self.k * U0 * (U1 / U0) ** x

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
        if b >= CLICK:
            rows, anc, ex = C.front('raise', 'raise', 'stand', e)
            return rows, anc, ex, 0.0
        if k % 4 == 0 and fr < 0.25 and b < PULL0:      # bar downbeat: both arms up, 1:1 with the 'bli-blip'
            rows, anc, ex = C.front('raise', 'raise', 'stand', e)
            return rows, anc, ex, -0.6 * math.sin(math.pi * fr / 0.25)
        flip = k % 2
        al, ar = ('up', 'down') if flip == 0 else ('down', 'up')
        if 12 <= b < PULL0:                             # peak: double time, arms swap every 8th, hop every beat
            h = int(b * 2)
            al, ar = ('up', 'down') if h % 2 == 0 else ('down', 'up')
            legs = 'tap_a' if h % 2 == 0 else 'tap_b'
            rows, anc, ex = C.front(al, ar, legs, e)
            return rows, anc, ex, -1.2 * math.sin(math.pi * min(fr / 0.4, 1.0))
        if 2 <= b < 3.5:                                # 4-leg tap in 8ths at full size (bar 0)
            legs = 'tap_a' if int(b * 2) % 2 == 0 else 'tap_b'
            rows, anc, ex = C.front(al, ar, legs, e)
            return rows, anc, ex, 0.0
        legs = 'stand' if fr < 0.5 else 'squat'
        if b >= PULL0:
            legs = 'stand'
        rows, anc, ex = C.front(al, ar, legs, e)
        dy = -0.7 * (1 - min(fr * 2, 1)) ** 2 if fr < 0.5 else 0.0
        return rows, anc, ex, dy

    # ------------------------------------------------------------ montage frame
    def bg(self, name, ts):
        im = (bgs.SCENES.get(name) or bgs.SCENES['terminal'])(ts)
        try:
            im = bgs.palette(im, self.pal, name)
        except TypeError:
            im = bgs.palette(im, 'muted' if self.pal == 'hue' else self.pal)
        return im

    def core(self, b, freeze_bg=None):
        s = self.size
        sc = self.scene(b)
        if sc is None:
            img = Image.new('RGBA', (s, s), BG0 + (255,))
        else:
            name, _, st = sc
            bt = b if freeze_bg is None else min(b, freeze_bg)
            ts = (bt - st) * self.spb + 0.3
            img = self.bg(name, ts).resize((s, s), Image.NEAREST).convert('RGBA')
        unit = self.unit(b)
        rows, anc, ex, dy = self.pose(b)
        if sc is not None:
            img = self.calm_behind(img, rows, anc, dy, unit)
        self.draw_clawd(img, b, unit, shadow=sc is not None)
        return img

    def calm_behind(self, img, rows, anc, dy, unit):
        """critique 21: no backdrop detail brighter than Y 0.10 within 1 unit of Clawd's silhouette"""
        s = self.size
        m = Image.new('L', (s, s), 0)
        d = ImageDraw.Draw(m)
        x0 = s / 2 - 6 * unit
        y0 = s / 2 + 4 * unit - anc * unit + dy * unit
        for r, line in enumerate(rows):
            for c, ch in enumerate(line):
                if ch != '.':
                    d.rectangle([x0 + (c - 1) * unit, y0 + (r - 1) * unit, x0 + (c + 2) * unit, y0 + (r + 2) * unit], fill=255)
        mask = np.asarray(m) > 0
        arr = np.asarray(img.convert('RGB')).astype(np.float64)
        lin, Y = rel_lum(arr)
        hot = mask & (Y > 0.10)
        if hot.any():
            lin[hot] *= (0.10 / Y[hot])[:, None]
            c = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
            arr[hot] = np.clip(c[hot] * 255, 0, 255)
            img = Image.fromarray(arr.astype(np.uint8)).convert('RGBA')
        return img

    # ------------------------------------------------------------ mosaic
    def thumb(self, name, px):
        key = (name, px)
        if key not in self._thumbs:
            base = self._thumbs.get((name, 0))
            if base is None:
                base = self.bg(name, 0.9).resize((360, 360), Image.NEAREST).convert('RGB')
                self._thumbs[(name, 0)] = base
            self._thumbs[key] = base.resize((px, px), Image.BOX if px < 360 else Image.NEAREST)
        return self._thumbs[key]

    def tile_names(self, rows):
        recent = [n for _, n in reversed(SCHED3[:-1])] + OTHER
        cells = [(r, c) for r, line in enumerate(rows) for c, ch in enumerate(line) if ch == 'O' and (r, c) not in HERO]
        cells.sort(key=lambda rc: (abs(rc[0] + 0.5 - 6) + abs(rc[1] + 0.5 - 6), rc))  # nearest the hero first
        return {rc: recent[i % len(recent)] for i, rc in enumerate(cells)}

    def mosaic(self, b, cell, grout, duo, rows, hero_img, ss=2):
        """giant Clawd whose art pixels are achievement tiles; the hero 4x4 block is centred on the frame"""
        s = self.size * ss
        cell *= ss; grout *= ss
        img = Image.new('RGB', (s, s), BG0)
        d = ImageDraw.Draw(img)
        ox = s / 2 - 6 * cell
        oy = s / 2 - 6 * cell
        names = self.tile_names(rows)
        # grout = the giant's orange body showing between tiles
        for r, line in enumerate(rows):
            for c, ch in enumerate(line):
                if ch == '.':
                    continue
                x, y = ox + c * cell, oy + r * cell
                if x > s or y > s or x + cell < 0 or y + cell < 0:
                    continue
                d.rectangle([round(x), round(y), round(x + cell) - 1, round(y + cell) - 1],
                            fill=C.EYE if ch == 'K' else C.ORANGE)
        g2 = grout / 2
        for (r, c), name in names.items():
            x, y = ox + c * cell + g2, oy + r * cell + g2
            w = cell - grout
            if x > s or y > s or x + w < 0 or y + w < 0 or w < 1:
                continue
            x0, y0, x1, y1 = round(x), round(y), round(x + w), round(y + w)
            if x1 - x0 < 1:
                continue
            tl = self.thumb(name, x1 - x0)
            if duo:
                tl = self.duotone(tl)
            img.paste(tl, (x0, y0))
        hx, hy = ox + 4 * cell + g2, oy + 4 * cell + g2
        hw = 4 * cell - grout
        hx0, hy0, hx1, hy1 = round(hx), round(hy), round(hx + hw), round(hy + hw)
        h = hero_img.convert('RGB')
        h = h.resize((hx1 - hx0, hy1 - hy0), Image.BOX if hx1 - hx0 < h.width else Image.NEAREST)
        if duo:
            h = self.duotone(h)
        img.paste(h, (hx0, hy0))
        return img.resize((self.size, self.size), Image.BOX).convert('RGBA') if ss > 1 else img.convert('RGBA')

    @staticmethod
    def duotone(tl):
        arr = np.asarray(tl.convert('RGB')).astype(np.float32) / 255
        L = (arr * [0.3, 0.59, 0.11]).sum(2, keepdims=True)
        tex = np.clip(np.array(C.ORANGE, np.float32) / 255 * (0.78 + 0.6 * L), 0, 1)
        return Image.fromarray((tex * 255).astype(np.uint8))

    def pull_state(self, b):
        """returns cell px (1080 scale), grout px, progress"""
        T = (PULL1 - PULL0) * self.spb
        p = trapezoid((b - PULL0) * self.spb, T, RAMP_IN, RAMP_OUT)
        c0, c1 = self.size / 4, self.k * GIANT
        cell = c0 * (c1 / c0) ** p
        grout = 0.125 * cell * min(1.0, p / 0.15)
        return cell, grout, p

    def poster(self):
        if self._poster is None:
            rows, _, _ = C.front('raise', 'raise', 'stand', 'open')
            hero = self.core(PULL1 - 1e-6, freeze_bg=PULL0)
            self._poster = self.mosaic(CLICK, self.k * GIANT, self.k * GIANT * 0.125, True, rows, hero)
        return self._poster

    # ------------------------------------------------------------ frames
    def frame_at(self, f):
        if f == 0:
            return self.poster()
        b = self.bv(f)
        if b < PULL0:
            return self.core(b)
        if b >= CLICK:
            return self.poster()
        return self.pull_frame(b)

    def pull_frame(self, b):
        rows, _, _ = C.front()
        cell, grout, p = self.pull_state(b)
        # edge speed (px/frame at the frame edge) decides the 180-degree shutter blur
        c2, _, _ = self.pull_state(b + 1 / self.fpb)
        edge = (self.size / 2) * abs(math.log(cell / c2))
        if edge <= 15 * self.k:
            return self.mosaic(b, cell, grout, False, rows, self.core(b, freeze_bg=PULL0))
        acc = None
        for i in range(4):
            bb = b + ((i + 0.5) / 4 * 0.5 - 0.25) / self.fpb
            c_, g_, _ = self.pull_state(bb)
            im = np.asarray(self.mosaic(bb, c_, g_, False, rows, self.core(b, freeze_bg=PULL0)).convert('RGB')).astype(np.float32)
            acc = im if acc is None else acc + im
        return Image.fromarray((acc / 4 + 0.5).astype(np.uint8)).convert('RGBA')

    def render(self, out, audio_path):
        n = int(round(self.dur * self.fps))
        cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', f'{self.size}x{self.size}', '-r', str(self.fps), '-i', '-', '-i', audio_path,
               '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p',
               '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '10', '-tune', 'animation',
               '-g', '60', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
               '-color_range', 'tv', '-c:a', 'aac', '-profile:a', 'aac_low', '-ar', '48000', '-b:a', '256k',
               '-t', f'{self.dur:.3f}', '-movflags', '+faststart', out]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        first = last = None
        for i in range(n):
            fr = self.frame_at(i).convert('RGB')
            if i == 0:
                first = fr.tobytes()
            last = fr.tobytes()
            p.stdin.write(fr.tobytes())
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
