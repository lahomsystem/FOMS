"""pre_push_smoke 빠른 길 판정 — 문서(docs/ 아래 전부와 .md)만 바뀐 푸시는 문서가 닿는 시험만 돌린다.

설계서: docs/specs/2026-11-07-test-run-speed_SPEC.md §2.2 · 좁히기 docs/specs/2026-12-20-push-smoke-doc-tests-narrow_SPEC.md.

exit 0 + stdout 에 돌릴 시험 파일(한 줄에 하나) = 빠른 길.
exit 1 = 전체 스위트(문서 밖 파일이 섞였거나, 바뀐 게 없거나, git 이 실패).

시험 파일 목록은 손으로 적지 않는다 — 매번 tests/ 소스에서 찾는다(2026-09-22 교훈: 손으로 고른 목록은 반드시 낡는다).
고르는 법(2026-12-20): 바뀐 문서의 파일 이름 · 전체 경로 · 상위 폴더 경로(맨 위 폴더 하나짜리는 뺀다 — docs 자체)가
시험의 **코드 문자열**에 나올 때만 고른다. 설명 글(docstring)과 주석은 보지 않는다 — 시험 글 전체로 맞추면 설계서
하나를 새로 써도 수백 개가 걸린다. 경로를 `ROOT / "docs" / "x.md"` 처럼 조각으로 이어 붙여도 파일 이름 조각으로 잡힌다.
docs 를 통째로 훑는 시험은 첫 줄에 `# smoke-select: doc-guard` 를 달아 늘 돌게 한다(smoke_select.py 가 그 표지를 읽는다).
푸시 뒤 CI 는 여전히 전체를 돈다.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import re
import subprocess
import sys
import warnings
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# docs/harness 에 있어도 앱이 읽는 허용 목록이다(쓰기 문지기 목록 따위). 문서가 아니라 소스로 본다.
APP_LISTS = re.compile(r"^docs/harness/foms_\w+\.json$")
SCAN_CALLS = {"glob", "rglob", "iterdir", "scandir", "listdir", "walk"}
SCOPE_NODES = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def is_docs_only(paths: list[str]) -> bool:
    """바뀐 파일이 하나 이상이고 모두 문서면 True(CI 의 문서 판정과 같은 잣대)."""
    cleaned = [p.strip().replace("\\", "/") for p in paths if p.strip()]
    return bool(cleaned) and all(is_doc_path(p) for p in cleaned)


def is_doc_path(path: str) -> bool:
    """문서로 보는 파일 — .md 이거나 docs/ 아래(시안 html 따위). 앱이 읽는 목록과 시험이 읽는 tests/ 의 글은 뺀다."""
    return (path.endswith(".md") and not path.startswith("tests/")) or (path.startswith("docs/") and not APP_LISTS.match(path))


def doc_needles(path: str) -> list[str]:
    """바뀐 문서를 시험 글에서 찾을 글자: 파일 이름 · 전체 경로 · 상위 폴더 경로.

    상위 폴더는 두 칸 이상일 때만(docs/specs · docs/harness/policy). 맨 위 폴더 하나(docs · foms)는 거의 모든 시험이 적는다.
    """
    parts = path.split("/")
    needles = [parts[-1], path]
    needles += ["/".join(parts[:i]) for i in range(len(parts) - 1, 1, -1)]
    return list(dict.fromkeys(needles))


def _parse(text: str) -> ast.AST | None:
    """남의 소스를 읽을 뿐이라 구문 경고(잘못된 이스케이프 따위)는 띄우지 않는다. 못 읽으면 None."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return ast.parse(text)
        except (SyntaxError, ValueError):
            return None


def _docstring_ids(tree: ast.AST) -> set[int]:
    skip: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, SCOPE_NODES) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                skip.add(id(first.value))
    return skip


def code_strings(text: str) -> list[str]:
    """시험 소스의 문자열 상수(설명 글 · 주석 뺌). 읽지 못하면 소스 전체를 한 덩어리로 돌려준다(넉넉한 쪽)."""
    tree = _parse(text)
    if tree is None:
        return [text]
    skip = _docstring_ids(tree)
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip]


def doc_name_matches(docs: list[str], texts: dict[str, str], eligible: Iterable[str]) -> dict[str, str]:
    """eligible 시험 가운데 바뀐 문서의 이름 · 경로가 코드 문자열에 나오는 것 → 고른 까닭(어느 문서인지)."""
    needles = {doc: doc_needles(doc) for doc in docs}
    every = {n for ns in needles.values() for n in ns}
    found: dict[str, str] = {}
    for rel in eligible:
        text = texts[rel]
        if not any(n in text for n in every):  # 싼 거름: 글 전체에 없으면 문자열 뽑기(ast)를 건너뛴다
            continue
        strings = code_strings(text)
        for doc, ns in needles.items():
            if any(n in s for n in ns for s in strings):
                found[rel] = doc
                break
    return found


def _is_docs_piece(value: str) -> bool:
    return value == "docs" or value.startswith(("docs/", "docs\\")) or "/docs/" in value


def _mentions_docs(node: ast.AST, tainted: set[str]) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and _is_docs_piece(sub.value):
            return True
        if isinstance(sub, ast.Name) and sub.id in tainted:
            return True
        if isinstance(sub, ast.Attribute) and sub.attr in tainted:
            return True
    return False


def _docs_names(tree: ast.AST) -> set[str]:
    """docs 경로 조각에서 만든 변수 이름(DOCS = ROOT / "docs" 따위) — 더 변하지 않을 때까지 따라간다."""
    assigns = [n for n in ast.walk(tree) if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None]
    tainted: set[str] = set()
    changed = True
    while changed:
        changed = False
        for node in assigns:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if not _mentions_docs(node.value, tainted):
                continue
            for target in targets:
                name = target.id if isinstance(target, ast.Name) else target.attr if isinstance(target, ast.Attribute) else None
                if name and name not in tainted:
                    tainted.add(name)
                    changed = True
    return tainted


def scans_docs(text: str) -> bool:
    """docs 경로에서 만든 값으로 glob · rglob · iterdir · scandir · listdir · walk 를 부르는 시험이면 True.

    docs 를 통째로 훑는 시험은 어느 문서가 바뀌어도 걸려야 해서 doc-guard 표지가 필요하다. 임시 폴더에 가짜 docs 를 만드는
    시험(tmp_path 를 쓰는 파일)은 실제 문서를 읽지 않으므로 센 것에서 뺀다.
    """
    if "tmp_path" in text or "docs" not in text or not any(call in text for call in SCAN_CALLS):
        return False  # 아래 판정에 걸리려면 docs 와 부르는 이름이 글자로 있어야 한다 — 없으면 구문 분석을 건너뛴다
    tree = _parse(text)
    if tree is None:
        return False
    tainted = _docs_names(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else None
        if name in SCAN_CALLS and _mentions_docs(node, tainted):
            return True
    return False


def changed_paths(since_ref: str, root: Path = ROOT) -> list[str] | None:
    proc = subprocess.run(
        ["git", "diff", "--name-only", f"{since_ref}...HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        return None
    return [line for line in proc.stdout.splitlines() if line.strip()]


def _load_select():
    path = Path(__file__).resolve().with_name("smoke_select.py")
    spec = importlib.util.spec_from_file_location("smoke_select", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since-ref", default="origin/deploy")
    args = parser.parse_args(argv)
    paths = changed_paths(args.since_ref)
    if paths is None or not is_docs_only(paths):
        return 1
    res = _load_select().select(paths, ROOT)  # 고르기 규칙은 한 곳(smoke_select)에만 둔다
    if res["full"] or not res["tests"]:
        return 1
    sys.stdout.write("\n".join(res["tests"]) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
