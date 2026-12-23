"""한 구역의 기능 목록을 뽑는다. 새 코드로 옮길 때 빠뜨린 것이 없는지 이 목록으로 센다.

    python -X utf8 -W ignore tools/qa/feature_list.py "정산 · 완료" --out docs/plans/areas/settlement.md

- 주소: 서버에 실제로 등록된 것. 권한 장식과, 그 주소에서 닿는 DB 표 · 대기열 · 실시간 신호 · 바깥 발송을 함께 적는다.
- 뒤에서 도는 일: 대기열 작업 · 워커 · 밤 작업 · 실시간 신호 가운데 이 구역 코드에 닿는 것.
- 빌려 쓰는 곳: 이 구역의 함수를 불러다 쓰는 다른 구역 파일. 구역을 바꿔도 이 이름들은 그대로 있어야 한다.
- 화면: 다른 구역이 불러 쓰는 파일과, 템플릿 · JS 가 그리는 단추 · 입력 칸 · 링크, JS 가 듣는 움직임과 부르는 주소.
- 설정: 환경변수. DB 칸: 이 구역 코드가 이름을 부르는 칸.

이미 있는 파일에 다시 뽑으면 '새 위치'와 '확인'에 적은 글은 지키고, 새로 생긴 줄과 사라진 줄을 화면에 알린다.
종료 코드: 0 목록이 그대로 · 1 새로 생기거나 사라진 줄이 있음 · 2 구역 이름이 틀림.
못 보는 것: 실행 중에 조립하는 주소와 이름. 그래서 화면을 열어 목록과 직접 맞춰 보는 일이 따로 필요하다.
"""
from __future__ import annotations

import argparse
import ast
import inspect
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from functools import cache, cached_property
from pathlib import Path
from typing import Iterator, NamedTuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.ops.start_check import entry_points  # noqa: E402
from tools.qa.areas import AREAS, SHARED, area_of, is_product, tracked  # noqa: E402

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
#: 이 묶음을 불러오면 바깥으로 요청이 나갈 수 있다.
OUTBOUND = {"requests", "httpx", "pywebpush", "boto3", "anthropic", "openai", "google", "urllib.request", "smtplib"}
TAG = re.compile(r"<([a-z][\w-]*)\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>([^<]*)", re.S)
#: 사람이 만지는 요소. 다른 태그라도 아래 꼴이 붙어 있으면 만지는 것으로 본다.
TOUCHED = {"button", "a", "form", "input", "select", "textarea", "summary", "dialog"}
TOUCHED_MARK = re.compile(r"\brole=[\"'](?:button|tab|switch|checkbox|menuitem|link|slider)[\"']|\bon(?:click|change|input)=|\bcontenteditable\b")
JINJA = re.compile(r"\{#.*?#\}|\{%.*?%\}", re.S)
ATTRIBUTE = re.compile(r"(?<![\w-])(id|class|name|href|action|type|aria-label|title|on\w+|data-[\w-]+)(?:\s*=\s*(\"[^\"]*\"|'[^']*'))?")
JS_LINES = (
    ("듣는 움직임", re.compile(r"addEventListener\(\s*['\"]([\w:.-]+)['\"]")),
    ("누르는 자리", re.compile(r"\.(?:closest|matches)\(\s*(['\"])(.+?)\1")),
    ("부르는 주소", re.compile(r"['\"`](/(?:api|erp|orders?|admin|edit|add|p|share)[/\w$\{\}.?=&-]*)")),
    ("내보내는 신호", re.compile(r"new CustomEvent\(\s*['\"]([\w:.-]+)['\"]")),
    ("붙이는 표지", re.compile(r"(?:setAttribute\(\s*|\battr:\s*)['\"](data-[\w-]+)['\"]")),
    ("붙이는 표지", re.compile(r"\bdataset\.(\w+)\s*=(?!=)")),
    ("기억해 두는 값", re.compile(r"(?:local|session)Storage\.\w+\(\s*['\"]([^'\"]+)['\"]")),
)
#: 이런 이름의 함수를 부르면 권한을 따지는 것으로 본다.
PERMISSION = re.compile(r"^_?(?:can|may|require|ensure|check|deny|guard)_|(?:_allowed|_permission|_forbidden|_access|_admin|_manager)$")
#: 템플릿이 JS 에 넘겨주는 주소.
HANDED = re.compile(r"\b(data-[\w-]*(?:url|href|endpoint|api)[\w-]*)=\"([^\"]*)\"")
FILE_NAME = re.compile(r"[\w/.-]+\.(?:html|js|css)\b")
ENV = re.compile(r"(?:environ(?:\.get)?|getenv|env_\w+|\w*flag\w*)\s*[(\[]\s*['\"]([A-Z][A-Z0-9_]{3,})['\"]")
#: JS 가 `createElement('button')` 이나 `el('button', '모양 이름', '글')` 로 만드는 요소와, 바로 뒤에 붙이는 것.
MADE = re.compile(r"\b(?!closest|matches|query|getElements)\w+\(\s*(['\"])(button|a|form|input|select|textarea|summary|dialog|div|span|li|tr|label)\1"
                  r"(?:\s*,\s*(['\"])(.*?)\3)?(?:\s*,\s*(['\"])(.*?)\5)?")
MADE_MARK = re.compile(r"(?:\.(className|id|name|textContent)\s*=|setAttribute\(\s*['\"]([\w-]+)['\"]\s*,)\s*(?:(['\"])(.*?)\3)?")
MADE_REACH = 700


class Element(NamedTuple):
    """템플릿이나 JS 글 안에 적힌, 사람이 만지는 요소 하나."""

    tag: str
    marks: dict[str, str]
    label: str
    line: int


def elements(text: str) -> Iterator[Element]:
    """글에서 사람이 만지는 요소를 찾는다."""
    text = JINJA.sub(lambda m: "\n" * m[0].count("\n"), text)
    for found in TAG.finditer(text):
        tag, inside, label = found.groups()
        if tag in TOUCHED or TOUCHED_MARK.search(inside):
            marks = {k: (v or "").strip("\"'") for k, v in ATTRIBUTE.findall(inside)}
            yield Element(tag, marks, " ".join(label.split()), text.count("\n", 0, found.start()) + 1)


def made_elements(text: str) -> Iterator[Element]:
    """JS 가 한 줄씩 만들어 내는 요소. 다음 요소를 만들기 전까지 붙인 것을 그 요소의 것으로 본다.

    `div` 같은 칸은 역할(role)이나 data-이름이 붙은 것만 센다. 단추로 만드는 일을 다른 함수가 맡기도 한다.
    """
    found = list(MADE.finditer(text))
    for one, after in zip(found, [*(f.start() for f in found[1:]), len(text)]):
        marks = {"class": one[4] or ""}
        for prop, attribute, _quote, value in MADE_MARK.findall(text, one.end(), min(after, one.end() + MADE_REACH)):
            marks.setdefault("class" if prop == "className" else prop or attribute, value)
            marks["class"] = marks["class"] or (value if prop == "className" else "")
        if one[2] in TOUCHED or any(mark == "role" or mark.startswith("data-") for mark in marks):
            yield Element(one[2], marks, one[6] or marks.pop("textContent", ""), text.count("\n", 0, one.start()) + 1)


class Row(NamedTuple):
    """목록의 한 줄. (종류, 이름)이 같으면 같은 기능으로 본다."""

    kind: str
    name: str
    place: str
    detail: str = ""


def script_rows(path: str) -> Iterator[Row]:
    """JS 파일 하나가 듣는 움직임 · 누르는 자리 · 부르는 주소."""
    text = (ROOT / path).read_text(encoding="utf-8-sig")
    for kind, shape in JS_LINES:
        for found in shape.finditer(text):
            name = re.sub("([A-Z])", r"-\1", "data-" + found[1]).lower() if "dataset" in found[0] else found.groups()[-1]
            yield Row(f"JS {kind}", f"{Path(path).name} {name}", f"{path}:{text.count(chr(10), 0, found.start()) + 1}")


@dataclass(eq=False)
class Module:
    """파이썬 파일 하나와, 그 안의 이름이 가리키는 곳."""

    path: str
    tree: ast.Module
    functions: dict[str, ast.AST] = field(default_factory=dict)
    imports: dict[str, tuple[str, str]] = field(default_factory=dict)  # 이름 → (모듈, 그 안의 이름)

    @property
    def dotted(self) -> str:
        return self.path.removesuffix(".py").removesuffix("/__init__").replace("/", ".")


class Code:
    """제품 파이썬 전체. 함수 하나에서 닿는 함수를 이름으로 따라간다."""

    def __init__(self, files: list[str]) -> None:
        self.modules: dict[str, Module] = {}
        for path in files:
            module = Module(path, ast.parse((ROOT / path).read_text(encoding="utf-8-sig")))
            self.modules[module.dotted] = module
        for module in self.modules.values():
            self._read_names(module)

    def _read_names(self, module: Module) -> None:
        for node in module.tree.body:
            if isinstance(node, (*FUNCTIONS, ast.ClassDef)):
                module.functions[node.name] = node
        package = module.dotted if module.path.endswith("__init__.py") else module.dotted.rpartition(".")[0]
        for node in ast.walk(module.tree):
            if isinstance(node, ast.ImportFrom):
                parents = package.split(".")[: len(package.split(".")) - node.level + 1] if node.level else []
                source = ".".join([*parents, *([node.module] if node.module else [])])
                for a in node.names:
                    module.imports[a.asname or a.name] = (source, a.name)
            elif isinstance(node, ast.Import):
                for a in node.names:
                    module.imports[a.asname or a.name.split(".")[0]] = (a.name if a.asname else a.name.split(".")[0], "")

    def find(self, dotted: str, name: str, depth: int = 0) -> tuple[Module, ast.AST] | None:
        """그 모듈의 이름이 실제로 정의된 자리. 다시 내보낸 이름은 따라간다."""
        module = self.modules.get(dotted)
        if module is None or depth > 6:
            return None
        if name in module.functions:
            return module, module.functions[name]
        source, original = module.imports.get(name, ("", ""))
        return self.find(source, original, depth + 1) if original else None

    @cache
    def used(self, module: Module, node: ast.AST) -> list[tuple[Module, ast.AST]]:
        """이 함수가 이름을 부르는 우리 코드의 함수와 클래스."""
        return list(self._used(module, node))

    def _used(self, module: Module, node: ast.AST) -> Iterator[tuple[Module, ast.AST]]:
        for part in ast.walk(node):
            if isinstance(part, ast.Name):
                found = self.find(module.dotted, part.id)
            elif isinstance(part, ast.Attribute) and isinstance(part.value, ast.Name) and part.value.id in module.imports:
                source, original = module.imports[part.value.id]
                found = self.find(f"{source}.{original}" if original else source, part.attr)
            else:
                continue
            if found:
                yield found

    def reach(self, module: Module, node: ast.AST) -> list[tuple[Module, ast.AST]]:
        """이 함수에서 이름을 따라 닿는 모든 함수(자기 포함)."""
        seen, todo = {id(node): (module, node)}, [(module, node)]
        while todo:
            for found in self.used(*todo.pop()):
                if id(found[1]) not in seen:
                    seen[id(found[1])] = found
                    todo.append(found)
        return list(seen.values())


@cache
def one_effect(module: Module, node: ast.AST) -> frozenset[tuple[str, str]]:
    """함수 하나가 하는 일: (저장 · 표 · 대기열 · 실시간 · 바깥, 이름)."""
    name = getattr(node, "name", "")
    found = {("대기열", name.removeprefix("enqueue_"))} if name.startswith("enqueue_") else set()
    for part in ast.walk(node):
        if isinstance(part, ast.Attribute) and part.attr in {"commit", "emit"}:
            found.add(("저장" if part.attr == "commit" else "실시간", ""))
        elif isinstance(part, ast.Name):
            source = module.imports.get(part.id, ("", ""))[0]
            if source == "models" or source.endswith("_models"):
                found.add(("표", part.id))
            elif source.split(".")[0] in OUTBOUND:
                found.add(("바깥", module.path.removeprefix("foms/services/")))
    return frozenset(found)


def effects(reached: list[tuple[Module, ast.AST]], tables: dict[str, str]) -> str:
    """닿는 함수들이 하는 일을 한 줄로: 저장 · DB 표 · 대기열 · 실시간 신호 · 바깥."""
    found: dict[str, set[str]] = defaultdict(set)
    for module, node in reached:
        for kind, name in one_effect(module, node):
            if kind != "표" or name in tables:
                found[kind].add(tables[name] if kind == "표" else name)
    return " · ".join(f"{kind} {', '.join(sorted(names))}".rstrip() for kind, names in sorted(found.items()))


class Area:
    """구역 하나의 목록을 만든다."""

    def __init__(self, name: str) -> None:
        self.name = name
        files = tracked(ROOT)
        self.own = [f for f in files if is_product(f) and area_of(f) == name]
        self.others = [f for f in files if is_product(f) and f not in self.own]
        self.code = Code([f for f in files if f.endswith(".py") and (is_product(f) or f.startswith("tools/"))])

    def text(self, path: str) -> str:
        return (ROOT / path).read_text(encoding="utf-8-sig")

    @cached_property
    def tables(self) -> dict[str, str]:
        """모델 이름 → DB 표 이름."""
        from db import Base

        return {m.class_.__name__: str(m.local_table.name) for m in Base.registry.mappers}

    def is_own(self, module: Module) -> bool:
        return module.path in self.own

    def routes(self) -> Iterator[Row]:
        from app import app
        from foms.services.orders.order_mutation_policy import policy_id_for_endpoint

        for rule in app.url_map.iter_rules():
            view = inspect.unwrap(app.view_functions[rule.endpoint])
            source = inspect.getsourcefile(view) if inspect.isfunction(view) else None
            if not source or not Path(source).is_relative_to(ROOT):
                continue
            path = Path(source).relative_to(ROOT).as_posix()
            module = self.code.modules.get(path.removesuffix(".py").removesuffix("/__init__").replace("/", "."))
            if module is None or not self.is_own(module):
                continue
            line = view.__code__.co_firstlineno
            node = next((n for n in ast.walk(module.tree) if isinstance(n, FUNCTIONS) and n.name == view.__name__
                         and min([n.lineno, *(d.lineno for d in n.decorator_list)]) == line), None)
            guards = [ast.unparse(d) for d in node.decorator_list if ".route(" not in ast.unparse(d)] if node else []
            first = app.before_request_funcs.get(rule.endpoint.rpartition(".")[0], [])
            policy = policy_id_for_endpoint(rule.endpoint)
            guards += [f"정책 {policy}"] if policy else []
            guards += [f"먼저 {f.__name__}" for f in first]
            methods = "/".join(sorted(rule.methods - {"HEAD", "OPTIONS"}))
            guards += [f"안에서 {getattr(n, 'name', '')}" for _, n in self.code.used(module, node) if PERMISSION.search(getattr(n, "name", ""))] if node else []
            does = effects(self.code.reach(module, node), self.tables) if node else ""
            yield Row("주소", f"{methods} {rule.rule}", f"{path}:{line}", f"권한 {', '.join(dict.fromkeys(guards)) or '없음'} / {does}")

    def background(self) -> Iterator[Row]:
        """화면 밖에서 도는 일 가운데 이 구역 코드에 닿는 것."""
        for target in entry_points(ROOT, ("worker", "sidefx", "cron")):
            dotted = target.removesuffix(".py").replace("/", ".")
            module = self.code.modules.get(dotted)
            if module is None:
                continue
            for name, node in module.functions.items():
                if name.startswith("_") or (target.endswith(".py") and name != "main"):
                    continue
                touched = {m.path for m, _ in self.code.reach(module, node) if self.is_own(m)}
                if touched:
                    yield Row("뒤에서 도는 일", f"{dotted.rpartition('.')[2]}.{name}", f"{module.path}:{node.lineno}",
                              "닿는 파일 " + ", ".join(sorted(touched)))

    def borrowed(self) -> Iterator[Row]:
        for module in self.code.modules.values():
            if self.is_own(module):
                continue
            for source, name in sorted(set(module.imports.values())):
                found = self.code.modules.get(source) or self.code.modules.get(f"{source}.{name}")
                if found and self.is_own(found):
                    yield Row("빌려 쓰는 곳", f"{module.path} → {source.rpartition('.')[2]}.{name}".rstrip("."), module.path, area_of(module.path))

    def borrowed_files(self) -> Iterator[Row]:
        """다른 구역의 화면이 불러 쓰는 이 구역의 템플릿 · JS · CSS."""
        shown = {f.removeprefix("templates/").removeprefix("static/"): f for f in self.own if not f.endswith(".py")}
        for path in self.others:
            named = {n.removeprefix("/").removeprefix("static/") for n in FILE_NAME.findall(self.text(path))}
            for found in sorted(named & shown.keys()):
                yield Row("빌려 쓰는 화면 파일", f"{path} → {shown[found]}", path, area_of(path))

    def screen(self) -> Iterator[Row]:
        for path in self.own:
            if path.endswith((".html", ".js")):
                text = self.text(path)
                yield from self._elements(path, text)
                for name, value in HANDED.findall(text):
                    yield Row("화면이 넘기는 주소", f"{Path(path).name} {name}", path, value)
                if path.endswith(".js"):
                    yield from script_rows(path)

    def _elements(self, path: str, text: str) -> Iterator[Row]:
        for tag, marks, label, line in [*elements(text), *(made_elements(text) if path.endswith(".js") else ())]:
            who = next((f"{k}={marks[k]}" if marks[k] else k for k in marks if k == "id" or k.startswith("data-")), "")
            who = who or " ".join(f"{k}={marks[k]}" for k in ("name", "href", "action", "aria-label") if marks.get(k))
            who = who or f"class={marks.get('class', '')}"
            shown = label or marks.get("aria-label") or marks.get("title", "")
            name = f"{Path(path).name} <{tag}> {who} {shown[:40]}".strip()
            yield Row("화면 요소", " ".join(name.split()), f"{path}:{line}",
                      " ".join(f"{k}={v}" for k, v in marks.items() if k.startswith("on") or k == "type"))

    def settings(self) -> Iterator[Row]:
        for path in self.own:
            if path.endswith(".py"):
                for name in ENV.findall(self.text(path)):
                    yield Row("설정", name, path)

    def columns(self) -> Iterator[Row]:
        """이 구역 파이썬이 이름을 부르는 DB 칸. 모델을 불러온 파일에서만 센다."""
        from db import Base

        models = {m.class_.__name__: m for m in Base.registry.mappers}
        for path in self.own:
            if not path.endswith(".py"):
                continue
            tree = ast.parse(self.text(path))
            names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
            used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {
                k.arg for n in ast.walk(tree) if isinstance(n, ast.Call) for k in n.keywords if k.arg}
            for model in sorted(names & models.keys()):
                for column in models[model].column_attrs.keys():
                    if column in used:
                        yield Row("DB 칸", f"{self.tables[model]}.{column}", path)

    def rows(self) -> list[Row]:
        """같은 기능은 한 줄로 모으고, 나온 자리를 모두 적는다."""
        gathered: dict[tuple[str, str], Row] = {}
        for part in (self.routes, self.background, self.borrowed, self.borrowed_files, self.screen, self.settings, self.columns):
            for row in part():
                before = gathered.get(row[:2])
                places = [*before.place.split(", "), row.place] if before else [row.place]
                gathered[row[:2]] = row._replace(place=", ".join(dict.fromkeys(places)))
        return list(gathered.values())


def cell(text: str) -> str:
    """표 칸에 들어갈 글. 칸을 나누는 글자를 바꾼다."""
    return " ".join(text.replace("|", "¦").split())


def read_notes(path: Path) -> dict[tuple[str, str], tuple[str, str]]:
    """이미 적어 둔 (새 위치, 확인)."""
    notes, kind = {}, ""
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        if line.startswith("## "):
            kind = line[3:].rpartition(" (")[0]
        elif line.startswith("| ") and not line.startswith("| 이름 |"):
            name, _place, _detail, new, checked = (c.strip() for c in line.strip("|").split(" | "))
            notes[kind, name] = (new, checked)
    return notes


def write(path: Path, area: str, rows: list[Row], notes: dict[tuple[str, str], tuple[str, str]]) -> None:
    """종류마다 표 하나."""
    by_kind: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        by_kind[row.kind].append(row)
    lines = [f"# 기능 목록: {area}", "", "`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.", ""]
    for kind, items in by_kind.items():
        lines += [f"## {kind} ({len(items)})", "", "| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |", "|---|---|---|---|---|"]
        for row in items:
            new, checked = notes.get((kind, cell(row.name)), ("", ""))
            lines.append(f"| {cell(row.name)} | {cell(row.place)} | {cell(row.detail)} | {new} | {checked} |")
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("area")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    known = [SHARED, *(name for name, _ in AREAS)]
    if a.area not in known:
        print("구역 이름이 틀렸습니다. 있는 이름: " + ", ".join(known))
        return 2
    os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
    os.environ.setdefault("SECRET_KEY", "feature-list")
    rows = Area(a.area).rows()
    notes = read_notes(a.out)
    now = {(row.kind, cell(row.name)) for row in rows}
    write(a.out, a.area, rows, notes)
    changed = [("새로 생김", key) for key in sorted(now - notes.keys())] + [("사라짐", key) for key in sorted(notes.keys() - now)]
    for what, (kind, name) in changed if notes else []:
        print(f"{what}  {kind}  {name}" + (f"  (적어 둔 것: {' / '.join(notes[kind, name])})" if what == "사라짐" else ""))
    count: dict[str, int] = defaultdict(int)
    for row in rows:
        count[row.kind] += 1
    print(f"{a.area}: 모두 {len(rows)}줄 · " + " · ".join(f"{k} {n}" for k, n in count.items()))
    return 1 if notes and changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
