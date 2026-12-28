"""상세 화면의 새 CSS 가 옛 본문의 ``<style>`` 과 선택자 · 차례 · 선언까지 같은지 본다."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
OLD = ROOT / "templates/drawing/partials/workbench_detail_body.html"
NEW = ROOT / "frontend/drawing_detail/css"
Rule = tuple[str, str, tuple[str, ...]]
#: 다른 화면도 쓰는 이름을 이 화면 안으로 가두려고 앞에 붙인 것. 무게가 0 이라 이기고 지는 차례는 그대로다.
_KEPT_INSIDE = re.compile(r":where\([^)]*\) ")

#: 태그에 ``style=`` 로 적던 모양을 옮긴 규칙.
ADDED = {
    ".dw-legacy-detail .drawing-gateway-thumb-wrap .dw-fixed-mark": ("font-size: 0.65rem", "z-index: 5", "opacity: 0.9"),
    ".dw-legacy-detail .drawing-gateway-thumb-wrap .dw-no-picture": ("font-size: calc(22px * var(--foms-fs, 1))",),
    ".dw-legacy-detail .drawing-gateway-thumb-wrap > .text-truncate": ("max-width: 110px",),
    ".dw-legacy-detail .dw-order-head": ("overflow: visible",),
    ".dw-legacy-detail .dw-order-head > .card-body": ("overflow: visible",),
    ".dw-legacy-detail .erp-amount-block > div": ("max-width: 18rem",),
    "#dw-transfer-target-wrap": ("display: none",),
    ":is(#dwTransferModal, #dwRevisionModal) .dw-dropzone": ("border-color: #adb5bd", "cursor: pointer", "transition: all 0.2s"),
    ":is(#dw-transfer-preview, #dw-revision-preview) .dw-picked-file": ("width: 60px", "height: 60px", "border-radius: 4px"),
    ":is(#dw-transfer-preview, #dw-revision-preview) img.dw-picked-file": ("object-fit: cover",),
    ":is(#dw-transfer-preview, #dw-revision-preview) div.dw-picked-file": ("background: #f8f9fa",),
    ":is(#dwTransferModal, #dwRevisionModal) .dw-progress": ("height: 20px",),
    ":is(#dwTransferModal, #dwRevisionModal) .dw-progress > .progress-bar": ("width: 0%",),
}


def _split(text: str, mark: str) -> list[str]:
    """괄호 밖의 구분 글자로만 가른다."""
    return [" ".join(part.split()) for part in re.split(mark + r"(?![^(]*\))", text) if part.strip()]


def _rules(text: str, around: str = "") -> list[Rule]:
    """(미디어 조건, 선택자, 선언들) 을 적힌 차례대로."""
    text, at, found = re.sub(r"/\*.*?\*/", "", text, flags=re.S), 0, []
    while (start := text.find("{", at)) >= 0:
        head, depth, end = " ".join(text[at:start].split()), 1, start + 1
        while depth:
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            end += 1
        body = text[start + 1:end - 1]
        if head.startswith("@"):
            found += _rules(body, f"{around}{head}")
        else:
            found += [(around, selector, tuple(_split(body, ";"))) for selector in _split(head, ",")]
        at = end
    return found


def _new_text() -> str:
    names = re.findall(r"@import '\./(.+?)'", (NEW / "detail.css").read_text(encoding="utf-8"))
    return "\n".join((NEW / name).read_text(encoding="utf-8") for name in names)


def test_rules_are_the_same() -> None:
    body = OLD.read_text(encoding="utf-8")
    old = _rules(body[body.index("<style>") + 7:body.index("</style>")])
    new = [(around, _KEPT_INSIDE.sub("", selector), said) for around, selector, said in _rules(_new_text())]
    added = [rule for rule in new if rule not in old]
    assert [rule for rule in old if rule not in new] == []
    assert [rule for rule in new if rule in old] == old
    assert {around + selector: said for around, selector, said in added} == ADDED


def test_every_piece_is_loaded_once() -> None:
    pieces = {path.name for path in NEW.glob("detail-*.css")}
    assert sorted(re.findall(r"@import '\./(.+?)'", (NEW / "detail.css").read_text(encoding="utf-8"))) == sorted(pieces)


@pytest.mark.parametrize(("old_name", "new_name"), [("drawing-item-link", "item-link"),
                                                    ("workbench-stray-files", "stray-files")])
def test_linked_files_keep_their_rules(old_name: str, new_name: str) -> None:
    old = (ROOT / f"static/css/contexts/drawing/{old_name}.css").read_text(encoding="utf-8")
    assert _rules((NEW / f"{new_name}.css").read_text(encoding="utf-8")) == _rules(old)
