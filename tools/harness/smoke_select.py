"""pre_push_smoke 가 돌릴 시험을 고른다 — 바뀐 파일에 닿는 시험만, 모든 화면에 닿는 파일이면 전부.

설계서: docs/specs/2026-12-22-push-faster_SPEC.md §2.2(처음 만든 것은 docs/specs/2026-12-09-push-queue-lean-smoke_SPEC.md §2).

출력 규약(stdout, 줄 단위):
  - `#` 로 시작하는 줄 = 사람이 읽는 설명(무엇을 왜 골랐는지 · 닿는 시험을 못 찾은 파일).
  - exit 0 : `#` 아닌 줄이 시험 파일 경로(한 줄에 하나). 이것만 pytest 에 넘긴다.
  - exit 1 : `FULL: <이유>` 한 줄 = 고르지 못했다(git · 도구 실패). pre_push_smoke 가 옛 전체 길로 간다.
  - `--rule-first` : 맨 먼저 돌릴 규칙 시험(머리에 `# smoke-select: rule-first` 를 단 파일)만 한 줄에 하나씩 낸다.
  - `--json` 이면 같은 내용을 JSON 한 덩어리로 낸다(exit 코드는 같다).

고르는 규칙(바뀐 파일 = `git diff <ref>...HEAD` + 아직 커밋 안 한 변경 + 새 파일):
  - 늘 넣는다: tests/performance · 저장소를 훑는 시험(rglob · os.walk · ls-files · glob( 따위, tests/harness 밖).
  - 모든 화면에 닿는 파일(BROAD_PATTERNS)이 바뀌면 시험 전부. 하네스 시험과 시안 비교 도구 시험만 아래 규칙을 그대로 따른다.
  - tests/harness 는 하네스(.claude/ · tools/harness/ · tests/harness/ · scripts/ops/ · docs/harness/ · CLAUDE.md ·
    AGENTS.md · .mcp.json …)를 건드린 푸시에서만 전부, 그 밖에는 머리에 `# smoke-select: repo-guard` 를 단 파일만.
    docs/harness/foms_*.json 은 앱이 읽는 허용 목록이라 소스로 본다.
  - 바뀐 시험 파일과, 거기서 이름을 빌려 쓰는 시험(`from tests.domains.test_x import HOME` 따위, 한 단계).
  - 소스 · 템플릿 · 정적 파일은 차례로 찾는다.
    ① 이름이 글자로 나오는 시험(흔한 이름은 폴더 경로도 함께 적은 것만). 라우트 파일이면 그 화면 주소를 부르는 시험과
       모든 주소를 훑는 시험(iter_rules)도. 템플릿은 그것을 부르는 소스와, 부분 템플릿(`_x.html`)을 넣는 부모의 시험도.
       이름이나 주소가 tests/ 도우미 · 다른 시험 파일에 적혀 있으면 그것을 불러 쓰는 시험도 닿는 것으로 친다.
    ② 하나도 없으면 그 파일을 쓰는 소스를 세 단계까지 따라 올라가 그 소스의 시험(smoke_index.py).
    ③ 그래도 없으면 폴더 경로를 적은 시험(파이썬은 마이그레이션만). ④ 그래도 없으면 `#` 줄로 알리고 넘어간다.
  - tests/ 아래 도우미(시험이 아닌 파일)는 그것을 쓰는 시험. 다른 도우미를 거쳐 쓰는 것까지. 하위 conftest 는 그 폴더 전부.
  - 문서(.md · docs/ 아래)는 doc-guard 표지(`# smoke-select: doc-guard`)를 단 시험은 늘, 나머지는 문서 이름 · 경로 ·
    상위 폴더 경로가 시험의 코드 문자열(설명 글 · 주석 뺌)에 나올 때만(smoke_docs_only.py). tests/harness 는 표지 단 것만.
    docs/harness 의 .md 는 하네스를 건드린 푸시다. 문서만 바뀐 푸시는 성능 · 저장소 훑는 시험을 붙이지 않는다.
  - tests/visual 은 templates/ · static/ 이 바뀌었을 때만. 그 가운데 시안 비교 도구(tools/qa)를 시험하는 파일
    (`from tools.qa …` 로 부르는 것)은 tools/qa 나 그 시험이 바뀌었을 때만.
  - 시험 목록은 손으로 적지 않는다 — 매번 tests/ 소스에서 찾는다(2026-09-22 교훈).
푸시 뒤 CI 는 여전히 전체를 돈다.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _sibling(name: str):
    """옆 파일을 경로로 부른다 — 시험이 이 파일을 경로로 불러도(sys.path 에 이 폴더가 없어도) 돌게."""
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().with_name(f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_index = _sibling("smoke_index")
TestPool, SourceIndex, VISUAL_DIR = _index.TestPool, _index.SourceIndex, _index.VISUAL_DIR

DURATIONS_FILE = "tests/ci_shard_durations.json"
WORKERS_FOR_ESTIMATE = 8  # pre_push_smoke 기본 일꾼 수
STARTUP_SECONDS = 20  # pytest 시작 · 수집에 드는 대략의 시간
# 걸린 초 표(리눅스 CI 에서 잰 것)에 없는 시험 파일의 어림값. 표에는 tests/visual · tests/harness 가 아예 없다.
# 2026-12-22 에 2,266개 파일을 이 PC 에서 돌려 잰 평균을 PC_SLOWDOWN 으로 나눈 값이다.
DEFAULT_TEST_SECONDS = 1.0
DEFAULT_FOLDER_SECONDS = {"tests/harness/": 13.0}
PC_SLOWDOWN = 2.0  # 이 PC 는 표를 만든 CI 보다 이만큼 느리다

# 모든 화면에 닿는 파일 — 이것이 바뀌면 앱 시험을 전부 돌린다(하루 두 번 남짓).
BROAD_PATTERNS = [
    (re.compile(r"^(models|app|run|db)\.py$"), "앱 시작 · DB 모델"),
    (re.compile(r"^requirements[^/]*\.txt$"), "설치 목록"),
    (re.compile(r"^(pyproject\.toml|pytest\.ini|setup\.cfg)$"), "시험 설정"),
    (re.compile(r"^tests/conftest\.py$"), "모든 시험의 준비 코드"),
    # 여기 적은 셋은 이름과 쓰는 소스로 찾는다. 새 파일은 넓은 것으로 본다(app_factory 가 앱을 켤 때 붙이는 자리라서).
    (re.compile(r"^foms/platform/(?!(?:blueprints|base_url|db_lock_timeout)\.py$)"), "앱이 켜질 때 붙는 코드"),
]
BLUEPRINTS_FILE = "foms/platform/blueprints.py"
MIGRATIONS_DIR = "migrations/"

# 저장소를 훑는 시험 — 소스에 이런 글자가 있으면 어느 파일이 바뀌어도 매번 돌린다.
# repo_pin_scan_sources 는 저장소를 대신 훑어 주는 tests/support 도우미다.
REPO_SCAN = re.compile(r"rglob|os\.walk|ls-files|glob\(|iterdir|scandir|listdir|git grep|repo_pin_scan_sources")
ALWAYS_DIRS = ("tests/performance/",)
# 하네스 시험은 하네스를 건드린 푸시에서만 전부 돈다(2026-12-20, docs/specs/2026-12-20-push-smoke-harness-on-demand_SPEC.md).
# 그 밖의 푸시에서는 실제 저장소를 읽고 판정하는 파일(머리에 REPO_GUARD_TAG 를 단 것)만 돈다. 나머지는 CI harness-ci 가 돈다.
HARNESS_TESTS_DIR = "tests/harness/"
HARNESS_TRIGGERS = (".claude/", "tools/harness/", "tests/harness/", "scripts/ops/", ".github/", "docs/harness/")
HARNESS_TRIGGER_FILES = {"CLAUDE.md", "AGENTS.md", ".mcp.json", "tests/conftest.py", "pyproject.toml", "pytest.ini", "setup.cfg"}
HARNESS_TRIGGER_PATTERN = re.compile(r"^requirements[^/]*\.txt$")
# docs/harness 에 있어도 앱이 읽는 허용 목록이다(쓰기 문지기 목록 따위). 하네스도 문서도 아니고 소스로 본다.
APP_LISTS = re.compile(r"^docs/harness/foms_\w+\.json$")
# 표지는 파일 맨 위 주석 줄(빈 줄 · 다른 주석 줄 사이에 차례로 여럿 가능)일 때만 센다 — 설명 글 · 문자열 속 글자는 아니다.
GUARD_TAG_HEAD = r"\A(?:[ \t]*(?:#[^\n]*)?\n)*?"


def _tag_line(tag: str) -> re.Pattern[str]:
    return re.compile(GUARD_TAG_HEAD + re.escape(tag) + r"[ \t\r]*$", re.MULTILINE)


REPO_GUARD_TAG = "# smoke-select: repo-guard"
REPO_GUARD_LINE = _tag_line(REPO_GUARD_TAG)
# 문서 지킴 표지(2026-12-20, docs/specs/2026-12-20-push-smoke-doc-tests-narrow_SPEC.md): 문서가 바뀐 푸시에서 늘 돈다.
DOC_GUARD_TAG = "# smoke-select: doc-guard"
DOC_GUARD_LINE = _tag_line(DOC_GUARD_TAG)
# 규칙 먼저 표지(2026-12-22): 푸시마다 다른 단계보다 먼저 `--noconftest` 로 돌린다. conftest 없이 도는 시험에만 단다.
RULE_FIRST_TAG = "# smoke-select: rule-first"
RULE_FIRST_LINE = _tag_line(RULE_FIRST_TAG)
TAG_HEAD_CHARS = 2000

VISUAL_TRIGGERS = ("templates/", "static/")
# 시안 비교 도구 시험(2026-12-22): tests/visual 에 있지만 앱 화면이 아니라 tools/qa 를 시험한다. 브라우저를 띄워 한 파일이
# 몇 분씩 걸리므로 도구가 바뀔 때만 고른다.
QA_TOOL_DIR = "tools/qa/"


def _norm(p: str) -> str:
    return p.strip().replace("\\", "/")


def _git_lines(args: list[str], root: Path) -> list[str] | None:
    try:
        # quotepath=off + -z : 한글 경로가 따옴표 · 8진수로 나오지 않게 NUL 로 끊어 받는다.
        proc = subprocess.run(["git", "-c", "core.quotepath=off", *args, "-z"], cwd=root, capture_output=True, text=True, encoding="utf-8")
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    return [_norm(x) for x in proc.stdout.split(chr(0)) if x.strip()]


def changed_paths(since_ref: str, root: Path = ROOT) -> list[str] | None:
    """커밋된 차이 + 커밋 안 한 변경 + 새 파일(추적 안 함). git 이 하나라도 실패하면 None."""
    committed = _git_lines(["diff", "--name-only", "--no-renames", f"{since_ref}...HEAD"], root)
    dirty = _git_lines(["diff", "--name-only", "--no-renames", "HEAD"], root)
    fresh = _git_lines(["ls-files", "--others", "--exclude-standard"], root)
    if committed is None or dirty is None or fresh is None:
        return None
    return sorted(set(committed) | set(dirty) | set(fresh))


def text_before(rel: str, since_ref: str, root: Path = ROOT) -> str:
    """바뀐 파일의 since_ref 때 글. 새 파일이거나 git 이 못 주면 빈 글."""
    proc = subprocess.run(["git", "show", f"{since_ref}:{rel}"], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.stdout if proc.returncode == 0 else ""


def load_durations(root: Path) -> dict[str, float]:
    try:
        data = json.loads((root / DURATIONS_FILE).read_text(encoding="utf-8"))
        return {k: float(v) for k, v in data.get("seconds", {}).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def touches_harness(paths: list[str]) -> bool:
    """바뀐 파일 가운데 하나라도 하네스(훅 · 푸시 도구 · 하네스 시험 · CI 설정 · 규칙 문서 · 시험 설정)면 True."""
    return any(
        (p.startswith(HARNESS_TRIGGERS) and not APP_LISTS.match(p)) or p in HARNESS_TRIGGER_FILES or HARNESS_TRIGGER_PATTERN.match(p)
        for p in paths
    )


def _broad_label(rel: str) -> str:
    return next((label for pattern, label in BROAD_PATTERNS if pattern.search(rel)), "")


def rule_first_tests(root: Path = ROOT) -> list[str]:
    """맨 먼저 돌릴 규칙 시험 — 머리만 읽어 1초 안에 찾는다."""
    found = []
    for path in sorted((root / "tests").rglob("test_*.py")):
        with path.open(encoding="utf-8", errors="replace") as fh:
            if RULE_FIRST_LINE.search(fh.read(TAG_HEAD_CHARS)):
                found.append(path.relative_to(root).as_posix())
    return found


def _doc_tests(pool: TestPool, docs, doc_paths: list[str]) -> dict[str, str]:
    """바뀐 문서가 닿는 시험: doc-guard 표지를 단 것은 늘, 나머지는 문서 이름 · 경로가 코드 문자열에 나올 때만.

    tests/harness 는 repo-guard · doc-guard 표지를 단 것만 이름 맞추기 대상이다(임시 폴더의 가짜 경로에 걸리지 않게).
    """
    tagged = {p for p in pool.name_matchable() if DOC_GUARD_LINE.search(pool.texts[p])}
    guard = {p for p in pool.name_matchable() if REPO_GUARD_LINE.search(pool.texts[p]) or p in tagged}
    eligible = [p for p in pool.name_matchable() if not p.startswith(HARNESS_TESTS_DIR) or p in guard]
    found = {t: "문서 지킴 표지(doc-guard)" for t in sorted(tagged)}
    for test, doc in docs.doc_name_matches(doc_paths, pool.texts, eligible).items():
        found.setdefault(test, f"문서 {doc} 이름이 시험 글에 나옴")
    return found


def _always_picks(pool: TestPool, paths: list[str]) -> list[tuple[list[str], str]]:
    """문서만 바뀐 푸시가 아닐 때 늘 넣는 시험 묶음(성능 · 하네스 · 저장소를 훑는 시험)과 까닭."""
    harness = pool.under(HARNESS_TESTS_DIR)
    if touches_harness(paths):
        harness_pick = (harness, "하네스를 건드려서 하네스 시험 전부")
    else:
        harness_pick = ([p for p in harness if REPO_GUARD_LINE.search(pool.texts[p])], "하네스 시험은 저장소 지킴만")
    scanning = [p for p in pool.name_matchable() if not p.startswith(HARNESS_TESTS_DIR) and REPO_SCAN.search(pool.texts[p])]
    return [(pool.under(*ALWAYS_DIRS), "성능 시험은 늘"), harness_pick, (scanning, "저장소를 훑는 시험은 늘")]


class Picker:
    """바뀐 파일을 하나씩 시험으로 바꾼다. chosen = 시험 → 고른 까닭, missing = 닿는 시험을 못 찾은 파일."""

    def __init__(self, pool: TestPool, sources, docs):
        self.pool, self.sources, self.docs = pool, sources, docs
        self.chosen: dict[str, str] = {}
        self.notes: list[str] = []
        self.missing: list[str] = []

    def add(self, tests: Iterable[str], why: str) -> bool:
        tests = list(tests)
        for test in tests:
            self.chosen.setdefault(test, why)
        return bool(tests)

    def run(self, paths: list[str]) -> None:
        doc_paths = [p for p in paths if self.docs.is_doc_path(p) and not p.endswith(".py") and not APP_LISTS.match(p)]
        if doc_paths:
            self.chosen.update(_doc_tests(self.pool, self.docs, doc_paths))
        if self.docs.is_docs_only(paths):
            # 문서만 바뀐 푸시의 빠른 길 — 문서가 닿는 시험만. docs/harness 의 .md 는 하네스를 건드린 푸시다.
            if touches_harness(paths):
                self.add(self.pool.under(HARNESS_TESTS_DIR), "하네스를 건드려서 하네스 시험 전부")
            if self.chosen:
                return
        for tests, why in _always_picks(self.pool, paths):
            self.add(tests, why)
        for p in paths:
            if p in doc_paths:  # 문서는 위에서 이름 · 경로로 골랐다 — 앱이 읽지 않는 시안 html 도 같다
                continue
            if _broad_label(p):
                self.add_everything(p)
            elif _index.is_test_file(p):
                self.add([p] if p in self.pool.texts else [], "바뀐 시험 파일")
                self.add(self.pool.borrowing(p), f"{p} 에서 이름을 빌려 씀")
            elif p.startswith("tests/"):
                self.pick_helper(p)
            else:
                self.pick_source(p)

    def add_everything(self, p: str, helper: str = "") -> None:
        """p = 모든 화면에 닿는 파일. helper = 실제로 바뀐 것이 p 가 쓰는 도우미일 때 그 도우미."""
        tools = self.pool.visual_tool_tests()
        self.add([t for t in self.pool.texts if t not in tools and not t.startswith(HARNESS_TESTS_DIR)], "모든 화면에 닿는 파일이 바뀜")
        if touches_harness([p]):
            self.add(self.pool.under(HARNESS_TESTS_DIR), "하네스를 건드려서 하네스 시험 전부")
        changed = f"{helper} — {p} 가 쓴다" if helper else p
        self.notes.append(f"모든 화면에 닿는 파일이 바뀌어 앱 시험을 전부 돈다: {changed} ({_broad_label(p)})")

    def direct(self, source: str) -> set[str]:
        """소스 하나의 시험: 이름이 나오는 것 + 라우트 파일이면 그 화면 주소를 부르는 것."""
        if source.endswith(".py"):
            return self.pool.mentioning_module(source) | self.pool.calling(self.sources.addresses(source))
        return self.pool.mentioning_name(Path(source).name)

    def pick_source(self, p: str) -> None:
        if p.startswith(VISUAL_TRIGGERS):
            self.add(self.pool.screen_tests(), "templates · static 이 바뀜")
        if p.startswith(QA_TOOL_DIR):
            self.add(self.pool.visual_tool_tests(), "시안 비교 도구(tools/qa)가 바뀜")
        found = self.add(self.direct(p), f"{p} 이름이나 주소가 나옴")
        gone = self.sources.gone_addresses(p) if p.endswith(".py") else []
        found = self.add(self.pool.calling(gone), f"{p} 에 있던 주소를 부름") or found
        if p.startswith(MIGRATIONS_DIR):  # 이름이 나와도 넣는다 — 갈래가 둘이 됐는지 보는 시험이 여기 든다
            found = self.add(self.pool.naming_folder(p), f"{p} 의 폴더 경로가 나옴") or found
        if p == BLUEPRINTS_FILE or gone or (p.endswith(".py") and self.sources.has_routes(p)):
            self.add(self.pool.mentioning_name("iter_rules"), "화면 주소가 바뀌어 모든 주소를 훑는 시험")
        if "templates/" in p and Path(p).suffix.lower() in _index.TEMPLATE_EXTS:
            found = self.pick_template_users(p) or found
        if found:
            return
        climbed = self.sources.climb(p, self.direct)
        for test, via in climbed.items():
            self.add([test], f"{p} 를 쓰는 {via} 의 시험")
        if climbed:
            return
        by_folder = self.pool.naming_folder(p) if not p.endswith(".py") else set()
        if not self.add(by_folder, f"{p} 의 폴더 경로가 나옴"):
            self.missing.append(p)

    def pick_template_users(self, p: str) -> bool:
        """템플릿을 부르는 소스의 시험. 부분 템플릿이면 그것을 넣는 부모 템플릿(한 단계)의 시험까지."""
        found = False
        names = [p.split("templates/", 1)[1]]
        base = Path(p).name
        if base.startswith("_"):
            for parent in self.sources.including_templates(base):
                if parent == p:
                    continue
                names.append(parent.split("templates/", 1)[1])
                found |= self.add(self.pool.mentioning_name(Path(parent).name), f"{base} 를 넣는 {parent} 이름이 나옴")
        for name in names:
            for src in self.sources.py_naming(name):
                found |= self.add(self.direct(src), f"{name} 를 부르는 {src} 의 시험")
        return found

    def pick_helper(self, p: str) -> None:
        """tests/ 아래 시험이 아닌 파일 — 그것을 쓰는 시험. conftest 는 그 폴더 전부."""
        tests, conftests = self.pool.helper_users(p)
        everyones = next((c for c in conftests if _broad_label(c)), "")
        if everyones:  # tests/conftest.py 가 쓰는 도우미 — 모든 시험에 닿는다
            self.add_everything(everyones, p)
            return
        found = self.add(tests, f"{p} 를 쓰는 시험")
        for conftest in conftests:
            folder = conftest[: -len("conftest.py")]
            found |= self.add(set(self.pool.under(folder)) - self.pool.visual_tool_tests(), f"{conftest} 폴더 전부")
        if not found and p.startswith(VISUAL_DIR):
            found = self.add(self.pool.screen_tests(), "화면 그림 기준이 바뀜")
        if not found and not self.add(self.pool.naming_folder(p), f"{p} 의 폴더 경로가 나옴"):
            self.missing.append(p)


def test_seconds(rel: str, secs: dict[str, float]) -> float:
    if rel in secs:
        return secs[rel]
    return next((value for folder, value in DEFAULT_FOLDER_SECONDS.items() if rel.startswith(folder)), DEFAULT_TEST_SECONDS)


def estimate_wall(tests: Iterable[str], secs: dict[str, float]) -> int:
    """이 PC 에서 걸릴 시간(초). 가장 오래 걸리는 파일 하나보다 짧게 부르지 않는다 — 한 파일은 일꾼 하나가 돈다."""
    each = [test_seconds(t, secs) * PC_SLOWDOWN for t in tests]
    return round(max(sum(each) / WORKERS_FOR_ESTIMATE, max(each, default=0.0)) + STARTUP_SECONDS)


def select(changed: list[str], root: Path = ROOT, durations: dict[str, float] | None = None, pool: TestPool | None = None, sources=None) -> dict:
    """바뀐 파일 목록으로 시험을 고른다. pool · sources 는 여러 번 고를 때 다시 읽지 않으려고 넘긴다."""
    paths = sorted({_norm(p) for p in changed if p.strip() and not p.strip().endswith(".pyc")})
    pool = pool or TestPool(root)
    picker = Picker(pool, sources or SourceIndex(root), _sibling("smoke_docs_only"))
    picker.run(paths)
    if picker.missing:
        shown = ", ".join(picker.missing[:5]) + (f" 외 {len(picker.missing) - 5}개" if len(picker.missing) > 5 else "")
        picker.notes.append(f"닿는 시험을 못 찾은 파일 {len(picker.missing)}개(푸시 뒤 CI 가 전체를 돈다): {shown}")
    secs = durations if durations is not None else load_durations(root)
    picked = sorted(picker.chosen)
    total = sum(test_seconds(t, secs) for t in pool.texts)
    picked_secs = sum(test_seconds(t, secs) for t in picked)
    reasons: dict[str, int] = {}
    for why in picker.chosen.values():
        key = why if why.startswith(("하네스", "성능", "저장소를", "바뀐 시험", "모든 화면")) else "문서가 닿음" if why.startswith("문서") else "바뀐 파일에 닿음"
        reasons[key] = reasons.get(key, 0) + 1
    return {
        "full": False, "reason": "", "tests": picked, "changed": len(paths), "pool": len(pool.texts),
        "cpu_seconds": round(picked_secs, 1), "total_seconds": round(total, 1), "ratio": round(picked_secs / total, 3) if total else 1.0,
        "est_wall_seconds": estimate_wall(picked, secs), "why": reasons, "notes": picker.notes, "whys": picker.chosen,
    }


def summary_lines(res: dict) -> list[str]:
    why = " · ".join(f"{k} {v}" for k, v in res["why"].items())
    head = (f"바뀐 파일 {res['changed']}개 → 시험 {len(res['tests'])}/{res['pool']}개 고름 "
            f"(걸린 초 합 {res['cpu_seconds']:.0f}/{res['total_seconds']:.0f} = {res['ratio']:.0%}, 예상 약 {res['est_wall_seconds']}초) · {why}")
    return [f"# {line}" for line in (head, *res["notes"])]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--since-ref", default="origin/deploy")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--rule-first", action="store_true", help="맨 먼저 돌릴 규칙 시험만 낸다")
    parser.add_argument("--paths", nargs="*", help="git 대신 바뀐 파일 목록을 직접 준다(시험 · 계측용)")
    args = parser.parse_args(argv)
    if args.rule_first:
        sys.stdout.write("".join(f"{t}\n" for t in rule_first_tests()))
        return 0
    changed = args.paths if args.paths is not None else changed_paths(args.since_ref)
    if changed is None:
        res = {"full": True, "reason": "git 으로 바뀐 파일을 못 얻었다", "tests": []}
    else:
        try:
            res = select(changed, sources=SourceIndex(ROOT, lambda rel: text_before(rel, args.since_ref)))
        except Exception as exc:  # 도구 실패는 전체로 — 이유를 밝히고 넘어간다
            res = {"full": True, "reason": f"smoke_select 오류: {type(exc).__name__}: {exc}", "tests": []}
    if args.json:
        out = {k: v for k, v in res.items() if k != "whys"}
        sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    elif res["full"]:
        sys.stdout.write(f"FULL: {res['reason']}\n")
    else:
        sys.stdout.write("\n".join([*summary_lines(res), *res["tests"]]) + "\n")
    return 1 if res["full"] else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
