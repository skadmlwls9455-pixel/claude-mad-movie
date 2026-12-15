# claude-mad-movie

Clawd 밈 애니매틱: 업적 배경이 비트에 맞춰 하드컷되고, 마지막에 화면이 거대한 Clawd의 배 블록이었다는
것이 드러나며 첫 프레임으로 되돌아가는 12초 루프 (B-prime, 120 BPM · 6마디 · 360프레임 · 1080x1080 30fps).

## 구성

| 파일 | 역할 |
|---|---|
| `src/clawd.py` | Clawd 스프라이트(포즈·회전·선글라스) 합성 |
| `src/bgs.py` | 업적 배경 13종 (180x180 논리 캔버스), 팔레트(`mono`/`muted`/`hue`), 모자이크 타일 |
| `src/render.py` | 기본 Anim 렌더러와 엔딩(군단/모자이크/터미널), ffmpeg 인코딩 명령 |
| `src/render2.py` | V2 8마디 버전 |
| `src/render3.py` | **B-prime 렌더러** (현재 메인) |
| `src/songs.py` / `src/synth.py` | 칩튠 BGM 합성 (`drafts/bgm/*.mp3` 생성) |
| `src/board.py` | 스토리보드 이미지 (`drafts/board/*.png`) |
| `src/pack.py` | 128px 이모지 GIF와 스티커 PNG (`drafts/pack/`) |
| `src/flashcheck.py` | WCAG 2.3.1 플래시 검사 (qc.py가 호출) |
| `src/qc.py` | 렌더 QC 게이트 → `qc.md` + 컨택트시트/이미지 |
| `src/verify.py` | 배경·타일·프레임·포맷·QC를 한 번에 검증 |

## 준비

Python 3.12, ffmpeg 7 이상이 필요하다. 파이썬 의존성은 저장소 안 venv에 설치한다.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

`ffmpeg`/`ffprobe`가 PATH에 있어야 한다. 광학 흐름(`opencv-python-headless`)이 없으면 QC에서
`--skip flow`로 건너뛸 수 있다.

## 렌더

```sh
.venv/bin/python src/render3.py drafts/qc/B_prime_hue.mp4 --palette hue
# 팔레트: hue(기본) | muted | mono / --shades (선글라스) / --song A3_chipfunk_loop6_120
```

결과물은 1080x1080 · 30fps · h264 yuv420p · BT.709(matrix/primaries/transfer) · AAC 48kHz다.
마지막 프레임이 첫 프레임과 픽셀 단위로 같아야 하며, 렌더러가 `seam identical (RGB master): True`를
출력하면 통과다.

> ffmpeg 8/9부터 `-color_primaries`/`-color_trc`가 libx264로 전달되지 않아 mp4에 색 태그가 비게 된다.
> 그래서 인코딩 명령에 `-x264-params colorprim=bt709:transfer=bt709:colormatrix=bt709`를 함께 준다.
> 이 줄이 빠지면 QC의 format 게이트에서 `bt709/unknown/unknown`으로 떨어진다.

## QC

```sh
.venv/bin/python src/qc.py drafts/qc/B_prime_hue.mp4 --bpm 120 --out drafts/qc/qc_bprime --peak-bar 4
```

`--out`은 작업 공간(디스크가 넉넉한 곳)으로 지정한다. 디코드 중간 산출물이 그 디렉터리에 임시로
쓰이므로 128MB짜리 `/tmp`에는 들어가지 않는다.

산출물: `qc.md`(게이트 표 + 측정 근거), `phone.png`/`crop169.png`(0.5초 간격 컨택트시트),
`thumb64.png`, `seam.png`, `loop2x.mp4`(플래시 검사용 2배 루프), `xsim_720.mp4`/`xsim_480.mp4`(X
재인코딩 시뮬레이션과 `psnr_*.txt`).

게이트(요약):

- format: 1080x1080 / 30fps / BT.709 태그
- premise·drop·first-1s events: 첫 1초 안의 컷과 사건 수
- still: 루프 이음새 포함 가장 긴 정지 구간 <= 15프레임
- cuts: 모든 컷의 평균 dE76 >= 20
- peak bar: montage 구간에서 컷 수/평균 |d| 최대
- flashcheck: WCAG 2.3.1, 2배 루프에서 1초당 전이 6회 이하
- loop seam: 마지막 프레임 == 첫 프레임
- flow: 풀백 구간 평균/95퍼센타일 광학 흐름
- X-sim: 480@768k 풀백 구간 최소 PSNR >= 38dB

`qc.py --skip flash,xsim,flow`로 무거운 단계를 건너뛸 수 있다. `src/flashcheck.py`는 단독 실행도 된다:
`python src/flashcheck.py VIDEO [--fps 30]`.

## 검증

```sh
.venv/bin/python src/verify.py                      # 렌더 + 포맷 + QC까지 전부
.venv/bin/python src/verify.py --video out.mp4      # 이미 렌더한 파일로 포맷/QC만
.venv/bin/python src/verify.py --skip-render        # 배경·타일·프레임만
```

확인 항목: 배경 13종이 180x180으로 렌더되고 `hue` 그레이드에서 프레임 평균 Y <= 0.10, 배경으로 쓰이는
10종은 밝은 선화(p99.9 Y >= 0.22)가 있고, 키 텍스트는 4.5:1 이상. 모자이크 타일 14종(미지원 이름
폴백 포함)이 12/24/48/96px에서 액센트와 스와치를 유지. Anim3 프레임이 1080x1080이고 비어 있지 않으며
포스터 프레임(344~359)이 0번과 동일. 렌더 결과가 위 포맷을 만족. `qc.py`가 끝까지 돌아 `qc.md`와
컨택트시트를 남기고 format/flashcheck/seam 게이트를 통과.

## 현재 B-prime 렌더의 게이트 현황 (2026-12-16)

통과: format, drop, first-1s events, cuts, peak-bar cuts, flashcheck, loop seam, flow(mean/p95).
미통과(창작 판단 필요):
`premise`(첫 배경 컷이 f29 — 2박 간격 설계라 f15 이내에 두 번째 배경이 없음),
`still`(홀드 구간 22프레임 정지), `peak bar 4 mean |d|`(bar 2가 더 높음),
`X-sim 480`(풀백 최소 PSNR 33.2dB, 얇은 줄눈과 고주파 타일 때문).
