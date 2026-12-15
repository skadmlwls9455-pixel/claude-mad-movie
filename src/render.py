"""Animatic renderer: beat-synced Clawd hype meme drafts.

Concept A (user's): Clawd dances dead-centre, 'achievement' backdrops hard-cut on the
beat, Clawd slowly zooms out around the frame centre (one continuous exponential zoom,
no other camera moves). Three endings to compare:
  swarm    - Clawd multiplies into an in-sync army (subagents joke)
  mosaic   - zoom-out reveals a giant Clawd whose pixels are all the achievement tiles
  terminal - zoom-out reveals it all ran inside a Claude Code-style terminal + prompt slot

usage: python3 render.py <song_key> <ending> <out.mp4> [--label] [--fps 30] [--size 1080]
"""
import sys, math, subprocess, os, argparse
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import clawd as C
import bgs
import songs

HERE = os.path.dirname(os.path.abspath(__file__))
BG0 = (20, 20, 19)
F_BOLD = os.path.join(HERE, 'fonts', 'Galmuri11-Bold.ttf')
F_REG = os.path.join(HERE, 'fonts', 'Galmuri11.ttf')

SCHEDULE = [  # (start_beat, scene, label)  -- drop = beats 4..20
    (4, 'space', 'SPACE'), (6, 'terminal', 'CODE'), (8, 'mars', 'MARS'), (10, 'dna', 'BIO'),
    (12, 'chalkboard', 'MATH'), (13, 'golden_gate', 'GOLDEN GATE'), (14, 'vending', 'VEND'),
    (15, 'handheld', 'PLAYS'), (16, 'galaxy', 'GALAXY'), (17, 'atom', 'PHYSICS'),
    (18, 'datacenter', 'COMPUTE'), (19, 'chart', 'SOTA'),
]
TILE_SCENES = ['space', 'terminal', 'mars', 'dna', 'chalkboard', 'golden_gate', 'vending',
               'handheld', 'galaxy', 'atom', 'datacenter', 'chart']


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def pix_text(img, text, cy, scale=6, font=F_BOLD, size=12, fill=C.IVORY, shadow=True, cx=None):
    """crisp pixel text: render at logical res, nearest-upscale, paste centred"""
    scale = max(1, int(scale))          # small preview sizes (size < 180) would round this to 0
    f = ImageFont.truetype(font, size)
    l, t, r, b = f.getbbox(text)
    w, h = r - l + 2, b - t + 2
    small = Image.new('RGBA', (w + 2, h + 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(small)
    if shadow:
        d.text((1 - l + 1, 1 - t + 1), text, font=f, fill=(0, 0, 0, 200))
    d.text((1 - l, 1 - t), text, font=f, fill=fill + (255,))
    big = small.resize((small.width * scale, small.height * scale), Image.NEAREST)
    x = int((img.width if cx is None else cx * 2) / 2 - big.width / 2)
    img.alpha_composite(big, (max(0, x), int(cy - big.height / 2)))


class Anim:
    def __init__(self, song_key, ending='swarm', size=1080, fps=30, label=False, slot_text=None, mono=False, notext=False):
        self.S, _ = songs.SONGS[song_key]()
        self.bpm = self.S.bpm
        self.spb = 60 / self.bpm
        self.size, self.fps, self.ending, self.label = size, fps, ending, label
        self.total_beats = 24
        self.dur = self.total_beats * self.spb + 0.6
        self.px = size / 180            # backdrop pixel size
        self.u0, self.u1 = size * 0.050, size * 0.0195   # Clawd unit: 54px -> 21px at 1080
        self.slot_text = slot_text
        self.mono = mono
        self.notext = notext

    # ------------------------------------------------------------ choreography
    def pose(self, b):
        """returns rows, anchor, extras, dy_units"""
        if b < 4:   # intro: Clawd 'plays' the motif with its arms
            notes = getattr(self.S, 'intro_hits', None)
            if notes:   # song-defined hook hits: alternate arms, both up on the pickup, crouch on the last
                seq = [('up', 'mid') if i % 2 == 0 else ('mid', 'up') for i in range(len(notes) - 2)]
                seq += [('up', 'up'), ('low', 'low')]
            else:
                notes = [0, .75, 1, 1.75, 2.5, 2.75, 3, 3.5]
                seq = [('up', 'mid'), ('mid', 'up'), ('up', 'up'), ('up', 'mid'), ('mid', 'up'), ('up', 'mid'),
                       ('low', 'low'), ('low', 'low')]
            i = max([k for k, n in enumerate(notes) if n <= b] or [0])
            al, ar = seq[i]
            legs = 'squat' if b >= 3.5 else 'stand'
            eyes = 'open'
            if b < 0.12:
                eyes = 'closed'
            if 1.9 < b < 2.5:
                eyes = 'look_l'
            if 2.5 <= b < 3.0:
                eyes = 'look_r'
            hop = -0.5 if (b < 0.12 or 0.12 <= b < 0.24) and b > 0.05 else 0.0
            rows, anc, ex = C.front(al, ar, legs, eyes)
            # shades falling in on the last half-beat, landing exactly on the drop
            if b >= 3.5:
                fall = ease_out((b - 3.5) / 0.5)
                ex = ex + C.shades_rects(3, dy=-9 * (1 - fall))
            return rows, anc, ex, hop
        if b < 20:  # drop dance
            k = int(math.floor(b)); fr = b - k
            phrase_end = (k in (11, 19))
            if phrase_end:              # spin over one beat
                frames = C.spin_frames()
                idx = min(5, int(fr * 6))
                rows, anc, ex = frames[(idx + 1) % 6] if idx < 5 else frames[0]
                if idx == 5 or idx == 0:
                    ex = C.shades_rects(3)
                return rows, anc, ex, -0.4 * math.sin(math.pi * fr)
            fast = k >= 12
            sub = int(fr * (2 if not fast else 4))
            flip = (k * (2 if not fast else 4) + sub) % 2
            al, ar = ('up', 'down') if flip == 0 else ('down', 'up')
            legs = 'stand' if fr < 0.5 else 'squat'
            if fast and fr >= 0.5:
                legs = 'step_l' if flip else 'step_r'
            rows, anc, ex = C.front(al, ar, legs, 'shades')
            dy = -0.7 * (1 - min(fr * 2, 1)) ** 2 if fr < 0.5 else 0.0
            return rows, anc, ex, dy
        # tag: victory pose
        rows, anc, ex = C.front('raise', 'raise', 'splay', 'shades')
        return rows, anc, ex, (-0.5 if (b - 20) % 1 < 0.15 else 0.0)

    def unit(self, b):
        x = min(max(b / 20.0, 0), 1)
        return self.u0 * (self.u1 / self.u0) ** x

    def scene(self, b):
        cur = None
        for st, name, lab in SCHEDULE:
            if b >= st:
                cur = (name, lab, st)
        return cur

    # ------------------------------------------------------------ layers
    def backdrop(self, b, t):
        sc = self.scene(b)
        if sc is None:
            return Image.new('RGBA', (self.size, self.size), BG0 + (255,)), None
        name, lab, st = sc
        return bgs.render(name, t - st * self.spb + 0.3, self.size, self.mono).convert('RGBA'), lab

    def draw_clawd(self, img, b, unit, cx=None, cy=None, shadow=True):
        rows, anc, ex, dy = self.pose(b)
        cx = self.size / 2 if cx is None else cx
        cy = self.size / 2 if cy is None else cy
        feet_y = cy + 4 * unit             # body centred on frame centre
        if shadow:
            sh = Image.new('RGBA', img.size, (0, 0, 0, 0))
            ImageDraw.Draw(sh).rectangle([cx - 4.5 * unit, feet_y + 0.1 * unit, cx + 4.5 * unit, feet_y + 0.6 * unit],
                                         fill=(0, 0, 0, 110))
            img.alpha_composite(sh)
        C.draw_sprite(img, rows, anc, cx, feet_y, unit, outline=0.18, dy_units=dy, extras=ex)

    def frame_core(self, t):
        b = t / self.spb
        img, lab = self.backdrop(b, t)
        self.draw_clawd(img, b, self.unit(b), shadow=b >= 4)
        if self.label and lab:
            pix_text(img, lab, self.size * 0.9, scale=int(self.px * 0.8), size=12)
        return img

    # ------------------------------------------------------------ endings
    def frame(self, t):
        b = t / self.spb
        if b < 20:
            return self.frame_core(t)
        return getattr(self, 'end_' + self.ending)(t, b)

    def end_swarm(self, t, b):
        img = Image.new('RGBA', (self.size, self.size), BG0 + (255,))
        e = b - 20
        n = 1 if e < 0.5 else (3 if e < 1 else (5 if e < 2 else 7))
        unit = self.u1 * (1.0 if n == 1 else 3.2 / n)
        gap = 15 * unit
        for i in range(n):
            for j in range(n):
                cx = self.size / 2 + (i - (n - 1) / 2) * gap
                cy = self.size * 0.46 + (j - (n - 1) / 2) * gap * 0.8
                self.draw_clawd(img, b, unit, cx, cy, shadow=False)
        if e >= 2 and not self.notext:
            pix_text(img, self.slot_text or "WE'RE SO BACK", self.size * 0.88, scale=int(self.px), size=12)
        return img

    def end_terminal(self, t, b):
        e = b - 20
        k = ease_out(e / 0.75)
        # keep the last scene alive inside the window
        core = Image.new('RGBA', (self.size, self.size), (0, 0, 0, 255))
        bg = bgs.render('chart', t - 19 * self.spb + 0.3, self.size, self.mono).convert('RGBA')
        core.alpha_composite(bg)
        self.draw_clawd(core, b, self.u1 * 1.6)
        s = self.size
        # window rect interpolates from full frame to its final place
        fx0, fy0, fx1, fy1 = 0.10 * s, 0.13 * s, 0.90 * s, 0.70 * s
        x0, y0 = fx0 * k, fy0 * k
        x1, y1 = s - (s - fx1) * k, s - (s - fy1) * k
        img = Image.new('RGBA', (s, s), BG0 + (255,))
        d = ImageDraw.Draw(img)
        bar = int(0.045 * s * k)
        d.rectangle([x0 - 6, y0 - bar - 6, x1 + 6, y1 + 6], fill=(46, 46, 44), outline=(90, 90, 86), width=3)
        for i, c in enumerate(((217, 119, 87), (200, 180, 110), (110, 170, 120))):
            if k > 0.3:
                d.rectangle([x0 + 10 + i * 34 * k, y0 - bar + 8 * k, x0 + 10 + i * 34 * k + 20 * k, y0 - bar + 28 * k], fill=c)
        w, h = int(x1 - x0), int(y1 - y0)
        img.alpha_composite(core.resize((w, h), Image.BOX), (int(x0), int(y0)))
        if k > 0.95:
            txt = self.slot_text or '> 다음은 뭘 고쳐볼까요?'
            cur = '█' if int(t * 2.5) % 2 else ' '
            pix_text(img, txt + cur, s * 0.82, scale=int(self.px * 0.9), size=12, font=F_REG, shadow=False,
                     fill=(240, 238, 230))
            pix_text(img, 'claude', s * 0.13 - bar / 2 - 3, scale=int(self.px * 0.6), size=9, font=F_REG,
                     shadow=False, fill=(150, 150, 146))
        return img

    def _tile(self, name, t, px, b, with_clawd=True):
        bg = bgs.SCENES[name](t)
        bg = bgs.palette(bg, self.mono).convert('RGBA')
        if with_clawd:
            big = bg.resize((360, 360), Image.NEAREST)
            self.draw_clawd(big, b, self.u1 * 360 / self.size, cx=180, cy=180, shadow=True)
            bg = big
        return bg.resize((px, px), Image.BOX if px < bg.width else Image.NEAREST)

    def end_mosaic(self, t, b):
        """zoom out: the last frame becomes one 'pixel' of a giant Clawd made of achievement tiles"""
        s = self.size
        e = b - 20
        x = min(max(e / 1.5, 0.0), 1.0)
        z = 0.5 - 0.5 * math.cos(math.pi * x)               # ease-in-out over 1.5 beats (in log-zoom space)
        G = 15 * s / 180 / 1.25                              # final tile size (px) ~ 72
        tile = s * (G / s) ** z                              # exponential zoom
        rows, anc, _ = C.front()
        H = len(rows); W = 12
        # centre tile = the eye-row pixel left of centre is replaced by the hero frame
        hero_r, hero_c = 4, 5
        img = Image.new('RGBA', (s, s), BG0 + (255,))
        ox = s / 2 - (hero_c + 0.5) * tile
        oy = s / 2 - (hero_r + 0.5) * tile
        if z >= 1.0:
            gw, gh = W * tile, H * tile
            ox = s / 2 - gw / 2; oy = s / 2 - gh / 2 - 0.4 * tile
            if (e - 1.5) % 1 < 0.15:
                oy -= tile * 0.35
        ti = 0
        tpx = max(2, int(math.ceil(tile)))
        for r, line in enumerate(rows):
            for c, ch in enumerate(line):
                if ch == '.':
                    continue
                x, y = ox + c * tile, oy + r * tile
                if x > s or y > s or x + tile < 0 or y + tile < 0:
                    ti += 1
                    continue
                if ch == 'K':
                    ImageDraw.Draw(img).rectangle([x, y, x + tile, y + tile], fill=C.EYE)
                    continue
                name = TILE_SCENES[(ti * 5) % len(TILE_SCENES)]
                if (r, c) == (hero_r, hero_c):
                    name = 'chart'
                tl = self._tile(name, t + ti * 0.13, tpx, b, with_clawd=True)
                # as the camera pulls back, each tile turns into an orange 'pixel' (scene still visible as texture)
                if z > 0:
                    arr = np.asarray(tl.convert('RGB')).astype(np.float32) / 255
                    L = (arr * [0.3, 0.59, 0.11]).sum(2, keepdims=True)
                    tex = np.clip(np.array(C.ORANGE, np.float32) / 255 * (0.78 + 0.6 * L), 0, 1)
                    mixed = arr * (1 - z) + tex * z
                    tl = Image.fromarray((mixed * 255).astype(np.uint8)).convert('RGBA')
                if z > 0.5 and tpx > 6:   # 1px grid seam keeps the 'made of tiles' read
                    ImageDraw.Draw(tl).rectangle([0, 0, tpx - 1, tpx - 1], outline=(176, 92, 66, 255))
                img.alpha_composite(tl, (int(x), int(y)))
                ti += 1
        if z >= 1.0 and e >= 1.9 and not self.notext:
            pix_text(img, self.slot_text or 'EVERY PIXEL SHIPPED', s * 0.88, scale=int(self.px * 0.9), size=12)
        return img

    # ------------------------------------------------------------ output
    def render(self, out, audio_path):
        n = int(self.dur * self.fps)
        cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', f'{self.size}x{self.size}', '-r', str(self.fps), '-i', '-', '-i', audio_path,
               # BT.709 matrix + tags: ffmpeg's default (untagged BT.601) shifts #D97757 to ~(225,127,83)
               '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p',
               '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '10', '-tune', 'animation',
               '-g', '60', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
               # ffmpeg 8/9 no longer passes -color_primaries/-color_trc to libx264 (the mp4 then has
               # colour_space=bt709 but primaries/transfer=unknown, which players and X may guess at),
               # so the x264 side gets them explicitly as well
               '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709',
               '-color_range', 'tv', '-c:a', 'aac', '-profile:a', 'aac_low', '-ar', '48000', '-b:a', '256k',
               '-shortest', '-movflags', '+faststart', out]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(n):
            p.stdin.write(self.frame(i / self.fps).convert('RGB').tobytes())
        p.stdin.close(); p.wait()
        return n


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('song'); ap.add_argument('ending'); ap.add_argument('out')
    ap.add_argument('--label', action='store_true'); ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--size', type=int, default=1080); ap.add_argument('--audio')
    ap.add_argument('--slot'); ap.add_argument('--mono', action='store_true'); ap.add_argument('--notext', action='store_true')
    a = ap.parse_args()
    A = Anim(a.song, a.ending, a.size, a.fps, a.label, a.slot, a.mono, a.notext)
    audio = a.audio or os.path.join(HERE, '..', 'drafts', 'bgm', a.song + '.mp3')
    n = A.render(a.out, audio)
    print('frames', n)
