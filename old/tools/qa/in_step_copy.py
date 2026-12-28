"""그대로 옮긴 함수를 옛 코드에서 다시 옮긴다. 새 파일에서 그 함수의 자리만 갈아 끼우고 나머지는 건드리지 않는다.

새 코드에 사람이 더한 타입 표기 · 설명글은 살린다. 장부에 적은 때의 옛 글을 바탕으로, 옛 코드에서 바뀐 것만 새 코드에 합친다.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from tools.qa.code_names import Import
from tools.qa.code_tree import Module, Tree, read_module
from tools.qa.in_step_gaps import REWRITTEN, grade, is_worse
from tools.qa.in_step_ledger import Seen, SeenTable
from tools.qa.in_step_now import SCRIPTS, NoNode, Repo, TableFile, ask_node, look_at_table, working
from tools.qa.in_step_seen import Book, Refused, is_named
from tools.qa.move_code import Mover, NewFile, import_line
from tools.qa.move_table import Table, TableError, read_table


class BrokenTable(Refused):
    """표대로 읽을 수 없다. 표가 틀렸거나 새 파일의 문법이 깨졌다."""


@dataclass
class Piece:
    """다시 옮길 토막 하나.

    Attributes:
        text: 지금 옛 코드에서 옮긴 글.
        base: 장부에 적은 때의 옛 코드에서 옮긴 글. 되찾을 수 없으면 빈 글.
        now: 새 파일에 지금 있는 글. 화면 스크립트에만 쓴다.
    """

    old: str
    new: str
    text: str
    base: str = ""
    now: str = ""


class PastTree(Tree):
    """몇 파일만 장부에 적은 때의 글로 되돌린 저장소."""

    def __init__(self, root: Path, texts: dict[str, str]) -> None:
        super().__init__(root)
        self.texts = texts

    def raw(self, path: str) -> str:
        return self.texts.get(path) or super().raw(path)


@dataclass
class Copy:
    """표 하나를 다시 옮기는 일.

    Attributes:
        flat: 새 코드에 사람이 고친 것을 버리고 옛 글 그대로 갈아 끼울 새 이름.
        notes: 끝나고 알릴 글.
    """

    root: Path
    table: TableFile
    before: SeenTable
    flat: set[str] = field(default_factory=set)
    notes: list[str] = field(default_factory=list)

    def look(self, others: list[TableFile]) -> SeenTable:
        """지금 모습.

        Raises:
            BrokenTable: 표가 틀렸거나 파일의 문법이 깨졌다.
            Refused: node 가 없다.
        """
        try:
            return look_at_table(Repo(self.root), self.table, others, [], self.before)
        except TableError as err:
            raise BrokenTable(f"옮길 표가 틀렸습니다: {self.table.path}\n{err}") from err
        except NoNode as err:
            raise Refused("화면 스크립트를 다시 옮기려면 node 와 node_modules 가 있어야 합니다. `npm ci` 를 한 번 돌리십시오.") from err

    def past_texts(self, paths: set[str]) -> dict[str, str]:
        """장부에 적은 때의 옛 글. 커밋한 적이 없는 글이면 빠진다."""
        found = {}
        for path in paths:
            done = subprocess.run(["git", "-C", str(self.root), "cat-file", "blob", self.before.reads.get(path) or "0"], capture_output=True, check=False)
            if not done.returncode:
                found[path] = done.stdout.decode("utf-8")
        return found

    def rewrite(self, keys: list[str]) -> dict[str, str]:
        """새 파일마다 고친 글. 쓰지는 않는다.

        Raises:
            Refused: 사람이 풀어야 할 것이 있다.
        """
        python = [key for key in keys if not _new_path(key).endswith(SCRIPTS)]
        scripts = [key for key in keys if _new_path(key).endswith(SCRIPTS)]
        return {**(self._python(python) if python else {}), **(self._scripts(scripts) if scripts else {})}

    # 파이썬

    def _python(self, keys: list[str]) -> dict[str, str]:
        tree = Tree(self.root)
        table = read_table(self.table.path, tree, [], self.table.moves)
        places = {old for old, new in table.moves.items() if f"{old} → {new}" in keys}
        past = PastTree(self.root, self.past_texts({place.path for place in places}))
        known = {place for place in places if place.path in past.texts and place.name in past.file(place.path).units}
        bases = {file.path: _by_name(file) for file in Mover(table, past).build(known)}
        texts = {}
        for file in Mover(table, tree).build(places):
            if file.wrong:
                raise Refused("먼저 풀어야 할 것이 있어 옮기지 않았습니다.\n" + "\n".join(f"  {line}" for line in file.wrong))
            if file.blocks:
                texts[file.path] = self._new_text(tree, table, file, bases.get(file.path, {}))
        return texts

    def _new_text(self, tree: Tree, table: Table, file: NewFile, bases: dict[str, str]) -> str:
        if not tree.has(file.path):
            raise Refused(f"새 파일이 없습니다: {file.path}\n파일을 통째로 만들려면 move_code.py {self.table.path.name} --write 를 쓰십시오.")
        text = tree.raw(file.path).replace("\r\n", "\n")
        order = [new.name for new in table.moves.values() if new.path == file.path]
        for block, names, _, is_constant in file.blocks:
            module = read_module(file.path, text)
            if names & file.loggers.keys():
                # 이미 쓰는 로거가 있으면 그대로 둔다. 옛것과 다른 로거면 끝에서 견줄 때 걸린다.
                text = text if names & {*module.units, *module.imports} else _inserted(module, block, [], is_constant)
                continue
            name = min(names, key=order.index)
            lines = _lines(module)
            if name in module.units:
                start, end = _span(module, name)
                merged = self._merged("".join(lines[start - 1: end]), bases.get(name, ""), block, f"{file.path}:{name}")
                text = "".join([*lines[: start - 1], merged, *lines[end:]])
            else:
                text = _inserted(module, block, order[: order.index(name)], is_constant)
        return _with_imports(tree, file, text)

    def _merged(self, ours: str, base: str, theirs: str, where: str) -> str:
        """옛 코드에서 바뀐 것만 새 글에 합친다. 합칠 수 없으면 옛 글로 갈아 끼운다."""
        if ours == base or ours == theirs:
            return theirs
        if base and where not in self.flat and (merged := _three_way(ours, base, theirs)) is not None:
            return merged
        self.notes.append(f"새 코드에 더해 둔 타입 표기나 설명글이 옛것대로 돌아갔습니다. git diff 로 보고 다시 적으십시오: {where}")
        return theirs

    # 화면 스크립트

    def _scripts(self, keys: list[str]) -> dict[str, str]:
        texts: dict[str, str] = {}
        for piece in self._script_pieces():
            if f"{piece.old} → {piece.new}" not in keys:
                continue
            path = _new_path(piece.new)
            text = texts.get(path) or (self.root / path).read_bytes().decode("utf-8").replace("\r\n", "\n")
            if not piece.now:
                texts[path] = f"{text.rstrip()}\n\n{piece.text.strip()}\n"
            elif text.count(piece.now) == 1:
                texts[path] = text.replace(piece.now, _exported(piece.now, self._merged(piece.now, piece.base, piece.text, piece.new)))
            else:
                raise Refused(f"새 파일에서 이 함수의 자리를 하나로 정하지 못했습니다. 손으로 고치십시오: {piece.new}")
        return texts

    def _script_pieces(self) -> list[Piece]:
        olds = set(self.table.sources(*SCRIPTS).values())
        past = self.past_texts(olds)
        with tempfile.TemporaryDirectory() as folder:
            for path in olds:
                where = Path(folder) / path
                where.parent.mkdir(parents=True, exist_ok=True)
                where.write_text(past.get(path, ""), encoding="utf-8", newline="\n")
            bases = self._bases(folder) if len(past) == len(olds) else {}
        return [Piece(one["old"], one["new"], _plain(one["text"]), bases.get(one["old"], ""), _plain(one["now"])) for one in ask_node(self.root, "pieces", self.table.path)]

    def _bases(self, folder: str) -> dict[str, str]:
        try:
            return {one["old"]: _plain(one["text"]) for one in ask_node(self.root, "pieces", self.table.path, folder)}
        except TableError:
            # 그때는 없던 이름이 표에 있다. 바탕 없이 옮긴다.
            return {}


def _plain(text: str | None) -> str:
    return (text or "").replace("\r\n", "\n")


def _exported(now: str, text: str) -> str:
    """새 파일에서 export 하던 것이면 갈아 끼운 글에도 붙인다. 떨어지면 가져다 쓰는 파일이 깨진다."""
    if not re.search(r"^export\b", now, re.MULTILINE) or re.search(r"^export\b", text, re.MULTILINE):
        return text
    return re.sub(r"^(?=(?:async|function|const|let|var|class)\b)", "export ", text, count=1, flags=re.MULTILINE)


def _new_path(key: str) -> str:
    return key.rpartition(" → ")[2].partition(":")[0]


def _by_name(file: NewFile) -> dict[str, str]:
    return {name: text for text, names, _, _ in file.blocks for name in names}


def _lines(module: Module) -> list[str]:
    """줄마다 줄 끝을 붙인 글. 이어 붙이면 파일의 글 그대로다."""
    return [f"{line}\n" for line in module.text.removesuffix("\n").split("\n")]


def _span(module: Module, name: str) -> tuple[int, int]:
    """이름 하나가 차지하는 줄. 데코레이터와 바로 위 주석까지다."""
    spans = [module.span(node) for node in module.units[name].nodes]
    return min(start for start, _ in spans), max(end for _, end in spans)


def _inserted(module: Module, block: str, earlier: list[str], is_constant: bool) -> str:
    """새로 생긴 토막을 표의 차례대로 앞 토막 뒤에 넣는다. 앞 토막이 없으면 맨 뒤, 상수면 첫 토막 앞이다."""
    before = next((name for name in reversed(earlier) if name in module.units), None)
    lines = _lines(module)
    if before:
        at = _span(module, before)[1]
    else:
        at = min((_span(module, name)[0] - 1 for name in module.units), default=len(lines)) if is_constant else len(lines)
    head, tail = "".join(lines[:at]).rstrip("\n"), "".join(lines[at:]).lstrip("\n")
    return f"{head}\n\n\n{block.strip(chr(10))}\n" + (f"\n\n{tail}" if tail else "")


def _three_way(ours: str, base: str, theirs: str) -> str | None:
    """셋을 합친 글. 줄 단위로 부딪히면 낱말 단위로 다시 합치고, 그래도 부딪히면 None."""
    return _merge_lines(ours, base, theirs) or _by_word(_merge_lines(*(_worded(text) for text in (ours, base, theirs))))


def _worded(text: str) -> str:
    """낱말마다 한 줄씩 적은 글. 같은 줄이나 바로 옆 줄에서 다른 곳을 고친 것도 합칠 수 있다."""
    return "".join(f"{json.dumps(word)}\n" for word in re.findall(r"\w+|[^\w\s]|\s+", text))


def _by_word(merged: str | None) -> str | None:
    return None if merged is None else "".join(json.loads(line) for line in merged.splitlines())


def _merge_lines(ours: str, base: str, theirs: str) -> str | None:
    with tempfile.TemporaryDirectory() as folder:
        paths = [Path(folder) / name for name in ("ours", "base", "theirs")]
        for path, text in zip(paths, (ours, base, theirs), strict=True):
            path.write_text(text, encoding="utf-8", newline="\n")
        done = subprocess.run(["git", "merge-file", "-p", *map(str, paths)], capture_output=True, check=False)
    return None if done.returncode else done.stdout.decode("utf-8")


def _with_imports(tree: Tree, file: NewFile, text: str) -> str:
    """토막이 쓰는데 새 파일에 없는 import 를 더한다."""
    for name, source in file.imports.items():
        module = read_module(file.path, text)
        there = module.imports.get(name)
        if name in module.units or (there and tree.resolve(there) != tree.resolve(source)):
            raise Refused(f"새 파일이 {name} 이라는 이름을 다른 것에 쓰고 있어 옮기지 않았습니다: {file.path}\n표에 as 로 다른 이름을 적거나 손으로 고치십시오.")
        if there is None:
            text = _import_added(module, name, source)
    return text


def _import_added(module: Module, name: str, source: Import) -> str:
    """import 하나를 더한 글. 같은 모듈에서 가져오는 줄이 있으면 거기에 합친다."""
    whole = source.loads or source.module
    word = source.name if source.name == name else f"{source.name} as {name}"
    start = f"from {source.module} import "
    lines = _lines(module)
    if source.typing_only:
        raise Refused(f"타입 표기에만 쓰는 import 가 새로 필요합니다. 새 파일의 `if TYPE_CHECKING:` 안에 `{start}{word}` 를 적고 다시 돌리십시오: {module.path}")
    heads = [node for node in module.tree.body if type(node).__name__ in {"Import", "ImportFrom"}]
    same = next((node for node in heads if source.name and getattr(node, "module", "") == source.module and not getattr(node, "level", 0)), None)
    if same:
        words = [alias.name if not alias.asname else f"{alias.name} as {alias.asname}" for alias in same.names]
        lines[same.lineno - 1: same.end_lineno] = [import_line(start, sorted([*words, word]))]
        return "".join(lines)
    line = import_line(start, [word]) if source.name else f"import {whole}" + ("" if name == whole.partition(".")[0] else f" as {name}") + "\n"
    at = max((node.end_lineno or node.lineno for node in heads), default=_after_about(module))
    return "".join([*lines[:at], line, *lines[at:]])


def _after_about(module: Module) -> int:
    """파일 맨 위 설명글이 끝나는 줄."""
    first = module.tree.body[0] if module.tree.body else None
    return first.end_lineno or 0 if type(first).__name__ == "Expr" else 0


# 고르고, 쓰고, 다시 증명하기


def choose(before: SeenTable, now: SeenTable, names: list[str]) -> tuple[list[str], list[str]]:
    """(다시 옮길 짝, 사람이 손대서 그대로 둘 짝)."""
    chosen, left = [], []
    for key, pair in now.pairs.items():
        was = before.pairs.get(key)
        if pair.beside or (names and not any(is_named(key, name) for name in names)):
            continue
        if was and grade(was) == REWRITTEN and (was.new or not names):
            left += [key] if names else []
        elif not is_worse(was, pair) and (pair.new or not names):
            continue
        elif names or _is_untouched(was, pair):
            chosen.append(key)
        else:
            left.append(key)
    return chosen, left


def _is_untouched(was: Seen | None, now: Seen) -> bool:
    """새 코드를 사람이 고치지 않았는가."""
    return now.new == (was.new if was else "")


def copy_again(book: Book, table_name: str, names: list[str]) -> int:
    """다시 옮기고, 같은지 증명되면 장부에도 적는다. 증명되지 않으면 새 파일을 원래대로 돌려놓는다.

    Raises:
        Refused: 옮길 수 없다.
    """
    tables = Repo(book.root).tables(book.folder)
    table = next((table for table in working(tables) if table.name == table_name), None)
    if not table:
        raise Refused(f"다시 옮길 것이 없는 표입니다: {table_name}\n새 파일이 아직 없으면 move_code.py 나 move_script.mjs 로 처음부터 옮기고, 줄이 모두 다른 표에 있는 합본이면 그 표로 옮기십시오.")
    work = Copy(book.root, table, book.ledger.tables.get(table_name) or SeenTable(""))
    others = [other for other in tables if other is not table]
    keys, left = choose(work.before, work.look(others), names)
    if left:
        print("새 코드를 사람이 고쳤거나 새로 쓴 것이라 그대로 두었습니다. 고친 것을 버리고 다시 옮기려면 이름을 적으십시오(새로 쓴 것은 손으로 고칩니다).")
        print("\n".join(f"  {key}" for key in left))
    if not keys:
        print("다시 옮길 것이 없습니다.")
        return 1 if left else 0
    now, bad = _tried(work, keys, others)
    if bad:
        work.flat = {key.rpartition(" → ")[2] for key in bad}
        now, bad = _tried(work, keys, others)
    if bad:
        print("다시 옮긴 것이 옛 코드와 같다고 증명되지 않아, 새 파일을 원래대로 돌려놓았습니다. 손으로 고친 뒤 seen 을 돌리십시오.\n" + "\n".join(f"  {key}" for key in bad))
        return 1
    print("다시 옮겼습니다.\n" + "\n".join([*(f"  {key}" for key in keys), *work.notes]))
    return _record(book, [key for key in keys if not is_worse(work.before.pairs.get(key), now.pairs[key])])


def _tried(work: Copy, keys: list[str], others: list[TableFile]) -> tuple[SeenTable, list[str]]:
    """옮겨 보고 (지금 모습, 증명되지 않은 짝)을 준다. 증명되지 않은 것이 있으면 새 파일을 원래대로 돌려놓는다."""
    work.notes.clear()
    kept: dict[str, bytes] = {}
    now, bad = SeenTable(""), keys
    try:
        texts = work.rewrite(keys)
        kept = {path: (work.root / path).read_bytes() for path in texts}
        _write(work.root, texts, kept)
        now = work.look(others)
        bad = [key for key in keys if grade(now.pairs[key]) == REWRITTEN]
    except (SyntaxError, BrokenTable):
        # 양쪽에서 고친 것을 합치면 문법이 깨질 수 있다. 부른 쪽이 옛 글 그대로 다시 해 본다.
        work.notes.clear()
    finally:
        if bad:
            _restore(work.root, kept)
    return now, bad


def _write(root: Path, texts: dict[str, str], kept: dict[str, bytes]) -> None:
    """줄 끝을 지키며 쓰고, 이제 안 쓰는 import 를 뺀다."""
    for path, text in texts.items():
        ending = "\r\n" if b"\r\n" in kept[path] else "\n"
        (root / path).write_bytes(text.replace("\n", ending).encode("utf-8"))
    python = [str(root / path) for path in texts if path.endswith(".py")]
    if python:
        subprocess.run([sys.executable, "-m", "ruff", "check", "--quiet", "--select", "F401", "--fix", *python], capture_output=True, check=False)


def _restore(root: Path, kept: dict[str, bytes]) -> None:
    for path, raw in kept.items():
        (root / path).write_bytes(raw)


def _record(book: Book, keys: list[str]) -> int:
    """옮긴 것을 장부에 적고, 아직 어긋난 곳이 있는지 알린다."""
    if not keys:
        print("부르는 것 가운데 아직 어긋난 것이 있어 장부에는 적지 않았습니다. in_step.py 를 다시 돌려 남은 곳을 고치십시오.")
        return 1
    _, gaps = book.write(keys)
    print(f"장부에도 적었습니다: {book.path.relative_to(book.root).as_posix()}")
    if gaps:
        print(f"이 구역에 아직 어긋난 곳이 {len(gaps)}곳 있습니다. in_step.py 를 다시 돌려 보십시오.")
    return 1 if gaps else 0
