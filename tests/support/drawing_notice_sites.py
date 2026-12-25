"""도면 구역의 새 코드에서 알림 종류가 실행 중에 정해지는 자리. {파일: 그 자리가 만드는 종류}"""

from __future__ import annotations

DRAWING_SITES: dict[str, set[str]] = {
    "foms/areas/drawing_as/service/drawing_notify.py": {"AS_DRAWING", "AS_DRAWING_REQUEST", "AS_DRAWING_TRANSFERRED",
                                                        "AS_DRAWING_REVISION"},
    "foms/areas/drawing_agent/queries/notice.py": {"DRAWING_AGENT_NOTE"},
    "foms/areas/drawing_base/service/notice_rows.py": {"DRAWING_HANDED_TO_PRODUCTION", "DRAWING_FILE_REMOVED",
                                                      "DRAWING_CUSTOMER_CONFIRMED"},
    "foms/areas/drawing_confirm/queries/receipt.py": {"DRAWING_CUSTOMER_CONFIRMED"},
    "foms/areas/drawing_confirm/queries/revision.py": {"DRAWING_REVISION", "DRAWING_REVISION_CANCELLED"},
    "foms/areas/drawing_confirm/service/revision_notify.py": {"DRAWING_REVISION", "DRAWING_REVISION_CANCELLED"},
}
