"""옛 상세와 새 상세가 그린 글에서 일부러 바꾼 자리를 같은 글로 바꾼다. 남은 글은 빈칸까지 같아야 한다."""

from __future__ import annotations

import re

#: 새 묶음으로 바꾼 것. 옛 파일 이름 → 새 묶음 이름.
_SAME_FILE = {
    "workbench-final-handover": "drawing-base-workbench-final-handover", "workbench-fix": "drawing-base-workbench-fix",
    "hotfix-factory-pick": "drawing-base-hotfix-factory-pick", "sheet-factory": "drawing-base-sheet-factory",
    "workbench-request-drawer": "drawing-base-workbench-request-drawer", "workbench-as": "drawing-base-workbench-as",
    "workbench-remake": "drawing-base-workbench-remake", "workbench-stray-files": "drawing-detail-stray-files",
    "drawing-item-link": "drawing-detail-item-link",
}
_SAME_SCRIPT = {
    "pen-final-ask": "drawing-base-pen-final",
    "drawing-fix-send": "drawing-base-fix-send", "drawing-fix-picks": "drawing-base-fix-picks", "as-room-push": "drawing-base-as-room-push",
    "hotfix-factory-pick": "drawing-base-hotfix-factory-pick", "sheet-factory": "drawing-base-sheet-factory",
    "drawing-customer-signal": "drawing-base-customer", "drawing-item-cancel": "drawing-base-items",
    "workbench-request-drawer-dismiss": "drawing-base-request-drawer", "workbench-transfer-fix": "drawing-detail-transfer-fix",
    "drawing-item-link": "drawing-detail-item-link", "order-change-banner": "drawing-detail-order-change",
    "drawing-stray-files": "drawing-detail-stray-files", "workbench-as": "drawing-detail-as", "workbench-as-files": "drawing-detail-as-files",
    "workbench-sheet-factory": "drawing-detail-sheet-factory", "drawing-handoff": "drawing-detail-handoff",
    "drawing-cancel-warn-mobile": "drawing-detail-cancel-warn-mobile", "foms-drawing-final-pen": "drawing-detail-final-pen",
    "workbench-drawing-fix": "drawing-detail-fix", "workbench-factory-request": "drawing-detail-factory-request",
    "workbench-remake": "drawing-detail-remake",
}
#: 다른 스크립트와 한 묶음이 되어 태그가 없어진 것.
_FOLDED = {"drawing-customer-send", "drawing-customer-send-self-sms", "drawing-ok-scope", "drawing-remove-one", "drawing-customer-ok",
           "drawing-revision-edit", "drawing-urgent-call-pc", "workbench-request-drawer-as", "workbench-request-drawer-date", "workbench-request-drawer",
           "workbench-request-drawer-live"}
_LINK = re.compile(r'<link rel="stylesheet" href="[^"]*/(?:css/contexts/drawing|dist)/(?P<name>[^"/?]+)\.css[^"]*">')
_SCRIPT = re.compile(r'[ \t]*<script[^>]*\ssrc="[^"]*/(?:js/drawing|js/foms|dist)/(?P<name>[^"/?]+)\.js[^"]*"[^>]*></script>\n?')
#: 펜 최종 확인의 확대 · 기록 스크립트는 새 묶음 안에 들어 있어 그 주소를 적던 속성 둘이 없다.
_PEN_EXTRAS = re.compile(r'\ndata-js-zoom="[^"]*/js/drawing/foms-drawing-final-pen-zoom\.js[^"]*"'
                         r'\ndata-js-note="[^"]*/js/drawing/foms-drawing-final-pen-note\.js[^"]*">')
_BODY_STYLE = re.compile(r"<style>\s*\.dw-detail-grid \{.*?</style>", re.S)
_BODY_SCRIPT = re.compile(r"<script[^>]*>\s*\(function \(\) \{\s*const _cfg = .*?</script>\n", re.S)

#: 누르거나 고를 때 하는 일. 옛 태그에 적힌 것 → 새 태그의 표시.
ACTS = {
    'onclick="openDrawingGatewayImageViewer(this.dataset.groupKey, Number(this.dataset.index))"': "open-picture",
    'onclick="openDetailAssignModal()"': "open-assign", 'onclick="toggleAllPendingCards()"': "toggle-all-pending",
    'onchange="toggleTransferTargetCards()"': "choose-mode", 'onclick="toggleDrawingTargetCard(this)"': "toggle-target",
    'onclick="selectAllTargetCards()"': "toggle-all-targets", 'onchange="handleTransferFilesChange(this)"': "choose-transfer-files",
    'onclick="toggleRevisionTargetCard(this)"': "toggle-revision-target", 'onclick="selectAllRevisionCards()"': "toggle-all-revision-targets",
    'onchange="handleRevisionFilesChange(this)"': "choose-revision-files",
}
#: 서버가 줄 앞 들여쓰기를 지우고 내보내므로 여기도 들여쓰기가 없다.
#: 태그에 적던 모양과, 그 자리에 붙인 클래스. 둘 가운데 하나만 걷어 낸다. 글이 이것과 다르면 견줄 때 걸린다.
_LOOKS = (
    ('m-1 shadow-sm"\nstyle="font-size: 0.65rem; z-index: 5; opacity: 0.9;">', 'm-1 shadow-sm dw-fixed-mark">'),
    ('border"\nstyle="font-size:calc(22px * var(--foms-fs, 1));">', 'border dw-no-picture">'),
    ('w-100"\nstyle="max-width: 18rem;">', 'w-100">'),
    ('<div class="erp-pro-card mb-3" style="overflow: visible;">\n<div class="card-body py-3" style="overflow: visible;">',
     '<div class="erp-pro-card mb-3 dw-order-head">\n<div class="card-body py-3">'),
    (' id="dw-transfer-target-wrap" style="display: none;">', ' id="dw-transfer-target-wrap">'),
    ('mb-2"\nstyle="border-color: #adb5bd; cursor: pointer; transition: all 0.2s;" tabindex', 'mb-2 dw-dropzone" tabindex'),
    ('<div class="progress" style="height: 20px;">', '<div class="progress dw-progress">'),
    ('role="progressbar" style="width: 0%">', 'role="progressbar">'),
)
_NAME_OLD = re.compile(r'(<div class="small text-truncate mt-1)((?: dfr-pen-name)?" title="[^"]*") style="max-width: 110px;">')


def _link(found: re.Match[str]) -> str:
    return f"<모양 {_SAME_FILE.get(found['name'], found['name'])}>"


def _script(found: re.Match[str]) -> str:
    name = found["name"]
    return "" if name in _FOLDED else f"<스크립트 {_SAME_SCRIPT.get(name, name)}>\n"


def without_moved(page: str) -> str:
    """일부러 바꾼 태그와 속성을 같은 글로 바꾼 화면."""
    page = _PEN_EXTRAS.sub(">", page)
    page = _BODY_STYLE.sub("<모양 drawing-detail>", page)
    page = _BODY_SCRIPT.sub("<스크립트 drawing-detail>\n", page)
    page = _SCRIPT.sub(_script, _LINK.sub(_link, page))
    page = re.sub(r">\n +(?=<모양 drawing-base-sheet-factory>)", ">\n", page)
    for old, new in ACTS.items():
        page = page.replace(old, f'data-dw-act="{new}"')
    for old, new in _LOOKS:
        page = page.replace(old, new)
    page = _NAME_OLD.sub(r"\1\2>", page)
    return re.sub(r"<!--.*?-->", "", page, flags=re.S)
