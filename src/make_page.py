"""Builds drafts/index.html — the storyboard + decision page (images inlined, media relative)."""
import base64, os, json, html

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, '..', 'drafts')
CONTENT = json.load(open(os.path.join(HERE, 'page_content.json'), encoding='utf-8'))


def b64(path, mime='image/png'):
    with open(os.path.join(D, path), 'rb') as f:
        return f'data:{mime};base64,' + base64.b64encode(f.read()).decode()


def esc(s):
    return html.escape(s)


def md_inline(s):
    """tiny markdown: **bold**, `code`"""
    s = esc(s)
    import re
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'`(.+?)`', r'<code>\1</code>', s)
    return s


CSS = """
:root{--bg:#141413;--panel:#1d1d1b;--line:#2e2e2b;--ink:#f0eee6;--muted:#a3a19a;--accent:#d97757;--ok:#8fbf9a}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Pretendard","Apple SD Gothic Neo","Noto Sans KR",Inter,system-ui,sans-serif}
.wrap{max-width:1120px;margin:0 auto;padding:40px 24px 80px}
h1{font-size:30px;line-height:1.25;margin:0 0 6px;letter-spacing:-.01em}
h2{font-size:21px;margin:48px 0 12px;padding-top:20px;border-top:1px solid var(--line)}
h3{font-size:16px;margin:22px 0 8px;color:var(--ink)}
p,li{color:#dcdad2}
.sub{color:var(--muted);margin:0 0 20px}
.rec{background:linear-gradient(90deg,rgba(217,119,87,.16),rgba(217,119,87,.04));border:1px solid rgba(217,119,87,.45);border-radius:10px;padding:16px 18px;margin:18px 0}
.rec b{color:var(--accent)}
.grid{display:grid;gap:16px}
.g2{grid-template-columns:repeat(auto-fill,minmax(330px,1fr))}
.g3{grid-template-columns:repeat(auto-fill,minmax(250px,1fr))}
.g4{grid-template-columns:repeat(4,1fr)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px}
.card h4{margin:2px 0 6px;font-size:15px}
.card p{margin:4px 0 0;font-size:14px;color:var(--muted)}
.card.star{border-color:rgba(217,119,87,.6)}
.tag{display:inline-block;font-size:12px;padding:1px 8px;border-radius:99px;background:rgba(217,119,87,.18);color:var(--accent);margin-left:6px;vertical-align:2px}
video,img.full{width:100%;border-radius:6px;display:block;background:#000;image-rendering:pixelated}
audio{width:100%;margin-top:6px}
img.board{width:100%;border-radius:8px;border:1px solid var(--line);image-rendering:auto}
table{width:100%;border-collapse:collapse;font-size:14px;margin:8px 0}
th,td{border-bottom:1px solid var(--line);padding:8px 8px;text-align:left;vertical-align:top}
th{color:var(--muted);font-weight:600}
code{background:#26261f;padding:1px 5px;border-radius:4px;font-size:13px}
.q{background:var(--panel);border:1px solid var(--line);border-left:3px solid var(--accent);border-radius:8px;padding:12px 16px;margin:12px 0}
.q .n{color:var(--accent);font-weight:700;margin-right:6px}
.q ul{margin:6px 0 0;padding-left:20px}
.q li{margin:2px 0}
.q li.r{color:var(--ink)}
.q li.r::after{content:" ← 추천";color:var(--accent);font-size:13px}
.why{color:var(--muted);font-size:14px;margin-top:6px}
.small{font-size:13px;color:var(--muted)}
.pill{display:inline-block;border:1px solid var(--line);border-radius:99px;padding:2px 10px;margin:3px 4px 3px 0;font-size:13px;color:#cfcdc5}
"""


def section(title, body):
    return f'<h2>{esc(title)}</h2>\n{body}\n'


def main():
    C = CONTENT
    parts = []
    parts.append(f"<h1>{esc(C['title'])}</h1><p class='sub'>{md_inline(C['subtitle'])}</p>")
    parts.append(f"<div class='rec'>{md_inline(C['recommendation'])}</div>")

    # videos
    cards = []
    for v in C['videos']:
        cls = 'card star' if v.get('star') else 'card'
        tag = f"<span class='tag'>{esc(v['tag'])}</span>" if v.get('tag') else ''
        cards.append(f"<div class='{cls}'><video src='animatic/{v['file']}#t={v.get('t', 4)}' controls loop playsinline preload='metadata'></video>"
                     f"<h4>{esc(v['name'])}{tag}</h4><p>{md_inline(v['desc'])}</p><p class='small'><code>drafts/animatic/{v['file']}</code></p></div>")
    parts.append(section('1. 시안 영상', f"<p>{md_inline(C['videos_intro'])}</p><div class='grid g2'>{''.join(cards)}</div>"))

    # boards
    b = ''.join(f"<h3>{esc(x['title'])}</h3><img class='board' src='{b64('board/' + x['file'])}'><p class='small'>{md_inline(x['note'])}</p>"
                for x in C['boards'])
    parts.append(section('2. 보드', b))

    # music
    cards = []
    for m in C['music']:
        cls = 'card star' if m.get('star') else 'card'
        tag = f"<span class='tag'>{esc(m['tag'])}</span>" if m.get('tag') else ''
        cards.append(f"<div class='{cls}'><h4>{esc(m['name'])}{tag}</h4><p>{md_inline(m['desc'])}</p>"
                     f"<audio src='bgm/{m['file']}' controls preload='none'></audio></div>")
    parts.append(section('3. 오리지널 BGM 스케치', f"<p>{md_inline(C['music_intro'])}</p><div class='grid g2'>{''.join(cards)}</div>"))

    # pack
    p = (f"<p>{md_inline(C['pack_intro'])}</p><div class='grid g4'>"
         f"<div class='card'><img class='full' style='background:#3b4f6e' src='{b64('pack/clawd-ship-128.gif', 'image/gif')}'><h4>128px 쉽잇 이모지 (시그니처)</h4><p>영상과 같은 1마디: 다운비트에 양팔 업 + 4족 탭. 120 BPM 8분음표</p></div>"
         f"<div class='card'><img class='full' style='background:#3b4f6e' src='{b64('pack/clawd-tap-128.gif', 'image/gif')}'><h4>128px 4족 탭</h4><p>다리 4개를 8분음표로 번갈아 탭 + 박마다 몸 바운스. 32px에서도 보이게 움직임을 3~4배로 키움</p></div>"
         f"<div class='card'><img class='full' style='background:#3b4f6e' src='{b64('pack/clawd-dance-128.gif', 'image/gif')}'><h4>128px 댄스 이모지</h4><p>투명 GIF, 슬랙·디스코드용</p></div>"
         f"<div class='card'><img class='full' style='background:#3b4f6e' src='{b64('pack/clawd-victory-sticker.png')}'><h4>승리 포즈 스티커</h4><p>정지 프레임 하나로 리액션 짤이 되게</p></div></div>")
    parts.append(section('4. 배포 팩 시안', p))

    # research
    rows = ''.join(f"<tr><td><b>{md_inline(r[0])}</b></td><td>{md_inline(r[1])}</td><td class='small'>{md_inline(r[2])}</td></tr>"
                   for r in C['insights'])
    refs = ''.join(f"<span class='pill'>{esc(x)}</span>" for x in C['ref_names'])
    parts.append(section('5. 레퍼런스 분석에서 가져온 것',
                         f"<p>{md_inline(C['insights_intro'])}</p><table><tr><th>원칙</th><th>시안에 반영한 방식</th><th>근거</th></tr>{rows}</table>"
                         f"<h3>분석한 레퍼런스</h3><div>{refs}</div>"))

    # decisions
    qs = []
    for i, q in enumerate(C['questions'], 1):
        lis = ''.join(f"<li class='{'r' if o.get('rec') else ''}'>{md_inline(o['t'])}</li>" for o in q['options'])
        qs.append(f"<div class='q'><span class='n'>Q{i}</span><b>{md_inline(q['q'])}</b><ul>{lis}</ul>"
                  f"<div class='why'>{md_inline(q['why'])}</div></div>")
    parts.append(section('6. 점검 질문', f"<p>{md_inline(C['questions_intro'])}</p>{''.join(qs)}"))

    # open source + next
    os_rows = ''.join(f"<tr><td><b>{esc(r[0])}</b></td><td>{md_inline(r[1])}</td><td class='small'>{esc(r[2])}</td></tr>" for r in C['opensource'])
    parts.append(section('7. 활용한 오픈소스와 제작 파이프라인',
                         f"<table><tr><th>이름</th><th>어디에 썼나</th><th>라이선스</th></tr>{os_rows}</table><p>{md_inline(C['pipeline'])}</p>"))
    parts.append(section('8. 정해지면 바로 착수할 것', '<ol>' + ''.join(f'<li>{md_inline(x)}</li>' for x in C['next']) + '</ol>'))
    parts.append(f"<p class='small' style='margin-top:40px'>{md_inline(C['footer'])}</p>")

    page = (f"<!DOCTYPE html><html lang='ko'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{esc(C['title'])}</title><style>{CSS}</style></head><body><div class='wrap'>{''.join(parts)}</div></body></html>")
    out = os.path.join(D, 'index.html')
    open(out, 'w', encoding='utf-8').write(page)
    print(out, len(page) // 1024, 'KB')


if __name__ == '__main__':
    main()
