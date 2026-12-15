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

# arrangements written as a seamless loop: the reverb/delay tail is folded back onto the start, so the
# file is exactly S.len seconds and frames 0 and 1 meet without a click (render3 uses A3 this way)
LOOP_SONGS = {'A3_chipfunk_loop6_120'}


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


# ---------------------------------------------------------------- D: HOOK-CHIP (earworm rebuild)
# Structural lessons from the user's reference track (analysed, not copied):
#   ~132 BPM, major key, I-vi-IV-iv loop (the minor iv is the bittersweet 'sigh'),
#   2-bar call/response hook: repeated-note dotted-8th stabs -> held high note + zigzag fall
#   (a straight scale run matched Joy to the World on 5 intervals in the soundalike check),
#   3-3-2 groove, hard full-mix stutter gates and a silent 16th right before big downbeats.
# (step16, semitones above tonic, length in 16ths)
HOOK_CALL = [(0, 7, 2), (3, 7, 2), (6, 7, 2), (9, 7, 2), (12, 9, 1), (14, 11, 2)]           # G G G G  A B ->
HOOK_RESP = [(0, 16, 3), (3, 12, 1), (4, 14, 2), (6, 11, 1), (7, 7, 3), (10, 9, 2), (12, 4, 4)]  # E C D B G A E (zigzag fall)
HOOK_CALL2 = [(0, 9, 2), (3, 9, 2), (6, 9, 2), (9, 9, 2), (12, 10, 1), (14, 12, 2)]         # A A A A  Bb C ->
HOOK_SIGH = [(0, 15, 3), (3, 12, 1), (4, 14, 2), (6, 10, 1), (7, 7, 3), (10, 8, 2), (12, 7, 4)]  # Eb C D Bb G Ab G
HOOK_CHORDS = {'I': [0, 4, 7], 'vi': [-3, 0, 4], 'IV': [-7, -3, 0], 'iv': [-7, -4, 0]}
HOOK_ROOTS = {'I': -24, 'vi': -27, 'IV': -31, 'iv': -31}


def _groove(S, bar, T, chord, energy=1.0, hats_open=False):
    base = bar * 16
    root = T + HOOK_ROOTS[chord]
    for k in (0, 3, 6, 8, 11, 14):                     # 3+3+2 kick, sub follows
        S.add('drums', 'kick', S.s(base + k), gain=(0.8 if k in (0, 8) else 0.5) * energy)
        S.add('sub', 'sub', S.s(base + k), root + (12 if k in (6, 14) else 0), S.s(2), 0.32)
        S.add('bass', 'bass', S.s(base + k), root + 12, S.s(1.5), 0.3)      # audible on phone speakers
    for k in (4, 12):
        S.add('drums', 'clap', S.s(base + k), gain=0.9)
        S.add('drums', 'snare', S.s(base + k), gain=0.35)
    for k in range(16):
        S.add('hats', 'hat', S.s(base + k), gain=(0.45 if k % 2 else 0.2) * energy, pan=0.3)
    if hats_open:
        for k in (2, 6, 10, 14):
            S.add('hats', 'ohat', S.s(base + k), gain=0.32, pan=-0.3)
    ch = HOOK_CHORDS[chord]
    for k in range(0, 16, 2):                          # off-beat chord stabs
        S.add('arp', 'arp', S.s(base + k + 1), T + ch[(k // 2) % 3], S.s(0.8), 0.16, -0.4)


def _pad(S, bar, T, chord, gain=0.11, beats=4, start=0):
    for c in HOOK_CHORDS[chord]:
        S.add('pad', 'lead', S.s(bar * 16 + start), T - 12 + c, S.s(beats * 4) * 0.95, gain, (c % 3 - 1) * 0.3,
              duty=0.5, vib=0.04)


def hook_chip8(bpm=132):
    """[0] hook solo  [1-4] drop: I vi IV iv  [5] peak (I, octave up, stutter)  [6] breakdown IV->iv = reveal
    [7] the click on I + sting, then quiet -> loops into [0]"""
    S = Song(bpm, 8)
    T = n2m('C5')
    S.intro_hits = [st / 4 for st, _, _ in HOOK_CALL]           # the animatic syncs Clawd's arms to these
    # bar 0: the call, alone (plus a pad so the key is clear), build at the end
    play_motif(S, 0, T, HOOK_CALL, 'lead', 0.85, duty=0.125)       # thin pulse = close-up; widens as the camera pulls out
    _pad(S, 0, T, 'I', 0.07)
    S.add('sub', 'sub', S.s(14), T + HOOK_ROOTS['I'], S.s(1), 0.5)  # 808 pickup an 8th early: the downbeat lands
    S.add('fx', 'riser', S.s(8), None, S.s(8), 0.5)
    for st in (12, 13, 14):
        S.add('drums', 'snare', S.s(st), gain=0.3 + 0.12 * (st - 12))
    S.gates.append((S.s(15), S.s(16), 0, 0.0))                  # silent 16th right before the drop
    # bars 1-4: the loop
    plan = [(1, 'I', HOOK_CALL), (2, 'vi', HOOK_RESP), (3, 'IV', HOOK_CALL2), (4, 'iv', HOOK_SIGH)]
    for bar, chord, notes in plan:
        _groove(S, bar, T, chord)
        _pad(S, bar, T, chord)
        play_motif(S, bar, T, notes, 'lead', 0.9, duty=0.25 if bar < 3 else 0.375)
        play_motif(S, bar, T + 12, notes, 'arp', 0.22, duty=0.125)          # sparkle octave
    # bar 5: peak, the call an octave up with a third below, last two beats stutter-gated
    _groove(S, 5, T, 'I', 1.1, hats_open=True)
    _pad(S, 5, T, 'I')
    play_motif(S, 5, T + 12, HOOK_CALL, 'lead', 0.75, duty=0.5, harmony=MAJ, hgain=0.5)
    for st in range(8, 16):
        S.add('drums', 'snare', S.s(5 * 16 + st), gain=0.25 + 0.05 * (st - 8))
    S.gates.append((S.s(5 * 16 + 8), S.s(6 * 16), S.s(1), 0.55))       # 16th chops on beats 3-4
    # bar 6: breakdown / reveal: drums out, IV -> iv (the sigh) under a soft falling line
    base = 6 * 16
    S.add('drums', 'kick', S.s(base), gain=0.7)
    S.add('sub', 'sub', S.s(base), T + HOOK_ROOTS['IV'], S.s(16), 0.3)
    _pad(S, 6, T, 'IV', 0.12, beats=2)
    _pad(S, 6, T, 'iv', 0.12, beats=2, start=8)
    for st, semi, ln in HOOK_RESP[:5]:
        S.add('arp', 'arp', S.s(base + st), T + 12 + semi, S.s(ln) * 0.9, 0.22, 0.2, duty=0.25)
    for st, semi, ln in HOOK_SIGH[:4]:
        S.add('arp', 'arp', S.s(base + 8 + st // 2), T + 12 + semi, S.s(1), 0.2, -0.2, duty=0.25)
    S.add('fx', 'riser', S.s(base), None, S.s(16), 0.7)
    S.add('sub', 'sub', S.s(base + 14), T + HOOK_ROOTS['I'], S.s(1), 0.5)  # pickup into the click
    S.gates.append((S.s(base + 15), S.s(base + 16), 0, 0.0))         # silence, then the click
    # bar 7: the click: everything lands on I, the call once more, level-up sting, then air -> loop
    base = 7 * 16
    S.add('drums', 'kick', S.s(base), gain=1.0); S.add('drums', 'clap', S.s(base), gain=1.0)
    S.add('sub', 'sub', S.s(base), T - 24, S.s(6), 0.45)
    _pad(S, 7, T, 'I', 0.1, beats=3)
    play_motif(S, 7, T, HOOK_CALL[:4], 'lead', 0.8, duty=0.25)
    sting(S, 7, T, major=True)
    return S, {'lead': (0.22, 0.28), 'pad': (0.45, 0.1), 'arp': (0.25, 0.15), 'fx': (0.35, 0.3),
               'drums': (0.08, 0), 'bass': (0.0, 0.0)}


SONGS['D_hookchip8_132'] = hook_chip8


# ---------------------------------------------------------------- A loop: 6-bar, 120 BPM, the seam IS the drop
def chip_funk_loop6(bpm=120):
    """Song A re-arranged for a 12 s loop (critiques 20/21): the file starts ON the drop and ends with the
    pre-drop devices (low end out, 808 pickup, a silent 16th), so every loop restart lands a drop.
    [0] drop Am CALL  [1] F RESP  [2] G CALL  [3] peak Am RESP +12  [4] breakdown = pull-back  [5] click + sting
    The 'bli-blip' sonic logo hits on every bar downbeat, 1:1 with Clawd's both-arms-up snap."""
    S = Song(bpm, 6)
    A = n2m('A4')
    roots = [A - 24, A - 28, A - 26, A - 24]                  # Am F G Am
    chords = [[0, 3, 7], [-4, 0, 3], [-2, 2, 5], [0, 3, 7]]

    def stab(bar):
        S.add('fx', 'blip', S.s(bar * 16), A + 12, 0.06, 0.6, -0.2)
        S.add('fx', 'blip', S.s(bar * 16 + 1), A + 19, 0.06, 0.6, 0.2)

    for b in range(4):
        base = b * 16
        root = roots[b]
        peak = b == 3
        stab(b)
        for k in (0, 3, 6, 8, 11, 14):
            S.add('drums', 'kick', S.s(base + k), gain=0.85 if k == 0 else (0.75 if k == 8 else 0.5))
            S.add('sub', 'sub', S.s(base + k), root + (12 if k in (6, 14) else 0), S.s(2), 0.3)
        for k in (4, 12):
            S.add('drums', 'clap', S.s(base + k), gain=0.9)
            S.add('drums', 'snare', S.s(base + k), gain=0.35)
        for k in range(16):
            S.add('hats', 'hat', S.s(base + k), gain=(0.5 if k % 2 else 0.25) * (1.2 if peak else 1), pan=0.3)
        if peak:
            for k in (2, 6, 10, 14):
                S.add('hats', 'ohat', S.s(base + k), gain=0.35, pan=-0.3)
        notes = CALL_MIN if b % 2 == 0 else RESP_MIN
        play_motif(S, b, A + (12 if peak else 0), notes, 'cowbell', 1.7 if not peak else 1.2)
        play_motif(S, b, A - 12, notes, 'lead', 0.38, duty=0.125)
        for k in range(0, 16, 2):
            c = chords[b][(k // 2) % 3]
            S.add('arp', 'arp', S.s(base + k + 1), A + c, S.s(0.8), 0.18, -0.4)
    # bar 4: breakdown = the pull-back (drums out, F -> G glide, soft call, riser, snare pickup)
    base = 4 * 16
    S.add('drums', 'kick', S.s(base), gain=0.7)
    S.add('sub', 'sub', S.s(base), A - 28, S.s(8), 0.32)
    S.add('sub', 'sub', S.s(base + 8), A - 26, S.s(8), 0.32, glide_from=A - 28)
    for st, semi, ln in CALL_MIN:
        S.add('cowbell', 'cowbell', S.s(base + st), A + semi, 0.1, 0.9 * (0.6 + 0.4 * st / 16))
    S.add('fx', 'riser', S.s(base), None, S.s(16), 0.75)
    for st in (14, 15):
        S.add('drums', 'snare', S.s(base + st), gain=0.5)
    # bar 5: the click (full hit + logo), the call once more, level-up sting, then the pre-drop -> loop
    base = 5 * 16
    S.add('drums', 'kick', S.s(base), gain=1.0); S.add('drums', 'clap', S.s(base), gain=1.0)
    S.add('sub', 'sub', S.s(base), A - 24, S.s(6), 0.45)
    stab(5)
    play_motif(S, 5, A, CALL_MIN[:4], 'cowbell', 1.6)
    for i, c in enumerate([0, 3, 7, 12, 15, 19, 24]):
        S.add('fx', 'arp', S.s(base + 8) + i * S.s(0.5), A + c, S.s(0.5), 0.5, (i % 2) * 0.4 - 0.2, duty=0.25)
    S.add('fx', 'lead', S.s(base + 12), A + 24, S.s(1.8), 0.7, 0, duty=0.5)
    S.add('sub', 'sub', S.s(base + 14), A - 24, S.s(0.8), 0.5)            # 808 pickup (the only low end)
    S.add('drums', 'snare', S.s(base + 14), gain=0.4)
    S.gates.append((S.s(base + 15), S.s(base + 16), 0, 0.0))             # a silent 16th, then the loop's drop
    return S, {'cowbell': (0.25, 0.25), 'lead': (0.3, 0.3), 'arp': (0.2, 0.1), 'fx': (0.35, 0.3), 'drums': (0.08, 0)}


SONGS['A3_chipfunk_loop6_120'] = chip_funk_loop6


if __name__ == '__main__':
    # write every sketch (this block used to sit above A2/D/A3, so the CLI only produced the first three)
    import shutil, subprocess
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    os.makedirs(out, exist_ok=True)
    for name, fn in SONGS.items():
        S, sends = fn()
        wav = os.path.join(out, name + '.wav')
        S.write(wav, sends, loop=name in LOOP_SONGS)
        if shutil.which('ffmpeg'):          # the renderers read drafts/bgm/*.mp3
            br = '256k' if name in LOOP_SONGS else '192k'   # loop track: a little more headroom
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-codec:a', 'libmp3lame',
                            '-b:a', br, os.path.join(out, name + '.mp3')], check=True)
        print(name, f'{S.len:.2f}s @ {S.bpm} BPM')
