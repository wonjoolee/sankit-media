#!/usr/bin/env python3
"""산킷 뉴스 한 장 카드(kit.html).  python3 pipeline/news_card.py <출력폴더> [YYYY-MM-DD]

디자인은 pipeline/assets/card_head.html 의 산킷 체계를 따른다.
종이 #F4F2EC · 먹 #141615 · 러스트 #8a5521 · 숫자와 라벨은 DejaVu Sans Mono.
"""
import glob, json, os, re, sys
from datetime import date

WD = ['월','화','수','목','금','토','일']

# 2026-11-28 운영자 지시: 뉴스 배경을 매일 다르게 — 운영자 드라이브의 산·스키장 사진(assets/news_bg).
# 날짜로 고르므로 같은 날은 같은 사진, 다음 날은 다음 사진(사진 수만큼 돌고 반복).
def _bright(path, floor=115):
    """2026-12-22: 어두운 배경은 그림자 덮개(shade)까지 얹히면 표지의 55% 이상이 검게 돼
    post_check(58절)에 걸린다. 12-21 뉴스가 bg27(평균 밝기 91)로 하루 종일 보류돼 못 나갔다.
    원본 평균 밝기가 floor 아래인 사진은 뉴스 배경으로 쓰지 않는다."""
    try:
        from PIL import Image
        h = Image.open(path).convert('L').resize((200, 250)).histogram()
        return sum(i * c for i, c in enumerate(h)) / float(sum(h)) >= floor
    except Exception:
        return True


def pick_bg(d0, outdir, lead=''):
    """표지 배경. 머리기사에 산 이름이 있으면 그 산 사진을 쓴다 (EDITORIAL 58-1).

    2026-12-14: 머리기사가 '제주 한라산 눈꽃버스'인데 배경은 외국 스키장이었다."""
    if os.environ.get('NEWS_NO_BG') == '1':
        return None
    if lead:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from ko_names import KO2EN
            import ensure_photo_post as epp
            for ko in sorted(KO2EN, key=len, reverse=True):
                if ko in lead:
                    hit = epp.pick_photo([ko, '겨울'])
                    if hit and _bright(hit[1]):
                        return os.path.relpath(hit[1], outdir)
                    break
        except Exception as e:
            print('머리기사 사진 찾기 실패:', e)
    bgs = sorted(glob.glob('assets/news_bg/*.jpg'))
    # 2026-12-16: 12~2월에는 겨울 사진만 쓴다 — 아니면 post_check 60절 계절 검사에 걸려
    # 뉴스 전체가 보류된다(12-15 bg45a 항공 사진으로 실제 보류). 설명은 assets/news_bg/index.json.
    if d0.month in (12, 1, 2):
        try:
            import json as _j
            _idx = _j.load(open('assets/news_bg/index.json', encoding='utf-8'))
            _w = [b for b in bgs if any(w in _idx.get(os.path.basename(b), {}).get('query', '')
                                        for w in ('겨울', 'snow', '설경', 'ski'))]
            bgs = _w or bgs
        except Exception as e:
            print('news_bg 색인 읽기 실패:', e)
    bgs = [b for b in bgs if _bright(b)] or bgs
    if not bgs:
        return None
    return os.path.relpath(bgs[d0.toordinal() % len(bgs)], outdir)

BG_CSS = '''
.card.photo{{background:#141615;color:#F4F2EC}}
.card.photo .bgimg{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.card.photo .shade{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(14,16,15,.12) 0%,rgba(14,16,15,.32) {h1}px,rgba(14,16,15,.76) {h2}px,rgba(14,16,15,.82) 100%)}}
.card.photo .rule{{background:#F4F2EC}}
.card.photo .kick,.card.photo .sec,.card.photo .no{{color:#F2C94C}}
.card.photo .sec span::after{{background:rgba(244,242,236,.28)}}
.card.photo u{{color:#fff}}
.card.photo .head,.card.photo .wm,.card.photo .kit{{text-shadow:0 2px 14px rgba(0,0,0,.45)}}
.card.photo .foot{{color:rgba(244,242,236,.75);border-top-color:#F4F2EC}}
'''

def lead_line(lines):
    """썸네일에 들어갈 머리기사 한 줄 (2026-12-14 운영자 지적).

    피드 격자에서 뉴스 칸이 깨알 글씨 덩어리로 보였다. 12월 발행의 36%가
    뉴스인데 평균 좋아요는 9.2 로 최하위였다. 읽히지 않는 표지는 눌리지 않는다.
    목록은 둘째 장으로 민다."""
    body = [l for l in lines if not l.startswith('## ')]
    if not body:
        return '', ''

    def score(l):
        """국내 소식과 '가서 할 수 있는 일'을 앞세운다.

        2026-12-14: 처음엔 낱말만 보고 골라서 '고자, 비버크릭 여자 슈퍼G 우승'
        이 머리기사가 됐다. 한국 독자의 계획을 바꾸지 않는 소식이다.
        같은 날 목록에 '제주 한라산 눈꽃버스 12.19 첫 출발'이 있었다."""
        sc = 0
        if '🇰🇷' in l:
            sc += 10                      # 국내 소식
        if re.search(r'\d{1,2}\.\d{1,2}', l):
            sc += 6                       # 날짜가 박혀 있다 = 가서 할 수 있다
        if any(k in l for k in ('개장', '첫 출발', '운행 시작', '열어', '개통', '예약',
                                '무료', '셔틀', '버스', '축제')):
            sc += 5                       # 독자가 움직일 수 있는 일
        if any(k in l for k in ('확보', '바뀐', '인수', '매각', '중단', '폐지')):
            sc += 3                       # 업계 변화
        if any(k in l for k in ('기온', '℃', '예보', '최저', '최고')):
            sc -= 4                       # 날씨는 둘째 장에서 본다
        return sc

    pick = max(body, key=score)
    t = re.sub(r'<[^>]+>', '', pick)
    t = re.sub(r'^[^\w가-힣]+', '', t).strip()
    if ' — ' in t:
        a, b = t.split(' — ', 1)
        return a.strip(), b.strip()
    return t, ''


SEASON_WORDS = ('눈', '설', '스키', '겨울', '산행', '등산', '한파', '빙', '결빙', '적설',
                '정상', '산불', '국립공원', '리조트', '슬로프', '아이젠', '동계')


def pick_one_line(lines):
    """산킷 한 줄 — 나열 중에서 오늘 하나를 고르는 것이 편집부의 판단이다(지침서 3절).
    산킷은 계절의 매거진이므로 계절에 닿는 줄을 먼저 고른다."""
    body = [l for l in lines if not l.startswith('## ')]
    sec = lines.index('## 업계 · 행사') + 1 if '## 업계 · 행사' in lines else 0
    etc = [l for l in lines[sec:] if not l.startswith('## ')]
    kr = [l for l in etc if l.startswith(('🇰🇷', '🚫'))]
    s_kr = [l for l in kr if any(w in l for w in SEASON_WORDS)]
    s_any = [l for l in body if any(w in l for w in SEASON_WORDS)]
    pick = (s_kr or s_any or kr or etc or body or [''])[0]
    pick = re.sub(r'^[^가-힣A-Za-z0-9]+', '', pick).strip()
    return pick


def main(outdir, d0, story=False):
    n = json.load(open('data/latest/news_lines.json'))
    lines = n['lines'][:13]
    base = n.get('base','')
    when = f"{base[8:10]}시" if len(base) >= 10 else "—"

    # 줄 간격은 브라우저가 배분한다(flex space-between). 글자 폭을 추정하지 않는다.
    body = [l for l in lines if not l.startswith('## ')]
    if story:
        CW, CH, TOP, BOT = 1080, 1920, 560, 1640   # 위아래 인스타 UI를 피한다
        fs = 38 if len(body) <= 9 else (34 if len(body) <= 11 else 30)
    else:
        CW, CH, TOP, BOT = 1080, 1350, 398, 1232
        fs = 34 if len(body) <= 9 else (30 if len(body) <= 11 else 27)
    _lead, _leadsub = lead_line(lines)
    _cnt = len([l for l in lines if not l.startswith('## ')])
    bg = pick_bg(d0, outdir, _lead + ' ' + _leadsub)
    rows, k = [], 0
    for l in lines:
        if l.startswith('## '):
            rows.append(f'<div class="sec"><span class="mono">{l[3:]}</span></div>')
            continue
        k += 1
        t = l.replace('<b>', '<u>').replace('</b>', '</u>')
        rows.append(f'<div class="nr"><span class="no mono">{k:02d}</span><span>{t}</span></div>')

    extra_css = BG_CSS.format(h1=(330 if not story else 500), h2=(430 if not story else 600)).replace('{{','{').replace('}}','}') if bg else ''
    bg_html = f'<img class="bgimg" src="{bg}"><div class="shade"></div>' if bg else ''
    _one = pick_one_line(lines)
    doc = f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#ccc;font-family:'Noto Sans CJK KR','Noto Sans CJK JP','Noto Color Emoji',sans-serif;padding:40px;width:1160px}}
.card{{width:{CW}px;height:{CH}px;position:relative;overflow:hidden;background:#F4F2EC;color:#141615}}
.mono{{font-family:'DejaVu Sans Mono',monospace}}
.wm{{position:absolute;left:56px;top:56px;font-size:30px;font-weight:900;letter-spacing:10px}}
.wm i{{font-style:normal;font-weight:300;letter-spacing:4px;margin-left:10px;font-size:.55em;vertical-align:middle}}
.kit{{position:absolute;right:56px;top:62px;font-size:20px;letter-spacing:3px}}
.rule{{position:absolute;left:56px;right:56px;height:3px;background:#141615}}
.kick{{position:absolute;left:56px;font-size:22px;letter-spacing:3px;color:#8a5521;font-weight:700}}
.head{{position:absolute;left:56px;font-weight:800;letter-spacing:-2px;line-height:1.1;font-size:78px}}
.head em{{font-style:normal;font-size:46px;font-weight:800;letter-spacing:-1px;margin-left:12px}}
.list{{position:absolute;left:56px;right:52px;top:{TOP}px;bottom:{CH-BOT}px;display:flex;flex-direction:column;justify-content:space-between}}
.sec{{display:flex;align-items:center;gap:14px;font-size:19px;letter-spacing:4px;color:#8a5521;font-weight:700;margin:2px 0 -2px}}
.sec span::after{{content:'';display:inline-block;vertical-align:middle;width:760px;height:2px;background:#d8d3c6;margin-left:14px}}
.nr{{display:flex;align-items:flex-start;gap:4px;font-weight:700;line-height:1.36;letter-spacing:-1px;font-size:{fs}px}}
.no{{flex:0 0 58px;font-size:.72em;font-weight:700;letter-spacing:1px;color:#8a5521;padding-top:.3em}}
u{{text-decoration:none;font-weight:900;color:#141615}}
.foot{{position:absolute;left:56px;right:56px;bottom:46px;display:flex;justify-content:space-between;
      font-size:19px;letter-spacing:2px;color:#666;border-top:2px solid #141615;padding-top:16px}}
.lead{{position:absolute;left:56px;right:56px;bottom:230px;font-size:76px;font-weight:900;
      letter-spacing:-3px;line-height:1.14}}
.leadsub{{position:absolute;left:56px;right:56px;bottom:150px;font-size:34px;font-weight:700;
      letter-spacing:-1px;line-height:1.3;opacity:.82}}
{extra_css}</style></head><body>
<div class="card{' photo' if bg else ''}" id="s1">{bg_html}
  <div class="wm">SANKIT<i>산킷</i></div>
  <div class="kit mono">NEWS</div>
  <div class="rule" style="top:{132 if not story else 300}px"></div>
  <div class="kick" style="top:{176 if not story else 344}px">{d0.month}월 {d0.day}일 {WD[d0.weekday()]}요일 · 스키장 날씨와 업계 소식</div>
  <div class="lead">{_lead}</div>
  <div class="leadsub">{_leadsub}</div>
  <div class="foot"><span class="mono">SANKIT · NEWS</span><span>오늘의 소식 {_cnt}건</span></div>
</div>

<div class="card{' photo' if bg else ''}" id="s2">{bg_html}
  <div class="wm">SANKIT<i>산킷</i></div>
  <div class="kit mono">NEWS</div>
  <div class="rule" style="top:{132 if not story else 300}px"></div>
  <div class="kick" style="top:{176 if not story else 344}px">스키장 날씨 · 국내외 업계 소식</div>
  <div class="head" style="top:{216 if not story else 384}px">{d0.month}월 {d0.day}일<em>{WD[d0.weekday()]}요일</em></div>
  <div class="rule" style="top:{350 if not story else 512}px;height:2px"></div>
  <div class="list">{''.join(rows)}</div>
  <div class="foot"><span class="mono">SANKIT · NEWS</span><span>기상청 단기예보 {when} 발표 기준 · 출발 전 공식 공지 확인{' · 배경 ⓒ SANKIT' if bg else ''}</span></div>
</div>
{'' if story else f"""
<div class="card" id="s3">
  <div class="wm">SANKIT<i>산킷</i></div>
  <div class="kit mono">NEWS</div>
  <div class="kick" style="top:470px">산킷 한 줄</div>
  <div class="lead" style="top:530px;bottom:auto;font-size:54px;line-height:1.34">오늘 하나만 본다면<br>이 줄입니다.</div>
  <div class="leadsub" style="bottom:560px;font-size:32px;opacity:1">{_one}</div>
  <div class="foot"><span class="mono">SANKIT · NEWS</span><span>sankitmag</span></div>
</div>"""}
</body></html>'''
    name = 'story.html' if story else 'kit.html'
    open(f'{outdir}/{name}', 'w', encoding='utf-8').write(doc)
    print('ok', len(lines), 'lines, font', fs, '(story)' if story else '')

if __name__ == '__main__':
    d0 = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date.today()
    main(sys.argv[1], d0)
