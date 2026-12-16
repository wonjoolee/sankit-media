# -*- coding: utf-8 -*-
"""캡션의 구조를 지침서(DOCTRINE.md 6절) 순서대로 맞춘다.

  제목 → 한 줄 요약 → 본문 → 「산킷 한 줄」 → 저장·공유 유도 → 다음 코너 예고
  → 출처 → 사진 크레딧 → 해시태그 3~7개

2026-12-16 측정: 최근 10건 중 「산킷 한 줄」 0건, 팔로우 유도 0건, 다음 코너 예고 1건.
규칙은 있었고 글에는 없었다. 그래서 글을 만드는 쪽에서 맞춘다.
"""
import re

BRAND = "산킷"

# 요일별 다음 코너 (0=월)
NEXT_CORNER = {
    0: "내일 아침 8시, 산킷 뉴스로 이어집니다.",
    1: "내일 아침 8시, 산킷 뉴스로 이어집니다.",
    2: "목요일에는 「이번 주 산킷」으로 한 주를 정리합니다.",
    3: "금요일에는 「주말 정상 날씨」를 올립니다.",
    4: "주말 산행 뒤, 월요일 아침 뉴스에서 다시 만납니다.",
    5: "일요일 밤까지 산에서 올라온 소식을 모읍니다.",
    6: "내일 아침 8시, 한 주의 첫 뉴스를 올립니다.",
}

FOLLOW = "계절이 바뀌는 곳을 매일 아침 8시에 한 장으로 — 저장해 두고, 팔로우해 두세요."


def _split_tags(text):
    """끝의 해시태그 묶음을 떼어 낸다."""
    lines = text.rstrip().split("\n")
    tags = []
    while lines and (not lines[-1].strip() or lines[-1].strip().startswith("#")):
        l = lines.pop()
        if l.strip().startswith("#"):
            tags.insert(0, l.strip())
    return "\n".join(lines).rstrip(), "\n".join(tags)


def _pull(lines, pattern):
    """조건에 맞는 줄을 본문에서 빼내어 돌려준다."""
    keep, taken = [], []
    for l in lines:
        (taken if re.match(pattern, l.strip()) else keep).append(l)
    return keep, taken


def finalize(caption, one_line=None, weekday=None, follow=True, next_corner=True, brand=BRAND):
    """구조를 맞춘다. 이미 있는 요소는 자리를 옮길 뿐 다시 쓰지 않는다."""
    body, tags = _split_tags(caption or "")
    lines = body.split("\n")

    # 출처 · 사진 크레딧 줄을 뒤로 모은다
    lines, src = _pull(lines, r"출처\s*[:：]")
    lines, cred = _pull(lines, r"(사진\s*[:：]|사진은|사진 |Photo)")
    # 이미 들어 있는 한 줄 판단·팔로우 유도는 중복으로 넣지 않는다
    lines, had_one = _pull(lines, rf"{brand} 한 줄")
    lines, had_fol = _pull(lines, r".*팔로우")
    # 다음 코너 예고도 빼 두었다가 제자리에 다시 넣는다 (두 번 돌려도 결과가 같아야 한다)
    _ncs = [re.escape(v) for v in NEXT_CORNER.values()]
    lines, had_nc = _pull(lines, r"(" + "|".join(_ncs) + r")")

    out = ["\n".join(lines).rstrip()]

    if had_one:
        out.append(had_one[0].strip())
    elif one_line:
        out.append(f"{brand} 한 줄 — {one_line.strip().rstrip('.')}")

    if had_fol:
        out.append(had_fol[0].strip())
    elif follow:
        out.append(FOLLOW)

    if had_nc:
        out.append(had_nc[0].strip())
    elif next_corner and weekday is not None:
        nc = NEXT_CORNER.get(weekday)
        if nc:
            out.append(nc)

    if src:
        out.append("\n".join(s.strip() for s in src))
    if cred:
        out.append("\n".join(c.strip() for c in cred))
    if tags:
        out.append(tags)

    return "\n\n".join(x for x in out if x.strip())


def missing(caption, brand=BRAND):
    """지침서 10절 체크리스트 중 글에서 확인할 수 있는 항목을 돌려준다."""
    c = caption or ""
    bad = []
    if not re.search(rf"{brand} 한 줄", c):
        bad.append("한 줄 판단 없음")
    if not re.search(r"팔로우", c):
        bad.append("팔로우 유도 없음")
    if not re.search(r"출처\s*[:：]", c):
        bad.append("출처 없음")
    n = len(re.findall(r"#\S+", c))
    # 지침서는 3~7개지만 인스타그램이 2025-12부터 게시물당 5개로 막는다(run_slot.trim_tags)
    if not (3 <= n <= 5):
        bad.append(f"해시태그 {n}개 (3~5개여야 한다)")
    return bad
