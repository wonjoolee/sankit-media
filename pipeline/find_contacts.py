#!/usr/bin/env python3
"""브랜드 사이트에서 프레스 연락처를 긁는다.

  python3 pipeline/find_contacts.py              # 전체
  python3 pipeline/find_contacts.py salomon head

프레스룸·연락처·회사소개 쪽을 훑어 mailto 와 본문 속 주소를 모으고,
press/media/pr 류를 앞에 세운다. 결과는 research/contacts_found.json.

**자동으로 명단에 넣지 않는다.** 사람이 보고 press_contacts.csv 로 옮긴다 —
엉뚱한 주소로 보내면 우리 평판이 깎인다.
프록시 때문에 로컬은 막힌다. 러너에서 돈다.
"""
import json, os, re, sys, urllib.request, urllib.error, concurrent.futures as cf

EMAIL = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
# 프레스 담당일 가능성이 높은 것
GOOD = re.compile(r'^(press|media|pr|presse|communication|comms|newsroom|publicrelations|'
                  r'press-?office|medien|prensa|ufficiostampa)[._-]?', re.I)
# 보내면 안 되는 것
JUNK = re.compile(r'(noreply|no-reply|donotreply|example\.|sentry|wixpress|@2x|\.png|\.jpg|'
                  r'\.svg|\.webp|\.gif|@sentry|placeholder|yourname|email@|'
                  r'\.min\.js|\.js$|first\.last|u003e|alpinejs)', re.I)
UA = {'User-Agent': 'Mozilla/5.0 (compatible; SankitMagazineBot/1.0; +mailto:sankitmag@gmail.com)'}
PATHS = ['', '/press', '/media', '/newsroom', '/contact', '/contact-us', '/about/contact',
         '/press-contact', '/media-contact', '/impressum', '/company/contact']

def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=15) as r:
            return r.read(500_000).decode('utf-8', 'ignore')
    except Exception:
        return ''

def scan(item):
    name, bases = item
    found = {}
    for base in bases:
        for p in PATHS:
            body = get(base.rstrip('/') + p)
            if not body:
                continue
            for e in set(EMAIL.findall(body)):
                e = e.strip('.').lower()
                if JUNK.search(e) or len(e) > 60:
                    continue
                local = e.split('@')[0]
                found[e] = max(found.get(e, 0), 2 if GOOD.match(local) else 1)
            if len(found) >= 12:
                break
        if found:
            break
    best = sorted(found.items(), key=lambda kv: (-kv[1], kv[0]))
    return name, [{'주소': e, '프레스 가능성': '높음' if s == 2 else '보통'} for e, s in best[:8]]

def load_targets():
    t = {}
    sc = 'research/pressroom_scan.json'
    if os.path.exists(sc):
        for k, v in json.load(open(sc, encoding='utf-8')).items():
            u = v.get('url')
            if u and 'cloudinary' not in u and '404' not in u:
                t.setdefault(k, []).append(u)
    try:
        sys.path.insert(0, 'pipeline')
        import importlib.util as iu
        sp = iu.spec_from_file_location('sp', 'pipeline/scan_pressrooms.py')
        m = iu.module_from_spec(sp); sp.loader.exec_module(m)
        for k, d in m.BRANDS.items():
            t.setdefault(k, []).append('https://' + d)
    except Exception as e:
        print('브랜드 목록을 못 읽었다:', e)
    return t

if __name__ == '__main__':
    want = [a.lower() for a in sys.argv[1:]]
    tg = {k: v for k, v in load_targets().items() if not want or k in want}
    out, hi = {}, 0
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for name, res in ex.map(scan, tg.items()):
            if not res:
                print(f'·  {name}'); continue
            out[name] = res
            top = [r for r in res if r['프레스 가능성'] == '높음']
            hi += bool(top)
            print(f"{'●' if top else '○'}  {name:<15}" + ', '.join(r['주소'] for r in res[:4]))
    os.makedirs('research', exist_ok=True)
    p = 'research/contacts_found.json'
    old = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
    old.update(out); json.dump(old, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\n주소를 찾은 브랜드 {len(out)}곳 · 그중 프레스 전용 주소가 있는 곳 {hi}곳')
    print('사람이 보고 research/press_contacts.csv 로 옮긴다 — 자동으로 넣지 않는다')
