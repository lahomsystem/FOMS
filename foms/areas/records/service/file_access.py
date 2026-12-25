"""파일 열람 기록 화면에 넘길 값을 만든다."""

from __future__ import annotations

import json
from typing import Any

from foms.areas.records.queries import logs as log_queries
from foms.services.audit_message_display import action_label
from models import AccessLog

__all__ = ["access_log_row", "screen_values", "summarize_user_agent"]

# 브라우저를 알아보는 글자와 이름. 차례가 중요하다. Edge · 삼성 인터넷 · Opera 는 Chrome 글자도 함께 달고 있어 먼저 본다.
_BROWSERS = (
    ("Edg/", "Edge"),
    ("SamsungBrowser/", "Samsung Internet"),
    ("OPR/", "Opera"),
    ("Chrome/", "Chrome"),
    ("Firefox/", "Firefox"),
    ("Version/", "Safari"),
)
# 기기를 알아보는 글자와 이름. Android 는 Linux 글자도 함께 달고 있어 먼저 본다.
_PLATFORMS = (
    ("Windows NT", "Windows"),
    ("Android", "Android"),
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Mac OS X", "macOS"),
    ("Linux", "Linux"),
)
# 알아보지 못한 브라우저 정보를 보여 줄 길이.
_UNKNOWN_AGENT_LENGTH = 40


def screen_values(db: log_queries.Db, filters: dict[str, Any], page: int) -> dict[str, Any]:
    """조건으로 거른 한 쪽과, 거르는 칸에 띄울 후보를 모은다."""
    shown = log_queries.page_of(log_queries.access_logs(db, filters), page)
    users = log_queries.every_user(db)
    return {
        **shown,
        "rows": [access_log_row(entry) for entry in shown["logs"]],
        "filters": filters,
        "action_options": log_queries.FILE_ACCESS_ACTIONS,
        "users": users,
        "user_map": {user.id: user for user in users},
    }


def access_log_row(log_entry: AccessLog) -> dict[str, Any]:
    """파일 열람 기록 한 줄을 화면에 보일 값으로 푼다.

    ``detail`` 이 빈 예전 기록은 ``additional_data`` 의 글을 읽는다.
    읽지 못한 글은 감추지 않고 ``raw`` 로 그대로 넘긴다.
    """
    payload: Any = log_entry.detail
    raw = log_entry.additional_data or ""
    if not isinstance(payload, dict) and raw:
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            payload = None
    if not isinstance(payload, dict):
        return {"log": log_entry, "storage_key": None, "order_id": None,
                "suppressed": None, "raw": raw or None}

    order_id = payload.get("order_id")
    return {
        "log": log_entry,
        "storage_key": payload.get("storage_key"),
        "order_id": order_id if isinstance(order_id, int) else None,
        "suppressed": payload.get("suppressed"),
        # 화면에 자리가 없는 값이 들어 있으면 원문을 함께 보여 준다.
        "raw": raw if set(payload) - {"storage_key", "order_id", "suppressed"} else None,
        "user_agent_short": summarize_user_agent(log_entry.user_agent),
        "action_label": action_label(log_entry.action),
    }


def summarize_user_agent(raw: str | None) -> str:
    """긴 브라우저 정보를 ``Chrome 150 · Windows`` 처럼 줄인다. 알아보지 못하면 앞부분을 그대로 보인다."""
    if not raw:
        return ""
    agent = raw.strip()
    platform = next((label for token, label in _PLATFORMS if token in agent), "")
    known = " · ".join(filter(None, (_browser_of(agent), platform)))
    return known or agent[:_UNKNOWN_AGENT_LENGTH]


def _browser_of(agent: str) -> str:
    """브라우저 이름과 큰 버전 번호. 알아보지 못하면 빈 글이다."""
    for token, label in _BROWSERS:
        _, found, rest = agent.partition(token)
        if found:
            return f"{label} {_leading_digits(rest)}".strip()
    return ""


def _leading_digits(text: str) -> str:
    digits = ""
    for char in text:
        if not char.isdigit():
            break
        digits += char
    return digits
