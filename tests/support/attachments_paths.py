"""첨부 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_ROUTES = "foms.api.files.order_routes"
_PERMISSIONS = "foms.services.order_attachment_permissions"
_TICKET = "foms.services.orders.upload_ticket"
_STORAGE = "foms.services.storage"

_NEW = "foms.areas.attachments"
_NEW_PERMISSIONS = f"{_NEW}.service.permissions"
_NEW_TICKET = f"{_NEW}.service.upload_ticket"

_CODE = {
    # 모듈째 쓰는 것
    "upload_routes": (_ROUTES, f"{_NEW}.service.upload"),
    # 올린 파일을 첨부로 적는 함수. 옛 코드에서는 주소마다 있고 새 코드에서는 하나다
    "write_upload": (f"{_ROUTES}:api_order_attachments_upload", f"{_NEW}.service.upload:save_attachment"),
    "write_direct_upload": ("foms.api.files.direct_upload:api_order_attachments_complete",
                            f"{_NEW}.service.upload:save_attachment"),
    "storage_delete_handler": ("foms.services.storage_delete_handler", f"{_NEW}.service.storage_delete"),
    "attachment_thumbnail": ("foms.services.order_attachment_thumbnail", f"{_NEW}.service.thumbnail"),
    "order_storage_cleanup": ("foms.services.order_storage_cleanup", f"{_NEW}.service.order_cleanup"),
    # 첨부 값을 읽고 확인하는 것
    "parse_as_kind": ("foms.api.files.common:parse_as_kind", f"{_NEW}.schemas.categories:parse_as_kind"),
    "parse_attachment_sort_order": ("foms.services.attachment_sort:parse_attachment_sort_order",
                                    f"{_NEW}.schemas.sort:parse_attachment_sort_order"),
    "resolve_as_log_ref": ("foms.api.files.common:resolve_as_log_ref", f"{_NEW}.service.shape:resolve_as_log_ref"),
    # 누가 첨부를 고칠 수 있는지
    "can_delete_order_attachment": (f"{_PERMISSIONS}:can_delete_order_attachment",
                                    f"{_NEW_PERMISSIONS}:can_delete_order_attachment"),
    "can_manage_order_attachments": (f"{_PERMISSIONS}:can_manage_order_attachments",
                                     f"{_NEW_PERMISSIONS}:can_manage_order_attachments"),
    "can_modify_order_attachment": (f"{_PERMISSIONS}:can_modify_order_attachment",
                                    f"{_NEW_PERMISSIONS}:can_modify_order_attachment"),
    "can_reorder_order_attachments": (f"{_PERMISSIONS}:can_reorder_order_attachments",
                                      f"{_NEW_PERMISSIONS}:can_reorder_order_attachments"),
    "user_may_reorder_attachments": (f"{_PERMISSIONS}:user_may_reorder_attachments",
                                     f"{_NEW_PERMISSIONS}:user_may_reorder_attachments"),
    # 올리기 표
    "UploadTicketError": (f"{_TICKET}:UploadTicketError", f"{_NEW_TICKET}:UploadTicketError"),
    "UploadTicketForbidden": (f"{_TICKET}:UploadTicketForbidden", f"{_NEW_TICKET}:UploadTicketForbidden"),
    "complete_ticket": (f"{_TICKET}:complete_ticket", f"{_NEW_TICKET}:complete_ticket"),
    "issue_ticket": (f"{_TICKET}:issue_ticket", f"{_NEW_TICKET}:issue_ticket"),
    "run_upload_expiry_scan_once": ("foms.services.upload_cleanup:run_upload_expiry_scan_once",
                                    f"{_NEW}.service.expiry:run_upload_expiry_scan_once"),
}

_PATCHES = {
    # 첨부 화면이 읽는 저장소. 새 코드는 부를 때마다 여기서 찾는다
    "get_storage": (f"{_ROUTES}:get_storage", f"{_STORAGE}:get_storage"),
    "direct_upload_get_storage": ("foms.api.files.direct_upload:get_storage", f"{_STORAGE}:get_storage"),
}

_TABLE = AreaPaths("attachments", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
