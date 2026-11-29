#!/usr/bin/env python3
"""한 번 나간 뉴스는 다시 싣지 않는다 (운영자 지시, 2026-11-29 · EDITORIAL 40절).

  python3 pipeline/news_seen.py            지난 카드에서 장부를 다시 채운다(백필)
  python3 pipeline/news_seen.py --list     장부 내용 출력

장부: research/news_used.csv  (게시일,내용,출처)
- 산킷 뉴스 카드의 '업계 · 행사' 줄이 나가면 그날 날짜로 적힌다(news_build.py).
- 같은 줄(글자 앞부분이 같으면)이나 같은 출처는 그 뒤 어느 날에도 다시 싣지 않는다.
- 날씨 줄은 매일 새 숫자이므로 장부 대상이 아니다.
- queue 폴더의 지난 kit.html 도 함께 읽는다. 장부가 비거나 지워져도 막힌다.
"""
import csv, glob, html, os, re, sys

LEDGER = 'research/news_used.csv'
FIELDS = ['게시일', '내용', '출처']
KEYLEN = 16

_tag = re.compile(r'<[^>]+>')
_keep = re.compile(r'[0-9A-Za-z가-힣]')

def key(text):
    """태그·이모지·문장부호·공백을 뺀 앞 16글자. 같은 소식을 다시 다듬어 써도 앞부분이 같으면 잡힌다."""
    t = html.unescape(_tag.sub('', text or ''))
    return ''.join(_keep.findall(t)).lower()[:KEYLEN]

def src_key(src):
    s = (src or '').strip().lower()
    s = re.sub(r'^https?://(www\.)?', '', s)
    s = re.sub(r'\s*\(\d{4}\.\d{1,2}\.\d{1,2}\)\s*$', '', s)   # 끝의 (2026.11.27) 표기
    # 특정 기사로 보이는 출처만 쓴다(숫자나 긴 주소 조각이 있을 때).
    # 'oicompass.com/segments/snowsports' 같은 목록 페이지는 새 소식까지 막으므로 제외한다.
    path = s.split('/', 1)[1] if '/' in s else ''
    if re.search(r'\d', path) or any(len(seg) >= 20 for seg in path.split('/')):
        return s
    return ''

_md = re.compile(r'(?<![\d.])(\d{1,2})\.(\d{1,2})(?:\([^)]{1,3}\))?(?:\s*[~–-]\s*(?:(\d{1,2})\.)?(\d{1,2}))?(?![\d%])')

def past_dated(text, d0):
    """줄에 적힌 날짜(11.28 · 11.28~29 · 12.1)가 모두 d0보다 앞이면 True — 지난 소식이다."""
    from datetime import date
    d0 = d0 if not isinstance(d0, str) else date.fromisoformat(d0)
    t = _tag.sub('', text or '')
    ends = []
    for m in _md.finditer(t):
        mo, dy = int(m.group(1)), int(m.group(2))
        if m.group(4):
            mo = int(m.group(3)) if m.group(3) else mo
            dy = int(m.group(4))
        if not (1 <= mo <= 12 and 1 <= dy <= 31):
            continue
        y = d0.year + (1 if mo < d0.month - 6 else 0) - (1 if mo > d0.month + 6 else 0)
        try:
            ends.append(date(y, mo, dy))
        except ValueError:
            pass
    return bool(ends) and max(ends) < d0

def _cards():
    """지난 산킷 뉴스 카드(queue/날짜/slot*/kit.html)의 업계·행사 줄. [(날짜, 줄)]"""
    out = []
    for p in sorted(glob.glob('queue/*/slot*/kit.html')):
        d = p.split('/')[1]
        t = open(p, encoding='utf-8').read()
        if '<div class="sec">' not in t:
            continue                                   # 뉴스 카드가 아니다
        t = t.split('<div class="sec">', 1)[1]          # 날씨 줄(구분선 위)은 뺀다
        rows = re.findall(r'<div class="nr"><span class="no mono">\d+</span><span>(.*?)</span></div>', t, re.S)
        for r in rows:
            out.append((d, html.unescape(_tag.sub('', r)).strip()))
    return out

def _read():
    if not os.path.exists(LEDGER):
        return []
    return list(csv.DictReader(open(LEDGER, encoding='utf-8')))

def used_before(d0):
    """d0(date 또는 'YYYY-MM-DD') 이전에 나간 줄의 (글자 키 집합, 출처 키 집합)."""
    ds = d0 if isinstance(d0, str) else d0.isoformat()
    keys, srcs = set(), set()
    for r in _read():
        if r['게시일'] < ds:
            keys.add(key(r['내용']))
            k = src_key(r.get('출처'))
            if k: srcs.add(k)
    for d, line in _cards():
        if d < ds:
            keys.add(key(line))
    keys.discard('')
    return keys, srcs

def is_used(line, src, keys, srcs):
    return key(line) in keys or (src_key(src) and src_key(src) in srcs)

def record(d0, lines, sources=None):
    """d0에 나간 업계·행사 줄을 장부에 적는다. 같은 날짜로 다시 만들면 그날 줄만 바꾼다."""
    ds = d0 if isinstance(d0, str) else d0.isoformat()
    sources = sources or {}
    rows = [r for r in _read() if r['게시일'] != ds]
    for l in lines:
        rows.append({'게시일': ds, '내용': html.unescape(_tag.sub('', l)).strip(),
                     '출처': sources.get(l, '')})
    rows.sort(key=lambda r: r['게시일'])
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)

def backfill():
    """지난 카드 줄을 장부에 채운다. 출처는 news_industry.csv 에서 같은 줄을 찾아 붙인다."""
    ind = {}
    if os.path.exists('research/news_industry.csv'):
        for r in csv.DictReader(open('research/news_industry.csv', encoding='utf-8')):
            ind.setdefault(key(r['내용']), r.get('출처', ''))
    have = {(r['게시일'], key(r['내용'])) for r in _read()}
    rows = _read()
    for d, line in _cards():
        if (d, key(line)) not in have:
            rows.append({'게시일': d, '내용': line, '출처': ind.get(key(line), '')})
            have.add((d, key(line)))
    rows.sort(key=lambda r: r['게시일'])
    with open(LEDGER, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    print(f'장부 {LEDGER}: {len(rows)}줄')

if __name__ == '__main__':
    if '--list' in sys.argv:
        for r in _read(): print(r['게시일'], r['내용'][:60], '|', r['출처'][:40])
    else:
        backfill()
