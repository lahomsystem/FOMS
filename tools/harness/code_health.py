"""코드 정리 숫자(안 쓰는 코드 · 죽은 후보 · 긴 함수 · 겹친 시험 준비 함수)를 한 장에 찍는 보는 도구.

막는 장치가 아니다. 어떤 경우에도 종료 코드 0 으로 끝난다.

사용: python tools/harness/code_health.py [--json <경로>] [--skip-vulture]
  1. 안 쓰는 import · 변수 · 같은 이름 두 번 정의 — `ruff check` (규칙은 루트 ruff.toml 이 정한다)
  2. 죽은 후보 — `vulture` 를 시험 포함 · 제외로 두 번 돌려 견준다(틀린 경고가 많다)
  3. 긴 함수 — 100줄 넘는 함수 수 · 줄 수, 400줄 넘는 함수 목록
  4. 겹친 시험 준비 함수 — tests/ 안에서 본문이 같은 도움 함수가 두 파일 이상에 있는 묶음
"""
from __future__ import annotations

import argparse
import ast
import collections
import hashlib
import json
import os
import re
import subprocess
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "Add In Program", "docs", "backups"}
AREAS = ("제품", "시험", "tools", "scripts", "migrations")
NO_TOOL = "도구가 없습니다 — `python -m pip install -r requirements-dev.txt`"
FUNC_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
VULTURE_RE = re.compile(
    r"^(.*?):(\d+): unused (function|class|method) '([^']*)' \(\d+% confidence(?:, (\d+) lines?)?\)")
RUFF_CODES = {"F401": "안 쓰는 import", "F841": "안 쓰는 변수", "F811": "같은 이름 두 번 정의"}


def out(text: str) -> None:
    sys.stdout.buffer.write(text.encode("utf-8"))


def area_of(rel: str) -> str:
    top = rel.replace("\\", "/").split("/")[0]
    return {"tests": "시험", "tools": "tools", "scripts": "scripts", "migrations": "migrations"}.get(top, "제품")


def iter_py(root: Path):
    """검사할 파이썬 파일 경로(루트 기준, 슬래시)를 차례로 준다."""
    for cur, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name.endswith(".py"):
                yield (Path(cur) / name).relative_to(root).as_posix()


def parse_all(root: Path) -> tuple[dict[str, ast.Module], list[str]]:
    trees, bad = {}, []
    for rel in iter_py(root):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                trees[rel] = ast.parse((root / rel).read_text(encoding="utf-8", errors="replace"))
        except (SyntaxError, ValueError):
            bad.append(rel)
    return trees, bad


# ---------- 3. 긴 함수 ----------
def long_functions(trees: dict[str, ast.Module]) -> dict:
    over100 = {a: [0, 0] for a in AREAS}
    over400 = []
    for rel, tree in trees.items():
        area = area_of(rel)
        for node in ast.walk(tree):
            if isinstance(node, FUNC_NODES):
                n = node.end_lineno - node.lineno + 1
                if n > 100:
                    over100[area][0] += 1
                    over100[area][1] += n
                if n > 400:
                    over400.append({"area": area, "file": rel, "name": node.name, "lines": n})
    over400.sort(key=lambda r: -r["lines"])
    return {"over100": {a: {"count": c, "lines": n} for a, (c, n) in over100.items()}, "over400": over400}


# ---------- 4. 겹친 시험 준비 함수 ----------
def _body_key(node) -> tuple[str, int]:
    body = node.body
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    if not body:
        return "", 0
    digest = hashlib.sha1("\n".join(ast.dump(s) for s in body).encode()).hexdigest()
    return digest, body[-1].end_lineno - body[0].lineno + 1


def _helper_defs(nodes):
    for node in nodes:
        if isinstance(node, ast.ClassDef):
            yield from _helper_defs(node.body)
        elif isinstance(node, FUNC_NODES) and not node.name.startswith("test"):
            yield node


def dup_helpers(trees: dict[str, ast.Module], min_body: int = 5) -> dict:
    groups = collections.defaultdict(list)
    for rel, tree in trees.items():
        if area_of(rel) != "시험":
            continue
        for node in _helper_defs(tree.body):
            digest, n = _body_key(node)
            if n >= min_body:
                groups[digest].append((rel, node.name, n))
    dup = [v for v in groups.values() if len({x[0] for x in v}) >= 2]
    dup.sort(key=lambda v: -sum(x[2] for x in v))
    top = [{"name": v[0][1], "copies": len(v), "body_lines": v[0][2], "total_lines": sum(x[2] for x in v),
            "files": sorted({x[0] for x in v})[:3]} for v in dup[:10]]
    return {"groups": len(dup), "copies": sum(len(v) for v in dup),
            "lines": sum(x[2] for v in dup for x in v), "top": top}


# ---------- 1. ruff ----------
def run_ruff(root: Path) -> dict:
    try:
        proc = subprocess.run([sys.executable, "-m", "ruff", "check", ".", "--output-format", "json", "--exit-zero"],
                              cwd=root, capture_output=True, timeout=600)
        rows = json.loads(proc.stdout.decode("utf-8", "replace") or "[]")
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"error": NO_TOOL}
    if not rows and b"No module named ruff" in proc.stderr:
        return {"error": NO_TOOL}
    counts = {c: {a: 0 for a in AREAS} for c in RUFF_CODES}
    for r in rows:
        code = r.get("code")
        if code in counts:
            rel = os.path.relpath(r["filename"], root).replace("\\", "/")
            counts[code][area_of(rel)] += 1
    return {"counts": counts}


# ---------- 2. vulture ----------
def _vulture_rows(root: Path, exclude_tests: bool):
    dirs = [d for d in SKIP_DIRS] + (["tests"] if exclude_tests else [])
    excl = [pat for d in dirs for pat in (f"*/{d}/*", "*" + chr(92) + d + chr(92) + "*")]
    # 데코레이터 붙은 함수(라우트 등)는 부르는 곳이 코드에 안 보이므로 뺀다
    cmd = [sys.executable, "-W", "ignore", "-m", "vulture", ".", "--sort-by-size",
           "--ignore-decorators", "@*", "--exclude", ",".join(excl)]
    proc = subprocess.run(cmd, cwd=root, capture_output=True, timeout=900)
    text = proc.stdout.decode("utf-8", "replace")
    if not text and b"No module named vulture" in proc.stderr:
        return None
    rows = []
    for line in text.splitlines():
        m = VULTURE_RE.match(line.strip().replace("\\", "/"))
        if m and area_of(m.group(1).lstrip("./")) == "제품":
            rows.append((m.group(1), m.group(3), m.group(4), int(m.group(5) or 1)))
    return rows


def run_vulture(root: Path) -> dict:
    try:
        with_tests = _vulture_rows(root, False)
        no_tests = _vulture_rows(root, True)
    except (OSError, subprocess.SubprocessError):
        return {"error": NO_TOOL}
    if with_tests is None or no_tests is None:
        return {"error": NO_TOOL}
    seen_all = {(f, k, n) for f, k, n, _ in with_tests}
    result = {"dead": {}, "test_only": {"count": 0, "lines": 0}}
    for kind in ("function", "class", "method"):
        sel = [r for r in with_tests if r[1] == kind]
        result["dead"][kind] = {"count": len(sel), "lines": sum(r[3] for r in sel)}
    only = [r for r in no_tests if (r[0], r[1], r[2]) not in seen_all]
    result["test_only"] = {"count": len(only), "lines": sum(r[3] for r in only)}
    return result


# ---------- 찍기 ----------
def format_report(rep: dict) -> str:
    L = ["코드 정리 숫자 (보는 도구 — 막지 않는다)", ""]
    L.append("1. 안 쓰는 코드 (ruff)")
    if "error" in rep["ruff"]:
        L.append("   " + rep["ruff"]["error"])
    else:
        for code, label in RUFF_CODES.items():
            c = rep["ruff"]["counts"][code]
            L.append(f"   {label}({code}): 합계 {sum(c.values())}  " + " · ".join(f"{a} {c[a]}" for a in AREAS))
    L += ["", "2. 죽은 후보 (제품 코드, vulture)"]
    v = rep.get("vulture")
    if v is None:
        L.append("   건너뜀(--skip-vulture)")
    elif "error" in v:
        L.append("   " + v["error"])
    else:
        names = {"function": "함수", "class": "클래스", "method": "메서드"}
        L.append("   어디서도 안 쓰는 것: " + " · ".join(
            f"{names[k]} {d['count']}개 {d['lines']}줄" for k, d in v["dead"].items()))
        L.append(f"   시험만 쓰는 것: {v['test_only']['count']}개 {v['test_only']['lines']:,}줄")
        L.append("   틀린 경고가 많으니 건마다 글자 검색으로 확인할 것")
    L += ["", "3. 긴 함수"]
    lf = rep["long_functions"]
    for a in AREAS:
        d = lf["over100"][a]
        L.append(f"   100줄 넘음 · {a}: {d['count']}개 {d['lines']:,}줄")
    L.append(f"   400줄 넘는 함수 {len(lf['over400'])}개")
    L += [f"     {r['lines']}줄 {r['name']}  ({r['file']})" for r in lf["over400"]]
    d = rep["dup_helpers"]
    L += ["", f"4. 겹친 시험 준비 함수: {d['groups']}묶음 {d['copies']}벌 {d['lines']:,}줄 (큰 묶음 위 열 개)"]
    L += [f"   {t['total_lines']}줄 {t['copies']}벌 {t['name']}  ({', '.join(t['files'])})" for t in d["top"]]
    L += ["", f"못 읽은 파일 {len(rep['unreadable'])}개" + (": " + ", ".join(rep["unreadable"]) if rep["unreadable"] else "")]
    return "\n".join(L) + "\n"


def collect(root: Path, skip_vulture: bool) -> dict:
    trees, bad = parse_all(root)
    return {"ruff": run_ruff(root), "vulture": None if skip_vulture else run_vulture(root),
            "long_functions": long_functions(trees), "dup_helpers": dup_helpers(trees), "unreadable": bad}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="코드 정리 숫자를 한 장에 찍는다")
    ap.add_argument("--json", dest="json_path", help="같은 숫자를 json 으로도 쓴다")
    ap.add_argument("--skip-vulture", action="store_true", help="죽은 후보 칸을 건너뛴다")
    args = ap.parse_args(argv)
    rep = collect(ROOT, args.skip_vulture)
    out(format_report(rep))
    if args.json_path:
        Path(args.json_path).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
