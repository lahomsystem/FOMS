"""공지 시험이 부르는 이름이 옛 코드와 새 코드 어디에 있는지 적은 표."""

from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE: dict[str, tuple[str, str]] = {
    "KEY_RE": ("foms.services.notices.images:KEY_RE", "foms.areas.notice_board.service.images:KEY_RE"),
    "MAX_BYTES": ("foms.services.notices.images:MAX_BYTES", "foms.areas.notice_board.service.images:MAX_BYTES"),
    "NoticeImageError": ("foms.services.notices.images:NoticeImageError", "foms.areas.notice_board.service.images:NoticeImageError"),
    "redraw": ("foms.services.notices.images:redraw", "foms.areas.notice_board.service.images:redraw"),
    "store_image": ("foms.services.notices.images:store_image", "foms.areas.notice_board.service.images:store_image"),
    "thumb_key_for": ("foms.services.notices.images:thumb_key_for", "foms.areas.notice_board.service.images:thumb_key_for"),
    "NoticeInputError": ("foms.services.notices.payload:NoticeInputError", "foms.areas.notice_board.service.payload:NoticeInputError"),
    "clean_images": ("foms.services.notices.payload:clean_images", "foms.areas.notice_board.service.payload:clean_images"),
    "notice_summary": ("foms.services.notices.service:notice_summary", "foms.areas.notice_board.service.notices:notice_summary"),
    "visible_notices": ("foms.services.notices.service:visible_notices", "foms.areas.notice_board.service.notices:visible_notices"),
    "ack_notice": ("foms.services.notices.service:ack_notice", "foms.areas.notice_board.service.notices:ack_notice"),
    "mark_read": ("foms.services.notices.service:mark_read", "foms.areas.notice_board.service.notices:mark_read"),
    "create_notice": ("foms.services.notices.admin:create_notice", "foms.areas.notice_board.service.admin:create_notice"),
    "delete_notice": ("foms.services.notices.admin:delete_notice", "foms.areas.notice_board.service.admin:delete_notice"),
    "update_notice": ("foms.services.notices.admin:update_notice", "foms.areas.notice_board.service.admin:update_notice"),
    "dispatch_notice_push": ("foms.services.notices.push:dispatch_notice_push", "foms.areas.notice_board.service.push:dispatch_notice_push"),
    "sweep_due_notice_pushes": ("foms.services.notices.push:sweep_due_notice_pushes", "foms.areas.notice_board.service.push:sweep_due_notice_pushes"),
}

#: 가짜는 만든 파일이 아니라 그 이름을 읽어 쓰는 파일에 끼운다.
_PATCHES: dict[str, tuple[str, str]] = {
    "get_storage": (
        "foms.services.notices.images:get_storage",
        "foms.areas.notice_board.service.images:get_storage",
    ),
    "enqueue_push_for_notification": (
        "foms.services.notices.push:enqueue_push_for_notification",
        "foms.areas.notice_board.service.push:enqueue_push_for_notification",
    ),
    "send_push_for_notification": (
        "foms.services.notices.push:send_push_for_notification",
        "foms.areas.notice_board.service.push:send_push_for_notification",
    ),
}

#: 화면이 싣는 스크립트 · CSS 와 템플릿. dist 파일은 빌드 전이면 주소에 판 번호가 없어, 시험은 이름만 본다.
_FILES: dict[str, tuple[str, str]] = {
    "popup_script": ("js/foms/foms-notice-popup.js", "dist/notice-board.js"),
    "gallery_script": ("js/foms/foms-notice-gallery.js", "dist/notice-board.js"),
    "notice_style": ("css/components/foms-notice.css", "dist/notice-board.css"),
    "popup_template": ("templates/partials/shared/notice_popup.html", "templates/notice_board/popup.html"),
    "admin_list_script": ("js/admin/notices-list.js", "dist/notice-board-admin.js"),
    "admin_status_script": ("js/admin/notices-status.js", "dist/notice-board-admin.js"),
    "admin_form_script": ("js/admin/notices-form.js", "dist/notice-board-admin.js"),
    "admin_images_script": ("js/admin/notices-images.js", "dist/notice-board-admin.js"),
    "admin_draft_script": ("js/admin/notices-draft.js", "dist/notice-board-admin.js"),
    "admin_style": ("css/contexts/admin/notices.css", "dist/notice-board-admin.css"),
}

_TABLE = AreaPaths("notice_board", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """시험이 바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
