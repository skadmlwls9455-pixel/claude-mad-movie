"""Tiny chiptune synth + sequencer (numpy). Original music only.

Channels follow NES/Game Boy logic (pulse 12.5/25/50 %, stepped triangle, noise)
plus an optional sub-808 for modern weight. Every sketch shares one 'Clawd theme'
motif so the sonic logo survives whichever genre is picked.
"""
import numpy as np
from scipy.signal import fftconvolve, lfilter
import soundfile as sf

SR = 44100
rng = np.random.default_rng(42)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


NOTE = {n: i for i, n in enumerate(['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'])}


def n2m(s):
    """'A4' -> 69, 'C#5' -> 73"""
    name, octv = (s[:-1], int(s[-1]))
    return 12 * (octv + 1) + NOTE[name]


# ------------------------------------------------------------ oscillators

def _blep(t, dt):
    y = np.zeros_like(t)
    m = t < dt
    x = t[m] / dt[m] if np.ndim(dt) else t[m] / dt
    y[m] = x + x - x * x - 1
    m2 = t > 1 - (dt if np.ndim(dt) == 0 else dt)
    x = (t[m2] - 1) / (dt[m2] if np.ndim(dt) else dt)
    y[m2] = x * x + x + x + 1
    return y


def phase_of(freq, n):
    f = np.broadcast_to(np.asarray(freq, dtype=float), (n,))
    ph = np.cumsum(f / SR) % 1.0
    return ph, f / SR


def pulse(freq, n, duty=0.5):
    ph, dt = phase_of(freq, n)
    y = np.where(ph < duty, 1.0, -1.0)
    y += _blep(ph, dt) - _blep((ph + 1 - duty) % 1.0, dt)
    return y * 0.5


def tri(freq, n, steps=16):
    ph, _ = phase_of(freq, n)
    y = 1 - 4 * np.abs(ph - 0.5)
    return np.round(y * (steps / 2)) / (steps / 2)


def noise(n, short=False):
    if short:   # metallic periodic noise (NES short mode feel)
        base = rng.choice([-1.0, 1.0], 93)
        idx = (np.arange(n) * 0.35).astype(int) % 93
        return base[idx]
    return rng.uniform(-1, 1, n)


def env(n, a=0.002, d=0.1, s=0.0, r=0.02, hold=None):
    """ADSR in seconds; hold = gate length (s) before release"""
    t = np.arange(n) / SR
    hold = n / SR if hold is None else hold
    e = np.where(t < a, t / max(a, 1e-6), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-6)))
    rel = t > hold
    e[rel] *= np.exp(-(t[rel] - hold) / max(r, 1e-6))
    return e


def onepole_lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    return lfilter([1 - a], [1, -a], x)


def onepole_hp(x, fc):
    return x - onepole_lp(x, fc)


# ------------------------------------------------------------ instruments
# each returns a mono numpy array

def inst_lead(m, dur, duty=0.25, vib=0.15, glide_from=None):
    n = int((dur + 0.08) * SR)
    t = np.arange(n) / SR
    f = mtof(m) * 2 ** ((vib * np.sin(2 * np.pi * 6 * t) * np.clip((t - 0.12) * 6, 0, 1)) / 12)
    if glide_from is not None:
        f *= 2 ** (((glide_from - m) * np.exp(-t / 0.03)) / 12)
    y = pulse(f, n, duty) * 0.7 + pulse(f * 1.003, n, duty) * 0.3
    return y * env(n, 0.003, 0.25, 0.55, 0.05, hold=dur)


def inst_cowbell(m, dur):
    """8-bit cowbell: two detuned pulses at a ~1.48 ratio (the 808 cowbell interval), short decay"""
    n = int(0.16 * SR)
    f = mtof(m)
    y = pulse(f, n, 0.125) * 0.55 + pulse(f * 1.48, n, 0.25) * 0.45
    return onepole_hp(y, 400) * env(n, 0.001, 0.055, 0.0)


def inst_arp(m, dur, duty=0.125):
    n = int((dur + 0.02) * SR)
    return pulse(mtof(m), n, duty) * env(n, 0.001, 0.06, 0.2, 0.02, hold=dur)


def inst_bass_tri(m, dur):
    n = int((dur + 0.02) * SR)
    return tri(mtof(m), n) * env(n, 0.002, 0.3, 0.8, 0.02, hold=dur)


def inst_sub808(m, dur, glide_from=None):
    n = int((dur + 0.05) * SR)
    t = np.arange(n) / SR
    f = mtof(m) * np.ones(n)
    if glide_from is not None:
        f = mtof(m) * 2 ** (((glide_from - m) * np.exp(-t / 0.06)) / 12)
    f = f * (1 + 1.5 * np.exp(-t / 0.015))       # click / punch
    ph = np.cumsum(f / SR)
    y = np.sin(2 * np.pi * ph)
    y = np.tanh(y * 1.8) / np.tanh(1.8)
    return y * env(n, 0.001, 0.5, 0.6, 0.04, hold=dur)


def inst_kick(_m=None, dur=0.25):
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    f = 48 + 170 * np.exp(-t / 0.035)
    ph = np.cumsum(f / SR)
    body = np.sin(2 * np.pi * ph) * np.exp(-t / 0.16)
    chip = tri(f * 1.0, n) * np.exp(-t / 0.05) * 0.4      # NES-ish triangle thump
    click = noise(n) * np.exp(-t / 0.003) * 0.25
    return np.tanh((body + chip + click) * 1.6) * 0.95


def inst_snare(_m=None, dur=0.2):
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    nz = onepole_hp(noise(n), 900) * np.exp(-t / 0.07)
    body = tri(190 * (1 + 0.6 * np.exp(-t / 0.02)), n) * np.exp(-t / 0.04) * 0.6
    return (nz * 0.8 + body) * 0.8


def inst_clap(_m=None, dur=0.2):
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    e = np.zeros(n)
    for k, o in enumerate((0, 0.009, 0.018)):
        e += (t >= o) * np.exp(-np.clip(t - o, 0, None) / (0.006 if k < 2 else 0.09))
    return onepole_hp(noise(n), 1000) * e * 0.55


def inst_hat(_m=None, dur=0.05, open_=False):
    n = int((0.22 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    y = onepole_hp(noise(n, short=False), 6000) * np.exp(-t / (0.08 if open_ else 0.012))
    return y * 0.45


def inst_squeak(m, dur):
    """chip 'bed squeak' for jersey club: fast falling pulse blip"""
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    f = mtof(m) * 2 ** ((7 * np.exp(-t / 0.02)) / 12)
    return pulse(f, n, 0.25) * env(n, 0.001, 0.05, 0.0) * 0.8


def inst_blip(m, dur):
    """Clawd 'voice': two-step rising pulse chirp (the sonic logo opener)"""
    n = int(0.09 * SR)
    return pulse(mtof(m), n, 0.5) * env(n, 0.001, 0.04, 0.3, 0.01, hold=0.06)


def inst_riser(_m, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    fc = 300 + 7000 * (t / dur) ** 2
    y = noise(n)
    out = np.zeros(n)
    blk = 512
    for i in range(0, n, blk):   # crude swept low-pass
        out[i:i + blk] = onepole_lp(y[i:i + blk], fc[i])
    return out * (t / dur) ** 1.5 * 0.5


INSTR = {
    'lead': inst_lead, 'cowbell': inst_cowbell, 'arp': inst_arp, 'bass': inst_bass_tri,
    'sub': inst_sub808, 'kick': inst_kick, 'snare': inst_snare, 'clap': inst_clap,
    'hat': lambda m, d: inst_hat(m, d), 'ohat': lambda m, d: inst_hat(m, d, True),
    'squeak': inst_squeak, 'blip': inst_blip, 'riser': inst_riser,
}


# ------------------------------------------------------------ song rendering
class Song:
    def __init__(self, bpm, bars, tail=1.2):
        self.bpm = bpm
        self.bars = bars
        self.spb = 60.0 / bpm               # seconds per beat
        self.len = bars * 4 * self.spb
        self.n = int((self.len + tail) * SR)
        self.buses = {}
        self.kicks = []
        self.gates = []                      # (t0, t1, period_s, duty): hard full-mix chops / dropouts

    def s(self, step):                       # 16th step -> seconds
        return step * self.spb / 4

    def add(self, bus, inst, t, m=None, dur=0.1, gain=1.0, pan=0.0, **kw):
        y = INSTR[inst](m, dur, **kw) * gain
        i = int(t * SR)
        if i >= self.n:
            return
        y = y[: self.n - i]
        L = self.buses.setdefault(bus, np.zeros((self.n, 2)))
        L[i:i + len(y), 0] += y * np.sqrt(0.5 * (1 - pan))
        L[i:i + len(y), 1] += y * np.sqrt(0.5 * (1 + pan))
        if inst == 'kick':
            self.kicks.append(t)

    def mix(self, sends=None, duck=('bass', 'sub', 'lead', 'arp', 'cowbell'), duck_amt=0.45):
        sends = sends or {}
        t = np.arange(self.n) / SR
        g = np.ones(self.n)
        for k in self.kicks:                 # sidechain pump
            m = t >= k
            g[m] *= 1 - duck_amt * np.exp(-(t[m] - k) / 0.09)
        out = np.zeros((self.n, 2))
        rev_in = np.zeros((self.n, 2)); dly_in = np.zeros((self.n, 2))
        for name, buf in self.buses.items():
            b = buf * (g[:, None] if name in duck else 1)
            out += b
            r, dl = sends.get(name, (0.0, 0.0))
            rev_in += b * r
            dly_in += b * dl
        # dotted-8th ping-pong delay
        d = int(self.spb * 0.75 * SR)
        dly = np.zeros_like(dly_in)
        for k in range(1, 5):
            src = dly_in[:-d * k] * (0.45 ** k)
            if len(src) == 0:
                break
            ch = k % 2
            dly[d * k:, ch] += src[:, 0] + src[:, 1]
        out += onepole_lp(dly.T, 4500).T * 0.5
        # synthetic plate reverb (decaying noise IR)
        ir_n = int(1.1 * SR)
        tt = np.arange(ir_n) / SR
        irL = rng.normal(0, 1, ir_n) * np.exp(-tt / 0.28)
        irR = rng.normal(0, 1, ir_n) * np.exp(-tt / 0.28)
        irL, irR = onepole_lp(irL, 5000), onepole_lp(irR, 5000)
        irL /= np.sqrt((irL ** 2).sum()); irR /= np.sqrt((irR ** 2).sum())
        out[:, 0] += fftconvolve(rev_in[:, 0], irL)[: self.n] * 0.5
        out[:, 1] += fftconvolve(rev_in[:, 1], irR)[: self.n] * 0.5
        # stutter gates / pre-drop dropouts (full mix, after fx, like a DJ gate)
        if self.gates:
            gg = np.ones(self.n)
            for a, b_, per, duty in self.gates:
                m = (t >= a) & (t < b_)
                ph = ((t[m] - a) % per) / per if per > 0 else np.ones(m.sum())
                gg[m] = (ph < duty).astype(float)
            k = int(0.002 * SR)
            gg = np.convolve(gg, np.ones(k) / k, mode='same')
            out *= gg[:, None]
        # master: gentle glue + soft clip + normalise
        out = onepole_hp(out.T, 25).T
        pk = np.max(np.abs(out)) + 1e-9
        out = np.tanh(out / pk * 1.6) / np.tanh(1.6)
        out *= 0.89 / (np.max(np.abs(out)) + 1e-9)
        return out

    def write(self, path, sends=None, loop=False):
        out = self.mix(sends)
        if loop:   # seamless loop: fold the reverb/delay tail back onto the start, cut to exactly len
            n = int(round(self.len * SR))
            tail = out[n:]
            out = out[:n].copy()
            out[:len(tail)] += tail[:n]
            out *= 0.89 / (np.max(np.abs(out)) + 1e-9)
        sf.write(path, out, SR, subtype='PCM_16')
