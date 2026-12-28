"""보안 로그 한 줄에 담긴 변경 목록을 화면에 보일 글로 바꾼다."""

from __future__ import annotations

from typing import Any

from foms.services.audit_message_display import describe_change, path_label

__all__ = ["change_lines"]


def change_lines(detail: Any) -> list[dict[str, Any]]:
    """부가정보의 ``changes`` 를 한 줄씩 푼다. 목록이 없으면 빈 목록이다.

    기록에는 경로만 남아 있고 이름은 읽을 때 붙인다. 그래서 이름을 고치면 지난 기록도 함께 고쳐진다.
    이름을 붙여 두지 않은 경로는 감추지 않고 경로 그대로 보인다.
    """
    if not isinstance(detail, dict):
        return []
    raw = detail.get("changes")
    if not isinstance(raw, list):
        return []

    rows: list[dict[str, Any]] = []
    for change in raw:
        if not isinstance(change, dict):
            continue
        rows.append({
            "label": path_label(str(change.get("path") or "")),
            "text": describe_change(change),
            "item": change.get("item"),
        })
    return rows
