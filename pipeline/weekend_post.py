#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「주말 정상 날씨」 — 산악예보 114개 지점으로 주말 어디에 갈지 정해 준다.

왜 되살리나 (2026-12-15). 이 계정 최고 기록은 「주말 정상 날씨 #4」 49개다.
그런데 손으로 만들어야 해서 12-04 뒤로 끊겼다. 그 자리를 매일 도는
「오늘의 산」이 대신했고, 그건 25 → 17 → 9 → 6 으로 내려왔다.

11월엔 하루 4건을 올려도 글당 20.5 였다. 양이 문제가 아니라 **무엇을
올리느냐**가 문제였다. 가장 잘되던 형식을 자동으로 돌게 만든다.

  python3 pipeline/weekend_post.py [queue/YYYY-MM-DD/slotN]

금요일에 돌리면 토·일 예보를 읽는다. 데이터에 주말이 없으면 아무것도
만들지 않고 끝낸다(없는 예보를 지어내지 않는다).
"""
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import peaks
KST = datetime.timezone(datetime.timedelta(hours=9))
WD = '월화수목금토일'

# 권역 — 이름으로만 가른다. 모르는 산은 어느 쪽에도 넣지 않는다.
NORTH = ('설악산', '오대산', '태백산', '가리왕산', '치악산', '북한산', '도봉산',
         '관악산', '용문산', '화악산', '명지산', '소백산', '점봉산', '방태산',
         '계방산', '발왕산', '선자령', '두타산', '청옥산', '삼악산', '한계령',
         '진부령', '대관령', '미시령', '광덕산', '연인산', '축령산', '천마산')
SOUTH = ('지리산', '한라산', '무등산', '팔공산', '가야산', '내장산', '월출산',
         '덕유산', '속리산', '계룡산', '주왕산', '금정산', '장산', '가지산',
         '신불산', '재약산', '운문산', '비슬산', '천관산', '두륜산', '조계산',
         '모악산', '마이산', '대둔산', '천성산', '황매산', '토함산', '백암산')


def load():
    p = os.path.join(ROOT, 'data', 'latest', 'mountain_weather.json')
    return json.load(open(p, encoding='utf-8'))['data']


def weekend_days(d):
    """예보에 들어 있는 다음 토요일·일요일. 없으면 (None, None)."""
    keys = set()
    for m in d.get('mountains', []):
        keys |= set(m.get('days', {}).keys())
    sat = sun = None
    for k in sorted(keys):
        try:
            dt = datetime.datetime.strptime(k, '%Y%m%d').date()
        except ValueError:
            continue
        if dt.weekday() == 5 and sat is None:
            sat = k
        elif dt.weekday() == 6 and sun is None:
            sun = k
    return sat, sun


def rows_for(d, day):
    out = []
    for m in d.get('mountains', []):
        w = (m.get('days') or {}).get(day)
        if not w or w.get('tmax') is None or not peaks.is_peak(m['name']):
            continue
        out.append((peaks.label(m['name']), m.get('alt'), w))
    return out


def summarise(rows):
    """그날 하루를 숫자로 요약한다."""
    n = len(rows)
    pop60 = [r for r in rows if (r[2].get('pop_max') or 0) >= 60]
    pop80 = [r for r in rows if (r[2].get('pop_max') or 0) >= 80]
    sub = [r for r in rows if r[2]['tmin'] < 0]
    snow = [r for r in rows if r[2].get('sno') and '없' not in str(r[2]['sno'])]
    wind = [r for r in rows if (r[2].get('wsd_max') or 0) >= 14]
    return {'n': n, 'pop60': pop60, 'pop80': pop80, 'sub': sub,
            'snow': snow, 'wind': wind,
            'avg': sum(r[2]['tmax'] for r in rows) / max(n, 1)}


def side(rows, names):
    return [r for r in rows if any(x in r[0] for x in names)]


def verdict(sa, su, rs, ru):
    """가야 한다면 언제, 어디로. 숫자가 말하는 것만 적는다."""
    def wetness(s):
        return len(s['pop60']) / max(s['n'], 1)
    day = '토요일' if wetness(sa) < wetness(su) else '일요일'
    rows = rs if day == '토요일' else ru
    north, south = side(rows, NORTH), side(rows, SOUTH)

    def wet(g):
        return (sum(1 for r in g if (r[2].get('pop_max') or 0) >= 60) / len(g)) if g else 1.0
    where = ''
    if north and south and abs(wet(north) - wet(south)) >= 0.25:
        where = '북쪽' if wet(north) < wet(south) else '남쪽'
    return day, where, rows


def build(outdir):
    d = load()
    sat, sun = weekend_days(d)
    if not (sat and sun):
        have = '일요일' if sat else ('토요일' if sun else '토·일')
        print('예보에 주말이 다 들어오지 않았다(%s 없음) — 만들지 않는다. '
              '금요일에 돌리면 토·일이 모두 들어온다.' % have)
        return 2
    rs, ru = rows_for(d, sat), rows_for(d, sun)
    if len(rs) < 50 or len(ru) < 50:
        print('지점이 너무 적다 (토 %d, 일 %d) — 만들지 않는다' % (len(rs), len(ru)))
        return 2
    sa, su = summarise(rs), summarise(ru)
    day, where, best = verdict(sa, su, rs, ru)

    sat_d = datetime.datetime.strptime(sat, '%Y%m%d').date()
    sun_d = datetime.datetime.strptime(sun, '%Y%m%d').date()
    cold = sorted(best, key=lambda r: r[2]['tmax'])[:3]
    warm = sorted(best, key=lambda r: -r[2]['tmax'])[:3]
    # sse 는 114곳 중 13곳에만 있다. 있는 곳에서 가져온다.
    sse = ''
    for r in best:
        if r[2].get('sse'):
            sse = str(r[2]['sse']).strip()
            break

    data = {
        'sat': sat_d, 'sun': sun_d, 'sa': sa, 'su': su,
        'day': day, 'where': where, 'cold': cold, 'warm': warm, 'sse': sse,
        'base': d.get('base', ''),
    }
    os.makedirs(outdir, exist_ok=True)
    write_post(outdir, data)
    print('토 %s(%d곳) 일 %s(%d곳) → 가야 한다면 %s %s'
          % (sat, sa['n'], sun, su['n'], day, where or ''))
    print('  토: 강수 60%% 이상 %d곳, 아침 영하 %d곳, 눈 %d곳'
          % (len(sa['pop60']), len(sa['sub']), len(sa['snow'])))
    print('  일: 강수 60%% 이상 %d곳, 아침 영하 %d곳, 눈 %d곳'
          % (len(su['pop60']), len(su['sub']), len(su['snow'])))
    print('  가장 추운 곳:', ', '.join('%s %.0f도' % (r[0], r[2]['tmax']) for r in cold))
    print('  가장 따뜻한 곳:', ', '.join('%s %.0f도' % (r[0], r[2]['tmax']) for r in warm))
    if sse:
        print('  해 지는 시각:', sse)
    return 0


def _photo(words):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ensure_photo_post as epp
    return epp.pick_photo(words)


def write_post(outdir, D):
    """카드와 캡션을 쓴다. 숫자는 전부 예보에서 나온 것만 쓴다."""
    sa, su, best = D['sa'], D['su'], D['day']
    sat, sun = D['sat'], D['sun']
    # 표지는 그 주말 예보에 나온 한국 산의 사진이어야 한다(58-1절: 글의 주인공).
    # 일반 낱말('겨울','설경')로만 고르면 알프스·밴쿠버 사진이 한국 산 예보 표지로 나간다(12-18 실제로 그랬다).
    # 그래서 산 이름이 파일 경로에 들어 있는 사진만 받는다.
    names = [r[0].split('(')[0] for r in (D.get('cold') or []) + (D.get('warm') or [])]
    names += ['설악산', '태백산', '덕유산', '한라산', '지리산', '소백산', '오대산', '북한산']
    hit = None
    for nm in names:
        h = _photo([nm, 'winter', '설경', '겨울'])
        if h and nm in str(h[1]):
            hit = tuple(h) + (nm,)   # 찍힌 산 이름을 크레딧 앞에 밝힌다
            break
    rel, cred = ('', '')
    if hit:
        rel = os.path.relpath(hit[1], outdir)
        # pick_photo 는 (점수, 경로, 크레딧)을 준다. 예전엔 hit[0](점수)를 크레딧으로 읽어
        # CC BY-SA 사진에 저작자 표시가 빠졌다(51절).
        cred = hit[2] if len(hit) > 2 and isinstance(hit[2], str) else ''
        cred = re.sub(r'^사진\s*', '', cred)
        if len(hit) > 3 and cred:
            cred = '%s · %s' % (hit[3], cred)

    import paper
    head = paper.HEAD
    no = next_no()
    sub_sat, sub_sun = len(sa['sub']), len(su['sub'])
    wet_sat, wet_sun = len(sa['pop60']), len(su['pop60'])
    where = (' ' + D['where']) if D['where'] else ''

    def day_card(n, label, s_, sub, wet, lede):
        return f'''<div class="card" id="s{n}">
  <div class="m sans mast" style="top:70px">SANKIT<i>산킷</i></div>
  <div class="folio sans" style="top:70px">0{n} / 04</div>
  <div class="m rule" style="top:118px"></div>
  <div class="m sans kicker" style="top:176px">{label}</div>
  <div class="m h2" style="top:218px">아침 영하<br>{sub}곳</div>
  <div class="m" style="top:430px">
    <div class="row"><b>강수확률 60% 이상</b><span class="sans">{wet}곳</span></div>
    <div class="row"><b>눈 예보</b><span class="sans">{len(s_['snow'])}곳</span></div>
    <div class="row"><b>초속 14m 이상 바람</b><span class="sans">{len(s_['wind'])}곳</span></div>
    <div class="row" style="border-bottom:none"><b>정상 평균</b><span class="sans">{s_['avg']:+.0f}도</span></div>
  </div>
  <div class="m rule" style="top:756px;opacity:.14"></div>
  <div class="m lede" style="top:812px">{lede}</div>
  <div class="foot sans"><span>주말 정상 날씨</span><span>기상청 산악예보 {D['base'][4:6]}.{D['base'][6:8]} 발표</span></div>
</div>
'''

    def tbl(rows):
        return ''.join('<div class="row"><b>%s</b><span class="sans">%+.0f도</span></div>'
                       % (r[0], r[2]['tmax']) for r in rows)

    lede_sat = ('비나 눈이 올 만한 곳이 한 군데도 없습니다. 대신 아침 영하가 %d곳입니다.'
                % sub_sat) if wet_sat == 0 else ('%d곳 중 %d곳에 비나 눈이 예보돼 있습니다.'
                                                 % (sa['n'], wet_sat))
    lede_sun = ('비나 눈이 올 만한 곳이 한 군데도 없습니다. 아침 영하는 %d곳입니다.'
                % sub_sun) if wet_sun == 0 else ('%d곳 중 %d곳에 비나 눈이 예보돼 있습니다.'
                                                 % (su['n'], wet_sun))

    one = (f"이번 주말은 {best}{where}이 낫습니다 — 비·눈 예보 지점이 "
           f"토 {wet_sat}곳, 일 {wet_sun}곳입니다")
    cards = f'''<div class="card" id="s1">
  {'<img src="%s" style="position:absolute;left:0;top:0;width:1080px;height:640px;object-fit:cover">' % rel if rel else ''}
  <div class="m sans mast" style="top:690px">SANKIT<i>산킷</i></div>
  <div class="m rule" style="top:737px"></div>
  <div class="m sans kicker" style="top:775px">주말 정상 날씨 · 산악예보 {sa['n']}개 지점</div>
  <div class="m h" style="top:826px">{sat.month}.{sat.day}~{sun.day} 주말,<br>{best}{where}입니다</div>
  {'<div class="m cap sans" style="top:1070px">사진 %s</div>' % cred if cred else ''}
  <div class="foot sans"><span>KIT {no}</span><span>기상청 산악예보</span></div>
</div>

''' + day_card(2, f'토요일 {sat.month}.{sat.day}', sa, sub_sat, wet_sat, lede_sat) \
   + day_card(3, f'일요일 {sun.month}.{sun.day}', su, sub_sun, wet_sun, lede_sun) \
   + f'''<div class="card" id="s4">
  <div class="m sans mast" style="top:70px">SANKIT<i>산킷</i></div>
  <div class="folio sans" style="top:70px">04 / 04</div>
  <div class="m rule" style="top:118px"></div>
  <div class="m sans kicker" style="top:176px">{best} 기준</div>
  <div class="m h2" style="top:218px;font-size:60px">가장 추운 곳과<br>가장 따뜻한 곳</div>
  <div class="m" style="top:420px">{tbl(D['cold'])}<div style="height:34px"></div>{tbl(D['warm'])}</div>
  <div class="m rule" style="top:980px;opacity:.14"></div>
  <div class="m sans kicker" style="top:1120px">산킷 한 줄</div>
  <div class="m lede" style="top:1160px;opacity:1">{one}.</div>
  <div class="m lede" style="top:1010px">해는 {D['sse'] or '17시대'}에 집니다. 돌아올 시각부터 정하십시오.</div>
  <div class="foot sans"><span>주말 정상 날씨</span><span>기상청 산악예보</span></div>
</div>
'''
    open(os.path.join(outdir, 'kit.html'), 'w', encoding='utf-8').write(
        head + cards + '\n</body></html>')

    cold_s = ', '.join('%s %+.0f도' % (r[0], r[2]['tmax']) for r in D['cold'])
    warm_s = ', '.join('%s %+.0f도' % (r[0], r[2]['tmax']) for r in D['warm'])
    cap = (
        f"{sat.month}.{sat.day}~{sun.day} 주말, {best}{where}입니다\n\n"
        f"기상청 산악예보 {sa['n']}개 지점의 주말 예보를 전부 읽었습니다.\n\n"
        f"토요일 {sat.month}.{sat.day}\n"
        f"· 아침 영하 {sub_sat}곳\n· 강수확률 60% 이상 {wet_sat}곳\n"
        f"· 눈 예보 {len(sa['snow'])}곳\n· 정상 평균 {sa['avg']:+.0f}도\n\n"
        f"일요일 {sun.month}.{sun.day}\n"
        f"· 아침 영하 {sub_sun}곳\n· 강수확률 60% 이상 {wet_sun}곳\n"
        f"· 눈 예보 {len(su['snow'])}곳\n· 정상 평균 {su['avg']:+.0f}도\n\n"
        f"{best} 기준으로 가장 추운 곳은 {cold_s}이고, 가장 따뜻한 곳은 {warm_s}입니다.\n\n"
        f"해는 {D['sse'] or '17시대'}에 집니다. 마감 시각이 아니라 돌아올 시각부터 "
        f"정하고 출발 시각을 거꾸로 잡으십시오.\n\n"
        f"산킷 한 줄: {one}.\n\n"
        f"어디로 가시나요 — 댓글로 알려 주시면 그 산 예보를 더 찾아 드리겠습니다.\n\n"
        f"출처: 기상청 산악예보(정상부) {D['base'][4:6]}.{D['base'][6:8]} 발표\n"
        + (f"사진: {cred}\n" if cred else '')
        + "\n#주말산행 #겨울산행 #산악예보 #등산 #설악산 #지리산")
    json.dump({'type': 'weekly', 'role': 'broad', 'format': 'A', 'hook': 'number',
               'one_line': one,
               'series': '주말 정상 날씨', 'region': '국내', 'caption': cap,
               'tags': [], 'card_tags': {},
               '보낼 사람': '이번 주말 산에 갈지 말지 정하는 사람에게 — 어느 날 어디가 나은지 숫자로',
               'note': 'weekend_post.py 자동 생성. 숫자는 전부 산악예보에서 나온 것.'},
              open(os.path.join(outdir, 'post.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('카드 4장과 캡션(%d자)을 %s 에 썼다' % (len(cap), outdir))


def next_no():
    import glob
    ns = []
    for f in glob.glob(os.path.join(ROOT, 'queue/*/slot*/kit.html')):
        # 옛 틀(class="lab">KIT 0NN)과 종이 틀(<span>KIT 0NN</span>) 모두 센다.
        # 옛 정규식은 종이 틀을 못 읽어 12-18 주말 글이 이미 쓴 번호(98)를 받았다.
        for m in re.finditer(r'KIT (\d{2,3})\b', open(f, encoding='utf-8').read()):
            ns.append(int(m.group(1)))
    return '%03d' % ((max(ns) + 1) if ns else 1)


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/weekend'
    sys.exit(build(out))
