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


def emoji_tap(path, bpm=120):
    """signature '4-leg tap' (critique 20 M5: 16ths were too small to see at 32 px):
    legs alternate every 8th, the whole body bobs on each beat, arms swap on each beat"""
    seq = []
    for st in range(8):
        legs = 'tap_a' if st % 2 == 0 else 'tap_b'
        al, ar = ('up', 'down') if (st // 2) % 2 == 0 else ('down', 'up')
        r, a, e = C.front(al, ar, legs, 'open'); seq.append((r, a, e, -0.5 if st % 2 == 0 else 0.0))
    frames = [frame(*s) for s in seq]
    save_gif(frames, path, int(round(60000 / bpm / 2)))


def emoji_ship(path, bpm=120):
    """one bar of the video's signature: both-arms-up snap on the downbeat (the 'bli-blip'),
    then the tap-and-swap groove, and a crouch that winds up the next snap"""
    seq = []
    r, a, e = C.front('raise', 'raise', 'stand', 'open'); seq.append((r, a, e, -0.8))
    r, a, e = C.front('raise', 'raise', 'stand', 'open'); seq.append((r, a, e, 0.0))
    for st in range(2, 6):
        al, ar = ('up', 'down') if (st // 2) % 2 == 1 else ('down', 'up')
        r, a, e = C.front(al, ar, 'tap_a' if st % 2 == 0 else 'tap_b', 'open')
        seq.append((r, a, e, -0.4 if st % 2 == 0 else 0.0))
    r, a, e = C.front('up', 'down', 'stand', 'open'); seq.append((r, a, e, 0.0))
    r, a, e = C.front('low', 'low', 'squat', 'open'); seq.append((r, a, e, 0.0))
    frames = [frame(*s) for s in seq]
    save_gif(frames, path, int(round(60000 / bpm / 2)))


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
    emoji_ship(os.path.join(OUT, 'clawd-ship-128.gif'))
    sticker(os.path.join(OUT, 'clawd-victory-sticker.png'))
    print('ok')
