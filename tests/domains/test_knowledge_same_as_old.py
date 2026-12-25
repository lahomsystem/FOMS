"""회사 지식 구역의 새 코드가 옛 코드를 뒤따르는지 본다.

그대로 옮긴 함수는 옛 함수와 뜻이 같아야 한다. 새로 쓴 함수는 rewritten.json 에 그때 본 옛 글의 지문을 적어 두고,
옛 함수가 그 뒤에 바뀌면 빨개진다.
"""
from __future__ import annotations

import hashlib
import json
from functools import cache

from tools.qa.code_shape import source_of
from tools.qa.code_tree import Tree
from tools.qa.move_table import read_table
from tools.qa.same_code import DIFFERENT, GONE, ROOT, Judge, Result

_TABLES = ROOT / "tools/qa/moves/knowledge"
_LEDGER = _TABLES / "rewritten.json"


@cache
def _results() -> tuple[Result, ...]:
    tree = Tree(ROOT)
    return tuple(Judge(read_table(_TABLES / "R10-m0.json", tree), tree, tree).results())


def _fingerprint(result: Result) -> str:
    module = Tree(ROOT).file(result.old.path)
    return hashlib.sha256(source_of(module, module.units[result.old.name]).encode()).hexdigest()[:16]


def test_every_changed_function_was_checked_against_its_old_one() -> None:
    now = {str(r.old): _fingerprint(r) for r in _results() if r.old and r.verdict in (DIFFERENT, GONE)}
    written = json.loads(_LEDGER.read_text(encoding="utf-8"))
    wrong = {name: now.get(name, "이제 옛것과 같으니 지운다") for name in {*now, *written} if now.get(name) != written.get(name)}
    assert not wrong, (
        "옛 함수와 새 함수가 달라졌습니다. 옛 코드가 바뀌었으면 같은 고침을 새 코드에도 넣고, "
        f"새로 썼으면 답을 견주는 시험을 만든 뒤 {_LEDGER.name} 에 적습니다: {json.dumps(wrong, ensure_ascii=False, indent=1)}"
    )
