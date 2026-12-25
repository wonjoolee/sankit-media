#!/usr/bin/env python3
"""「오늘의 산」 — 매일 도는 정규 슬롯 (2026-12-07 운영자 결정).

하루 3건 구성:
  slot1 08:00  뉴스 카드      news_ci.sh 완전 자동
  slot4 10:00  오늘의 산      이 스크립트 — 산악예보 + 사진
  slot2 12:10  본 기사        제작 세션이 손으로

사진 있는 글 하루 1건 보장도 겸한다. 재료는 매일 있다 —
산악예보 112곳과 사진 창고 639장.

**매일 같은 모양이면 금방 지겨워진다.** 그래서 그날 데이터를 보고 각도를
고른다(_angle). 첫 영하, 급강하, 바람, 비·눈, 정상과 입구 차이, 그리고
아무 일 없는 날의 남북 대비.

  python3 pipeline/ensure_photo_post.py          # 오늘 (slot4 가 비어 있으면)
  python3 pipeline/ensure_photo_post.py --dry    # 만들지 않고 상태만
  python3 pipeline/ensure_photo_post.py --force  # 이미 사진 글이 있어도 만든다
"""
import glob, json, math, os, re, subprocess, sys, datetime, random

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import peaks

KST = datetime.timezone(datetime.timedelta(hours=9))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTO_DIRS = ('assets/owner', 'assets/press', 'assets/library', 'assets/commons')

def has_photo(slot):
    html = ''
    for h in glob.glob(f'{slot}/*.html'):
        html += open(h, encoding='utf-8', errors='ignore').read()
    return bool(re.search(r'assets/(owner|press|library|commons)/', html)) \
        or os.path.exists(f'{slot}/cover.jpg')


def _ok_shape(path):
    """PANORAMA: 가로가 세로의 2배를 넘으면 4:5 표지에서 띠가 된다 (EDITORIAL 58)."""
    try:
        from PIL import Image
        w, h = Image.open(path).size
        return 0.6 <= w / h <= 2.0 and w >= 900
    except Exception:
        return True

def feels_like(t, v_ms):
    """기상청 체감온도. 기온 10도 이하·풍속 1.3m/s 이상에서 쓴다."""
    if t > 10:
        return t
    v = max(v_ms or 1.3, 1.3) * 3.6          # km/h
    return 13.12 + 0.6215 * t - 11.37 * v ** 0.16 + 0.3965 * v ** 0.16 * t


def sunset_hm(d, lat=37.5665, lon=126.9780):
    """일몰 시각(시, 분). 12월 서울 기준 실제값과 분 단위로 맞는 것을 확인했다."""
    n = d.toordinal() - datetime.date(2000, 1, 1).toordinal() + 0.5 - lon / 360
    M = (357.5291 + 0.98560028 * n) % 360
    C = 1.9148 * math.sin(math.radians(M)) + 0.02 * math.sin(math.radians(2 * M))
    L = (M + C + 180 + 102.9372) % 360
    Jt = n + 0.0053 * math.sin(math.radians(M)) - 0.0069 * math.sin(math.radians(2 * L))
    dec = math.asin(math.sin(math.radians(L)) * math.sin(math.radians(23.44)))
    cosw = ((math.sin(math.radians(-0.83)) - math.sin(math.radians(lat)) * math.sin(dec))
            / (math.cos(math.radians(lat)) * math.cos(dec)))
    w = math.degrees(math.acos(max(-1, min(1, cosw))))
    h = ((Jt + w / 360) % 1 * 24 + 9) % 24
    return int(h), int(round((h % 1) * 60)) % 60


def dress(feels):
    """체감온도에 맞는 옷차림. 일반적인 겨울 산행 기준이며 지어내지 않는다."""
    if feels >= 10:
        return ['긴팔 베이스 한 겹', '바람 불면 걸칠 얇은 셸', '오르면 더우니 출발은 춥게']
    if feels >= 5:
        return ['베이스 + 얇은 플리스', '방풍 셸은 배낭에', '얇은 장갑']
    if feels >= 0:
        return ['베이스 + 플리스 + 방풍 셸', '얇은 장갑과 비니', '정상에서 땀 식기 전에 한 겹 더']
    if feels >= -5:
        return ['보온 미드레이어까지 세 겹', '두꺼운 장갑, 비니, 넥게이터', '땀에 젖는 면 옷은 피한다']
    if feels >= -10:
        return ['세 겹 + 여벌 장갑', '넥게이터로 목과 턱까지', '쉴 때 바로 한 겹 덧입는다']
    return ['노출된 피부를 남기지 않는다', '고글과 방한 장갑', '정상 체류는 짧게']


def kit(feels, wind, pop, sub):
    """그날 조건에 맞는 장비. 조건이 맞을 때만 넣는다."""
    out = []
    if sub and pop >= 40:
        out.append('아이젠 — 정상이 영하이고 눈·비 확률이 있다')
    elif sub:
        out.append('아이젠 — 녹았다 언 구간이 남는다')
    if wind >= 10:
        out.append(f'방풍 셸 — 정상 바람 최대 초속 {wind:.0f}m')
    if pop >= 60 and feels > 0:
        out.append('방수 재킷과 여벌 양말 — 눈이 아니라 비다')
    if feels <= -5:
        out.append('보온병 — 따뜻한 물 한 통이 쉬는 시간을 바꾼다')
    out.append('헤드랜턴 — 배낭 맨 위에 둔다')
    return out[:3]


def greenness(path):
    """초록 화소 비율(%). 잎이 무성한 사진을 가려내는 데 쓴다."""
    from PIL import Image
    b = Image.open(path).convert('RGB').resize((64, 64)).tobytes()
    n = len(b) // 3
    return sum(1 for i in range(0, len(b), 3)
               if b[i+1] > b[i] + 12 and b[i+1] > b[i+2] + 12) / n * 100


WINTER_WORDS = ('winter', 'snow', '설경', '겨울', '눈', 'seolgyeong', '雪',
                'ski', '스키', 'piste', 'frost', '상고대', '빙')


def _ok_season(path, month=None, idx=None):
    """12~2월 표지는 이름이나 검색어에 겨울 낱말이 있어야 한다 (2026-12-14).

    색으로 계절을 맞히려다 세 번 틀렸다. 초록 검사는 단풍과 철쭉을 통과시켰고
    (12월 설경 기사에 보라색 철쭉 한라산이 걸렸다), 밝기·채도 검사는 흐린 하늘을
    눈으로 셌다(눈 없는 곰 동상 56%, 눈 덮인 겨울 설악산 4%).

    눈으로 34장을 확인했더니 이름·검색어에 겨울 낱말이 든 사진은 실제로 겨울이었다.
    픽셀보다 이름이 정확하다."""
    if month is None:
        month = datetime.datetime.now(KST).month
    if month not in (12, 1, 2):
        return True
    f = os.path.basename(path).lower()
    q = ''
    if idx is not None:
        q = str((idx.get(os.path.basename(path)) or {}).get('query', '')).lower()
    return any(w in f or w in q for w in WINTER_WORDS)

def recent_covers(days=7):
    """최근 며칠간 표지로 쓴 사진 이름. 같은 사진이 이틀 연속 나가는 것을 막는다
    (2026-12-13: 눈 덮인 설악산 한 장이 이틀 연속 표지로 나갈 뻔했다)."""
    out = set()
    today = datetime.datetime.now(KST).date()
    for i in range(0, days + 1):     # 오늘 다른 자리가 쓴 사진도 피한다 (2026-12-25)
        d = (today - datetime.timedelta(days=i)).strftime('%Y-%m-%d')
        for h in glob.glob(f'queue/{d}/slot*/kit.html'):
            try:
                t = open(h, encoding='utf-8').read()
            except Exception:
                continue
            for m in re.findall(r'<img[^>]+src="([^"]+)"', t):
                out.add(os.path.basename(m))
    return out


def pick_photo(words, avoid=None):
    """창고에서 낱말에 맞는 사진 하나. 색인에서 크레딧까지 가져온다."""
    best = None
    avoid = avoid if avoid is not None else recent_covers()
    for d in PHOTO_DIRS:
        idx = {}
        ip = os.path.join(d, 'index.json')
        if os.path.exists(ip):
            try: idx = json.load(open(ip, encoding='utf-8'))
            except Exception: pass
        for root, _, files in os.walk(d):
            for f in files:
                if not f.lower().endswith(('.jpg', '.jpeg', '.png')):
                    continue
                p = os.path.join(root, f)
                m = idx.get(f) or {}
                hay = (p + ' ' + str(m.get('query', ''))).lower()
                # 첫 낱말(그날의 산 이름)이 '겨울' 같은 일반 낱말에 밀리면 안 된다
                # (2026-12-14: 치악산을 찾는데 겨울캠핑 사진이 나왔다)
                score = sum((10 if n == 0 else 2)
                            for n, w in enumerate(words) if w and w.lower() in hay)
                if score and not _ok_shape(p):
                    continue          # 파노라마·초소형은 표지에서 띠가 된다 (EDITORIAL 58)
                if score and not _ok_season(p, idx=idx):
                    continue          # 겨울에 초록 사진은 쓰지 않는다 (EDITORIAL 60)
                if score and f in avoid:
                    continue          # 최근에 표지로 쓴 사진은 다시 쓰지 않는다
                if score and (best is None or score > best[0]):
                    best = (score, p, m.get('credit') or '사진 산킷')
    return best

def _angle(rows, prev_sub, prev_tag=None):
    """그날 데이터에 해당하는 각도를 우선순위대로 모아, 어제 쓴 것은 피해서 고른다.

    2026-12-12: 정상 기온차가 이틀 연속 15도여서 제목이 글자까지 똑같이 나갔고,
    발행기의 중복 검사가 어제 글을 오늘 것으로 보고 오늘 글을 건너뛰었다.

    날씨가 이틀 같으면 각도도 같은 게 맞다. 문제는 제목이 똑같은 것이었다.
    그래서 제목에 그날의 산 이름과 숫자를 넣어 매일 달라지게 했다.
    어제 각도는 '보통'이 아닌 다른 각도가 있을 때만 피한다 —
    각도를 피하려고 맥 빠진 평균 이야기로 내려가지 않는다."""
    sub  = sum(1 for _, _, w in rows if w['tmax'] < 0)
    tmax = [w['tmax'] for _, _, w in rows]
    wind = max((w.get('wsd_max') or 0) for _, _, w in rows)
    pop  = sum((w.get('pop_max') or 0) for _, _, w in rows) / max(len(rows), 1)
    avg  = sum(tmax) / len(tmax)
    spread = max(tmax) - min(tmax)

    c = []
    if sub and not prev_sub:
        c.append(('첫 영하', f'정상이 영하인 산이<br>{sub}곳 생겼습니다',
                  '올겨울 들어 처음입니다. 아이젠을 꺼낼 때가 됐습니다.'))
    if sub >= len(rows) * 0.5:
        c.append(('한겨울', f'정상 {len(rows)}곳 중<br>{sub}곳이 영하입니다',
                  '전국이 겨울로 들어섰습니다.'))
    if wind >= 14:
        c.append(('바람', f'정상 바람 최대<br>초속 {wind:.0f}m',
                  '초속 14m면 서 있기 어렵습니다. 능선은 피하십시오.'))
    if pop >= 60 and avg > 0:
        c.append(('비', f'오늘 산에 내리는 건<br>눈이 아니라 비입니다',
                  f'강수확률 평균 {pop:.0f}%, 정상 기온이 영상입니다. 젖은 바위가 미끄럽습니다.'))
    if pop >= 60 and avg <= 0:
        c.append(('눈', f'오늘은 정상에<br>눈이 내립니다',
                  f'강수확률 평균 {pop:.0f}%, 정상 기온이 영하입니다.'))
    if spread >= 14:
        _cold = min(rows, key=lambda r: r[2]['tmax'])
        _warm = max(rows, key=lambda r: r[2]['tmax'])
        _cn = peaks.label(_cold[0])
        _wn = peaks.label(_warm[0])
        c.append(('남북차',
                  f'{_cn} {_cold[2]["tmax"]:.0f}도,<br>{_wn} {_warm[2]["tmax"]:.0f}도',
                  f'같은 날인데 {spread:.0f}도 벌어집니다. 어디로 가느냐가 옷차림을 바꿉니다.'))
    if sub == 0:
        c.append(('영하 없음', '오늘 산 정상,<br>영하인 곳이 없습니다',
                  '12월인데 그렇습니다.'))
    # 데이터가 어느 쪽으로도 안 기울 때
    c.append(('보통', f'오늘 정상 평균<br>{avg:.0f}도', f'영하인 곳은 {sub}곳입니다.'))

    for cand in c:
        if cand[0] != prev_tag and cand[0] != '보통':
            return cand
    return c[0]


def main():
    dry = '--dry' in sys.argv
    day = os.environ.get('DAY') or datetime.datetime.now(KST).strftime('%Y-%m-%d')
    slots = sorted(glob.glob(f'queue/{day}/slot*'))
    withp = [s for s in slots if has_photo(s)]
    # 2026-12-07부터 「오늘의 산」은 매일 도는 정규 슬롯이다.
    # 사진 글이 이미 있어도 slot4 는 만든다 — 사진 보장은 그 결과로 따라온다.
    if withp:
        print(f'{day}: 사진 있는 글 {len(withp)}건 — {", ".join(os.path.basename(s) for s in withp)}')
    if os.path.isdir(f'queue/{day}/slot4') and '--force' not in sys.argv:
        print('slot4 가 이미 차 있다 — 건드리지 않는다')
        return 0
    print(f'::warning::{day}: 사진 있는 글이 하나도 없다 — 만든다')
    if dry:
        return 1

    # 재료: 오늘 산악예보
    mw = json.load(open('data/latest/mountain_weather.json', encoding='utf-8'))['data']
    ms = mw['mountains']
    # 2026-12-25 사고: 첫 날짜를 오늘로 여겨 어제 값(설악산 -2도)이 오늘 글로 나갔다. 실제는 -17도.
    # 오늘 날짜의 예보가 없으면 만들지 않는다.
    dy = day.replace('-', '')
    if sum(1 for x in ms if (x['days'].get(dy) or {}).get('tmin') is not None) < 50:
        print(f'::error::{day} 산악예보가 없다 — 어제 값으로 만들지 않는다'); return 0
    rows = [(x['name'], round(float(x['alt'])), x['days'][dy]) for x in ms if dy in x['days'] and peaks.is_peak(x['name'])]
    rows = [r for r in rows if r[2].get('tmax') is not None]
    cold = sorted(rows, key=lambda r: r[2]['tmax'])[:5]
    warm = sorted(rows, key=lambda r: -r[2]['tmax'])[:3]
    sub = sum(1 for _, _, w in rows if w['tmax'] < 0)

    # 어제 영하 지점 수 (첫 영하를 가리려고)
    prev_sub = None
    prev_tag = None
    pf = f'research/mountain_daily.json'
    try:
        _prev = json.load(open(pf, encoding='utf-8'))
        if _prev.get('day') != day:          # 오늘 기록이면 '어제'가 아니다
            prev_sub = _prev.get('sub')
            prev_tag = _prev.get('tag')      # 어제 쓴 각도는 피한다
        else:                                 # 같은 날 다시 돌린 경우
            prev_sub = _prev.get('prev_sub')
            prev_tag = _prev.get('prev_tag')
    except Exception:
        pass
    tag, headline, lead = _angle(rows, prev_sub, prev_tag)
    json.dump({'day': day, 'sub': sub, 'tag': tag,
               'prev_sub': prev_sub, 'prev_tag': prev_tag},
              open(pf, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'각도: {tag}')

    base = re.sub(r'\(.*?\)', '', cold[0][0]).strip()
    got = pick_photo([base, '설악산', '북한산', '겨울', '능선']) or pick_photo(['산'])
    if not got:
        print('::error::사진 창고에서 쓸 사진을 찾지 못했다'); return 2
    _, photo, credit = got
    cred = credit if credit.startswith('사진') else '사진 ' + credit
    cred = cred.replace('사진 제공=', '사진 제공=')

    # 「오늘의 산」은 slot4(10:00) 전용이다. 이미 차 있으면 손대지 않는다(EDITORIAL 54).
    free = f'queue/{day}/slot4'
    if os.path.isdir(free):
        print('slot4 가 이미 차 있다 — 건드리지 않는다'); return 0
    os.makedirs(free, exist_ok=True)

    # 기온 → 빛 → 옷차림 → 장비 (2026-12-13 운영자 지적)
    _cw = cold[0][2]
    wind_max = max((w.get('wsd_max') or 0) for _, _, w in rows)
    pop_avg = sum((w.get('pop_max') or 0) for _, _, w in rows) / max(len(rows), 1)
    sub_cnt = sum(1 for _, _, w in rows if w['tmax'] < 0)
    feels = feels_like(_cw['tmax'], _cw.get('wsd_max') or 0)
    _sh, _sm = sunset_hm(datetime.datetime.strptime(dy, '%Y%m%d').date())
    ss = f'{_sh}:{_sm:02d}'
    dress_list = dress(feels)
    kit_list = kit(feels, wind_max, pop_avg, sub_cnt)

    tmpl = open('queue/2026-12-06/slot5/kit.html', encoding='utf-8').read()
    head = tmpl[:tmpl.index('<div class="card cover"')]
    rel = '../../../' + photo
    def _n(x):                      # 지점 이름에서 (정상)·(관리사무소) 를 뗀다
        return peaks.label(x)

    warm_head = ('남쪽은<br>아직 가을입니다' if warm[0][2]['tmax'] >= 8 else
                 '그나마<br>덜 추운 곳' if warm[0][2]['tmax'] > -3 else '어디로 가도<br>영하입니다')
    cards = f'''<div class="card cover" id="s1">
  <img class="bg" src="{rel}"><div class="scrim"></div>
  <div class="wm">SANKIT<i>산킷</i></div>
  <div class="sub">산악예보 · 전국 정상부 {len(rows)}곳 · {dy[4:6]}.{dy[6:]}</div>
  <div class="h2l withsub">{headline}</div>
  <div class="lab">오늘의 산</div>
  <div class="cred">PHOTO · {cred.replace('사진 ', '')}</div>
</div>

<div class="card dark" id="s2">
  <div class="wm">SANKIT<i>산킷</i></div><div class="kit mono">오늘의 산 · 02/05</div>
  <div class="kick" style="top:200px">낮 최고기온이 가장 낮은 정상 다섯</div>
  <div class="head" style="top:244px;right:56px;font-size:58px">오늘 춥게<br>걷고 싶다면</div>
  <div class="tbl" style="top:460px">
    {''.join(f'<div class="r"><b>{_n(n)[:16]}</b><span>{a:,}m · {w["tmax"]:.0f}℃</span></div>' for n, a, w in cold)}
  </div>
  <div class="foot"><span class="mono">SANKIT</span><span>기상청 산악예보</span></div>
</div>

<div class="card" id="s3">
  <div class="wm">SANKIT<i>산킷</i></div><div class="kit mono">오늘의 산 · 03/05</div>
  <div class="kick" style="top:200px">낮 최고기온이 가장 높은 정상</div>
  <div class="head" style="top:244px;right:56px;font-size:58px">{warm_head}</div>
  <div class="tbl" style="top:460px">
    {''.join(f'<div class="r"><b>{_n(n)[:16]}</b><span>{a:,}m · {w["tmax"]:.0f}℃</span></div>' for n, a, w in warm)}
  </div>
  <div class="call" style="left:56px;right:56px;top:980px;font-size:30px;line-height:1.55">
    {lead}<br><br>정상 기온이 <b>{cold[0][2]['tmax']:.0f}℃부터 {warm[0][2]['tmax']:.0f}℃까지</b> 벌어집니다.
  </div>
  <div class="foot"><span class="mono">SANKIT</span><span>sankitmag</span></div>
</div>

<div class="card dark" id="s4">
  <div class="wm">SANKIT<i>산킷</i></div><div class="kit mono">오늘의 산 · 04/05</div>
  <div class="kick" style="top:200px">가장 추운 정상, 낮 기준</div>
  <div class="head" style="top:244px;right:56px;font-size:58px">체감 {feels:.0f}도,<br>해는 {ss}</div>
  <div class="tbl" style="top:450px">
    <div class="r"><b>입는다</b><span></span></div>
    {''.join(f'<div class="r"><b style="font-weight:400">· {x}</b><span></span></div>' for x in dress_list)}
    <div class="r" style="margin-top:22px"><b>챙긴다</b><span></span></div>
    {''.join(f'<div class="r"><b style="font-weight:400">· {x}</b><span></span></div>' for x in kit_list)}
  </div>
  <div class="foot"><span class="mono">SANKIT</span><span>체감온도 기상청 공식</span></div>
</div>

<div class="card dark" id="s5">
  <div class="wm">SANKIT<i>산킷</i></div><div class="kit mono">오늘의 산 · 05/05</div>
  <div class="kick" style="top:470px">산킷 한 줄</div>
  <div class="head" style="top:520px;left:56px;right:56px;font-size:52px;line-height:1.38">
    {_n(cold[0][0])} 정상은 낮에도 {cold[0][2]['tmax']:.0f}℃.<br>{(kit_list[0].split(' — ')[0].strip() if kit_list else '헤드랜턴')} 하나는<br>배낭에 넣고 출발하십시오.
  </div>
  <div class="call" style="left:56px;right:56px;top:1130px;font-size:26px;line-height:1.55;opacity:.72">
    계절이 바뀌는 곳을 매일 아침 8시에 한 장으로.
  </div>
  <div class="foot"><span class="mono">SANKIT</span><span>sankitmag</span></div>
</div>
'''
    open(f'{free}/kit.html', 'w', encoding='utf-8').write(head + cards + '\n</body></html>')

    cap = (f"{headline.replace('<br>', ' ')}\n"
           f"{', '.join(_n(n) for n, _, _ in cold[:3])} 등 "
           f"기상청 산악예보 전국 정상부 {len(rows)}곳, {dy[4:6]}월 {dy[6:]}일 기준\n\n"
           f"{lead}\n\n"
           f"가장 추운 정상은 {_n(cold[0][0])} {cold[0][1]:,}m 로 새벽 최저 {cold[0][2]['tmin']:.0f}℃, 낮 최고 {cold[0][2]['tmax']:.0f}℃입니다. "
           f"가장 따뜻한 {_n(warm[0][0])} 정상은 낮 최고 {warm[0][2]['tmax']:.0f}℃입니다. "
           f"같은 날 같은 나라인데 정상 기온이 그만큼 벌어집니다.\n\n"
           f"가장 추운 정상의 낮 체감온도는 {feels:.0f}℃입니다. 해는 {ss}에 집니다.\n\n"
           f"입는다\n" + ''.join(f'· {x}\n' for x in dress_list) + "\n"
           f"챙긴다\n" + ''.join(f'· {x}\n' for x in kit_list) + "\n"
           f"출처: 기상청 산악예보(정상부) {dy[4:6]}.{dy[6:]} 발표, 체감온도는 기상청 공식, 일몰은 서울 기준\n"
           f"{cred}\n\n#겨울산행 #산악날씨 #등산")
    # 산킷 한 줄 — 오늘 숫자에서 나오는 행동 결론 하나 (지침서 5·6절)
    _kit1 = kit_list[0].split(' — ')[0].strip() if kit_list else '헤드랜턴'
    one_line = (f"{_n(cold[0][0])} 정상은 낮에도 {cold[0][2]['tmax']:.0f}℃입니다. "
                f"{_kit1} 하나는 배낭에 넣고 출발하십시오")

    json.dump({"type": "weather", "role": "broad", "format": "A", "hook": "statement",
               "series": "오늘의 산", "region": "국내", "caption": cap, "tags": [], "card_tags": {},
               "one_line": one_line,
               "보낼 사람": "주말에 어느 산으로 갈지 정하는 중인 사람에게 — 어디가 추운지 한눈에 보라고",
               "note": ("ensure_photo_post.py 가 자동으로 만들었다. 그날 사진 있는 글이 "
                        "정규 슬롯이다(2026-12-07 운영자 결정, 하루 3건 구성). "
                        "숫자는 기상청 산악예보 당일 발표를 직접 집계했다.")},
              open(f'{free}/post.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    subprocess.run(['node', 'pipeline/render.js', f'{free}/kit.html', free], check=True)
    subprocess.run(['python3', 'pipeline/to_jpg.py', free], check=True)
    print(f'{os.path.basename(free)} 에 사진 글을 만들었다 — {os.path.basename(photo)}')
    return 0

if __name__ == '__main__':
    sys.exit(main())
