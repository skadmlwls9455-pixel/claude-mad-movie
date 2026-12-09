"""v2 animatic — Magnus-informed 8-bar structure, seamless loop.

bar 0      hook: Clawd on #141413, 'plays' the motif, shades drop onto the downbeat
bars 1-4   achievement backdrops, hard cut every 2 beats (1 frame early), slow zoom-out
bar 5      peak: cut every beat (the only 1-beat bar), double-time dance
bar 6      breakdown = calm: cuts stop, continuous zoom-out reveals the frame was one pixel
           of a giant Clawd made of every achievement
bar 7      the 'click' on the downbeat, poster hold, texture resolves to the clean icon
           -> last frame == first frame, so X's auto-loop is seamless
usage: python3 render2.py <out.mp4> [--mono | --muted] [--caption WORD] [--song KEY]
"""
import math, os, sys, argparse
import numpy as np
from PIL import Image, ImageDraw
import clawd as C
import bgs
from render import Anim, BG0, pix_text, TILE_SCENES

SCHED2 = [(4, 'space'), (6, 'terminal'), (8, 'mars'), (10, 'dna'), (12, 'chalkboard'), (14, 'golden_gate'),
          (16, 'vending'), (18, 'handheld'), (20, 'galaxy'), (21, 'atom'), (22, 'datacenter'), (23, 'chart')]


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * x)


class Anim2(Anim):
    def __init__(self, song_key='A2_chipfunk8_122', mono=False, caption=None, size=1080, fps=30):
        super().__init__(song_key, 'mosaic', size, fps, False, None, mono, True)
        self.total_beats = 32
        self.dur = self.total_beats * self.spb
        self.caption = caption
        self.early = 1.0 / fps / self.spb          # cut one frame early, in beats

    def unit(self, b):
        x = min(max(b / 24.0, 0), 1)
        return self.u0 * (0.5 ** x)        # 60% -> 30% of frame width over bars 0-5

    def scene(self, b):
        b = b + self.early
        cur = None
        for st, name in SCHED2:
            if b >= st:
                cur = (name, None, st)
        return cur

    def pose(self, b):
        if b < 20:
            return super().pose(b)
        if b < 24:                      # peak bar: double-time arms, step legs
            k = int(math.floor(b)); fr = b - k
            sub = int(fr * 4)
            flip = sub % 2
            al, ar = ('up', 'down') if flip == 0 else ('down', 'up')
            legs = ('step_l' if flip else 'step_r') if fr >= 0.5 else 'stand'
            rows, anc, ex = C.front(al, ar, legs, 'shades')
            dy = -0.7 * (1 - min(fr * 2, 1)) ** 2 if fr < 0.5 else 0.0
            return rows, anc, ex, dy
        if b < 25:
            rows, anc, ex = C.front('raise', 'raise', 'stand', 'shades')
            return rows, anc, ex, 0.0
        rows, anc, ex = C.front('mid', 'mid', 'stand', 'shades')
        return rows, anc, ex, 0.0

    # --------------------------------------------------------------- reveal + hold
    def frame(self, t):
        b = t / self.spb
        if b < 24:
            return self.frame_core(t)
        return self.mosaic2(t, b)

    def mosaic2(self, t, b):
        s = self.size
        u0 = self.u0
        rows, anc, _ = C.front()                         # the canonical icon (10 rows incl. 2 pad rows)
        z = smooth((b - 24) / 3.5)                        # zoom progress (log space), done at beat 27.5
        tile = s * (u0 / s) ** z
        hero_r, hero_c = 5, 6                             # a torso pixel near the centre
        # final layout: identical to the intro Clawd (body centred on frame centre)
        fin_ox = s / 2 - 6 * tile
        fin_oy = s / 2 - 4 * tile - 2 * tile
        # during the zoom, keep the hero tile filling the frame centre, blend toward final layout
        hero_ox = s / 2 - (hero_c + 0.5) * tile
        hero_oy = s / 2 - (hero_r + 0.5) * tile
        w = smooth((z - 0.6) / 0.4)
        ox = hero_ox * (1 - w) + fin_ox * w
        oy = hero_oy * (1 - w) + fin_oy * w
        # hold bar: hops on beats 28/29/30, then settle
        if b >= 28 and b < 31:
            fr = (b - 28) % 1
            if fr < 0.25:
                oy -= tile * 0.5 * math.sin(math.pi * fr / 0.25)
        # texture: scenes -> orange pixels (tint), then resolve to the clean icon (beats 30.5..31.5)
        tint = smooth((z - 0.3) / 0.7)
        clean = smooth((b - 30.5) / 1.0)
        img = Image.new('RGBA', (s, s), BG0 + (255,))
        d = ImageDraw.Draw(img)
        tpx = max(2, int(math.ceil(tile)))
        ti = 0
        for r, line in enumerate(rows):
            for c, ch in enumerate(line):
                if ch == '.':
                    continue
                x, y = ox + c * tile, oy + r * tile
                if x > s or y > s or x + tile < 0 or y + tile < 0:
                    ti += 1
                    continue
                if ch == 'K':
                    d.rectangle([x, y, x + tile - 1, y + tile - 1], fill=C.EYE)
                    continue
                if clean >= 1.0:
                    d.rectangle([x, y, x + tile - 1, y + tile - 1], fill=C.ORANGE)
                    continue
                name = 'chart' if (r, c) == (hero_r, hero_c) else TILE_SCENES[(ti * 5) % len(TILE_SCENES)]
                tl = self._tile(name, t + ti * 0.13, tpx, b, with_clawd=True)
                k = max(tint, clean)
                if k > 0:
                    arr = np.asarray(tl.convert('RGB')).astype(np.float32) / 255
                    L = (arr * [0.3, 0.59, 0.11]).sum(2, keepdims=True)
                    tex = np.clip(np.array(C.ORANGE, np.float32) / 255 * (0.78 + 0.6 * L * (1 - clean)), 0, 1)
                    tl = Image.fromarray(((arr * (1 - k) + tex * k) * 255).astype(np.uint8)).convert('RGBA')
                    if 0.4 < tint and clean < 0.5 and tpx > 6:
                        ImageDraw.Draw(tl).rectangle([0, 0, tpx - 1, tpx - 1], outline=(176, 92, 66, 255))
                img.alpha_composite(tl, (int(round(x)), int(round(y))))
                ti += 1
        if self.caption and 28 <= b < 30.5:
            pix_text(img, self.caption, s * 0.9, scale=int(self.px), size=12, fill=C.ORANGE)
        return img

    def _tile(self, name, t, px, b, with_clawd=True):
        bg = bgs.SCENES[name](t)
        bg = bgs.palette(bg, self.mono).convert('RGBA')
        big = bg.resize((360, 360), Image.NEAREST)
        # mini Clawd: same size relation as the last core frame so the hero tile matches it exactly
        self.draw_clawd(big, b, self.unit(24) * 360 / self.size, cx=180, cy=180, shadow=True)
        return big.resize((px, px), Image.BOX if px < 360 else Image.NEAREST)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('out'); ap.add_argument('--mono', action='store_true'); ap.add_argument('--muted', action='store_true')
    ap.add_argument('--caption')
    ap.add_argument('--song', default='A2_chipfunk8_122')
    a = ap.parse_args()
    A = Anim2(a.song, 'muted' if a.muted else a.mono, a.caption)
    here = os.path.dirname(os.path.abspath(__file__))
    n = A.render(a.out, os.path.join(here, '..', 'drafts', 'bgm', a.song + '.mp3'))
    print('frames', n)
