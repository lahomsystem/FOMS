"""생산 불량 한 건을 새 표 ``production_defects`` 에 쓰는 곳(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §3-4 · §4-2).

알리기 길(``foms/api/production/orders.py`` ``api_production_defect``)의 주문 잠금 tx 안에서 부른다 — 차례는 §3-4 그대로:
줄 쓰기(:func:`record`, ``flush`` 로 번호) → 주문 안 기록 · 사건에 ``defect_id`` → 사건 번호 적기(:func:`link_event`). 사건 줄은 한 번
쓰고 다시 고치지 않는다(감사 원장). 같은 ``Idempotency-Key`` 로 다시 온 요청은 엔진이 영수증으로 돌려주고, 라우트가
:func:`find_by_request` 로 처음 줄을 찾아 같은 번호를 돌려준다(줄 · 사건 · 감사 0).

②단계 처리 표시(:func:`resolve`, §4-1 · §4-2 — 사장님 답 131 · 140 · 142): 처리 API(``foms/api/production/defects.py``)가 그 줄만 잠근
tx 안에서 부른다. 줄의 ``resolved_*`` 셋을 쓰거나 비우고 사건 한 줄(``PRODUCTION_DEFECT_RESOLVED`` · ``_UNRESOLVED``)을 더한다. 주문
줄 · ``structured_data`` · ``mutation_version`` 은 건드리지 않는다. 이미 그 상태면 아무것도 안 한다(사건 · 감사 0 — 감사는 라우트 몫).
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from models import Order, OrderEvent, ProductionDefect
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.drawing_factory import present_factories
from foms.services.production.defect_board import reporter_label
from foms.services.production.floor_alarm_reads import actor_factory
from foms.services.production_dashboard_display import (
    _production_first_item,
    _production_product_label,
    _production_spec_display,
)


def _cut(value: Any, size: int) -> Optional[str]:
    """글을 칸 길이로 자른다(빈 글은 None)."""
    text = str(value or "").strip()
    return text[:size] if text else None


def _product_label(sd: Any) -> Optional[str]:
    """알린 때의 품목 글 — 첫 화면 줄과 같은 함수("붙박이장 · W2400 × D600 × H2300"). 첫 화면 밖 주문을 그릴 때 쓴다."""
    first, items = _production_first_item(sd if isinstance(sd, dict) else {})
    return _cut(" · ".join(p for p in (_production_product_label(items), _production_spec_display(first)) if p), 200)


def _factory(user: Any, sd: Any) -> Optional[int]:
    """알린 때의 공장 — 생산팀 계정이면 계정 공장, 아니면 주문 도면이 한 공장뿐일 때 그 공장(섞이면 모름 = None).

    현장 알람이 반장을 고르는 차례(누른 사람 공장 → 주문 도면 공장)와 같다(``floor_alarm_rules._Case.factories``).
    """
    own = actor_factory(user)
    if own:
        return own
    present = present_factories(sd if isinstance(sd, dict) else {})
    return present[0] if len(present) == 1 else None


def record(sess: Any, order: Order, user: Any, reason: str, key: Optional[str],
           at: datetime.datetime) -> ProductionDefect:
    """불량 한 줄을 쓰고 ``flush`` 해 번호를 받는다(알리기 tx 안 — 커밋은 라우트가 한다).

    Args:
        sess: 알리기 tx 세션(주문 줄을 잠근 세션).
        order: 잠근 주문(손님 이름 · 품목 · 도면 공장을 읽는다 — 쿼리 0).
        user: 알린 사람(None 허용 — 이름 · 역할 · 공장 스냅샷).
        reason: 사유(사유 넷 가운데 하나 — 라우트가 먼저 거른다).
        key: :func:`~foms.services.production.defect_board.request_key` 값(열쇠 없는 옛 요청은 None).
        at: 알린 때(UTC naive — 주문 안 기록 ``at`` 과 같은 순간).

    Returns:
        번호가 매겨진 :class:`~models.ProductionDefect`.
    """
    sd = order.structured_data
    row = ProductionDefect(
        order_id=order.id, request_key=key, reason=reason, factory=_factory(user, sd),
        customer_name=_cut(order.customer_name, 120), product_label=_product_label(sd),
        reported_by_user_id=getattr(user, "id", None), reported_by_name=_cut(getattr(user, "name", None), 120),
        reported_by_label=_cut(reporter_label(user), 40), reported_at=at,
    )
    sess.add(row)
    sess.flush()
    return row


def link_event(sess: Any, row: ProductionDefect, event: OrderEvent) -> None:
    """사건(이미 ``sess.add`` 한 :class:`~models.OrderEvent`)을 ``flush`` 해 번호를 받고 줄의 ``event_id`` 에 적는다."""
    sess.flush()
    row.event_id = event.id


def find_by_request(db: Any, key: Optional[str]) -> Optional[ProductionDefect]:
    """같은 요청 열쇠로 쓴 줄(없거나 열쇠가 없으면 None) — 다시 온 요청에 처음 번호를 돌려줄 때."""
    if not key:
        return None
    return db.query(ProductionDefect).filter(ProductionDefect.request_key == key).one_or_none()


#: 처리 · 처리 취소 사건(주문 이력 · 감사 행위 코드 — 글 지도 ``foms/services/audit_message_display.py``).
RESOLVED_EVENT = "PRODUCTION_DEFECT_RESOLVED"
UNRESOLVED_EVENT = "PRODUCTION_DEFECT_UNRESOLVED"


def resolve(sess: Any, row: ProductionDefect, user: Any, done: bool, *, at: Optional[datetime.datetime] = None) -> bool:
    """처리 표시를 쓰거나(``done`` 참) 비운다 — 바뀌었으면 사건 한 줄을 더하고 True, 이미 그 상태면 아무것도 안 하고 False.

    처리한 사람이 아니어도 · 시간이 지나도 비울 수 있다(답 140 — 문은 라우트가 본다). 두 번째 처리는 처음 처리한 사람 · 때를
    덮지 않는다(§4-2). 커밋은 라우트가 한다.

    Args:
        sess: 처리 tx 세션(줄을 잠근 세션).
        row: 잠근 불량 줄.
        user: 누른 사람(이름 스냅샷 · 사건 행위자).
        done: True = [처리했어요], False = [처리 취소].
        at: 처리한 때(UTC naive, 없으면 지금 — 시험이 넣는다).

    Returns:
        줄이 바뀌었으면 True.
    """
    if (row.resolved_at is not None) == bool(done):
        return False
    if done:
        row.resolved_by_user_id = getattr(user, "id", None)
        row.resolved_by_name = _cut(getattr(user, "name", None), 120)
        row.resolved_at = at or now_utc_naive()
    else:
        row.resolved_by_user_id = row.resolved_by_name = row.resolved_at = None
    kind = RESOLVED_EVENT if done else UNRESOLVED_EVENT
    sess.add(OrderEvent(order_id=row.order_id, event_type=kind, created_by_user_id=getattr(user, "id", None),
                        payload={"defect_id": row.id, "reason": row.reason, "domain": "PRODUCTION_DOMAIN", "action": kind}))
    return True


__all__ = ["RESOLVED_EVENT", "UNRESOLVED_EVENT", "find_by_request", "link_event", "record", "resolve"]
