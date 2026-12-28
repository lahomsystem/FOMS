"""코드 정리 점수판 — 긴 함수 · 큰 파일 · 겹친 줄 · 설명글 · 얽힘을 한 번에 잰다.

    python -X utf8 measure.py [--root <코드 폴더>] [--js] [--save <파일>] [--against <파일>]

--js 는 JS 함수 길이까지 잰다(40초쯤 더 걸린다). --against 는 전에 저장한 값과 나란히 보여 준다.
겹친 줄은 `uvx jscpd`, JS 함수는 `npx polyscan` 을 판을 고정해 부른다. 저장소 파일은 고치지 않는다.
"""
from __future__ import annotations

import argparse
import ast
import collections
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tokenize
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT_MODULES = ("models.py", "app.py", "db.py", "run.py", "wdcalculator_db.py", "wdcalculator_models.py")
SKIP_DIRS = {"__pycache__", "node_modules", "vendor"}
FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)
#: 설명글에 섞인 지난 일: 날짜 · 설계서 이름 · 절 번호.
HISTORY = re.compile(r"20\d\d-\d\d-\d\d|\(\d\d-\d\d[ )]|SPEC|설계서|§")
EMPTY_CATCH = re.compile(r"catch\s*(\([^)]*\))?\s*\{\s*(/\*[^*]*\*/|//[^\n]*)?\s*\}")
JSCPD = "jscpd==5.4.4"
POLYSCAN = "polyscan@0.9.0"


def files_under(root: Path, folder: str, suffix: str) -> list[Path]:
    """folder 아래 suffix 파일. 바깥 라이브러리 묶음과 점으로 시작하는 폴더는 뺀다."""
    return [p for p in sorted((root / folder).rglob("*" + suffix))
            if not any(part in SKIP_DIRS or part.startswith(".") for part in p.relative_to(root).parts)]


def docstring_of(node: ast.AST) -> ast.Constant | None:
    """이 함수 · 클래스 · 모듈의 설명글 노드. 없으면 None."""
    first = node.body[0] if getattr(node, "body", None) else None
    value = getattr(first, "value", None) if isinstance(first, ast.Expr) else None
    return value if isinstance(value, ast.Constant) and isinstance(value.value, str) else None


def comment_lines(source: str) -> set[int]:
    """코드 없이 주석만 있는 줄 번호."""
    lines = source.split("\n")
    return {tok.start[0] for tok in tokenize.generate_tokens(io.StringIO(source).readline)
            if tok.type == tokenize.COMMENT and lines[tok.start[0] - 1].lstrip().startswith("#")}


def body_key(node: ast.FunctionDef) -> str:
    """설명글을 떼고 인자 이름을 통일한 몸통. 같으면 이름만 다른 같은 함수다."""
    names = {arg.arg: f"a{i}" for i, arg in enumerate(node.args.args)}
    body = node.body[1:] if docstring_of(node) else node.body
    tree = ast.parse("\n".join(ast.unparse(stmt) for stmt in body))
    for name in ast.walk(tree):
        if isinstance(name, ast.Name):
            name.id = names.get(name.id, name.id)
    return ast.dump(tree)


def measure_python(root: Path) -> tuple[dict[str, int], dict[str, list[str]]]:
    """파이썬 수치와, 몸통이 똑같은 작은 함수의 자리 목록."""
    paths = files_under(root, "foms", ".py") + [root / name for name in ROOT_MODULES if (root / name).exists()]
    out: collections.Counter[str] = collections.Counter()
    twins: dict[str, list[tuple[str, int]]] = collections.defaultdict(list)
    for path in paths:
        source = path.read_text(encoding="utf-8")
        tree, lines, rel = ast.parse(source), source.split("\n"), path.relative_to(root).as_posix()
        docs = {n for node in ast.walk(tree) if isinstance(node, (*FUNCS, ast.ClassDef, ast.Module))
                if (doc := docstring_of(node)) for n in range(doc.lineno, doc.end_lineno + 1)}
        notes = comment_lines(source)
        filled = {n for n, line in enumerate(lines, 1) if line.strip()}
        out["파이썬 줄"] += len(lines)
        out["파이썬 코드 줄"] += len(filled - docs - notes)
        out["파이썬 설명 줄"] += len(filled & (docs | notes))
        out["지난 일이 적힌 설명 줄"] += sum(bool(HISTORY.search(lines[n - 1])) for n in filled & (docs | notes))
        out["파이썬 파일 500줄 넘음"] += len(lines) > 500
        out["파이썬 파일 1,000줄 넘음"] += len(lines) > 1000
        for node in ast.walk(tree):
            if isinstance(node, FUNCS):
                size = node.end_lineno - node.lineno + 1
                for limit in (50, 100, 200, 400):
                    out[f"파이썬 함수 {limit}줄 넘음"] += size > limit
        for node in tree.body:
            if isinstance(node, FUNCS) and node.end_lineno - node.lineno >= 3 and not any(
                    isinstance(d, ast.Call) for d in node.decorator_list):
                twins[body_key(node)].append((f"{rel}:{node.lineno} {node.name}", node.end_lineno - node.lineno + 1))
    groups = [items for items in twins.values() if len({at.split(":")[0] for at, _ in items}) > 1]
    out["똑같은 작은 함수 묶음"] = len(groups)
    out["그 묶음을 합치면 주는 줄"] = sum(size for items in groups for _, size in items[1:])
    return dict(out), {items[0][0]: [at for at, _ in items] for items in sorted(groups, key=len, reverse=True)}


def measure_screens(root: Path) -> dict[str, int]:
    """JS · CSS · 템플릿의 크기와 눈에 띄는 버릇."""
    out: dict[str, int] = {}
    for label, folder, suffix, limits in (("JS", "static/js", ".js", (300, 1000)), ("CSS", "static/css", ".css", (500, 1000)),
                                          ("템플릿", "templates", ".html", (500, 800))):
        texts = [p.read_text(encoding="utf-8", errors="replace") for p in files_under(root, folder, suffix)]
        out[f"{label} 줄"] = sum(t.count("\n") + 1 for t in texts)
        for limit in limits:
            out[f"{label} 파일 {limit:,}줄 넘음"] = sum(t.count("\n") + 1 > limit for t in texts)
        if label == "JS":
            out["JS 빈 catch"] = sum(len(EMPTY_CATCH.findall(t)) for t in texts)
        elif label == "CSS":
            out["CSS !important"] = sum(t.count("!important") for t in texts)
        else:
            out["템플릿 style="] = sum(len(re.findall(r'\sstyle="', t)) for t in texts)
    return out


def measure_copies(root: Path, work: Path) -> dict[str, int]:
    """글자까지 겹친 줄(50토큰 · 5줄 이상)을 갈래마다 센다."""
    targets = [name for name in ("foms", "static/js", "static/css", "templates", "models.py", "app.py") if (root / name).exists()]
    subprocess.run([shutil.which("uvx") or "uvx", JSCPD, "--no-tips", "-r", "json", "-o", str(work), "--no-gitignore",
                    "-k", "50", "-l", "5", *targets], cwd=root, capture_output=True, check=False, timeout=300)
    found = json.loads((work / "jscpd-report.json").read_text(encoding="utf-8"))["statistics"]["formats"]
    names = {"python": "파이썬", "javascript": "JS", "css": "CSS", "markup": "템플릿"}
    return {f"{names[key]} 겹친 줄": val["duplicatedLines"] for key, val in found.items() if key in names}


def measure_layers(root: Path) -> dict[str, int]:
    """층을 거꾸로 부르는 이음과 함수 안 가져오기 쌍(이미 있는 층 래칫의 기준선에서 읽는다)."""
    path = root / "tests/contracts/runtime/layer_dependency_baseline.json"
    base = json.loads(path.read_text(encoding="utf-8"))
    return {"층을 거꾸로 부르는 이음": len(base["forbidden_edges"]), "함수 안 가져오기 쌍": len(base["lazy_imports"])}


def measure_js_functions(root: Path, work: Path) -> dict[str, int]:
    """JS 함수 길이와 갈림길. 파일을 통째로 감싼 함수는 polyscan 이 따로 세므로 그대로 둔다."""
    report = work / "polyscan.json"
    subprocess.run([shutil.which("npx") or "npx", "-y", POLYSCAN, "analyze", "--format", "json", "--no-open", "-o", str(report),
                    "static/js"], cwd=root, capture_output=True, check=False, timeout=300)
    rows = [f for f in json.loads(report.read_text(encoding="utf-8"))["complexity"]["functions"]
            if "vendor" not in f["file_path"]]
    size = [(f["end_line"] - f["start_line"] + 1, f["metrics"].get("complexity", 0)) for f in rows]
    return {"JS 함수 100줄 넘음(감싼 것 포함)": sum(n > 100 for n, _ in size), "JS 갈림길 40 넘음": sum(c > 40 for _, c in size)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".")
    ap.add_argument("--js", action="store_true")
    ap.add_argument("--save")
    ap.add_argument("--against")
    ap.add_argument("--twins", type=int, default=0, help="똑같은 작은 함수 묶음을 이만큼 보여 준다")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    warnings.simplefilter("ignore", SyntaxWarning)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor() as pool:
        jobs = [pool.submit(measure_copies, root, Path(tmp))] + ([pool.submit(measure_js_functions, root, Path(tmp))] if args.js else [])
        figures, twins = measure_python(root)
        figures |= measure_screens(root) | measure_layers(root)
        for job in jobs:
            figures |= job.result()
    old = json.loads(Path(args.against).read_text(encoding="utf-8")) if args.against else {}
    for name, value in figures.items():
        print(f"{value:>9,}  {name}" + (f"  (전 {old[name]:,} · {value - old[name]:+,})" if name in old else ""))
    for places in list(twins.values())[: args.twins]:
        print(f"  {len(places)}곳 " + " · ".join(places[:6]))
    if args.save:
        Path(args.save).write_text(json.dumps(figures, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
