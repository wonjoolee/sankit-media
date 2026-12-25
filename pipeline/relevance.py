#!/usr/bin/env python3
"""한국 독자에게 쓸모 있는 소식인가 (운영자, 2026-12-24 · EDITORIAL 73).

12-24 뉴스 표지가 '유타 브라이튼 리조트 리프트권 200장 무료'였다. 같은 파일에
'평창 알펜시아 12.25 리프트권 무료'가 있었는데 해외 4줄 고정에 밀려 잘렸다."""
import re

DOM = ('🇰🇷', '🚫')
# 읽고 나서 갈지 말지, 살지 말지가 바뀌는 말
ACT = ('개장', '문 연', '문 열', '운영 재개', '운행', '첫 출발', '개통', '다시 열', '개방', '해제',
       '통제', '휴장', '폐장', '예약', '마감', '무료', '할인', '리프트권', '스키패스', '불꽃',
       '해맞이', '일출', '축제', '야간', '셔틀', '리콜', '눈 예보', '대설', '준공', '인상', '인하')
PLACE = ('스키장', '리조트', '산', '봉', '탐방로', '등산로', '국립공원', '케이블카', '슬로프', '둘레길', '숲길')
# 독자가 할 일이 없는 소식
DULL = ('후원', '출시', '컬렉션', '엄벌', '적발', '수상', '시상', '인수', '매각', '실적', '개소',
        '주총', '의원', '협약', '육성', '영입', '세탁', '전략', '선임', '만족도', '간담회', '렌탈샵')
SAFETY = ('리콜', '판매 중지', '안전 경고')
KOR = ('한국인', '한국 선수', '국내 출시', '국내 판매', '인천', '코리아')
JP_GO = ('개장', '문 연', '휴장', '연기', '예약', '결항', '적설', '불꽃', '운행')


def bare(l):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', l)).strip()


def is_dom(l):
    return l.startswith(DOM)


def overseas_ok(l):
    """해외 소식: 안전, 한국과 직접 닿는 것, 일본 스키장 운영만."""
    t = bare(l)
    if '🚲' in t:
        return False
    return (any(w in t for w in SAFETY + KOR)
            or (t.startswith('🇯🇵') and '스키' in t and any(w in t for w in JP_GO)))


def score(l):
    """클수록 앞. 0 이하면 국내 소식이라도 싣지 않는다."""
    t = bare(l)
    s = 3 * min(3, sum(w in t for w in ACT)) + (3 if any(w in t for w in PLACE) else 0)
    if re.search(r'\d{1,2}\.\d{1,2}|\d{1,2}일', t):
        s += 3
    s -= 6 * sum(w in t for w in DULL)
    if '🚲' in t:
        s -= 6
    if any(w in t for w in SAFETY):
        s += 9
    return s


def lead(lines):
    """표지·한 줄 후보. 국내(또는 안전) 소식 중 행동이 바뀌는 것만. 없으면 None."""
    c = [l for l in lines if not l.startswith('## ')
         and (is_dom(l) or any(w in bare(l) for w in SAFETY)) and score(l) >= 6]
    return max(c, key=score) if c else None
