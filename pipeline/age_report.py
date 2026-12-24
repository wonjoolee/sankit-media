"""같은 나이끼리 비교하는 반응표. 오늘 올린 글과 일주일 된 글을 나란히 놓지 않는다.

  python3 pipeline/age_report.py [며칠 뒤, 기본 2]

2026-12-24: 올린 지 몇 시간 된 한라산 글을 '좋아요 1, 실패'로 보고했는데 사흘 뒤 19로 그 주 1등이었다.
stats.csv 의 git 기록에서 게시 N일 뒤의 값을 꺼낸다.
"""
import collections, csv, datetime as D, io, os, statistics as st, subprocess, sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AGE = int(sys.argv[1]) if len(sys.argv) > 1 else 2
git = lambda *a: subprocess.run(['git', *a], capture_output=True, text=True).stdout
snap = {}
for l in git('log', '--reverse', '--format=%H %ct', '--', 'pipeline/stats.csv').splitlines():
    h, t = l.split()
    snap[(D.datetime.fromtimestamp(int(t), D.timezone(D.timedelta(hours=9)))).date()] = h
tr, title = collections.defaultdict(dict), {}
for d, h in snap.items():
    for r in csv.DictReader(io.StringIO(git('show', h + ':pipeline/stats.csv'))):
        if (r.get('likes') or '').strip():
            k = (r['date'], r['slot'], r['kind']); tr[k][d] = int(r['likes']); title[k] = r['title']
for kind in ('carousel', 'reel'):
    w = collections.defaultdict(list)
    for k, v in tr.items():
        d = D.date.fromisoformat(k[0]); x = v.get(d + D.timedelta(days=AGE))
        if k[2] == kind and x is not None:
            w[d - D.timedelta(days=d.weekday())].append((x, title[k]))
    print(f'[{kind}] 게시 {AGE}일 뒤 좋아요, 주별')
    for a in sorted(w):
        n = [x for x, _ in w[a]]; b = max(w[a])
        print(f'  {a}  {len(n):2d}건  평균 {st.mean(n):4.1f}  중앙 {st.median(n):4.1f}  최고 {b[0]} {b[1]}')
