"""pre_push_smoke 기본 길 — 바뀐 파일 이름이 나오는 시험만 고른다.

설계서: docs/specs/2026-12-09-push-queue-lean-smoke_SPEC.md §2.

출력 규약(stdout, 줄 단위):
  - `#` 로 시작하는 줄 = 사람이 읽는 설명(무엇을 왜 골랐는지).
  - exit 0 : `#` 아닌 줄이 시험 파일 경로(한 줄에 하나). 이것만 pytest 에 넘긴다.
  - exit 1 : `FULL: <이유>` 한 줄 = 전체 시험으로 되돌아간다(도구 · git 실패 포함).
  - `--json` 이면 같은 내용을 JSON 한 덩어리로 낸다(exit 코드는 같다).

고르는 규칙(바뀐 파일 = `git diff <ref>...HEAD` + 아직 커밋 안 한 변경 + 새 파일):
  - 늘 넣는다: tests/performance · 저장소를 훑는 시험(rglob · os.walk · ls-files · glob( 따위, tests/harness 밖).
  - tests/harness 는 하네스(.claude/ · tools/harness/ · tests/harness/ · scripts/ops/ · docs/harness/ · CLAUDE.md ·
    AGENTS.md · .mcp.json)를 건드린 푸시에서만 전부, 그 밖에는 머리에 `# smoke-select: repo-guard` 를 단 파일만.
  - 바뀐 시험 파일 자신. 바뀐 .py 소스는 모듈 이름이 글자로 나오는 시험(흔한 이름은 점 경로와 함께).
  - 템플릿 · JS · CSS 따위는 파일 이름이 나오는 시험. 템플릿은 그것을 부르는 .py 소스의 이름도 한 번 더 보고,
    부분 템플릿(`_x.html`)은 넣어 쓰는 부모 템플릿 이름도 한 단계 더 본다. 그래도 0건이면 전체로.
  - toml · ini · cfg · .env.example · perf_budgets.json · tests/ 아래 시험이 아닌 파일은 넓게 닿는 파일 = 전체로.
  - 문서(.md · docs/ 아래)는 doc-guard 표지(`# smoke-select: doc-guard`)를 단 시험은 늘, 나머지는 문서 이름 · 경로 ·
    상위 폴더 경로가 시험의 코드 문자열(설명 글 · 주석 뺌)에 나올 때만(smoke_docs_only.py). tests/harness 는 표지 단 것만.
    docs/harness 의 .md 는 하네스를 건드린 푸시다. 문서만 바뀐 푸시는 성능 · 저장소 훑는 시험을 붙이지 않는다.
    tests/visual 은 templates/ · static/ 이 바뀌었을 때만.
  - 시험 목록은 손으로 적지 않는다 — 매번 tests/ 소스에서 찾는다(2026-09-22 교훈).
푸시 뒤 CI 는 여전히 전체를 돈다.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DURATIONS_FILE = "tests/ci_shard_durations.json"

MAX_CHANGED_FILES = 60
MAX_SELECTED_RATIO = 0.60
MAX_COMMAND_CHARS = 30000
DEFAULT_TEST_SECONDS = 0.5  # 걸린 초 표에 없는 시험 파일(표 중앙값 약 0.3초)
WORKERS_FOR_ESTIMATE = 8  # pre_push_smoke 기본 일꾼 수
STARTUP_SECONDS = 20  # pytest 시작 · 수집에 드는 대략의 시간

# 넓게 닿는 파일 — 이것이 바뀌면 이름 맞추기로는 못 믿는다.
BROAD_PATTERNS = [
    (re.compile(r"^(models|app|run)\.py$"), "루트 models.py · app.py · run.py"),
    (re.compile(r"(^|/)conftest\.py$"), "conftest.py"),
    (re.compile(r"^foms/platform/"), "foms/platform"),
    (re.compile(r"^migrations/"), "migrations"),
    (re.compile(r"^requirements[^/]*\.txt$"), "requirements"),
    (re.compile(r"^(pyproject\.toml|pytest\.ini|setup\.cfg)$"), "pytest · 프로젝트 설정"),
    (re.compile(r"\.(toml|ini|cfg)$"), "설정 파일(toml · ini · cfg)"),
    (re.compile(r"(^|/)\.env\.example$"), ".env.example"),
    (re.compile(r"(^|/)perf_budgets\.json$"), "perf_budgets.json"),
    (re.compile(r"^tests/(?!(?:.*/)?test_[^/]*\.py$)"), "tests/ 아래 시험이 아닌 파일(fixtures · 도우미 · json)"),
    (re.compile(r"^Dockerfile"), "Dockerfile"),
    (re.compile(r"^\.github/"), ".github"),
    (re.compile(r"^scripts/ops/pre_push_smoke\.ps1$"), "pre_push_smoke.ps1"),
    (re.compile(r"^tools/harness/smoke_select\.py$"), "smoke_select.py"),
]

# 이름만으로는 어느 모듈인지 모르는 흔한 이름 — 점 경로(foms.x.y)가 함께 나와야 고른다.
COMMON_STEMS = {
    "__init__", "__main__", "models", "utils", "util", "constants", "views", "routes", "route", "service",
    "services", "helpers", "helper", "common", "base", "config", "api", "core", "types", "schemas", "schema",
    "tasks", "handlers", "handler", "main", "index", "forms", "errors", "exceptions", "registry", "policy",
    "queries", "repository", "repo", "validators", "serializers", "mixins", "settings", "app", "db", "i18n",
    "state", "store", "client", "session", "auth", "cache", "logger", "log", "test", "tests",
}

# 저장소를 훑는 시험 — 소스에 이런 글자가 있으면 어느 파일이 바뀌어도 매번 돌린다.
REPO_SCAN = re.compile(r"rglob|os\.walk|ls-files|glob\(|iterdir|scandir|listdir|git grep")
ALWAYS_DIRS = ("tests/performance/",)
# 하네스 시험은 하네스를 건드린 푸시에서만 전부 돈다(2026-12-20, docs/specs/2026-12-20-push-smoke-harness-on-demand_SPEC.md).
# 그 밖의 푸시에서는 실제 저장소를 읽고 판정하는 파일(머리에 REPO_GUARD_TAG 를 단 것)만 돈다. 나머지는 CI harness-ci 가 돈다.
HARNESS_TESTS_DIR = "tests/harness/"
HARNESS_TRIGGERS = (".claude/", "tools/harness/", "tests/harness/", "scripts/ops/", ".github/", "docs/harness/")
HARNESS_TRIGGER_FILES = {"CLAUDE.md", "AGENTS.md", ".mcp.json"}
# 표지는 파일 맨 위 주석 줄(빈 줄 · 다른 주석 줄 사이에 차례로 여럿 가능)일 때만 센다 — 설명 글 · 문자열 속 글자는 아니다.
GUARD_TAG_HEAD = r"\A(?:[ \t]*(?:#[^\n]*)?\n)*?"


def _tag_line(tag: str) -> re.Pattern[str]:
    return re.compile(GUARD_TAG_HEAD + re.escape(tag) + r"[ \t\r]*$", re.MULTILINE)


REPO_GUARD_TAG = "# smoke-select: repo-guard"
REPO_GUARD_LINE = _tag_line(REPO_GUARD_TAG)
# 문서 지킴 표지(2026-12-20, docs/specs/2026-12-20-push-smoke-doc-tests-narrow_SPEC.md): 문서가 바뀐 푸시에서 늘 돈다.
DOC_GUARD_TAG = "# smoke-select: doc-guard"
DOC_GUARD_LINE = _tag_line(DOC_GUARD_TAG)
VISUAL_DIR = "tests/visual/"
VISUAL_TRIGGERS = ("templates/", "static/")
TEMPLATE_EXTS = {".html", ".htm", ".jinja", ".jinja2", ".j2"}
SKIP_WALK_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "backups", "docs", "tests", ".claude"}
WORD = re.compile(r"\w+")


class Fallback(Exception):
    """전체 시험으로 되돌아가야 한다는 신호(메시지가 이유)."""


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


def _docs_module():
    path = Path(__file__).resolve().with_name("smoke_docs_only.py")
    spec = importlib.util.spec_from_file_location("smoke_docs_only", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_durations(root: Path) -> dict[str, float]:
    try:
        data = json.loads((root / DURATIONS_FILE).read_text(encoding="utf-8"))
        return {k: float(v) for k, v in data.get("seconds", {}).items()}
    except (OSError, ValueError, AttributeError):
        return {}


class TestPool:
    """tests/ 아래 test_*.py 전부의 글자를 한 번만 읽어 둔 것."""

    def __init__(self, root: Path):
        self.root = root
        self.texts: dict[str, str] = {}
        for path in sorted((root / "tests").rglob("test_*.py")):
            if "__pycache__" in path.parts:
                continue
            try:
                self.texts[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
        self._words: dict[str, set[str]] = {}

    def words(self, rel: str) -> set[str]:
        if rel not in self._words:
            self._words[rel] = set(WORD.findall(self.texts[rel]))
        return self._words[rel]

    def name_matchable(self) -> list[str]:
        return [p for p in self.texts if not p.startswith(VISUAL_DIR)]

    def mentioning_module(self, rel_src: str) -> set[str]:
        """바뀐 .py 소스의 모듈 이름이 글자로 나오는 시험. 흔한 이름은 점 경로(또는 슬래시 경로)도 있어야 한다."""
        parts = rel_src[:-3].split("/")
        stem = parts[-1]
        parent = parts[:-1]
        hits: set[str] = set()
        if stem not in COMMON_STEMS:
            return {p for p in self.name_matchable() if stem in self.words(p)}
        if not parent:
            return {p for p in self.name_matchable() if stem in self.words(p)}
        dotted = re.compile(r"\b" + r"\.".join(re.escape(x) for x in parent) + r"\b")
        slashed = "/".join(parent)
        for p in self.name_matchable():
            text = self.texts[p]
            if not (dotted.search(text) or slashed in text):
                continue
            if stem == "__init__" or stem in self.words(p):
                hits.add(p)
        return hits

    def mentioning_name(self, basename: str) -> set[str]:
        return {p for p in self.name_matchable() if basename in self.texts[p]}


def _sources_mentioning(root: Path, needle: str) -> list[str]:
    """tests/ 밖 .py 소스 중 needle 이 글자로 나오는 것(템플릿을 부르는 라우트 찾기)."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_WALK_DIRS]
        for name in filenames:
            if not name.endswith(".py"):
                continue
            path = Path(dirpath) / name
            try:
                if needle in path.read_text(encoding="utf-8"):
                    found.append(path.relative_to(root).as_posix())
            except (OSError, UnicodeDecodeError):
                continue
    return found


def _templates_mentioning(root: Path, basename: str) -> list[str]:
    """templates/ 아래 템플릿 중 basename 이 글자로 나오는 것(부분 템플릿을 include 하는 부모). templates/ 기준 상대 경로."""
    base_dir = root / "templates"
    found = []
    if not base_dir.is_dir():
        return found
    for path in base_dir.rglob("*"):
        if path.suffix.lower() not in TEMPLATE_EXTS or not path.is_file():
            continue
        try:
            if basename in path.read_text(encoding="utf-8"):
                found.append(path.relative_to(base_dir).as_posix())
        except (OSError, UnicodeDecodeError):
            continue
    return found


def touches_harness(paths: list[str]) -> bool:
    """바뀐 파일 가운데 하나라도 하네스(훅 · 푸시 도구 · 하네스 시험 · CI 설정 · 규칙 문서)면 True."""
    return any(p.startswith(HARNESS_TRIGGERS) or p in HARNESS_TRIGGER_FILES for p in paths)


def _is_test_file(rel: str) -> bool:
    return rel.startswith("tests/") and Path(rel).name.startswith("test_") and rel.endswith(".py")


def _doc_tests(pool: TestPool, docs, doc_paths: list[str]) -> dict[str, str]:
    """바뀐 문서가 닿는 시험: doc-guard 표지를 단 것은 늘, 나머지는 문서 이름 · 경로가 코드 문자열에 나올 때만.

    tests/harness 는 repo-guard · doc-guard 표지를 단 것만 이름 맞추기 대상이다(임시 폴더의 가짜 경로에 걸리지 않게).
    """
    tagged = {p for p in pool.name_matchable() if DOC_GUARD_LINE.search(pool.texts[p])}
    guard = {p for p in pool.name_matchable() if REPO_GUARD_LINE.search(pool.texts[p]) or p in tagged}
    eligible = [p for p in pool.name_matchable() if not p.startswith(HARNESS_TESTS_DIR) or p in guard]
    found = {t: "문서 지킴 표지(doc-guard)" for t in sorted(tagged)}
    for test, doc in docs.doc_name_matches(doc_paths, pool.texts, eligible).items():
        found.setdefault(test, f"{doc} 이름이 시험 글에 나옴")
    return found


def select(changed: list[str], root: Path = ROOT, durations: dict[str, float] | None = None) -> dict:
    """바뀐 파일 목록으로 시험을 고른다. 되돌아가야 하면 {'full': True, 'reason': ...}."""
    try:
        return _select(changed, root, durations)
    except Fallback as exc:
        return {"full": True, "reason": str(exc), "tests": []}


def _always_picks(pool: TestPool, paths: list[str]) -> list[tuple[list[str], str]]:
    """문서만 바뀐 푸시가 아닐 때 늘 넣는 시험 묶음(성능 · 하네스 · 저장소를 훑는 시험)과 까닭."""
    harness = [p for p in pool.texts if p.startswith(HARNESS_TESTS_DIR)]
    if touches_harness(paths):
        harness_pick = (harness, "하네스를 건드려서 하네스 시험 전부")
    else:
        harness_pick = ([p for p in harness if REPO_GUARD_LINE.search(pool.texts[p])], "하네스 시험은 저장소 지킴만")
    scanning = [p for p in pool.name_matchable() if not p.startswith(HARNESS_TESTS_DIR) and REPO_SCAN.search(pool.texts[p])]
    return [([p for p in pool.texts if p.startswith(ALWAYS_DIRS)], "성능 시험은 늘"), harness_pick, (scanning, "저장소를 훑는 시험은 늘")]


def _select(changed: list[str], root: Path, durations: dict[str, float] | None) -> dict:
    paths = sorted({_norm(p) for p in changed if p.strip() and not p.strip().endswith(".pyc")})
    if not paths:
        raise Fallback("바뀐 파일이 없다")
    n_changed = len(paths)
    for p in paths:
        for pattern, label in BROAD_PATTERNS:
            if pattern.search(p):
                raise Fallback(f"넓게 닿는 파일이 바뀜: {p} ({label})")
    if len(paths) > MAX_CHANGED_FILES:
        raise Fallback(f"바뀐 파일이 {len(paths)}개(> {MAX_CHANGED_FILES})")

    pool = TestPool(root)
    chosen: dict[str, str] = {}  # 시험 경로 -> 고른 까닭

    def add(tests, why: str) -> None:
        for t in tests:
            chosen.setdefault(t, why)

    docs = _docs_module()
    unmatched: list[str] = []
    unmatched_other: list[str] = []
    doc_paths = [p for p in paths if docs.is_doc_path(p) and not p.endswith(".py")]
    if doc_paths:
        for test, why in _doc_tests(pool, docs, doc_paths).items():
            chosen.setdefault(test, why)
    if docs.is_docs_only(paths):
        # 문서만 바뀐 푸시의 빠른 길(2026-11-07 · 좁히기 2026-12-20) — 문서가 닿는 시험만. 늘 넣는 것도 붙이지 않는다.
        if touches_harness(paths):  # docs/harness 의 .md 는 하네스를 건드린 푸시다
            add([p for p in pool.texts if p.startswith(HARNESS_TESTS_DIR)], "하네스를 건드려서 하네스 시험 전부")
        if not chosen:
            raise Fallback("문서가 닿는 시험을 못 찾았다")
        paths = []
    else:
        for tests, why in _always_picks(pool, paths):
            add(tests, why)
    for p in paths:
        ext = Path(p).suffix.lower()
        if _is_test_file(p):
            if p in pool.texts:
                add([p], "바뀐 시험 파일")
            continue
        if p.startswith(VISUAL_TRIGGERS):
            add([t for t in pool.texts if t.startswith(VISUAL_DIR)], "templates · static 이 바뀜")
        if ext == ".py":
            hits = pool.mentioning_module(p)
            if not hits:
                unmatched.append(p)
            add(hits, f"{p} 이름이 나옴")
            continue
        if p in doc_paths:  # 문서는 위에서 이름 · 경로로 골랐다 — 앱이 읽지 않는 시안 html 도 같다. 이름 0건이어도 전체로 안 돈다
            continue
        base = Path(p).name
        hits = set(pool.mentioning_name(base))
        add(hits, f"{base} 이름이 나옴")
        if ext in TEMPLATE_EXTS and "templates/" in p:
            rel = p.split("templates/", 1)[1]
            names = [rel]
            if base.startswith("_"):  # 부분 템플릿 — include 하는 부모 템플릿 이름으로도 한 번(한 단계만) 더 찾는다
                for parent in _templates_mentioning(root, base):
                    if parent != rel:
                        names.append(parent)
                        parent_hits = pool.mentioning_name(Path(parent).name)
                        hits |= parent_hits
                        add(parent_hits, f"{base} 를 넣는 {parent} 이름이 나옴")
            for name in names:
                for src in _sources_mentioning(root, name):
                    src_hits = pool.mentioning_module(src)
                    hits |= src_hits
                    add(src_hits, f"{name} 를 부르는 {src} 의 시험")
        if not hits and not p.startswith(VISUAL_DIR):
            unmatched_other.append(p)
    if unmatched:
        raise Fallback("어떤 시험에도 이름이 안 나오는 파이썬 소스: " + ", ".join(unmatched[:5]) + (" 외" if len(unmatched) > 5 else ""))

    if unmatched_other:
        raise Fallback("어떤 시험에도 이름이 안 나오는 파일: " + ", ".join(unmatched_other[:5]) + (" 외" if len(unmatched_other) > 5 else ""))

    secs = durations if durations is not None else load_durations(root)
    total = sum(secs.get(t, DEFAULT_TEST_SECONDS) for t in pool.texts)
    picked = sorted(chosen)
    picked_secs = sum(secs.get(t, DEFAULT_TEST_SECONDS) for t in picked)
    ratio = picked_secs / total if total else 1.0
    if ratio > MAX_SELECTED_RATIO:
        raise Fallback(f"고른 시험이 전체의 {ratio:.0%}(> {MAX_SELECTED_RATIO:.0%}) — 걸린 초 합 {picked_secs:.0f}/{total:.0f}")
    if len(" ".join(picked)) > MAX_COMMAND_CHARS:
        raise Fallback(f"출력 명령 줄이 {MAX_COMMAND_CHARS}자 초과")
    reasons: dict[str, int] = {}
    for why in chosen.values():
        key = why if why.startswith(("하네스", "성능", "저장소를", "바뀐 시험", "문서")) else "바뀐 파일 이름이 나옴"
        reasons[key] = reasons.get(key, 0) + 1
    return {
        "full": False, "reason": "", "tests": picked, "changed": n_changed, "pool": len(pool.texts),
        "cpu_seconds": round(picked_secs, 1), "total_seconds": round(total, 1), "ratio": round(ratio, 3),
        "est_wall_seconds": round(picked_secs / WORKERS_FOR_ESTIMATE + STARTUP_SECONDS),
        "why": reasons, "whys": chosen,
    }


def summary_line(res: dict) -> str:
    why = " · ".join(f"{k} {v}" for k, v in res["why"].items())
    return (f"# 바뀐 파일 {res['changed']}개 → 시험 {len(res['tests'])}/{res['pool']}개 고름 "
            f"(걸린 초 합 {res['cpu_seconds']:.0f}/{res['total_seconds']:.0f} = {res['ratio']:.0%}, 예상 약 {res['est_wall_seconds']}초) · {why}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--since-ref", default="origin/deploy")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--paths", nargs="*", help="git 대신 바뀐 파일 목록을 직접 준다(시험 · 계측용)")
    args = parser.parse_args(argv)
    changed = args.paths if args.paths is not None else changed_paths(args.since_ref)
    if changed is None:
        res = {"full": True, "reason": "git 으로 바뀐 파일을 못 얻었다", "tests": []}
    else:
        try:
            res = select(changed)
        except Exception as exc:  # 도구 실패는 전체로 — 이유를 밝히고 넘어간다
            res = {"full": True, "reason": f"smoke_select 오류: {type(exc).__name__}: {exc}", "tests": []}
    if args.json:
        out = {k: v for k, v in res.items() if k != "whys"}
        sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    elif res["full"]:
        sys.stdout.write(f"FULL: {res['reason']}\n")
    else:
        sys.stdout.write(summary_line(res) + "\n" + "\n".join(res["tests"]) + "\n")
    return 1 if res["full"] else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
