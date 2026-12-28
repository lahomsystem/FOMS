# 네이버 총괄이 쓰던 도우미

클라우드 컴퓨터가 바뀌면 `/tmp` 가 비므로 여기 남긴다. 쓸 때는 `/tmp/naver-briefs/` 나 임시 폴더에 꺼내 쓴다.

## mkdir.sh: 일꾼 폴더 만들기
```bash
#!/bin/bash
# 일꾼 폴더 만들기: mkdir.sh f2
set -e
git clone -q --shared /home/user/FOMS /tmp/naver-$1
echo .notes.md >> /tmp/naver-$1/.git/info/exclude
git -C /tmp/naver-$1 log --oneline -1
```

## seen_loop.sh: 발맞춤 장부 한꺼번에 적기
뒤편으로 `bash seen_loop.sh "foms/"` 를 돌린다. 두 번 함께 돌리지 않는다.
```bash
# 부르는 함수가 다시 짚히므로 짚히는 것이 없을 때까지(많아야 네 번) 되풀이한다. 받는 값: 새 파일 이름에 맞출 정규식
for r in 1 2 3 4; do
  python -X utf8 tools/qa/in_step.py 2>&1 | grep "in_step.py seen naver" | sed 's/.*seen naver "\(.*\)"$/\1/' | grep -E "$1" | sort -u > /tmp/seen_list.txt
  n=$(wc -l < /tmp/seen_list.txt); echo "바퀴 $r: $n"; [ "$n" = 0 ] && break
  while IFS= read -r l; do python -X utf8 tools/qa/in_step.py seen naver "$l" >/dev/null 2>&1; done < /tmp/seen_list.txt
done
python -X utf8 tools/qa/in_step.py 2>&1 | grep -E "맞습니다|어긋|^[0-9]+\." | cut -c1-250
```

## after.py: 표의 앞뒤(`after`) 다시 만들기
```python
import json,glob,ast,os
T={}
D='tools/qa/moves/naver/'
for p in sorted(glob.glob(D+'R18-*.json')):
    if 'by_hand' in p or 'whole' in p: continue
    T[os.path.basename(p)]=json.load(open(p))
own={}
for t,d in T.items():
    for f in d['moves']: own.setdefault(f,[]).append(t)
print({f:o for f,o in own.items() if len(o)>1})
def mods(f):
    if not f.endswith('.py') or not os.path.exists(f): return
    for n in ast.walk(ast.parse(open(f).read())):
        if isinstance(n,ast.ImportFrom) and (n.module or '').startswith('foms.areas.naver'):
            m=n.module.replace('.','/')
            yield m+'.py'
            for a in n.names: yield f'{m}/{a.name}.py'
E={t:set() for t in T}
for t,d in T.items():
    for f in d['moves']:
        for m in mods(f):
            for o in own.get(m,[]):
                if o!=t: E[t].add(o)
LOW=['c1','c2','f1','f2','c4','j2','f3','j3','j1','c3','j4','s1','k1','w1','d1','d2','d3','d6','d4','d5','a1','a2','a3','a4']
R={f'R18-{t}.json':i for i,t in enumerate(LOW)}
for t in T:
    up={o for o in E[t] if R[o]>R[t]}
    if up: print('위로 부름',t,up)
    E[t]-=up
# 고리를 끊는다: 깊이 우선으로 돌아오는 줄을 뺀다
state={}; dropped=[]
def go(t):
    state[t]=1
    for o in sorted(E[t]):
        if state.get(o)==1: dropped.append((t,o)); E[t].discard(o)
        elif o not in state: go(o)
    state[t]=2
for t in sorted(T): 
    if t not in state: go(t)
print('뺀 줄',dropped)
for t,d in T.items():
    d['keep_calling']['foms.web.auth:role_required']='foms.core.auth:role_required'
    d['after']=sorted(E[t]); 
    if not d['after']: d.pop('after')
    open(D+t,'w').write(json.dumps(d,ensure_ascii=False,indent=1)+"\n")
    print(t,sorted(E[t]))
```

## try_one.py (누르는 장면 하나만 돌려 보기)

```python
"""서버 하나로 묶음을 한 번 돌려 짧게 보여 준다: try_one.py <behave> <only> [--full]"""
import importlib, os, sys
sys.path.insert(0, "/tmp/naver-behave")
from tools.qa.fixtures import FixtureServer
from tools.qa.same_actions import play, scenes_of
from tools.qa import compare_server
name, only = sys.argv[1], sys.argv[2].split(",")
clock = "2026-12-16T14:00:00+09:00"
m = importlib.import_module(f"tools.qa.behave.{name}")
runs = [r for r in m.RUNS if r.chosen(only)]
out = os.path.join(os.path.dirname(__file__), "dump"); os.makedirs(out, exist_ok=True)
with FixtureServer("naver_ingest", tree="/tmp/naver-behave", env={compare_server.CLOCK_ENV: clock}) as s:
    for r, rec in zip(runs, play(s, clock, m.LOOK, runs)):
        open(f"{out}/{r.name.replace(' ', '_')}.txt", "w").write("\n".join(rec.lines))
        print("=====", r.name, "장면", rec.count("### "), "못 누름", len(rec.misses), "뿌리", rec.saw_area, "줄", len(rec.lines))
        prev = None
        for n, lines in scenes_of(rec.lines):
            body = [x for x in lines if not x.startswith(("보냄 ", "그림 ", "기록 ", "떠 있는", "!! ", "초점", "주소", "담아"))]
            print("#", n, "" if body != prev else "(화면 그대로)")
            prev = body
            for x in lines:
                if x.startswith(("보냄 ", "기록 실", "기록 오", "기록 콘", "떠 있는", "!! ", "물음")): print("    ", x[:230])
    print("밖으로", s.egress_requests()[:5])

```

## run_cmp.sh (견주기를 차례로)

```bash
. /tmp/foms-env.sh; cd /tmp/naver-behave
for one in naver_desk:behave naver_act:behave naver_act:screens naver_dock:behave naver_dock:screens naver:behave naver:screens; do
 a=${one%%:*}; k=${one##*:}
 echo "##### $one $(date +%T)"
 python -X utf8 -W ignore tools/qa/compare_area.py $a . $k --here 1 --out <스크래치패드>/behave/out/$a-$k 2>&1 | tail -40
done
echo ALLDONE $(date +%T)

```
