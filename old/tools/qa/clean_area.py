"""새로 쓴 구역이 '깨끗하다'의 기준을 지키는지 본다.

    python -X utf8 tools/qa/clean_area.py [구역 ...]     # 안 적으면 foms/areas/ 아래 모두

보는 자리는 ``foms/areas/<구역>/`` · ``frontend/<구역>/`` · ``templates/<구역>/`` 와, 모두가 쓰는 ``foms/core/`` 다.
꼭 필요한 예외는 그 줄에 ``# noqa: 규칙 — 까닭`` 으로 적는다. 까닭이 없으면 걸린다.
글자를 찾아 막는 것(회사 이름 · ``!important`` …)과 모듈 맨 위의 빈 그릇의 규칙 이름은 ``FOMS1`` 이다. CSS 는 ``/* noqa: FOMS1 — 까닭 */`` 으로 적는다.
바깥 라이브러리가 붙이는 class 이름처럼 우리 화면에서 찾을 수 없는 이름도 그 줄에 이렇게 적으면 넘어간다.
회사마다 다른 값(회사 이름 · 전화번호 …)은 코드에 적은 것만 센다. 설명글과 주석은 화면에도 동작에도 나가지 않는다.
아직 옮기지 않은 구역의 함수가 ``foms.api`` · ``foms.web`` 에 있어 빌려 써야 하면 ``tools/qa/moves/<구역>/borrowed.json`` 에
``{"foms.api.….함수": "누가 옮기면 무엇으로 바꾸는지"}`` 로 적는다. 다 옮긴 뒤에는 이 파일이 없어야 한다.
종료 코드: 0 모두 지킴 · 1 어긴 곳이 있음 · 2 없는 구역.

여기서 보지 못해 사람이 읽어야 하는 것: 이름이 하는 일을 말하는가, 시험이 동작을 보는가, 목록 화면이 주문 문서를 통째로 읽는가.
"""
from __future__ import annotations

import argparse
import ast
import io
import json
import re
import subprocess
import sys
import tokenize
from collections import defaultdict
from itertools import accumulate
from pathlib import Path
from typing import Iterable, Iterator

from pygments.lexers import get_lexer_by_name
from pygments.token import Comment, Text

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.css_names import others_using  # noqa: E402 — 바로 실행해도 저장소의 모듈을 찾게 한 뒤에 부른다

CORE = "core"
#: 모든 구역의 화면이 함께 쓰는 조각. 규칙은 core 와 함께 본다.
SHELL = "frontend/shell"
LONGEST_FILE = {".py": 500, ".ts": 300, ".tsx": 300, ".css": 500, ".html": 300}
LONGEST_FUNCTION = 50
SAME_WORDS, SAME_LINES = 50, 5
#: 복잡도 · 들여쓰기 · 넓은 except · 빈 except · 함수 안 import · global · 주석으로 막아 둔 코드 · 안 쓰는 이름.
RUFF = ["--select", "C901,PLR1702,BLE001,S110,PLC0415,PLW0603,ERA001,F401,F841,F811", "--preview", "--isolated", "--output-format", "json",
        "--config", "lint.mccabe.max-complexity=10", "--config", "lint.pylint.max-nested-blocks=3"]
FORBIDDEN = {
    ".html": [(r"<script(?![^>]*\bsrc=)(?![^>]*application/json)", "화면 안에 적은 script"), (r"<style\b", "화면 안에 적은 style"),
              (r"\sstyle=", "style= 로 적은 모양"), (r"\son\w+=\"", "on…= 으로 적은 움직임"), (r"\?v=\d", "손으로 적은 버전 번호")],
    ".css": [(r"!important", "!important")],
    ".ts": [(r"catch\s*(?:\([^)]*\))?\s*\{\s*\}", "빈 catch"), (r"\bwindow(?:\.\w+|\[[^\]]+\])\s*=(?!=)", "window 에 매단 전역 이름"),
            (r"@ts-ignore|@ts-nocheck|:\s*any\b|\bas any\b", "타입 검사를 끈 곳"), (r"\.replaceChildren\(", "크롬 86 앞 판에 없는 함수"),
            (r"\bstructuredClone\(", "크롬 98 · 사파리 15.4 앞 판에 없는 함수"),
            (r"addEventListener\([^;]*\bsignal\b", "크롬 88 · 사파리 15 앞 판에서는 signal 로 듣기가 떼어지지 않는다")],
}
FORBIDDEN[".tsx"] = FORBIDDEN[".ts"]
#: 여러 회사가 함께 쓰게 하려고 구역 코드에만 막는 것. 회사를 정하고 거르는 일은 foms/core 가 한다.
OUR_OWN = (r"\b0\d{1,2}-\d{3,4}-\d{4}\b|\b1[568]\d\d-\d{4}\b|\b\d{3}-\d{2}-\d{5}\b|라홈|(?i:\blahom)", "회사마다 다른 값을 글자로 적었다")
ONE_COMPANY = {
    ".py": [OUR_OWN, (r"\bcompany_id\b", "구역 코드가 회사 칸을 다룬다"),
            (r"\bos\.(?:environ|getenv)\b|\bfrom os import .*(?:environ|getenv)", "회사 설정을 거치지 않고 환경변수를 읽는다"),
            (r"[\"']foms(?::|_\w*[:{])", "캐시 · 방 이름을 직접 지었다"), (r"\blru_cache\b|\bfunctools\.cache\b|^@cache\b", "모듈 전역에 자료를 담는다")],
    ".html": [OUR_OWN], ".ts": [OUR_OWN], ".tsx": [OUR_OWN],
}
ONLY_THROUGH_CORE = ("db", "redis", "rq", "flask_socketio", "boto3", "threading", "concurrent.futures", "sqlalchemy.create_engine",
                     "sqlalchemy.orm.sessionmaker", "foms.services.storage", "foms.services.jobs", "models.SystemSetting")
#: 옛 주소와 화면이 있는 자리.
OLD_SCREENS = ("foms.api.", "foms.web.")
#: 이력은 커밋 메시지에 적는다. 옛 코드에 붙어 있던 작업 번호(REV-00 · HB-S1 · P1-2 · T11 · D105 · w5-08)도 읽는 사람에게는 뜻이 없는 이력이다.
HISTORY = re.compile(r"\b20\d\d-\d\d-\d\d\b|사장님|\b(?:[A-Z]{2,}-)+(?:\d{2}|[A-Z]\d)\b|\b[A-Z]\d{1,2}-\d+\b|\bT\d{1,2}\b(?!:)|\bD\d{2,3}\b|\bw\d{1,2}-\d{2}\b")
BARE_NOQA = re.compile(r"(?:#|//|/\*)\s*noqa(?!:\s*[A-Z0-9, ]+\s+—\s*[^\s*])")
#: 화면 틀의 주석. 파이썬과 화면 코드의 주석은 낱말로 잘라서 찾는다.
TEMPLATE_NOTES = re.compile(r"\{#.*?#\}|<!--.*?-->", re.S)
EXCUSED = re.compile(r"(?:#|//|/\*)\s*noqa:\s*FOMS1\s+—\s*[^\s*]")
#: CSS 에서 이름을 쓴다고 볼 수 없는 자리. ``:not()`` 안의 이름은 화면에 없어도 규칙이 듣는다.
CSS_ASIDES = re.compile(r"/\*.*?\*/|:not\((?:[^()]|\([^()]*\))*\)", re.S)
CSS_CLASS = re.compile(r"\.(-?[A-Za-z_][\w-]*)(?=[^{};]*\{)")
#: 구역 안에서 부르는 차례. 뒤의 것이 앞의 것을 부르면 안 된다.
LAYERS = ("routes", "service", "queries", "schemas")
#: 화면 코드가 다른 화면 코드를 부르는 줄.
SCREEN_IMPORT = re.compile(r"""\bfrom\s+['"](\.[^'"]+)['"]""")


class Area:
    """구역 하나의 파일과, 그것을 어긴 곳을 찾는 일."""

    def __init__(self, root: Path, name: str) -> None:
        self.root, self.name = root, name
        folders = [root / "foms/core", root / SHELL] if name == CORE else [root / part / name for part in ("foms/areas", "frontend", "templates")]
        self.files = {f: f.read_text(encoding="utf-8") for folder in folders for f in sorted(folder.rglob("*")) if f.suffix in LONGEST_FILE}
        self.trees = {f: ast.parse(text) for f, text in self.files.items() if f.suffix == ".py"}
        self.loans = root / "tools/qa/moves" / name / "borrowed.json"
        self.borrowed: dict[str, str] = json.loads(self.loans.read_text(encoding="utf-8")) if self.loans.is_file() else {}

    def problems(self) -> Iterator[str]:
        for find in (self._ruff, self._sizes, self._words, self._globals, self._notes, self._layers, self._copies, self._unused):
            yield from find()

    def _at(self, path: Path, line: int) -> str:
        return f"{path.relative_to(self.root).as_posix()}:{line}"

    def _ruff(self) -> Iterator[str]:
        if self.trees:
            run = subprocess.run([sys.executable, "-m", "ruff", "check", *RUFF, *map(str, self.trees)],
                                 capture_output=True, encoding="utf-8", check=False)
            if run.returncode not in (0, 1):
                raise RuntimeError(run.stderr)
            for found in json.loads(run.stdout):
                yield f"{self._at(Path(found['filename']), found['location']['row'])} {found['code']} {found['message']}"

    def _sizes(self) -> Iterator[str]:
        for path, text in self.files.items():
            if (lines := text.count("\n") + 1) > LONGEST_FILE[path.suffix] + 1:
                yield f"{self._at(path, 1)} 파일이 {lines - 1}줄이다(기준 {LONGEST_FILE[path.suffix]})"
        for path, tree in self.trees.items():
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if (lines := (node.end_lineno or node.lineno) - node.lineno + 1) > LONGEST_FUNCTION:
                        yield f"{self._at(path, node.lineno)} 함수 {node.name} 이 {lines}줄이다(기준 {LONGEST_FUNCTION})"

    def _words(self) -> Iterator[str]:
        for path, text in self.files.items():
            company = ONE_COMPANY.get(path.suffix, []) if self.name != CORE else []
            lines = text.split("\n")
            said = without_notes(path.suffix, text, self.trees.get(path)) if company else text
            for shape, what in [*FORBIDDEN.get(path.suffix, []), *company]:
                where = said if (shape, what) == OUR_OWN else text
                for found in re.finditer(shape, where, re.M):
                    line = where.count("\n", 0, found.start())
                    if not EXCUSED.search(lines[line]):
                        yield f"{self._at(path, line + 1)} {what}"

    def _globals(self) -> Iterator[str]:
        """모듈 맨 위에 만들어 두고 나중에 채우는 빈 그릇. 서버 하나를 여러 회사가 쓰면 자료가 섞인다."""
        for path, tree in self.trees.items():
            lines = self.files[path].split("\n")
            for node in tree.body:
                box = self.name != CORE and isinstance(node, (ast.Assign, ast.AnnAssign)) and is_empty_box(node.value)
                if box and not EXCUSED.search(lines[node.lineno - 1]):
                    yield f"{self._at(path, node.lineno)} 모듈 전역에 자료를 담는다"

    def _notes(self) -> Iterator[str]:
        """설명글에 적힌 이력과 까닭 없는 예외."""
        for path, text in self.files.items():
            for line, note in self._notes_in(path, text):
                if HISTORY.search(note):
                    yield f"{self._at(path, line)} 설명글에 날짜 · 정한 사람 · 옛 작업 번호를 적었다"
                if BARE_NOQA.search(note):
                    yield f"{self._at(path, line)} noqa 에 규칙이나 까닭이 없다(# noqa: 규칙 — 까닭)"

    def _notes_in(self, path: Path, text: str) -> Iterator[tuple[int, str]]:
        if path in self.trees:
            for token in tokenize.generate_tokens(io.StringIO(text).readline):
                if token.type == tokenize.COMMENT:
                    yield token.start[0], token.string
            for node in ast.walk(self.trees[path]):
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    yield getattr(node, "lineno", 1), ast.get_docstring(node) or ""
        else:
            for found in re.finditer(r"/\*.*?\*/|<!--.*?-->|\{#.*?#\}|(?<![:\"'])//[^\n]*", text, re.S):
                yield text.count("\n", 0, found.start()) + 1, found[0]

    def _layers(self) -> Iterator[str]:
        unused = set(self.borrowed)
        for path, tree in self.trees.items():
            for line, module in imports(self.root, path, tree):
                if module.startswith(OLD_SCREENS) and self.borrowed.get(module):
                    unused.discard(module)
                    continue
                if wrong := self._wrong_import(path.relative_to(self.root).with_suffix("").parts, module.split(".")):
                    yield f"{self._at(path, line)} {wrong}({module})"
        yield from (f"{self._at(self.loans, 1)} 빌린다고 적었는데 쓰지 않거나 까닭이 없다({module})" for module in sorted(unused))
        mine = {SHELL, f"frontend/{self.name}"}
        for path, text in self.files.items():
            for found in SCREEN_IMPORT.finditer(text) if path.suffix == ".ts" else ():
                there = (path.parent / found[1]).resolve().relative_to(self.root.resolve()).parts
                if "/".join(there[:2]) not in mine:
                    yield f"{self._at(path, text.count(chr(10), 0, found.start()) + 1)} 다른 구역의 화면 코드를 부른다({found[1]})"

    def _wrong_import(self, here: tuple[str, ...], there: list[str]) -> str | None:
        layer = next((part for part in here[3:] if part in LAYERS), "") if self.name != CORE else ""
        if there[0] == "flask" and layer != "routes" and self.name != CORE:
            return "routes 밖에서 flask 를 부른다"
        name = ".".join(there) + "."
        if self.name != CORE and (name.startswith(tuple(f"{m}." for m in ONLY_THROUGH_CORE)) or (name == "sqlalchemy.text." and layer != "queries")):
            return "foms/core 를 거치지 않는다"
        if name.startswith(OLD_SCREENS) or (self.name == CORE and there[:2] == ["foms", "areas"]):
            return "아래 계층이 위 계층을 부른다"
        if there[:2] != ["foms", "areas"] or len(there) < 3:
            return None
        if there[2] != self.name:
            return None if there[3:4] == ["service"] else "다른 구역은 service 만 부른다"
        target = next((part for part in there[3:] if part in LAYERS), "")
        return "아래 계층이 위 계층을 부른다" if layer and target and LAYERS.index(target) < LAYERS.index(layer) else None

    def _copies(self) -> Iterator[str]:
        """낱말 50개 · 다섯 줄 넘게 똑같은 곳. 주석과 빈칸은 보지 않는다."""
        first: dict[tuple[str, ...], str] = {}
        for path, text in self.files.items():
            if path.suffix == ".html":
                continue
            words = list(code_words(path.suffix, text))
            told_until = -1
            for i in range(len(words) - SAME_WORDS + 1):
                part = words[i:i + SAME_WORDS]
                if part[-1][0] - part[0][0] + 1 < SAME_LINES:
                    continue
                key = tuple(word for _, word in part)
                where = first.setdefault(key, self._at(path, part[0][0]))
                if where != self._at(path, part[0][0]) and i > told_until:
                    yield f"{self._at(path, part[0][0])} {where} 와 같은 코드다"
                    told_until = i + SAME_WORDS

    def _unused(self) -> Iterator[str]:
        """아무 데서도 부르지 않는 함수와 CSS 이름."""
        names = [(path, node.lineno, node.name) for path, tree in self.trees.items() for node in tree.body
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not node.decorator_list]
        classes = self._css_classes()
        if not names and not classes:
            return
        seen: dict[str, int] = defaultdict(int)
        for path in (path for part in ("foms", "frontend", "templates") for path in (self.root / part).rglob("*")):
            if path.suffix in LONGEST_FILE and path.suffix != ".css":
                for word in re.findall(r"[\w-]+", path.read_text(encoding="utf-8", errors="replace")):
                    seen[word] += 1
        for path, line, name in names:
            if seen[name] < 2:
                yield f"{self._at(path, line)} 아무도 부르지 않는 {name}"
        lost = {name for _, name in classes if not seen[name]}
        # 이름을 이어 붙여 만드는 화면과 옛 스크립트까지 다시 찾는다. 오래 걸려서 못 찾은 이름이 있을 때만 한다.
        lost -= others_using(self.root, lost, set()).keys() if lost else set()
        for (path, name), line in classes.items():
            if name in lost:
                yield f"{self._at(path, line)} 쓰는 화면이 없는 .{name}"

    def _css_classes(self) -> dict[tuple[Path, str], int]:
        """CSS 파일과 그 안의 class 이름마다 처음 나온 줄. 까닭을 적은 줄은 세지 않는다."""
        found: dict[tuple[Path, str], int] = {}
        for path, text in ((path, text) for path, text in self.files.items() if path.suffix == ".css"):
            lines = text.split("\n")
            rules = blanked(text, (aside.span() for aside in CSS_ASIDES.finditer(text)))
            for name in CSS_CLASS.finditer(rules):
                line = rules.count("\n", 0, name.start())
                if not EXCUSED.search(lines[line]):
                    found.setdefault((path, name[1]), line + 1)
        return found


def is_empty_box(value: ast.expr | None) -> bool:
    """{} · [] · set() · defaultdict(list) 처럼 나중에 채우려고 만든 값인가."""
    if isinstance(value, ast.Call):
        return getattr(value.func, "id", getattr(value.func, "attr", "")) in ("dict", "list", "set", "defaultdict", "OrderedDict", "deque", "Counter")
    return (isinstance(value, ast.Dict) and not value.keys) or (isinstance(value, ast.List) and not value.elts)


def without_notes(suffix: str, text: str, tree: ast.Module | None) -> str:
    """설명글과 주석을 빈칸으로 바꾼 글. 글자 수와 줄 수는 그대로다."""
    if tree is not None:
        spans = list(_python_notes(text, tree))
    elif suffix == ".html":
        spans = [found.span() for found in TEMPLATE_NOTES.finditer(text)]
    else:
        tokens = get_lexer_by_name("typescript").get_tokens_unprocessed(text)
        spans = [(start, start + len(value)) for start, kind, value in tokens if kind in Comment]
    return blanked(text, spans)


def blanked(text: str, spans: Iterable[tuple[int, int]]) -> str:
    """``spans`` 자리를 빈칸으로 바꾼 글. 글자 수와 줄 수는 그대로다."""
    letters = list(text)
    for start, end in spans:
        letters[start:end] = (letter if letter == "\n" else " " for letter in letters[start:end])
    return "".join(letters)


def _python_notes(text: str, tree: ast.Module) -> Iterator[tuple[int, int]]:
    """주석과, 모듈 · 클래스 · 함수의 첫 줄에 적은 설명글이 차지한 자리."""
    lines = text.split("\n")
    holders = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    firsts = [node.body[0] for node in ast.walk(tree) if isinstance(node, holders) and ast.get_docstring(node) is not None]
    # ast 의 칸 번호는 바이트로, tokenize 의 칸 번호는 글자로 센다.
    docs = {(first.lineno, len(lines[first.lineno - 1].encode()[:first.col_offset].decode())) for first in firsts}
    starts = [0, *accumulate(len(line) + 1 for line in lines)]
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.COMMENT or token.start in docs:
            yield starts[token.start[0] - 1] + token.start[1], starts[token.end[0] - 1] + token.end[1]


def code_words(suffix: str, text: str) -> Iterator[tuple[int, str]]:
    """주석과 빈칸을 뺀 낱말과 그 줄 번호. import 줄은 어느 파일이나 비슷하므로 뺀다."""
    line, skip = 1, 0
    lexer = get_lexer_by_name({".py": "python", ".css": "css"}.get(suffix, "typescript"), stripnl=False)
    lines = text.splitlines()
    for kind, value in lexer.get_tokens(text):
        if line != skip and line <= len(lines) and re.match(r"(?:from|import)\b", lines[line - 1]):
            skip = line
        if value.strip() and kind not in Comment and kind not in Text and line != skip:
            yield line, value
        line += value.count("\n")


def imports(root: Path, path: Path, tree: ast.Module) -> Iterator[tuple[int, str]]:
    """이 파일이 불러오는 모듈의 온전한 이름."""
    package = path.relative_to(root).parent.parts
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from ((node.lineno, a.name) for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = [*package[: len(package) - node.level + 1]] if node.level else []
            source = ".".join([*base, *([node.module] if node.module else [])])
            yield from ((node.lineno, f"{source}.{a.name}") for a in node.names)


def circles(root: Path) -> Iterator[str]:
    """새 코드끼리 서로 물고 도는 import."""
    files = [f for part in ("foms/areas", "foms/core") for f in (root / part).rglob("*.py")]
    names = {".".join(f.relative_to(root).with_suffix("").parts).removesuffix(".__init__"): f for f in files}
    calls = {name: {next((n for n in (m, m.rpartition(".")[0]) if n in names), "") for _, m in
                    imports(root, f, ast.parse(f.read_text(encoding="utf-8")))} - {"", name} for name, f in names.items()}
    while loose := {name for name, uses in calls.items() if not uses & calls.keys()}:
        calls = {name: uses for name, uses in calls.items() if name not in loose}
    in_circle = {name for name in calls if any(name in uses for uses in calls.values())}
    if in_circle:
        yield "서로 물고 도는 import: " + ", ".join(sorted(in_circle))


def names_of(root: Path) -> list[str]:
    """검사할 구역. foms/areas/ 에 폴더가 있으면 깨끗한 구역이다."""
    areas = sorted(f.name for f in (root / "foms/areas").glob("*") if f.is_dir() and f.name != "__pycache__")
    return [CORE, *areas]


def problems(root: Path, areas: list[str]) -> list[str]:
    """어긴 곳을 모두 모은다."""
    return [*(line for name in areas for line in Area(root, name).problems()), *circles(root)]


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("areas", nargs="*")
    asked = parser.parse_args().areas
    known = names_of(ROOT)
    if unknown := set(asked) - set(known):
        print(f"없는 구역: {', '.join(sorted(unknown))} (있는 것: {', '.join(known)})")
        return 2
    found = problems(ROOT, asked or known)
    print("\n".join(found) or f"모두 지킴: {', '.join(asked or known)}")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
