#!/usr/bin/env bash
# 금요일 21시 자리(slot3)가 비었으면 「주말 정상 날씨」를 만든다.  pipeline/weekend_ci.sh [YYYY-MM-DD]
#
# 2027-01-01: 새벽 02:27 실행이 playwright 없이 카드를 그리다 죽었다. post.json 은 이미
# 써 둔 뒤라 카드 없는 글이 slot3 을 차지했고, 그 뒤 실행은 모두 '이미 차 있다'며 지나가
# 21시 게시가 실패했다. 그래서 (1) 새벽에는 만들지 않고 (2) playwright 를 직접 깔고
# (3) 임시 폴더에서 카드까지 다 그려진 글만 queue 로 옮긴다.
set -uo pipefail
D="${1:-$(TZ=Asia/Seoul date +%F)}"
OUT="queue/$D/slot3"
TMP="queue/$D/_weekend_tmp"     # 사진 경로가 상대 경로라 slot3 과 같은 깊이여야 한다
trap 'rm -rf "$TMP"' EXIT

[ "$(date -d "$D" +%u)" = "5" ] || { echo "금요일이 아니다"; exit 0; }
# 제작 세션(06:23~07:35)에 먼저 기회를 준다.
if [ "$(TZ=Asia/Seoul date +%H%M)" -lt 0800 ] && [ -z "${FORCE_WEEKEND:-}" ]; then
  echo "08:00 전 — 건너뜀(제작 세션 담당)"; exit 0
fi
[ -e "$OUT/posted.json" ] && { echo "slot3 은 이미 올라갔다"; exit 0; }

cards() { find "$1" -maxdepth 1 -name '[0-9][0-9].jpg' 2>/dev/null | wc -l; }
if [ -e "$OUT/post.json" ]; then
  # 카드가 없고 이 스크립트가 만든 글일 때만 다시 만든다. 사람·제작 세션 글은 덮지 않는다(54절).
  if [ "$(cards "$OUT")" -gt 0 ] || ! grep -q 'weekend_post.py' "$OUT/post.json"; then
    echo "slot3 이 이미 차 있다 — 덮지 않는다 (EDITORIAL 54)"; exit 0
  fi
  echo "slot3 에 카드 없는 주말 글이 있다 — 다시 만든다"
fi

rm -rf "$TMP"
python3 -c "import PIL" 2>/dev/null || pip install -q pillow
python3 pipeline/weekend_post.py "$TMP" || { echo "주말 예보가 아직 다 안 들어왔다"; exit 0; }
if ! node -e "require('playwright')" 2>/dev/null; then
  npm i -s --no-save playwright@1.56.1
  npx -y playwright@1.56.1 install --with-deps chromium || npx -y playwright@1.56.1 install chromium
fi
node pipeline/render.js "$TMP/kit.html" "$TMP" && python3 pipeline/to_jpg.py "$TMP"
N=$(cards "$TMP")
if [ "$N" -lt 4 ]; then
  echo "::error::주말 글 카드가 ${N}장 — slot3 을 비워 둔다"; exit 1
fi
rm -rf "$OUT" && mv "$TMP" "$OUT"
echo "주말 글 카드 ${N}장"
