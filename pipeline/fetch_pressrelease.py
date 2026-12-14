#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""보도자료 뉴스룸에서 사진을 받아 assets/press/ 에 넣는다.

  python3 pipeline/fetch_pressrelease.py <브랜드> <라이선스> <사진 URL...>

사진 URL 은 뉴스룸 페이지를 읽어서 얻는다. mynewsdesk 같은 뉴스룸은
자바스크립트로 사진을 불러오기 때문에 정적 HTML 만 긁으면 한 장도 못 찾는다.
WebFetch 로 그 페이지에서 "모든 미디어 파일의 다운로드 URL과 파일명, 그리고
라이선스 표기"를 뽑은 다음, 그 주소들을 이 스크립트에 넘긴다.

왜 있나 (2026-12-11): 아토믹이 메일로 Redster Q 사진을 보냈는데 본문만 읽고
「Related media」를 보지 않아, 스키 기사를 스키 사진 없이 냈다. 메일 안의
링크는 추적 링크라 수명이 짧으니 뉴스룸 페이지에서 직접 받는다.

로컬에서 돌린다. mynewsdesk 의 원본 호스트(mnd-assets.mynewsdesk.com)는
작업 환경에서 바로 받아진다. 받아지지 않는 호스트면 그렇다고 말하고 멈춘다.
2026-12-14: 뉴스룸 URL 하나만 주고 긁게 만들었더니 0장이 나왔다. 두 단계다.

라이선스 표기는 뉴스룸 페이지에 적힌 그대로 넘긴다. 확인하지 않은 라이선스를
지어내지 않는다.
"""
import hashlib
import html
import json
import os
import re
import sys
import urllib.request

UA = {"User-Agent": "SANKIT-Magazine/1.0 (press; sankitmag@gmail.com)"}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "press")
MIN_BYTES = 40000          # 이보다 작으면 썸네일·아이콘이다


def get(url, timeout=120):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as f:
        return f.read()


def slug(s):
    s = re.sub(r"[^a-zA-Z0-9._-]+", "_", s).strip("_").lower()
    return s[:90] or hashlib.md5(s.encode()).hexdigest()[:12]


def find_media(page):
    """페이지에서 사진 주소를 모은다. 같은 사진의 작은 판본은 버린다."""
    cand = set()
    for m in re.findall(r'https?://[^\s"\'<>\\)]+?\.(?:jpg|jpeg|png)', page, re.I):
        m = html.unescape(m)
        if any(w in m.lower() for w in ("logo", "icon", "sprite", "avatar", "favicon")):
            continue
        cand.add(m)
    # mynewsdesk 는 /w_200,h_200/ 같은 크기 지시자를 떼면 원본이 나온다
    best = {}
    for u in cand:
        key = slug(os.path.basename(u.split("?")[0]))
        best[key] = re.sub(r"/(?:[cwhqf]_[^/]+,?)+/", "/", u)
    return best


def main():
    if len(sys.argv) < 4:
        print("쓰기: fetch_pressrelease.py <브랜드> <라이선스> <사진 URL...>")
        print("사진 URL 은 뉴스룸 페이지를 WebFetch 로 읽어서 얻는다.")
        return 2
    brand, lic = sys.argv[1], sys.argv[2]
    urls = sys.argv[3:]
    url = "뉴스룸 보도자료"
    best = {slug(os.path.basename(u.split("?")[0])) or "m%d" % n: u
            for n, u in enumerate(urls)}
    print("받을 사진 %d장" % len(best))

    os.makedirs(OUT, exist_ok=True)
    ipath = os.path.join(OUT, "index.json")
    idx = {}
    if os.path.exists(ipath):
        try:
            idx = json.load(open(ipath, encoding="utf-8"))
        except Exception:
            pass

    got = skipped = 0
    for key, u in sorted(best.items()):
        name = "%s_%s" % (slug(brand), key)
        if not name.lower().endswith((".jpg", ".jpeg", ".png")):
            name += ".jpg"
        p = os.path.join(OUT, name)
        if os.path.exists(p):
            skipped += 1
            continue
        try:
            b = get(u)
        except Exception as e:
            print("  건너뜀 %s — %s" % (key[:40], e))
            continue
        if len(b) < MIN_BYTES:
            continue
        open(p, "wb").write(b)
        idx[name] = {
            "credit": "사진 제공=%s" % brand,
            "license": lic,
            "source": url,
            "query": "%s press" % brand,
        }
        got += 1
        print("  받음 %s  %.1fMB" % (name, len(b) / 1e6))

    json.dump(idx, open(ipath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("새로 %d장, 이미 있던 것 %d장" % (got, skipped))
    if got == 0 and skipped == 0:
        print("한 장도 받지 못했다 — 페이지 구조가 다르거나 호스트가 막혀 있다.")
        return 1
    print("\n받은 사진은 큰 원본이다. 카드에 쓰기 전에 긴 변 2400px 로 줄인다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
