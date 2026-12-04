#!/usr/bin/env python3
"""사진 창고를 검색한다. 카드를 쓰기 전에 반드시 이것을 먼저 돌린다.

  python3 pipeline/photos.py 마무트 에어백 눈사태
  python3 pipeline/photos.py --brand mammut
  python3 pipeline/photos.py --stock          # 창고 현황만

왜 만들었나: 2026-12-04 마무트 기사를 '사진 0장'으로 글자 카드만 내보냈다.
그런데 창고에는 스위스관광청 108장, 커먼즈 279장이 놀고 있었다. 사진이
부족한 게 아니라 창고를 들여다보는 장치가 없었다. 카드는 손으로 쓰기 때문에
그 단계에서 검색을 빠뜨리면 아무도 잡아주지 않는다.

내는 것: 쓸 수 있는 경로 + 그대로 붙일 크레딧 문구.
"""
import json, os, re, sys, collections

DIRS = ['assets/owner', 'assets/press', 'assets/library', 'assets/commons']
IMG = re.compile(r'\.(jpe?g|png|webp)$', re.I)

def load():
    """창고 전체를 (경로, 검색어, 크레딧) 목록으로 만든다."""
    out = []
    for d in DIRS:
        if not os.path.isdir(d):
            continue
        idx = {}
        ip = os.path.join(d, 'index.json')
        if os.path.exists(ip):
            try: idx = json.load(open(ip, encoding='utf-8'))
            except Exception: idx = {}
        for root, _, files in os.walk(d):
            for f in sorted(files):
                if not IMG.search(f):
                    continue
                p = os.path.join(root, f)
                meta = idx.get(f) or idx.get(p) or {}
                # 검색에 쓸 말: 경로 + 폴더 이름 + 색인의 검색어·저작자·크레딧
                words = ' '.join([p, os.path.basename(root),
                                  str(meta.get('query', '')), str(meta.get('author', '')),
                                  str(meta.get('credit', '')), str(meta.get('title', '')),
                                  str(meta.get('note', ''))]).lower()
                cred = meta.get('credit')
                if not cred:
                    if '/assets/owner/' in '/' + p:
                        cred = '사진 산킷'
                    elif '/assets/press/' in '/' + p:
                        brand = os.path.basename(root)
                        cred = f'사진 제공={brand} (프레스 사진 — research/pressrooms.md 에서 조건 확인)'
                    else:
                        cred = '(크레딧 확인 필요)'
                out.append((p, words, cred, meta.get('license', '')))
    return out

def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    all_ = load()
    if '--stock' in sys.argv or not a and '--brand' not in ' '.join(sys.argv):
        c = collections.Counter()
        for p, *_ in all_:
            parts = p.split(os.sep)
            c[os.sep.join(parts[:3]) if parts[1] == 'press' else os.sep.join(parts[:2])] += 1
        print(f'창고 전체 {len(all_)}장\n')
        for k, n in sorted(c.items(), key=lambda kv: -kv[1]):
            print(f'  {k:<42}{n}장')
        if not a:
            print('\n검색: python3 pipeline/photos.py <낱말> [낱말...]')
            return
    if '--brand' in sys.argv:
        a += [sys.argv[sys.argv.index('--brand') + 1]]
    terms = [t.lower() for t in a]
    scored = []
    for p, w, cred, lic in all_:
        hit = sum(1 for t in terms if t in w)
        if hit:
            scored.append((hit, p, cred, lic))
    scored.sort(key=lambda x: (-x[0], x[1]))
    if not scored:
        print(f'"{" ".join(a)}" — 창고에 없다.')
        print('\n다음 순서로 간다:')
        print('  1) research/pressrooms.md 에서 그 브랜드 프레스룸을 본다')
        print('  2) 없으면 press.<브랜드>.com / <브랜드>.com/press / pr.<브랜드>.com 을 찾는다')
        print('  3) 조건이 안 적혀 있으면 프레스 주소로 한 줄 묻는다 (EDITORIAL 47-1)')
        print('  4) 제품 기사인데 제품 사진이 없으면 본 기사로 만들지 않는다 (EDITORIAL 47)')
        sys.exit(2)
    print(f'"{" ".join(a)}" — {len(scored)}장\n')
    for hit, p, cred, lic in scored[:30]:
        print(f'  {p}')
        print(f'      크레딧: {cred}' + (f'  [{lic}]' if lic else ''))
    if len(scored) > 30:
        print(f'\n  ... 그 밖에 {len(scored)-30}장')

if __name__ == '__main__':
    main()
