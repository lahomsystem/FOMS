"""틀린 사본을 빨리 돌린다: 무거운 모듈은 한 번만 불러오고 fork 한 뒤, 고친 함수를 지나가는 시험만 돌린다.
쓰기: python -X utf8 fast_wrong.py <사본 폴더> <목록.json> <스위치> <출력.jsonl> <jobs> <시험...>
함수 몸통 밖(꾸밈 · 기본값 · 모듈 줄 · 클래스)을 고친 것은 시험을 모두 돌린다. 놓친 것은 나중에 모두로 다시 돌린다."""
import ast, importlib, importlib.abc, importlib.machinery, json, os, pickle, subprocess, sys, time, traceback
from pathlib import Path
root, listing, area, out, jobs, *tests = sys.argv[1:]
root = Path(root).resolve(); listing = Path(listing).resolve(); out = Path(out).resolve(); jobs = int(jobs)
os.chdir(root); sys.path.insert(0, str(root))
os.environ.update(FOMS_NEW_AREAS=os.environ.get("AREAS", area), FOMS_NEW_AREAS_PARTIAL="1", PYTHONDONTWRITEBYTECODE="1",
                  SECRET_KEY="test-secret-key", FOMS_BASE_URL="https://foms.test", DATABASE_URL="sqlite:///:memory:")
sys.dont_write_bytecode = True
os.environ.setdefault("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "")
from tools.qa.wrong_list import Wrong
MOD = out.with_suffix(".mods"); COV = out.with_suffix(".cov")

def warm():
    if not MOD.exists():
        code = ("import sys\nbefore=set(sys.modules)\nimport app, pytest\n"
                "open(%r,'w').write('\\n'.join(m for m in sys.modules if m not in before and m!='app' and not m.startswith('foms.areas')))" % str(MOD))
        subprocess.run([sys.executable, "-X", "utf8", "-c", code], check=True, capture_output=True)
    hit = []
    class Block(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name == "app" or name.startswith("foms.areas"):
                hit.append(name); raise ImportError("blocked " + name)
    block = Block(); sys.meta_path.insert(0, block); dropped = 0
    import pytest  # noqa
    names = MOD.read_text().split()
    # 남의 라이브러리만 미리 싣는다: 우리 모듈은 fork 뒤에 새로 불러야 고친 것이 확실히 먹는다
    for name in names:
        top = name.split(".")[0]
        if top in OURS: continue
        try: importlib.import_module(name)
        except Exception: dropped += 1
    sys.meta_path.remove(block)
    return dropped, hit
OURS = {p.stem if p.suffix == ".py" else p.name for p in root.iterdir() if p.suffix == ".py" or p.is_dir()}

def child(wrong, chosen, trace, result):
    """fork 된 쪽. 고친 글을 불러오기 단계에서 바꿔 넣고 시험을 돌린다."""
    if wrong:
        target = str(root / wrong["file"])
        text = Path(target).read_text(encoding="utf-8").replace("\r\n", "\n")
        try: code = compile(Wrong(**wrong).applied(text), target, "exec", dont_inherit=True)
        except LookupError as e: result.write_text(json.dumps(["못 찾음", str(e)])); os._exit(0)
        except SyntaxError as e: result.write_text(json.dumps(["안 열림", str(e)])); os._exit(0)
        used = []; real = importlib.machinery.SourceFileLoader.get_code
        def get_code(self, name):
            if self.path == target: used.append(1); return code
            return real(self, name)
        importlib.machinery.SourceFileLoader.get_code = get_code
    import pytest
    seen, bad, count = {}, [], [0]
    class P:
        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_protocol(self, item):
            now = seen.setdefault(item.nodeid, set())
            if trace:
                import threading
                pre = str(root / "foms/areas")
                def t(frame, event, arg):
                    c = frame.f_code
                    if c.co_filename.startswith(pre): now.add((os.path.relpath(c.co_filename, root), c.co_firstlineno))
                threading.settrace(t); sys.settrace(t)
            yield
            sys.settrace(None)
        def pytest_runtest_logreport(self, report):
            if report.when == "call": count[0] += 1
            if report.failed: bad.append(report.nodeid.split("::")[-1])
        def pytest_collectreport(self, report):
            if report.failed: bad.append("수집 실패 " + report.nodeid)
    log = open(str(result) + ".log", "w"); os.dup2(log.fileno(), 1); os.dup2(log.fileno(), 2)
    rc = pytest.main(["-q", "-x", "-p", "no:cacheprovider", *chosen], plugins=[P()])
    if trace: COV.write_bytes(pickle.dumps(seen))
    if wrong and not used: said = ["안 먹힘", ""]
    elif any(b.startswith("수집 실패") for b in bad) or rc not in (0, 1): said = ["안 열림", f"rc={rc} " + " ".join(bad)[:150]]
    elif bad: said = ["잡음", " / ".join(bad)[:150]]
    else: said = ["놓침", f"{count[0]}개 초록"]
    result.write_text(json.dumps([*said, count[0]], ensure_ascii=False)); log.flush(); os._exit(0)

def spawn(n, wrong, chosen, trace=False):
    result = out.parent / f"{out.stem}.r{n}"; result.unlink(missing_ok=True)
    pid = os.fork()
    if not pid:
        try: child(wrong, chosen, trace, result)
        except BaseException: traceback.print_exc(); os._exit(3)
    return pid, result

def body_of(wrong):
    """고친 줄이 든 함수의 (첫 줄, 끝 줄). 몸통이 아니면 None."""
    text = (root / wrong["file"]).read_text(encoding="utf-8").replace("\r\n", "\n")
    at = -1
    for _ in range(wrong.get("nth", 0) + 1): at = text.find(wrong["old"], at + 1)
    if at < 0: return None
    # 이름에 적힌 줄이 있으면 그것을 쓴다
    line = int(wrong["name"].split(":")[1].split()[0])
    for node in ast.parse(text).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.body[0].lineno <= line <= node.end_lineno:
            return min([node.lineno, *(d.lineno for d in node.decorator_list)]), node.end_lineno
    return None

began = time.time(); print("미리 싣기", warm(), round(time.time() - began, 1), flush=True)
import threading; print("줄기", threading.active_count(), flush=True)
if not COV.exists():
    began = time.time(); pid, result = spawn("base", None, tests, True); os.waitpid(pid, 0)
    said = json.loads(result.read_text()) if result.exists() else ["시작 못 함"]
    print("고치지 않은 것", said, round(time.time() - began, 1), flush=True)
    if said[0] != "놓침": raise SystemExit(2)
cov = pickle.loads(COV.read_bytes())
done = {json.loads(l)["n"] for l in out.read_text().splitlines()} if out.exists() else set()
wrongs = json.loads(listing.read_text(encoding="utf-8")); running = {}; began = time.time()
def reap():
    pid, _ = os.wait(); n, result, start, k = running.pop(pid)
    said = json.loads(result.read_text()) if result.exists() else ["시작 못 함", ""]
    with out.open("a") as f: f.write(json.dumps({"n": n, "name": wrongs[n]["name"], "said": said[0], "more": said[1], "tests": k, "sec": round(time.time() - start, 1)}, ensure_ascii=False) + "\n")
only = os.environ.get("ONLY"); picks = [int(x) for x in only.split(",")] if only else range(len(wrongs))
full = bool(os.environ.get("FULL"))
for n in picks:
    if n in done: continue
    span = None if full else body_of(wrongs[n])
    if span:
        chosen = [t for t, seen in cov.items() if any(f == wrongs[n]["file"] and span[0] <= l <= span[1] for f, l in seen)]
        if not chosen:
            with out.open("a") as f: f.write(json.dumps({"n": n, "name": wrongs[n]["name"], "said": "지나는 시험 없음", "more": "", "tests": 0}, ensure_ascii=False) + "\n")
            continue
    else: chosen = tests
    while len(running) >= jobs: reap()
    pid, result = spawn(n, wrongs[n], chosen); running[pid] = (n, result, time.time(), len(chosen))
while running: reap()
from collections import Counter
print(Counter(json.loads(l)["said"] for l in out.read_text().splitlines()), round(time.time() - began), "초")
