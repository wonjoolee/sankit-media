#!/usr/bin/env python3
"""매일 스스로 점검하고, 이상하면 소리를 낸다.  python3 pipeline/health.py

운영자가 물어봐야 문제가 드러나던 구조를 바꾼다. 이상이 있으면 ::error:: 를 찍고
exit 1 한다 — GitHub 이 실행 실패로 표시하고 저장소 주인에게 메일을 보낸다.
"""
import csv, glob, json, os, re, subprocess, sys
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
now = datetime.now(KST)
today = now.date()
bad, warn, ok = [], [], []

# 1) 오늘 발행 — 가장 중요하다
slots = sorted(glob.glob(f'queue/{today}/slot*'))
ready = [s for s in slots if os.path.exists(f'{s}/post.json')]
done = [s for s in ready if os.path.exists(f'{s}/posted.json')]
wd = today.weekday()
want = 2 if wd >= 5 else 3
# 새벽 제작은 05:23/06:23 에 돈다. 그 전에는 큐가 비어 있는 게 정상이다 —
# 자정 직후마다 헛경보가 울리면 정작 진짜일 때 안 보게 된다(2026-12-06).
if not ready:
    if now.hour < 7:
        ok.append(f'오늘({today}) 큐는 아직 빔 — 새벽 제작 전이라 정상')
    else:
        bad.append(f'오늘({today}) 준비된 글이 하나도 없다 — 새벽 제작이 돌지 않았다')
elif not done:
    # 첫 게시는 08:00. 그 전에 0건인 것은 정상이다(2026-12-07, 01:22 에 헛경보).
    if now.hour < 9:
        ok.append(f'오늘 준비 {len(ready)}건 · 첫 게시(08:00) 전이라 발행 0건은 정상')
    else:
        bad.append(f'오늘 발행 0건 (준비 {len(ready)}건) — 게시가 통째로 막혔다')
elif len(done) < min(len(ready), want) and now.hour >= 22:
    warn.append(f'오늘 발행 {len(done)}/{len(ready)}건 — {want}건이 목표다')
else:
    ok.append(f'발행 {len(done)}/{len(ready)}건')

# 2) 릴스 — 조용히 빠지기 쉬운 곳
no_reel = [s for s in done if not os.path.exists(f'{s}/reel.mp4')
           and not json.load(open(f'{s}/post.json', encoding='utf-8')).get('no_reel')]
if no_reel and len(no_reel) == len(done):
    bad.append(f'오늘 발행한 {len(done)}건 모두 릴스가 없다 — 글꼴이나 ffmpeg 를 의심할 것')
elif no_reel:
    warn.append(f'릴스 없는 글 {len(no_reel)}건: {", ".join(os.path.basename(s) for s in no_reel)}')
else:
    ok.append('릴스 전부 있음')

# 3) 글꼴 — 릴스가 죽는 가장 흔한 원인(2026-12-03)
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
if not os.path.exists(FONT):
    warn.append(f'{FONT} 없음 — 이 환경에서 릴스를 만들면 죽는다')
else:
    ok.append('한글 글꼴 있음')

# 4) 수집 — 창고가 비면 내일 뉴스가 빈다
try:
    rows = list(csv.DictReader(open('research/news_feed.csv', encoding='utf-8')))
    fresh = [r for r in rows if r.get('수집일', '') >= str(today - timedelta(days=1))]
    kr = [r for r in fresh if r.get('지역') == '한국']
    if not fresh:
        bad.append('어제·오늘 수집한 기사가 0건 — 수집기가 죽었다')
    else:
        ok.append(f'수집 {len(fresh)}건 (국내 {len(kr)})')
    if fresh and len(kr) < 5:
        warn.append(f'국내 수집이 {len(kr)}건뿐 — 네이버 키를 확인할 것')
except FileNotFoundError:
    bad.append('research/news_feed.csv 가 없다')

# 5) 뉴스 줄 재고 — 내일 아침에 쓸 것이 있나
try:
    ind = list(csv.DictReader(open('research/news_industry.csv', encoding='utf-8')))
    live = [r for r in ind if r.get('수집일', '') >= str(today - timedelta(days=20))]
    if len(live) < 7:
        warn.append(f'쓸 수 있는 업계 줄이 {len(live)}개뿐 — 내일 뉴스가 모자랄 수 있다')
    else:
        ok.append(f'업계 줄 재고 {len(live)}개')
except FileNotFoundError:
    pass

# 6) 산악예보 신선도 (산킷만)
if os.path.exists('data/latest/mountain_weather.json'):
    try:
        mw = json.load(open('data/latest/mountain_weather.json'))
        age = (now - datetime.fromisoformat(mw['fetched_at'])).total_seconds() / 3600
        (ok if age <= 24 else warn).append(f'산악예보 {age:.0f}시간 전 수집')
    except Exception as e:
        warn.append(f'산악예보 파일을 읽지 못했다: {e}')

# 6-1) 산악예보 지점 수 — 2026-12-06: 114곳 중 32곳만 들어오는데 '나이' 만 보느라
# 통과했다. 설악산·한라산 등 주요 산이 전부 빠져 있었다. 수를 본다.
try:
    _mw = json.load(open('data/latest/mountain_weather.json', encoding='utf-8'))['data']['mountains']
    _names = {m['name'] for m in _mw}
    _key = [k for k in ('설악산(정상)', '한라산(정상)', '북한산(정상)', '덕유산(정상)') if k not in _names]
    if len(_mw) < 70:
        bad.append(f'산악예보 {len(_mw)}/114곳 — 절반 넘게 빠졌다')
    elif _key:
        warn.append(f'산악예보 {len(_mw)}곳인데 주요 산이 빠졌다: {", ".join(_key)}')
    else:
        ok.append(f'산악예보 {len(_mw)}/114곳 · 주요 산 모두 있음')
except Exception as e:
    bad.append(f'산악예보 파일을 읽지 못했다 ({e})')

# 6-2) 댓글 — 2026-12-08: 12개가 몇 주째 답 없이 쌓여 있었다(MEC 전 직원이 쓴 긴 글 포함).
# 댓글 '수' 만 세고 본문을 읽지 않아서다. 새로 들어온 것을 아침 보고에 올린다.
try:
    _cm = open('research/comments.md', encoding='utf-8').read().splitlines()
    _cm = [l for l in _cm if l.startswith('- [')]
    _mark = 'pipeline/comments_seen.txt'
    _prev = 0
    try:
        _prev = int(open(_mark).read().strip())
    except Exception:
        pass
    _new = len(_cm) - _prev
    if _new > 0:
        warn.append(f'새 댓글 {_new}개 — research/comments.md 를 읽고 답하라')
        for _l in _cm[-min(_new, 3):]:
            warn.append('   ' + _l[2:120])
        open(_mark, 'w').write(str(len(_cm)))
    else:
        ok.append(f'댓글 {len(_cm)}개 · 새 것 없음')
except FileNotFoundError:
    pass

# 7) 사진 — 2026-12-04 마무트 기사를 사진 0장으로 내보냈다. 창고에는 639장이 있었다.
dry, wet = [], []
for sl in done:
    html = ''
    for h in glob.glob(f'{sl}/*.html'):
        html += open(h, encoding='utf-8', errors='ignore').read()
    has = bool(re.search(r'assets/(owner|press|library|commons)/', html)) or os.path.exists(f'{sl}/cover.jpg')
    (wet if has else dry).append(os.path.basename(sl))
# 뉴스 카드(news_build 가 만드는 그날의 소식)는 글자 카드가 제 모습이라 사진을 요구하지 않는다.
def _is_news(sl):
    try:
        c = json.load(open(f'{sl}/post.json', encoding='utf-8')).get('caption') or ''
    except Exception:
        return False
    return c.lstrip().startswith('산킷 뉴스') or os.path.exists(f'{sl}/news.json')

dry = [d for d in dry if not _is_news(f'queue/{today}/{d}')]
if done and dry and not wet:
    bad.append(f'오늘 낸 글 {len(dry)}건 전부 사진 0장 ({", ".join(dry)}) — '
               'python3 pipeline/photos.py <낱말> 로 창고를 먼저 보라')
elif dry:
    warn.append(f'사진 없는 글 {len(dry)}건: {", ".join(dry)} (사진 있는 글 {len(wet)}건)')
if done and not wet and now.hour >= 9:
    # 운영자 지시(2026-12-07): 매일 어떠한 일이 있어도 사진 있는 글이 반드시 하나.
    bad.append('오늘 사진 있는 글이 0건이다 — ensure_photo_post.py 가 돌지 않았다')
elif wet:
    ok.append(f'오늘 낸 글 {len(wet)}건 모두 사진 있음')

stock = 0
for dd in ('assets/owner', 'assets/press', 'assets/library', 'assets/commons'):
    for _r, _d, _f in os.walk(dd):
        stock += sum(1 for f in _f if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')))
(warn if stock < 200 else ok).append(f'사진 창고 {stock}장')

print(f'=== 산킷 자가점검 {now:%Y-%m-%d %H:%M} KST ===')
for m in ok:   print(f'  ok    {m}')
for m in warn: print(f'  WARN  {m}')
for m in bad:  print(f'  BAD   {m}')
for m in warn: print(f'::warning::{m}')
for m in bad:  print(f'::error::{m}')
print(f'\n정상 {len(ok)} · 경고 {len(warn)} · 이상 {len(bad)}')
sys.exit(1 if bad else 0)
