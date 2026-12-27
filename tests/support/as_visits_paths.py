"""AS 방문 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

import importlib
from collections.abc import Iterable, Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

from tests.support.area_paths import ROOT, AreaPaths, FilePlace

_ORDERS = "foms.services.orders"
_CONTENT = "foms.services.as_content_safety"
_CYCLE = f"{_ORDERS}.as_cycle_service"
_LOG = f"{_ORDERS}.as_log"
_API = "foms.api.cs.as_orders"
_FAULT_API = "foms.api.cs.as_fault_routes"
_SERVICE = "foms.areas.as_visits.service"
_ROUTES = "foms.areas.as_visits.routes"


#: 밑줄만 떼면 그 파일의 다른 이름과 겹쳐서 따로 지은 이름.
_NEW_NAMES = {
    "_as_billing_state_text": "billing_state_answer",
    "_idempotency_key": "read_idempotency_key",
    "_request_hash": "hash_request",
    "_scope_hash": "hash_scope",
    "_lifecycle": "lifecycle_of",
    "_sales_delivery_expr": "sales_delivery_flag_expr",
    "_undo_before": "undo_snapshot",
    "_user_name": "staff_name",
    "_scoped": "rounds_of_cycle",
}


def name_in(module: ModuleType, old_name: str) -> str:
    """옛 코드의 이름을 그 모듈에서는 무엇이라고 부르는지 준다. 없으면 빈 글이다.

    새 코드에서는 다른 파일이 부르는 이름의 밑줄을 뗐다.

    Args:
        module: 옛 모듈이나 새 모듈.
        old_name: 옛 코드에서 쓰는 이름.
    """
    names = (old_name, _NEW_NAMES.get(old_name, old_name.lstrip("_")))
    return next((name for name in names if hasattr(module, name)), "")


def same_names(old: str, new: str, names: str) -> dict[str, tuple[str, str]]:
    """이름은 그대로이고 모듈만 바뀐 것들의 자리를 표에 넣을 꼴로 준다. 새 모듈에 없는 이름은 밑줄을 뗀 새 이름으로 찾는다.

    Args:
        old: 옛 모듈.
        new: 새 모듈.
        names: 빈칸으로 띄어 적은 이름들.
    """
    module = importlib.import_module(new)
    return {name: (f"{old}:{name}", f"{new}:{name_in(module, name) or name}") for name in names.split()}


def file_places(moved: Mapping[str, Iterable[str]]) -> dict[str, FilePlace]:
    """옛 파일마다 (옛 자리, 새 자리)를 준다. 새 파일이 아직 다 없으면 옛 파일을 새 자리로 쓴다.

    Args:
        moved: 옛 파일 경로와, 그 내용을 나눠 가진 새 파일 경로들. 경로는 저장소 맨 위에서 적는다.
    """
    places: dict[str, FilePlace] = {}
    for old, paths in moved.items():
        new = tuple(paths)
        ready = all((ROOT / path).is_file() for path in new)
        places[old] = ((old,), new if ready else (old,))
    return places


_CODE = {
    # 모듈을 통째로 받아 쓰는 시험
    "as_axis_read": (f"{_ORDERS}.as_axis_read", f"{_SERVICE}.axis"),
    "as_content_safety": (_CONTENT, f"{_SERVICE}.content"),
    "as_log": (_LOG, f"{_SERVICE}.log"),
    "log_route": (_API, f"{_SERVICE}.log_edit"),
    # AS 내용 글
    **same_names(
        _CONTENT,
        f"{_SERVICE}.content",
        "_SANITIZE_CACHE_MAX_INPUT as_content_html_to_text combined_as_content_text"
        " load_structured_data_dict_or_raise sanitize_as_content_html",
    ),
    **same_names(
        f"{_ORDERS}.as_content_text",
        f"{_SERVICE}.content_text",
        "as_factory_text as_reception_text current_as_content_text",
    ),
    # AS 기록
    **same_names(
        _LOG,
        f"{_SERVICE}.log",
        "AS_LOG_TEXT_MAX append_client_log append_system_log append_verdict_log append_completion_log append_production_log"
        " build_as_log_entry coerce_client_log_type current_as_round migrate_legacy_into_log",
    ),
    **same_names(_LOG, f"{_SERVICE}.log_view", "build_as_timeline_view decorate_entry latest_client_log_text"),
    # AS 한 건
    **same_names(
        _CYCLE,
        f"{_SERVICE}.status",
        "AS_NONE AS_RECEIVED AS_IN_PROGRESS AS_COMPLETED current_cycle cycle_status",
    ),
    **same_names(
        _CYCLE,
        f"{_SERVICE}.cycle_rules",
        "_visit_projection project_current_as_cycle"
        " POLICY_AS_REGISTER POLICY_AS_SCHEDULE POLICY_AS_UNSCHEDULE POLICY_AS_START POLICY_AS_COMPLETE POLICY_AS_REOPEN"
        " POLICY_AS_CLEAR_COMPLETED_DATE POLICY_AS_CANCEL",
    ),
    **same_names(
        _CYCLE,
        f"{_SERVICE}.cycle_register",
        "WORKERS_KEPT_ON_REGISTER_STAGE_CODES clears_workers_on_register register_as_cycle",
    ),
    **same_names(
        _CYCLE,
        f"{_SERVICE}.cycle_steps",
        "schedule_as_cycle unschedule_as_cycle start_as_cycle complete_as_cycle reopen_as_cycle",
    ),
    **same_names(
        f"{_ORDERS}.as_cycle_view",
        f"{_SERVICE}.cycle_view",
        "as_cycle_detail_payload current_cycle_ordinal cycle_summary",
    ),
    # 새 코드도 옛 오류 클래스를 그대로 쓴다.
    "ASCycleError": (f"{_CYCLE}:ASCycleError", f"{_CYCLE}:ASCycleError"),
    # 접수 취소 · 방문 없이 끝내기
    **same_names(
        f"{_ORDERS}.as_cycle_cancel",
        f"{_SERVICE}.cycle_cancel",
        "DRAWING_OPEN_MESSAGE NOT_RECEIVED_MESSAGE PRIOR_UNKNOWN_MESSAGE",
    ),
    **same_names(
        f"{_ORDERS}.as_cancel_policy", f"{_SERVICE}.cancel_policy", "as_cancel_allowed user_may_cancel_as"
    ),
    **same_names(
        f"{_ORDERS}.as_no_visit_policy",
        f"{_SERVICE}.no_visit_policy",
        "CLOSE_NO_VISIT_FORBIDDEN_MESSAGE NOT_OPEN_MESSAGE NO_VISIT_KEY as_close_no_visit_allowed as_no_visit_closed",
    ),
    **same_names(f"{_ORDERS}.as_close_no_visit", f"{_SERVICE}.close_no_visit", "NO_VISIT_LABEL"),
    # 나간 사람 · 방문 가능 여부 · 하자 · 늦은 날
    **same_names(
        f"{_ORDERS}.as_assignees",
        f"{_SERVICE}.assignees",
        "append_assignee build_history_line note_assign_on_change seal_assignees",
    ),
    **same_names(
        f"{_ORDERS}.as_availability",
        f"{_SERVICE}.availability",
        "as_availability_label get_as_availability normalize_as_availability",
    ),
    **same_names(f"{_ORDERS}.as_fault", f"{_SERVICE}.fault", "is_fault"),
    **same_names(f"{_ORDERS}.as_late_day", f"{_SERVICE}.late_day", "is_as_day_after_construction"),
    # 일정 연결
    **same_names(
        f"{_ORDERS}.as_schedule_link",
        f"{_SERVICE}.schedule_link",
        "LINK_PATH SOURCE_NEARBY SOURCE_SHIPMENT ack_link clear_link evaluate_drift read_link relink write_link",
    ),
    # 사진을 붙일 AS 자리
    **same_names(
        f"{_ORDERS}.as_upload_anchor",
        f"{_SERVICE}.upload_anchor",
        "AS_UPLOAD_PARK_FLAG lock_as_upload_anchor mark_reception_photos peek_as_upload_anchor",
    ),
    # 주소를 받는 쪽
    **same_names(
        _API,
        "foms.areas.as_visits.schemas.policies",
        "POLICY_AS_BILLING POLICY_AS_LOG_APPEND POLICY_AS_VERDICT POLICY_AS_LOG_PATCH POLICY_AS_LOG_DELETE"
        " POLICY_AS_REREGISTER POLICY_AS_SCHEDULE_LINK POLICY_AS_SALES_DELIVERY",
    ),
    **same_names(_API, f"{_SERVICE}.receipts", "_request_hash _scope_hash"),
    **same_names(_API, f"{_ROUTES}.register_run", "get_today_kst"),
    # 블루프린트 객체는 주소를 등록하는 옛 자리에 남는다.
    "erp_orders_as_bp": (f"{_API}:erp_orders_as_bp", f"{_API}:erp_orders_as_bp"),
}

#: 만든 모듈이 아니라 그 이름을 읽어 쓰는 모듈을 적는다.
_PATCHES = {
    **same_names(_API, f"{_ROUTES}.log", "erp_edit_required"),
    **same_names(_API, f"{_ROUTES}.register", "erp_construction_edit_required"),
    **same_names(_API, f"{_ROUTES}.register_run", "notify_installer_assigned get_today_kst"),
    **same_names(_API, f"{_ROUTES}.register", "push_as_room_after_register close_before_as_register"),
    **same_names(_API, f"{_ROUTES}.log", "_load_active_order get_user_by_id ensure_as_upload_anchor_on_order"),
    **same_names(_FAULT_API, f"{_ROUTES}.fault", "can_edit_erp is_accounting_or_admin"),
    # 옛 코드는 한 모듈에서 다 읽고, 새 코드는 기록 쓰기와 접수가 따로 읽는다.
    "log_route_sanitize": (f"{_API}:sanitize_as_content_html", f"{_SERVICE}.log_edit:sanitize_as_content_html"),
    "register_sanitize": (f"{_API}:sanitize_as_content_html", f"{_ROUTES}.register_run:sanitize_as_content_html"),
    **same_names(_LOG, f"{_SERVICE}.log", "now_utc_naive new_as_log_id"),
    "BeautifulSoup": (f"{_CONTENT}:BeautifulSoup", f"{_SERVICE}.content:BeautifulSoup"),
    "_run_as_command": (f"{_CYCLE}:_run_as_command", f"{_SERVICE}.cycle_steps:run_as_command"),
}

_NEW = "foms/areas/as_visits"
_PARTIALS = "templates/cs/partials"
_NEW_TEMPLATES = "templates/as_visits"

_TABLE = AreaPaths(
    "as_visits",
    _CODE,
    _PATCHES,
    file_places(
        {
            "foms/services/as_content_safety.py": [f"{_NEW}/service/content.py"],
            "foms/services/orders/as_log.py": [f"{_NEW}/service/log.py", f"{_NEW}/service/log_view.py"],
            "foms/api/cs/as_orders.py": [
                *(f"{_NEW}/service/{name}.py" for name in ("receipts", "save", "billing", "billing_text", "log_edit")),
                f"{_NEW}/schemas/register.py",
                f"{_NEW}/queries/measurement_ref.py",
                f"{_NEW}/service/sales_delivery.py",
                *(
                    f"{_NEW}/service/{name}.py"
                    for name in ("register_values", "register_records", "register_ledger")
                ),
                *(
                    f"{_NEW}/routes/{name}.py"
                    for name in (
                        "answers",
                        "register_run",
                        "register_answer",
                        "register",
                        "pieces",
                        "billing",
                        "visit",
                        "log",
                        "ref_order",
                        "log_save",
                        "schedule_link_plan",
                        "schedule_link",
                        "sales_delivery_plan",
                        "sales_delivery",
                    )
                ),
                f"{_NEW}/service/log_change.py",
            ],
            f"{_PARTIALS}/as_card_macros.html": [
                f"{_NEW_TEMPLATES}/macros_cells.html",
                f"{_NEW_TEMPLATES}/macros_history.html",
            ],
            f"{_PARTIALS}/as_timeline_cell_partial.html": [f"{_NEW_TEMPLATES}/timeline_cell.html"],
            f"{_PARTIALS}/as_timeline_entry_partial.html": [f"{_NEW_TEMPLATES}/timeline_entry.html"],
            f"{_PARTIALS}/as_billing_badge_partial.html": [f"{_NEW_TEMPLATES}/billing_badge.html"],
        }
    ),
)

#: 라우트와 템플릿 안에 적히는 템플릿 이름.
_NAMES_IN_PAGE = AreaPaths(
    "as_visits",
    {},
    {},
    {
        "cs/partials/as_timeline_cell_partial.html": (
            "cs/partials/as_timeline_cell_partial.html",
            "as_visits/timeline_cell.html",
        ),
    },
)

#: 이 표에 적힌 옛 파일 경로.
FILE_NAMES = frozenset(_TABLE.files)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def name_in_page(old_name: str) -> str:
    """코드에 적힌 옛 템플릿 이름을 적으면 지금 시험할 코드에 적힌 이름을 준다."""
    return _NAMES_IN_PAGE.get(old_name)


def files(old_path: str) -> list[Path]:
    """옛 파일 경로를 적으면 지금 시험할 파일들을 차례대로 준다."""
    return [ROOT / path for path in _TABLE.get(old_path)]


def source(old_path: str) -> str:
    """옛 파일 경로를 적으면 지금 시험할 파일들의 글을 이어서 준다."""
    return "\n".join(path.read_text(encoding="utf-8") for path in files(old_path))
