# smoke-select: repo-guard
# smoke-select: rule-first
"""생산 화면 시험이 다시 흩어지지 않게 두 가지 수를 붙든다.

- 생산 시험 파일 수(`tests/domains/test_production_*.py`, 못 박는 시험 `test_production_pin_*.py` 는 뺀다)
- 생산 시험 파일에서 도우미를 빌려 쓰는 자리 수(빌려 쓰는 파일과 빌려주는 파일의 짝. 같은 짝은 한 번만 센다)

늘면 실패하고 줄면 통과한다. 여러 창이 날마다 시험을 고치므로, 줄었다고 숫자를 내리라고 하지는 않는다.
설계서 `docs/specs/2026-12-23-production-tests_SPEC.md` 6절 2걸음.
"""
from __future__ import annotations

import ast
import re
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parents[1]

FILE_LIMIT = 289
BORROW_LIMIT = 236

PREFIX = "test_production_"
PIN_PREFIX = "test_production_pin_"
# import 문에 이름이 보이는 파일만 풀어 읽는다(여러 줄 괄호 포함). 모든 파일을 풀어 읽으면 1초를 넘는다.
MAY_BORROW = re.compile(rf"^[ \t]*(?:from|import)[ \t](?:[^\n(\\]|\\\r?\n|\([^)]*\))*{PREFIX}", re.MULTILINE)


def count_files(names: list[str]) -> int:
    """`tests/domains` 의 파일 이름 가운데 생산 시험 파일 수."""
    return sum(n.startswith(PREFIX) and n.endswith(".py") and not n.startswith(PIN_PREFIX) for n in names)


def borrowed_modules(source: str) -> set[str]:
    """파이썬 글 하나가 import 하는 생산 시험 모듈 이름. 주석과 문자열 속 글자는 세지 않는다."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = ast.parse(source)
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            last = (node.module or "").split(".")[-1]
            names = [last] if last.startswith(PREFIX) else [a.name for a in node.names]
        elif isinstance(node, ast.Import):
            names = [a.name.split(".")[-1] for a in node.names]
        else:
            continue
        found.update(n for n in names if n.startswith(PREFIX))
    return found


def count_borrows(sources: list[str]) -> int:
    """파일마다 빌려 오는 생산 시험 모듈 수를 더한다."""
    return sum(len(borrowed_modules(s)) for s in sources if PREFIX in s and MAY_BORROW.search(s))


def complaint(files: int, borrows: int) -> str:
    """늘어난 것이 있으면 무엇을 해야 하는지 적은 글, 없으면 빈 글."""
    lines = []
    if files > FILE_LIMIT:
        lines += [
            f"생산 시험 파일이 늘었습니다. 지금 {files}개이고 {FILE_LIMIT}개까지 둘 수 있습니다({files - FILE_LIMIT}개 늘어남).",
            "  새 파일을 만들지 말고, 같은 기능을 보는 기존 파일에 시험을 더하십시오.",
            "  정말 새 기능이면 이 시험의 FILE_LIMIT 를 1 올리고 커밋 글에 까닭을 적으십시오.",
        ]
    if borrows > BORROW_LIMIT:
        lines += [
            f"다른 시험 파일에서 도우미를 빌려 쓰는 자리가 늘었습니다. 지금 {borrows}자리이고 "
            f"{BORROW_LIMIT}자리까지 둘 수 있습니다({borrows - BORROW_LIMIT}자리 늘어남).",
            "  `tests.domains.test_production_…` 에서 가져오지 말고 `tests/support/production_*.py` 도구 상자를 쓰십시오.",
            "  도구 상자에 없으면 도우미를 `tests/support/` 로 옮겨 거기서 가져오십시오.",
        ]
    return "\n".join(lines)


def test_production_tests_do_not_grow() -> None:
    files = count_files([p.name for p in (TESTS_DIR / "domains").glob(f"{PREFIX}*.py")])
    with ThreadPoolExecutor(16) as pool:  # 파일이 2천 개가 넘어 한꺼번에 읽는다
        sources = list(pool.map(lambda p: p.read_text(encoding="utf-8-sig"), TESTS_DIR.rglob("*.py")))
    borrows = count_borrows(sources)
    assert files and borrows, "생산 시험을 하나도 못 찾았습니다. 세는 자리가 맞는지 확인하십시오."
    message = complaint(files, borrows)
    assert not message, message


def test_one_more_file_fails_but_pin_tests_are_not_counted() -> None:
    names = [f"test_production_{i}.py" for i in range(FILE_LIMIT)]
    pins = ["test_production_pin_parts.py", "test_production_pin_words.py", "conftest.py"]
    assert count_files(names + pins) == FILE_LIMIT
    assert not complaint(count_files(names + pins), BORROW_LIMIT)
    assert "FILE_LIMIT" in complaint(count_files(names + ["test_production_new.py"]), BORROW_LIMIT)
    assert not complaint(FILE_LIMIT - 1, BORROW_LIMIT - 1)


def test_borrow_counts_imports_only() -> None:
    quiet = '# from tests.domains.test_production_a import x\nTEXT = "from tests.domains.test_production_b import y"\n'
    assert count_borrows([quiet, "from tests.support.production_orders import plain_order\n"]) == 0
    loud = (
        "from tests.domains.test_production_a import x, y\n"
        "def f():\n    from tests.domains.test_production_a import z\n"
        "    from tests.domains import test_production_b as b\n"
        "    import tests.domains.test_production_c\n"
        "    from .test_production_d import w\n"
        "from tests.domains import (\n    test_production_e,\n)\n"
    )
    assert count_borrows([loud]) == 5
    assert "tests/support/production_*.py" in complaint(FILE_LIMIT, BORROW_LIMIT + 1)
