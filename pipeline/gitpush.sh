#!/usr/bin/env bash
# 생성물을 커밋하고 푸시한다.  pipeline/gitpush.sh "<커밋 메시지>" [경로...]
#
# 재시도 루프가 rebase 충돌을 정리하지 않아 같은 실패를 다섯 번 반복하던 문제를
# 고친다(2026-12-03 뉴스 제작). queue/ data/ research/ 는 기계가 만드는 파일이라
# 충돌하면 원격 것을 버리고 우리 것을 쓴다 — 나중에 만든 쪽이 더 최신이다.
set -uo pipefail

MSG="${1:?커밋 메시지가 필요하다}"; shift
PATHS=("$@"); [ ${#PATHS[@]} -eq 0 ] && PATHS=(queue data research)

git config user.name  "${GIT_BOT_NAME:-SANKIT bot}"
git config user.email "${GIT_BOT_EMAIL:-sankit-bot@users.noreply.github.com}"

git add -- "${PATHS[@]}" 2>/dev/null
if git diff --cached --quiet; then echo "바뀐 것 없음"; exit 0; fi
git commit -q -m "$MSG" || { echo "커밋할 것 없음"; exit 0; }

for i in 1 2 3 4 5; do
  git rebase --abort 2>/dev/null   # 지난 시도가 남긴 충돌을 먼저 치운다
  git merge  --abort 2>/dev/null
  if git pull --rebase --autostash -q 2>/dev/null && git push -q 2>/dev/null; then
    echo "푸시 성공 (시도 $i)"; exit 0
  fi
  # 충돌이면 생성물은 우리 것을 쓴다
  if [ -d .git/rebase-merge ] || [ -d .git/rebase-apply ]; then
    git checkout --ours -- "${PATHS[@]}" 2>/dev/null
    git add -- "${PATHS[@]}" 2>/dev/null
    if GIT_EDITOR=true git rebase --continue 2>/dev/null && git push -q 2>/dev/null; then
      echo "푸시 성공 (충돌 해소, 시도 $i)"; exit 0
    fi
    git rebase --abort 2>/dev/null
  fi
  sleep $((i * 7))
done

echo "::error::$MSG — 다섯 번 시도했으나 푸시하지 못했다"
exit 1
