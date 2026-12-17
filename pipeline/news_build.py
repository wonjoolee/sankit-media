#!/usr/bin/env python3
"""산킷 뉴스 한 장을 끝까지 만든다 — 줄 뽑기 → 카드 → 사진 → 캡션 → 쓰레드 글.

  python3 pipeline/news_build.py queue/2026-11-26/slot1 [YYYY-MM-DD]

GitHub Actions에서 사람 없이 돌리기 위한 것이다. 숫자는 전부 data/latest 에서 온다.
"""
import json, os, re, subprocess, sys, unicodedata
from PIL import Image
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import re
import news, news_card, news_reel

WD = ['월','화','수','목','금','토','일']
BASE_TAGS = ['#산킷뉴스', '#스키장날씨', '#등산날씨', '#스키시즌', '#겨울산', '#아웃도어']
KNOWN = ['용평','하이원','휘닉스','비발디파크','알펜시아','웰리힐리','곤지암','지산',
         '설악산','지리산','한라산','북한산','덕유산','오대산','태백산','소백산']

strip = lambda s: re.sub(r'<[^>]+>', '', s)

def th_len(s):
    n = 0
    for c in s:
        o = ord(c)
        e = (unicodedata.category(c) == "So" or o in (0xFE0F, 0xFE0E, 0x200D)
             or 0x1F000 <= o <= 0x1FAFF or 0x1F3FB <= o <= 0x1F3FF)
        n += len(c.encode("utf-8")) if e else 1
    return n

def main(outdir, d0):
    os.makedirs(outdir, exist_ok=True)
    lines, base = news.build(d0)
    json.dump({"date": d0.isoformat(), "base": base, "lines": lines},
              open('data/latest/news_lines.json', 'w'), ensure_ascii=False, indent=1)
    news_card.main(outdir, d0)
    # 나간 업계·행사 줄을 장부에 적는다 — 다음 날부터 다시 안 실린다(EDITORIAL 40절).
    import news_seen
    _sec = lines.index('## 업계 · 행사') + 1 if '## 업계 · 행사' in lines else len(lines)
    news_seen.record(d0, lines[_sec:], news.SOURCES)

    # 2026-12-17 운영자 지시: 제로그램 손 편지처럼 손 글씨 뉴스 (pipeline/assets/hand_dates.txt 의 날짜)
    import handwritten
    hand = handwritten.enabled(d0)
    if hand:
        handwritten.render(outdir, d0, lines[:13], 'sankit')
    if not hand:
        # 카드 사진 — kit.html 에 있는 카드를 전부 찍는다.
        # 2026-12-14: 표지(머리기사) 카드를 앞에 넣었는데 여기서 #s1 한 장만 찍고
        # 있었다. 그대로 뒀으면 뉴스가 제목만 나가고 목록이 통째로 사라졌다.
        _html = open(os.path.join(outdir, 'kit.html'), encoding='utf-8').read()
        _ids = re.findall(r'id="(s\d+)"', _html)
        if not _ids:
            _ids = ['s1']
        for _n, _sid in enumerate(_ids, 1):
            shot = os.path.join(outdir, '%02d.png' % _n)
            subprocess.run(['node', '-e', f'''
    const {{chromium}}=require('playwright');
    (async()=>{{const b=await chromium.launch();const p=await b.newPage({{viewport:{{width:1200,height:1500}}}});
    await p.goto('file://{os.path.abspath(outdir)}/kit.html');await p.waitForTimeout(900);
    await p.locator('#{_sid}').screenshot({{path:'{shot}'}});await b.close();}})()'''], check=True)
            Image.open(shot).convert('RGB').save(
                os.path.join(outdir, '%02d.jpg' % _n), 'JPEG', quality=92)
            os.remove(shot)
        print('뉴스 카드 %d장 찍음: %s' % (len(_ids), ', '.join(_ids)))

        # 스토리 — 릴스를 스토리로 올리면 1~2초 만에 넘겨 아무것도 전달되지 않는다.
        # 9:16 전용 카드를 따로 만든다(run_slot은 story.jpg를 릴스보다 먼저 쓴다).
        try:
            news_card.main(outdir, d0, story=True)
            # 스토리는 9:16 이라 표지 카드 배치를 확인하지 못했다. 전에 쓰던 목록
            # 카드를 그대로 쓴다 (2026-12-14). 확인한 뒤에 바꾼다.
            _st_html = open(os.path.join(outdir, 'story.html'), encoding='utf-8').read()
            _story_sel = '#s2' if 'id="s2"' in _st_html else '#s1'
            subprocess.run(['node', '-e', f'''
    const {{chromium}}=require('playwright');
    (async()=>{{const b=await chromium.launch();const p=await b.newPage({{viewport:{{width:1200,height:2050}}}});
    await p.goto('file://{os.path.abspath(outdir)}/story.html');await p.waitForTimeout(700);
    await p.locator('{_story_sel}').screenshot({{path:'{outdir}/_st.png'}});await b.close();}})()'''], check=True)
            Image.open(os.path.join(outdir, '_st.png')).convert('RGB').save(
                os.path.join(outdir, 'story.jpg'), 'JPEG', quality=92)
            os.remove(os.path.join(outdir, '_st.png'))
            os.remove(os.path.join(outdir, 'story.html'))
        except Exception as e:
            print('스토리 생성 실패 — 릴스가 스토리로 올라간다:', e)

        # 릴스 — 한 줄씩 끊어 보여주는 타이포 영상(EDITORIAL 27절)
        try:
            news_reel.main(outdir, d0)
        except Exception as e:
            print('릴스 생성 실패 — 카드만 올린다:', e)

    wx  = [strip(l) for l in lines if not l.startswith('## ')][:news.WX_N]
    etc = [strip(l) for l in lines if not l.startswith('## ')][news.WX_N:]
    head = f"산킷 뉴스 {d0.month}월 {d0.day}일 {WD[d0.weekday()]}요일 ⛰️"

    hit = [k for k in KNOWN if any(k in l for l in wx + etc)][:5]
    tags = ' '.join(BASE_TAGS + [f"#{k}" for k in hit])

    cap = (f"{head}\n{wx[0].split(' ',1)[-1] if wx else '오늘의 산과 스키장'}\n\n"
           "산킷이 매일 아침 모으는 스키장 날씨와 국내외 업계 소식입니다.\n\n"
           + "\n\n".join(wx) + "\n\n"
           + "— 업계 · 행사 —\n\n" + "\n\n".join(etc) + "\n\n"
           "날씨 숫자는 기상청 단기예보를 그대로 옮긴 것입니다. "
           "산에 가시기 전 공식 공지를 한 번 더 확인하세요.\n\n"
           "매일 아침 이 한 장으로 정리해 드립니다. 저장해 두시면 출발 전에 꺼내 보기 좋습니다.\n\n"
           f"출처: 기상청 단기예보와 각 기관·업체 공식 발표, {d0.month}월 {d0.day}일 기준\n\n"
           + tags)

    # 쓰레드는 목록이 아니라 한 가지를 먼저 세운다.
    # 국내 관련(🇰🇷·🚫) 줄이 있으면 그게 산킷에만 있는 줄이니 맨 앞에 둔다.
    kr = [l for l in etc if l.startswith(('🇰🇷', '🚫'))]
    rest = [l for l in (wx + etc) if l not in kr[:1]]
    th = head + "\n\n" + "\n\n".join((kr[:1] + rest)[:4]) + "\n\n오늘 어디 가십니까?"
    while th_len(th) > 490 and th.count('\n\n') > 3:
        th = th.rsplit('\n\n', 2)[0] + "\n\n오늘 어디 가십니까?"

    # 산킷 한 줄 — 나열 중에서 오늘 하나를 고르는 것이 편집부의 판단이다(지침서 3절).
    # 산킷은 계절의 매거진이다(지침서 1절) — 계절에 닿는 줄을 먼저 고른다.
    _SEASON = ('눈', '설', '스키', '겨울', '산행', '등산', '한파', '빙', '결빙', '적설',
               '정상', '산불', '국립공원', '리조트', '슬로프', '아이젠', '동계')
    _kr = [l for l in etc if l.startswith(('🇰🇷', '🚫'))]
    _season_kr = [l for l in _kr if any(w in l for w in _SEASON)]
    _season_any = [l for l in (etc + wx) if any(w in l for w in _SEASON)]
    _pick = (_season_kr or _season_any or _kr or etc or wx or [''])[0]
    _pick = re.sub(r'^[^가-힣A-Za-z0-9]+', '', _pick).split(' — ')[0].strip()
    one_line = f"오늘 하나만 본다면 이 줄입니다. {_pick}" if _pick else None

    json.dump({"caption": cap, "tags": [], "role": "broad", "format": "E", "one_line": one_line},
              open(os.path.join(outdir, 'post.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump({"text": th, "image": "01.jpg"},
              open(os.path.join(outdir, 'threads.json'), 'w'), ensure_ascii=False, indent=1)
    print(f"NEWS built {outdir}  날씨 {len(wx)} · 업계 {len(etc)}  쓰레드 {th_len(th)}자")

if __name__ == '__main__':
    d0 = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date.today()
    main(sys.argv[1], d0)
