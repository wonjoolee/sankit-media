#!/usr/bin/env python3
"""발행 전 캡션·제목 점검 (EDITORIAL 53절).

  python3 pipeline/post_check.py queue/2026-12-06/slot2

추측이 아니라 좋아요 53건을 교차해서 나온 것만 본다.

**경고 1~2개는 말하지 않는다.** 실제 숫자로 검증했더니 예측력이 없었다 —
경고 1개 평균 14.3, 2개 15.4, 0개 11.3. 하나하나는 의미가 없다.
의미가 있는 것은 **3개 이상(평균 7.4, 중앙값 4)** 뿐이다.
그 아래에서 잔소리를 하면 아무도 안 보게 되고, 그러면 3개일 때도 안 본다.
막지는 않는다. 사람이 보고 판단한다.
"""
import datetime, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RITUAL = re.compile(r'(저장해\s*(두|놓)|저장하고|저장해\s*두세요|챙겨\s*두세요|꺼내\s*보세요)')

def check(d):
    p = os.path.join(d, 'post.json')
    if not os.path.exists(p):
        return []
    post = json.load(open(p, encoding='utf-8'))
    cap = (post.get('caption') or '').strip()
    if not cap:
        return []
    title = cap.split('\n')[0]
    w = []

    # ② 캡션 길이 — 900자 이상 평균 11.9 vs 500~900 평균 14.5
    if len(cap) >= 900:
        w.append(f'캡션 {len(cap)}자 — 900자 이상은 평균 11.9점(500~900자는 14.5점). 줄여라')

    # ③ 의례적 요청 — 효과 없음(13.2 vs 14.4)
    if RITUAL.search(cap[-220:]):
        w.append('끝의 "저장해 두세요" — 43건에 붙였고 효과가 없다. '
                 '현장에서 다시 볼 글이 아니면 빼라')

    # ④ 제목에 이름 나열 — 하위권 공통
    names = title.count('·') + title.count('ㆍ')
    if names >= 3:
        w.append(f'제목에 이름이 {names+1}개 — 시간표처럼 읽힌다. '
                 '검색 낱말은 캡션 첫 두 줄로 보내고 제목은 한 가지만 말하라')
    if len(title) >= 38:
        w.append(f'제목 {len(title)}자 — 길다')

    # 모른다고 말하는 제목
    if re.search(r'(아직이다|아직 모른다|미정이다|기다릴 때다)\s*(\(KIT|$)', title):
        w.append('제목이 "아직 모른다"고 말한다 — 읽을 이유가 사라진다. 아는 것만 제목에 써라')

    # 첫 번째 시험(PHILOSOPHY): 이 글을 같이 갈 사람에게 보낼 수 있는가.
    # 누구에게 보낼 글인지 한 줄로 못 적으면 통과하지 못한 것이다.
    send = (post.get('보낼 사람') or post.get('send_to') or '').strip()
    if not send:
        w.append('post.json 에 "보낼 사람" 이 비어 있다 — 누가 누구에게 왜 '
                 '보낼 글인지 한 줄로 적어라. 못 적으면 다시 써라 (PHILOSOPHY 시험 1)')
    elif len(send) < 12 or send in ('독자', '모두', '아무나', '산킷 독자'):
        w.append(f'"보낼 사람" 이 뭉뚱그려져 있다 ("{send}") — '
                 '구체적인 사람과 상황을 적어라')

    # ① 실행 가능성 — 통과 못 하면 알리기만
    ACT = ('마감','개장','예약','통제','닫','열린','주말','오늘','내일','준비','점검',
           '가져','고르','하는 법','전에','곳','시각','시간','코스','무료','요금')
    if not any(a in cap[:400] for a in ACT):
        w.append('"이번 주에 쓸 수 있는가" 시험을 통과하지 못한다 — '
                 '단순 정보 전달은 평균 12.1점(실행 가능한 정보는 15.9점). '
                 '해외 소재라면 뉴스 줄로 돌려라')
    return w


def check_images(slot_dir):
    """사진이 깨졌거나 표지가 비었거나 남의 브랜드 사진이면 막는다 (2026-12-11).

    KIT 093 이 이 세 가지를 한꺼번에 저질렀다. 표지의 73%가 빈 검은색이었고,
    스키 장비 기사인데 스키 사진이 없었고, 하마터면 아토믹 기사에 볼클 스키
    사진이 들어갈 뻔했다. 셋 다 눈으로 보기 전에는 아무도 몰랐다.

    여기서 걸리면 그 슬롯은 올리지 않는다. 경고가 아니다."""
    import glob
    bad = []
    h = os.path.join(slot_dir, 'kit.html')
    used = []
    if os.path.exists(h):
        src = open(h, encoding='utf-8').read()
        for m in re.findall(r'<img[^>]+src="([^"]+)"', src):
            if m.startswith(('http://', 'https://', 'data:')):
                continue
            used.append(os.path.basename(m))
            if not os.path.exists(os.path.normpath(os.path.join(slot_dir, m))):
                bad.append('사진 파일이 없다 — 검은 카드로 나간다: ' + os.path.basename(m))

    cov = os.path.join(slot_dir, '01.jpg')
    if os.path.exists(cov):
        try:
            from PIL import Image      # numpy 는 쓰지 않는다 — 러너에 없을 수 있다
            hgram = Image.open(cov).convert('L').histogram()
            r = sum(hgram[:40]) / float(sum(hgram)) * 100
            if r >= 55:
                bad.append('표지의 %.0f%%가 검은색이다 — 사진이 프레임을 못 채웠다 (58절)' % r)
        except Exception as e:
            bad.append('표지를 못 읽었다: %s' % e)

    # 계절 — 12~2월 표지는 이름·검색어에 겨울 낱말이 있어야 한다 (60절, 2026-12-14 개정)
    # 색으로 맞히려다 세 번 틀렸다. 단풍·철쭉은 초록 검사를 통과했고,
    # 밝기 검사는 흐린 하늘을 눈으로 셌다. 이름이 더 정확하다.
    if datetime.datetime.now().month in (12, 1, 2) and used:
        W = ('winter', 'snow', '설경', '겨울', '눈', 'seolgyeong', '雪',
             'ski', '스키', 'piste', 'frost', '상고대', '빙')
        idx = {}
        for src in ('commons', 'press', 'owner', 'library', 'news_bg'):   # 2026-12-15: owner 를 빼먹어 운영자 사진이 오탐됐다 · 12-16: news_bg 추가
            try:
                idx.update(json.load(open(os.path.join(ROOT, 'assets', src, 'index.json'),
                                          encoding='utf-8')))
            except Exception:
                pass
        cover = used[0].lower()
        q = str((idx.get(used[0]) or {}).get('query', '')).lower()
        # 보도자료 사진은 브랜드가 계절을 책임진다 — 이름 규칙을 적용하지 않는다
        is_press = '사진 제공' in str((idx.get(used[0]) or {}).get('credit', ''))
        if not is_press and not any(w in cover or w in q for w in W):
            bad.append('겨울 기사인데 표지 사진 이름에 겨울 낱말이 없다 — '
                       '계절이 맞는지 눈으로 확인하라 (60절): ' + used[0][:50])

    bad += check_brand(slot_dir, used)
    return bad


def _press_index():
    out = {}
    for src in ('press', 'owner'):
        p = os.path.join(ROOT, 'assets', src, 'index.json')
        try:
            out.update(json.load(open(p, encoding='utf-8')))
        except Exception:
            pass
    return out


# 창고에 사진을 가진 브랜드. 기사에 이름이 나오면 그 브랜드 사진을 써야 한다.
BRANDS = {
    'Atomic': ('아토믹', 'Atomic', 'Redster', 'Cloud Q', 'Bent Decode', 'Volant'),
    '파타고니아': ('파타고니아', 'Patagonia'),
}


def check_brand(slot_dir, used):
    """제품 기사는 그 브랜드의 사진을 써야 한다 (47절·57-1절).

    남의 브랜드 사진으로 때우는 것도, 사진 없이 내는 것도 막는다.
    창고에 그 브랜드 사진이 없으면 막지 않는다 — 요청부터 해야 하는 상황이라
    사람이 판단할 일이다."""
    pj = os.path.join(slot_dir, 'post.json')
    if not os.path.exists(pj):
        return []
    try:
        cap = json.load(open(pj, encoding='utf-8')).get('caption', '')
    except Exception:
        return []
    idx = _press_index()
    out = []
    for brand, words in BRANDS.items():
        if not any(w in cap for w in words):
            continue
        have = [k for k, v in idx.items() if brand in str(v.get('credit', ''))]
        if not have:
            continue                      # 창고에 없다 — 사람이 판단한다
        if not any(u in idx and brand in str(idx[u].get('credit', '')) for u in used):
            out.append('%s 기사인데 %s 사진을 쓰지 않았다 — 창고에 %d장 있다 (47절). '
                       'photos.py 로 찾아 넣어라' % (brand, brand, len(have)))
    return out


def check_doctrine(slot_dir):
    """지침서 10절 체크리스트 중 글만 보고 확인할 수 있는 것 — 걸리면 올리지 않는다.

    run_slot 이 올리기 직전에 caption.finalize() 로 팔로우 유도·다음 코너 예고·
    해시태그 개수는 맞춰 준다. 그래서 여기서는 기계가 대신 써 줄 수 없는 두 가지만 본다:
    한 줄 판단과 출처. (2026-12-16 측정: 최근 10건 중 한 줄 판단 0건)
    """
    pj = os.path.join(slot_dir, 'post.json')
    if not os.path.exists(pj):
        return []
    try:
        post = json.load(open(pj, encoding='utf-8'))
    except Exception as e:
        return ['post.json 을 읽지 못했다: %s' % e]
    cap = post.get('caption') or ''
    bad = []
    if not (post.get('one_line') or re.search(r'산킷 한 줄', cap)):
        bad.append('한 줄 판단이 없다 — post.json 에 one_line 을 넣거나 캡션에 「산킷 한 줄」을 적는다 (지침서 3·10절)')
    if not re.search(r'출처\s*[:：]', cap):
        bad.append('출처가 없다 — 어디서 가져온 숫자·소식인지와 발표 날짜를 적는다 (지침서 4절)')
    return bad


if __name__ == '__main__':
    blocking, loud = [], False
    for d in (sys.argv[1:] or ['.']):
        name = f'{os.path.basename(os.path.dirname(d))}/{os.path.basename(d)}'

        # ① 사진 — 걸리면 올리지 않는다.
        # 점검기가 터지는 것도 막는 쪽으로 센다. 한 슬롯만 빠지고 하루가 멈추지는 않는다.
        try:
            problems = check_images(d)
        except Exception as e:
            problems = ['사진 점검기가 터졌다 (%s: %s) — 눈으로 확인하기 전에는 올리지 않는다'
                        % (type(e).__name__, e)]
        for x in problems:
            print(f'::error::[{name}] {x}')
            blocking.append(name)

        # ② 지침서 체크리스트 — 걸리면 올리지 않는다.
        try:
            dp = check_doctrine(d)
        except Exception as e:
            dp = ['지침서 점검기가 터졌다 (%s: %s) — 눈으로 확인하기 전에는 올리지 않는다'
                  % (type(e).__name__, e)]
        for x in dp:
            print(f'::error::[{name}] {x}')
            blocking.append(name)

        # ③ 캡션·제목 — 알리기만. 1~2개는 예측력이 없어 조용히 넘어간다.
        try:
            w = check(d)
        except Exception as e:
            print(f'::warning::[{name}] 캡션 점검기가 터졌다: {type(e).__name__}: {e}')
            w = []
        if len(w) >= 3:
            loud = True
            print(f'::warning::[{name}] 하위권 특징이 {len(w)}가지 겹친다 '
                  f'— 이런 글의 평균은 7.4점(중앙값 4), 보통은 14~15점이다')
            for x in w:
                print(f'  · {x}')
            print('  → 다시 쓰는 편이 낫다')

    if blocking:
        print('::error::발행 전 점검에서 막혔다: ' + ', '.join(sorted(set(blocking))))
        sys.exit(1)
    if not loud:
        print('점검 통과')
