"""smoke_select 가 쓰는 글자 색인 — 바뀐 파일에 닿는 소스(SourceIndex)와 시험(TestPool)을 찾는다.

설계서: docs/specs/2026-12-22-push-faster_SPEC.md §2.2 · docs/specs/2026-12-23-push-faster-2_SPEC.md §3.1.

예전에는 바뀐 파일의 이름이 어느 시험에도 안 나오면 시험을 전부 돌렸다. 그런 파일도 그것을 쓰는 소스에는 대개 시험이
있다. 그래서 쓰는 소스를 세 단계까지 따라 올라가(`climb`) 그 소스의 시험을 고른다. 모듈 이름은 안 적고 화면 주소만
부르는 시험도 많아서, 라우트 파일은 그 주소(`addresses`)로도 시험을 찾는다.

파일은 처음 필요할 때 한 번만 읽는다. 이름이 바로 나오는 흔한 푸시에서는 소스를 하나도 읽지 않는다.
어떤 파일에 어떤 규칙을 쓸지는 smoke_select.py 가 정하고, 여기는 찾기만 한다.
"""
from __future__ import annotations

import os
import re
from collections.abc import Callable, Iterable, Mapping
from functools import cached_property
from pathlib import Path
from typing import NamedTuple

CLIMB_LEVELS = 3
TEMPLATE_EXTS = {".html", ".htm", ".jinja", ".jinja2", ".j2"}
WEB_EXTS = TEMPLATE_EXTS | {".js", ".mjs", ".css"}
# 파이썬 도구를 부르는 자리(CI 설정 · 훅 설정 · 푸시 스크립트). 도구 이름은 여기에만 적혀 있는 일이 많다.
CONFIG_EXTS = {".ps1", ".sh", ".json", ".yml", ".yaml"}
# worktrees 는 .claude 아래 다른 창의 작업 폴더다.
SKIP_WALK_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "backups", "docs", "tests", "worktrees"}

# 이름만으로는 어느 모듈인지 모르는 흔한 이름 — 폴더 경로(foms.x · foms/x)가 함께 나와야 센다.
COMMON_STEMS = {
    "__init__", "__main__", "models", "utils", "util", "constants", "views", "routes", "route", "service",
    "services", "helpers", "helper", "common", "base", "config", "api", "core", "types", "schemas", "schema",
    "tasks", "handlers", "handler", "main", "index", "forms", "errors", "exceptions", "registry", "policy",
    "queries", "repository", "repo", "validators", "serializers", "mixins", "settings", "app", "db", "i18n",
    "state", "store", "client", "session", "auth", "cache", "logger", "log", "test", "tests",
}
# 위 표에 없어도 이만큼 넘게 나오면 흔한 낱말로 본다(status · orders · view · dashboard 따위). 표를 손으로 늘리지 않으려는 것.
EVERYDAY_MIN = 40
EVERYDAY_SHARE = 0.05

RELATIVE_IMPORT = re.compile(r"^\s*from\s+\.", re.MULTILINE)
# 주소는 "글자" · f"글자" · 상수 이름(_PREFIX) · 상수 + "글자" 네 꼴로 적힌다.
ROUTE = re.compile(
    r"@(?P<blueprint>\w+)\.(?:route|get|post|put|delete|patch)\(\s*"
    r"(?:(?P<name>[A-Za-z_]\w*)(?![\w\"'.(])\s*(?:\+\s*(?=f?[\"']))?)?(?:(?P<f>f?)(?P<quote>[\"'])(?P<path>.*?)(?P=quote))?"
)
BLUEPRINT = re.compile(r"^(\w+)\s*(?::\s*\w+\s*)?=\s*Blueprint\(([^()]*)", re.MULTILINE)
URL_PREFIX = re.compile(r"url_prefix\s*=\s*([\"'])(.*?)\1")
PATH_CONSTANT = re.compile(r"^(\w+)\s*(?::[^=\n]+)?=\s*([\"'])(/[^\"'\n]*)\2", re.MULTILINE)
# 시험 글 속 주소의 앞 · 변수 자리 · 끝. 앞은 다른 주소의 꼬리(/api/orders 의 /orders)가 아니어야 하고, f"{base}/x" 는 받는다.
URL_START = r"(?:^|[^\w/}>)]|[\"'`]\$?\{[^{}]*\}|localhost|:\d+)"
URL_NUMBER = r"(?:\$?\{[^{}]*\}|\d+|%[sd]|<[^<>]*>)"
URL_ANYTHING = r"(?:\$?\{[^{}]*\}|[^/\"'`\s?{}]+)"
URL_END = r"(?=[\"'`?#\s\\]|$)"

VISUAL_DIR = "tests/visual/"
BARE_IMPORT_TOPS = {"tools", "scripts", ".claude"}
# 시안 비교 도구(tools/qa)를 시험하는 파일은 이 줄로 가린다.
QA_TOOL_IMPORT = re.compile(r"^(?:from|import) tools\.qa\b", re.MULTILINE)
HELPER_EXTS = {".py", ".js", ".mjs", ".json"}
# 시험 파일에서 이름을 빌려 오는 줄(`from tests.domains.test_x import HOME` · `from tests.domains import test_x`)
TEST_IMPORT_LINE = re.compile(r"^[ \t]*(?:from|import)[ \t].*\btest_\w.*$", re.MULTILINE)
TEST_NAME = re.compile(r"\btest_\w+")


class Address(NamedTuple):
    """라우트 하나의 주소. pieces 는 `<변수>` 를 뺀 글자 조각(정규식보다 싼 거름)."""

    pieces: tuple[str, ...]
    pattern: re.Pattern[str]

    def called_in(self, text: str) -> bool:
        return all(piece in text for piece in self.pieces) and self.pattern.search(text) is not None


def naming_module(rel: str, texts: Mapping[str, str], among: Iterable[str]) -> set[str]:
    """among 가운데 파이썬 소스 rel 의 모듈 이름을 낱말로 적은 파일.

    흔한 이름이면 폴더 경로도 적은 것만, 한 낱말 이름(undo · parcel)이면 폴더 경로나 파일 이름(undo.py)을 적은 것만.
    정규식은 느리니 그 글자가 아예 없는 파일은 먼저 거른다.
    """
    *parent, stem = rel[: -len(".py")].split("/")
    among = [r for r in among if r != rel]
    word = re.compile(rf"\b{re.escape(stem)}\b")
    hits = among if stem == "__init__" else [r for r in among if stem in texts[r] and word.search(texts[r])]
    everyday = stem in COMMON_STEMS or len(hits) > max(EVERYDAY_MIN, len(among) * EVERYDAY_SHARE)
    if not parent or ("_" in stem and not everyday):
        return set(hits)
    file_name = None if everyday else re.compile(rf"(?<![\w-]){re.escape(stem)}\.py\b")
    folder, package = "/".join(parent), ".".join(parent)
    dotted = re.compile(rf"\b{re.escape(package)}\b")
    # 도구 · 훅은 폴더 이름 없이 부른다(`import edits` · `from paths import x`)
    bare = re.compile(rf"^[ \t]*(?:from {re.escape(stem)} import|import {re.escape(stem)})\b", re.MULTILINE)
    bare_import = bare if parent[0] in BARE_IMPORT_TOPS else None
    return {
        r for r in hits
        if (bare_import and bare_import.search(texts[r])) or folder in texts[r] or (package in texts[r] and dotted.search(texts[r])) or (r.rpartition("/")[0] == folder and RELATIVE_IMPORT.search(texts[r]))
        or (file_name and f"{stem}.py" in texts[r] and file_name.search(texts[r]))
    }


def _word_start(text: str) -> re.Pattern[str]:
    """text 가 낱말 첫머리에서 시작하는 자리 — `undo.js` 를 `sheet-undo.js` 에서 찾지 않는다."""
    return re.compile(rf"(?<![\w-]){re.escape(text)}")


def _address(full: str) -> Address | None:
    """`/api/orders/<int:order_id>/as` 를 시험 글에서 찾을 꼴로. 글자가 거의 없는 주소(`/`)는 못 가려서 None."""
    parts = re.split(r"(<[^<>]*>)", full)
    pieces = tuple(p for p in parts if p and not p.startswith("<"))
    if "{" in full or not re.search(r"[A-Za-z]{3}", "".join(pieces)):
        return None
    body = "".join(
        re.escape(p) if not p.startswith("<") else URL_NUMBER if p.startswith("<int:") else URL_ANYTHING
        for p in parts if p
    )
    return Address(pieces, re.compile(URL_START + body + URL_END, re.MULTILINE))


def _blueprint_prefixes(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for name, args in BLUEPRINT.findall(text):
        prefix = URL_PREFIX.search(args)
        found[name] = prefix.group(2) if prefix else ""
    return found


class SourceIndex:
    """tests/ · docs/ 밖 소스의 글자. 종류(파이썬 · 화면 파일)마다 처음 물어볼 때 한 번만 읽는다."""

    def __init__(self, root: Path, before: Callable[[str], str] = lambda rel: ""):
        """before = 바뀐 파일의 바꾸기 전 글을 주는 함수(지운 라우트 파일의 주소를 읽는 데 쓴다)."""
        self.root = root
        self.before = before
        self._found_users: dict[str, list[str]] = {}

    def _read(self, exts: set[str]) -> dict[str, str]:
        found: dict[str, str] = {}
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_WALK_DIRS]
            for name in filenames:
                if os.path.splitext(name)[1].lower() not in exts:
                    continue
                path = Path(dirpath) / name
                try:
                    found[path.relative_to(self.root).as_posix()] = path.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
        return found

    @cached_property
    def py(self) -> dict[str, str]:
        return self._read({".py"})

    @cached_property
    def web(self) -> dict[str, str]:
        return self._read(WEB_EXTS)

    @cached_property
    def config(self) -> dict[str, str]:
        return self._read(CONFIG_EXTS)

    @cached_property
    def prefixes(self) -> dict[str, str]:
        """블루프린트 변수 이름 → url_prefix. 이름은 저장소에서 하나뿐이다(2026-12-22 실측 131개, 겹침 0)."""
        found: dict[str, str] = {}
        for text in self.py.values():
            found.update(_blueprint_prefixes(text))
        return found

    def users(self, rel: str) -> list[str]:
        """rel 의 이름을 적은 소스. 파이썬은 파이썬에서, 템플릿 · 정적 파일은 파이썬과 화면 파일에서, 둘 다 설정 파일에서도 찾는다."""
        if rel not in self._found_users:  # 바뀐 파일 여럿이 같은 소스를 거쳐 올라간다
            self._found_users[rel] = self._find_users(rel)
        return self._found_users[rel]

    def _find_users(self, rel: str) -> list[str]:
        base = rel.rpartition("/")[2]
        name = _word_start(rel if Path(base).stem in COMMON_STEMS else base)
        configs = {r for r, text in self.config.items() if r != rel and base in text and name.search(text)}
        if rel.endswith(".py"):
            return sorted(naming_module(rel, self.py, self.py) | configs)
        needle = rel.split("templates/", 1)[1] if "templates/" in rel else rel.rpartition("/")[2]
        return sorted(configs | {r for texts in (self.py, self.web) for r, text in texts.items() if r != rel and needle in text})

    def py_naming(self, needle: str) -> list[str]:
        """needle 을 글자로 적은 파이썬 소스(템플릿을 부르는 라우트)."""
        return sorted(r for r, text in self.py.items() if needle in text)

    def including_templates(self, basename: str) -> list[str]:
        """basename 을 적은 템플릿(부분 템플릿을 넣어 쓰는 부모)."""
        return sorted(r for r, t in self.web.items() if r.startswith("templates/") and Path(r).suffix.lower() in TEMPLATE_EXTS and basename in t)

    def climb(self, rel: str, direct: Callable[[str], set[str]], levels: int = CLIMB_LEVELS) -> dict[str, str]:
        """rel 을 쓰는 소스를 따라 올라가며 찾은 시험 → 거쳐 온 소스. 시험이 나온 소스에서 그 갈래는 멈춘다."""
        found: dict[str, str] = {}
        seen, level = {rel}, [rel]
        for _ in range(levels):
            upper: list[str] = []
            for source in level:
                for user in self.users(source):
                    if user in seen:
                        continue
                    seen.add(user)
                    tests = direct(user)
                    for test in tests:
                        found.setdefault(test, user)
                    if not tests:
                        upper.append(user)
            level = upper
        return found

    def has_routes(self, rel: str) -> bool:
        return ROUTE.search(self._text(rel)) is not None

    def gone_addresses(self, rel: str) -> list[Address]:
        """바꾸기 전에는 있었는데 지금 그 파일에 없는 주소. 파일을 지우거나 옮기거나 주소를 바꾸면 그 시험이 걸린다."""
        now = {address.pattern.pattern for address in self.addresses(rel)}
        return [address for address in self._addresses_in(self.before(rel)) if address.pattern.pattern not in now]

    def _text(self, rel: str) -> str:
        if "py" in self.__dict__:
            return self.py.get(rel, "")
        try:
            return (self.root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):  # 지운 파일 따위
            return ""

    def addresses(self, rel: str) -> list[Address]:
        """라우트 파일 rel 이 정한 화면 주소(블루프린트 앞머리까지). 라우트가 없으면 소스를 읽지 않고 빈 목록."""
        return self._addresses_in(self._text(rel))

    def _addresses_in(self, text: str) -> list[Address]:
        routes = list(ROUTE.finditer(text))
        if not routes:
            return []
        prefixes = {**self.prefixes, **_blueprint_prefixes(text)}
        constants = {name: value for name, _, value in PATH_CONSTANT.findall(text)}
        found: dict[str, Address] = {}
        for route in routes:
            path = route["path"] or ""
            if route["f"]:
                path = re.sub(r"\{(\w+)\}", lambda m: constants.get(m.group(1), m.group(0)), path)
            if route["name"]:  # 다른 파일의 상수면 못 풀어 `{이름}` 으로 남고, _address 가 버린다
                path = constants.get(route["name"], "{%s}" % route["name"]) + path
            full = prefixes.get(route["blueprint"], "") + path
            address = _address(full)
            if address:
                found[full] = address
        return list(found.values())


def is_test_file(rel: str) -> bool:
    return rel.startswith("tests/") and Path(rel).name.startswith("test_") and rel.endswith(".py")


def _read_texts(root: Path, paths: Iterable[Path]) -> dict[str, str]:
    found: dict[str, str] = {}
    for path in sorted(paths):
        if "__pycache__" in path.parts:
            continue
        try:
            found[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    return found


class TestPool:
    """tests/ 아래 시험 파일(test_*.py)과 도우미(시험이 아닌 코드)의 글자를 한 번만 읽어 둔 것."""

    def __init__(self, root: Path):
        self.root = root
        self.texts = _read_texts(root, (root / "tests").rglob("test_*.py"))

    @cached_property
    def helpers(self) -> dict[str, str]:
        """시험이 아닌 파일: conftest · support · fixtures 따위."""
        files = (p for p in (self.root / "tests").rglob("*") if p.suffix.lower() in HELPER_EXTS and p.is_file())
        return _read_texts(self.root, (p for p in files if not is_test_file(p.relative_to(self.root).as_posix())))

    @cached_property
    def code(self) -> dict[str, str]:
        """소스 이름 · 화면 주소를 찾아볼 글: 이름 맞추기 시험 + 도우미 코드. conftest 는 모두가 쓰니 뺀다."""
        found = {p: self.texts[p] for p in self.name_matchable()}
        skip = (".json", "/conftest.py")
        found.update({p: text for p, text in self.helpers.items() if not p.endswith(skip) and not p.startswith(VISUAL_DIR)})
        return found

    def under(self, *folders: str) -> list[str]:
        return [p for p in self.texts if p.startswith(folders)]

    def name_matchable(self) -> list[str]:
        return [p for p in self.texts if not p.startswith(VISUAL_DIR)]

    def visual_tool_tests(self) -> set[str]:
        """tests/visual 가운데 앱 화면이 아니라 시안 비교 도구(tools/qa)를 시험하는 파일."""
        return {p for p in self.under(VISUAL_DIR) if QA_TOOL_IMPORT.search(self.texts[p])}

    def screen_tests(self) -> set[str]:
        """tests/visual 가운데 앱 화면을 시험하는 파일."""
        return set(self.under(VISUAL_DIR)) - self.visual_tool_tests()

    def mentioning_module(self, rel_src: str) -> set[str]:
        """바뀐 .py 소스의 모듈 이름을 적은 시험. 흔한 이름은 점 경로(또는 슬래시 경로)도 있어야 한다."""
        return self._tests_of(naming_module(rel_src, self.code, self.code))

    def mentioning_name(self, text: str) -> set[str]:
        """text(파일 이름 · 폴더 경로)를 낱말 첫머리에서 적은 시험."""
        start = _word_start(text)
        return self._tests_of(p for p, body in self.code.items() if text in body and start.search(body))

    def scanning_through_tools(self, scan: re.Pattern[str]) -> set[str]:
        """저장소를 훑는 도구(tools · tests 도우미)를 불러 쓰는 시험. 부르는 줄로 가려내므로 손으로 적은 목록이 없다."""
        tools = _read_texts(self.root, (self.root / "tools").rglob("*.py"))
        tools.update({p: t for p, t in self.helpers.items() if p.endswith(".py") and not p.startswith((VISUAL_DIR, "tests/harness/"))})
        tests = {p: self.texts[p] for p in self.name_matchable() if not p.startswith("tests/harness/")}
        found: set[str] = set()
        for rel, text in tools.items():
            stem = Path(rel).stem
            if stem in ("__init__", "conftest") or not scan.search(text):
                continue
            folder = re.escape(rel.rpartition("/")[0].replace("/", "."))
            called = re.compile(
                rf"(?<![\w-]){re.escape(stem)}\.py\b|\b{folder}\.{re.escape(stem)}\b"
                rf"|from\s+{folder}\s+import\s+(?:\([^)]*|[^\n(]*)\b{re.escape(stem)}\b"
            )
            found |= {p for p, body in tests.items() if p not in found and stem in body and called.search(body)}
        return found

    def calling(self, addresses: list) -> set[str]:
        """화면 주소를 부르는 시험."""
        return self._tests_of(p for p, body in self.code.items() if any(a.called_in(body) for a in addresses)) if addresses else set()

    def _tests_of(self, files: Iterable[str]) -> set[str]:
        """시험은 그대로와 거기서 이름을 빌려 쓰는 시험(한 단계), 도우미는 그것을 쓰는 시험으로."""
        found = set()
        for p in files:
            found |= {p} | self.borrowing(p) if p in self.texts else self.helper_users(p)[0]
        return found

    def borrowing(self, rel: str) -> set[str]:
        """시험 파일 rel 에서 주소 · 준비 코드를 불러다 쓰는 시험(도우미가 불러다 쓰면 그 도우미를 쓰는 시험)."""
        found = set()
        for user in self._borrowers.get(Path(rel).stem, set()) - {rel}:
            found |= {user} if user in self.texts else self.helper_users(user)[0]
        return found

    @cached_property
    def _borrowers(self) -> dict[str, set[str]]:
        found: dict[str, set[str]] = {}
        for p, text in {**self.texts, **self.helpers}.items():
            for name in {n for line in TEST_IMPORT_LINE.findall(text) for n in TEST_NAME.findall(line)}:
                if not p.startswith(VISUAL_DIR):
                    found.setdefault(name, set()).add(p)
        return found

    def helper_users(self, rel: str) -> tuple[set[str], set[str]]:
        """tests/ 도우미 rel 을 쓰는 시험(다른 도우미를 거친 것까지)과, 따라가다 만난 conftest."""
        if rel not in self._users:
            tests: set[str] = set()
            conftests: set[str] = set()
            queue, seen = [rel], {rel}
            while queue:
                cur = queue.pop()
                if cur.endswith("/conftest.py"):
                    conftests.add(cur)
                    continue
                tests |= self._naming_file(cur, self.texts)
                fresh = self._naming_file(cur, self.helpers) - seen
                queue += fresh
                seen |= fresh
            self._users[rel] = (tests, conftests)
        return self._users[rel]

    @cached_property
    def _users(self) -> dict[str, tuple[set[str], set[str]]]:
        return {}

    @staticmethod
    def _naming_file(rel: str, texts: dict[str, str]) -> set[str]:
        if rel.endswith(".py"):
            return naming_module(rel, texts, texts)
        return {p for p, text in texts.items() if p != rel and Path(rel).name in text}

    def naming_folder(self, rel: str) -> set[str]:
        """rel 이 든 폴더 경로를 적은 시험. 가까운 폴더부터 보고, 맨 위 폴더 하나(foms · static)는 거의 모두가 적으니 뺀다."""
        parts = rel.split("/")[:-1]
        for size in range(len(parts), 1, -1):
            hits = self.mentioning_name("/".join(parts[:size]))
            if hits:
                return hits
        return set()
