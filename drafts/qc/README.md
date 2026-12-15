# drafts/qc

`src/qc.py`가 만드는 QC 산출물이 이 폴더에 쌓인다(영상·컨택트시트·PSNR 로그). 용량이 커서
`.gitignore`로 제외하고, 이 README만 저장소에 남긴다.

```sh
.venv/bin/python src/render3.py drafts/qc/B_prime_hue.mp4 --palette hue
.venv/bin/python src/qc.py drafts/qc/B_prime_hue.mp4 --bpm 120 --out drafts/qc/qc_bprime --peak-bar 4
```

## 2026-12-16 B-prime(hue) 렌더 결과

| gate | 측정 | 결과 |
|---|---|---|
| format 1080x1080 / 30fps / bt709 | 1080x1080 30fps bt709/bt709/bt709 tv | PASS |
| drop (f1 vs f0, dE76>10) | 90.8% px, mean dE 21.6 | PASS |
| first 1.0s visible events (>=3) | 5 (f1, f7, f14, f22, f29) | PASS |
| every cut mean dE76 >= 20 | 10 cuts, min 21.6 (f1) | PASS |
| peak bar cuts (bar 4 of 1-4) | 2 / 2 / 2 / 4 | PASS |
| flashcheck (WCAG 2.3.1, 2x loop) | general 0, red 0 | PASS |
| loop seam (<=0.1% px) | 0.04% px, mean 0.14 | PASS |
| pull flow mean <= 18 / p95 <= 32 px/f | 13.7 / 24.3 | PASS |
| premise: first cut after drop <= f15 | f29 (0.97s) | FAIL |
| longest still stretch <= 15 frames | 22 frames (f339-f0) | FAIL |
| peak bar 4 highest mean gray \|d\| | bar 4 1.57 vs bar 2 2.00 | FAIL |
| X-sim 480@768k pull min PSNR >= 38dB | 33.2 | FAIL |
