#!/usr/bin/env python3
"""WCAG 2.3.1 (Three Flashes or Below Threshold) check for a video file.

usage: python3 flashcheck.py VIDEO [--fps FPS] [--size 180] [--blocks 12] [--area 0.25] [--quiet]

Why this exists: qc.py used to call a flashcheck living on a scratchpad path
(/tmp/claude-0/.../research/exp05/flashcheck.py) that is not part of the repository, so the
flash gate could not run anywhere else.  This is a self-contained replacement that measures the
same thing with the same output lines qc.py parses:

    general: worst N transitions in 1 s (at T s)
    red:     worst N transitions in 1 s (at T s)

Method (general flash threshold, WCAG 2.3.1 / 2.3.1 General Flash and Red Flash Thresholds):
  * the frame is decoded to ``size`` x ``size`` RGB and converted to relative luminance
    Y = 0.2126 R + 0.7152 G + 0.0722 B on linearised sRGB;
  * the frame is split into ``blocks`` x ``blocks`` cells; a transition (frame i-1 -> i) is a
    *significant change* in a cell when |dY| >= 0.10 and the darker of the two cell images is
    below 0.80 relative luminance;
  * the transition counts as a flash transition when the significant cells cover at least
    ``area`` of the frame (0.25 = 25 % of the screen, the usual approximation of the
    0.006 steradian / 25 %-of-10-degree-field threshold for a full-screen video);
  * a flash is a pair of opposing transitions, so 3 flashes = 6 transitions; the pass condition
    is at most 6 transitions in any 1 s window (WCAG: no more than three flashes in any 1 s).

Red flash: a cell is saturated red when R / (R + G + B) >= 0.8 (linear values) and R >= 0.01.
The red series is the mean linear red of those cells times their area; a transition is a red
flash transition when the red area is >= ``area`` of the frame and the red level changes by
>= 0.10.  The same 6-transitions-in-1-s limit is applied.

The video is analysed as given, so pass twice-the-loop (or the loop concatenated with itself)
to catch flashes created by the loop seam, which is what qc.py does.

Exit code: 0 = pass, 1 = fail, 2 = could not analyse the file.
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np

D_THRESH = 0.10          # 10 % relative-luminance change
DARK_MAX = 0.80          # the darker image must be below this to count
AREA_MIN = 0.25          # share of the frame that must flash
MAX_TRANSITIONS = 6      # 3 flashes = 6 transitions per 1 s window
RED_SAT = 0.8            # R/(R+G+B) for "saturated red"
RED_MIN = 0.01


def _lin_lut():
    x = np.arange(256, dtype=np.float64) / 255.0
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height,r_frame_rate,avg_frame_rate,nb_frames',
                          '-show_entries', 'format=duration', '-of', 'json', path],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s = j['streams'][0]
    num, den = (int(v) for v in s.get('avg_frame_rate', s.get('r_frame_rate', '30/1')).split('/'))
    return dict(w=int(s['width']), h=int(s['height']), fps=(num / den if den else 30.0),
                duration=float(j.get('format', {}).get('duration') or 0))


def frames(path, size):
    """stream the video as ``size`` x ``size`` RGB frames (one ffmpeg pass)"""
    cmd = ['ffmpeg', '-v', 'error', '-i', path, '-vf', f'scale={size}:{size}:flags=area',
           '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    nbyte = size * size * 3
    while True:
        buf = p.stdout.read(nbyte)
        if len(buf) < nbyte:
            break
        yield np.frombuffer(buf, np.uint8).reshape(size, size, 3)
    err = p.stderr.read().decode('utf-8', 'replace').strip()
    p.wait()
    if p.returncode and err:
        raise RuntimeError(err)


def series(path, size, blocks, lut):
    """per-frame block means of relative luminance, block red level and red area"""
    ys, reds, rareas = [], [], []
    for fr in frames(path, size):
        lin = lut[fr]                                    # (h, w, 3) linear light 0..1
        y = lin[..., 0] * 0.2126 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.0722
        tot = lin.sum(-1)
        mask = (tot > 0.01) & (lin[..., 0] / np.maximum(tot, 1e-6) >= RED_SAT)
        red = np.where(mask, lin[..., 0], 0.0)
        b = size // blocks
        ys.append(y.reshape(blocks, b, blocks, b).mean((1, 3)))
        reds.append(red.reshape(blocks, b, blocks, b).mean((1, 3)))
        rareas.append(float(mask.mean()))
    return np.array(ys), np.array(reds), np.array(rareas)


def transitions(series_blocks, areas, fps, thresh=D_THRESH, dark_max=DARK_MAX, area_min=AREA_MIN):
    """list of (frame, sign, area, magnitude) for significant, large-area transitions"""
    out = []
    for i in range(1, len(series_blocks)):
        a, b = series_blocks[i - 1], series_blocks[i]
        d = b - a
        hit = (np.abs(d) >= thresh) & (np.minimum(a, b) < dark_max)
        frac = float(hit.mean())
        if frac < area_min:
            continue
        mag = float(np.abs(d[hit]).mean())
        sign = 1 if float(d[hit].sum()) > 0 else -1
        out.append((i, sign, frac, mag))
    return out


def worst_window(events, fps, seconds=1.0):
    """(count, first frame of the worst window) of events inside any ``seconds`` window"""
    if not events:
        return 0, 0
    times = np.array([e[0] / fps for e in events])
    best, at = 0, 0.0
    for t in times:
        n = int(((times >= t) & (times < t + seconds)).sum())
        if n > best:
            best, at = n, float(t)
    return best, at


def main(argv=None):
    ap = argparse.ArgumentParser(description='WCAG 2.3.1 flash check')
    ap.add_argument('video')
    ap.add_argument('--fps', type=float, help='frame rate (default: from the file)')
    ap.add_argument('--size', type=int, default=180, help='analysis resolution (default 180)')
    ap.add_argument('--blocks', type=int, default=12, help='block grid per axis (default 12)')
    ap.add_argument('--area', type=float, default=AREA_MIN, help='flashing area share (default 0.25)')
    ap.add_argument('--quiet', action='store_true', help='only print the summary lines')
    a = ap.parse_args(argv)

    if not os.path.exists(a.video):
        print(f'flashcheck: no such file: {a.video}', file=sys.stderr)
        return 2
    try:
        info = probe(a.video)
        fps = a.fps or info['fps'] or 30.0
        lut = _lin_lut()
        ys, reds, rareas = series(a.video, a.size, a.blocks, lut)
    except Exception as exc:                                     # noqa: BLE001 - report, do not crash
        print(f'flashcheck: could not analyse {a.video}: {exc}', file=sys.stderr)
        return 2
    if len(ys) < 2:
        print(f'flashcheck: {a.video} has fewer than 2 frames', file=sys.stderr)
        return 2

    gen = transitions(ys, rareas, fps, area_min=a.area)
    wg, tg = worst_window(gen, fps)
    # red: only transitions where a saturated-red area of the frame takes part
    red_ev = []
    for i in range(1, len(reds)):
        aB, bB = reds[i - 1], reds[i]
        d = bB - aB
        if (rareas[i - 1] < a.area) and (rareas[i] < a.area):
            continue
        hit = np.abs(d) >= D_THRESH
        if float(hit.mean()) < a.area:
            continue
        reg = (aB + bB) > 0                                  # cells that hold red in either frame
        if not reg.any():
            continue
        mag = float(np.abs(d[reg]).mean())
        if mag < D_THRESH:
            continue
        red_ev.append((i, 1 if d[reg].sum() > 0 else -1, float(hit.mean()), mag))
    wr, tr = worst_window(red_ev, fps)

    fail = []
    if wg > MAX_TRANSITIONS:
        fail.append(f'general {wg} transitions in 1 s > {MAX_TRANSITIONS} (3 flashes)')
    if wr > MAX_TRANSITIONS:
        fail.append(f'red {wr} transitions in 1 s > {MAX_TRANSITIONS} (3 flashes)')

    if not a.quiet:
        print(f'flashcheck (WCAG 2.3.1): {os.path.basename(a.video)}')
        print(f'  analysed: {len(ys)} frames at {fps:g} fps; {a.size}x{a.size} relative luminance, '
              f'{a.blocks}x{a.blocks} blocks; dY >= {D_THRESH:g} with the darker image < {DARK_MAX:g}; '
              f'area >= {a.area:.0%}; limit {MAX_TRANSITIONS} transitions in any 1 s (3 flashes)')
    print(f'general: worst {wg} transitions in 1 s (at {tg:.2f}s)')
    print(f'red:     worst {wr} transitions in 1 s (at {tr:.2f}s)')
    if fail:
        print('result: FAIL - ' + '; '.join(fail))
        return 1
    print('result: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
