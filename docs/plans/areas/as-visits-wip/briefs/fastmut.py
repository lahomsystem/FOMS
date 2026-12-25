"""틀림 시험을 빠르게: fastmut.py <목록.json> <시험 파일,…> [일꾼 수=2] [이름 정규식]

앱을 한 번만 읽어 두고, 틀린 곳마다 갈래(fork)를 쳐서 그 갈래의 기억 안에서만 코드를 바꾼다.
파일은 건드리지 않는다. 시험이 그 모듈을 바로 부르는 것(순수 함수 시험)에만 믿을 수 있다.
"""
import io, json, os, re, sys, time, contextlib
from importlib.machinery import SourceFileLoader
from pathlib import Path
sys.path.insert(0, os.getcwd()); sys.dont_write_bytecode = True
import pytest
L = json.load(open(sys.argv[1])); T = sys.argv[2].split(','); J = int(sys.argv[3]) if len(sys.argv) > 3 else 2
if len(sys.argv) > 4: L = [m for m in L if re.search(sys.argv[4], m['name'])]
def run():
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return int(pytest.main(['-x', '-q', '-p', 'no:cacheprovider', *T]))
def child(m):
    sys.modules.pop('conftest', None)
    if m:
        p = os.path.abspath(m['file']); s = Path(p).read_text(encoding='utf-8'); a = s.split(m['old']); k = m['nth'] + 1
        s2 = m['old'].join(a[:k]) + m['new'] + m['old'].join(a[k:]); assert s2 != s
        old = SourceFileLoader.get_code
        SourceFileLoader.get_code = lambda self, name: compile(s2, p, 'exec') if os.path.abspath(self.path) == p else old(self, name)
    for n in [n for n in sys.modules if n.startswith(('foms.areas.', 'tests.areas'))]: del sys.modules[n]
    import signal; signal.alarm(40)
    return run()
def spawn(m):
    pid = os.fork()
    if pid: return pid
    try: rc = child(m)
    except BaseException as e: rc = 9; sys.stderr.write(repr(e)[:200] + '\n')
    os._exit(rc)
if run() != 0: sys.exit('바꾸지 않은 코드에서 시험이 실패합니다')
_, st0 = os.waitpid(spawn(None), 0)
if os.waitstatus_to_exitcode(st0) != 0: sys.exit('갈래 안에서는 바꾸지 않은 코드도 실패합니다. 이 시험에는 쓸 수 없으니 wrong_copies.py 를 쓰세요')
t = time.time(); todo = list(L); live = {}; miss = []; odd = []
while todo or live:
    while todo and len(live) < J: m = todo.pop(0); live[spawn(m)] = m
    pid, st = os.wait(); m = live.pop(pid)
    c = os.waitstatus_to_exitcode(st)
    if c == 0: miss.append(m)
    elif c not in (1, 2, 4, -14): odd.append((c, m['name']))
print(len(L), '놓침', len(miss), '이상', odd[:5], f'{time.time()-t:.0f}초')
for m in miss: print(m['name'].split('service/')[-1], m['old'].strip(), '=>', m['new'].strip(), sep=' | ')
