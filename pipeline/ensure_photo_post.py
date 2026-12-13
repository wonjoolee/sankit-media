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
import glob, json, os, re, subprocess, sys, datetime, random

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

def greenness(path):
    """초록 화소 비율(%). 잎이 무성한 사진을 가려내는 데 쓴다."""
    from PIL import Image
    b = Image.open(path).convert('RGB').resize((64, 64)).tobytes()
    n = len(b) // 3
    return sum(1 for i in range(0, len(b), 3)
               if b[i+1] > b[i] + 12 and b[i+1] > b[i+2] + 12) / n * 100


def _ok_season(path, month=None):
    """12~2월에는 초록이 무성한 사진을 표지로 쓰지 않는다 (2026-12-13).

    12월 산 기온 기사 표지에 초록 잎이 무성한 설악산 곰 동상 사진이
    이틀 연속 올라갔다. 밝기와 비율만 보던 점검은 그걸 통과시켰다."""
    if month is None:
        month = datetime.datetime.now(KST).month
    if month not in (12, 1, 2):
        return True
    try:
        return greenness(path) < 6
    except Exception:
        return True


def recent_covers(days=7):
    """최근 며칠간 표지로 쓴 사진 이름. 같은 사진이 이틀 연속 나가는 것을 막는다
    (2026-12-13: 눈 덮인 설악산 한 장이 이틀 연속 표지로 나갈 뻔했다)."""
    out = set()
    today = datetime.datetime.now(KST).date()
    for i in range(1, days + 1):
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
                score = sum(2 for w in words if w and w.lower() in hay)
                if score and not _ok_shape(p):
                    continue          # 파노라마·초소형은 표지에서 띠가 된다 (EDITORIAL 58)
                if score and not _ok_season(p):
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
        _cn = re.sub(r'\(.*?\)', '', _cold[0]).strip()
        _wn = re.sub(r'\(.*?\)', '', _warm[0]).strip()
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
    dy = sorted({k for x in ms for k in x['days']})[0]
    rows = [(x['name'], round(float(x['alt'])), x['days'][dy]) for x in ms if dy in x['days']]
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

    tmpl = open('queue/2026-12-06/slot5/kit.html', encoding='utf-8').read()
    head = tmpl[:tmpl.index('<div class="card cover"')]
    rel = '../../../' + photo
    cards = f'''<div class="card cover" id="s1">
  <img class="bg" src="{rel}"><div class="scrim"></div>
  <div class="wm">SANKIT<i>산킷</i></div>
  <div class="sub">산악예보 · 전국 정상부 {len(rows)}곳 · {dy[4:6]}.{dy[6:]}</div>
  <div class="h2l withsub">{headline}</div>
  <div class="lab">오늘의 산</div>
  <div class="cred">PHOTO · {cred.replace('사진 ', '')}</div>
</div>

<div class="card dark" id="s2">
  <div class="wm">SANKIT<i>산킷</i></div><div class="kit mono">오늘의 산 · 02/03</div>
  <div class="kick" style="top:200px">가장 추운 정상 다섯</div>
  <div class="head" style="top:244px;right:56px;font-size:58px">오늘 춥게<br>걷고 싶다면</div>
  <div class="tbl" style="top:460px">
    {''.join(f'<div class="r"><b>{n[:16]}</b><span>{a:,}m · {w["tmax"]:.0f}℃</span></div>' for n, a, w in cold)}
  </div>
  <div class="foot"><span class="mono">SANKIT</span><span>기상청 산악예보</span></div>
</div>

<div class="card" id="s3">
  <div class="wm">SANKIT<i>산킷</i></div><div class="kit mono">오늘의 산 · 03/03</div>
  <div class="kick" style="top:200px">가장 따뜻한 정상</div>
  <div class="head" style="top:244px;right:56px;font-size:58px">남쪽은<br>아직 가을입니다</div>
  <div class="tbl" style="top:460px">
    {''.join(f'<div class="r"><b>{n[:16]}</b><span>{a:,}m · {w["tmax"]:.0f}℃</span></div>' for n, a, w in warm)}
  </div>
  <div class="call" style="left:56px;right:56px;top:980px;font-size:30px;line-height:1.55">
    {lead}<br><br>정상 기온이 <b>{cold[0][2]['tmax']:.0f}℃부터 {warm[0][2]['tmax']:.0f}℃까지</b> 벌어집니다.
  </div>
  <div class="foot"><span class="mono">SANKIT</span><span>sankitmag</span></div>
</div>
'''
    open(f'{free}/kit.html', 'w', encoding='utf-8').write(head + cards + '\n</body></html>')

    def _n(x):                      # 지점 이름에서 (정상)·(관리사무소) 를 뗀다
        return re.sub(r"\(.*?\)", "", x).strip()

    cap = (f"{headline.replace('<br>', ' ')}\n"
           f"{', '.join(_n(n) for n, _, _ in cold[:3])} 등 "
           f"기상청 산악예보 전국 정상부 {len(rows)}곳, {dy[4:6]}월 {dy[6:]}일 기준\n\n"
           f"{lead}\n\n"
           f"가장 추운 정상은 {_n(cold[0][0])} {cold[0][1]:,}m 로 {cold[0][2]['tmax']:.0f}℃입니다. "
           f"가장 따뜻한 {_n(warm[0][0])} 정상은 {warm[0][2]['tmax']:.0f}℃입니다. "
           f"같은 날 같은 나라인데 정상 기온이 그만큼 벌어집니다.\n\n"
           f"출처: 기상청 산악예보(정상부) {dy[4:6]}.{dy[6:]} 발표\n"
           f"{cred}\n\n#겨울산행 #산악날씨 #등산")
    json.dump({"type": "weather", "role": "broad", "format": "A", "hook": "statement",
               "series": "오늘의 산", "region": "국내", "caption": cap, "tags": [], "card_tags": {},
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
