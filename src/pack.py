"""Release-pack drafts: 128px transparent emoji GIF + sticker PNG (same choreography as the video)."""
import os, sys
from PIL import Image
import clawd as C

OUT = sys.argv[1] if len(sys.argv) > 1 else '.'
os.makedirs(OUT, exist_ok=True)


def frame(rows, anc, ex, dy, size=128, unit=8.5, outline=0.0):
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    C.draw_sprite(im, rows, anc, size / 2, size * 0.5 + 4 * unit, unit, ss=1, outline=outline,
                  dy_units=dy, extras=ex)
    return im


def emoji_dance(path, bpm=130):
    seq = []
    for flip in (0, 1):
        al, ar = ('up', 'down') if flip == 0 else ('down', 'up')
        r, a, e = C.front(al, ar, 'stand', 'shades'); seq.append((r, a, e, -0.6))
        r, a, e = C.front(al, ar, 'squat', 'shades'); seq.append((r, a, e, 0.0))
    frames = [frame(*s) for s in seq]
    ms = int(60000 / bpm / 2)          # 8th notes
    save_gif(frames, path, ms)


def emoji_tap(path, bpm=122):
    """signature '4-leg tap': deadpan face and frozen body, legs alternate every 16th,
    claw pumps on the 3-3-4-3-3 accents (steps 3, 6, 10, 13)"""
    seq = []
    for st in range(16):
        legs = 'tap_a' if st % 2 == 0 else 'tap_b'
        al = ar = 'mid'
        if st in (3, 6, 10, 13):
            al, ar = ('up', 'mid') if st in (3, 10) else ('mid', 'up')
        r, a, e = C.front(al, ar, legs, 'open'); seq.append((r, a, e, 0.0))
    frames = [frame(*s) for s in seq]
    save_gif(frames, path, int(round(60000 / bpm / 4)))


def emoji_spin(path):
    frames = []
    for r, a, e in C.spin_frames():
        frames.append(frame(r, a, e if e else [], 0.0))
    save_gif(frames, path, 80)


def save_gif(frames, path, ms):
    # binary alpha + shared palette keeps pixels crisp
    pal_frames = []
    for f in frames:
        alpha = f.getchannel('A').point(lambda v: 255 if v > 127 else 0)
        rgb = Image.new('RGB', f.size, (0, 255, 0)); rgb.paste(f, mask=alpha)
        p = rgb.quantize(colors=16, method=Image.Quantize.MEDIANCUT)
        # find the key colour index
        key = p.getpalette()
        idx = min(range(len(key) // 3), key=lambda i: abs(key[3 * i] - 0) + abs(key[3 * i + 1] - 255) + abs(key[3 * i + 2] - 0))
        p.info['transparency'] = idx
        pal_frames.append(p)
    pal_frames[0].save(path, save_all=True, append_images=pal_frames[1:], duration=ms, loop=0,
                       disposal=2, transparency=pal_frames[0].info['transparency'], optimize=False)


def sticker(path, size=512):
    r, a, e = C.front('raise', 'raise', 'stand', 'shades')
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    unit = size / 15
    C.draw_sprite(im, r, a, size / 2, size * 0.52 + 4 * unit, unit, outline=0.35, outline_col=C.IVORY, extras=e)
    im.save(path)


if __name__ == '__main__':
    emoji_dance(os.path.join(OUT, 'clawd-dance-128.gif'))
    emoji_spin(os.path.join(OUT, 'clawd-spin-128.gif'))
    emoji_tap(os.path.join(OUT, 'clawd-tap-128.gif'))
    sticker(os.path.join(OUT, 'clawd-victory-sticker.png'))
    print('ok')
