#!/usr/bin/env python3
"""올라간 인스타그램 게시물을 지운다. 운영자가 지시한 건에만 쓴다.

  python3 pipeline/delete_media.py <media_id> [<media_id> ...]

캐러셀은 컨테이너 ID 하나로 지워진다(안의 낱장은 따로 못 지운다).
IG_TOKEN 에 instagram_manage_contents 권한이 있어야 한다.

2026-12-11: KIT 093 을 사진 없이 내보냈다가 아토믹 제품 사진으로
다시 만들어 올리기 위해 만들었다(EDITORIAL 52 — 삭제는 기록을 남긴다).
"""
import os, sys, json, urllib.request, urllib.parse, urllib.error

B = "https://graph.facebook.com/v21.0"
T = os.environ.get("IG_TOKEN", "")


def delete(mid):
    url = f"{B}/{mid}?" + urllib.parse.urlencode({"access_token": T})
    req = urllib.request.Request(url, method="DELETE")
    try:
        with urllib.request.urlopen(req, timeout=60) as f:
            return True, f.read().decode()
    except urllib.error.HTTPError as e:
        return False, e.read().decode()[:400]
    except Exception as e:
        return False, str(e)


def main():
    if not T:
        print("::error::IG_TOKEN 이 없다"); return 2
    ids = sys.argv[1:]
    if not ids:
        print("::error::지울 media id 를 달라"); return 2
    bad = 0
    for mid in ids:
        ok, msg = delete(mid)
        print(("지움  " if ok else "실패  ") + mid + "  " + msg[:200])
        if not ok:
            bad += 1
    if bad:
        print("::error::%d건 삭제 실패" % bad)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
