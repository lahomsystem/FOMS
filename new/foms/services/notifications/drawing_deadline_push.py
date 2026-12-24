"""도면 마감 알림(``DRAWING_DEADLINE_DUE``) — 종류 이름 · 제목 셋 · 누르면 여는 곳 · 폰 배너 글.

알림을 만드는 곳은 :mod:`foms.services.notifications.drawing_deadline_alert`. 이 파일은 폰 알림(``push_sender``)과
벨 목록 링크(``foms.api.notifications``)가 함께 읽는 작은 조각만 둔다(설계서
``docs/specs/2026-11-22-production-drawing-arrival-upgrade_SPEC.md`` §9-4 · §9-5).

폰 배너는 알림 줄의 글(본문)을 읽지 않는다 — 제목이 이 파일의 세 글 가운데 하나일 때만 그 글에 맞는 폰 제목을 쓰고,
본문은 ``고객 #번호 · …`` 로 새로 만든다(돈 · 전화 · 주소 없음). 폰 글은 합니다체다(설계서 2026-12-17 §4-1).
"""

from __future__ import annotations

from typing import Any, Tuple

NOTIFICATION_TYPE = "DRAWING_DEADLINE_DUE"

#: 마감 날 아침 칸 · 저녁 칸 · 마감 뒤 일하는 날 아침(§9-4 · §9-7).
TITLE_MORNING = "오늘 도면 마감이에요"
TITLE_EVENING = "도면 마감 — 아직 안 내려왔어요"
TITLE_LATE = "도면 마감이 지났어요"
TITLES = (TITLE_MORNING, TITLE_EVENING, TITLE_LATE)
#: 제목을 모를 때(옛 줄 · 손으로 만든 줄)의 폰 제목.
GENERIC_TITLE = "도면 마감 알림"

#: 폰 제목 · 본문(합니다체). 알림 줄 제목(위 세 글)은 그대로 두고 폰에 나가는 글만 이 표로 만든다.
_PUSH_TITLE = {
    TITLE_MORNING: "오늘 도면 마감입니다",
    TITLE_EVENING: "도면 마감 — 아직 안 내려왔습니다",
    TITLE_LATE: "도면 마감이 지났습니다",
}
_PUSH_BODY = {
    TITLE_MORNING: "오늘까지 도면이 생산으로 내려와야 합니다",
    TITLE_EVENING: "도면이 아직 생산으로 안 내려왔습니다",
    TITLE_LATE: "도면 마감이 지났습니다",
}
_PUSH_BODY_GENERIC = "도면 마감 확인이 필요합니다"


def is_drawing_deadline_type(notification_type: Any) -> bool:
    """도면 마감 알림 종류인가(대소문자 · 앞뒤 빈칸 무관)."""
    return str(notification_type or "").strip().upper() == NOTIFICATION_TYPE


def drawing_deadline_deep_link(order_id: Any) -> str:
    """누르면 여는 곳 = 도면 작업실 그 주문(까닭 다섯 가운데 넷 — 그리기 · 고치기 · 담당 정하기 · 고객컨펌 완료 — 을 거기서 한다).

    Args:
        order_id: 주문 번호(없으면 도면 작업실 목록).

    Returns:
        같은 출처 경로.
    """
    try:
        oid = int(order_id) if order_id else 0
    except (TypeError, ValueError):
        oid = 0
    return f"/erp/drawing-workbench/{oid}" if oid > 0 else "/erp/drawing-workbench"


def drawing_deadline_push_text(title: Any, order_id: Any, customer_name: str) -> Tuple[str, str]:
    """폰 배너 (제목, 본문). 제목은 알려진 세 글에만 맞는 폰 제목을 쓰고, 본문은 ``고객 #번호 · 고정 글`` 로 만든다.

    Args:
        title: 알림 줄 제목(이 파일의 :data:`TITLES` 가운데 하나여야 맞는 글을 쓴다).
        order_id: 주문 번호.
        customer_name: 배너용 고객 이름(이미 다듬은 값 — 비면 ``주문 #번호``).

    Returns:
        ``('오늘 도면 마감입니다', '김가짜 #12 · 오늘까지 도면이 생산으로 내려와야 합니다')`` 꼴.
    """
    known = str(title or "") if str(title or "") in TITLES else ""
    name = str(customer_name or "").strip()
    try:
        oid = int(order_id) if order_id else 0
    except (TypeError, ValueError):
        oid = 0
    lead = f"{name} #{oid} · " if name and oid else f"주문 #{oid} · " if oid else f"{name} · " if name else ""
    return _PUSH_TITLE.get(known, GENERIC_TITLE), lead + _PUSH_BODY.get(known, _PUSH_BODY_GENERIC)


__all__ = [
    "GENERIC_TITLE",
    "NOTIFICATION_TYPE",
    "TITLES",
    "TITLE_EVENING",
    "TITLE_LATE",
    "TITLE_MORNING",
    "drawing_deadline_deep_link",
    "drawing_deadline_push_text",
    "is_drawing_deadline_type",
]
