"""공유 링크 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_ROUTES = "foms.api.share"
_TOKEN = "foms.services.order_share"
_HISTORY = "foms.services.order_share_history"
_AUTO = "foms.services.orders.regional_auto_share"
_BUNDLE = "foms.services.orders.share_bundle_send"

_NEW = "foms.areas.share"
_SHEET = f"{_NEW}.service.sheet"

_CODE = {
    # 모듈째 쓰는 것
    "regional_auto_share": ("foms.services.orders.regional_auto_share", f"{_NEW}.service.regional_auto_share"),
    "regional_auto_share_worker": ("foms.services.orders.regional_auto_share_worker",
                                   f"{_NEW}.service.regional_auto_share_worker"),
    "share_bundle_send": ("foms.services.orders.share_bundle_send", f"{_NEW}.service.bundle_send"),
    "share_consult": ("foms.services.share_consult", f"{_NEW}.service.consult"),
    "share_sms_fallback": ("foms.api.share_sms_fallback", f"{_NEW}.service.consult_sms"),
    "time": (f"{_ROUTES}:time", f"{_NEW}.service.send_record:time"),
    # 공유 열쇠
    "SNAPSHOT_KINDS": (f"{_TOKEN}:SNAPSHOT_KINDS", f"{_NEW}.schemas.token:SNAPSHOT_KINDS"),
    "SNAPSHOT_TOO_LARGE_MSG": (f"{_TOKEN}:SNAPSHOT_TOO_LARGE_MSG", f"{_NEW}.schemas.token:SNAPSHOT_TOO_LARGE_MSG"),
    "SnapshotTooLargeError": (f"{_TOKEN}:SnapshotTooLargeError", f"{_NEW}.schemas.token:SnapshotTooLargeError"),
    "VERIFY_EXPIRED": (f"{_TOKEN}:VERIFY_EXPIRED", f"{_NEW}.schemas.token:VERIFY_EXPIRED"),
    "VERIFY_NOT_FOUND": (f"{_TOKEN}:VERIFY_NOT_FOUND", f"{_NEW}.schemas.token:VERIFY_NOT_FOUND"),
    "VERIFY_OK": (f"{_TOKEN}:VERIFY_OK", f"{_NEW}.schemas.token:VERIFY_OK"),
    "VERIFY_REVOKED": (f"{_TOKEN}:VERIFY_REVOKED", f"{_NEW}.schemas.token:VERIFY_REVOKED"),
    "_SNAPSHOT_ITEM_KEYS": (f"{_TOKEN}:_SNAPSHOT_ITEM_KEYS", f"{_NEW}.schemas.token:SNAPSHOT_ITEM_KEYS"),
    "hash_token": (f"{_TOKEN}:hash_token", f"{_NEW}.schemas.token:hash_token"),
    "build_estimate_snapshot": (f"{_TOKEN}:build_estimate_snapshot",
                                f"{_NEW}.service.snapshot:build_estimate_snapshot"),
    "create_share_token": (f"{_TOKEN}:create_share_token", f"{_NEW}.service.token:create_share_token"),
    "record_view": (f"{_TOKEN}:record_view", f"{_NEW}.queries.token:record_view"),
    "revoke_token": (f"{_TOKEN}:revoke_token", f"{_NEW}.queries.token:revoke_token"),
    "verify_token": (f"{_TOKEN}:verify_token", f"{_NEW}.queries.token:verify_token"),
    # 손님 화면이 붙잡는 오류
    "CaughtSnapshotTooLargeError": (f"{_TOKEN}:SnapshotTooLargeError",
                                    f"{_NEW}.service.customer_target:SnapshotTooLargeError"),
    # 본 기록
    "SOURCE_LIVE": (f"{_HISTORY}:SOURCE_LIVE", f"{_NEW}.schemas.history:SOURCE_LIVE"),
    "SOURCE_STORED": (f"{_HISTORY}:SOURCE_STORED", f"{_NEW}.schemas.history:SOURCE_STORED"),
    "content_hash": (f"{_HISTORY}:content_hash", f"{_NEW}.schemas.history:content_hash"),
    "bundle_build_estimate_snapshot": (f"{_TOKEN}:build_estimate_snapshot",
                                       f"{_NEW}.service.bundle_send:build_estimate_snapshot"),
    "record_snapshot_view": (f"{_HISTORY}:record_snapshot_view", f"{_NEW}.service.history:record_snapshot_view"),
    # 도면 합본
    "_SHEET_GAP": (f"{_ROUTES}:_SHEET_GAP", f"{_SHEET}:_SHEET_GAP"),
    "_SHEET_GATE": (f"{_ROUTES}:_SHEET_GATE", f"{_SHEET}:_SHEET_GATE"),
    "_SHEET_MAX_PIXELS": (f"{_ROUTES}:_SHEET_MAX_PIXELS", f"{_SHEET}:_SHEET_MAX_PIXELS"),
    "_SHEET_MAX_WIDTH": (f"{_ROUTES}:_SHEET_MAX_WIDTH", f"{_SHEET}:_SHEET_MAX_WIDTH"),
    "_SHEET_POOL_NAME": (f"{_ROUTES}:_SHEET_POOL_NAME", f"{_SHEET}:_SHEET_POOL_NAME"),
    "_compose_drawing_sheet": (f"{_ROUTES}:_compose_drawing_sheet", f"{_SHEET}:_compose_drawing_sheet"),
    "_compose_sheet_job": (f"{_ROUTES}:_compose_sheet_job", f"{_SHEET}:_compose_sheet_job"),
    "_flatten_image": (f"{_ROUTES}:_flatten_image", f"{_SHEET}:_flatten_image"),
    "_collect_drawing_files": (f"{_ROUTES}:_collect_drawing_files",
                               f"{_NEW}.service.drawing_files:collect_drawing_files"),
    # 보내기
    "api_share_send_alimtalk": (f"{_ROUTES}:api_share_send_alimtalk", f"{_NEW}.routes.send:api_share_send_alimtalk"),
    "api_share_send_sms": (f"{_ROUTES}:api_share_send_sms", f"{_NEW}.routes.send:api_share_send_sms"),
    "lock_order_row": (f"{_ROUTES}:lock_order_row", f"{_NEW}.service.send_record:lock_order_row"),
    # 보낸 뒤 주문 줄을 잠그고 흔적을 남기는 함수. 새 코드는 알림톡과 문자가 하나를 함께 쓴다
    "alimtalk_trace": (f"{_ROUTES}:api_share_send_alimtalk", f"{_NEW}.service.send_record:finish_send"),
    "sms_trace": (f"{_ROUTES}:api_share_send_sms", f"{_NEW}.service.send_record:finish_send"),
    "share_link_message": (f"{_ROUTES}:share_link_message", f"{_NEW}.service.send_text:share_link_message"),
    "_BOTH_TEMPLATE_ENV_PREFIX": (f"{_ROUTES}:_BOTH_TEMPLATE_ENV_PREFIX",
                                  f"{_NEW}.service.send_variables:_BOTH_TEMPLATE_ENV_PREFIX"),
}

_PATCHES = {
    # 도면을 읽는 저장소. 새 코드는 부를 때마다 여기서 찾는다
    "get_storage": (f"{_ROUTES}:get_storage", "foms.services.storage:get_storage"),
    # 도면 합본
    "_SHEET_MAX_PIXELS": (f"{_ROUTES}:_SHEET_MAX_PIXELS", f"{_SHEET}:_SHEET_MAX_PIXELS"),
    "_SHEET_MAX_WIDTH": (f"{_ROUTES}:_SHEET_MAX_WIDTH", f"{_SHEET}:_SHEET_MAX_WIDTH"),
    "_SHEET_WAIT_SECONDS": (f"{_ROUTES}:_SHEET_WAIT_SECONDS", f"{_SHEET}:_SHEET_WAIT_SECONDS"),
    "_flatten_image": (f"{_ROUTES}:_flatten_image", f"{_SHEET}:_flatten_image"),
    "run_cpu_dedicated": (f"{_ROUTES}:run_cpu_dedicated", f"{_SHEET}:run_cpu_dedicated"),
    "_build_sheet_png": (f"{_ROUTES}:_build_sheet_png", f"{_NEW}.routes.customer:build_sheet_png"),
    # 받는 크기 한도는 묶음 받기와 합본이 저마다 읽는다
    "zip_max_total_bytes": (f"{_ROUTES}:_ZIP_MAX_TOTAL_BYTES", f"{_NEW}.service.zip:ZIP_MAX_TOTAL_BYTES"),
    "sheet_max_total_bytes": (f"{_ROUTES}:_ZIP_MAX_TOTAL_BYTES", f"{_SHEET}:ZIP_MAX_TOTAL_BYTES"),
    # 보내기
    "lock_order_row": (f"{_ROUTES}:lock_order_row", f"{_NEW}.service.send_record:lock_order_row"),
    "load_erp_shipment_settings": ("foms.services.orders.share_send_variables:load_erp_shipment_settings",
                                   f"{_NEW}.service.send_variables:load_erp_shipment_settings"),
    # 손님 화면이 견적서를 만들고 본 기록을 남기는 자리
    "build_estimate_snapshot": (f"{_TOKEN}:build_estimate_snapshot",
                                f"{_NEW}.service.customer_target:build_estimate_snapshot"),
    "bundle_build_estimate_snapshot": (f"{_TOKEN}:build_estimate_snapshot",
                                       f"{_NEW}.service.bundle_send:build_estimate_snapshot"),
    "record_snapshot_view": (f"{_HISTORY}:record_snapshot_view",
                             f"{_NEW}.service.customer_target:record_snapshot_view"),
    # 워커는 아직 옛 모듈을 부른다
    "worker_current_transfer_marker": (f"{_AUTO}:current_transfer_marker", f"{_AUTO}:current_transfer_marker"),
    "worker_is_enabled": (f"{_AUTO}:is_enabled", f"{_AUTO}:is_enabled"),
    "worker_notify_admin_send_failed": (f"{_AUTO}:notify_admin_send_failed", f"{_AUTO}:notify_admin_send_failed"),
    # 첨부 올리기 · 지방 공유 버튼 · 실측 화면은 이 구역 밖이라 늘 옛 모듈을 읽는다
    "upload_enqueue_auto_bundle_send": (f"{_AUTO}:enqueue_auto_bundle_send", f"{_AUTO}:enqueue_auto_bundle_send"),
    "dashboard_build_share_status": (f"{_AUTO}:build_share_status", f"{_AUTO}:build_share_status"),
    "button_send_bundle_alimtalk": (f"{_BUNDLE}:send_bundle_alimtalk", f"{_BUNDLE}:send_bundle_alimtalk"),
    "button_record_failure_after_rollback": (f"{_BUNDLE}:record_failure_after_rollback",
                                             f"{_BUNDLE}:record_failure_after_rollback"),
}

_FILES = {
    # 고객 화면이 부르는 파일과 템플릿(static · templates 폴더 아래 경로)
    "CONTRACT_CSS": ("css/orders/foms-share-contract.css", "dist/share-contract.css"),
    "CONTRACT_JS": ("js/orders/share-contract.js", "dist/share-contract.js"),
    "VIEW_TEMPLATE": ("orders/share_view.html", "share/drawing.html"),
}

_TABLE = AreaPaths("share", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
