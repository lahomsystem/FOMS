"""주문서 제품 항목 · 가견적 나눠 보기의 스타일이 옛것과 같은지 본다."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
OLD = ROOT / "static/css/orders"
NEW = ROOT / "frontend/order_edit/items"

#: (옛 파일, 새 파일들 — 싣는 차례대로)
SHEETS = {
    "erp-items-master-detail.css": ("erp-items-master-detail.css", "erp-items-detail.css"),
    "erp-wdc-split.css": ("erp-wdc-split.css",),
    "erp-spec-calc.css": ("erp-spec-calc.css",),
    "../components/foms-order-items-md.css": ("foms-order-items-md.css",),
}

#: !important 를 뺀 자리: (파일, 선택자 끝, 선언). 크로미움에서 옛것과 견줘 같음을 본 것만 적는다.
DROPPED = (
    ("erp-items-master-detail.css", ".erp-item-row--md-hidden", "display:none"),
    ("erp-wdc-split.css", ".erp-wdc-split-pane,.erp-wdc-split-toggle", "display:none"),
    ("erp-wdc-split.css", ".erp-wdc-split-toggle", "display:inline-flex"),
    ("erp-wdc-split.css", ".wdcalculator-container--embedded .saved-estimates-sidebar", "display:none"),
    ("erp-wdc-split.css", ".is-saved-estimates-open .saved-estimates-sidebar", "display:flex"),
    ("erp-wdc-split.css", ":not(.is-saved-estimates-open) .wd-embedded-saved-backdrop,.wd-embedded-saved-backdrop[hidden]", "display:none"),
)

Rule = tuple[tuple[str, ...], str, tuple[str, ...]]


def _squeeze(text: str) -> str:
    return " ".join(text.split())


def _rules(css: str) -> list[Rule]:
    """설명글을 빼고 (바깥 @ 규칙, 선택자, 선언들)을 적힌 차례대로 늘어놓는다."""
    rules: list[Rule] = []
    outer: list[str] = []
    head = ""
    for piece in re.split(r"([{}])", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        if piece == "{":
            outer.append(head)
            head = ""
        elif piece == "}":
            selector = outer.pop()
            if head.strip():
                declarations = tuple(re.sub(r"\s*:\s*", ":", _squeeze(one), count=1) for one in head.split(";") if one.strip())
                rules.append((tuple(outer), re.sub(r"\s*,\s*", ",", selector), declarations))
            head = ""
        else:
            head = _squeeze(piece)
    assert not outer
    return rules


def _without_dropped(name: str, rules: list[Rule]) -> list[Rule]:
    """옛 규칙에서 뺀 !important 만 지운다. 적어 둔 자리마다 꼭 한 번 만나야 한다."""
    used: list[tuple[str, str, str]] = []
    out: list[Rule] = []
    for outer, selector, declarations in rules:
        kept = list(declarations)
        for entry in DROPPED:
            file, ending, declaration = entry
            important = f"{declaration} !important"
            if file == name and selector.endswith(ending) and important in kept:
                kept[kept.index(important)] = declaration
                used.append(entry)
        out.append((outer, selector, tuple(kept)))
    assert sorted(used) == sorted(entry for entry in DROPPED if entry[0] == name)
    return out


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_rules_keep_their_order_and_values(name: str) -> None:
    old = _rules((OLD / name).read_text(encoding="utf-8"))
    new = [rule for part in SHEETS[name] for rule in _rules((NEW / part).read_text(encoding="utf-8"))]
    assert old
    assert new == _without_dropped(name, old)
