"""새 공용 틀이 싣는 묶음 하나가 옛 파일 무엇무엇을 대신하는지. 옛 파일 이름으로 보는 시험이 두 화면을 같은 말로 볼 때 쓴다.

표가 맞는지는 ``tests/areas/frame/test_old_tags.py`` 가 옛 화면과 새 화면을 함께 그려 견준다.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from types import ModuleType
from typing import Any

from foms.areas.frame import menu as new_menu
from foms.services.common import menu_choice as old_menu
from tests.support.area_paths import AREAS_ENV
from tests.support.asset_urls import hashed_asset_ref, in_use

_TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
_FOMS, _RUNTIME, _COMMON = "js/foms/", "js/runtime/", "js/common/"
_PARTS, _BASE = "css/components/", "css/foundation/"
_ERP = f"{_BASE}erp-pro/"

#: 메뉴 없이 뜨는 화면의 바탕.
_BARE = (
    f"{_BASE}foms-tokens.css",
    *(f"{_ERP}{name}.css" for name in (
        "01-intro-tokens", "02-base-layout", "03-card-pipeline", "04-filter-table-badges-buttons", "05-date-through-toast",
        "06-mobile-print-utilities", "07-forms-responsive-filters")),
)
#: 새 묶음 → 옛 파일(옛 화면이 싣던 차례).
OLD_FILES: dict[str, tuple[str, ...]] = {
    "add-to-home.js": (f"{_FOMS}a2hs-prompt.js",),
    "as-kind-toggle.js": (f"{_FOMS}as-kind-toggle.js",),
    "bottom-nav.js": (f"{_FOMS}bottom-nav-shell.js",),
    "common-form.js": (f"{_RUNTIME}script.js",),
    "drawing-alert.js": (f"{_FOMS}foms-drawing-alert.js",),
    "fragment-loader.js": (f"{_FOMS}fragment-loader.js",),
    "graft-cells.js": (f"{_FOMS}graft-cells.js",),
    "haptic.js": (f"{_FOMS}haptic.js",),
    "inspect-open.js": (f"{_COMMON}inspect-photo-open.js",),
    "inspect-viewer.js": (f"{_COMMON}inspect-photo-viewer.js",),
    "kv-copy.js": (f"{_FOMS}kv-copy.js",),
    "lightbox.js": (f"{_FOMS}lightbox.js",),
    "mine-only.js": (f"{_FOMS}erp-mine-only.js",),
    "mobile-select.js": ("js/components/foms-mobile-select.js",),
    "nav.js": ("js/global-nav-runtime.js",),
    "offline-queue.js": (f"{_FOMS}offline-queue.js",),
    "partner-filter.js": (f"{_FOMS}partner-order-filter.js",),
    "phone-shell.js": (f"{_RUNTIME}erp-mobile-shell.js",),
    "photo-capture.js": (f"{_FOMS}photo-capture.js",),
    "preview-bridge.js": (f"{_FOMS}attachment-preview-modal-bridge.js",),
    "preview-open.js": (f"{_FOMS}erp-attachment-preview-open.js",),
    "preview-zoom.js": (f"{_FOMS}attachment-preview-zoom.js",),
    "qr-scan.js": (f"{_FOMS}foms-qr-scan.js",),
    "reason-sheet.js": (f"{_FOMS}foms-reason-sheet.js",),
    "release-watch.js": (f"{_RUNTIME}foms-release-watch.js",),
    "save-image.js": (f"{_RUNTIME}save-image.js",),
    "schedule-map.js": (f"{_COMMON}foms-schedule-map.js",),
    "scroll-stuck.js": (f"{_FOMS}scroll-stuck-probe.js",),
    "shell.js": (f"{_RUNTIME}erp-shell.js",),
    "side-sheet.js": (f"{_FOMS}tablet-side-sheet.js",),
    "split.js": (f"{_FOMS}split-shell.js",),
    "speed.js": (f"{_FOMS}rum-baseline.js",),
    "sub-nav-sticky.js": ("js/erp-sub-nav-sticky.js",),
    "sync.js": (f"{_FOMS}sync.js",),
    "tablet-rail.js": (f"{_FOMS}tablet-rail-nav.js",),
    "toast.js": (f"{_FOMS}alpine-store.js",),
    "triage-badge.js": (f"{_FOMS}foms-nav-triage-badge.js",),
    "view-settings.js": tuple(f"{_FOMS}{name}.js" for name in ("visual-viewport", "theme", "ui-zoom", "font-scale", "tablet-density-toggle")),
    "voice-input.js": (f"{_FOMS}voice-input.js",),
    "wide-surface.js": (f"{_RUNTIME}foms-wide-surface-recover.js",),
    "write.js": (f"{_FOMS}foms-write.js",),
    "badges.css": (f"{_PARTS}foms-sync-badge.css", f"{_PARTS}foms-qr-scan.css"),
    "bare.css": _BARE,
    "base.css": (f"{_BASE}style-pro-max.css", f"{_PARTS}foms-theme-toggle.css", f"{_PARTS}foms-ui-zoom.css", *_BARE),
    "date-picker.css": (f"{_PARTS}foms-flatpickr-theme.css",),
    "day-strip.css": (f"{_PARTS}foms-tablet-day-strip.css",),
    "drawing-alert.css": (f"{_PARTS}foms-drawing-alert.css",),
    "erp.css": (
        *(f"{_ERP}{name}.css" for name in (
            "09-mobile-erp-optimization", "10-erp-mobile-v2-shell", "11-queue-family-mobile", "12-runtime-shell-loading",
            "13-foms-shell-bridge", "14-drawing-ok-scope")),
        f"{_BASE}erp-pro.css",
    ),
    "graft-cells.css": (f"{_PARTS}foms-graft-cells.css",),
    "heroes.css": (f"{_PARTS}foms-v2-domain-heroes.css",),
    "inspect-viewer.css": (f"{_PARTS}foms-inspect-viewer.css",),
    "marks.css": (f"{_PARTS}foms-change-reason.css", f"{_PARTS}foms-channel-mark.css"),
    "partner.css": (f"{_BASE}style-pro-max.css", *_BARE),
    "parts.css": ("css/foms/photo-capture.css", f"{_PARTS}foms-sticky-action-bar.css", f"{_PARTS}foms-mobile-select.css"),
    "phone-actions.css": tuple(f"{_PARTS}foms-{name}.css" for name in ("alpine-toast", "lightbox", "swipe-actions", "a2hs-bar")),
    "phone-camera.css": (f"{_PARTS}foms-as-camera.css",),
    "phone-cards.css": (
        f"{_BASE}foms-shell.css",
        *(f"{_PARTS}foms-{name}.css" for name in ("buttons", "form-field", "chip-strip", "mobile-filter-bar", "queue-card-v2")),
    ),
    "phone-drawing.css": (f"{_PARTS}foms-drawing-mobile.css", f"{_PARTS}foms-drawing-mobile-card.css"),
    "phone-nav.css": (f"{_PARTS}foms-bottom-nav.css",),
    "phone-only.css": (f"{_BASE}foms-mobile-v2-surfaces-hide.css",),
    "phone-split.css": (f"{_BASE}foms-split-view.css", f"{_PARTS}foms-kv-row.css"),
    "reason-sheet.css": (f"{_PARTS}foms-reason-sheet.css",),
    "tablet.css": (f"{_BASE}foms-tablet-landscape.css", f"{_PARTS}foms-tablet-side-sheet.css"),
    "tablet-screens.css": tuple(f"{_BASE}foms-tablet-{name}.css" for name in ("drawing-gallery", "drawing-detail", "rail", "as-compare", "construction")),
}
#: 옛 틀에서는 파일이 아니라 템플릿 속 줄이던 것. 옛 이름이 없어 그대로 둔다.
INLINE_BEFORE = frozenset({
    "tail.js", "socket.js", "htmx.js", "header.css", "nav-extra.css", "phone-first.css", "image-viewer.css",
})

_TAG = re.compile(r"<script\b[^>]*\bsrc=\"[^\"]*\"[^>]*></script>|<link\b[^>]*\brel=\"stylesheet\"[^>]*>")
#: 묶음을 아직 만들지 않은 곳(CI 의 둘째 토막부터)에서는 버전 숫자가 붙지 않는다.
_ADDRESS = re.compile(r'(src|href)="/static/dist/frame-([a-z-]+\.(?:js|css))(?:\?v=[0-9a-f]{12})?"')


def with_old_tags(html: str) -> str:
    """새 묶음을 싣는 줄을 그 묶음이 대신하는 옛 파일들의 줄로 펼친다. 옛 화면은 그대로 돌려준다.

    모듈은 ``defer`` 와 같은 때에 도니 ``defer`` 로 적는다. 표에도 ``INLINE_BEFORE`` 에도 없는 묶음이 나오면 멈춘다.
    """
    def spread(match: re.Match[str]) -> str:
        tag = match[0]
        address = _ADDRESS.search(tag)
        if address is None or address[2] in INLINE_BEFORE:
            return tag
        kind = address[1]
        plain = tag.replace(' type="module"', "").replace("></script>", " defer></script>") if ' type="module"' in tag else tag
        return "\n".join(plain.replace(address[0], f'{kind}="/static/{hashed_asset_ref(old)}"') for old in OLD_FILES[address[2]])

    return _TAG.sub(spread, html)


def _is_new() -> bool:
    return "frame" in os.environ.get(AREAS_ENV, "").split(",")


def app_shell_template() -> str:
    """휴대폰 틀이 맨 끝에 부르는 템플릿. 이 자리만 대역으로 바꾸는 시험이 쓴다."""
    return "frame/shell/app_shell.html" if _is_new() else "partials/shared/foms_app_shell.html"


def erp_page_scripts() -> str:
    """/erp/ 로 시작하는 주소에서만 화면 맨 아래에 싣는 스크립트 줄들. 새 틀은 이 줄들을 딴 파일에 두고 같은 조건으로 부른다."""
    only_here = "{% if request.path.startswith('/erp/') %}"
    name = "frame/scripts.html" if _is_new() else "partials/shared/layout_scripts.html"
    layout = in_use((_TEMPLATES / name).read_text(encoding="utf-8"))
    block = layout[layout.index(only_here):].split("{% endif %}", 1)[0]
    if not _is_new():
        return block
    page = "frame/scripts/erp_page.html"
    assert block.removeprefix(only_here).strip() == f"{{% include '{page}' %}}"
    return in_use((_TEMPLATES / page).read_text(encoding="utf-8"))


def phone_first_style() -> str:
    """휴대폰 화면이 뜨자마자 먹어야 하는 꾸밈. 옛 틀은 화면 속 스타일 줄이고 새 틀은 파일이다."""
    return "dist/frame-phone-first.css" if _is_new() else 'id="foms-mobile-v2-critical-css"'


def old_shell_scripts() -> frozenset[str]:
    """갈림 줄의 옛쪽에만 있어, 스위치를 켜면 휴대폰 틀이 더는 싣지 않는 스크립트."""
    names = ("alpine-store", "bottom-nav-shell", "haptic", "lightbox", "voice-input")
    return frozenset() if _is_new() else frozenset(f"{_FOMS}{name}.js" for name in names)


def menu_code() -> ModuleType:
    """메뉴를 정하는 코드. 권한이나 AS 탭 판정을 가짜로 바꿀 때는 이 모듈의 이름을 바꿔야 실제로 쓰인다."""
    return new_menu if _is_new() else old_menu


def menu_state() -> Any:
    """메뉴 코드가 들고 있는 팀 기본값. 아직 안 읽었으면 ``None``."""
    return new_menu._Remembered.state if _is_new() else old_menu._STATE


def set_menu_state(state: Any) -> None:
    """팀 기본값 기억을 시험이 정한 값으로 바꾼다."""
    if _is_new():
        new_menu._Remembered.state = state
    else:
        old_menu._STATE = state


def menu_read_call() -> str:
    """팀 기본값을 읽을 때 DB 세션에서 부르는 함수 이름. DB 읽기를 막는 시험이 이 이름을 바꾼다."""
    return "get" if _is_new() else "query"
