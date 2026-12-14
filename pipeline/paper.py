# -*- coding: utf-8 -*-
"""종이 바탕 편집 스타일 — 모노클·아파르타멘토 쪽 (2026-12-15 운영자 요청).

"너무 화려한 DAZED, 혹은 Icon 처럼 너무 과한 건 싫어요."

바뀐 것
- 바탕을 검정에서 종이색(#F2EFE8)으로, 글자는 먹색(#1C1B19)
- 제목을 산세리프 900 에서 **명조(Noto Serif CJK KR)** 로
- 여백을 56px 에서 84px 로, 머리글자 간격을 과하게 좁히지 않는다
- 굵은 색면 대신 **1px 실선**으로 구역을 나눈다
- 강조색은 하나만 — 기존 황토색 #8A5521
- 숫자는 tabular-nums 로 자리를 맞춘다

썸네일(110px)에서도 제목이 읽히는지 확인하고 크기를 정했다.
"""

PAPER = '#F2EFE8'
INK = '#1C1B19'
ACCENT = '#8A5521'

HEAD = """<!doctype html><meta charset="utf-8"><style>
@page{margin:0}
*{margin:0;padding:0;box-sizing:border-box}
body{background:#ccc}
.card{position:relative;width:1080px;height:1350px;overflow:hidden;
  background:%(paper)s;color:%(ink)s;
  font-family:'Noto Serif CJK KR','NanumMyeongjo','Noto Serif CJK JP',serif}
.sans{font-family:'Noto Sans CJK KR','Noto Sans CJK JP',sans-serif}
.m{position:absolute;left:84px;right:84px}
.rule{height:1px;background:%(ink)s;opacity:.28}
.mast{font-size:19px;letter-spacing:7px;font-weight:700}
.mast i{font-style:normal;opacity:.45;letter-spacing:2px;margin-left:10px;font-size:15px}
.folio{position:absolute;right:84px;font-size:16px;letter-spacing:3px;opacity:.5}
.kicker{font-size:17px;letter-spacing:4px;color:%(accent)s;font-weight:700}
.h{font-size:76px;line-height:1.24;font-weight:600;letter-spacing:-1px}
.h2{font-size:70px;line-height:1.26;font-weight:600;letter-spacing:-1px}
.lede{font-size:25px;line-height:1.72;opacity:.82}
.cap{font-size:15px;letter-spacing:1px;opacity:.5}
.row{display:flex;justify-content:space-between;align-items:baseline;
  padding:21px 0;border-bottom:1px solid rgba(28,27,25,.16);font-size:29px}
.row b{font-weight:500}
.row span{font-size:31px;font-variant-numeric:tabular-nums}
.foot{position:absolute;left:84px;right:84px;bottom:64px;display:flex;
  justify-content:space-between;font-size:15px;letter-spacing:2px;opacity:.45}
</style>
""" % {'paper': PAPER, 'ink': INK, 'accent': ACCENT}
