"""불량 알리기의 메모 · 사진을 살피고, 불량 한 줄을 쓰고, 처리 표시를 바꾼다. 커밋은 부르는 쪽이 한다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Optional

from foms.areas.production_base.service.defect_board import (
    MEMO_MAX,
    extra_on,
    reporter_label,
)
from foms.areas.production_base.service.floor_alarm_reads import actor_factory
from foms.areas.production_base.service.part_mark_gates import Gate
from foms.areas.production_base.service.production_dashboard_display import (
    _production_first_item,
    _production_product_label,
    _production_spec_display,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.drawing_factory import present_factories
from models import Order, OrderAttachment, OrderEvent, ProductionDefect


def _cut(value: Any, size: int) -> Optional[str]:
    """글을 칸 길이로 자른다(빈 글은 None)."""
    text = str(value or "").strip()
    return text[:size] if text else None


def _product_label(sd: Any) -> Optional[str]:
    """알린 때의 품목 글(첫 화면 줄과 같은 꼴). 첫 화면에 없는 주문을 그릴 때 쓴다."""
    first, items = _production_first_item(sd if isinstance(sd, dict) else {})
    return _cut(" · ".join(p for p in (_production_product_label(items), _production_spec_display(first)) if p), 200)


def _factory(user: Any, sd: Any) -> Optional[int]:
    """알린 때의 공장. 생산팀 계정이면 계정 공장, 아니면 주문 도면이 한 공장뿐일 때 그 공장이고, 섞였으면 None.

    현장 알람이 받을 반장을 고르는 차례와 같다.
    """
    own = actor_factory(user)
    if own:
        return own
    present = present_factories(sd if isinstance(sd, dict) else {})
    return present[0] if len(present) == 1 else None


#: 거절 코드와 글.
DISABLED = "DISABLED"
MEMO_TOO_LONG = "MEMO_TOO_LONG"
MEMO_BAD = "MEMO_BAD"
PHOTO_BAD = "PHOTO_BAD"
_DISABLED_TEXT = "지금은 사진과 메모를 넣을 수 없어요. 화면을 다시 열어 주세요."
_MEMO_TOO_LONG_TEXT = f"메모는 {MEMO_MAX}자까지 적을 수 있어요."
_MEMO_BAD_TEXT = "메모 값이 올바르지 않아요."
_PHOTO_BAD_TEXT = "사진을 다시 찍어 주세요."

#: 불량 사진의 첨부 분류. 주문 첨부의 '생산' 칸에 함께 보인다.
PHOTO_CATEGORY = "production"


@dataclass(frozen=True)
class Extra:
    """불량을 알릴 때 받은 메모와 사진. ``on`` 은 알리기 창 스위치가 켜진 채 읽었는지다."""

    memo: Optional[str] = None
    attachment_id: Optional[int] = None
    on: bool = False

    def flags(self) -> dict[str, bool]:
        """사건 · 감사에 싣는 메모 · 사진 유무. 메모 글은 싣지 않는다. 스위치가 꺼졌으면 빈 dict."""
        return {"has_memo": self.memo is not None, "has_photo": self.attachment_id is not None} if self.on else {}


def _attachment_id(value: Any) -> Optional[int]:
    """첨부 번호. 양의 정수(숫자 글 포함)만 받고, 나머지는 잘못된 값으로 보아 None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
        return number if number > 0 else None
    return None


def read_extra(payload: dict[str, Any]) -> tuple[Extra, Optional[Gate]]:
    """받은 ``memo`` 와 ``attachment_id`` 를 읽어 ``(Extra, 거절 Gate 또는 None)`` 을 준다. 메모는 한 줄로 만든다.

    둘 다 비었으면 스위치와 상관없이 지나간다. 값이 있는데 스위치가 꺼졌으면 버리지 않고 400 ``DISABLED`` 로 알린다.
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
    """불량 사진으로 붙일 수 있는 첨부인지 본다. 막으면 400 ``PHOTO_BAD`` Gate, 붙일 수 있으면 None. 주문을 잠근 채 부른다.

    그 주문의 '생산' 분류 그림이고, 지우지 않았고, 요청한 사람이 올렸고, 다른 불량에 붙지 않았어야 한다.
    같은 열쇠로 다시 온 요청은 엔진이 영수증으로 먼저 답하므로 여기서 '이미 붙음'으로 막히지 않는다.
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
    """불량 한 줄을 쓰고 ``flush`` 해 번호를 받는다.

    ``key`` 는 :func:`~foms.areas.production_base.service.defect_board.request_key` 값(열쇠 없는 요청은 None), ``at`` 은
    UTC naive 로
    주문 안 기록의 ``at`` 과 같은 순간이다. ``extra`` 는 :func:`read_extra` 와 :func:`photo_gate` 를 지난 값이어야 한다.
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
    """이미 ``sess.add`` 한 사건을 ``flush`` 해 번호를 받고 불량 줄의 ``event_id`` 에 적는다."""
    sess.flush()
    row.event_id = event.id


def find_by_request(db: Any, key: Optional[str]) -> Optional[ProductionDefect]:
    """같은 요청 열쇠로 쓴 줄(없으면 None). 다시 온 요청에 처음 번호를 돌려줄 때 쓴다."""
    if not key:
        return None
    return db.query(ProductionDefect).filter(ProductionDefect.request_key == key).one_or_none()


#: 처리 · 처리 취소 사건 이름. 감사 화면의 글은 ``foms/services/audit_message_display.py`` 가 정한다.
RESOLVED_EVENT = "PRODUCTION_DEFECT_RESOLVED"
UNRESOLVED_EVENT = "PRODUCTION_DEFECT_UNRESOLVED"


def resolve(sess: Any, row: ProductionDefect, user: Any, done: bool, *, at: Optional[datetime.datetime] = None) -> bool:
    """처리 표시를 쓰거나(``done`` 참) 비운다. 바뀌었으면 사건을 더하고 True, 이미 그 상태면 False.

    두 번째 처리는 처음 처리한 사람과 때를 덮지 않는다. 권한은 부르는 쪽이 본다. ``row`` 는 잠근 줄이어야 한다.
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
