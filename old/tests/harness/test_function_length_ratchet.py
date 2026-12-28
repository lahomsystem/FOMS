# smoke-select: repo-guard
# smoke-select: rule-first
r"""함수 길이 래칫 계약 (코드 정리 1단계 — docs/specs/2026-12-06-code-cleanup_SPEC.md).

100줄을 넘는 파이썬 함수는 읽기도 시험하기도 어렵다. 이 계약은 그 규칙을 **동결 래칫**으로
옮긴다. `test_file_size_ratchet.py` 와 같은 꼴이다.

- 기준선 = 지금 100줄을 넘는 함수의 이름과 줄 수(`function_length_baseline.json`).
- red 가 되는 것은 둘이다: 기준선에 없는 100줄 초과 함수가 새로 생겼을 때, 그리고 이미 긴
  함수가 기준선보다 `GROWTH_ALLOWANCE` 줄 넘게 더 길어졌을 때(2026-12-23).
- 짧아지는 것과 기준선에 있던 함수가 사라지는 것은 막지 않는다. 줄인 사람이 벌을 받으면 안 된다.
- **급한 수정이 여기서 막히면** 기준선에서 그 함수의 줄 수 하나만 올리고, 까닭을 커밋 메시지에 적는다.

함수 길이 = `ast` 의 `end_lineno - lineno + 1` (def 줄부터 끝 줄까지, 데코레이터 제외).
`def` · `async def` 모두, 메서드와 안쪽 함수도 센다.
항목 이름 = `경로::한정이름` (`Class.method` · `outer.inner`). 한 파일에 같은 한정이름이
또 있으면 둘째부터 뒤에 `#2`, `#3` 을 붙인다. 구문 오류로 못 읽는 파일은 건너뛴다.
git 이 무시하는 파일은 세지 않고, 새로 만들어 아직 올리지 않은 파일은 센다. git 이 실패하면 폴더를 직접 훑는다.

기준선 재생성 (저장소 루트에서 실행. 개행은 CRLF 로 유지된다):

    python -c "import json,sys; sys.path.insert(0,'tests/harness'); import test_function_length_ratchet as m; b=m.load_baseline(); b['known_long_functions']=m.scan_long_functions(b['limit']); m.BASELINE_PATH.write_text(json.dumps(b,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\r\n')"

재생성 후 diff 를 사람이 읽어 새 항목이 의도된 것인지 확인한다 — 무조건 재생성은 래칫을
자동 무력화한다.
"""

from __future__ import annotations

import ast
import functools
import json
import os
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = Path(__file__).resolve().parent / "function_length_baseline.json"
SCHEMA_ID = "function-length-ratchet/2"
GROWTH_ALLOWANCE = 10
EXPECTED_TOP_LEVEL_KEYS = {
    "schema",
    "limit",
    "excluded_top_dirs",
    "excluded_dirs",
    "known_long_functions",
}
EXPECTED_EXCLUDED_TOP_DIRS = {"tests", "docs", "migrations"}
EXPECTED_EXCLUDED_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
FUNC_TYPES = (ast.FunctionDef, ast.AsyncFunctionDef)


def load_baseline() -> dict[str, Any]:
    """기준선 JSON 을 읽어 돌려준다."""
    return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))


def git_visible_files(root: Path) -> list[Path] | None:
    """git 이 무시하지 않는 파일(올린 것 + 새로 만들고 아직 안 올린 것)의 절대 경로.

    Returns:
        파일 목록. git 을 못 부르거나 git 이 실패하면 ``None`` — 부른 쪽이 폴더를 직접 훑는다.
    """
    env = {k: v for k, v in os.environ.items() if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"}}
    try:
        done = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=root, env=env, capture_output=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    names = {name for name in os.fsdecode(done.stdout).split("\0") if name}
    # 지웠지만 색인에 아직 남은 파일은 실제로 있는지 보고 뺀다.
    return [path for path in (root / name for name in sorted(names)) if path.is_file()]


def iter_source_files(top_excluded: set[str], excluded: set[str]) -> Iterator[Path]:
    """스캔할 `.py` 파일을 하나씩 돌려준다.

    Args:
        top_excluded: 저장소 맨 위 폴더 가운데 뺄 이름.
        excluded: 어느 깊이든 이름이 같으면 뺄 폴더 이름.

    Yields:
        조건에 맞는 파일의 절대 경로.
    """
    visible = git_visible_files(REPO_ROOT)
    if visible is not None:
        for path in visible:
            folders = path.relative_to(REPO_ROOT).parts[:-1]
            if folders and folders[0] in top_excluded:
                continue
            if path.name.endswith(".py") and not excluded.intersection(folders):
                yield path
        return
    for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
        at_top = Path(dirpath) == REPO_ROOT
        dirnames[:] = [
            d for d in dirnames if d not in excluded and not (at_top and d in top_excluded)
        ]
        for filename in filenames:
            if filename.endswith(".py"):
                yield Path(dirpath) / filename


def walk_functions(node: ast.AST, prefix: str) -> Iterator[tuple[str, int]]:
    """노드 아래 모든 함수의 (한정이름, 줄 수)를 소스 순서로 돌려준다."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, FUNC_TYPES + (ast.ClassDef,)):
            name = f"{prefix}{child.name}"
            if isinstance(child, FUNC_TYPES):
                yield name, child.end_lineno - child.lineno + 1
            yield from walk_functions(child, name + ".")
        else:
            yield from walk_functions(child, prefix)


def long_functions_in(path: Path, limit: int) -> dict[str, int]:
    """한 파일에서 `limit` 줄을 넘는 함수의 한정이름과 줄 수를 돌려준다(같은 이름은 `#2` 로 구분).

    Args:
        path: 읽을 파일. 구문 오류면 빈 사전.
        limit: 이 줄 수를 **넘으면** 긴 함수다.

    Returns:
        한정이름 → 줄 수.
    """
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, ValueError):
        return {}
    seen: dict[str, int] = {}
    found: dict[str, int] = {}
    for name, length in walk_functions(tree, ""):
        seen[name] = seen.get(name, 0) + 1
        if length > limit:
            found[name if seen[name] == 1 else f"{name}#{seen[name]}"] = length
    return found


def scan_long_functions(
    limit: int,
    top_excluded: set[str] | None = None,
    excluded: set[str] | None = None,
) -> dict[str, int]:
    """저장소를 훑어 `limit` 줄을 넘는 함수의 `경로::한정이름` → 줄 수를 이름 순서로 돌려준다."""
    base = load_baseline()
    top = set(base["excluded_top_dirs"]) if top_excluded is None else top_excluded
    skip = set(base["excluded_dirs"]) if excluded is None else excluded
    found: dict[str, int] = {}
    for absolute in iter_source_files(top, skip):
        rel = absolute.relative_to(REPO_ROOT).as_posix()
        for name, length in long_functions_in(absolute, limit).items():
            found[f"{rel}::{name}"] = length
    return dict(sorted(found.items()))


@functools.lru_cache(maxsize=1)
def current_long_functions() -> dict[str, int]:
    """지금 저장소의 긴 함수. 시험 둘이 함께 쓰므로 한 번만 훑는다."""
    return scan_long_functions(int(load_baseline()["limit"]))


def overgrown(current: dict[str, int], known: dict[str, int]) -> dict[str, tuple[int, int]]:
    """기준선보다 `GROWTH_ALLOWANCE` 줄 넘게 길어진 함수의 이름 → (기준선, 지금)."""
    return {
        name: (known[name], length)
        for name, length in current.items()
        if name in known and length > known[name] + GROWTH_ALLOWANCE
    }


def test_no_new_long_functions() -> None:
    """기준선에 없는 100줄 초과 함수가 새로 생기면 실패한다."""
    baseline = load_baseline()
    limit = int(baseline["limit"])
    new = sorted(set(current_long_functions()) - set(baseline["known_long_functions"]))
    rows = "\n".join(f"  {item}" for item in new)
    assert not new, (
        f"기준선에 없는 새 긴 함수 {len(new)}개 ({limit}줄 초과):\n{rows}\n\n"
        f"기준선 파일: {BASELINE_PATH}\n"
        f"되돌리는 법: 함수를 {limit}줄 이하로 쪼갠다. 어쩔 수 없는 예외라면 위 이름을\n"
        f"기준선의 'known_long_functions' 에 줄 수와 함께 넣고 정렬을 유지하며 이유를 커밋 메시지에 남긴다."
    )


def test_long_functions_do_not_grow() -> None:
    """이미 긴 함수가 기준선보다 10줄 넘게 더 길어지면 실패한다."""
    baseline = load_baseline()
    grown = overgrown(current_long_functions(), baseline["known_long_functions"])
    rows = "\n".join(f"  {name}: {old}줄 → {now}줄" for name, (old, now) in grown.items())
    assert not grown, (
        f"이미 긴 함수 {len(grown)}개가 {GROWTH_ALLOWANCE}줄 넘게 더 길어졌다:\n{rows}\n\n"
        f"고치는 법: 새로 넣은 부분을 따로 함수로 뺀다.\n"
        f"급한 수정이라면 {BASELINE_PATH} 에서 그 함수의 줄 수만 지금 값으로 올리고,\n"
        f"까닭을 커밋 메시지에 적는다."
    )


def test_growth_rule_boundaries(tmp_path: Path) -> None:
    """10줄까지는 봐주고 11줄부터 잡는다. 줄어든 함수와 기준선에 없는 함수는 여기서 보지 않는다."""

    def measured(lines: int) -> dict[str, int]:
        source = tmp_path / "sample.py"
        source.write_text("def big():\n" + "    x = 1\n" * (lines - 1), encoding="utf-8")
        return long_functions_in(source, 100)

    known = {"big": 150}
    assert overgrown(measured(160), known) == {}
    assert overgrown(measured(161), known) == {"big": (150, 161)}
    assert overgrown(measured(120), known) == {}
    assert overgrown(measured(161), {}) == {}


def test_scan_population_is_not_empty() -> None:
    """스캔이 실제로 파일을 훑었는지 확인한다 (모집단 0 = 게이트 무력화)."""
    baseline = load_baseline()
    population = sum(
        1
        for _ in iter_source_files(
            set(baseline["excluded_top_dirs"]), set(baseline["excluded_dirs"])
        )
    )
    assert population > 0, f"스캔 모집단이 0 이다 — 래칫이 아무 파일도 못 봤다 ({BASELINE_PATH})."


def test_excluded_dirs_are_exactly_the_approved_set() -> None:
    """뺄 폴더는 승인된 집합과 정확히 같아야 한다 (범위 축소 우회 방지)."""
    baseline = load_baseline()
    assert set(baseline["excluded_top_dirs"]) == EXPECTED_EXCLUDED_TOP_DIRS, (
        f"excluded_top_dirs 가 승인된 집합과 다르다: {sorted(baseline['excluded_top_dirs'])} "
        f"!= {sorted(EXPECTED_EXCLUDED_TOP_DIRS)} ({BASELINE_PATH})"
    )
    assert set(baseline["excluded_dirs"]) == EXPECTED_EXCLUDED_DIRS, (
        f"excluded_dirs 가 승인된 집합과 다르다: {sorted(baseline['excluded_dirs'])} "
        f"!= {sorted(EXPECTED_EXCLUDED_DIRS)} ({BASELINE_PATH})"
    )


def test_function_baseline_file_matches_schema() -> None:
    """기준선 JSON 의 모양을 고정한다 (키 · 임계값 · 정렬 · 중복 없음)."""
    baseline = load_baseline()
    assert set(baseline) == EXPECTED_TOP_LEVEL_KEYS, (
        f"기준선 최상위 키가 계약과 다르다: {sorted(baseline)} != "
        f"{sorted(EXPECTED_TOP_LEVEL_KEYS)} ({BASELINE_PATH})"
    )
    assert baseline["schema"] == SCHEMA_ID, f"schema 는 '{SCHEMA_ID}' 로 고정이다."
    assert baseline["limit"] == 100, "임계값은 100줄 고정이다."
    known: dict[str, int] = baseline["known_long_functions"]
    items = list(known)
    assert items == sorted(items), f"known_long_functions 는 sorted 여야 한다 ({BASELINE_PATH})."
    for item, length in known.items():
        assert type(length) is int and length > baseline["limit"], f"'{item}' 의 줄 수가 이상하다: {length}"
        assert "::" in item and "\\" not in item and not item.startswith("/"), (
            f"'{item}' 은 `경로::한정이름` (슬래시 경로) 꼴이어야 한다."
        )


def _git(root: Path, *args: str) -> None:
    env = {k: v for k, v in os.environ.items() if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"}}
    subprocess.run(["git", *args], cwd=root, env=env, check=True, capture_output=True)


@pytest.fixture
def small_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """긴 함수가 든 작은 저장소 — 올린 것 · 새 것 · 무시하는 것 · 지웠지만 색인에 남은 것 · 맨 위 tests 폴더."""
    _git(tmp_path, "init", "-q")
    (tmp_path / ".gitignore").write_text("local_*.py\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "pkg" / "tests").mkdir(parents=True)
    for name in ("tracked.py", "deleted.py", "local_big.py", "pkg/tests/new.py", "tests/skipped.py"):
        (tmp_path / name).write_text("def f():\n" + "    x = 1\n" * 20, encoding="utf-8")
    _git(tmp_path, "add", ".gitignore", "tracked.py", "deleted.py")
    (tmp_path / "deleted.py").unlink()
    monkeypatch.setitem(globals(), "REPO_ROOT", tmp_path)
    return tmp_path


def test_ignored_files_are_not_counted_but_new_files_are(small_repo: Path) -> None:
    """git 이 무시하는 파일은 빼고 새 파일은 센다. 맨 위가 아닌 tests 폴더는 지금처럼 센다."""
    assert scan_long_functions(10, {"tests"}, {".git"}) == {"pkg/tests/new.py::f": 21, "tracked.py::f": 21}


@pytest.mark.parametrize("broken", ["missing", "failed"])
def test_git_failure_counts_every_file(
    small_repo: Path, monkeypatch: pytest.MonkeyPatch, broken: str
) -> None:
    """git 이 없거나 실패하면 조용히 넘어가지 않고 폴더를 직접 훑어 전부 센다."""

    def fake_run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        if broken == "missing":
            raise FileNotFoundError("git")
        return subprocess.CompletedProcess(args, 128, b"", b"fatal")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert set(scan_long_functions(10, {"tests"}, {".git"})) == {
        "tracked.py::f", "local_big.py::f", "pkg/tests/new.py::f"
    }
