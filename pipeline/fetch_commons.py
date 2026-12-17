#!/usr/bin/env python3
"""위키미디어 커먼즈에서 쓸 수 있는 사진을 모은다.
  python3 pipeline/fetch_commons.py [--limit 120]

공공누리(관광공사)만으로는 해외 스키장·산 사진이 없어 해외 기사를 글자 카드로
때우고 있었다. 커먼즈에는 CC BY / CC BY-SA / CC0 / PD 사진이 있고 저작자와
라이선스를 API가 함께 준다 — 크레딧을 정확히 달 수 있다.

받는 것: 허용 라이선스만. NC(비상업)·ND(변경금지)·출처 불명은 받지 않는다.
결과: assets/commons/<slug>.jpg 와 assets/commons/index.json
      (저작자, 라이선스, 원본 페이지, 크레딧 문구)
"""
import json, os, re, sys, time, urllib.parse, urllib.request

API = 'https://commons.wikimedia.org/w/api.php'
OUT = 'assets/commons'
UA = {'User-Agent': 'SANKIT-magazine/1.0 (+https://instagram.com/sankitmag; sankitmag@gmail.com)'}
LIMIT = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 120

# 쓸 수 있는 라이선스만. NC(비상업)·ND(변경금지)는 카드에 글자를 얹으므로 쓰지 않는다.
# 커먼즈는 'CC BY-SA 4.0' 처럼 공백으로 준다. 하이픈만 받던 정규식 때문에
# CC BY 계열이 전부 버려지고 PD·CC0 만 남았다(2026-12-04 확인). 공백·하이픈 모두 받는다.

try:
    from ko_names import KO2EN
except Exception:          # 단독 실행 대비
    KO2EN = {}


def with_ko(query):
    """로마자 산 이름으로 받은 사진에 한글 이름을 같이 적어 둔다 (2026-12-14).
    커먼즈 파일명이 로마자라 한글로 검색하면 못 찾는다."""
    low = query.lower()
    for ko, en in KO2EN.items():
        if en.lower() in low and ko not in query:
            return query + ' ' + ko
    return query


def lic_ok(raw):
    s = re.sub(r'[\s_-]+', ' ', (raw or '').strip().lower())
    if re.search(r'\b(nc|nd|noncommercial|non commercial|noderivs|no derivatives)\b', s):
        return False            # 비상업·변경금지는 카드에 글자를 얹으므로 쓸 수 없다
    if re.match(r'^(cc0|public domain|pdm|pd( |$)|no restrictions)', s):
        return True
    return bool(re.match(r'^cc by( sa)? ?[1234](\.\d)?', s))

OK_LIC = BAD = None             # 옛 이름을 쓰는 곳이 있으면 즉시 터지게 둔다

QUERIES = [
    # 2026-12-18: 겨울 철새 길(두루누비) 기사 — 창고에 두루미·철원 사진이 0장이었다
    'Cheorwon crane', 'red-crowned crane Korea', 'white-naped crane Korea',
    'Cheorwon winter', 'Hantan River Cheorwon', 'Songjiho Goseong', 'Gimpo Aegibong',
    'Gangjin bay', 'Haenam Gocheonam',
    # 국내 산·스키장
    '설악산', '북한산', '지리산', '한라산', '덕유산', '오대산', '태백산', '소백산',
    '용평리조트', '하이원', '알펜시아', '곤지암리조트', '무주덕유산리조트',
    # 해외 — 지금 사진이 0장이라 글자 카드로 때우는 곳들
    'Niseko ski', 'Hakuba ski', 'Sölden ski', 'Zermatt ski', 'Chamonix ski',
    'Whistler Blackcomb', 'Lake Tahoe ski', 'Aspen ski', 'Verbier ski',
    'Dolomites skiing', 'Alps ski resort', 'cross-country skiing',
    # 2026-12-11: 창고 649장에 '스키를 타는 사람' 사진이 한 장도 없었다.
    # 스키 장비 기사를 쓰는데 그릴 사진이 없어 표지의 73%가 검은색으로 나갔다.
    'alpine skiing carving', 'skier carving turn', 'downhill skier piste',
    'groomed piste skiing', 'ski slope skiers', 'skis on snow',
    'ski equipment', 'alpine skis', 'ski boots binding', 'ski lift skiers',
    'snowboarder slope', 'ski goggles helmet', 'ski racing slalom',
    # 2026-12-14: 겨울 이름이 붙은 한국 산 사진이 네 장뿐이라 매일 쓸 수가 없다.
    'Chiaksan snow',
    'Chiaksan winter',
    '치악산 설경',
    'Songnisan snow',
    'Songnisan winter',
    '속리산 설경',
    'Gyeryongsan snow',
    'Gyeryongsan winter',
    '계룡산 설경',
    'Mudeungsan snow',
    'Mudeungsan winter',
    '무등산 설경',
    'Wolchulsan snow',
    'Wolchulsan winter',
    '월출산 설경',
    'Juwangsan snow',
    'Juwangsan winter',
    '주왕산 설경',
    'Gayasan snow',
    'Gayasan winter',
    '가야산 설경',
    'Naejangsan snow',
    'Naejangsan winter',
    '내장산 설경',
    'Woraksan snow',
    'Woraksan winter',
    '월악산 설경',
    'Dobongsan snow',
    'Dobongsan winter',
    '도봉산 설경',
    'Gwanaksan snow',
    'Gwanaksan winter',
    '관악산 설경',
    'Cheonggyesan snow',
    'Cheonggyesan winter',
    '청계산 설경',
    'Surisan snow',
    'Surisan winter',
    '수리산 설경',
    'Unaksan snow',
    'Unaksan winter',
    '운악산 설경',
    'Myeongjisan snow',
    'Myeongjisan winter',
    '명지산 설경',
    'Hwaaksan snow',
    'Hwaaksan winter',
    '화악산 설경',
    'Yongmunsan snow',
    'Yongmunsan winter',
    '용문산 설경',
    'Yumyeongsan snow',
    'Yumyeongsan winter',
    '유명산 설경',
    'Cheonmasan snow',
    'Cheonmasan winter',
    '천마산 설경',
    'Chungnyeongsan snow',
    'Chungnyeongsan winter',
    '축령산 설경',
    'Soyosan snow',
    'Soyosan winter',
    '소요산 설경',
    'Gamaksan snow',
    'Gamaksan winter',
    '감악산 설경',
    'Manisan snow',
    'Manisan winter',
    '마니산 설경',
    'Gariwangsan snow',
    'Gariwangsan winter',
    '가리왕산 설경',
    'Dutasan snow',
    'Dutasan winter',
    '두타산 설경',
    'Cheongoksan snow',
    'Cheongoksan winter',
    '청옥산 설경',
    'Samaksan snow',
    'Samaksan winter',
    '삼악산 설경',
    'Gwangdeoksan snow',
    'Gwangdeoksan winter',
    '광덕산 설경',
    'Daeseongsan snow',
    'Daeseongsan winter',
    '대성산 설경',
    'Yeoninsan snow',
    'Yeoninsan winter',
    '연인산 설경',
    'Baegunsan snow',
    'Baegunsan winter',
    '백운산 설경',
    'Geumosan snow',
    'Geumosan winter',
    '금오산 설경',
    'Geumjeongsan snow',
    'Geumjeongsan winter',
    '금정산 설경',
    'Sinbulsan snow',
    'Sinbulsan winter',
    '신불산 설경',
    'Jaeyaksan snow',
    'Jaeyaksan winter',
    '재약산 설경',
    'Unmunsan snow',
    'Unmunsan winter',
    '운문산 설경',
    'Gajisan snow',
    'Gajisan winter',
    '가지산 설경',
    'Palgongsan snow',
    'Palgongsan winter',
    '팔공산 설경',
    'Biseulsan snow',
    'Biseulsan winter',
    '비슬산 설경',
    'Tohamsan snow',
    'Tohamsan winter',
    '토함산 설경',
    'Cheongnyangsan snow',
    'Cheongnyangsan winter',
    '청량산 설경',
    'Hwangmaesan snow',
    'Hwangmaesan winter',
    '황매산 설경',
    'Cheonseongsan snow',
    'Cheonseongsan winter',
    '천성산 설경',
    'Muhaksan snow',
    'Muhaksan winter',
    '무학산 설경',
    'Daedunsan snow',
    'Daedunsan winter',
    '대둔산 설경',
    'Maisan snow',
    'Maisan winter',
    '마이산 설경',
    'Moaksan snow',
    'Moaksan winter',
    '모악산 설경',
    'Seonunsan snow',
    'Seonunsan winter',
    '선운산 설경',
    'Baegamsan snow',
    'Baegamsan winter',
    '백암산 설경',
    'Gangcheonsan snow',
    'Gangcheonsan winter',
    '강천산 설경',
    'Jangansan snow',
    'Jangansan winter',
    '장안산 설경',
    'Minjujisan snow',
    'Minjujisan winter',
    '민주지산 설경',
    'Gibaeksan snow',
    'Gibaeksan winter',
    '기백산 설경',
    'Hwangseoksan snow',
    'Hwangseoksan winter',
    '황석산 설경',
    'Cheongwansan snow',
    'Cheongwansan winter',
    '천관산 설경',
    'Duryunsan snow',
    'Duryunsan winter',
    '두륜산 설경',
    'Jogyesan snow',
    'Jogyesan winter',
    '조계산 설경',
    'Paryeongsan snow',
    'Paryeongsan winter',
    '팔영산 설경',
    'Mireuksan snow',
    'Mireuksan winter',
    '미륵산 설경',
    'Yeonhwasan snow',
    'Yeonhwasan winter',
    '연화산 설경',
    'Hwawangsan snow',
    'Hwawangsan winter',
    '화왕산 설경',
    'Chilgapsan snow',
    'Chilgapsan winter',
    '칠갑산 설경',
    'Cheontaesan snow',
    'Cheontaesan winter',
    '천태산 설경',
    'Seonginbong snow',
    'Seonginbong winter',
    '성인봉 설경',
    'Namhansanseong snow',
    'Namhansanseong winter',
    '남한산성 설경',
    'Mungyeongsaejae snow',
    'Mungyeongsaejae winter',
    '문경새재 설경',
    'Hangyeryeong snow',
    'Hangyeryeong winter',
    '한계령 설경',
    'Jinburyeong snow',
    'Jinburyeong winter',
    '진부령 설경',
    'Seoraksan snow',
    'Seoraksan winter',
    '설악산 설경',
    'Jirisan snow',
    'Jirisan winter',
    '지리산 설경',
    'Deogyusan snow',
    'Deogyusan winter',
    '덕유산 설경',
    'Sobaeksan snow',
    'Sobaeksan winter',
    '소백산 설경',
    'Odaesan snow',
    'Odaesan winter',
    '오대산 설경',
    'Taebaeksan snow',
    'Taebaeksan winter',
    '태백산 설경',
    'Bukhansan snow',
    'Bukhansan winter',
    '북한산 설경',
    'Hallasan snow',
    'Hallasan winter',
    '한라산 설경',
    # 2026-12-14: 산악예보 114곳 중 겨울 표지로 쓸 사진이 있는 산이 8곳뿐이었다.
    # 나머지 70개 산은 한 장도 없어 엉뚱한 산 사진이 표지로 나갔다.
    '치악산 설경',
    '속리산 설경',
    '계룡산 설경',
    '무등산 설경',
    '월출산 설경',
    '주왕산 설경',
    '가야산 설경',
    '내장산 설경',
    '월악산 설경',
    '도봉산 설경',
    '관악산 설경',
    '청계산 설경',
    '수리산 설경',
    '운악산 설경',
    '명지산 설경',
    '화악산 설경',
    '용문산 설경',
    '유명산 설경',
    '천마산 설경',
    '축령산 설경',
    '소요산 설경',
    '감악산 설경',
    '마니산 설경',
    '가리왕산 설경',
    '두타산 설경',
    '청옥산 설경',
    '삼악산 설경',
    '광덕산 설경',
    '대성산 설경',
    '연인산 설경',
    '백운산 설경',
    '금오산 설경',
    '금정산 설경',
    '장산 설경',
    '신불산 설경',
    '재약산 설경',
    '운문산 설경',
    '가지산 설경',
    '팔공산 설경',
    '비슬산 설경',
    '토함산 설경',
    '청량산 설경',
    '황매산 설경',
    '천성산 설경',
    '무학산 설경',
    '대둔산 설경',
    '마이산 설경',
    '모악산 설경',
    '선운산 설경',
    '백암산 설경',
    '강천산 설경',
    '장안산 설경',
    '민주지산 설경',
    '기백산 설경',
    '황석산 설경',
    '천관산 설경',
    '두륜산 설경',
    '조계산 설경',
    '팔영산 설경',
    '미륵산 설경',
    '연화산 설경',
    '호구산 설경',
    '봉명산 설경',
    '방어산 설경',
    '화왕산 설경',
    '칠갑산 설경',
    '천태산 설경',
    '아미산 설경',
    '팔봉산 설경',
    '첨찰산 설경',
    '성인봉 설경',
    '남한산성 설경',
    '문경새재 설경',
    '한계령 설경',
    '진부령 설경',
    '치악산 등산',
    '속리산 등산',
    '계룡산 등산',
    '무등산 등산',
    '월출산 등산',
    '주왕산 등산',
    '가야산 등산',
    '내장산 등산',
    '월악산 등산',
    '도봉산 등산',
    '관악산 등산',
    '청계산 등산',
    '수리산 등산',
    '운악산 등산',
    '명지산 등산',
    '화악산 등산',
    '용문산 등산',
    '유명산 등산',
    '천마산 등산',
    '축령산 등산',
    '소요산 등산',
    '감악산 등산',
    '마니산 등산',
    '가리왕산 등산',
    '두타산 등산',
    '청옥산 등산',
    '삼악산 등산',
    '광덕산 등산',
    '대성산 등산',
    '연인산 등산',
    '백운산 등산',
    '금오산 등산',
    '금정산 등산',
    '장산 등산',
    'Chiaksan snow',
    'Songnisan snow',
    'Gyeryongsan snow',
    'Mudeungsan snow',
    'Wolchulsan snow',
    'Juwangsan snow',
    'Gayasan snow',
    'Naejangsan snow',
    'Woraksan snow',
    'Dobongsan snow',
    'Gwanaksan snow',
    'Unmunsan snow',
    'Gajisan snow',
    'Palgongsan snow',
    'Biseulsan snow',
    'Duryunsan snow',
    'Jogyesan snow',
    'Gariwangsan snow',
    'Dutasan snow',
    'Manisan snow',
    'Chiaksan mountain Korea',
    'Songnisan mountain Korea',
    'Gyeryongsan mountain Korea',
    'Mudeungsan mountain Korea',
    'Wolchulsan mountain Korea',
    'Juwangsan mountain Korea',
    'Gayasan mountain Korea',
    'Naejangsan mountain Korea',
    'Woraksan mountain Korea',
    'Dobongsan mountain Korea',
    'Gwanaksan mountain Korea',
    'Unmunsan mountain Korea',
    'Gajisan mountain Korea',
    'Palgongsan mountain Korea',
    'Biseulsan mountain Korea',
    'Duryunsan mountain Korea',
    'Jogyesan mountain Korea',
    'Gariwangsan mountain Korea',
    'Dutasan mountain Korea',
    'Manisan mountain Korea',
    # 자전거·하이킹 (2026-11-28 영역 확대)
    'mountain biking trail', 'road cycling peloton', 'gravel bike',
    'hiking trail mountain', 'backpacking tent mountain',
]

def api(**p):
    p.update(action='query', format='json')
    u = API + '?' + urllib.parse.urlencode(p)
    for _ in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(2)
    return {}

def slug(s):
    s = re.sub(r'[^\w가-힣]+', '_', s).strip('_').lower()
    return s[:60] or 'photo'

def main():
    os.makedirs(OUT, exist_ok=True)
    idx = {}
    ip = os.path.join(OUT, 'index.json')
    if os.path.exists(ip):
        idx = json.load(open(ip, encoding='utf-8'))
    have = {v.get('page') for v in idx.values()}
    got, report = 0, []

    for q in QUERIES:
        if got >= LIMIT:
            break
        d = api(generator='search', gsrsearch=f'{q} filetype:bitmap', gsrnamespace=6,
                gsrlimit=12, prop='imageinfo',
                iiprop='url|extmetadata|size', iiurlwidth=1600)
        pages = (d.get('query') or {}).get('pages') or {}
        n = 0
        for pg in pages.values():
            ii = (pg.get('imageinfo') or [{}])[0]
            meta = ii.get('extmetadata') or {}
            lic = (meta.get('LicenseShortName', {}).get('value') or '')
            if not lic_ok(lic):
                continue
            if ii.get('width', 0) < 1200:
                continue
            page = pg.get('title', '')
            if page in have:
                continue
            url = ii.get('thumburl') or ii.get('url')
            if not url or not url.startswith('https://'):
                continue
            author = re.sub(r'<[^>]+>', '', meta.get('Artist', {}).get('value', '') or '').strip()
            name = f'{slug(q)}_{slug(page.replace("File:", "").rsplit(".", 1)[0])}.jpg'
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                    data = r.read()
                if len(data) < 40000:
                    continue
                open(os.path.join(OUT, name), 'wb').write(data)
            except Exception:
                continue
            idx[name] = {'query': with_ko(q), 'page': page, 'author': author or '(미상)',
                         'license': lic.strip(),
                         'source': 'https://commons.wikimedia.org/wiki/' + urllib.parse.quote(page),
                         'credit': f'사진 {author or "Wikimedia Commons"} · {lic.strip()} · Wikimedia Commons'}
            have.add(page); n += 1; got += 1
            if got >= LIMIT:
                break
        report.append(f'  {q:<24} {n}장')
        time.sleep(0.4)

    json.dump(idx, open(ip, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n'.join(report))
    print(f'\n새 사진 {got}장 · 보관 {len(idx)}장 -> {OUT}')
    if got == 0 and not idx:
        print('::error::커먼즈에서 한 장도 받지 못했다')
        sys.exit(1)

if __name__ == '__main__':
    main()
