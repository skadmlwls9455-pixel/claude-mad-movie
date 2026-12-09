"""Storyboard images for the decision page (drafts/board/*.png)."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
import clawd as C
import bgs
from render import Anim
from render2 import Anim2, SCHED2

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'drafts', 'board')
os.makedirs(OUT, exist_ok=True)
FONT = ImageFont.truetype(os.path.join(HERE, 'fonts', 'Galmuri11.ttf'), 22)
FONTB = ImageFont.truetype(os.path.join(HERE, 'fonts', 'Galmuri11-Bold.ttf'), 22)
BG = (20, 20, 19); IV = (240, 238, 230); MUTED = (150, 150, 146)


def strip(frames, labels, path, w=300, cols=None, title=None):
    cols = cols or len(frames)
    rows = (len(frames) + cols - 1) // cols
    top = 50 if title else 0
    im = Image.new('RGB', (cols * (w + 16) + 16, top + rows * (w + 64) + 16), BG)
    d = ImageDraw.Draw(im)
    if title:
        d.text((16, 14), title, font=FONTB, fill=IV)
    for i, (f, lab) in enumerate(zip(frames, labels)):
        x = 16 + (i % cols) * (w + 16); y = top + 16 + (i // cols) * (w + 64)
        im.paste(f.convert('RGB').resize((w, w), Image.LANCZOS), (x, y))
        for j, line in enumerate(lab.split('\n')):
            d.text((x, y + w + 6 + j * 24), line, font=FONT if j else FONTB, fill=IV if j == 0 else MUTED)
    im.save(path)


def v2_timeline():
    A = Anim2()
    pts = [(0.05, 'bar 0', '첫 프레임부터 훅'), (2.0, 'bar 0', '팔로 모티프 연주'), (3.8, 'bar 0 끝', '선글라스 낙하'),
           (5.0, 'bar 1', '드롭: 책상부터 + 줌 시작'), (9.0, 'bar 2', '2박마다 교체'), (17.0, 'bar 4', '실험실 지나 지구로'),
           (21.5, 'bar 5', '피크: 1박 교체'), (24.6, 'bar 6', '은하가 배 블록으로'), (26.0, 'bar 6', '정중앙 ×10 리빌'),
           (27.6, 'bar 6 끝', '거대 Clawd'), (29.0, 'bar 7', '딸깍 + 홀드'), (31.9, '끝', '= 첫 프레임 (루프)')]
    frames, labels = [], []
    for b, a, c in pts:
        frames.append(A.frame(b * A.spb)); labels.append(f'{b * A.spb:.1f}s · {a}\n{c}')
    strip(frames, labels, os.path.join(OUT, 'v2_timeline.png'), w=260, cols=6,
          title=f'V2 · 8마디 {32 * A.spb:.1f}초 · {A.bpm} BPM (BGM A) · 매그너스식 리빌 + 무한 루프')


def endings():
    frames, labels = [], []
    for end, b, lab in (('swarm', 22.6, 'E1 군단\nClawd가 7x7로 증식'), ('mosaic', 22.6, 'E2 모자이크\n업적 타일로 된 거대 Clawd'),
                        ('terminal', 22.6, 'E3 터미널\n다 터미널 안이었다 + 프롬프트')):
        A = Anim('A_chipfunk_130', end, size=1080, notext=True)
        frames.append(A.frame(b * A.spb)); labels.append(lab)
    strip(frames, labels, os.path.join(OUT, 'endings.png'), w=340, title='엔딩 3안 (텍스트 없는 버전)')


def scenes():
    names = [n for _, n in SCHED2]
    lab = {'space': '우주/로켓', 'terminal': '테스트 통과', 'mars': '화성 로버 경로', 'dna': 'DNA/바이오',
           'chalkboard': '야코비안 반례', 'golden_gate': '금문교', 'vending': 'Project Vend',
           'handheld': 'Claude Plays…', 'galaxy': '은하', 'atom': '원자/물리', 'datacenter': '데이터센터',
           'chart': '벤치마크 SOTA'}
    frames = [bgs.render(n, 1.3, 540) for n in names]
    strip(frames, [lab[n] + '\n' + n for n in names], os.path.join(OUT, 'scenes_color.png'), w=220, cols=6,
          title='업적 배경 12종 (컬러)')
    frames = [bgs.render(n, 1.3, 540, mono='muted') for n in names]
    strip(frames, [lab[n] + '\n' + n for n in names], os.path.join(OUT, 'scenes_muted.png'), w=220, cols=6,
          title='업적 배경 12종 (중간안: 채도만 낮춤, 오렌지가 가장 큰 색)')
    frames = [bgs.render(n, 1.3, 540, mono=True) for n in names]
    strip(frames, [lab[n] + '\n' + n for n in names], os.path.join(OUT, 'scenes_mono.png'), w=220, cols=6,
          title='업적 배경 12종 (통일 팔레트: 오렌지는 Clawd 전용)')


def moves():
    P = [('기본', C.front()), ('팔 교차 A', C.front('up', 'down')), ('팔 교차 B', C.front('down', 'up')),
         ('스쿼트', C.front('low', 'low', 'squat', 'shades')), ('스텝', C.front('up', 'down', 'step_l', 'shades')),
         ('승리', C.front('raise', 'raise', 'stand', 'shades'))]
    spin = C.spin_frames()
    P += [('회전 ' + str(i + 1), f) for i, f in enumerate(spin[1:5])]
    frames, labels = [], []
    for lab, (rows, anc, ex) in P:
        im = Image.new('RGBA', (300, 300), BG + (255,))
        C.draw_sprite(im, rows, anc, 150, 150 + 4 * 18, 18, extras=ex)
        frames.append(im); labels.append(lab)
    strip(frames, labels, os.path.join(OUT, 'moves.png'), w=180, cols=10,
          title='춤 어휘: 팔 1칸 교차 + 바운스 + 2마디마다 회전, 드롭에서 선글라스')


def hooks():
    """piano roll: old motif (A) vs the new earworm hook (D)"""
    import songs
    from synth import n2m
    NAMES = 'C C# D D# E F F# G G# A A# B'.split()
    FLAT = {'C#': 'Db', 'D#': 'Eb', 'G#': 'Ab', 'A#': 'Bb'}
    cell, row, lo, hi = 20, 16, n2m('D5'), n2m('F#6')
    panels = [('A 칩펑크 (이전): 펜타토닉이 위아래로 돌아다님, 화음 Am-F-G', n2m('A4'),
               [('Am', songs.CALL_MIN), ('Am', songs.RESP_MIN), ('F', songs.CALL_MIN), ('G', songs.RESP_MIN)], False),
              ('D 훅 칩 (새): 같은 음 연타 → 높은 음에서 지그재그 하강, 4마디째만 단조로 꺾임', n2m('C5'),
               [('C', songs.HOOK_CALL), ('Am', songs.HOOK_RESP), ('F', songs.HOOK_CALL2), ('Fm', songs.HOOK_SIGH)], True)]
    W = 16 + 64 * cell + 16 + 60
    H = len(panels) * ((hi - lo + 1) * row + 110) + 60
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    d.text((16, 14), '훅 모양 비교 (4마디, 16분음표 격자)', font=FONTB, fill=IV)
    small = ImageFont.truetype(os.path.join(HERE, 'fonts', 'Galmuri9.ttf'), 13)
    y0 = 60
    for title, tonic, bars, new in panels:
        d.text((16, y0), title, font=FONT, fill=C.ORANGE if new else MUTED)
        top = y0 + 40; x0 = 76
        for m in range(lo, hi + 1):
            y = top + (hi - m) * row
            if NAMES[m % 12] in ('C', 'E', 'G'):
                d.text((16, y), NAMES[m % 12] + str(m // 12 - 1), font=small, fill=MUTED)
            d.line([(x0, y + row), (x0 + 64 * cell, y + row)], fill=(32, 32, 30))
        for bi, (chord, notes) in enumerate(bars):
            bx = x0 + bi * 16 * cell
            d.line([(bx, top), (bx, top + (hi - lo + 1) * row)], fill=(70, 70, 66), width=2)
            sigh = new and chord == 'Fm'
            d.text((bx + 6, top + (hi - lo + 1) * row + 6), chord, font=FONTB, fill=C.ORANGE if sigh else IV)
            for st, semi, ln in notes:
                m = tonic + semi
                x = bx + st * cell; y = top + (hi - m) * row
                col = C.ORANGE if new else (120, 120, 116)
                if sigh and NAMES[m % 12] in ('G#', 'D#', 'A#'):
                    col = (240, 238, 230)
                d.rectangle([x + 1, y + 1, x + ln * cell - 2, y + row - 1], fill=col)
                nm = NAMES[m % 12]; nm = FLAT.get(nm, nm) if (new and chord in ('F', 'Fm')) else nm
                d.text((x + 3, y - 15), nm, font=small, fill=MUTED)
        y0 = top + (hi - lo + 1) * row + 50
    im.save(os.path.join(OUT, 'hooks.png'))


def b2_timeline():
    from render3 import Anim3
    A = Anim3()
    pts = [(0, '0.0s · f0', '질감 포스터 = 썸네일'), (1, '0.03s · 드롭', '질감 벗겨짐 + 양팔 업'),
           (14, '0.5s', '오타 수정 (Helo → Hello)'), (29, '1.0s', '게임기'), (89, '3.0s', '칠판: 야코비안'),
           (149, '5.0s', '원자'), (179, '6.0s · 피크', '1박마다 컷 + 두 배속'), (224, '7.5s', '은하 (마지막 컷)'),
           (254, '8.5s · 풀백', '정중앙 ×5.6, 사다리꼴'), (276, '9.2s', '타일 = 업적, 주황 줄눈'),
           (299, '10.0s · 딸깍', '주황으로 + 양팔 업'), (359, '12.0s · 끝', '= f0 (픽셀 동일)')]
    frames, labels = [], []
    for f, a, c in pts:
        frames.append(A.frame_at(f)); labels.append(f'{a}\n{c}')
    strip(frames, labels, os.path.join(OUT, 'b2_timeline.png'), w=260, cols=6,
          title="B' · 6마디 12.0초 · 120 BPM (BGM A 루프 편곡) · 드롭에서 시작, 은하까지")


if __name__ == '__main__':
    v2_timeline(); b2_timeline(); endings(); scenes(); moves(); hooks()
    print('ok')
