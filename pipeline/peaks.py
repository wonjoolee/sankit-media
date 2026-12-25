#!/usr/bin/env python3
"""산악예보 지점 이름 — 2026-12-25 사고: '지리산(사량도)' 399m 의 +1도가 '지리산 +1도'로
실릴 뻔했다(실제 지리산 정상 -9도). 정상이 아닌 지점은 정상 글에서 빼고, 섬 산은 섬 이름을 붙인다."""
import re

NOT_PEAK = ('관리사무소', '대피소', '뱀사골', '탐방지원', '주차장')


def is_peak(name):
    return not any(w in name for w in NOT_PEAK)


def label(name):
    m = re.match(r'(.+?)\((.+?)\)', name.strip())
    if not m:
        return name.strip()
    base, sub = m.group(1).strip(), m.group(2).strip()
    if sub == '정상' or sub.endswith('봉'):
        return base
    return f'{sub} {base}'
