#!/usr/bin/env python3
"""QC gates for rendered drafts (1080x1080, 30 fps, BT.709 mp4).

usage: python3 qc.py VIDEO.mp4 --bpm 120 --out DIR [--pull START END] [--ref OTHER.mp4]
                     [--ref-bpm BPM] [--offset SEC] [--peak-bar N] [--montage-bars 1-4]
                     [--event-offset-frames 1] [--skip flash,xsim,...]

Writes DIR/qc.md plus images (phone.png, crop169.png, thumb64.png, seam.png) and the
X-sim encodes, and prints the report.  The measurements reuse the critics' own scripts so
the numbers compare with critiques 20 and 21:

  pace   crit20/pace.py   gray 90x90 (ffmpeg area, format=gray), mean |frame diff| 0-255
  cuts   crit20/cuts.py   RGB 90x90 mean |frame diff|; detection by changed-pixel fraction
  dE     round-2 meme review: CIE76 deltaE per pixel on the 90x90 RGB frames (sRGB -> Lab D65);
                          equal-luminance hue cuts are invisible to gray |d| but not to dE
  bars   bars are binned by the frame an event is DRAWN on (audio beat frame - 1, option
                          --event-offset-frames), not by clock time
  flow   crit21/flow.py   Farneback on 270x270 gray, x4 -> px/frame at 1080
  xsim   crit21 / exp05   bicubic rescale + x264 veryfast CBR (720@2M, 480@768k), PSNR vs
                          the bicubic-rescaled source (ffmpeg psnr, psnr_avg)
  flash  flashcheck.py (WCAG 2.3.1, in this repo) on the video concatenated with itself

The video is decoded once (one ffmpeg pass, split into 90 gray / 90 RGB / 270 RGB / the
full-res frames needed for the contact sheets and the seam).
"""
import argparse
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FLASHCHECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flashcheck.py')

# Gates (critique 20 = meme, critique 21 = motion).  Numbers are the critics' proposals, revised
# after the round-1 meme review of B-prime: 'first 1 s mean gray |d| >= 5' cannot be met by
# equal-luminance colour cuts at a non-strobe rate, and the clock-binned 'peak bar busiest' put
# every beat event (drawn on the beat frame - 1) into the previous bar.  Both are still reported
# as info rows.
GATE_PREMISE_FRAME = 15      # premise: the first backdrop cut after the frame-1 drop is at frame <= 15
DE_PIX = 10.0                # a pixel 'changes' when its CIE76 deltaE (90x90 Lab) > 10
GATE_DROP_FRAC = 0.25        # drop: frame 1 vs frame 0 repaints >= 25 % of 90x90 px with deltaE > 10
GATE_FIRST1S_EVENTS = 3      # crit20 change 1: >= 3 visible events in the first 1.0 s
EVENT_D = 5.0                # a 'visible event' = frame with gray |d| >= 5 ...
EVENT_DE_FRAC = 0.25         # ... or with >= 25 % of 90x90 px at deltaE > DE_PIX
GATE_STILL_D = 0.25          # a 'still' frame: RGB 90x90 mean |d| vs the previous frame < 0.25
GATE_STILL_MAX = 15          # longest still stretch (frames), loop seam included, <= 15
GATE_CUT_DE = 20.0           # every detected cut: mean per-pixel CIE76 deltaE (90x90) >= 20
EVENT_OFFSET = 1             # visual beat events are drawn on the audio beat frame - 1
MONTAGE_BARS = '1-4'         # bars the peak bar is compared with (1-based)
# former gates, reported as info only
GATE_FIRST1S_MEAN = 5.0      # crit20 change 1: first 1.0 s mean gray |d| >= 5
GATE_CUT_RGB = 15.0          # crit20 H2: every cut RGB |d| (90x90) >= 15 (replaced by GATE_CUT_DE)
GATE_FLOW_MAX_MEAN = 18.0    # crit21 3.1: pull max per-frame mean flow <= 18 px/f
GATE_FLOW_MAX_P95 = 32.0     # crit21 3.1: pull per-frame p95 flow <= 32 px/f (checked on the max)
GATE_PSNR480_PULL_MIN = 38.0 # crit21 3.1: X-sim 480 minimum PSNR in the pull >= 38 dB
GATE_SEAM_PCT = 0.10         # crit21 B10: last frame == frame 0 (mp4 tolerance: <=0.10 % px |diff|>8)
SEAM_PIX_THR = 8

# cut detection (90x90 RGB): fraction of pixels whose max-channel |diff| > CUT_PIX_THR
CUT_PIX_THR = 6.0
CUT_MIN_FRAC = 0.25          # a cut repaints >= 25 % of the frame ...
CUT_SPIKE = 3.0              # ... and >= 3x the median of its +-4-frame neighbours (+0.03)
PULL_AUTO_D = 3.0            # auto pull window: longest run of gray |d| > 3 after the midpoint ...
PULL_TAIL_D = 1.0            # ... extended over the decaying ease tails while |d| > 1

XSIM = [(720, '2M'), (480, '768k')]


# ----------------------------------------------------------------------------- utils
def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def probe(path):
    out = run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets',
               '-show_entries', 'stream=width,height,r_frame_rate,avg_frame_rate,nb_read_packets,'
               'pix_fmt,color_space,color_primaries,color_transfer,color_range,codec_name',
               '-show_entries', 'format=duration', '-of', 'json', path],
              capture_output=True, text=True).stdout
    j = json.loads(out)
    s = j['streams'][0]
    num, den = (int(x) for x in s.get('r_frame_rate', '30/1').split('/'))
    fps = num / den if den else 30.0
    return dict(path=os.path.abspath(path), w=int(s['width']), h=int(s['height']), fps=fps,
                n=int(s.get('nb_read_packets') or 0), codec=s.get('codec_name'),
                pix_fmt=s.get('pix_fmt'), color_space=s.get('color_space', '?'),
                color_primaries=s.get('color_primaries', '?'),
                color_transfer=s.get('color_transfer', '?'), color_range=s.get('color_range', '?'),
                duration=float(j.get('format', {}).get('duration') or 0))


def decode(info, tmp, sheet_step):
    """One ffmpeg decode pass.  Returns gray90 (luma, as crit20/pace.py), rgb90 (as
    crit20/cuts.py), rgb270 (input for the crit21/flow.py method) and the full-res frames
    whose index is a multiple of sheet_step, plus the first and last frame."""
    n = info['n']
    last = max(n - 1, 0)
    # every sheet_step-th frame plus the last one; adding eq(n,last) when last is already a
    # multiple of sheet_step would select that frame twice and shift every later index
    sel = (f"not(mod(n\\,{sheet_step}))" if last % sheet_step == 0
           else f"not(mod(n\\,{sheet_step}))+eq(n\\,{last})")
    fc = ('[0:v]split=4[a][b][c][d];'
          '[a]scale=90:90:flags=area,format=gray[g];'
          '[b]scale=90:90:flags=area,format=rgb24[r];'
          '[c]scale=270:270:flags=area,format=rgb24[f];'
          f'[d]select={sel},format=rgb24[s]')
    p = {k: os.path.join(tmp, k + '.raw') for k in ('g', 'r', 'f', 's')}
    cmd = ['ffmpeg', '-v', 'error', '-y', '-i', info['path'], '-filter_complex', fc]
    for k in ('g', 'r', 'f', 's'):
        cmd += ['-map', f'[{k}]', '-fps_mode', 'passthrough', '-f', 'rawvideo', p[k]]
    run(cmd)
    g = np.fromfile(p['g'], np.uint8).reshape(-1, 90, 90)
    r = np.fromfile(p['r'], np.uint8).reshape(-1, 90, 90, 3)
    f = np.fromfile(p['f'], np.uint8).reshape(-1, 270, 270, 3)
    s = np.fromfile(p['s'], np.uint8).reshape(-1, info['h'], info['w'], 3)
    N = len(g)
    idx = sorted(set(list(range(0, min(n, N), sheet_step)) + [last]))
    full = {}
    for k, i in enumerate(idx[:len(s)]):
        full[i] = s[k]
    if N != n or last not in full:   # packet count disagreed with decoded count: grab the tail
        raw = run(['ffmpeg', '-v', 'error', '-sseof', '-1', '-i', info['path'], '-f', 'rawvideo',
                   '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
        tail = np.frombuffer(raw, np.uint8).reshape(-1, info['h'], info['w'], 3)
        full.pop(last, None)
        full[N - 1] = tail[-1]
    for k in p.values():
        os.remove(k)
    return g, r, f, full, N


# ----------------------------------------------------------------------------- 1 pace
def pace(gray, fps, bpm, offset=0.0, event_offset=EVENT_OFFSET):
    """gray |d| pace.  'bars' = clock-time bins (crit20/pace.py, kept as info); 'ebars' = bins by the
    frame an event is drawn on (see event_bars); 'events' = gray-only events (|d| >= EVENT_D) in
    the first 1.0 s (the combined gray-or-deltaE events are in analyze()['vis'])."""
    a = gray.astype(np.float32)
    d = np.abs(np.diff(a, axis=0)).mean((1, 2))          # d[i] = change into frame i+1
    bar = 4 * 60.0 / bpm
    nb = int(np.ceil((len(a) / fps - offset) / bar))
    bars = []
    for k in range(nb):
        s = int((offset + k * bar) * fps); e = int((offset + (k + 1) * bar) * fps)
        seg = d[max(s, 0):e]
        if len(seg) == 0:
            continue
        bars.append(dict(bar=k + 1, s=max(s, 0), e=min(e, len(d)), t0=offset + k * bar,
                         t1=min(offset + (k + 1) * bar, len(a) / fps),
                         mean=float(seg.mean()), n15=int((seg > 15).sum()), n60=int((seg > 60).sum())))
    f1 = int(round(fps))
    first = d[:f1]
    ev = [(i + 1, float(first[i])) for i in range(len(first)) if first[i] >= EVENT_D]
    near = [(i + 1, float(first[i])) for i in range(len(first)) if 3.0 <= first[i] < EVENT_D]
    return dict(d=d, bar_s=bar, bars=bars, first1=float(first.mean()) if len(first) else 0.0,
                first2=float(d[:2 * f1].mean()) if len(d) else 0.0, events=ev, near=near,
                ebars=event_bars(d, fps, bpm, offset, event_offset), event_offset=event_offset)


def event_bars(d, fps, bpm, offset=0.0, event_offset=EVENT_OFFSET):
    """Bars binned by the frame an event is drawn on.  With the bar-k downbeat (0-based) on frame
    B_k = round((offset + k * bar) * fps), bar k+1 holds the changes INTO frames
    B_k - event_offset .. B_{k+1} - event_offset - 1, i.e. d[B_k - event_offset - 1 :
    B_{k+1} - event_offset - 1] (d[i] = change into frame i+1).  The first bar starts at frame 1,
    the last bar runs to the last frame; the loop-seam change (into frame 0) is in no bar.
    s, e = d-index range; f0, f1 = first and last event frame."""
    bar = 4 * 60.0 / bpm
    n = len(d) + 1
    nb = int(np.ceil((n / fps - offset) / bar))
    out = []
    for k in range(nb):
        a = int(round((offset + k * bar) * fps)) - event_offset
        b = int(round((offset + (k + 1) * bar) * fps)) - event_offset
        s = max(a - 1, 0); e = len(d) if k == nb - 1 else min(max(b - 1, 0), len(d))
        seg = d[s:e]
        if len(seg) == 0:
            continue
        out.append(dict(bar=k + 1, s=s, e=e, f0=s + 1, f1=e, t0=(s + 1) / fps, t1=e / fps,
                        mean=float(seg.mean()), n15=int((seg > 15).sum()), n60=int((seg > 60).sum())))
    return out


def parse_bars(spec):
    """'1-4' / '2-6' / '1,3,5-6' -> sorted list of 1-based bar numbers"""
    out = set()
    for part in str(spec or '').split(','):
        part = part.strip()
        if not part:
            continue
        if '-' in part:
            a, b = part.split('-', 1)
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return sorted(out)


# ----------------------------------------------------------------------------- 1b deltaE / visibility
_SRGB2XYZ = np.array([[0.4124564, 0.3575761, 0.1804375],
                      [0.2126729, 0.7151522, 0.0721750],
                      [0.0193339, 0.1191920, 0.9503041]], np.float32)
_D65 = np.array([0.95047, 1.0, 1.08883], np.float32)


def srgb_to_lab(rgb):
    """CIE L*a*b* (D65, L 0-100) of 8-bit sRGB pixels, float32.  Matches OpenCV's
    COLOR_RGB2LAB on float input to < 0.35."""
    c = rgb.astype(np.float32) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = (c @ _SRGB2XYZ.T) / _D65
    e = np.float32((6 / 29) ** 3)
    f = np.where(xyz > e, np.cbrt(np.maximum(xyz, e)), xyz / np.float32(3 * (6 / 29) ** 2) + np.float32(4 / 29))
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def deltae(rgb, thr=DE_PIX):
    """CIE76 deltaE per pixel between consecutive 90x90 RGB frames.  Returns mean[i] (per-pixel
    deltaE averaged) and frac[i] (fraction of pixels with deltaE > thr) for the change into frame
    i+1, and the same two numbers across the loop seam (last frame -> frame 0)."""
    mean = np.zeros(max(len(rgb) - 1, 0)); frac = np.zeros_like(mean)
    for i0 in range(0, len(rgb) - 1, 128):              # chunks: Lab of the whole clip is ~50 MB
        L = srgb_to_lab(rgb[i0:i0 + 129])
        de = np.sqrt(((L[1:] - L[:-1]) ** 2).sum(-1))
        mean[i0:i0 + len(de)] = de.mean((1, 2)); frac[i0:i0 + len(de)] = (de > thr).mean((1, 2))
    ds = np.sqrt(((srgb_to_lab(rgb[0]) - srgb_to_lab(rgb[-1])) ** 2).sum(-1))
    return dict(mean=mean, frac=frac, seam_mean=float(ds.mean()), seam_frac=float((ds > thr).mean()), thr=thr)


def still_runs(drgb, seam_d, thr=GATE_STILL_D):
    """Longest stretch of consecutive still frames.  Frame f >= 1 is still when the RGB 90x90 mean
    |d| from frame f-1 is < thr; frame 0 when the |d| across the loop seam (last -> 0) is < thr.
    A stretch of n still frames = the same picture held for n + 1 frames.  Returns 'linear' (frames
    1..N-1, no wrap) and 'loop' (frame 0 included, the last frame continues into frame 0), each as
    dict(n, f0, f1) with f0/f1 the first/last still frame."""
    st = np.r_[bool(seam_d < thr), np.asarray(drgb) < thr]     # index f = frame f
    N = len(st)

    def longest(seq):
        best = (0, -1, -1); cur = 0
        for i, x in enumerate(seq):
            cur = cur + 1 if x else 0
            if cur > best[0]:
                best = (cur, i - cur + 1, i)
        return best
    n, a, b = longest(st[1:])
    lin = dict(n=n, f0=a + 1 if n else None, f1=b + 1 if n else None)
    if st.all():
        loop = dict(n=N, f0=0, f1=N - 1)
    else:
        k = int(np.argmin(st))                  # a non-still frame: start the circular scan after it
        rot = np.r_[st[k + 1:], st[:k + 1]]
        n, a, b = longest(rot)
        loop = dict(n=n, f0=(a + k + 1) % N if n else None, f1=(b + k + 1) % N if n else None)
    return dict(linear=lin, loop=loop, thr=thr, n_still=int(st.sum()))


def visibility(gray_d, drgb, DE, cut_list, fps, seam_rgb):
    """Sound-off gates: the frame-1 drop, visible events in the first 1.0 s (gray |d| >= EVENT_D or
    >= EVENT_DE_FRAC of pixels at deltaE > DE_PIX), the premise cut and the longest still stretch."""
    f1 = int(round(fps))
    ev = []
    for i in range(min(f1, len(gray_d))):
        by = [nm for nm, hit in (('gray', gray_d[i] >= EVENT_D), ('dE', DE['frac'][i] >= EVENT_DE_FRAC)) if hit]
        if by:
            ev.append(dict(frame=i + 1, gray=float(gray_d[i]), de=float(DE['mean'][i]),
                           de_frac=float(DE['frac'][i]), by='+'.join(by)))
    drop = dict(frame=1, frac=float(DE['frac'][0]), de=float(DE['mean'][0]), gray=float(gray_d[0]),
                rgb=float(drgb[0])) if len(gray_d) else None
    after = [c for c in cut_list if c['frame'] >= 2]
    return dict(events=ev, drop=drop, first_cut=after[0] if after else None,
                cut_f1=next((c for c in cut_list if c['frame'] == 1), None),
                still=still_runs(drgb, seam_rgb), seam_rgb=float(seam_rgb),
                first1_de=float(DE['mean'][:f1].mean()) if len(gray_d) else 0.0)


# ----------------------------------------------------------------------------- 2 cuts
def cuts(rgb, gray_d, fps, de=None):
    """Cut detection (unchanged).  'weak' = the former RGB gate (|d| < GATE_CUT_RGB); with `de`
    (deltae() output) each cut also gets de (mean per-pixel deltaE), de_frac and weak_de
    (de < GATE_CUT_DE, the current gate)."""
    a = rgb.astype(np.float32)
    D = np.abs(np.diff(a, axis=0))
    drgb = D.mean((1, 2, 3))
    frac = (D.max(-1) > CUT_PIX_THR).mean((1, 2))
    out = []
    for i in range(len(frac)):
        nb = np.r_[frac[max(0, i - 4):i], frac[i + 1:i + 5]]
        base = float(np.median(nb)) if len(nb) else 0.0
        if frac[i] >= CUT_MIN_FRAC and frac[i] >= CUT_SPIKE * base + 0.03:
            c = dict(frame=i + 1, t=(i + 1) / fps, rgb=float(drgb[i]), gray=float(gray_d[i]),
                     frac=float(frac[i]), base=base, weak=bool(drgb[i] < GATE_CUT_RGB))
            if de is not None:
                c.update(de=float(de['mean'][i]), de_frac=float(de['frac'][i]),
                         weak_de=bool(de['mean'][i] < GATE_CUT_DE))
            out.append(c)
    return out, drgb, frac


# ----------------------------------------------------------------------------- 3 flash
def flash(info, tmp, outdir, flashcheck):
    if not os.path.isfile(flashcheck):
        return dict(text=f'flashcheck not found at {flashcheck}', method='not run', file=None,
                    general=None, general_t=None, red=None, red_t=None, frames=None, ok=None)
    lst = os.path.join(tmp, 'concat.txt')
    with open(lst, 'w') as fh:
        q = info['path'].replace("'", "'\\''")
        fh.write(f"file '{q}'\nfile '{q}'\n")
    loop = os.path.join(outdir, 'loop2x.mp4')
    method = 'concat demuxer, stream copy'
    try:
        run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-map', '0:v:0',
             '-c', 'copy', loop])
        ok = probe(loop)['n'] == 2 * info['n']
    except subprocess.CalledProcessError:
        ok = False
    if not ok:
        method = 'concat filter, x264 crf 10 re-encode'
        run(['ffmpeg', '-v', 'error', '-y', '-i', info['path'], '-i', info['path'], '-filter_complex',
             '[0:v][1:v]concat=n=2:v=1:a=0[v]', '-map', '[v]', '-c:v', 'libx264', '-preset', 'veryfast',
             '-crf', '10', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
             '-color_trc', 'bt709', '-color_range', 'tv', loop])
    res = subprocess.run([sys.executable, '-I', flashcheck, loop, '--fps', f"{info['fps']:g}"],
                         capture_output=True, text=True)
    txt = (res.stdout + res.stderr).strip()
    if res.returncode == 2:            # the checker could not read the file: report, do not fail
        return dict(text=txt, method=method, file=loop, general=None, general_t=None, red=None,
                    red_t=None, frames=None, ok=None)
    g = re.search(r'general: worst (\d+) transitions in 1 s \(at ([\d.]+)s\)', txt)
    r = re.search(r'red:\s+worst (\d+) transitions in 1 s \(at ([\d.]+)s\)', txt)
    nfr = re.search(r': (\d+) frames', txt)
    return dict(text=txt, method=method, file=loop,
                general=int(g.group(1)) if g else None, general_t=float(g.group(2)) if g else None,
                red=int(r.group(1)) if r else None, red_t=float(r.group(2)) if r else None,
                frames=int(nfr.group(1)) if nfr else None,
                ok=bool(g and r and 'FAIL' not in txt and res.returncode == 0))


# ----------------------------------------------------------------------------- 4 seam
def seam(first, last, rgb90, outdir, font):
    a = first.astype(np.int16); b = last.astype(np.int16)
    diff = np.abs(a - b)
    pm = diff.max(-1)
    res = dict(mean=float(diff.mean()), pct=float(100 * (pm > SEAM_PIX_THR).mean()),
               maxd=int(pm.max()), identical=bool(pm.max() == 0),
               rgb90=float(np.abs(rgb90[-1].astype(np.float32) - rgb90[0]).mean()))
    S = 540
    A = Image.fromarray(first).resize((S, S), Image.BOX)
    B = Image.fromarray(last).resize((S, S), Image.BOX)
    m = (pm > SEAM_PIX_THR)
    C = (first.astype(np.float32) * 0.35).astype(np.uint8)
    C[m] = (255, 40, 200)
    C = Image.fromarray(C).resize((S, S), Image.BOX)
    canvas = Image.new('RGB', (3 * S + 8, S + 22), (255, 255, 255))
    dr = ImageDraw.Draw(canvas)
    for k, (im, lab) in enumerate([(A, 'frame 0'), (B, 'last frame'),
                                    (C, f'|diff|>{SEAM_PIX_THR}: {res["pct"]:.2f}% px')]):
        canvas.paste(im, (k * (S + 4), 0))
        dr.text((k * (S + 4) + 4, S + 3), lab, fill=(0, 0, 0), font=font)
    canvas.save(os.path.join(outdir, 'seam.png'))
    return res


# ----------------------------------------------------------------------------- 5 flow
def auto_pull(d, fps):
    """Longest run of transitions with gray |d| > PULL_AUTO_D after the midpoint (the core of
    the move), then extended over its ease-in/out tails: outward while |d| > PULL_TAIL_D and
    still decaying away from the core.  Returns ((f0, f1) extended, (c0, c1) core) as frame
    indices, or None."""
    mid = len(d) // 2
    best = None; s = None
    for i in range(mid, len(d) + 1):
        on = i < len(d) and d[i] > PULL_AUTO_D
        if on and s is None:
            s = i
        if not on and s is not None:
            if best is None or i - s > best[1] - best[0]:
                best = (s, i)
            s = None
    if best is None:
        return None
    s, e = best                      # transitions s..e-1 = frames s..e
    a, b = s, e
    while a - 1 >= 0 and PULL_TAIL_D < d[a - 1] <= d[a]:
        a -= 1
    while b < len(d) and PULL_TAIL_D < d[b] <= d[b - 1]:
        b += 1
    return (a, b), (s, e)


def flow_all(rgb270):
    import cv2
    g = [cv2.cvtColor(np.ascontiguousarray(f), cv2.COLOR_RGB2GRAY) for f in rgb270]
    mean = np.zeros(len(g)); p95 = np.zeros(len(g))
    for i in range(1, len(g)):
        fl = cv2.calcOpticalFlowFarneback(g[i - 1], g[i], None, 0.5, 4, 15, 3, 5, 1.2, 0)
        mag = np.linalg.norm(fl, axis=-1) * 4          # 270 -> 1080 px
        mean[i] = mag.mean(); p95[i] = np.percentile(mag, 95)
    return mean, p95                     # index i = transition (i-1 -> i); [0] unused


def flow_window(mean, p95, f0, f1, fps, exclude=()):
    """stats over transitions f0+1..f1 (index k = frame k-1 -> k); transitions into frames listed
    in `exclude` (detected hard cuts: Farneback output is meaningless there) are left out"""
    ex = set(exclude)
    ks = [k for k in range(f0 + 1, f1 + 1) if k not in ex]
    if not ks:
        return None
    ks = np.array(ks); m = mean[ks]; p = p95[ks]
    k = int(np.argmax(m)); kp = int(np.argmax(p))
    return dict(f0=f0, f1=f1, t0=f0 / fps, t1=f1 / fps, n=len(m), excluded=(f1 - f0) - len(m),
                mean=float(m.mean()), max=float(m.max()), max_t=ks[k] / fps, p95max=float(p.max()),
                p95max_t=ks[kp] / fps, p95p95=float(np.percentile(p, 95)), cum=float(m.sum()))


# ----------------------------------------------------------------------------- 6 X-sim
def xsim(info, outdir, size, br):
    out = os.path.join(outdir, f'xsim_{size}.mp4')
    stats = os.path.join(outdir, f'psnr_{size}.txt')
    w = 2 * round(size * info['w'] / info['h'] / 2)
    vf = f'scale={w}:{size}:flags=bicubic'
    bufsize = br    # x264 rc=cbr with vbv_bufsize == bitrate, as crit21 xsim_*.mp4
    run(['ffmpeg', '-v', 'error', '-y', '-i', info['path'], '-an', '-vf', vf, '-c:v', 'libx264',
         '-preset', 'veryfast', '-b:v', br, '-maxrate', br, '-bufsize', bufsize, '-pix_fmt', 'yuv420p',
         # threads=6 as in crit21's xsim_*.mp4 x264 header.  x264 VBV + frame threads is not
         # bit-reproducible: per-frame minima jitter about +-0.2 dB run to run (means +-0.05).
         # (-threads 1 is reproducible but reads ~+0.8 dB higher than crit21's numbers.)
         '-threads', '6',
         '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', out])
    run(['ffmpeg', '-v', 'error', '-i', out, '-i', info['path'], '-lavfi',   # cwd: no escaping of the path
         f'[1:v]{vf},format=yuv420p[r];[0:v]format=yuv420p[d];[d][r]psnr=stats_file={os.path.basename(stats)}',
         '-f', 'null', '-'], cwd=outdir)
    v = []
    for line in open(stats):
        m = re.search(r'psnr_avg:(\S+)', line)
        if m:
            x = m.group(1)
            v.append(99.0 if x == 'inf' else float(x))
    return dict(size=size, br=br, file=out, psnr=np.array(v))


def psnr_stats(p, f0=None, f1=None, fps=30.0):
    if f0 is not None:
        p = p[f0:f1 + 1]; base = f0
    else:
        base = 0
    if len(p) == 0:
        return None
    k = int(np.argmin(p))
    return dict(mean=float(p.mean()), min=float(p.min()), min_t=(base + k) / fps)


# ----------------------------------------------------------------------------- 7 sheets
def _font(size=13):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def sheet(frames, times, size, cols, fname, font, crop=None):
    tiles = []
    for f in frames:
        im = Image.fromarray(f)
        if crop:
            H = im.height
            im = im.crop((0, int(crop[0] * H), im.width, int(crop[1] * H)))
        im = im.resize((size, max(1, int(round(size * im.height / im.width)))), Image.BOX)
        tiles.append(im)
    w, h = tiles[0].size; lab = 16; n = len(tiles); rows = (n + cols - 1) // cols
    S = Image.new('RGB', (cols * (w + 4), rows * (h + lab + 4)), (255, 255, 255))
    dr = ImageDraw.Draw(S)
    for i, (t, tm) in enumerate(zip(tiles, times)):
        x = (i % cols) * (w + 4); y = (i // cols) * (h + lab + 4)
        S.paste(t, (x, y))
        dr.text((x + 2, y + h + 1), f'{tm:.1f}s', fill=(0, 0, 0), font=font)
    S.save(fname)


# ----------------------------------------------------------------------------- driver
def analyze(path, bpm, outdir, pull=None, offset=0.0, skip=(), sheets_on=True, flashcheck=FLASHCHECK,
            log=print, event_offset=EVENT_OFFSET):
    os.makedirs(outdir, exist_ok=True)
    info = probe(path)
    fps = info['fps']
    step = max(1, int(round(0.5 * fps)))
    font = _font(13)
    res = dict(info=info, bpm=bpm, offset=offset, event_offset=event_offset)
    with tempfile.TemporaryDirectory(dir=outdir, prefix='.qc_tmp_') as tmp:
        pool = cf.ThreadPoolExecutor(max_workers=3)
        jobs = {}
        if 'flash' not in skip:
            jobs['flash'] = pool.submit(flash, info, tmp, outdir, flashcheck)
        if 'xsim' not in skip:
            for size, br in XSIM:
                jobs[f'xsim{size}'] = pool.submit(xsim, info, outdir, size, br)
        log(f'[qc] decoding {path} ...')
        gray, rgb90, rgb270, full, N = decode(info, tmp, step)
        res['N'] = N
        res['pace'] = P = pace(gray, fps, bpm, offset, event_offset)
        res['de'] = DE = deltae(rgb90)
        res['cuts'], res['cut_rgb'], res['cut_frac'] = cuts(rgb90, P['d'], fps, DE)
        seam_rgb = float(np.abs(rgb90[-1].astype(np.float32) - rgb90[0]).mean())
        res['vis'] = visibility(P['d'], res['cut_rgb'], DE, res['cuts'], fps, seam_rgb)
        for b in P['ebars']:
            b['cuts'] = sum(1 for c in res['cuts'] if b['s'] <= c['frame'] - 1 < b['e'])
            b['de'] = float(DE['mean'][b['s']:b['e']].mean())
            b['rgb'] = float(res['cut_rgb'][b['s']:b['e']].mean())
        first, last = full[0], full[max(full)]
        res['seam'] = seam(first, last, rgb90, outdir, font) if sheets_on else None
        # pull window
        if pull:
            f0 = int(round(pull[0] * fps)); f1 = min(int(round(pull[1] * fps)), N - 1)
            src = 'given (--pull)'
        else:
            w = auto_pull(P['d'], fps)
            if w:
                (f0, f1), (c0, c1) = w
                src = (f'auto: core = longest run of gray |d|>{PULL_AUTO_D:g} after the midpoint, frames {c0}-{c1} '
                       f'({c0 / fps:.2f}-{c1 / fps:.2f} s), extended over ease tails while |d|>{PULL_TAIL_D:g} '
                       f'and decaying')
            else:
                f0, f1 = N // 2, N - 1
                src = 'auto found no run of |d|>3 after the midpoint; using the second half'
        res['pull_src'] = src
        if 'flow' not in skip:
            log('[qc] optical flow ...')
            fm, fp = flow_all(rgb270)
            res['flow_all'] = dict(mean=float(fm[1:].mean()), median=float(np.median(fm[1:])))
            res['flow'] = flow_window(fm, fp, f0, f1, fps, exclude=[c['frame'] for c in res['cuts']])
            res['flow_series'] = (fm, fp)
        res['pull_frames'] = (f0, f1)
        if sheets_on:
            idx = [i for i in sorted(full) if i % step == 0]
            frames = [full[i] for i in idx]; times = [i / fps for i in idx]
            sheet(frames, times, 180, 8, os.path.join(outdir, 'phone.png'), font)
            sheet(frames, times, 240, 8, os.path.join(outdir, 'crop169.png'), font, crop=(0.22, 0.78))
            th = Image.fromarray(full[0]).resize((64, 64), Image.BOX).resize((256, 256), Image.NEAREST)
            th.save(os.path.join(outdir, 'thumb64.png'))
        del rgb270
        for k, j in jobs.items():
            log(f'[qc] waiting for {k} ...')
            res[k] = j.result()
        pool.shutdown()
        for size, _ in XSIM:
            x = res.get(f'xsim{size}')
            if x is not None:
                x['whole'] = psnr_stats(x['psnr'], fps=fps)
                x['pull'] = psnr_stats(x['psnr'], f0, f1, fps)
    return res


def _peak_rows(EB, peak_bar, montage_bars, key, fmt):
    """(value text, pass) for 'peak bar has the highest <key> among the montage bars' (ties pass)"""
    mb = parse_bars(montage_bars or MONTAGE_BARS)
    cand = [b for b in EB if b['bar'] in set(mb) | {peak_bar}]
    pb = next((b for b in cand if b['bar'] == peak_bar), None)
    if pb is None:
        return 'n/a (peak bar not in the video)', False
    others = [b for b in cand if b['bar'] != peak_bar]
    mx = max((b[key] for b in others), default=float('-inf'))
    ties = [b['bar'] for b in others if b[key] == pb[key]]
    beat = [b['bar'] for b in others if b[key] > pb[key]]
    txt = (f"bar {peak_bar}: {fmt(pb[key])}; bars {'/'.join(str(b['bar']) for b in cand)}: "
           f"{' / '.join(fmt(b[key]) for b in cand)}")
    if beat:
        txt += f" (beaten by bar {', '.join(map(str, beat))})"
    elif ties:
        txt += f" (tied with bar {', '.join(map(str, ties))})"
    return txt, bool(pb[key] >= mx)


def gates(R, peak_bar=None, montage_bars=None):
    """list of (name, value, pass/None, source); pass None = info row (former gate, not gated)"""
    G = []
    P = R['pace']; info = R['info']; fps = info['fps']
    fmt_ok = (info['w'], info['h']) == (1080, 1080) and abs(info['fps'] - 30) < 1e-6 and \
        info['color_space'] == info['color_primaries'] == info['color_transfer'] == 'bt709'
    G.append(('format 1080x1080 / 30 fps / bt709 tags',
              f"{info['w']}x{info['h']} {info['fps']:g} fps {info['color_space']}/{info['color_primaries']}/"
              f"{info['color_transfer']} {info['color_range']}", fmt_ok, 'lead spec'))
    V = R.get('vis')
    if V:
        c = V['first_cut']
        G.append((f'premise: first backdrop cut after the drop at frame <= {GATE_PREMISE_FRAME}',
                  f"f{c['frame']} ({c['t']:.2f} s)" if c else 'no cut', bool(c and c['frame'] <= GATE_PREMISE_FRAME),
                  'crit20 change 1, review r1'))
        D = V['drop']
        G.append((f'drop: frame 1 vs 0 has >= {GATE_DROP_FRAC:.0%} px with dE76 > {DE_PIX:g}',
                  f"{100 * D['frac']:.1f} % px (mean dE {D['de']:.1f}, gray |d| {D['gray']:.1f})" if D else 'n/a',
                  bool(D and D['frac'] >= GATE_DROP_FRAC), 'review r1'))
        ev = V['events']
        G.append((f'visible events in first 1.0 s >= {GATE_FIRST1S_EVENTS} (gray |d|>={EVENT_D:g} or '
                  f'>={EVENT_DE_FRAC:.0%} px dE>{DE_PIX:g})',
                  f"{len(ev)}: " + (', '.join(f"f{e['frame']}" for e in ev) or 'none'),
                  len(ev) >= GATE_FIRST1S_EVENTS, 'crit20 change 1, review r1'))
        S = V['still']; lp = S['loop']
        G.append((f'longest still stretch (RGB |d| < {GATE_STILL_D:g}), across the loop seam, <= {GATE_STILL_MAX} frames',
                  f"{lp['n']} frames ({lp['n'] / fps:.2f} s)" + (f", f{lp['f0']}-f{lp['f1']}" if lp['n'] else '')
                  + f"; without the seam {S['linear']['n']}", lp['n'] <= GATE_STILL_MAX, 'review r1'))
    cs = R['cuts']
    if cs and 'de' in cs[0]:
        weak = [c for c in cs if c['weak_de']]
        lo = min(cs, key=lambda c: c['de'])
        G.append((f'every cut mean dE76 (90x90) >= {GATE_CUT_DE:g}',
                  f"{len(cs)} cuts, {len(weak)} weak; min dE {lo['de']:.1f} (f{lo['frame']}), "
                  f"min RGB |d| {min(c['rgb'] for c in cs):.1f}", len(weak) == 0, 'crit20 H2, review r1'))
    elif not cs:
        G.append((f'every cut mean dE76 (90x90) >= {GATE_CUT_DE:g}', 'no cuts', True, 'crit20 H2, review r1'))
    if peak_bar:
        EB = P['ebars']; mb = parse_bars(montage_bars or MONTAGE_BARS)
        rng = f"{mb[0]}-{mb[-1]}" if mb == list(range(mb[0], mb[-1] + 1)) else ','.join(map(str, mb))
        off = P.get('event_offset', EVENT_OFFSET)
        txt, ok = _peak_rows(EB, peak_bar, montage_bars, 'cuts', str)
        G.append((f'peak bar {peak_bar} has the most cuts of bars {rng} (binned from beat frame - {off})',
                  txt, ok, 'crit20 H2, review r1'))
        txt, ok = _peak_rows(EB, peak_bar, montage_bars, 'mean', lambda x: f'{x:.2f}')
        G.append((f'peak bar {peak_bar} has the highest mean gray |d| of bars {rng} (binned from beat frame - {off})',
                  txt, ok, 'crit20 H2, review r1'))
    F = R.get('flash')
    if F:
        if F['general'] is None or F['red'] is None:       # checker missing, or it could not read the file
            G.append(('flashcheck pass on 2x loop (general and red <= 6 transitions/s)',
                      f"not measured: {(F['text'] or '').strip().splitlines()[0][:160]}", None, 'crit20 H2, crit21 B9'))
        else:
            G.append(('flashcheck pass on 2x loop (general and red <= 6 transitions/s)',
                      f"general {F['general']}, red {F['red']}", F['ok'], 'crit20 H2, crit21 B9'))
    S = R.get('seam')
    if S:
        G.append((f'loop seam: last frame == frame 0 (<= {GATE_SEAM_PCT:g} % px |diff|>{SEAM_PIX_THR})',
                  f"{S['pct']:.2f} % px, mean {S['mean']:.2f}", S['pct'] <= GATE_SEAM_PCT, 'crit21 B10'))
    W = R.get('flow')
    if W:
        G.append((f'pull max per-frame mean flow <= {GATE_FLOW_MAX_MEAN:g} px/f', f"{W['max']:.1f}",
                  W['max'] <= GATE_FLOW_MAX_MEAN, 'crit21 3.1'))
        G.append((f'pull per-frame p95 flow <= {GATE_FLOW_MAX_P95:g} px/f (max over frames)', f"{W['p95max']:.1f}",
                  W['p95max'] <= GATE_FLOW_MAX_P95, 'crit21 3.1'))
    X = R.get('xsim480')
    if X and X.get('pull'):
        G.append((f'X-sim 480@768k min PSNR in pull >= {GATE_PSNR480_PULL_MIN:g} dB', f"{X['pull']['min']:.1f}",
                  X['pull']['min'] >= GATE_PSNR480_PULL_MIN, 'crit21 3.1'))
    # former gates (measured the wrong thing for equal-luminance hue cuts / beat-1 events): info only
    G.append((f'(former) first 1.0 s mean gray |d| >= {GATE_FIRST1S_MEAN:g}',
              f"{P['first1']:.2f} (mean dE {R['vis']['first1_de']:.2f})" if R.get('vis') else f"{P['first1']:.2f}",
              None, 'crit20 change 1'))
    G.append((f'(former) gray-only events (|d|>={EVENT_D:g}) in first 1.0 s >= {GATE_FIRST1S_EVENTS}',
              str(len(P['events'])), None, 'crit20 change 1'))
    if peak_bar:
        cand = [b for b in P['bars'][:-1]] or P['bars']
        mx = max(cand, key=lambda b: b['mean'])
        pb = next((b for b in P['bars'] if b['bar'] == peak_bar), None)
        G.append((f'(former) clock-binned peak bar {peak_bar} highest mean |d| of bars 1-{len(cand)}',
                  f"bar {peak_bar} {pb['mean']:.2f} vs max bar {mx['bar']} {mx['mean']:.2f}" if pb else 'n/a',
                  None, 'crit20 H2'))
    if cs:
        G.append((f'(former) every cut RGB |d| >= {GATE_CUT_RGB:g}',
                  f"{len(cs)} cuts, {sum(c['weak'] for c in cs)} weak (min {min(c['rgb'] for c in cs):.1f})",
                  None, 'crit20 H2'))
    return G


def _cell(s):
    return str(s).replace('|', '\\|')


def report(R, outdir, peak_bar=None, ref=None, ref_dir=None, montage_bars=None):
    info = R['info']; P = R['pace']; fps = info['fps']
    L = []
    L.append(f"# QC: {os.path.basename(info['path'])}\n")
    off = P.get('event_offset', EVENT_OFFSET)
    L.append(f"`{info['path']}`  \n{info['w']}x{info['h']}, {fps:g} fps, {R['N']} frames "
             f"({R['N'] / fps:.2f} s), {info['codec']} {info['pix_fmt']}, color "
             f"{info['color_space']}/{info['color_primaries']}/{info['color_transfer']}/{info['color_range']}. "
             f"Bar = 4 beats at {R['bpm']:g} BPM = {P['bar_s']:.3f} s"
             + (f", bar 1 starts at {R['offset']:g} s" if R['offset'] else '')
             + f". Gate bars are binned from the beat frame - {off} (event frames)"
             + (f"; montage bars {montage_bars or MONTAGE_BARS}, peak bar {peak_bar}" if peak_bar else '') + '.\n')
    L.append('## Gates\n')
    L.append('| gate | measured | result | source |\n|---|---|---|---|')
    G = gates(R, peak_bar, montage_bars)
    for name, val, ok, src in G:
        res = 'info' if ok is None else ('PASS' if ok else '**FAIL**')
        L.append(f"| {_cell(name)} | {_cell(val)} | {res} | {src} |")
    gated = [g for g in G if g[2] is not None]
    fails = [g[0] for g in gated if not g[2]]
    L.append(f"\n{len(gated) - len(fails)} of {len(gated)} gates pass"
             + (f"; failing: {'; '.join(fails)}" if fails else '') + '. Rows marked (former) are info only.\n')
    # 1 pace
    V = R.get('vis')
    L.append('## 1. Pace and sound-off visibility\n')
    L.append(f"gray |d| = gray 90x90 mean |frame diff| 0-255 (crit20/pace.py); RGB |d| = RGB 90x90 mean |frame diff|; "
             f"dE = CIE76 deltaE per pixel on the 90x90 RGB frames (sRGB D65 Lab), averaged; "
             f"'px dE>{DE_PIX:g}' = share of the 8100 pixels with deltaE > {DE_PIX:g}. "
             f"f = the frame the change lands on (change from f-1).\n")
    if V:
        D = V['drop']
        L.append(f"- drop (f0 -> f1): **{100 * D['frac']:.1f} %** px dE>{DE_PIX:g}, mean dE {D['de']:.1f}, "
                 f"gray |d| {D['gray']:.1f}, RGB |d| {D['rgb']:.1f}"
                 + (" (also a detected cut)" if V['cut_f1'] else ''))
        evs = ', '.join(f"f{e['frame']} [{e['by']}] (gray {e['gray']:.1f}, {100 * e['de_frac']:.0f} % px, dE {e['de']:.1f})"
                        for e in V['events']) or 'none'
        L.append(f"- visible events in the first 1.0 s (gray |d| >= {EVENT_D:g} or >= {EVENT_DE_FRAC:.0%} px "
                 f"dE>{DE_PIX:g}): **{len(V['events'])}**: {evs}")
        c = V['first_cut']
        L.append(f"- premise: first detected cut after the drop: "
                 + (f"**f{c['frame']}** ({c['t']:.2f} s, dE {c.get('de', float('nan')):.1f})" if c else '**none**')
                 + f" (gate <= f{GATE_PREMISE_FRAME}; a cut on f1 is the drop and is not counted)")
        S = V['still']
        for nm, k in (('across the loop seam', 'loop'), ('without the seam', 'linear')):
            r = S[k]
            L.append(f"- longest still stretch {nm} (RGB |d| < {S['thr']:g}): **{r['n']} frames** ({r['n'] / fps:.2f} s)"
                     + (f", f{r['f0']}-f{r['f1']} (the picture of f{(r['f0'] - 1) % R['N']} held for {r['n'] + 1} frames)"
                        if r['n'] else ''))
        L.append(f"- loop seam (last -> f0): RGB |d| {V['seam_rgb']:.2f}, dE {R['de']['seam_mean']:.2f}, "
                 f"{100 * R['de']['seam_frac']:.1f} % px dE>{DE_PIX:g}")
    L.append(f"- (info) first 1.0 s mean gray |d|: **{P['first1']:.2f}**; first 2.0 s: **{P['first2']:.2f}**"
             + (f"; first 1.0 s mean dE: {V['first1_de']:.2f}" if V else ''))
    ev = ', '.join(f"f{f} ({v:.1f})" for f, v in P['events']) or 'none'
    nr = ', '.join(f"f{f} ({v:.1f})" for f, v in P['near']) or 'none'
    L.append(f"- (info) gray-only events (|d| >= {EVENT_D:g}) in first 1.0 s: {len(P['events'])}: {ev}")
    L.append(f"- (info) gray near misses (3 <= |d| < {EVENT_D:g}) in first 1.0 s: {nr}\n")
    EB = P.get('ebars') or []
    if EB and 'cuts' in EB[0]:
        mb = set(parse_bars(montage_bars or MONTAGE_BARS))
        L.append(f"Bars binned by event frame (beat frame - {off}); these are the gate bars:\n")
        L.append('| bar | event frames | time (s) | mean gray \\|d\\| | mean RGB \\|d\\| | mean dE | frames gray \\|d\\|>15 | detected cuts |')
        L.append('|---|---|---|---|---|---|---|---|')
        for b in EB:
            mark = (' (montage)' if b['bar'] in mb else '') + (' (peak bar)' if peak_bar == b['bar'] else '')
            L.append(f"| {b['bar']}{mark} | f{b['f0']}-f{b['f1']} | {b['t0']:.2f}-{b['t1']:.2f} | {b['mean']:.2f} | "
                     f"{b['rgb']:.2f} | {b['de']:.2f} | {b['n15']} | {b['cuts']} |")
        L.append('\nevent-binned per-bar mean gray |d|: ' + ' / '.join(f"{b['mean']:.1f}" for b in EB)
                 + '; cuts: ' + ' / '.join(str(b['cuts']) for b in EB) + '\n')
    cand = P['bars'][:-1] or P['bars']
    top = max(cand, key=lambda b: b['mean'])['bar'] if cand else None
    L.append('(info) Bars binned by clock time, as crit20/pace.py (the former peak-bar gate):\n')
    L.append('| bar | time (s) | mean \\|d\\| | frames \\|d\\|>15 | frames \\|d\\|>60 | detected cuts |')
    L.append('|---|---|---|---|---|---|')
    for b in P['bars']:
        nc = sum(1 for c in R['cuts'] if b['s'] <= c['frame'] - 1 < b['e'])
        mark = ' (max of 1..n-1)' if b['bar'] == top else ''
        mark += ' (peak bar)' if peak_bar == b['bar'] else ''
        L.append(f"| {b['bar']}{mark} | {b['t0']:.2f}-{b['t1']:.2f} | {b['mean']:.2f} | {b['n15']} | {b['n60']} | {nc} |")
    L.append('\nper-bar means: ' + ' / '.join(f"{b['mean']:.1f}" for b in P['bars']) + '\n')
    # 2 cuts
    L.append('## 2. Cuts\n')
    L.append(f"Detected where >= {CUT_MIN_FRAC:.0%} of 90x90 pixels change by > {CUT_PIX_THR:g} (max channel) and "
             f"that fraction is >= {CUT_SPIKE:g}x the median of the +-4 neighbouring frames, so continuous moves "
             f"(the pull) are not counted. Gate: mean dE76 >= {GATE_CUT_DE:g}. RGB |d| (crit20/cuts.py, former gate "
             f">= {GATE_CUT_RGB:g}) is shown for comparison.\n")
    if R['cuts']:
        L.append(f'| # | time (s) | frame | mean dE | px dE>{DE_PIX:g} | RGB \\|d\\| | gray \\|d\\| | px changed | flag |')
        L.append('|---|---|---|---|---|---|---|---|---|')
        for k, c in enumerate(R['cuts'], 1):
            flag = []
            if c.get('weak_de'):
                flag.append(f"**WEAK dE<{GATE_CUT_DE:g}**")
            if c['weak']:
                flag.append(f"(RGB<{GATE_CUT_RGB:g})")
            L.append(f"| {k} | {c['t']:.3f} | {c['frame']} | {c.get('de', float('nan')):.1f} | "
                     f"{100 * c.get('de_frac', float('nan')):.0f}% | {c['rgb']:.1f} | {c['gray']:.1f} | "
                     f"{100 * c['frac']:.0f}% | {' '.join(flag) or 'ok'} |")
        gaps = np.diff([c['frame'] for c in R['cuts']])
        if len(gaps):
            L.append(f"\nshortest gap between cuts: {gaps.min()} frames ({gaps.min() / fps * 1000:.0f} ms)")
    else:
        L.append('no cuts detected')
    L.append('')
    # 3 flash
    F = R.get('flash')
    L.append('## 3. Flash (flashcheck on the video concatenated with itself)\n')
    if F:
        L.append(f"loop file: `{F['file']}` ({F['method']}; {F['frames']} frames analysed, expected {2 * R['N']})\n")
        L.append('```\n' + F['text'] + '\n```\n')
    else:
        L.append('skipped\n')
    # 4 seam
    S = R.get('seam')
    L.append('## 4. Loop seam (last frame -> frame 0)\n')
    if S:
        L.append(f"- mean abs diff (full res, RGB): **{S['mean']:.3f}**; pixels with |diff| > {SEAM_PIX_THR}: "
                 f"**{S['pct']:.2f} %**; max diff {S['maxd']}; identical: {'yes' if S['identical'] else 'no'}")
        L.append(f"- RGB 90x90 |d| across the seam: {S['rgb90']:.2f} (compare with the cut table)")
        L.append(f"- image: `{os.path.join(outdir, 'seam.png')}` (frame 0 | last | changed pixels)\n")
    # 5 flow
    W = R.get('flow'); f0, f1 = R['pull_frames']
    L.append('## 5. Motion in the pull (Farneback 270x270, x4 = px/frame at 1080; crit21/flow.py)\n')
    L.append(f"window: {f0 / fps:.2f}-{f1 / fps:.2f} s (frames {f0}-{f1}), {R['pull_src']}\n")
    if W:
        L.append('| per-frame mean (avg) | max of mean | max of per-frame p95 | p95 of per-frame p95 | cumulative | transitions |')
        L.append('|---|---|---|---|---|---|')
        L.append(f"| {W['mean']:.1f} | {W['max']:.1f} (at {W['max_t']:.2f} s) | {W['p95max']:.1f} (at {W['p95max_t']:.2f} s) "
                 f"| {W['p95p95']:.1f} | {W['cum']:.0f} | {W['n']}"
                 + (f" ({W['excluded']} cut transition(s) left out)" if W['excluded'] else '') + ' |')
        L.append(f"\nreference (crit21 1.1): V2 pull x10 = 10.7 / 24.1 / 42.6 (max p95) / cum 570 over 53 transitions; "
                 f"tamed sim = 9.0 / 17.1 / 30.1; Magnus reveal = 6.2 / 43.3 / 111.7. "
                 f"Whole-video mean flow here: {R['flow_all']['mean']:.1f} px/f.\n")
        fm, fp = R['flow_series']
        L.append('<details><summary>per-frame flow in the window</summary>\n\n```')
        L.append('frame   t     mean   p95   gray|d|')
        for i in range(f0 + 1, f1 + 1):
            cut = ' cut (excluded)' if any(c['frame'] == i for c in R['cuts']) else ''
            L.append(f"{i:5d} {i / fps:6.2f} {fm[i]:6.1f} {fp[i]:6.1f} {P['d'][i - 1]:6.1f}{cut}")
        L.append('```\n</details>\n')
    else:
        L.append('skipped\n')
    # 6 xsim
    L.append('## 6. X re-encode simulation (bicubic + x264 veryfast CBR; PSNR psnr_avg vs bicubic-rescaled source)\n')
    if R.get('xsim720') or R.get('xsim480'):
        L.append('| variant | whole mean | whole min (at) | pull mean | pull min (at) |')
        L.append('|---|---|---|---|---|')
        for size, br in XSIM:
            x = R.get(f'xsim{size}')
            if not x:
                continue
            w, p = x['whole'], x['pull']
            L.append(f"| {size}@{br} | {w['mean']:.1f} | {w['min']:.1f} ({w['min_t']:.2f} s) | "
                     f"{p['mean']:.1f} | {p['min']:.1f} ({p['min_t']:.2f} s) |")
        L.append('\nreference (crit21 1.3, V2): 720 pull 48.2 / 36.9, 480 pull 43.4 / 32.8 (window 11.8-13.6 s); '
                 'montage 70.4 / 63.4 and 62.0 / 55.3. Gate: 480 pull min >= 38. Minima jitter about +-0.2 dB '
                 'run to run (x264 VBV with frame threads is not bit-reproducible).\n')
        sizes = [(s, b) for s, b in XSIM if R.get(f'xsim{s}')]
        L.append('| bar | time (s) | ' + ' | '.join(f'{s}@{b} mean / min' for s, b in sizes) + ' |')
        L.append('|---|---|' + '---|' * len(sizes))
        for bb in P['bars']:
            a0 = bb['s']; a1 = bb['e'] - 1
            cells = []
            for s, _ in sizes:
                st = psnr_stats(R[f'xsim{s}']['psnr'], a0, a1, fps)
                cells.append(f"{st['mean']:.1f} / {st['min']:.1f}" if st else 'n/a')
            L.append(f"| {bb['bar']} | {bb['t0']:.2f}-{bb['t1']:.2f} | " + ' | '.join(cells) + ' |')
        L.append('')
        L.append('encodes: ' + ', '.join(f"`{R[f'xsim{s}']['file']}`" for s, _ in XSIM if R.get(f'xsim{s}')) + '\n')
    else:
        L.append('skipped\n')
    # 7 sheets
    L.append('## 7. Contact sheets\n')
    for nm, what in [('phone.png', 'every 0.5 s at 180 px'), ('crop169.png', 'same frames, 16:9 band y 0.22-0.78, 240 px'),
                     ('thumb64.png', 'frame 0 at 64 px, shown 4x nearest')]:
        L.append(f"- `{os.path.join(outdir, nm)}`: {what}")
    L.append('')
    # 8 ref
    if ref:
        L.append(f"## 8. Comparison with ref `{os.path.basename(ref['info']['path'])}`\n")
        L.append(f"ref outputs: `{ref_dir}`. Ref bars use {ref['bpm']:g} BPM; ref pull window "
                 f"{ref['pull_frames'][0] / ref['info']['fps']:.2f}-{ref['pull_frames'][1] / ref['info']['fps']:.2f} s "
                 f"({ref['pull_src']}).\n")
        L.append(f"| metric | {os.path.basename(info['path'])} | ref |")
        L.append('|---|---|---|')
        rows = compare_rows(R, ref)
        for name, a, b in rows:
            L.append(f"| {_cell(name)} | {_cell(a)} | {_cell(b)} |")
        L.append('')
    return '\n'.join(L)


def compare_rows(A, B):
    def g(R, f):
        try:
            return f(R)
        except Exception:
            return 'n/a'
    rows = [
        ('duration (s)', lambda R: f"{R['N'] / R['info']['fps']:.2f}"),
        ('drop f1: px dE>10 / mean dE', lambda R: f"{100 * R['vis']['drop']['frac']:.1f} % / {R['vis']['drop']['de']:.1f}"),
        ('visible events in first 1.0 s (gray or dE)', lambda R: str(len(R['vis']['events']))),
        ('first cut after the drop', lambda R: f"f{R['vis']['first_cut']['frame']}" if R['vis']['first_cut'] else 'none'),
        ('longest still stretch, loop / linear (frames)', lambda R: f"{R['vis']['still']['loop']['n']} / "
                                                                    f"{R['vis']['still']['linear']['n']}"),
        ('cuts: min mean dE', lambda R: f"{min(c['de'] for c in R['cuts']):.1f}"),
        ('event-binned per-bar mean |d|', lambda R: ' / '.join(f"{b['mean']:.1f}" for b in R['pace']['ebars'])),
        ('event-binned per-bar cuts', lambda R: ' / '.join(str(b['cuts']) for b in R['pace']['ebars'])),
        ('first 1.0 s mean |d|', lambda R: f"{R['pace']['first1']:.2f}"),
        ('first 2.0 s mean |d|', lambda R: f"{R['pace']['first2']:.2f}"),
        ('events |d|>=5 in first 1.0 s', lambda R: str(len(R['pace']['events']))),
        ('per-bar mean |d| (clock bins)', lambda R: ' / '.join(f"{b['mean']:.1f}" for b in R['pace']['bars'])),
        ('detected cuts (weak dE<20) (weak RGB<15)', lambda R: f"{len(R['cuts'])} ({sum(c['weak_de'] for c in R['cuts'])}) "
                                                               f"({sum(c['weak'] for c in R['cuts'])})"),
        ('pull window (s)', lambda R: f"{R['pull_frames'][0] / R['info']['fps']:.2f}-{R['pull_frames'][1] / R['info']['fps']:.2f}"),
        ('pull flow mean / max / max p95 / p95 p95', lambda R: f"{R['flow']['mean']:.1f} / {R['flow']['max']:.1f} / "
                                                         f"{R['flow']['p95max']:.1f} / {R['flow']['p95p95']:.1f}"),
        ('pull flow cumulative', lambda R: f"{R['flow']['cum']:.0f}"),
        ('whole-video mean flow', lambda R: f"{R['flow_all']['mean']:.1f}"),
    ]
    for size, br in XSIM:
        rows.append((f'X-sim {size}@{br} whole mean / min',
                     lambda R, s=size: f"{R[f'xsim{s}']['whole']['mean']:.1f} / {R[f'xsim{s}']['whole']['min']:.1f}"))
        rows.append((f'X-sim {size}@{br} pull mean / min',
                     lambda R, s=size: f"{R[f'xsim{s}']['pull']['mean']:.1f} / {R[f'xsim{s}']['pull']['min']:.1f}"))
    return [(n, g(A, f), g(B, f)) for n, f in rows]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('video')
    ap.add_argument('--bpm', type=float, required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--pull', type=float, nargs=2, metavar=('START', 'END'),
                    help='pull window in seconds (default: auto)')
    ap.add_argument('--ref', help='second video to compare (sections 1, 5, 6)')
    ap.add_argument('--ref-bpm', type=float, help='BPM for the ref bars (default: --bpm)')
    ap.add_argument('--ref-pull', type=float, nargs=2, metavar=('START', 'END'),
                    help='pull window for the ref (default: auto), e.g. 10.2 11.6 for the Magnus reveal')
    ap.add_argument('--offset', type=float, default=0.0, help='time of bar 1 downbeat (s)')
    ap.add_argument('--peak-bar', type=int, help='1-based bar that must have the most cuts and the highest '
                                                 'mean gray |d| of the --montage-bars (event-binned bars)')
    ap.add_argument('--montage-bars', default=MONTAGE_BARS,
                    help=f'1-based bars the peak bar is compared with, e.g. 1-4 or 2-6 (default {MONTAGE_BARS})')
    ap.add_argument('--event-offset-frames', type=int, default=EVENT_OFFSET,
                    help='visual events are drawn this many frames before the audio beat; gate bars are '
                         f'binned from (beat frame - this) (default {EVENT_OFFSET})')
    ap.add_argument('--skip', default='', help='comma list of: flash,xsim,flow')
    ap.add_argument('--flashcheck', default=FLASHCHECK)
    a = ap.parse_args(argv)
    skip = set(s.strip() for s in a.skip.split(',') if s.strip())
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    log = lambda s: print(s, file=sys.stderr, flush=True)
    R = analyze(a.video, a.bpm, out, pull=a.pull, offset=a.offset, skip=skip, flashcheck=a.flashcheck, log=log,
                event_offset=a.event_offset_frames)
    ref = ref_dir = None
    if a.ref:
        ref_dir = os.path.join(out, 'ref')
        ref = analyze(a.ref, a.ref_bpm or a.bpm, ref_dir, pull=a.ref_pull, offset=0.0,
                      skip=skip | {'flash'}, sheets_on=False, log=log, event_offset=a.event_offset_frames)
    md = report(R, out, a.peak_bar, ref, ref_dir, montage_bars=a.montage_bars)
    with open(os.path.join(out, 'qc.md'), 'w') as fh:
        fh.write(md + '\n')
    print(md)
    return R


if __name__ == '__main__':
    main()
