"""이미 깨끗한 옛 코드를 글자 그대로 새 자리로 옮긴다. 사람이 다시 치지 않으니 옮겨 적다가 틀릴 일이 없다.

    python -X utf8 tools/qa/move_code.py <옮길 표.json>              # 무엇을 만들지, 무엇이 빠졌는지만 본다(--show 로 만들 글까지)
    python -X utf8 tools/qa/move_code.py <옮길 표.json> --write      # 만든다. 이미 있는 파일은 덮지 않는다(덮으려면 --force)

표:
    {"moves": {"foms/areas/board/queries/history.py": {
                 "about": "새 파일 맨 위에 적을 설명 한 줄",
                 "from": ["foms/services/history_read_model.py:load_rows",      # 함수 · 클래스 · 상수
                          "foms/services/history_read_model.py:_label as label",  # 이름을 바꾼다
                          "foms/services/other.py:*"]}},                          # 그 파일의 모두
     "keep_calling": {"db:get_db": "foms.core.db:get_db", "foms.web.auth": "foms.core.auth"},   # 불러오는 곳을 바꾼다
     "lift_imports": true,                        # 함수 안의 import 를 파일 위로 올린다(아래 두 가지는 빼고)
     "drop_decorators": ["history_bp.route"],     # 떼고 옮길 데코레이터
     "after": ["rules.json", "../core/time.json"]}  # 먼저 옮긴 표. 거기서 옮긴 이름은 새 자리에서 부른다

함수 · 클래스 · 상수의 원문을 데코레이터와 바로 위 주석까지 그대로 옮기고, 필요한 import 만 새로 적는다. 함께 옮기거나 앞 표가 옮긴 이름은 새 자리에서,
아직 안 옮긴 이름은 옛 자리에서 부른다. 다 옮긴 뒤에는 same_code.py 로 같은지 본다.
옛 파일의 로거는 표에 적지 않아도 새 파일마다 옛 이름 그대로 둔다.
함수 안에서 가져오던 바깥 패키지는 lift_imports 를 켜도 그 자리에 둔다. 올리면 그 패키지가 없는 서버에서 새 파일이 통째로 뜨지 않는다.
올리면 돌고 도는 import 가 생기는 줄도 그대로 두고 알려 준다. 그대로 둔 줄에는 ``# noqa: PLC0415 — 까닭`` 을 달아야 clean_area.py 를 통과한다.
종료 코드: 0 옮길 수 있음(또는 옮김) · 1 표가 틀렸거나 풀 것이 남아 만들지 않음.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import re
import sys
from collections.abc import Container, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.code_eyes import every_eye  # noqa: E402
from tools.qa.code_names import Import, full_name  # noqa: E402
from tools.qa.code_shape import decorator_name, shape_of  # noqa: E402
from tools.qa.code_tree import OWN_PLACE, Module, Tree, Unit  # noqa: E402
from tools.qa.move_table import Place, Table, TableError, read_table  # noqa: E402
from tools.qa.old_callers import dotted_of, load_way, loaded_with  # noqa: E402
from tools.qa.old_loggers import logger_line, logger_name, old_name_edits  # noqa: E402

LONGEST_LINE = 120
#: (줄, 시작 바이트, 끝 바이트, 넣을 글). ast 의 자리는 바이트로 센다.
Edit = tuple[int, int, int, str]
#: 뺄 줄과 그 자리에 대신 넣을 글. 빈 글이면 빼기만 한다.
Cut = tuple[ast.expr | ast.stmt, str]


@dataclass
class NewFile:
    """만들 파일 하나.

    Attributes:
        imports: 파일 위에 적을 import. 쓰는 이름 → 가져올 것.
        blocks: 옮긴 토막의 글과, 그 토막이 만드는 이름 · 파일을 읽을 때 바로 쓰는 이름.
        loggers: 이 파일에 따로 두는 로거. 변수 이름 → 기록에 남는 옛 이름.
        still_old: 아직 옛 자리에서 부르는 이름.
        wrong: 사람이 풀어야 하는 것. 하나라도 있으면 만들지 않는다.
        notes: 글자 그대로가 아닌 곳.
    """

    path: str
    about: str
    imports: dict[str, Import] = field(default_factory=dict)
    blocks: list[tuple[str, set[str], set[str], bool]] = field(default_factory=list)
    loggers: dict[str, str] = field(default_factory=dict)
    still_old: dict[str, str] = field(default_factory=dict)
    wrong: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    future: bool = False

    def bring(self, name: str, source: Import) -> bool:
        """import 하나를 더한다. 같은 이름으로 다른 것을 이미 쓰고 있으면 더하지 않고 False."""
        there = self.imports.get(name)
        taken = any(name in names for _, names, _, _ in self.blocks)
        if taken or (there and (there.module, there.name, there.loads) != (source.module, source.name, source.loads)):
            return False
        if there is None or there.typing_only:
            self.imports[name] = source
        return True

    def keep_logger(self, name: str, logger: str) -> bool:
        """옛 이름의 로거를 이 파일에도 둔다. 이름이 다른 로거가 같은 변수를 이미 쓰고 있으면 두지 않고 False."""
        return self.loggers.setdefault(name, logger) == logger and self.bring("logging", Import("logging", loads="logging"))


class Mover:
    """표대로 새 파일의 글을 만든다."""

    def __init__(self, table: Table, tree: Tree) -> None:
        self.table, self.tree = table, tree
        self.files = {path: NewFile(path, about) for path, about in table.about.items()}
        self.made_before = {dotted_of(path): path for path in table.made_before}

    def build(self, only: Container[Place] | None = None) -> list[NewFile]:
        """새 파일을 모두 만든다. 글로 쓰지는 않는다. ``only`` 를 주면 그 옛 자리의 토막만 만든다."""
        chosen: dict[str, dict[int, tuple[Module, Unit]]] = {path: {} for path in self.files}
        for old, new in self.table.moves.items():
            if only is not None and old not in only:
                continue
            module = self.tree.file(old.path)
            assert module  # 표를 읽을 때 있는지 보았다
            unit = module.units[old.name]
            chosen[new.path].setdefault(id(unit.nodes[0]), (module, unit))
        ordered = {path: self._in_old_order(list(units.values())) for path, units in chosen.items()}
        # 함수 안의 import 를 올려도 되는지는 새 파일이 모두 무엇을 부르는지 안 뒤에야 안다.
        edits = {path: [self._names(self.files[path], module, unit) for module, unit in units] for path, units in ordered.items()}
        for path, units in ordered.items():
            self._fill(self.files[path], units, edits[path])
        return list(self.files.values())

    @staticmethod
    def _in_old_order(units: list[tuple[Module, Unit]]) -> list[tuple[Module, Unit]]:
        """옛 파일마다 옛 차례대로. 파일의 차례는 표에 처음 나온 차례다."""
        paths = list(dict.fromkeys(module.path for module, _ in units))
        return sorted(units, key=lambda pair: (paths.index(pair[0].path), pair[1].nodes[0].lineno))

    def _fill(self, new: NewFile, units: list[tuple[Module, Unit]], edits: list[list[Edit]]) -> None:
        for (module, unit), renames in zip(units, edits):
            new.future |= any(i.module == "__future__" for i in module.imports.values())
            cuts = [*self._decorators(new, unit), *self._local_imports(new, module, unit)]
            made = {self._new_name(module, name, new) for name in unit.names}
            early = {self._new_name(module, name, new) for name in unit.uses.early if name in module.units}
            new.blocks.append((_edited(module, unit, renames, cuts), made, early - made, unit.kind == "상수"))
            new.notes += self._through_modules(module, unit)
        new.notes += self._to_check(new.path, new.imports)
        new.wrong += [f"옮긴 이름과 로거가 겹침: {name} ({logger}). 표에 as 로 다른 이름을 적을 것"
                      for name, logger in new.loggers.items() if any(name in names for _, names, _, _ in new.blocks)]
        new.blocks[:0] = [(logger_line(*logger), {logger[0]}, set(), True) for logger in new.loggers.items()]
        for name, source in new.imports.items():
            if any(name in names for _, names, _, _ in new.blocks):
                new.wrong.append(f"옮긴 이름과 import 한 이름이 겹침: {name} ({source.module}). 표에 as 로 다른 이름을 적을 것")

    def _new_name(self, module: Module, name: str, new: NewFile) -> str:
        moved = self.table.moves.get(Place(module.path, name))
        return moved.name if moved and moved.path == new.path else name

    # 이름마다 어디서 가져올지

    def _names(self, new: NewFile, module: Module, unit: Unit) -> list[Edit]:
        """이 토막이 쓰는 이름을 새 파일에서 쓸 수 있게 하고, 이름이 바뀌는 자리를 준다."""
        for name in unit.names:
            if name in module.units and Place(module.path, name) not in self.table.moves:
                new.wrong.append(f"한 줄에서 함께 만드는 이름은 함께 옮겨야 함: {module.path}:{name}")
        renamed = {name: after for name in unit.names if (after := self._new_name(module, name, new)) != name}
        for name in sorted(self._wanted(unit) | (unit.uses.quoted & {*module.units, *module.imports})):
            if name in module.units:
                after = self._own(new, module, name)
            else:
                after = self._brought(new, module, name)
            if after != name:
                renamed[name] = after
        return [*self._renames(new, module, unit, renamed), *old_name_edits(module, unit)]

    def _wanted(self, unit: Unit) -> set[str]:
        """이 토막이 쓰는 바깥 이름. 떼는 데코레이터만 쓰는 이름은 뺀다."""
        dropped = {part for node in unit.nodes for d in getattr(node, "decorator_list", [])
                   if decorator_name(d) in self.table.drop_decorators for part in ast.walk(d)}
        return {node.id for node, source in unit.uses.outer.items() if source is None and node not in dropped} | unit.uses.rebound

    def _own(self, new: NewFile, module: Module, name: str) -> str:
        """옛 파일이 스스로 만든 이름. 새 파일에서 쓸 이름을 준다."""
        moved = self.table.home(Place(module.path, name))
        if moved and moved.path == new.path:
            return moved.name
        place = moved or Place(module.path, name)
        if logger := logger_name(module, module.units[name]):
            if not new.keep_logger(place.name, logger):
                new.wrong.append(f"새 파일에서 로거의 변수 이름이 겹침: {place.name} ({logger}). 표에 as 로 다른 이름을 적을 것")
            return place.name
        if moved is None:
            new.still_old[name] = f"{module.path}:{name}"
        self._bring(new, place.name, Import(dotted_of(place.path), place.name))
        return place.name

    def _brought(self, new: NewFile, module: Module, name: str) -> str:
        """옛 파일이 import 해 쓰던 이름."""
        source = module.imports.get(name)
        if source:
            self._bring(new, name, self._source(source))
        elif star := next((s for s in module.stars if self.tree.resolve(Import(s, name)).kind == "unit"), None):
            self._bring(new, name, Import(star, name))
        elif name not in OWN_PLACE and not hasattr(builtins, name):
            new.wrong.append(f"어디서 온 이름인지 모름: {module.path} 의 {name}")
        return name

    def _source(self, source: Import) -> Import:
        """이 이름을 이제 어디서 가져올지. 함께 옮긴 것, 이 표에 바꾸라고 적은 것, 앞 표가 옮긴 것 차례로 본다."""
        target = self.tree.resolve(source)
        place = Place(target.place, target.name)
        module, _, name = self.table.redirect(f"{source.module}.{source.name}".removesuffix(".")).rpartition(".")
        if module and place not in self.table.moves:
            return Import(module, name, typing_only=source.typing_only)
        moved = self.table.home(place) if target.kind == "unit" else None
        return Import(dotted_of(moved.path), moved.name, typing_only=source.typing_only) if moved else source

    def _bring(self, new: NewFile, name: str, source: Import) -> None:
        if not new.bring(name, source):
            new.wrong.append(f"이름 하나가 두 가지를 가리킴: {name} ({source.module} 과 {new.imports[name].module}). 표에 as 로 다른 이름을 적을 것")

    # 옮기되 알릴 것

    def _through_modules(self, module: Module, unit: Unit) -> Iterator[str]:
        """앞 표가 옮겼는데도 ``모듈.이름`` 으로 불러 옛 자리에 남는 것."""
        for ref in shape_of(self.tree, module, unit, loose=True).refs:
            moved = self.table.moved_before.get(Place(ref.target.place, ref.target.name)) if ref.target.kind == "unit" else None
            if moved and "." in ref.text and not self.table.redirect(ref.asked):
                yield f"모듈째 가져와 옛 자리에서 부름: {module.path}:{unit.names[0]} 의 {ref.text} — 새 자리는 {moved}. 바꾸려면 keep_calling 에 모듈을 적을 것"

    def _to_check(self, path: str, sources: dict[str, Import]) -> Iterator[str]:
        """새 파일이 가져오는 것 가운데 사람이 볼 것."""
        area = path.split("/")[:3]
        for source in sources.values():
            there = source.module.split(".")
            if area[:2] == there[:2] == ["foms", "areas"] and there[2:3] != area[2:] and [*there, source.name][3:4] != ["service"]:
                yield f"다른 구역은 service 만 불러야 함: {path} → {source.module}.{source.name}".removesuffix(".")
            home = self.made_before.get(source.module, "")
            module = self.tree.file(home) if home else None
            if home and source.name and not (module and self.tree.named(module, source.name)):
                yield f"앞 표의 새 자리에 아직 없는 이름: {home}:{source.name} — 앞 표부터 옮길 것"

    # 글자를 고치는 자리

    def _renames(self, new: NewFile, module: Module, unit: Unit, renamed: dict[str, str]) -> list[Edit]:
        if not renamed:
            return []
        inside = {n.id for node in unit.nodes for n in ast.walk(node) if isinstance(n, ast.Name) and n not in unit.uses.outer}
        inside |= {n.arg for node in unit.nodes for n in ast.walk(node) if isinstance(n, ast.arg)}
        for before, after in renamed.items():
            if after in inside or before in unit.uses.rebound | unit.uses.quoted:
                new.wrong.append(f"이름을 바꾸면 안쪽 이름과 섞임: {module.path}:{unit.names[0]} 의 {before} → {after}")
        new.notes += [f"이름을 바꿈: {module.path}:{unit.names[0]} 에서 {before} → {after}" for before, after in renamed.items()]
        edits = [(n.lineno, n.col_offset, n.end_col_offset or 0, renamed[n.id]) for n, source in unit.uses.outer.items()
                 if source is None and n.id in renamed]
        for node in unit.nodes:
            name = getattr(node, "name", None)
            if found := name in renamed and re.search(rf"\b(?:def|class)\s+({re.escape(str(name))})\b", module.lines[node.lineno - 1]):
                edits.append((node.lineno, found.start(1), found.end(1), renamed[str(name)]))
        return edits

    def _decorators(self, new: NewFile, unit: Unit) -> Iterator[Cut]:
        for decorator in (d for node in unit.nodes for d in getattr(node, "decorator_list", [])):
            if decorator_name(decorator) in self.table.drop_decorators:
                new.notes.append(f"데코레이터를 뗌: {unit.path}:{unit.names[0]} — @{ast.unparse(decorator)}")
                yield decorator, ""

    def _local_imports(self, new: NewFile, module: Module, unit: Unit) -> Iterator[Cut]:
        """함수 안의 import 줄 가운데 위로 올릴 것과, 그 자리에 두되 새 자리에서 가져오게 고칠 것."""
        for node, names in unit.uses.lazy.items():
            where = f"{module.path}:{node.lineno} — {', '.join(names)}"
            sources = {name: self._source(source) for name, source in names.items()}
            stays = self._why_stay(new, module, sources) if self.table.lift_imports else ""
            if self.table.lift_imports and not stays:
                for name, source in sources.items():
                    new.bring(name, source)
                new.notes.append(f"함수 안의 import 를 위로 올림: {where}")
                yield node, ""
                continue
            if stays:
                new.notes.append(f"함수 안에 그대로 둔 import: {where} ({stays})")
            if sources != names or getattr(node, "level", 0):
                new.notes.append(f"함수 안의 import 를 새 자리로 바꿈: {where}")
                new.notes += self._to_check(new.path, sources)
                yield node, _import_in_place(module, node, sources)
        for node in (n for part in unit.nodes for n in ast.walk(part) if isinstance(n, ast.ImportFrom) and n.level):
            if node not in unit.uses.lazy:
                new.wrong.append(f"함수 안의 점으로 시작하는 import 는 자리를 옮기면 틀림: {module.path}:{node.lineno} — "
                                 f"{full_name(node, unit.package)} 로 적을 것")

    def _why_stay(self, new: NewFile, module: Module, sources: dict[str, Import]) -> str:
        """함수 안의 import 를 올리면 안 되는 까닭. 올려도 되면 빈 글."""
        if any(not _is_ours(self.tree, source) and source.module.split(".")[0] not in sys.stdlib_module_names for source in sources.values()):
            return "바깥 패키지"
        for name, source in sources.items():
            there = new.imports.get(name)
            if there and (there.module, there.name) != (source.module, source.name):
                return "이름이 겹침"
        for start in sorted(self._files_of(sources.values())):
            if way := load_way(start, {new.path, module.path}, self._loads):
                return f"올리면 돌고 도는 import 가 생김: {' → '.join([new.path, *way])}"
        return ""

    def _loads(self, path: str) -> set[str]:
        """이 파일을 읽을 때 함께 읽히는 파일. 아직 쓰지 않은 새 파일은 지금까지 적은 import 로 안다."""
        if new := self.files.get(path):
            return self._files_of(source for source in new.imports.values() if not source.typing_only)
        return loaded_with(self.tree, path)

    def _files_of(self, sources: Iterable[Import]) -> set[str]:
        fresh = {dotted_of(path): path for path in self.files}
        names = {name for s in sources for name in (s.loads or s.module, f"{s.module}.{s.name}" if s.name else s.module)}
        return {path for name in names if (path := fresh.get(name) or self.tree.path_of(name))}


def _is_ours(tree: Tree, source: Import) -> bool:
    root = source.module.split(".")[0]
    return bool(tree.path_of(root)) or (tree.root / root).is_dir()


def _import_in_place(module: Module, node: ast.stmt, sources: dict[str, Import]) -> str:
    """함수 안에 둘 import 줄. 들여쓰기와 줄 끝의 주석은 옛것을 따른다."""
    tail = module.lines[(node.end_lineno or node.lineno) - 1].encode("utf-8")[node.end_col_offset or 0:].decode("utf-8").rstrip()
    lines = [line for text in _import_lines(sources) for line in text.replace("\n", f"{tail}\n", 1).splitlines(keepends=True)]
    return "".join(" " * node.col_offset + line for line in lines)


def _edited(module: Module, unit: Unit, edits: list[Edit], cuts: list[Cut]) -> str:
    """원문에서 바꿀 자리만 바꾼 글."""
    lines = {number: line for node in unit.nodes for start, end in [module.span(node)]
             for number, line in enumerate(module.lines[start - 1: end], start)}
    for number, start, end, text in sorted(edits, reverse=True):
        raw = lines[number].encode("utf-8")
        lines[number] = (raw[:start] + text.encode("utf-8") + raw[end:]).decode("utf-8")
    gone = {number: (node, text) for node, text in cuts for number in range(node.lineno, (node.end_lineno or node.lineno) + 1)}
    kept: list[str] = []
    after_cut = False
    for number in sorted(lines):
        if number in gone:
            node, text = gone[number]
            after_cut = not text
            if text and number == node.lineno:
                kept.append(text)
            continue
        # 뺀 자리 앞뒤로 빈 줄이 둘 남거나, 함수가 빈 줄로 시작하면 하나를 지운다.
        doubled = after_cut and not lines[number].strip() and (not kept or not kept[-1].strip() or kept[-1].rstrip().endswith(":"))
        after_cut = after_cut and doubled
        if not doubled:
            kept.append(lines[number])
    return "".join(kept)


# 새 파일의 글


def text_of(new: NewFile, tree: Tree) -> str:
    """새 파일의 글. 줄 끝은 \\n 이다."""
    parts = [f'"""{new.about}"""\n']
    if new.future:
        parts.append("from __future__ import annotations\n")
    imports = {name: source for name, source in new.imports.items() if source.module != "__future__"}
    parts += _import_groups({n: s for n, s in imports.items() if not s.typing_only}, tree, any(s.typing_only for s in imports.values()))
    typing_only = "".join(_import_groups({n: s for n, s in imports.items() if s.typing_only}, tree, False))
    if typing_only:
        parts.append("if TYPE_CHECKING:\n" + "".join(f"    {line}" for line in typing_only.splitlines(keepends=True)))
    head = "\n".join(parts)
    body, before = "", None
    for text, _, _, is_constant in _readable_order(new.blocks):
        gap = "\n" if before is None or (before and is_constant) else "\n\n"
        body += (gap if before is None or not (before and is_constant) or "\n" in text.rstrip("\n") else "") + text
        before = is_constant
    return head + ("\n" if not new.blocks or not new.blocks[0][3] else "") + body


def _readable_order(blocks: list[tuple[str, set[str], set[str], bool]]) -> list[tuple[str, set[str], set[str], bool]]:
    """파일을 읽을 때 바로 쓰는 이름이 먼저 오게 한다. 나머지는 차례를 지킨다."""
    left, out, made = list(blocks), [], set[str]()
    every = {name for _, names, _, _ in blocks for name in names}
    while left:
        ready = next((b for b in left if not (b[2] & every) - made), left[0])
        left.remove(ready)
        out.append(ready)
        made |= ready[1]
    return out


def _import_groups(imports: dict[str, Import], tree: Tree, typing: bool) -> list[str]:
    """import 줄. 파이썬 · 설치한 것 · 우리 것으로 나눠 빈 줄로 띈다."""
    if typing:
        imports = {**imports, "TYPE_CHECKING": Import("typing", "TYPE_CHECKING")}
    groups: list[dict[str, Import]] = [{}, {}, {}]
    for name, source in imports.items():
        groups[2 if _is_ours(tree, source) else 0 if source.module.split(".")[0] in sys.stdlib_module_names else 1][name] = source
    return ["".join(_import_lines(group)) for group in groups if group]


def _import_lines(imports: dict[str, Import]) -> list[str]:
    """import 줄마다 글 하나. 같은 곳에서 가져오는 이름은 한 줄에 모은다."""
    group: dict[str, list[str]] = {}
    for name, source in imports.items():
        if source.name:
            group.setdefault(f"from {source.module} import ", []).append(source.name if source.name == name else f"{source.name} as {name}")
        else:
            whole = source.loads or source.module
            group[f"import {whole}" + ("" if name == whole.partition(".")[0] else f" as {name}")] = []
    return [import_line(start, sorted(names)) for start, names in sorted(group.items(), key=_import_order)]


def _import_order(item: tuple[str, list[str]]) -> tuple[bool, str]:
    return item[0].startswith("from "), item[0].split()[1]


def import_line(start: str, names: list[str]) -> str:
    """import 한 줄. 길면 이름마다 줄을 나눈다."""
    line = start + ", ".join(names)
    return f"{line}\n" if len(line) <= LONGEST_LINE else f"{start}(\n" + "".join(f"    {name},\n" for name in names) + ")\n"


def circles(files: list[NewFile]) -> list[str]:
    """새 파일끼리 돌고 도는 import."""
    calls = {dotted_of(new.path): {source.module for source in new.imports.values()} for new in files}
    calls = {name: uses & calls.keys() - {name} for name, uses in calls.items()}
    while free := {name for name, uses in calls.items() if not uses}:
        calls = {name: uses - free for name, uses in calls.items() if name not in free}
    return [f"새 파일끼리 돌고 도는 import: {', '.join(sorted(calls))}"] if calls else []


# 쓰기


def write(files: list[NewFile], tree: Tree, old_paths: list[str]) -> list[str]:
    """새 파일을 쓴다. 줄 끝은 옛 파일을 따른다. 새로 만드는 폴더에는 빈 ``__init__.py`` 도 둔다."""
    ending = "\r\n" if old_paths and "\r\n" in tree.raw(old_paths[0]) else "\n"
    made = []
    for new in files:
        path = tree.root / new.path
        fresh = [folder for folder in path.parents if not folder.exists()]
        path.parent.mkdir(parents=True, exist_ok=True)
        for folder in fresh:
            (folder / "__init__.py").write_bytes(b"")
            made.append((folder / "__init__.py").relative_to(tree.root).as_posix())
        path.write_bytes(text_of(new, tree).replace("\n", ending).encode("utf-8"))
        made.append(new.path)
    return made


def report(files: list[NewFile], tree: Tree, show: bool) -> Iterator[str]:
    """무엇을 만드는지."""
    for new in files:
        text = text_of(new, tree)
        yield f"{new.path}: 옮길 것 {len(new.blocks) - len(new.loggers)}개, {text.count(chr(10))}줄, import {len(new.imports)}개"
        yield from (f"  로거를 옛 이름으로 둠: {name} — {logger}" for name, logger in new.loggers.items())
        yield from (f"  아직 옛 자리에서 부름: {place}" for place in new.still_old.values())
        yield from (f"  {note}" for note in new.notes)
        yield from (f"  풀어야 함: {line}" for line in new.wrong)
        if show:
            yield text


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("table", type=Path)
    parser.add_argument("--write", action="store_true", help="새 파일을 만든다")
    parser.add_argument("--force", action="store_true", help="이미 있는 파일도 덮는다")
    parser.add_argument("--show", action="store_true", help="만들 글까지 보기")
    args = parser.parse_args(argv)
    tree = Tree(root)
    try:
        table = read_table(args.table, tree)
    except TableError as err:
        print(err)
        return 1
    files = Mover(table, tree).build()
    print("\n".join(report(files, tree, args.show)))
    print("\n".join(f"눈으로 볼 것: {line}" for line in every_eye(root, tree, table)))
    stops = [*(line for new in files for line in new.wrong), *circles(files)]
    if args.write and not args.force:
        stops += [f"이미 있는 파일이라 덮지 않음: {new.path}" for new in files if tree.has(new.path)]
    if stops:
        print("\n만들지 않았습니다. 먼저 풀 것\n" + "\n".join(f"  - {line}" for line in dict.fromkeys(stops)))
        return 1
    if args.write:
        print("만든 파일: " + ", ".join(write(files, tree, [place.path for place in table.moves])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
