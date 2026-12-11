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
import json, os, re, sys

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

if __name__ == '__main__':
    loud = False
    for d in (sys.argv[1:] or ['.']):
        w = check(d)
        if len(w) < 3:                      # 1~2개는 예측력이 없다. 조용히 넘어간다.
            continue
        loud = True
        name = f'{os.path.basename(os.path.dirname(d))}/{os.path.basename(d)}'
        print(f'::warning::[{name}] 하위권 특징이 {len(w)}가지 겹친다 '
              f'— 이런 글의 평균은 7.4점(중앙값 4), 보통은 14~15점이다')
        for x in w:
            print(f'  · {x}')
        print('  → 다시 쓰는 편이 낫다')
    if not loud:
        print('캡션·제목 점검 통과')


def check_images(slot_dir):
    """사진 경로가 깨졌거나 표지가 너무 어두우면 막는다 (2026-12-11).

    KIT 093: 파노라마를 4:5 카드에 띄워 표지의 73%가 검은색으로 나갔다.
    고치는 중에는 파일명을 틀려 97%가 검은색인 표지를 또 만들었다.
    둘 다 눈으로 보기 전에는 아무도 몰랐다."""
    import os, re, glob
    bad = []
    h = os.path.join(slot_dir, "kit.html")
    if os.path.exists(h):
        src = open(h, encoding="utf-8").read()
        for m in re.findall(r'<img[^>]+src="([^"]+)"', src):
            if m.startswith(("http://", "https://", "data:")):
                continue
            if not os.path.exists(os.path.normpath(os.path.join(slot_dir, m))):
                bad.append("사진 파일이 없다 — 검은 카드로 나간다: " + os.path.basename(m))
    cov = sorted(glob.glob(os.path.join(slot_dir, "01.jpg")))
    if cov:
        try:
            from PIL import Image
            import numpy as np
            a = np.array(Image.open(cov[0]).convert("L"))
            r = (a < 40).mean() * 100
            if r >= 55:
                bad.append(f"표지의 {r:.0f}%가 검은색이다 — 사진이 프레임을 못 채웠다 (58절)")
        except Exception as e:
            bad.append("표지를 못 읽었다: %s" % e)
    return bad
