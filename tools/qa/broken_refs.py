"""끊어진 이름 찾기 — 없는 이름을 부르거나 문법이 틀린 곳을, 그 줄을 돌려 보지 않고 찾는다.

``import app`` 은 함수 안 import · 템플릿 · 화면 JS 가 깨진 것을 모른다. 이런 결함은 그 단추를 누를 때나 밤 작업이
돌 때 처음 드러난다. WORKER · SIDEFX · 밤 작업은 상태 확인이 없어 켜지지 않는 코드도 그대로 운영에 들어간다.
그래서 여섯 가지를 한 번에 본다.

1. 진입점: web · WORKER 와 그 작업 · SIDEFX · 밤 작업 · 배포 전 단계를 각각 새 프로세스에서 import 해 본다.
   (import 순서가 바뀌면 순환 import 로 한쪽만 깨진다 — 2026-12-14 밤 작업이 이렇게 멈췄다.)
2. 파이썬 import: 함수 안에 있는 것까지 모두.
3. 글자로 적은 이름: 모듈 경로 · ``모듈:함수`` · 글자로 불러온 모듈에서 꺼내는 함수 · 주소 이름 · 템플릿 이름.
4. 템플릿: 전부 컴파일되는지, include · extends · 매크로 · 주소 이름 · js · css · 그림 파일이 실제로 있는지.
5. css 의 ``@import`` · ``url()`` 과 화면 JS 가 부르는 ``/static/…`` 파일이 실제로 있는지.
6. 화면 JS: 문법이 맞는지.

    python -X utf8 tools/qa/broken_refs.py                    # 저장소 맨 위에서. 1분쯤 걸린다
    python -X utf8 tools/qa/broken_refs.py --root <코드 폴더> # 다른 코드 폴더를 볼 때

종료 코드: 0 이상 없음 · 1 끊어진 곳 있음(본 것이 하나도 없는 항목이 있어도 1).
못 보는 것: 템플릿에 넘기지 않은 값(빈칸으로 나온다), 템플릿 안에 바로 쓴 JS, 실행 중에 조립하는 이름.
"""
from __future__ import annotations

import argparse
import ast
import concurrent.futures
import importlib
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

PRODUCT = ("foms", "tools/ops", "tools/cron", "scripts/maintenance")
ROOT_FILES = ("app.py", "db.py", "models.py", "run.py", "wdcalculator_db.py", "wdcalculator_models.py")
OURS = {"foms", "tools", "scripts", "app", "db", "models", "wdcalculator_db", "wdcalculator_models"}
DOTTED = re.compile(r"foms\.(\w+)((?:\.[A-Za-z_]\w*)+)(?::([A-Za-z_]\w*))?")
ENDPOINT = re.compile(r"[A-Za-z_]\w*\.[A-Za-z_]\w*")
# 이름을 글자로 받아 다른 프로세스가 부르는 모듈. 새 프로세스에서 맨 먼저 불려도 깨지지 않아야 한다.
CALLED_BY_TEXT = ("foms.services.jobs.tasks", "foms.services.notifications.push_sender", "foms.services.ai_staff.evals_run")
Found = tuple[int, list[str]]  # (본 것의 수, 끊어진 곳)

# 새 프로세스에서 도는 토막: 파일을 읽어 들이고(main 은 돌리지 않는다), 함수 안 import 를 적힌 차례대로 해 본다.
ENTRY = """
import ast, importlib, importlib.util, os, sys
root, target = sys.argv[1:3]
os.chdir(root); sys.path.insert(0, root)
if target.endswith('.py'):
    sys.path.insert(1, os.path.dirname(os.path.join(root, target)))
    spec = importlib.util.spec_from_file_location('entry_under_check', target)
    module = importlib.util.module_from_spec(spec); sys.modules['entry_under_check'] = module
    spec.loader.exec_module(module); path = target
else:
    module = importlib.import_module(target); path = module.__file__
tree = ast.parse(open(path, encoding='utf-8').read())
nodes = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) and n.col_offset]
for node in sorted(nodes, key=lambda n: n.lineno):
    names = {'__package__': getattr(module, '__package__', None) or '', '__name__': module.__name__}
    exec(compile(ast.Module([node], []), f'{path}:{node.lineno}', 'exec'), names)
os._exit(0)  # 다 읽었으면 여기서 끝낸다. 윈도우에서는 바깥 라이브러리가 정리하다 죽는 일이 가끔 있다.
"""

# node 한 번으로 화면 JS 를 모두 읽는 토막. 이름에 .esm. 이 든 바깥 라이브러리만 모듈 문법으로 읽는다.
READ_JS = """
const fs = require('fs'), vm = require('vm');
for (const f of JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))) {
  const text = fs.readFileSync(f, 'utf8');
  const asScript = () => new vm.Script(text, {filename: f}), asModule = () => new vm.SourceTextModule(text, {identifier: f});
  try {
    if (!f.replaceAll('\\\\', '/').includes('static/vendor/')) asScript();
    else { try { asModule(); } catch { asScript(); } }  // 바깥에서 받은 파일은 모듈일 수도 있다
  } catch (e) { console.log((e.stack || '').split('\\n')[0] + ' ' + e.message); }
}
"""


def product_files(root: Path) -> list[Path]:
    """서버와 밤 작업이 쓰는 파이썬 파일."""
    files = [root / name for name in ROOT_FILES if (root / name).is_file()]
    for folder in PRODUCT:
        files += sorted((root / folder).rglob("*.py"))
    return files


def entry_points(root: Path) -> list[str]:
    """서비스가 켜질 때 부르는 파일과, 글자로 불리는 모듈."""
    listed = ["app.py", "tools/ops/worker_supervisor.py", "tools/ops/run_domain_side_effect_outbox.py", "tools/cron/nightly.py"]
    for text_file in ("tools/ops/worker_supervisor.py", "tools/cron/nightly.py", "start.sh", "predeploy.sh"):
        code = "\n".join(line.split("#")[0] for line in (root / text_file).read_text(encoding="utf-8").splitlines())
        listed += re.findall(r"(?:tools|scripts)/[\w/]+\.py", code)
    return [*dict.fromkeys(listed), *CALLED_BY_TEXT]


def start_one(root: Path, target: str) -> str | None:
    """진입점 하나를 새 프로세스에서 읽어 들인다. 깨지면 까닭을 돌려준다."""
    for _ in range(3):  # 윈도우에서 가끔 아무 말 없이 죽는다. 그때만 다시 켠다(진짜 고장은 늘 말을 남긴다)
        done = subprocess.run([sys.executable, "-X", "utf8", "-c", ENTRY, str(root), target], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=180, cwd=root)
        if done.returncode == 0 or done.stderr.strip():
            break
    if done.returncode == 0:
        return None
    said = done.stderr.strip().splitlines() or [f"아무 말 없이 멈췄습니다(종료 코드 {done.returncode})"]
    where = [line.strip() for line in said if line.strip().startswith('File "')]
    return f"{target}: {said[-1]}  ← {where[-1] if where else ''}"


def resolves(dotted: str) -> bool:
    """점으로 이은 경로가 모듈이거나, 모듈 안에 있는 이름인지."""
    parts = dotted.split(".")
    for cut in range(len(parts), 0, -1):
        try:
            found = importlib.import_module(".".join(parts[:cut]))
        except ModuleNotFoundError as error:
            if error.name and not dotted.startswith(error.name):
                raise
            continue
        for name in parts[cut:]:
            if not hasattr(found, name):
                return False
            found = getattr(found, name)
        return True
    return False


def imported(path: Path, root: Path, tree: ast.AST) -> Iterator[tuple[int, str]]:
    """이 파일의 모든 import 가 가리키는 우리 코드의 이름. ``except ImportError`` 로 감싼 것은 일부러 쓴 것이라 뺀다."""
    package = list(path.relative_to(root).with_suffix("").parts)[:-1]
    optional = {id(n) for t in ast.walk(tree) if isinstance(t, ast.Try) and any("ImportError" in ast.dump(h.type) or
                "ModuleNotFound" in ast.dump(h.type) for h in t.handlers if h.type) for part in t.body for n in ast.walk(part)}
    for node in ast.walk(tree):
        if id(node) in optional:
            continue
        if isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else []
            module = ".".join([*base, *([node.module] if node.module else [])])
            if module.split(".")[0] in OURS:
                yield from ((node.lineno, module if a.name == "*" else f"{module}.{a.name}") for a in node.names)
        elif isinstance(node, ast.Import):
            yield from ((node.lineno, a.name) for a in node.names if a.name.split(".")[0] in OURS)


def written_as_text(root: Path, tree: ast.Module) -> Iterator[tuple[int, str]]:
    """글자로 적은 모듈 경로: ``"foms.a.b"`` · ``"foms.a:함수"`` · ``f"{앞부분}.이름"`` · 글자로 불러온 모듈에서 꺼내는 함수."""
    def dotted(value: object) -> str | None:
        found = DOTTED.fullmatch(value) if isinstance(value, str) else None
        return value.replace(":", ".") if found and (root / "foms" / found.group(1)).is_dir() else None

    def loaded(node: ast.AST) -> str | None:
        named = isinstance(node, ast.Call) and ast.unparse(node.func).endswith("import_module") and node.args
        return prefixes.get(getattr(node.args[0], "id", "")) if named else None

    loggers = {id(arg) for n in ast.walk(tree) if isinstance(n, ast.Call) and "getLogger" in ast.dump(n.func) for arg in n.args}
    prefixes = {t.id: path for n in tree.body if isinstance(n, ast.Assign) and (path := dotted(getattr(n.value, "value", None)))
                for t in n.targets if isinstance(t, ast.Name)}
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr) and len(node.values) == 2 and isinstance(node.values[0], ast.FormattedValue):
            head = prefixes.get(getattr(node.values[0].value, "id", ""))
            if head and isinstance(node.values[1], ast.Constant):
                yield node.lineno, head + str(node.values[1].value)
        elif isinstance(node, ast.Constant) and id(node) not in loggers and (path := dotted(node.value)):
            yield node.lineno, path
        elif isinstance(node, ast.FunctionDef):
            holds = {t.id: path for n in ast.walk(node) if isinstance(n, ast.Assign) and (path := loaded(n.value))
                     for t in n.targets if isinstance(t, ast.Name)}
            for inner in ast.walk(node):
                if isinstance(inner, ast.Attribute) and (path := loaded(inner.value) or holds.get(getattr(inner.value, "id", ""))):
                    yield inner.lineno, f"{path}.{inner.attr}"
                elif isinstance(inner, ast.Call) and getattr(inner.func, "id", "") == "getattr" and getattr(inner.args[0], "id", "") in holds:
                    yield from called_with(tree, node, inner, holds[inner.args[0].id])


def called_with(tree: ast.Module, function: ast.FunctionDef, getattr_call: ast.Call, module: str) -> Iterator[tuple[int, str]]:
    """``getattr(모듈, 인자)`` 를 쓰는 함수를 부르는 곳마다, 넘기는 글자가 그 모듈에 있는 이름인지 보게 한다."""
    arguments = [a.arg for a in function.args.args]
    wanted = getattr(getattr_call.args[1], "id", "")
    if wanted in arguments:
        for call in ast.walk(tree):
            if isinstance(call, ast.Call) and getattr(call.func, "id", "") == function.name and len(call.args) > arguments.index(wanted):
                name = getattr(call.args[arguments.index(wanted)], "value", None)
                if isinstance(name, str):
                    yield call.lineno, f"{module}.{name}"


def endpoints_and_templates(root: Path, tree: ast.Module, known: set[str]) -> Iterator[tuple[int, str, bool]]:
    """파이썬에 글자로 적은 주소 이름과 템플릿 이름 — (줄, 무엇, 있는지)."""
    listed: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "url_for" and node.args:
            name = getattr(node.args[0], "value", None)
            if isinstance(name, str) and not name.startswith("."):
                yield node.lineno, f"url_for('{name}')", name in known
        elif isinstance(node, (ast.Set, ast.List, ast.Tuple, ast.Dict)):
            members = node.keys if isinstance(node, ast.Dict) else node.elts
            listed += [(m.lineno, m.value) for m in members if isinstance(m, ast.Constant) and isinstance(m.value, str) and ENDPOINT.fullmatch(m.value)]
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and re.fullmatch(r"[\w./-]+\.html", node.value):
            yield node.lineno, f"템플릿 '{node.value}'", (root / "templates" / node.value).is_file()
    # 주소 이름을 모아 둔 표(권한 표 · 메뉴 표)만 본다: 절반 넘게 진짜 주소 이름이면 그런 표로 친다.
    if listed and sum(name in known for _, name in listed) * 2 > len(listed):
        yield from ((line, f"주소 이름 '{name}'", name in known) for line, name in listed)


def check_python(root: Path, app) -> tuple[Found, Found]:
    """import 와, 글자로 적은 이름."""
    seen: dict[str, str] = {}
    known, counts, bad = set(app.view_functions), [0, 0], ([], [])

    def judge(kind: int, rel: str, line: int, dotted: str) -> None:
        if dotted not in seen:
            try:
                seen[dotted] = "" if resolves(dotted) else "그런 이름이 없습니다"
            except Exception as error:  # noqa: BLE001 - import 하다 나는 모든 오류가 찾는 대상이다
                seen[dotted] = f"{type(error).__name__}: {error}"
        counts[kind] += 1
        if seen[dotted]:
            bad[kind].append(f"{rel}:{line} {dotted} — {seen[dotted]}")

    for path in product_files(root):
        rel, tree = path.relative_to(root).as_posix(), ast.parse(path.read_text(encoding="utf-8"))
        for line, dotted in imported(path, root, tree):
            judge(0, rel, line, dotted)
        for line, dotted in written_as_text(root, tree):
            judge(1, rel, line, dotted)
        for line, what, there in endpoints_and_templates(root, tree, known):
            counts[1] += 1
            if not there:
                bad[1].append(f"{rel}:{line} {what} — 없습니다")
    return (counts[0], bad[0]), (counts[1], bad[1])


def exported(tree) -> set[str]:
    """템플릿 하나가 다른 템플릿에 내놓는 이름(매크로 · 맨 바깥에서 정한 값)."""
    from jinja2 import nodes

    names = {macro.name for macro in tree.find_all(nodes.Macro)}
    for assign in tree.find_all((nodes.Assign, nodes.AssignBlock)):
        names |= {target.name for target in assign.find_all(nodes.Name) if target.ctx == "store"}
    for other in tree.find_all((nodes.FromImport, nodes.Import)):
        targets = other.names if isinstance(other, nodes.FromImport) else [other.target]
        names |= {n[1] if isinstance(n, tuple) else n for n in targets}
    return names


def check_templates(root: Path, app) -> Found:
    """컴파일 · include 대상 · 매크로 이름 · 주소 이름 · static 파일."""
    from jinja2 import TemplateSyntaxError, nodes

    env, trees, bad = app.jinja_env, {}, []
    for path in sorted((root / "templates").rglob("*.html")):
        name, source = path.relative_to(root / "templates").as_posix(), path.read_text(encoding="utf-8")
        try:
            env.compile(source, name, str(path))
            trees[name] = env.parse(source, name)
        except TemplateSyntaxError as error:
            bad.append(f"templates/{name}:{error.lineno} 컴파일 실패 — {error.message}")
    for name, tree in trees.items():
        for node in tree.find_all((nodes.Include, nodes.Extends, nodes.Import, nodes.FromImport)):
            target = getattr(node.template, "value", None)
            targets = [target] if isinstance(target, str) else list(target or [])
            missing = [t for t in targets if not (root / "templates" / t).is_file()]
            if missing and len(missing) == len(targets) and not getattr(node, "ignore_missing", False):
                bad.append(f"templates/{name}:{node.lineno} '{missing[0]}' — 그런 템플릿이 없습니다")
            elif isinstance(node, nodes.FromImport) and targets and targets[0] in trees:
                asked = {n[0] if isinstance(n, tuple) else n for n in node.names}
                bad += [f"templates/{name}:{node.lineno} '{targets[0]}' 에 매크로 {lost} 가 없습니다"
                        for lost in sorted(asked - exported(trees[targets[0]]))]
        for call in tree.find_all(nodes.Call):
            called = getattr(call.node, "name", "")
            first = call.args[0].value if call.args and isinstance(call.args[0], nodes.Const) else None
            files = [first] if called == "asset_url" and isinstance(first, str) else []
            if called == "url_for" and isinstance(first, str):
                files = [k.value.value for k in call.kwargs if k.key == "filename" and isinstance(k.value, nodes.Const)]
                if first not in app.view_functions:
                    bad.append(f"templates/{name}:{call.lineno} url_for('{first}') — 그런 주소 이름이 없습니다")
            bad += [f"templates/{name}:{call.lineno} static/{f} — 그런 파일이 없습니다" for f in files
                    if not (root / "static" / f.split("?")[0]).is_file()]
    return len(trees), bad


def check_static(root: Path) -> Found:
    """css 의 @import · url() 과, 화면 JS · 템플릿에 글자로 적은 ``/static/…`` 파일."""
    seen, bad = 0, []
    for path in sorted((root / "static").rglob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for quoted, bare in re.findall(r"url\(\s*['\"]?([^'\")]+?)['\"]?\s*\)|@import\s+['\"]([^'\"]+)['\"]", text):
            target = re.split(r"[?#]", quoted or bare)[0]
            if target and not re.match(r"data:|https?:|//", target):
                seen += 1
                if not (root / target.lstrip("/") if target.startswith("/") else path.parent / target).is_file():
                    bad.append(f"{path.relative_to(root).as_posix()} '{target}' — 그런 파일이 없습니다")
    for path in [*sorted((root / "static").rglob("*.js")), *sorted((root / "templates").rglob("*.html"))]:
        for target in re.findall(r"['\"`](/static/[\w./@-]+\.\w+)", path.read_text(encoding="utf-8")):
            seen += 1
            if not (root / target.lstrip("/")).is_file():
                bad.append(f"{path.relative_to(root).as_posix()} '{target}' — 그런 파일이 없습니다")
    return seen, bad


def check_js(root: Path) -> Found:
    """화면 JS 문법."""
    files = [p.relative_to(root).as_posix() for p in sorted((root / "static").rglob("*.js"))]
    with tempfile.TemporaryDirectory() as folder:
        listing, script = Path(folder) / "files.json", Path(folder) / "read.js"
        listing.write_text(json.dumps(files), encoding="utf-8")
        script.write_text(READ_JS, encoding="utf-8")
        done = subprocess.run(["node", "--experimental-vm-modules", "--no-warnings", str(script), str(listing)],
                              capture_output=True, text=True, encoding="utf-8", cwd=root)
    if done.returncode:
        return len(files), [f"node 를 돌리지 못했습니다: {done.stderr.strip()[-300:]}"]
    return len(files), done.stdout.splitlines()


def main() -> int:
    """여섯 가지를 보고 끊어진 곳을 적는다."""
    parser = argparse.ArgumentParser(description="끊어진 이름 찾기")
    parser.add_argument("--root", type=Path, default=Path("."), help="볼 코드 폴더(기본: 지금 폴더)")
    root = parser.parse_args().root.resolve()
    entries, results = entry_points(root), {}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        waiting = [pool.submit(start_one, root, target) for target in entries]
        os.chdir(root)
        sys.path.insert(0, str(root))
        try:
            app = importlib.import_module("app").app
            results["파이썬 import"], results["글자로 적은 이름"] = check_python(root, app)
            results["템플릿"] = check_templates(root, app)
        except Exception as error:  # noqa: BLE001 - 앱이 안 켜지는 것도 찾는 대상이다
            results["앱 켜기"] = (1, [f"앱이 켜지지 않습니다 — {type(error).__name__}: {error}"])
        results["css · JS 가 부르는 파일"] = check_static(root)
        results["화면 JS 문법"] = check_js(root)
        results["새 프로세스에서 켜 본 진입점"] = (len(entries), [found for w in waiting if (found := w.result())])
    for title, (seen, bad) in results.items():
        state = f"끊어진 곳 {len(bad)}개" if bad else "이상 없음" if seen else "본 것이 없음"
        print(f"{state}  {title} ({seen:,}개)")
        for line in bad:
            print(f"    {line}")
    return 1 if any(bad or not seen for seen, bad in results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
