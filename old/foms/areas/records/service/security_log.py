"""보안 로그 화면에 넘길 값을 만든다."""

from __future__ import annotations

import json
from typing import Any

from foms.areas.records.queries import changes as change_queries
from foms.areas.records.queries import logs as log_queries
from foms.areas.records.service.changes import change_lines
from foms.services.audit_message_display import action_label, describe_field_change, humanize_message
from models import SecurityLog

__all__ = ["screen_values", "security_log_row"]


def screen_values(db: log_queries.Db, filters: dict[str, Any], page: int) -> dict[str, Any]:
    """조건으로 거른 한 쪽과, 거르는 칸에 띄울 후보를 모은다."""
    found = change_queries.filter_by_change(db, log_queries.security_logs(db, filters), filters)
    shown = log_queries.page_of(found, page)
    action_options = log_queries.recent_actions(db)
    changed_field_options = change_queries.recent_change_fields(db)
    users = log_queries.every_user(db)
    customer_names = log_queries.customer_names_of(db, shown["logs"])
    return {
        **shown,
        "rows": [security_log_row(entry, customer_names) for entry in shown["logs"]],
        "filters": filters,
        "action_options": action_options,
        "changed_field_options": changed_field_options,
        "users": users,
        "user_map": {user.id: user for user in users},
    }


def security_log_row(entry: SecurityLog, customer_names: dict[int, str]) -> dict[str, Any]:
    """보안 로그 한 줄을 화면에 보일 값으로 푼다.

    사람이 읽기 좋게 바꾼 글과 기록에 남은 글을 함께 넘긴다. 둘이 다르면 화면이 기록 원문도 보여 준다.
    """
    detail = entry.detail if isinstance(entry.detail, dict) else {}
    message = entry.message or ""
    display = _field_change_text(entry, detail, customer_names)
    if display is None:
        display = humanize_message(entry.message, customer_names)
    lines = change_lines(detail)
    return {
        "log": entry,
        "display": display,
        "raw_message": message,
        "changed": display != message,
        "detail_text": _detail_text(entry.detail),
        "action_label": action_label(entry.action),
        "detail_keys": len(detail),
        "changes": lines,
        "change_total": int(detail.get("change_count") or len(lines)),
        "change_truncated": int(detail.get("truncated") or 0),
    }


def _field_change_text(entry: SecurityLog, detail: dict[str, Any], customer_names: dict[int, str]) -> str | None:
    """주문의 한 칸만 바꾼 기록이면 '무엇을 무엇으로' 바꿨는지 글로 만든다. 그 밖의 기록이면 None 이다."""
    if not _tells_one_change(entry, detail):
        return None
    return describe_field_change(
        order_id=entry.target_id,
        field=str(detail["field"]),
        after=detail.get("after"),
        before=detail.get("before"),
        has_before="before" in detail,
        customer_name=detail.get("customer_name") or customer_names.get(entry.target_id),
        order_type=detail.get("order_type"),
    )


def _tells_one_change(entry: SecurityLog, detail: dict[str, Any]) -> bool:
    """부가정보만으로 글을 만들 수 있는지 본다.

    값 없이 칸 이름만 남은 예전 기록으로 글을 만들면 지운 적 없는 값이 '(지움)'으로 보인다.
    변경 목록이 따로 있는 기록은 저장할 때 적은 글을 쓴다.
    """
    has_values = "after" in detail or "before" in detail
    has_order = entry.target_type == "order" and entry.target_id
    return bool(detail.get("field") and has_values and "changes" not in detail and has_order)


def _detail_text(detail: Any) -> str:
    """부가정보를 줄을 나눈 JSON 글로 만든다. 없으면 빈 글이다.

    한글이 ``\\uXXXX`` 로 보이지 않게 그대로 둔다. 태그 막기는 템플릿의 자동 escape 가 맡는다.
    """
    if not isinstance(detail, dict) or not detail:
        return ""
    try:
        return json.dumps(detail, ensure_ascii=False, indent=2, sort_keys=True)
    except (TypeError, ValueError):
        # JSON 으로 못 바꾸는 값이 섞여도 기록은 보여야 한다.
        return repr(detail)
