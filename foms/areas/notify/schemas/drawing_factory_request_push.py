"""공장이 도면을 고쳐 달라고 하면 알린다."""

from __future__ import annotations

from typing import Any, Tuple

from foms.services.production.nav_target import PRODUCTION_CHANGES_HREF

REQUEST_TYPE = "DRAWING_FACTORY_REQUEST"
REJECTED_TYPE = "DRAWING_FACTORY_REQUEST_REJECTED"
TYPES = (REQUEST_TYPE, REJECTED_TYPE)

#: 알림 제목 — 폰 배너 제목 앞머리도 같은 글.
REQUEST_TITLE = "공장 도면 수정 요청"
REJECTED_TITLE = "도면 수정 요청 반려"
_TITLES = {REQUEST_TYPE: REQUEST_TITLE, REJECTED_TYPE: REJECTED_TITLE}

#: 배너 본문 — 알림 글의 앞 문장(대상 · 사유는 싣지 않는다).
_BODIES = {REQUEST_TYPE: "공장 도면 수정 요청이 접수되었습니다", REJECTED_TYPE: "도면 수정 요청이 반려되었습니다"}


def _norm(notification_type: Any) -> str:
    return str(notification_type or "").strip().upper()


def _order_number(order_id: Any) -> int:
    """주문 번호. 없거나 숫자로 못 읽으면 0."""
    try:
        return int(order_id) if order_id else 0
    except (TypeError, ValueError):
        return 0


def is_factory_request_type(notification_type: Any) -> bool:
    """공장 도면 수정 요청 알림 두 종류 중 하나인가(대소문자 · 앞뒤 빈칸 무관)."""
    return _norm(notification_type) in TYPES


def factory_request_deep_link(notification_type: Any, order_id: Any) -> str:
    """누르면 여는 곳 — 요청은 도면 작업실 그 주문 요청사항 칸, 반려는 생산 첫 화면 '바뀐 것' 탭의 그 주문 줄.

    Args:
        notification_type: 알림 종류. order_id: 주문 번호(요청 알림에 없으면 도면 작업실 목록).
    """
    oid = _order_number(order_id)
    if _norm(notification_type) == REJECTED_TYPE:
        # 생산 첫 화면이 ``order`` 를 읽어 그 주문 줄을 짚는다(templates/production/partials/home_changes.html).
        return f"{PRODUCTION_CHANGES_HREF}&order={oid}" if oid > 0 else PRODUCTION_CHANGES_HREF
    return f"/erp/drawing-workbench/{oid}?tab=requests" if oid > 0 else "/erp/drawing-workbench"


def factory_request_push_text(notification_type: Any, order_id: Any, customer_name: str) -> Tuple[str, str]:
    """폰 배너 (제목, 본문) — ``('공장 도면 수정 요청', '김가짜 #12 · 공장 도면 수정 요청이 접수되었습니다')`` 꼴.

    Args:
        notification_type: 알림 종류(두 종류 중 하나). order_id: 주문 번호. customer_name: 다듬은 고객 이름(비면 ``주문 #번호``).
    """
    kind = _norm(notification_type)
    head = _TITLES.get(kind, REQUEST_TITLE)
    body = _BODIES.get(kind, _BODIES[REQUEST_TYPE])
    name = str(customer_name or "").strip()
    oid = _order_number(order_id)
    lead = f"{name} #{oid} · " if name and oid else f"주문 #{oid} · " if oid else f"{name} · " if name else ""
    return head, lead + body


__all__ = [
    "REJECTED_TITLE", "REJECTED_TYPE", "REQUEST_TITLE", "REQUEST_TYPE", "TYPES", "factory_request_deep_link",
    "factory_request_push_text", "is_factory_request_type",
]
