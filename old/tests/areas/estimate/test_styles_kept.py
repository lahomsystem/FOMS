"""옛 계산기 CSS 의 선언이 새 CSS 에 하나도 빠지지 않고 있는지 본다.

되풀이되던 규칙을 하나로 묶은 자리가 있어, 규칙이 아니라 선택자 하나가 받는 속성마다 견준다.
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from tools.qa.css_rules import Sheet, selector, split_top

ROOT = Path(__file__).resolve().parents[3]
TABLE = ROOT / "tools/qa/moves/estimate/R13-e1-css.json"
#: 옛것과 다르게 적은 규칙.
LEFT_OUT = {
    # 옛 화면에서는 추가 항목 목록 안에 줄바꿈이 늘 남아 이 규칙이 한 번도 걸리지 않았다.
    "body.wd-builder .wd-esec .base-component-row .base-additional-fees-list:empty",
    # 처음에 감추는 일을 스크립트가 아니라 tablet-pending.css 가 한다.
    "html.wdc-tablet-pending .wdcalculator-container",
    # 주문 화면에 끼웠을 때만 걸리게 앞에 틀 이름을 붙였다. 옛 화면도 그때만 이 파일을 실었다.
    ".estimate-card-actions",
    ".estimate-card-actions .btn",
}
Given = dict[tuple[tuple[str, ...], str, str], str]


def _given(sheets: Iterable[tuple[str, int, int]]) -> Given:
    """(조건, 선택자, 속성)마다 마지막에 적힌 값."""
    found: Given = {}
    for path, first, last in sheets:
        sheet = Sheet(path, (ROOT / path).read_text(encoding="utf-8"))
        for rule in sheet.rules():
            if not first <= sheet.lines(rule)[0] <= last:
                continue
            for one in split_top(rule.head):
                for line in sheet.declarations(rule):
                    name, _, value = line.partition(":")
                    found[rule.conditions(), selector(one), name] = value
    return found


def _part(source: str) -> tuple[str, int, int]:
    path, _, lines = source.partition(":")
    first, _, last = lines.partition("-")
    return path, int(first or 1), int(last or 10**9)


def test_every_old_declaration_is_kept():
    moves = json.loads(TABLE.read_text(encoding="utf-8"))["moves"]
    old = _given(_part(source) for move in moves.values() for source in move["from"])
    new = _given((path, 1, 10**9) for path in moves)
    assert len(old) > 1500
    gone = [(key, value, new.get(key)) for key, value in old.items() if new.get(key) != value and key[1] not in LEFT_OUT]
    assert gone == []


def test_embedded_card_buttons_keep_their_look():
    old = _given([_part("static/css/orders/erp-wdc-split.css:126-252")])
    new = _given([_part("frontend/estimate/css/embedded.css")])
    for name in (".estimate-card-actions", ".estimate-card-actions .btn"):
        was = {key[2]: value for key, value in old.items() if key[1] == name}
        assert was and was == {key[2]: value for key, value in new.items() if key[1] == f".wdcalculator-embedded-layout {name}"}
