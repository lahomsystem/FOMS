"""새 파일마다 두는 로거. 이름은 옛 파일의 것 그대로라, 운영 기록을 찾는 말도 시험이 기록을 살피는 말도 바뀌지 않는다."""
from __future__ import annotations

import ast

from tools.qa.code_tree import Module, Unit
from tools.qa.old_callers import dotted_of


def is_logger(unit: Unit) -> bool:
    """``log = logging.getLogger(…)`` 처럼 로거를 담은 이름인가. 변수 이름은 무엇이어도 된다."""
    value = getattr(unit.nodes[-1], "value", None)
    return isinstance(value, ast.Call) and ast.unparse(value.func).endswith("getLogger")


def logger_name(module: Module, unit: Unit) -> str | None:
    """이 로거가 기록에 남기는 이름. ``__name__`` 이면 이 파일의 모듈 이름이고, 글만 보고 알 수 없으면 None."""
    call = getattr(unit.nodes[-1], "value", None)
    if len(unit.nodes) != 1 or len(unit.names) != 1 or not isinstance(call, ast.Call) or len(call.args) != 1:
        return None
    head, _, rest = ast.unparse(call.func).partition(".")
    source = module.imports.get(head)
    if not source or ".".join(filter(None, (source.module, source.name, rest))) != "logging.getLogger":
        return None
    named = call.args[0]
    if _is_own_name(named):
        return dotted_of(module.path)
    return named.value if isinstance(named, ast.Constant) and isinstance(named.value, str) else None


def same_logger(before: tuple[Module, Unit], after: tuple[Module, Unit]) -> bool:
    """두 이름이 같은 로거를 담고 있는가. 이름이 같은 로거는 몇 번을 부르든 하나다."""
    name = logger_name(*before)
    return name is not None and name == logger_name(*after)


def logger_line(name: str, logger: str) -> str:
    """새 파일에 둘 로거 한 줄."""
    return f'{name} = logging.getLogger("{logger}")\n'


def old_name_edits(module: Module, unit: Unit) -> list[tuple[int, int, int, str]]:
    """옮기는 로거의 ``__name__`` 을 옛 이름으로 바꿀 자리: (줄, 시작 바이트, 끝 바이트, 넣을 글)."""
    name = logger_name(module, unit)
    named = unit.nodes[-1].value.args[0] if name else None  # type: ignore[attr-defined]
    return [(named.lineno, named.col_offset, named.end_col_offset, f'"{name}"')] if named and _is_own_name(named) else []


def _is_own_name(node: ast.expr) -> bool:
    return isinstance(node, ast.Name) and node.id == "__name__"
