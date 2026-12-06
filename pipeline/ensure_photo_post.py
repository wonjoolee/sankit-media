#!/usr/bin/env python3
"""그날 사진 있는 글이 하나도 없으면 하나 만든다.

운영자 지시(2026-12-07): 매일 어떠한 일이 있어도 사진이 있는 콘텐츠가
반드시 하나는 올라가야 한다.

경고로는 보장이 안 된다. 그래서 이 스크립트가 빈 슬롯에 직접 만들어 넣는다.
재료는 매일 있다 — 산악예보 112곳과 사진 창고 639장.

  python3 pipeline/ensure_photo_post.py          # 오늘
  python3 pipeline/ensure_photo_post.py --dry    # 만들지 않고 상태만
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

def pick_photo(words):
    """창고에서 낱말에 맞는 사진 하나. 색인에서 크레딧까지 가져온다."""
    best = None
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
                if score and (best is None or score > best[0]):
                    best = (score, p, m.get('credit') or '사진 산킷')
    return best

def main():
    dry = '--dry' in sys.argv
    day = os.environ.get('DAY') or datetime.datetime.now(KST).strftime('%Y-%m-%d')
    slots = sorted(glob.glob(f'queue/{day}/slot*'))
    withp = [s for s in slots if has_photo(s)]
    if withp:
        print(f'{day}: 사진 있는 글 {len(withp)}건 — {", ".join(os.path.basename(s) for s in withp)}')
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

    base = re.sub(r'\(.*?\)', '', cold[0][0]).strip()
    got = pick_photo([base, '설악산', '북한산', '겨울', '능선']) or pick_photo(['산'])
    if not got:
        print('::error::사진 창고에서 쓸 사진을 찾지 못했다'); return 2
    _, photo, credit = got
    cred = credit if credit.startswith('사진') else '사진 ' + credit
    cred = cred.replace('사진 제공=', '사진 제공=')

    free = next((f'queue/{day}/slot{n}' for n in (4, 2, 5, 3)
                 if not os.path.isdir(f'queue/{day}/slot{n}')), None)
    if not free:
        print('::error::빈 슬롯이 없다'); return 3
    os.makedirs(free, exist_ok=True)

    tmpl = open('queue/2026-12-06/slot5/kit.html', encoding='utf-8').read()
    head = tmpl[:tmpl.index('<div class="card cover"')]
    rel = '../../../' + photo
    cards = f'''<div class="card cover" id="s1">
  <div class="press"><img src="{rel}"></div>
  <div class="wm">SANKIT<i>산킷</i></div>
  <div class="sub">산악예보 · 전국 정상부 {len(rows)}곳 · {dy[4:6]}.{dy[6:]}</div>
  <div class="h2l withsub">오늘 산 정상,<br>{'영하인 곳 ' + str(sub) + '곳' if sub else '영하인 곳이 없다'}</div>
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
    같은 날 같은 나라인데 정상 기온이 <b>{cold[0][2]['tmax']:.0f}℃부터 {warm[0][2]['tmax']:.0f}℃까지</b> 벌어집니다.
    어디로 가느냐가 옷차림을 바꿉니다.
  </div>
  <div class="foot"><span class="mono">SANKIT</span><span>sankitmag</span></div>
</div>
'''
    open(f'{free}/kit.html', 'w', encoding='utf-8').write(head + cards + '\n</body></html>')

    cap = (f"오늘 산 정상, {'영하인 곳 ' + str(sub) + '곳' if sub else '영하인 곳이 없다'}\n"
           f"{', '.join(re.sub(r'\\(.*?\\)', '', n).strip() for n, _, _ in cold[:3])} 등 "
           f"기상청 산악예보 전국 정상부 {len(rows)}곳, {dy[4:6]}월 {dy[6:]}일 기준\n\n"
           f"가장 추운 정상은 {re.sub(r'\\(.*?\\)', '', cold[0][0]).strip()}({cold[0][1]:,}m) "
           f"{cold[0][2]['tmax']:.0f}℃입니다. "
           f"가장 따뜻한 {re.sub(r'\\(.*?\\)', '', warm[0][0]).strip()} 정상은 {warm[0][2]['tmax']:.0f}℃입니다. "
           f"같은 날 같은 나라인데 정상 기온이 그만큼 벌어집니다.\n\n"
           f"출처: 기상청 산악예보(정상부)\n{cred}\n\n#겨울산행 #산악날씨 #등산")
    json.dump({"type": "weather", "role": "broad", "format": "A", "hook": "statement",
               "series": "오늘의 산", "region": "국내", "caption": cap, "tags": [], "card_tags": {},
               "보낼 사람": "주말에 어느 산으로 갈지 정하는 중인 사람에게 — 어디가 추운지 한눈에 보라고",
               "note": ("ensure_photo_post.py 가 자동으로 만들었다. 그날 사진 있는 글이 "
                        "하나도 없어서다(운영자 지시: 매일 반드시 하나). "
                        "숫자는 기상청 산악예보 당일 발표를 직접 집계했다.")},
              open(f'{free}/post.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    subprocess.run(['node', 'pipeline/render.js', f'{free}/kit.html', free], check=True)
    subprocess.run(['python3', 'pipeline/to_jpg.py', free], check=True)
    print(f'{os.path.basename(free)} 에 사진 글을 만들었다 — {os.path.basename(photo)}')
    return 0

if __name__ == '__main__':
    sys.exit(main())
