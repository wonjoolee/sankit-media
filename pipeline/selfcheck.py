#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""내가 "만들었다"고 믿는 것이 실제로 존재하고 도는지 센다.

왜 있나 (2026-12-14). 2026-12-11~14 사이에 같은 종류의 사고가 여섯 번 났다.

  check_images          0단계  한 번도 실행되지 않는 자리에 정의함
  continue-on-error     4단계  실패를 무시하도록 설정해 둠
  published.json 장부   2단계  러너에서 돌고 커밋이 안 돼 버려짐
  fetch_pressrelease    0단계  생성 명령이 거부됐는데 결과를 안 읽고 규칙만 씀
  env: 중복             -      이미 있는 블록을 안 읽고 하나 더 붙임
  rebase 충돌           -      git status 를 안 보고 --continue

전부 "썼다"를 "된다"로 친 결과다. 이 스크립트는 그 믿음을 사실과 대조한다.

  python3 pipeline/selfcheck.py

이상이 있으면 종료코드 1.
"""
import datetime
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
BAD = []
OK = []


def bad(msg):
    BAD.append(msg)


def ok(msg):
    OK.append(msg)


def c1_referenced_files_exist():
    """EDITORIAL 과 워크플로가 가리키는 스크립트가 실제로 있는가."""
    miss = set()
    for src in ['pipeline/EDITORIAL.md'] + glob.glob('.github/workflows/*.yml'):
        if not os.path.exists(src):
            continue
        txt = open(src, encoding='utf-8').read()
        # 'pipeline/x.py' 와 접두어 없는 'x.py' 둘 다 센다.
        # 2026-12-14: EDITORIAL 이 접두어 없이 적어서 없는 스크립트를 놓쳤다.
        names = set(re.findall(r'pipeline/([a-z0-9_]+\.py)', txt))
        names |= set(re.findall(r'`([a-z0-9_]+\.py)`', txt))
        names |= set(re.findall(r'(?<![\w/])([a-z0-9_]+\.py)(?=\s|$|[,.)])', txt))
        for m in names:
            if m in ('setup.py',):
                continue
            if not os.path.exists(os.path.join('pipeline', m)):
                miss.add('%s 가 없다 (%s 가 가리킴)' % (m, os.path.basename(src)))
    for m in sorted(miss):
        bad(m)
    if not miss:
        ok('가리키는 스크립트가 모두 있다')


def c2_dead_code_below_main():
    """if __name__ 아래에 def 가 있으면 그 함수는 영영 안 돈다."""
    hit = []
    for f in glob.glob('pipeline/*.py'):
        s = open(f, encoding='utf-8').read()
        m0 = re.search(r'^if __name__', s, re.M)   # 문자열 속 언급이 아니라 실제 구문
        if not m0:
            continue
        i = m0.start()
        for m in re.finditer(r'^def (\w+)', s[i:], re.M):
            hit.append('%s 의 %s() 가 __main__ 블록 아래에 있다 — 실행되지 않는다'
                       % (os.path.basename(f), m.group(1)))
    for h in hit:
        bad(h)
    if not hit:
        ok('__main__ 아래에 묻힌 함수 없음')


def c3_duplicate_env():
    """한 단계에 env: 가 둘이면 뒤엣것만 남고 앞엣것(토큰 등)이 사라진다."""
    hit = []
    for f in glob.glob('.github/workflows/*.yml'):
        txt = open(f, encoding='utf-8').read()
        for st in re.split(r'\n      - name: ', txt)[1:]:
            if len(re.findall(r'^        env:$', st, re.M)) > 1:
                hit.append('%s: "%s" 단계에 env: 가 둘이다' %
                           (os.path.basename(f), st.split('\n')[0][:40]))
    for h in hit:
        bad(h)
    if not hit:
        ok('env: 중복 없음')


def c3b_workflows_parse():
    """워크플로 yaml 이 깨지면 그 워크플로는 영영 안 돈다 (2026-12-14).

    들여쓰기를 날린 편집 때문에 fetch-owner-photos.yml 이 파싱되지 않았고,
    푸시마다 '경로 이름'으로 실패 알림이 갔다. 깨진 워크플로는 실행 자체가 안 된다."""
    try:
        import yaml
    except ImportError:
        ok('워크플로 yaml 확인 건너뜀 (yaml 없음)')
        return
    bad = []
    for f in sorted(glob.glob('.github/workflows/*.yml')):
        try:
            yaml.safe_load(open(f, encoding='utf-8'))
        except Exception as e:
            bad.append('%s 가 파싱되지 않는다 — 실행 자체가 안 된다: %s'
                       % (os.path.basename(f), str(e).split('\n')[0]))
    for b in bad:
        BAD.append(b)
    if not bad:
        ok('워크플로 yaml 모두 파싱됨')


def c4_conflict_markers():
    out = subprocess.run(['grep', '-rln', '-e', '^<<<<<<< ', '-e', '^>>>>>>> ',
                          '--exclude-dir=.git', '.'], capture_output=True, text=True)
    files = [x for x in out.stdout.split('\n') if x.strip()]
    for f in files:
        bad('충돌 표시가 남아 있다: %s' % f)
    if not files:
        ok('충돌 표시 없음')


def c5_broken_json():
    n = 0
    for f in glob.glob('queue/**/*.json', recursive=True) + glob.glob('research/*.json'):
        n += 1
        try:
            json.load(open(f, encoding='utf-8'))
        except Exception as e:
            bad('깨진 json: %s — %s' % (f, e))
    ok('json %d개 읽힘' % n)


def c6_ledger_current():
    """장부가 실제 게시 기록을 따라오고 있는가. 안 따라오면 커밋이 안 되는 것이다."""
    try:
        led = json.load(open('research/published.json', encoding='utf-8'))
    except Exception as e:
        bad('장부를 읽을 수 없다: %s' % e)
        return
    missing = []
    for pj in glob.glob('queue/*/slot*/posted.json'):
        day = pj.split('/')[1]
        slot = pj.split('/')[2].replace('slot', '')
        if slot not in led.get(day, {}):
            missing.append('%s slot%s' % (day, slot))
    if missing:
        bad('게시했는데 장부에 없다 (%d건): %s' % (len(missing), ', '.join(sorted(missing)[-5:])))
    else:
        ok('장부가 게시 기록과 일치 (%d일치)' % len(led))


def c7_guards_ran_recently():
    """사진 게이트가 최근 발행에서 실제로 돌았는가. gh 가 없으면 건너뛴다."""
    try:
        ids = subprocess.run(['gh', 'run', 'list', '--workflow=publish.yml', '-L', '3',
                              '--json', 'databaseId', '-q', '.[].databaseId'],
                             capture_output=True, text=True, timeout=60).stdout.split()
    except Exception:
        ok('러너 확인 건너뜀 (gh 없음)')
        return
    seen = 0
    for i in ids[:3]:
        try:
            log = subprocess.run(['gh', 'run', 'view', i, '--log'],
                                 capture_output=True, text=True, timeout=180).stdout
        except Exception:
            continue
        if ('발행 전 점검 끝' in log or '점검 통과' in log
                or '발행 전 점검에서 막혔다' in log or '사진 점검에서 막혔다' in log):
            seen += 1
    if seen:
        ok('사진 게이트가 최근 발행 %d/%d회에서 돌았다' % (seen, min(3, len(ids))))
    else:
        bad('최근 발행 어디에서도 사진 게이트가 돈 흔적이 없다')


def c8_today_posted():
    """오늘 올라갔어야 할 글이 올라갔는가."""
    kst = datetime.timezone(datetime.timedelta(hours=9))
    now = datetime.datetime.now(kst)
    day = now.strftime('%Y-%m-%d')
    due = [s for s, h in (('1', 8), ('4', 10), ('2', 12)) if now.hour > h]
    late = [s for s in due if not os.path.exists(f'queue/{day}/slot{s}/posted.json')]
    if late:
        bad('오늘 %s 슬롯이 시각을 지나도록 안 올라갔다' % ', '.join(late))
    else:
        ok('오늘 지난 슬롯은 모두 게시됨 (%d개)' % len(due))


def main():
    for fn in (c1_referenced_files_exist, c2_dead_code_below_main, c3_duplicate_env, c3b_workflows_parse,
               c4_conflict_markers, c5_broken_json, c6_ledger_current,
               c7_guards_ran_recently, c8_today_posted):
        try:
            fn()
        except Exception as e:
            bad('%s 가 터졌다: %s: %s' % (fn.__name__, type(e).__name__, e))
    for x in OK:
        print('  ok   ' + x)
    for x in BAD:
        print('::error::' + x)
    print('\n정상 %d · 이상 %d' % (len(OK), len(BAD)))
    return 1 if BAD else 0


if __name__ == '__main__':
    sys.exit(main())
