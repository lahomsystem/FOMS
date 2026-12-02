"""생산 불량 한 건을 새 표 ``production_defects`` 에 쓰는 곳(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §3-4 · §4-2).

알리기 길(``foms/api/production/orders.py`` ``api_production_defect``)의 주문 잠금 tx 안에서 부른다 — 차례는 §3-4 그대로:
줄 쓰기(:func:`record`, ``flush`` 로 번호) → 주문 안 기록 · 사건에 ``defect_id`` → 사건 번호 적기(:func:`link_event`). 사건 줄은 한 번
쓰고 다시 고치지 않는다(감사 원장). 같은 ``Idempotency-Key`` 로 다시 온 요청은 엔진이 영수증으로 돌려주고, 라우트가
:func:`find_by_request` 로 처음 줄을 찾아 같은 번호를 돌려준다(줄 · 사건 · 감사 0).

②단계 처리 표시(:func:`resolve`, §4-1 · §4-2 — 사장님 답 131 · 140 · 142): 처리 API(``foms/api/production/defects.py``)가 그 줄만 잠근
tx 안에서 부른다. 줄의 ``resolved_*`` 셋을 쓰거나 비우고 사건 한 줄(``PRODUCTION_DEFECT_RESOLVED`` · ``_UNRESOLVED``)을 더한다. 주문
줄 · ``structured_data`` · ``mutation_version`` 은 건드리지 않는다. 이미 그 상태면 아무것도 안 한다(사건 · 감사 0 — 감사는 라우트 몫).

③단계 메모 · 사진(§2-2 · §3-4 · §3-5 · §4-1 · §4-3 — 사장님 답 132 · 139): 알리기 몸의 ``memo`` · ``attachment_id`` 를 :func:`read_extra` 가
읽고(스위치 꺼짐에 오면 400 ``DISABLED`` · 100자 넘으면 ``MEMO_TOO_LONG``), 첨부는 주문 잠금 아래에서 :func:`photo_gate` 가 본다(그 주문 ·
'생산' 분류 · 그림 · 안 지움 · 요청한 사람이 올림 · 다른 불량에 안 붙음 — 쿼리 1, 사진이 없으면 0). 잠금 아래라 같은 주문에 두 사람이
같은 첨부를 동시에 붙일 수 없다. 메모 글은 새 표 줄에만 — 사건 · 감사에는 ``has_memo`` · ``has_photo`` 참 · 거짓만(:meth:`Extra.flags`).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Optional

from models import Order, OrderAttachment, OrderEvent, ProductionDefect
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.drawing_factory import present_factories
from foms.services.production.defect_board import MEMO_MAX, extra_on, reporter_label
from foms.services.production.floor_alarm_reads import actor_factory
from foms.services.production.part_mark_gates import Gate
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


#: 거절 코드 · 글(설계서 §4-3 — 화면 말투 해요체).
DISABLED = "DISABLED"
MEMO_TOO_LONG = "MEMO_TOO_LONG"
MEMO_BAD = "MEMO_BAD"
PHOTO_BAD = "PHOTO_BAD"
_DISABLED_TEXT = "지금은 사진과 메모를 넣을 수 없어요. 화면을 다시 열어 주세요."
_MEMO_TOO_LONG_TEXT = f"메모는 {MEMO_MAX}자까지 적을 수 있어요."
_MEMO_BAD_TEXT = "메모 값이 올바르지 않아요."
_PHOTO_BAD_TEXT = "사진을 다시 찍어 주세요."
#: 불량 사진 첨부 분류 — 주문 첨부 '생산' 칸(사장님 답 144 "같이 보이게").
PHOTO_CATEGORY = "production"


@dataclass(frozen=True)
class Extra:
    """알리기 몸의 메모 · 사진(:func:`read_extra` 결과). ``on`` = 알리기 창 스위치가 켜진 채 읽었는지(사건 · 감사 표지를 실을지)."""

    memo: Optional[str] = None
    attachment_id: Optional[int] = None
    on: bool = False

    def flags(self) -> dict[str, bool]:
        """사건 · 감사에 싣는 참 · 거짓 둘(메모 글은 싣지 않는다 — §3-4). 스위치 꺼짐이면 빈 dict(사건 내용 꼴 그대로)."""
        return {"has_memo": self.memo is not None, "has_photo": self.attachment_id is not None} if self.on else {}


def _attachment_id(value: Any) -> Optional[int]:
    """첨부 번호 — 양의 정수(숫자 글 포함)만. 참 · 거짓 · 소수 · 0 이하는 None(= 잘못된 값)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
        return number if number > 0 else None
    return None


def read_extra(payload: dict[str, Any]) -> tuple[Extra, Optional[Gate]]:
    """알리기 몸의 ``memo`` · ``attachment_id`` 를 읽는다(쿼리 0). 메모는 한 줄로(줄바꿈 · 겹친 빈칸 → 빈칸 하나, 앞뒤 빈칸 뺌).

    빈 메모 · 빈 사진(None · '')은 '없음'이다. 둘 다 없으면 스위치와 상관없이 지금 알리기 그대로. 하나라도 있는데 스위치가 꺼졌으면
    400 ``DISABLED``(조용히 버리지 않는다 — 설계서 §4-1), 메모가 글이 아니면 ``MEMO_BAD``, 100자 넘으면 ``MEMO_TOO_LONG``, 첨부 번호가
    양의 정수가 아니면 ``PHOTO_BAD``.

    Args:
        payload: 알리기 요청 몸(dict).

    Returns:
        ``(Extra, None)`` 또는 ``(Extra(), 거절 Gate)``.
    """
    raw_memo, raw_photo = payload.get("memo"), payload.get("attachment_id")
    if raw_memo is not None and not isinstance(raw_memo, str):
        return Extra(), Gate(400, MEMO_BAD, _MEMO_BAD_TEXT)
    memo = " ".join((raw_memo or "").split())
    has_photo = raw_photo is not None and raw_photo != ""
    on = extra_on()
    if not memo and not has_photo:
        return Extra(on=on), None
    if not on:
        return Extra(), Gate(400, DISABLED, _DISABLED_TEXT)
    if len(memo) > MEMO_MAX:
        return Extra(), Gate(400, MEMO_TOO_LONG, _MEMO_TOO_LONG_TEXT)
    photo = _attachment_id(raw_photo) if has_photo else None
    if has_photo and photo is None:
        return Extra(), Gate(400, PHOTO_BAD, _PHOTO_BAD_TEXT)
    return Extra(memo=memo or None, attachment_id=photo, on=True), None


def photo_gate(sess: Any, order_id: int, attachment_id: Optional[int], user_id: Any) -> Optional[Gate]:
    """불량 사진으로 붙일 수 있는 첨부인지 — 주문 잠금 아래에서 부른다(쿼리 1, 사진이 없으면 0).

    붙일 수 있는 첨부 = 그 주문 · '생산' 분류 · 그림 · 안 지움 · 요청한 사람이 올림 · 다른 불량 줄에 아직 안 붙음(설계서 §4-1).
    지운 첨부는 전역 거르개(``attachment_visibility``)가 읽기에서 빼지만, 여기서도 ``deleted_at`` 을 직접 본다.
    같은 열쇠로 다시 온 요청은 엔진이 먼저 영수증으로 돌려주므로 여기까지 오지 않는다(처음 요청의 줄을 '이미 붙음'으로 막지 않는다).

    Args:
        sess: 알리기 tx 세션.
        order_id: 알리는 주문.
        attachment_id: :func:`read_extra` 의 첨부 번호(None = 사진 없음).
        user_id: 요청한 사람 번호.

    Returns:
        막으면 400 ``PHOTO_BAD`` Gate, 붙일 수 있으면 None.
    """
    if attachment_id is None:
        return None
    found = (sess.query(OrderAttachment, ProductionDefect.id)
             .outerjoin(ProductionDefect, ProductionDefect.attachment_id == OrderAttachment.id)
             .filter(OrderAttachment.id == attachment_id).first())
    att, used = found if found is not None else (None, None)
    ok = (att is not None and used is None and att.deleted_at is None and att.order_id == order_id
          and att.category == PHOTO_CATEGORY and att.file_type == "image"
          and att.user_id is not None and user_id is not None and int(att.user_id) == int(user_id))
    return None if ok else Gate(400, PHOTO_BAD, _PHOTO_BAD_TEXT)


def record(sess: Any, order: Order, user: Any, reason: str, key: Optional[str],
           at: datetime.datetime, extra: Extra = Extra()) -> ProductionDefect:
    """불량 한 줄을 쓰고 ``flush`` 해 번호를 받는다(알리기 tx 안 — 커밋은 라우트가 한다).

    Args:
        sess: 알리기 tx 세션(주문 줄을 잠근 세션).
        order: 잠근 주문(손님 이름 · 품목 · 도면 공장을 읽는다 — 쿼리 0).
        user: 알린 사람(None 허용 — 이름 · 역할 · 공장 스냅샷).
        reason: 사유(사유 넷 가운데 하나 — 라우트가 먼저 거른다).
        key: :func:`~foms.services.production.defect_board.request_key` 값(열쇠 없는 옛 요청은 None).
        at: 알린 때(UTC naive — 주문 안 기록 ``at`` 과 같은 순간).
        extra: 메모 · 사진(③단계 — :func:`read_extra` · :func:`photo_gate` 를 지난 값, 없으면 빈 값).

    Returns:
        번호가 매겨진 :class:`~models.ProductionDefect`.
    """
    sd = order.structured_data
    row = ProductionDefect(
        order_id=order.id, request_key=key, reason=reason, factory=_factory(user, sd),
        customer_name=_cut(order.customer_name, 120), product_label=_product_label(sd),
        reported_by_user_id=getattr(user, "id", None), reported_by_name=_cut(getattr(user, "name", None), 120),
        reported_by_label=_cut(reporter_label(user), 40), reported_at=at,
        memo=extra.memo, attachment_id=extra.attachment_id,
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


__all__ = ["DISABLED", "MEMO_BAD", "MEMO_TOO_LONG", "PHOTO_BAD", "PHOTO_CATEGORY", "RESOLVED_EVENT", "UNRESOLVED_EVENT", "Extra",
           "find_by_request", "link_event", "photo_gate", "read_extra", "record", "resolve"]
