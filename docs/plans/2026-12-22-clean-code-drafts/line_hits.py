"""시험이 어느 줄을 지나가는지 재어, 쪼개도 되는 함수인지 본다.

    python -X utf8 line_hits.py [-n 6] <파일::함수 ...>        # 저장소 맨 위에서

함수 이름 · 모듈 경로 · 그 함수가 맡은 주소를 글자로 짚는 시험만 골라 돌리고, 함수마다 "지나간 줄의 몫"과
안 지나간 큰 토막 셋을 보여 준다. 종료 코드는 pytest 것을 그대로 돌려준다.
"""
from __future__ import annotations

import argparse
import ast
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SKIP_TESTS = {"visual", "harness", "postgres"}


def _start_recording() -> None:
    """pytest 안에서 불렸을 때: 고른 파일의 줄이 처음 실행될 때 적는다."""
    files = {os.path.normcase(os.path.abspath(p)): p for p in json.loads(os.environ["LINE_HITS_FILES"])}
    hits: dict[str, set[int]] = {}
    known: dict[str, str | None] = {}
    mon = sys.monitoring

    def on_line(code, line):
        name = code.co_filename
        if name not in known:
            known[name] = files.get(os.path.normcase(os.path.abspath(name)))
        if known[name]:
            hits.setdefault(known[name], set()).add(line)
        return mon.DISABLE

    mon.use_tool_id(mon.COVERAGE_ID, "line_hits")
    mon.register_callback(mon.COVERAGE_ID, mon.events.LINE, on_line)
    mon.set_events(mon.COVERAGE_ID, mon.events.LINE)

    def pytest_sessionfinish(session, exitstatus):
        mon.set_events(mon.COVERAGE_ID, 0)
        out = Path(os.environ["LINE_HITS_OUT"]) / f"{os.getpid()}.json"
        out.write_text(json.dumps({k: sorted(v) for k, v in hits.items()}), encoding="utf-8")

    globals()["pytest_sessionfinish"] = pytest_sessionfinish


if os.environ.get("LINE_HITS_FILES") and __name__ != "__main__":
    _start_recording()


def find_function(path: str, name: str) -> ast.FunctionDef:
    """이름이 같은 함수 가운데 가장 긴 것."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    found = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name]
    return max(found, key=lambda n: n.end_lineno - n.lineno)


def blueprint_prefixes() -> dict[str, str]:
    """블루프린트 변수 이름 → 주소 앞머리."""
    prefixes = {}
    for path in Path("foms").rglob("*.py"):
        for m in re.finditer(r"(\w+)\s*=\s*Blueprint\((.{0,400}?)\)\n", path.read_text(encoding="utf-8"), re.S):
            url = re.search(r"url_prefix\s*=\s*['\"]([^'\"]*)", m.group(2))
            prefixes[m.group(1)] = url.group(1) if url else ""
    return prefixes


def patterns_for(path: str, node: ast.FunctionDef, prefixes: dict[str, str]) -> list[re.Pattern]:
    """시험 글에서 찾을 꼴: 함수 이름, 모듈 점 경로, 화면 주소."""
    keys = [re.escape(node.name), re.escape(path[:-3].replace("/", ".").removesuffix(".__init__"))]
    for deco in node.decorator_list:
        func = getattr(deco, "func", None)
        if isinstance(func, ast.Attribute) and func.attr in ("route", "get", "post", "put") and deco.args:
            url = prefixes.get(getattr(func.value, "id", ""), "") + getattr(deco.args[0], "value", "")
            keys.append(r"[^'\"/ ]+".join(re.escape(part) for part in re.split(r"<[^>]+>", url)))
    return [re.compile(key + r"(?![\w/-])") for key in keys if len(key) > 5]


def executable_lines(code) -> set[int]:
    """실행될 수 있는 줄 번호."""
    lines = {line for _, _, line in code.co_lines() if line}
    for const in code.co_consts:
        if hasattr(const, "co_lines"):
            lines |= executable_lines(const)
    return lines


def report(path: str, node: ast.FunctionDef, hit: set[int]) -> str:
    """함수 하나의 결과 한 줄."""
    first = node.body[1] if ast.get_docstring(node) and len(node.body) > 1 else node.body[0]
    everything = executable_lines(compile(Path(path).read_text(encoding="utf-8"), path, "exec"))
    span = sorted(line for line in everything if first.lineno <= line <= node.end_lineno)
    gaps, current = [], []
    for line in span + [None]:
        if line is not None and line not in hit:
            current.append(line)
        elif current:
            gaps.append((len(current), f"{current[0]}-{current[-1]}"))
            current = []
    missed = sum(size for size, _ in gaps)
    worst = " · ".join(f"{where}({size}줄)" for size, where in sorted(gaps, reverse=True)[:3])
    return f"{100 * (len(span) - missed) / len(span):4.0f}% {len(span):4d}줄 가운데 {missed:3d}줄 안 지남  {path}::{node.name}  {worst}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", default="0", help="동시에 돌릴 일꾼 수(2 이상이면 큰 시험 줄에 선다)")
    ap.add_argument("targets", nargs="+")
    args = ap.parse_args()
    prefixes = blueprint_prefixes()
    nodes = [(path, find_function(path, name)) for path, name in (t.split("::") for t in args.targets)]
    tests = {p.as_posix(): p.read_text(encoding="utf-8", errors="replace") for p in Path("tests").rglob("test_*.py")
             if not SKIP_TESTS & set(p.parts)}
    chosen: set[str] = set()
    for path, node in nodes:
        patterns = patterns_for(path, node, prefixes)
        naming = {t for t, text in tests.items() if any(p.search(text) for p in patterns)}
        print(f"{len(naming):4d}개 시험이 짚음  {path}::{node.name}")
        chosen |= naming
    with tempfile.TemporaryDirectory() as out:
        env = os.environ | {"LINE_HITS_FILES": json.dumps(sorted({p for p, _ in nodes})), "LINE_HITS_OUT": out,
                            "PYTHONPATH": str(Path(__file__).resolve().parent), "PYTHONIOENCODING": "utf-8"}
        call = ["-q", "-p", "no:playwright", "-p", "line_hits", "-n", args.n, "--dist", "loadfile", *sorted(chosen)]
        code = f"import sys, pytest; sys.path.insert(0, '.'); sys.exit(pytest.main({call!r}))"
        runner = Path(out) / "run.py"
        runner.write_text(code, encoding="utf-8")
        done = subprocess.run([sys.executable, "-X", "utf8", str(runner)], env=env)
        hits: dict[str, set[int]] = {}
        for name in glob.glob(os.path.join(out, "*.json")):
            for path, lines in json.loads(Path(name).read_text(encoding="utf-8")).items():
                hits.setdefault(path, set()).update(lines)
    for path, node in nodes:
        print(report(path, node, hits.get(path, set())))
    return done.returncode


if __name__ == "__main__":
    raise SystemExit(main())
