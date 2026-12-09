"""Three original BGM sketches sharing the 'Clawd theme' motif.

All 6 bars: [0] hook intro  [1-4] drop  [5] tag + sonic-logo sting.
"""
import sys, os
from synth import Song, n2m

# (step16, semitones above tonic, length in 16ths)
CALL_MIN = [(0, 7, 2), (3, 10, 1), (4, 12, 2), (7, 15, 2), (10, 14, 1), (11, 12, 1), (12, 10, 2), (14, 7, 2)]
RESP_MIN = [(0, 7, 2), (3, 10, 1), (4, 12, 2), (7, 19, 3), (10, 17, 1), (11, 15, 1), (12, 14, 2), (14, 12, 2)]
CALL_MAJ = [(0, 7, 2), (3, 9, 1), (4, 12, 2), (7, 16, 2), (10, 14, 1), (11, 12, 1), (12, 9, 2), (14, 7, 2)]
RESP_MAJ = [(0, 7, 2), (3, 9, 1), (4, 12, 2), (7, 19, 3), (10, 17, 1), (11, 16, 1), (12, 14, 2), (14, 12, 2)]

MAJ = [0, 2, 4, 5, 7, 9, 11]
MIN = [0, 2, 3, 5, 7, 8, 10]


def third_below(semi, scale):
    """diatonic third below a scale tone (semitones above tonic)"""
    octv, pc = divmod(semi, 12)
    idx = scale.index(pc) if pc in scale else min(range(7), key=lambda i: abs(scale[i] - pc))
    j = idx - 2
    o = octv + (j // 7)
    return o * 12 + scale[j % 7]


def play_motif(S, bar, tonic, notes, inst='lead', gain=1.0, pan=0.0, harmony=None, hgain=0.4, **kw):
    base = bar * 16
    for st, semi, ln in notes:
        t = S.s(base + st)
        S.add(inst, inst, t, tonic + semi, S.s(ln) * 0.9, gain, pan, **kw)
        if harmony is not None:
            S.add('harm', 'arp' if inst != 'cowbell' else 'cowbell', t, tonic + third_below(semi, harmony),
                  S.s(ln) * 0.9, gain * hgain, -pan - 0.3)


def opener(S, tonic):
    """sonic logo: 'bli-blip!' rising fifth -> octave"""
    S.add('fx', 'blip', 0.0, tonic + 12, 0.06, 0.55, -0.2)
    S.add('fx', 'blip', S.s(1), tonic + 19, 0.06, 0.55, 0.2)


def sting(S, bar, tonic, major=False):
    """level-up arpeggio + final hit (end tag)"""
    base = bar * 16
    chord = [0, 4, 7, 12, 16, 19, 24] if major else [0, 3, 7, 12, 15, 19, 24]
    for i, c in enumerate(chord):
        S.add('fx', 'arp', S.s(base + 8) + i * S.s(0.5), tonic + c, S.s(0.5), 0.5, (i % 2) * 0.4 - 0.2, duty=0.25)
    S.add('fx', 'lead', S.s(base + 12), tonic + 24, S.s(3.5), 0.7, 0, duty=0.5)


# ---------------------------------------------------------------- A: CHIP-FUNK
def chip_funk():
    S = Song(130, 6)
    A = n2m('A4')
    opener(S, A)
    play_motif(S, 0, A, CALL_MIN, 'cowbell', 1.5)
    S.add('fx', 'riser', S.s(4), None, S.s(12), 0.6)
    for st in (12, 13, 14, 15):
        S.add('drums', 'snare', S.s(st), gain=0.35 + 0.12 * (st - 12))
    prog = [A - 24, A - 24, A - 28, A - 26]          # Am Am F G (808 roots)
    chords = [[0, 3, 7], [0, 3, 7], [-4, 0, 3], [-2, 2, 5]]
    for b in range(1, 5):
        base = b * 16
        root = prog[b - 1]
        for k in (0, 3, 6, 8, 11, 14):               # tamborzão-ish 3+3+2
            S.add('drums', 'kick', S.s(base + k), gain=0.75 if k in (0, 8) else 0.5)
            S.add('sub', 'sub', S.s(base + k), root + (12 if k in (6, 14) else 0), S.s(2), 0.3)
        for k in (4, 12):
            S.add('drums', 'clap', S.s(base + k), gain=0.9)
            S.add('drums', 'snare', S.s(base + k), gain=0.35)
        for k in range(16):
            S.add('hats', 'hat', S.s(base + k), gain=0.5 if k % 2 else 0.25, pan=0.3)
        play_motif(S, b, A, CALL_MIN if b % 2 else RESP_MIN, 'cowbell', 1.7)
        play_motif(S, b, A - 12, CALL_MIN if b % 2 else RESP_MIN, 'lead', 0.38, duty=0.125)
        for k in range(0, 16, 2):
            c = chords[b - 1][(k // 2) % 3]
            S.add('arp', 'arp', S.s(base + k + 1), A + c, S.s(0.8), 0.18, -0.4)
    base = 5 * 16
    S.add('drums', 'kick', S.s(base)); S.add('drums', 'clap', S.s(base))
    S.add('sub', 'sub', S.s(base), A - 24, S.s(4), 0.5)
    S.add('cowbell', 'cowbell', S.s(base), A + 12, 0.1, 1.0)
    sting(S, 5, A)
    S.add('drums', 'kick', S.s(base + 12)); S.add('sub', 'sub', S.s(base + 12), A - 24, S.s(4), 0.5)
    return S, {'cowbell': (0.25, 0.25), 'lead': (0.3, 0.3), 'arp': (0.2, 0.1), 'fx': (0.35, 0.3), 'drums': (0.08, 0)}


# ---------------------------------------------------------------- B: 8-BIT ANTHEM
def anthem():
    S = Song(150, 6)
    D = n2m('D5')
    opener(S, D)
    chords = [[0, 4, 7], [5, 9, 12], [-3, 0, 4], [-5, -1, 2]]    # D G Bm A
    for k in range(16):
        S.add('arp', 'arp', S.s(k), D + [0, 4, 7, 12][k % 4] - 12, S.s(0.9), 0.25 + 0.02 * k, 0.3)
    play_motif(S, 0, D - 12, CALL_MAJ, 'lead', 0.7, duty=0.5)
    S.add('fx', 'riser', S.s(0), None, S.s(16), 0.7)
    for st in range(8, 16):
        S.add('drums', 'snare', S.s(st), gain=0.2 + 0.07 * (st - 8))
    for b in range(1, 5):
        base = b * 16
        ch = chords[b - 1]
        for k in (0, 4, 8, 12):
            S.add('drums', 'kick', S.s(base + k), gain=0.95)
        for k in (4, 12):
            S.add('drums', 'snare', S.s(base + k), gain=0.75)
            S.add('drums', 'clap', S.s(base + k), gain=0.5)
        for k in (2, 6, 10, 14):
            S.add('hats', 'ohat', S.s(base + k), gain=0.45, pan=0.25)
        for k in range(16):
            S.add('hats', 'hat', S.s(base + k), gain=0.22, pan=-0.25)
        for k in range(0, 16, 2):
            S.add('bass', 'bass', S.s(base + k), D - 24 + ch[0] + (12 if k % 4 else 0), S.s(1.8), 0.8)
        for k in range(16):
            S.add('arp', 'arp', S.s(base + k), D + ch[k % 3] + (12 if (k // 3) % 2 else 0) - 12, S.s(0.8), 0.17, 0.35)
        play_motif(S, b, D - 12, CALL_MAJ if b % 2 else RESP_MAJ, 'lead', 0.85, duty=0.5, harmony=MAJ, hgain=0.45)
    base = 5 * 16
    S.add('drums', 'kick', S.s(base)); S.add('drums', 'snare', S.s(base)); S.add('hats', 'ohat', S.s(base), gain=0.6)
    for c in (0, 4, 7):
        S.add('harm', 'arp', S.s(base), D + c - 12, S.s(4), 0.3, duty=0.5)
    sting(S, 5, D - 12, major=True)
    S.add('drums', 'kick', S.s(base + 12))
    for c in (0, 4, 7, 12):
        S.add('harm', 'arp', S.s(base + 12), D + c - 12, S.s(4), 0.28, duty=0.25)
    return S, {'lead': (0.3, 0.25), 'harm': (0.3, 0.1), 'arp': (0.25, 0.15), 'fx': (0.35, 0.3), 'drums': (0.12, 0)}


# ---------------------------------------------------------------- C: JERSEY BOUNCE
def jersey():
    S = Song(140, 6)
    F = n2m('F5')
    opener(S, F)
    play_motif(S, 0, F - 12, CALL_MIN, 'lead', 0.75, duty=0.25)
    for k in (2, 6, 10):
        S.add('fx', 'squeak', S.s(k), F + 7, 0.1, 0.4, 0.3)
    S.add('fx', 'riser', S.s(8), None, S.s(8), 0.6)
    prog = [F - 24, F - 24, F - 28, F - 26]            # Fm Fm Db Eb
    patA = (0, 3, 6, 8, 12)
    patB = (0, 3, 6, 8, 10, 12, 13, 14, 15)             # the jersey 'run' at the end of the phrase
    for b in range(1, 5):
        base = b * 16
        pat = patA if b % 2 else patB
        for k in pat:
            S.add('drums', 'kick', S.s(base + k), gain=0.9 if k < 13 else 0.75)
            S.add('sub', 'sub', S.s(base + k), prog[b - 1], S.s(1.5), 0.48)
        for k in (4, 12):
            S.add('drums', 'clap', S.s(base + k), gain=1.0)
        for k in (2, 10):
            S.add('fx', 'squeak', S.s(base + k), F + 7 + (5 if b % 2 == 0 else 0), 0.1, 0.45, 0.3)
        for k in range(0, 16, 2):
            S.add('hats', 'hat', S.s(base + k + 1), gain=0.35, pan=-0.3)
        notes = CALL_MIN if b % 2 else RESP_MIN
        if b == 4:   # stutter chop on the last drop bar (vocal-chop feel)
            notes = [(0, 12, 1), (1, 12, 1), (2, 12, 1), (3, 12, 1), (4, 15, 2), (7, 19, 3), (10, 17, 1), (11, 15, 1), (12, 14, 2), (14, 12, 2)]
        play_motif(S, b, F - 12, notes, 'lead', 1.05, duty=0.25, harmony=MIN, hgain=0.35)
    base = 5 * 16
    S.add('drums', 'kick', S.s(base)); S.add('drums', 'clap', S.s(base)); S.add('sub', 'sub', S.s(base), F - 24, S.s(4), 0.8)
    sting(S, 5, F - 12)
    S.add('drums', 'kick', S.s(base + 12)); S.add('drums', 'clap', S.s(base + 12))
    return S, {'lead': (0.25, 0.3), 'harm': (0.25, 0.1), 'fx': (0.35, 0.3), 'drums': (0.1, 0)}


SONGS = {'A_chipfunk_130': chip_funk, 'B_anthem_150': anthem, 'C_jersey_140': jersey}

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    os.makedirs(out, exist_ok=True)
    for name, fn in SONGS.items():
        S, sends = fn()
        S.write(os.path.join(out, name + '.wav'), sends)
        print(name, f'{S.len:.2f}s @ {S.bpm} BPM')


# ---------------------------------------------------------------- A v2: 8-bar chip-funk (Magnus-informed)
def chip_funk8(bpm=122):
    """[0] hook  [1-4] drop  [5] peak  [6] breakdown = reveal bar (calm)  [7] the 'click' + poster hold + sting"""
    S = Song(bpm, 8)
    A = n2m('A4')
    opener(S, A)
    play_motif(S, 0, A, CALL_MIN, 'cowbell', 1.5)
    S.add('fx', 'riser', S.s(4), None, S.s(12), 0.6)
    for st in (12, 13, 14, 15):
        S.add('drums', 'snare', S.s(st), gain=0.35 + 0.12 * (st - 12))
    prog = [A - 24, A - 24, A - 28, A - 26, A - 24]          # Am Am F G Am
    chords = [[0, 3, 7], [0, 3, 7], [-4, 0, 3], [-2, 2, 5], [0, 3, 7]]
    for b in range(1, 6):
        base = b * 16
        root = prog[b - 1]
        peak = b == 5
        for k in (0, 3, 6, 8, 11, 14):
            S.add('drums', 'kick', S.s(base + k), gain=0.75 if k in (0, 8) else 0.5)
            S.add('sub', 'sub', S.s(base + k), root + (12 if k in (6, 14) else 0), S.s(2), 0.3)
        for k in (4, 12):
            S.add('drums', 'clap', S.s(base + k), gain=0.9)
            S.add('drums', 'snare', S.s(base + k), gain=0.35)
        for k in range(16):
            S.add('hats', 'hat', S.s(base + k), gain=(0.5 if k % 2 else 0.25) * (1.2 if peak else 1), pan=0.3)
        if peak:
            for k in (2, 6, 10, 14):
                S.add('hats', 'ohat', S.s(base + k), gain=0.35, pan=-0.3)
        notes = CALL_MIN if b % 2 else RESP_MIN
        play_motif(S, b, A + (12 if peak else 0), notes, 'cowbell', 1.7 if not peak else 1.2)
        play_motif(S, b, A - 12, notes, 'lead', 0.38, duty=0.125)
        for k in range(0, 16, 2):
            c = chords[b - 1][(k // 2) % 3]
            S.add('arp', 'arp', S.s(base + k + 1), A + c, S.s(0.8), 0.18, -0.4)
    # bar 6: breakdown (the reveal happens in this calm)
    base = 6 * 16
    S.add('drums', 'kick', S.s(base), gain=0.7)
    S.add('sub', 'sub', S.s(base), A - 28, S.s(8), 0.32)
    S.add('sub', 'sub', S.s(base + 8), A - 26, S.s(8), 0.32, glide_from=A - 28)
    for st, semi, ln in CALL_MIN:
        S.add('cowbell', 'cowbell', S.s(base + st), A + semi, 0.1, 0.9 * (0.6 + 0.4 * st / 16))
    S.add('fx', 'riser', S.s(base), None, S.s(16), 0.75)
    for st in (14, 15):
        S.add('drums', 'snare', S.s(base + st), gain=0.5)
    # bar 7: the click (full hit on the downbeat) + poster hold + sting, then silence -> loop
    base = 7 * 16
    S.add('drums', 'kick', S.s(base), gain=1.0); S.add('drums', 'clap', S.s(base), gain=1.0)
    S.add('sub', 'sub', S.s(base), A - 24, S.s(6), 0.45)
    play_motif(S, 7, A, CALL_MIN[:5], 'cowbell', 1.6)
    for k in (8,):
        S.add('drums', 'kick', S.s(base + k), gain=0.6)
    sting(S, 7, A)
    return S, {'cowbell': (0.25, 0.25), 'lead': (0.3, 0.3), 'arp': (0.2, 0.1), 'fx': (0.35, 0.3), 'drums': (0.08, 0)}


SONGS['A2_chipfunk8_122'] = chip_funk8
