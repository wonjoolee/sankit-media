#!/usr/bin/env python3
"""산킷 뉴스 — 하루치 한 장 카드의 줄을 데이터에서 뽑는다.

사용법:
  python3 pipeline/news.py              오늘 날짜로 줄 뽑아 출력
  python3 pipeline/news.py 2026-11-25   날짜 지정

원칙
- 숫자는 전부 data/latest/*.json 에서 가져온다. 손으로 쓰지 않는다.
- 예보가 없으면 그 줄을 빼고, 있는 척하지 않는다.
- 각 줄은 "주체 + 무엇"으로 쓰고, 핵심 수치만 강조한다(<b>로 감싼다).
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import news_seen, relevance
from datetime import date, datetime, timedelta, timezone

WX_N, ETC_N = 3, 7
SOURCES = {}           # 업계 줄 → 출처 (장부 기록용)
OVERSEAS_MAX = 2        # 해외는 한국 독자에게 쓸모 있을 때만, 많아야 둘 (2026-12-24)

SKI = ['용평','하이원','휘닉스','비발디파크','알펜시아','웰리힐리','무주덕유산',
       '곤지암','지산','엘리시안강촌','오크밸리','오투']
MTN = ['설악산','지리산','한라산','북한산','덕유산','속리산','오대산','태백산','소백산']

def load(name):
    return json.load(open(f'data/latest/{name}.json'))

EMO = [
    # (앞에서부터 먼저 맞는 것 하나를 쓴다)
    (('기온 급등','급등'), '🌡️'),
    (('비 예보','비'), '🌧️'),
    (('눈',), '❄️'),
    (('가장 추운',), '🥶'),
    (('최저','영하'), '🎿'),
    (('산불','통제','금지'), '⛔'),
    (('마감','까지'), '⏰'),
    (('헬멧','과태료','의무'), '⛑️'),
    (('개막','부스','박람회','전시'), '🏕️'),
    (('축제','페스티벌'), '🎪'),
    (('리프트','개장','슬로프'), '🚡'),
    (('바람','풍속'), '💨'),
]

def emoji(line):
    t = line.replace('<b>','').replace('</b>','')
    for words, e in EMO:
        if any(w in t for w in words):
            return e
    return '⛰️'

def f(x):
    try: return float(x)
    except (TypeError, ValueError): return None

def build(d0):
    w = load('weather')
    places = w['data']['places']
    base = w['data'].get('base','')
    k = d0.strftime('%Y%m%d')
    k1 = (d0+timedelta(days=1)).strftime('%Y%m%d')
    k2 = (d0+timedelta(days=2)).strftime('%Y%m%d')
    lines = []
    etc = []
    urgent = []

    def day(name, key):
        return places.get(name,{}).get('days',{}).get(key, {})

    # 날씨 줄은 쓸모 있는 순서로 쌓는다: 변화 → 오늘 기온 → 눈
    # 2) 모레까지 기온 급등 / 비
    jumps = []
    for n in SKI:
        a, b = f(day(n,k).get('TMX')), f(day(n,k2).get('TMX'))
        if a is not None and b is not None and b - a >= 8:
            jumps.append((n, a, b, b-a))
    if jumps:
        jumps.sort(key=lambda t: -t[3])
        n,a,b,_ = jumps[0]
        lines.append(f"모레 기온 급등 — {n} 최고 <b>{a:.0f}℃ → {b:.0f}℃</b>, 스키장 <b>{len(jumps)}곳</b>이 같은 흐름")

    rain2 = [n for n in SKI if '비' in ''.join(day(n,k2).get('PTY',[]))]
    if len(rain2) >= 3:   # 한두 곳이면 뉴스가 아니다
        lines.append(f"모레 비 예보 스키장 <b>{len(rain2)}곳</b> — {' · '.join(rain2[:4])}")

    # 1) 오늘 스키장 기온 폭
    tod = [(n, f(day(n,k).get('TMN')), f(day(n,k).get('TMX'))) for n in SKI if day(n,k)]
    tod = [t for t in tod if t[1] is not None]
    if tod:
        cold = min(tod, key=lambda t: t[1])
        warm = max(tod, key=lambda t: t[2] if t[2] is not None else -99)
        lines.append(f"오늘 스키장 최저 <b>{cold[1]:.0f}℃</b> {cold[0]}, 최고 <b>{warm[2]:.0f}℃</b> {warm[0]}")
        sub = [t for t in tod if t[2] is not None and t[2] <= 0]
        if sub:
            lines.append(f"낮에도 영하라 제설 가능한 스키장 <b>{len(sub)}곳</b> — {' · '.join(t[0] for t in sub[:4])}")
        del tod

    # 2-1) 주말 전망 — 독자는 주말 단위로 움직인다
    wk = []
    for i in range(0, 8):
        d = d0 + timedelta(days=i)
        if d.weekday() in (5, 6):
            wk.append(d)
        if len(wk) == 2:
            break
    if wk:
        tx = []
        for n in SKI:
            v = [f(day(n, w.strftime('%Y%m%d')).get('TMX')) for w in wk]
            v = [x for x in v if x is not None]
            if v:
                tx.append((n, max(v)))
        if tx:
            warm = max(tx, key=lambda t: t[1])
            cold = min(tx, key=lambda t: t[1])
            label = "이번 주말" if wk[0] - d0 <= timedelta(days=6) else "주말"
            if warm[1] >= 5:
                lines.append(f"{label} 스키장 최고 <b>{cold[1]:.0f}℃</b> {cold[0]} ~ <b>{warm[1]:.0f}℃</b> {warm[0]} — 포근합니다")
            else:
                lines.append(f"{label} 스키장 최고 <b>{cold[1]:.0f}℃</b> {cold[0]} ~ <b>{warm[1]:.0f}℃</b> {warm[0]}")

    # 3) 오늘·내일 눈
    for key, word in ((k,'오늘'), (k1,'내일')):
        snow = []
        for n in SKI + MTN:
            dd = day(n,key)
            if dd.get('SNO') or '눈' in ''.join(dd.get('PTY',[])):
                amt = dd.get('SNO')[0] if dd.get('SNO') else ''
                snow.append((n, amt))
        if snow:
            s = ' · '.join(f"{n} {a}".strip() for n,a in snow[:3])
            lines.append(f"{word} 눈 — {s}")

    # 4) 산 최저기온
    # 산악예보(정상부 실측 지점 114곳)가 신선하면 그걸 쓴다 — 동네예보는 산 아래 값이라
    # "설악산 -3℃"처럼 정상과 동떨어진 숫자가 나온다. 산악예보는 1708m 정상값을 준다.
    peak = None
    try:
        mw = load('mountain_weather')
        age_h = (datetime.now(timezone(timedelta(hours=9)))
                 - datetime.fromisoformat(mw['fetched_at'])).total_seconds() / 3600
        if age_h <= 18:
            cand = []
            for m in mw['data'].get('mountains', []):
                nm = m.get('name') or m.get('station') or ''
                dd = (m.get('days') or {}).get(k) or {}
                t = dd.get('tmin')
                if '정상' in nm and t is not None:
                    cand.append((nm.replace('(정상)', ''), float(t), m.get('alt', '')))
            cand.sort(key=lambda x: x[1])
            if len(cand) >= 2 and cand[0][1] <= -3:
                peak = cand
    except Exception:
        peak = None

    if peak:
        a, b = peak[0], peak[1]
        lines.append(f"오늘 가장 추운 산 정상 — {a[0]} {a[2]}m <b>{a[1]:.0f}℃</b>, "
                     f"{b[0]} <b>{b[1]:.0f}℃</b>")
    else:
        mt = [(n, f(day(n,k).get('TMN'))) for n in MTN if day(n,k)]
        mt = [t for t in mt if t[1] is not None]
        if mt:
            mt.sort(key=lambda t: t[1])
            if mt[0][1] <= -5:
                lines.append(f"오늘 가장 추운 산 — {mt[0][0]} <b>{mt[0][1]:.0f}℃</b>, {mt[1][0]} <b>{mt[1][1]:.0f}℃</b>")

    # 5) 축제 — 겨울·산·눈 관련만. 전시·연극·예술제는 산킷 독자의 관심사가 아니다.
    KEY = ('눈','얼음','빙어','산타','스키','스노우','스노보드','겨울','송어','트레킹',
           '등산','산악','해맞이','일출','설경','빙벽','썰매','설산')
    DROP = ('연극','뮤지컬','전시','미술','아트','예술','콘서트','클래식','영화','공연','풍물',
            '도서','북','댄스','버스킹','페인팅','공예')
    try:
        fest = load('festivals')['data'] + load('festivals_local')['data']
        ks = d0.strftime('%Y%m%d')
        ke = (d0+timedelta(days=10)).strftime('%Y%m%d')
        soon = []
        for x in fest:
            t = x.get('title','')
            st = (x.get('start') or '').replace('-','')
            en = (x.get('end') or '').replace('-','')
            if not st or not en or st > ke or en < ks:
                continue
            if any(w in t for w in DROP) or not any(w in t for w in KEY):
                continue
            if (int(en) - int(st)) > 1000:   # 연중 상시는 뉴스가 아니다
                continue
            soon.append((st, en, t, x.get('addr','')))
        soon.sort()
        for st, en, t, addr in soon[:2]:
            area = addr.split()[0].replace('특별자치도','').replace('특별시','').replace('광역시','').replace('도','') if addr else ''
            x = f"{area} {t} — <b>{st[4:6]}.{st[6:8]}~{en[4:6]}.{en[6:8]}</b>".strip()
            etc.append(f"{emoji(x)} {x}")
    except Exception:
        pass

    # 6) 손으로 넣는 일정 — research/calendar.csv (날짜,제목)  이번 주 것만
    try:
        import csv
        with open('research/calendar.csv', encoding='utf-8') as fh:
            for row in csv.DictReader(fh):
                st = row['시작'].replace('-','')
                en = (row.get('종료') or row['시작']).replace('-','')
                if st <= (d0+timedelta(days=7)).strftime('%Y%m%d') and en >= d0.strftime('%Y%m%d'):
                    line = f"{emoji(row['내용'])} {row['내용']}"
                    (urgent if en <= (d0+timedelta(days=3)).strftime('%Y%m%d') else etc).append(line)
    except FileNotFoundError:
        pass

    wx = [f"{emoji(l)} {l}" for l in lines]

    # 7) 업계 소식 — research/news_industry.csv (수집일,내용,출처). 이모지는 파일에 직접 쓴다.
    try:
        import csv
        with open('research/news_industry.csv', encoding='utf-8') as fh:
            rows = [r for r in csv.DictReader(fh)
                    if r['수집일'] <= d0.isoformat()
                    and (date.fromisoformat(r['수집일']) + timedelta(days=21)) >= d0]
        # 2026-11-28 오류 방지: 출처 없는 줄과 상대 표현이 든 줄은 카드에 올리지 않는다.
        # (상대 표현은 하루만 지나도 거짓이 된다 — 25-2절. 검사는 pipeline/news_check.py)
        import re as _re
        _REL = ('오늘', '내일', '모레', '어제', '이번 주', '이번주', '다음 주', '지난주')
        _bare = lambda t: _re.sub(r'<[^>]+>', '', t)
        rows = [r for r in rows if (r.get('출처') or '').strip()
                and not any(w in _bare(r['내용']) for w in _REL)]
        # 2026-11-29 운영자 지시: 한 번 나간 소식은 다시 싣지 않는다(EDITORIAL 40절).
        # 같은 줄(앞 16글자)이나 같은 출처가 이전 카드·장부에 있으면 뺀다. 기간 제한 없음.
        _keys, _srcs = news_seen.used_before(d0)
        _drop = [r['내용'] for r in rows if news_seen.is_used(r['내용'], r.get('출처'), _keys, _srcs)]
        rows = [r for r in rows if r['내용'] not in _drop]
        # 적힌 날짜가 모두 지난 줄(예: 11.30에 '11.28 개장 예정')도 뺀다.
        _old = [r['내용'] for r in rows if news_seen.past_dated(r['내용'], d0)]
        rows = [r for r in rows if r['내용'] not in _old]
        for x in _old:
            print('   날짜가 지난 소식 — 뺀다:', _bare(x)[:50], file=sys.stderr)
        for x in _drop:
            print('   이미 나간 소식 — 뺀다:', _bare(x)[:50], file=sys.stderr)
        for r in rows:
            SOURCES[r['내용']] = r.get('출처', '')
        rows.sort(key=lambda r: r['수집일'], reverse=True)
        dom = [r for r in rows if r['내용'].startswith(('🇰🇷', '🚫'))]
        ovs = [r for r in rows if not r['내용'].startswith(('🇰🇷', '🚫'))
               and (date.fromisoformat(r['수집일']) + timedelta(days=3)) >= d0]
        # 2026-12-24 운영자: 유타 리프트권이 한국 사람에게 무슨 뉴스인가 (EDITORIAL 73).
        # 국내를 먼저, 쓸모 순으로. 해외는 relevance 를 통과한 것만 뒤에 붙인다.
        # 통제·개장 소식은 며칠이면 낡는다 — 국내도 수집 후 4일까지만
        dom = [r for r in dom if relevance.score(r['내용']) > 0
               and (date.fromisoformat(r['수집일']) + timedelta(days=4)) >= d0]
        dom.sort(key=lambda r: relevance.score(r['내용']), reverse=True)
        ovs = [r for r in ovs if relevance.overseas_ok(r['내용'])][:OVERSEAS_MAX]
        _room = max(0, ETC_N - len(urgent) - len(ovs))
        industry = [r['내용'] for r in dom][:_room] + [r['내용'] for r in ovs]
    except FileNotFoundError:
        pass

    # 대표님 지시(2026-11-25): 날씨와 업계·행사 소식의 비율은 3:7.
    # 사흘 안에 끝나는 일정은 브랜드 소식보다 앞에 둔다. 나머지 일정은 뒤로.
    industry = locals().get('industry', [])
    # 2026-11-28: 산 정상 기온은 산킷만 가진 줄이다(기상청 산악예보 113지점).
    # 날씨 3줄 제한에 잘려 나가지 않도록 앞으로 끌어올린다.
    _peak = [l for l in wx if '가장 추운 산 정상' in l]
    if _peak:
        wx = _peak + [l for l in wx if l not in _peak]
        wx = wx[1:2] + wx[0:1] + wx[2:]      # 1순위는 변화(급등·비), 정상 기온은 2순위
    # 2026-11-29 운영자 지시: 모자란 채로 내지 않는다 — 자료를 더 찾아 채운다(EDITORIAL 40-2절).
    # 손으로 확인한 줄(news_industry.csv)이 모자라면, 자동 수집 풀(news_feed.csv)의
    # 최근 48시간 국내 기사 제목으로 채운다. 출처는 기사 링크. 이미 나간 기사·제목은 뺀다.
    industry = locals().get('industry', [])
    _need = ETC_N - len(urgent) - len(industry)
    if _need > 0 and not os.environ.get('NEWS_NO_FEED'):
        for l, src in feed_fill(d0, _need, set(industry)):
            industry.append(l); SOURCES[l] = src
            print('   자동 수집 기사로 채움:', l[:50], file=sys.stderr)

    # 일정·행사 줄(캘린더·축제)도 한 번 나갔으면 다시 싣지 않는다(EDITORIAL 40절).
    _keys, _srcs = news_seen.used_before(d0)
    urgent = [l for l in urgent if news_seen.key(l) not in _keys]
    etc = [l for l in etc if news_seen.key(l) not in _keys and not news_seen.past_dated(l, d0)]
    urgent = [l for l in urgent if not news_seen.past_dated(l, d0)]
    out = wx[:WX_N] + ['## 업계 · 행사'] + (urgent + industry + etc)[:ETC_N]
    return out, base

def feed_fill(d0, n, have=()):
    """자동 수집 풀에서 최근 48시간 국내 기사 제목 n개를 줄로 만든다. [(줄, 출처 링크)]"""
    import csv, re as _re
    try:
        feed = list(csv.DictReader(open('research/news_feed.csv', encoding='utf-8')))
    except FileNotFoundError:
        return []
    keys, srcs = news_seen.used_before(d0)
    lo = (d0 - timedelta(days=2)).isoformat()
    rank = {'스키': 0, '하이킹': 1, '자전거': 2}
    cand = [r for r in feed if r.get('지역') == '한국' and lo <= (r.get('발행일') or '') <= d0.isoformat()]
    cand.sort(key=lambda r: (rank.get(r.get('분야'), 3), r.get('발행일', '')), reverse=False)
    cand.sort(key=lambda r: r.get('발행일', ''), reverse=True)
    # 잘린 제목('…새로 ...')과 자전거·홍보는 빼고, 쓸모 순으로 (EDITORIAL 73)
    cand = [r for r in cand if r.get('분야') != '자전거'
            and not r['제목'].rstrip().endswith(('...', '…'))
            and relevance.score('🇰🇷 ' + r['제목']) >= 6]
    cand.sort(key=lambda r: relevance.score('🇰🇷 ' + r['제목']), reverse=True)
    out, seen = [], {news_seen.key(h) for h in have}
    grams = [{h[i:i+2] for i in range(len(h) - 1)} for h in (_re.sub(r'<[^>]+>', '', x) for x in have)]
    for r in cand:
        t = _re.sub(r'^\s*(\[[^\]]{1,20}\]|<[^>]{1,20}>|【[^】]{1,20}】)\s*', '', r['제목']).strip()
        t = _re.sub(r'^[①-⑳❶-❿]\s*', '', t)
        t = _re.sub(r'\s*[\[(【<][^\])】>]{1,12}[\])】>]\s*$', '', t)      # [자막뉴스] (종합) 등
        t = t.replace('…', ' — ').replace('...', ' — ')
        t = _re.sub(r'\s+', ' ', t).strip(' —')
        if not (12 <= len(t) <= 60):
            continue
        # 구체적인 것만: 숫자나 고유한 장소·이름이 있어야 한다("고민은 깊어" 같은 제목은 뺀다)
        if not (_re.search(r'\d', t) or any(w in t for w in SKI + MTN + ['국립공원', '리조트', '케이블카', '탐방로', '자전거길'])):
            continue
        # 같은 주제 겹침: 두 글자 조각이 절반 이상 같으면 같은 소식으로 본다
        bg = {t[i:i+2] for i in range(len(t) - 1)}
        if any(len(bg & b2) / max(1, min(len(bg), len(b2))) > 0.5 for b2 in grams):
            continue
        line = '🇰🇷 ' + t
        k = news_seen.key(line)
        if k in seen or news_seen.is_used(line, r['링크'], keys, srcs) or news_seen.past_dated(line, d0):
            continue
        if any(w in t for w in ('렌탈샵', '패키지', '할인', '이벤트', '특가', '프로모션', '기념 ', '증정', '[광고]', '협찬')):
            continue                                   # 홍보성 기사
        if any(w in t for w in ('오늘', '내일', '모레', '어제', '이번 주', '이번주')):
            continue
        seen.add(k); grams.append(bg); out.append((line, r['링크']))
        if len(out) >= n:
            break
    return out

def usable_count(d0):
    """카드에 실을 수 있는 업계·행사 줄 수(뉴스 제작 시작 조건 확인용)."""
    import io, contextlib
    with contextlib.redirect_stderr(io.StringIO()):
        lines, _ = build(d0)
    i = lines.index('## 업계 · 행사') if '## 업계 · 행사' in lines else len(lines)
    return len(lines) - i - 1

if __name__ == '__main__':
    if '--count' in sys.argv:
        _d = [a for a in sys.argv[1:] if a[:2] == '20']
        _d0 = date.fromisoformat(_d[0]) if _d else datetime.now(timezone(timedelta(hours=9))).date()
        print(usable_count(_d0)); sys.exit(0)
    d0 = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    lines, base = build(d0)
    print(f"# 산킷 뉴스 {d0:%-m월 %-d일}  (기상청 발표 {base})")
    for i, l in enumerate(lines, 1):
        print(f"{i:2}. {l}")
    json.dump({"date": d0.isoformat(), "base": base, "lines": lines},
              open('data/latest/news_lines.json','w'), ensure_ascii=False, indent=1)
