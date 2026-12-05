#!/usr/bin/env python3
"""브랜드 프레스룸을 찾아 사용 조건 문구를 뽑는다 (EDITORIAL 47-1).

  python3 pipeline/scan_pressrooms.py            # 전체
  python3 pipeline/scan_pressrooms.py salomon    # 한 곳만

프록시 때문에 로컬에서는 대부분 막힌다. GitHub Actions 러너에서 돌린다.
결과는 research/pressroom_scan.json 에 쌓고, 사람이 읽고 pressrooms.md 로 옮긴다.
**자동으로 '쓸 수 있다'고 판정하지 않는다.** 문구를 찾아 줄 뿐이고,
판단은 사람이 한다. 조건이 안 적혀 있으면 묻는다(47-1).
"""
import json, os, re, sys, urllib.request, urllib.error, concurrent.futures as cf

BRANDS = {
 # 스키·산
 'atomic':'atomic.com','salomon':'salomon.com','arcteryx':'arcteryx.com','blackdiamond':'blackdiamondequipment.com',
 'peakperformance':'peakperformance.com','salewa':'salewa.com','ortovox':'ortovox.com',
 'scott':'scott-sports.com','elan':'elanskis.com','fischer':'fischersports.com',
 'rossignol':'rossignol.com','voelkl':'voelkl.com','head':'head.com','nordica':'nordica.com',
 'blizzard':'blizzard-ski.com','k2':'k2snow.com','lineskis':'lineskis.com','armada':'armadaskis.com',
 'dps':'dpsskis.com','stoeckli':'stoeckli.ch','kaestle':'kaestle.com','leki':'leki.com',
 'pomoca':'pomoca.com','grivel':'grivel.com','petzl':'petzl.com','mammut':'mammut.com',
 # 의류
 'patagonia':'patagonia.com','fjallraven':'fjallraven.com','haglofs':'haglofs.com',
 'norrona':'norrona.com','houdini':'houdinisportswear.com','montbell':'montbell.com',
 'columbia':'columbia.com','thenorthface':'thenorthface.com',
 # 자전거
 'shimano':'bike.shimano.com','sram':'sram.com','specialized':'specialized.com',
 'trek':'trekbikes.com','canyon':'canyon.com','santacruz':'santacruzbicycles.com',
 'cannondale':'cannondale.com','giant':'giant-bicycles.com','bianchi':'bianchi.com',
 # 관광청
 'jnto':'japan.travel','austria':'austria.info','canada':'destinationcanada.com',
 'newzealand':'newzealand.com','norway':'visitnorway.com','switzerland':'myswitzerland.com',
}
PAT = ['https://press.{d}/', 'https://pr.{d}/', 'https://media.{d}/', 'https://newsroom.{d}/',
       'https://{d}/press', 'https://{d}/media', 'https://{d}/newsroom', 'https://{d}/press-room']
# 허락하는 문구와 금지하는 문구를 **구분해서** 본다.
# 2026-12-05 첫 회차에서 'All rights reserved'·'Copyright ©' 를 조건 문구로 잡아
# 8곳이 쓸 수 있는 것처럼 보고됐다. 그 둘은 허락이 아니라 그 반대다.
GRANT = re.compile(
  r'(free (?:for|of charge for) editorial use|for editorial use(?: only)?|editorial use only'
  r'|licen[sc]e:?\s*media use|free for (?:press|media) use|may be used free of charge'
  r'|honorarfrei|zum (?:kostenlosen )?abdruck frei|frei zur ver(?:ö|oe)ffentlichung'
  r'|download(?: the)? images for media use|for (?:press|media) purposes only)', re.I)
CREDIT = re.compile(r'((?:please |must |kindly )?credit[^.\n]{0,70}'
                    r'|photo(?: credit| ?:)[^.\n]{0,50}|©\s*[A-Z][\w .&-]{2,40})')
LOGIN  = re.compile(r'(sign ?in|log ?in|register|accreditation|apply for access|request access)', re.I)
UA = {'User-Agent':'Mozilla/5.0 (compatible; SankitMagazineBot/1.0; +mailto:sankitmag@gmail.com)'}

def fetch(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20) as r:
            return r.status, r.geturl(), r.read(400_000).decode('utf-8', 'ignore')
    except urllib.error.HTTPError as e:
        return e.code, u, ''
    except Exception as e:
        return 0, u, str(e)[:60]

def scan(item):
    name, dom = item
    for p in PAT:
        u = p.format(d=dom)
        code, final, body = fetch(u)
        if code != 200 or len(body) < 800:
            continue
        txt = re.sub(r'<[^>]+>', ' ', body)
        grant  = [m.group(0).strip()[:110] for m in GRANT.finditer(txt)][:3]
        credit = [m.group(0).strip()[:70] for m in CREDIT.finditer(txt)][:2]
        login  = bool(LOGIN.search(txt))
        dl = bool(re.search(r'(download|\.zip|hi-?res|high.?resolution)', txt, re.I))
        if grant:
            v = '허락 문구 있음 — 사람이 확인하고 pressrooms.md 로 옮긴다'
        elif login:
            v = '기자 등록(로그인)이 있다 — 등록하면 사진과 조건이 함께 열린다'
        else:
            v = '프레스룸은 있으나 허락 문구 없음 — 메일로 물어본다'
        return name, {'url': final, '내려받기 보임': dl, '허락 문구': grant,
                      '크레딧 표기 예': credit, '기자 등록 있음': login, '판정': v}
    return name, {'url': None, '판정': '프레스룸을 찾지 못함 — 사이트 푸터를 사람이 본다'}

if __name__ == '__main__':
    want = sys.argv[1:]
    items = [(k, v) for k, v in BRANDS.items() if not want or k in want]
    out = {}
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for name, res in ex.map(scan, items):
            out[name] = res
            mark = ('●' if res.get('허락 문구') else
                    '◍' if res.get('기자 등록 있음') else
                    '○' if res.get('url') else '·')
            print(f"{mark} {name:<16}{res.get('url') or ''}")
            print(f"      {res['판정']}")
            for h in res.get('허락 문구', []):
                print(f"      허락: “{h}”")
    os.makedirs('research', exist_ok=True)
    p = 'research/pressroom_scan.json'
    old = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
    old.update(out)
    json.dump(old, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    ok = sum(1 for v in out.values() if v.get('허락 문구'))
    reg = sum(1 for v in out.values() if v.get('기자 등록 있음') and not v.get('허락 문구'))
    found = sum(1 for v in out.values() if v.get('url'))
    print(f"\n프레스룸 {found}곳 / {len(out)}곳"
          f" · 허락 문구 {ok}곳 · 기자 등록 가능 {reg}곳 · 물어볼 곳 {found-ok-reg}곳")
