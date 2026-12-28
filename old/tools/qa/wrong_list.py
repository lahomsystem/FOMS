"""일부러 틀리게 바꿀 곳의 목록. 목록 한 줄의 꼴(`Wrong`)과, Python 파일에서 그런 곳을 저절로 찾는 `wrongs_in` 이 있다.

    for wrong in wrongs_in("foms/areas/completion/queries.py", text):
        wrong.applied(text)      # 한 곳만 틀리게 바꾼 글

`wrong_copies.py` 가 이 목록대로 사본을 만들어 시험을 돌린다. 바꾸는 법은 비교 · 조건 · 숫자 · 글자 · 셈 · 부름 · 줄 빼기다.
문법이 깨지거나 뜻이 그대로인 것, 기록(logger)과 타입 표시만 건드리는 것은 넣지 않는다.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from itertools import accumulate
from typing import Any, Callable, Iterator

COMPARISONS = {
    ast.Eq: ("==", "!="), ast.NotEq: ("!=", "=="), ast.Lt: ("<", "<="), ast.LtE: ("<=", "<"), ast.Gt: (">", ">="), ast.GtE: (">=", ">"),
    ast.In: ("in", "not in"), ast.NotIn: ("not in", "in"), ast.Is: ("is", "is not"), ast.IsNot: ("is not", "is")}
ARITHMETIC = {ast.Add: ("+", "-"), ast.Sub: ("-", "+"), ast.Mod: ("%", "+"), ast.BitOr: ("|", "&"), ast.BitAnd: ("&", "|")}
#: 빼도 뜻이 거의 같거나, 빼면 곧바로 멈추기만 하는 부름.
KEPT_CALLS = ("all", "first", "today")
#: 물음에서 통째로 빼 볼 부름과, 조건을 하나씩 빼 볼 부름.
DROPPED_CALLS = ("filter", "limit", "order_by", "replace")
CONDITION_CALLS = ("filter", "or_", "and_", "order_by")
SWAPPED_NAMES = {"sorted": "list", "max": "min", "min": "max", "any": "all", "all": "any"}
UNWRAPPED_NAMES = ("bool", "str", "int", "set")
UNTOUCHED_NAMES = ("__all__", "logger")


@dataclass(frozen=True)
class Wrong:
    """틀리게 바꿀 한 곳. 같은 글이 여럿이면 `nth` 째(0부터)를 바꾼다."""

    name: str
    file: str
    old: str
    new: str
    nth: int = 0

    def applied(self, text: str) -> str:
        """한 곳을 바꾼 글. 바꿀 자리가 없으면 LookupError."""
        parts = text.split(self.old)
        if len(parts) <= self.nth + 1:
            raise LookupError(f"바꿀 자리가 없음: {self.file} 의 {self.old[:80]!r} ({self.nth}째)")
        return self.old.join(parts[:self.nth + 1]) + self.new + self.old.join(parts[self.nth + 1:])


@dataclass(frozen=True)
class Edit:
    """파일의 `start` 부터 `end` 앞까지를 `new` 로 바꾼다. 자리는 바이트로 센다."""

    start: int
    end: int
    new: str
    what: str


class Source:
    """Python 파일 하나의 글과 문법 나무."""

    def __init__(self, text: str) -> None:
        self.raw = text.encode("utf-8")
        self.tree = ast.parse(text)
        self.starts = [0, *accumulate(len(line) for line in self.raw.splitlines(keepends=True))]

    def span(self, node: Any) -> tuple[int, int]:
        return self.starts[node.lineno - 1] + node.col_offset, self.starts[node.end_lineno - 1] + node.end_col_offset

    def text(self, node: Any) -> str:
        return self.raw[slice(*self.span(node))].decode("utf-8")

    def swap(self, node: Any, new: str, what: str) -> Edit:
        """그 자리를 통째로 바꾼다."""
        return Edit(*self.span(node), new, what)

    def swap_sign(self, left: Any, right: Any, sign: tuple[str, str]) -> Edit:
        """두 값 사이의 부호를 바꾼다."""
        start, end = self.span(left)[1], self.span(right)[0]
        return Edit(start, end, self.raw[start:end].decode("utf-8").replace(*sign, 1), f"{sign[0]} 를 {sign[1]} 로")

    def edited(self, edit: Edit) -> str:
        return (self.raw[:edit.start] + edit.new.encode("utf-8") + self.raw[edit.end:]).decode("utf-8")

    def wrong(self, file: str, edit: Edit) -> Wrong:
        """바뀌는 줄을 통째로 담은 목록 한 줄. 앞뒤 줄을 보고 어디가 어떻게 바뀌는지 알 수 있다."""
        start = self.raw.rfind(b"\n", 0, edit.start) + 1
        end = self.raw.find(b"\n", edit.end)
        end = len(self.raw) if end < 0 else end
        old, tail = self.raw[start:end], self.raw[edit.end:end]
        new = self.raw[start:edit.start] + edit.new.encode("utf-8") + tail
        line = self.raw.count(b"\n", 0, edit.start) + 1
        return Wrong(f"{file}:{line} {edit.what}", file, old.decode("utf-8"), new.decode("utf-8"), self.raw[:start].count(old))


def compared(source: Source, node: ast.Compare) -> Iterator[Edit]:
    for left, sign, right in zip([node.left, *node.comparators], node.ops, node.comparators):
        yield source.swap_sign(left, right, COMPARISONS[type(sign)])


def constant(source: Source, node: ast.Constant) -> Iterator[Edit]:
    if isinstance(node.value, bool):
        yield source.swap(node, str(not node.value), "참 · 거짓을 뒤집음")
    elif isinstance(node.value, int):
        yield source.swap(node, str(node.value + 1), "숫자에 1 을 더함")
    elif isinstance(node.value, str) and source.text(node)[:1] in ('"', "'"):
        written = source.text(node)
        yield source.swap(node, f"{written[:-1]}X{written[0]}" if node.value else '"X"', "글자를 바꿈")


def joined(source: Source, node: ast.BoolOp) -> Iterator[Edit]:
    """and · or 로 이은 조건을 하나씩 빼 보고, 둘을 맞바꿔 본다."""
    parts = [f"({source.text(value)})" for value in node.values]
    own, other = ("and", "or") if isinstance(node.op, ast.And) else ("or", "and")
    for n, value in enumerate(node.values):
        yield source.swap(node, "(" + f" {own} ".join(parts[:n] + parts[n + 1:]) + ")", f"{own} 에서 {source.text(value)[:50]} 를 뺌")
    yield source.swap(node, "(" + f" {other} ".join(parts) + ")", f"{own} 를 {other} 로")


def negated(source: Source, node: ast.UnaryOp) -> Iterator[Edit]:
    if isinstance(node.op, (ast.Not, ast.Invert)):
        yield source.swap(node, f"({source.text(node.operand)})", "아니라는 말을 뺌")


def branched(source: Source, node: ast.If | ast.IfExp) -> Iterator[Edit]:
    yield source.swap(node.test, "True", "조건을 늘 참으로")
    yield source.swap(node.test, "False", "조건을 늘 거짓으로")


def sifted(source: Source, node: ast.comprehension) -> Iterator[Edit]:
    for test in node.ifs:
        yield source.swap(test, "True", "거르는 조건을 뺌")


def calculated(source: Source, node: ast.BinOp) -> Iterator[Edit]:
    if type(node.op) in ARITHMETIC:
        yield source.swap_sign(node.left, node.right, ARITHMETIC[type(node.op)])


def called(source: Source, node: ast.Call) -> Iterator[Edit]:
    """부름을 빼거나, 비슷한 다른 부름으로 바꾸거나, 넘기는 것을 하나씩 뺀다."""
    name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
    if isinstance(node.func, ast.Attribute):
        bare = not node.args and not node.keywords and name not in KEPT_CALLS
        if bare or name in DROPPED_CALLS:
            yield source.swap(node, source.text(node.func.value), f".{name}() 를 뺌")
    elif name in SWAPPED_NAMES:
        yield source.swap(node.func, SWAPPED_NAMES[name], f"{name} 를 {SWAPPED_NAMES[name]} 로")
    elif name in UNWRAPPED_NAMES and len(node.args) == 1:
        yield source.swap(node, f"({source.text(node.args[0])})", f"{name}() 를 뺌")
    if name in CONDITION_CALLS and len(node.args) > 1:
        yield from _without_each(source, node.args, name)
    for word in node.keywords:
        if word.arg and not isinstance(word.value, ast.Constant):
            yield source.swap(word.value, "None", f"{word.arg} 를 안 넘김")


def _without_each(source: Source, args: list[ast.expr], name: str) -> Iterator[Edit]:
    """넘기는 조건을 하나씩 뺀다."""
    for n, arg in enumerate(args):
        if isinstance(arg, ast.Starred):
            continue
        start, end = source.span(arg)
        if n < len(args) - 1:
            end = source.span(args[n + 1])[0]
        else:
            start = source.span(args[n - 1])[1]
        yield Edit(start, end, "", f"{name} 에서 {source.text(arg)[:60]} 를 뺌")


def sliced(source: Source, node: ast.Subscript) -> Iterator[Edit]:
    if isinstance(node.slice, ast.Slice):
        yield source.swap(node, source.text(node.value), "자르기를 뺌")


def left_out(source: Source, node: ast.stmt) -> Iterator[Edit]:
    if not isinstance(node, ast.Expr) or isinstance(node.value, ast.Call):
        yield source.swap(node, "pass", "이 줄을 뺌")


RULES: dict[type, Callable[[Source, Any], Iterator[Edit]]] = {
    ast.Compare: compared, ast.Constant: constant, ast.BoolOp: joined, ast.UnaryOp: negated, ast.If: branched, ast.IfExp: branched,
    ast.comprehension: sifted, ast.BinOp: calculated, ast.Call: called, ast.Subscript: sliced, ast.Continue: left_out, ast.Expr: left_out,
    ast.AugAssign: left_out}


def _outside_the_work(node: ast.AST) -> list[ast.AST]:
    """바꿔도 하는 일이 달라지지 않는 자리: 설명글 · 타입 표시 · 기록."""
    if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(node) is not None:
        return [node.body[0], *([node.returns] if isinstance(node, ast.FunctionDef) and node.returns else [])]
    if isinstance(node, ast.FunctionDef):
        return [node.returns] if node.returns else []
    if isinstance(node, (ast.arg, ast.AnnAssign)):
        return [node.annotation] if node.annotation else []
    if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in UNTOUCHED_NAMES:
        return [node]
    if isinstance(node, ast.If) and ast.unparse(node.test) == "TYPE_CHECKING":
        return [node]
    said = node.value if isinstance(node, ast.Expr) else node
    return [node] if isinstance(said, ast.Call) and "logger" in ast.unparse(said.func) else []


def wrongs_in(file: str, text: str) -> list[Wrong]:
    """그 파일에서 틀리게 바꿀 곳을 모두 찾아 앞에서부터 돌려준다."""
    source = Source(text)
    skipped = {id(inner) for node in ast.walk(source.tree) for top in _outside_the_work(node) for inner in ast.walk(top)}
    edits = [edit for node in ast.walk(source.tree) if type(node) in RULES and id(node) not in skipped for edit in RULES[type(node)](source, node)]
    seen, out = {ast.dump(source.tree)}, []
    for edit in sorted(edits, key=lambda one: (one.start, one.end)):
        try:
            meaning = ast.dump(ast.parse(source.edited(edit)))
        except SyntaxError:
            continue
        if meaning not in seen:
            seen.add(meaning)
            out.append(source.wrong(file, edit))
    return out
