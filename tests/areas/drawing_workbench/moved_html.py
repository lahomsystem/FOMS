"""옛 템플릿과 새 템플릿이 그린 글에서 일부러 바꾼 자리를 걷어 낸다. 남은 글은 한 글자도 달라지면 안 된다."""

from __future__ import annotations

import re

_LINK = r'<link rel="stylesheet" href="[^"]*/(?:css/contexts/drawing/%s|dist/drawing-\w+-%s)[^"]*">'
#: 새 구역으로 옮긴 CSS. 자리는 그대로 두고 이름만 같게 적는다.
_SHEETS = ("workbench-board-b4|workbench-board-b4", "workbench-remake|workbench-remake", "handover-badge|handover-badge",
           "workbench-fix|workbench-fix", "workbench-request-drawer|workbench-request-drawer")
#: 옛것은 태그 안에 적고, 새것은 파일로 싣는 목록의 모양.
_LIST_STYLE = re.compile(r'<style>\s*/\* 테이블: 컬럼이.*?</style>|<link rel="stylesheet" href="[^"]*/dist/drawing-workbench-(?:dashboard|after-first-open)\.css[^"]*">', re.S)
_SCRIPT = re.compile(r'<script[^>]*src="[^"]*/(?:js/(?:drawing|foms)|dist)/(?P<name>[^"?]+)\.js[^"]*"[^>]*></script>')
#: 여러 스크립트가 한 묶음이 된 것. 묶음의 마지막 것만 남긴다.
_FOLDED = {"workbench-board-data", "workbench-board-render", "workbench-board-actions", "workbench-request-drawer-as", "workbench-request-drawer-date",
           "workbench-request-drawer", "workbench-request-drawer-live"}
_SAME_SCRIPT = {
    "workbench-board-as-search": "drawing-workbench-board", "workbench-dashboard": "drawing-workbench-dashboard",
    "workbench-request-drawer-dismiss": "drawing-base-request-drawer", "drawing-fix-send": "drawing-base-fix-send",
    "pen-final-ask": "drawing-base-pen-final",
    "tablet-drawing-gallery": "drawing-workbench-tablet-gallery", "tablet-drawing-review": "drawing-workbench-tablet-review",
}
#: 태그에 적던 모양은 CSS 로, 누르는 일은 data-* 로 옮겼다. 글이 이것과 다르면 걷어 내지 않는다.
_ON_TAG = (
    ' style="position: sticky; top: 70px; z-index: 100;"', ' style="width: 40px;"', ' style="cursor:pointer;"', ' style="font-size:1.6rem;"',
    ' onclick="openBatchAssignModal()"', ' onclick="clearAllSelections()"', ' onclick="toggleSelectAll(this)"',
    ' onclick="event.stopPropagation();"', ' onchange="updateBatchBar()"',
    " data-dw-assign-picked", " data-dw-pick-none", " data-dw-pick-all", " data-dw-stay", " data-dw-pick",
)
_ASSIGN_ONE = re.compile(r'\s+onclick="(?:event\.preventDefault\(\); )?event\.stopPropagation\(\); openSingleAssignModal\((\d+)\)"|\s+data-dw-assign-order="(\d+)"')


def _script(found: re.Match[str]) -> str:
    name = found["name"]
    return "" if name in _FOLDED else f"<스크립트 {_SAME_SCRIPT.get(name, name)}>"


def without_moved(page: str) -> str:
    """일부러 바꾼 태그와 속성을 같은 글로 바꾼 화면. 빈칸은 하나로 줄인다."""
    page = _LIST_STYLE.sub("", page)
    for names in _SHEETS:
        old, new = names.split("|")
        page = re.sub(_LINK % (rf"{old}\.css", rf"(?:workbench-)?{new.removeprefix('workbench-')}\.css"), f"<모양 {old}>", page)
    page = _SCRIPT.sub(_script, page)
    page = _ASSIGN_ONE.sub(lambda found: f" <담당 {found[1] or found[2]}>", page)
    for piece in _ON_TAG:
        page = page.replace(piece, "")
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r">\s+<", "> <", page))
