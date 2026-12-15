#!/usr/bin/env python3
"""Verification for the B-prime animatic pipeline: backdrops, mosaic tiles, render, QC.

usage: python3 verify.py [--video PATH] [--out DIR] [--quick] [--skip-render] [--bpm 120]

Checks, in order:
  1. backdrops   every scene in bgs.SCENES renders at 180x180 for several times, and the 'hue'
                 grade keeps the documented luminance bands: frame mean Y <= 0.10, some bright
                 area (>= 0.22) to look at, and every key-text line at >= 4.5:1 against its field.
  2. tiles       every mosaic icon (plus the unknown-name fallback) renders at 12/24/48/96 px,
                 carries its scene accent colour and the scene's dark swatch.
  3. frames      Anim3 frames 0/1/225/285/299/359 are 1080x1080, not blank, and the poster frames
                 (0, 344..359) are pixel-identical so the loop is seamless.
  4. render      (unless --video / --skip-render) render3.py writes out/B_prime_hue.mp4.
  5. format      ffprobe: 1080x1080, 30 fps, h264 yuv420p, bt709 matrix/primaries/transfer, tv
                 range, 12.00 s, AAC 48 kHz audio.
  6. qc          qc.py runs end to end on the video and writes qc.md, phone.png, crop169.png,
                 thumb64.png, seam.png; the format, flashcheck and loop-seam gates must pass.
                 The creative gates are printed, not enforced (they are review decisions).

Exit code 0 when every check passes, 1 otherwise.  Prints one line per check.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bgs                                                            # noqa: E402
import clawd as C                                                     # noqa: E402
import render3                                                        # noqa: E402

REQUIRED_GATES = ('format 1080x1080', 'flashcheck pass', 'loop seam: last frame')
TIMES = (0.0, 0.5, 1.2, 2.7)


def _lum(rgb):
    c = np.asarray(rgb, np.float64) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return lin[..., 0] * 0.2126 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.0722


def _contrast(y1, y2):
    hi, lo = max(y1, y2), min(y1, y2)
    return (hi + 0.05) / (lo + 0.05)


class Checks:
    def __init__(self):
        self.failed = []
        self.passed = 0

    def check(self, ok, name, detail=''):
        if ok:
            self.passed += 1
            print(f'  PASS  {name}' + (f' - {detail}' if detail else ''))
        else:
            self.failed.append(name)
            print(f'  FAIL  {name}' + (f' - {detail}' if detail else ''))
        return ok


def step_scenes(chk):
    print('[1] backdrops')
    backdrops = set(bgs.ORDER_BPRIME)
    for name, fn in bgs.SCENES.items():
        worst_mean, worst_hi, ok_size = 0.0, 1.0, True
        for t in TIMES:
            im = fn(t)
            ok_size &= im.size == (180, 180)
            g = bgs.palette(im, 'hue', name).convert('RGB')
            Y = _lum(g)
            worst_mean = max(worst_mean, float(Y.mean()))
            worst_hi = min(worst_hi, float(np.percentile(Y, 99.9)))
        chk.check(ok_size, f'{name}: renders 180x180 at t={TIMES}')
        chk.check(worst_mean <= 0.10, f'{name}: frame mean Y <= 0.10 (dark field)', f'{worst_mean:.3f}')
        if name in backdrops:      # the legibility rule is for scenes used behind Clawd, not tiles
            chk.check(worst_hi >= 0.22, f'{name}: bright line art / key object (p99.9 Y >= 0.22)', f'{worst_hi:.3f}')
    # layout rule: the bright identifying object never sits behind Clawd (CLAWD_BOX)
    for name, box in bgs.CLAWD_BOX.items():
        g = bgs.palette(bgs.SCENES[name](0.9), 'hue', name).convert('RGB')
        hi = _lum(g) >= 0.22
        x0, y0, x1, y1 = box
        m = np.zeros_like(hi)
        m[max(y0, 0):y1, max(x0, 0):x1] = True
        share = float((hi & m).sum()) / max(int(hi.sum()), 1)
        chk.check(share <= 0.02, f'{name}: bright object stays out of Clawd\'s box', f'{100 * share:.1f}% inside')
    # key text legibility in the 'hue' grade: p95 vs p5 handles light-on-dark and dark-on-light
    for name, lines in bgs.KEY_TEXT.items():
        g = bgs.palette(bgs.SCENES[name](0.9), 'hue', name).convert('RGB')
        Y = _lum(g)
        worst = 99.0
        for label, (x, y, s, font) in lines.items():
            bb = font.getbbox(s)
            x1, y1 = max(int(x + bb[0]) - 1, 0), max(int(y + bb[1]) - 1, 0)
            x2, y2 = min(int(x + bb[2]) + 1, 180), min(int(y + bb[3]) + 1, 180)
            patch = Y[y1:y2, x1:x2]
            if patch.size == 0:
                continue
            worst = min(worst, _contrast(float(np.percentile(patch, 95)), float(np.percentile(patch, 5))))
        chk.check(worst >= 4.5, f'{name}: key text contrast >= 4.5:1', f'min {worst:.2f}:1')


def step_tiles(chk):
    print('[2] mosaic tiles')
    names = list(bgs.ICONS) + ['no_such_scene']
    for name in names:
        ok, detail = True, []
        for px in (12, 24, 48, 96):
            t = bgs.tile(name, px)
            if t.size != (px, px):
                ok = False
                detail.append(f'{px}: size {t.size}')
                continue
            key = name if name in bgs.ICONS else 'terminal'
            spec = bgs.HUE[key]
            acc, swatch = np.array(spec['icon'], np.int16), np.array(spec['swatch'], np.int16)
            a = np.asarray(t.convert('RGB'), np.int16)
            has_acc = bool((np.abs(a - acc).max(-1) <= 1).any())
            has_sw = bool((np.abs(a - swatch).max(-1) <= 1).any())
            if not (has_acc and has_sw):
                ok = False
                detail.append(f'{px}: accent {has_acc} swatch {has_sw}')
        chk.check(ok, f'tile {name}: 12/24/48/96 px with accent + swatch', '; '.join(detail))


def step_frames(chk, out):
    print('[3] Anim3 frames')
    A = render3.Anim3('A3_chipfunk_loop6_120', 'hue', False)
    ims = {}
    ok_size = ok_blank = True
    for f in (0, 1, 225, 285, 299, 359):
        im = A.frame_at(f).convert('RGB')
        ims[f] = np.asarray(im)
        ok_size &= im.size == (1080, 1080)
        ok_blank &= bool(ims[f].std() > 5 and ims[f].mean() > 3)
    chk.check(ok_size, 'frames 0/1/225/285/299/359 are 1080x1080')
    chk.check(ok_blank, 'no blank or black frame', 'std > 5, mean > 3')
    same = all(np.array_equal(ims[0], np.asarray(A.frame_at(f).convert('RGB'))) for f in (344, 350, 359))
    chk.check(same, 'poster frames 344..359 are pixel-identical to frame 0 (seamless loop)')
    os.makedirs(out, exist_ok=True)
    for f in (0, 1, 285):
        Image.fromarray(ims[f]).save(os.path.join(out, f'verify_f{f:03d}.png'))
    return A


def step_render(chk, out, video):
    print('[4] render')
    if video:
        chk.check(os.path.isfile(video), f'using existing video {video}')
        return video
    video = os.path.join(out, 'B_prime_hue.mp4')
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(HERE, 'render3.py'), video, '--palette', 'hue'],
                       capture_output=True, text=True)
    ok = r.returncode == 0 and os.path.isfile(video) and 'seam identical (RGB master): True' in r.stdout
    chk.check(ok, 'render3.py wrote the video', f'{time.time() - t0:.0f} s, {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]}')
    return video


def step_format(chk, video):
    print('[5] format')
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', video],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    v = next(s for s in j['streams'] if s['codec_type'] == 'video')
    a = next((s for s in j['streams'] if s['codec_type'] == 'audio'), None)
    dur = float(j['format']['duration'])
    chk.check((v['width'], v['height']) == (1080, 1080), 'video is 1080x1080', f"{v['width']}x{v['height']}")
    chk.check(v.get('avg_frame_rate') == '30/1', 'video is 30 fps', v.get('avg_frame_rate'))
    ok_tags = (v.get('color_space'), v.get('color_primaries'), v.get('color_transfer')) == ('bt709',) * 3
    chk.check(ok_tags, 'BT.709 matrix + primaries + transfer tags',
              f"{v.get('color_space')}/{v.get('color_primaries')}/{v.get('color_transfer')}/{v.get('color_range')}")
    chk.check(v.get('pix_fmt') == 'yuv420p' and v.get('codec_name') == 'h264', 'h264 yuv420p',
              f"{v.get('codec_name')} {v.get('pix_fmt')}")
    chk.check(abs(dur - 12.0) < 0.1, 'duration is 12.00 s', f'{dur:.2f}')
    ok_audio = bool(a and a.get('codec_name') == 'aac' and int(a.get('sample_rate', 0)) == 48000)
    chk.check(ok_audio, 'AAC 48 kHz audio', a.get('codec_name') + ' ' + str(a.get('sample_rate')) if a else 'none')


def step_qc(chk, video, out, bpm, quick):
    print('[6] qc.py end to end')
    qdir = os.path.join(out, 'qc')
    cmd = [sys.executable, os.path.join(HERE, 'qc.py'), video, '--bpm', str(bpm), '--out', qdir]
    if quick:
        cmd += ['--skip', 'flow']
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True)
    chk.check(r.returncode == 0, 'qc.py exits 0', f'{time.time() - t0:.0f} s')
    md_path = os.path.join(qdir, 'qc.md')
    chk.check(os.path.isfile(md_path), 'writes qc.md', md_path)
    for nm in ('phone.png', 'crop169.png', 'thumb64.png', 'seam.png'):
        chk.check(os.path.isfile(os.path.join(qdir, nm)) and os.path.getsize(os.path.join(qdir, nm)) > 1000,
                  f'writes {nm}')
    if not os.path.isfile(md_path):
        return
    md = open(md_path, encoding='utf-8').read()
    for gate in REQUIRED_GATES:
        row = next((ln for ln in md.splitlines() if ln.startswith('|') and gate in ln), None)
        chk.check(bool(row and '| PASS |' in row), f'gate passes: {gate}', (row or 'missing')[:120])
    fails = [ln.split('|')[1].strip() for ln in md.splitlines()
             if ln.startswith('|') and '**FAIL**' in ln]
    print(f'  ..    {len(md.splitlines())} lines of qc.md; '
          + (f'creative/log gates still failing ({len(fails)}): ' + '; '.join(fails) if fails else
             'all gates pass'))


def main(argv=None):
    ap = argparse.ArgumentParser(description='verify the B-prime render + QC pipeline')
    ap.add_argument('--video', help='existing mp4 to verify (default: render a new one)')
    ap.add_argument('--out', default=os.path.join(HERE, '..', 'drafts', 'qc'), help='output directory')
    ap.add_argument('--bpm', type=float, default=120)
    ap.add_argument('--quick', action='store_true', help='skip the optical-flow step of qc.py')
    ap.add_argument('--skip-render', action='store_true', help='skip the render+QC steps')
    a = ap.parse_args(argv)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    chk = Checks()
    step_scenes(chk)
    step_tiles(chk)
    step_frames(chk, out)
    if not a.skip_render:
        video = step_render(chk, out, a.video)
        if video and os.path.isfile(video):
            step_format(chk, video)
            step_qc(chk, video, out, a.bpm, a.quick)
    print(f'\n{chk.passed} checks passed'
          + (f', {len(chk.failed)} failed: ' + '; '.join(chk.failed) if chk.failed else ''))
    return 0 if not chk.failed else 1


if __name__ == '__main__':
    sys.exit(main())
