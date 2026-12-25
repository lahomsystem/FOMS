"""쓰다 만 주문을 주문 문서 모양으로 바꾼다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

import datetime

from sqlalchemy import exists
from sqlalchemy.orm import Session

from foms.areas.order_new.service.create import CREATED_EVENT
from models import Order, OrderEvent

# 같은 초안을 다시 등록하면 새 주문을 만들지 않고 먼저 만든 주문 번호를 돌려준다.
# 2026-10-20~22 운영 중복 4쌍: "등록하고 실측 PUSH" 뒤 화면 이동 전(1.2초)에
# [주문 등록] 이 한 번 더 눌려, 초안 행이 이미 지워진 상태에서 body.payload 로
# 새 주문이 또 만들어졌다. 초안 키는 새 주문 meta 에 남겨 두고 그걸로 찾는다.
WIZARD_DRAFT_KEY_META = "wizard_draft_key"
_RESUBMIT_LOOKBACK = datetime.timedelta(days=1)


def _already_submitted_order_id(
    db: Session, *, draft_key: str, customer_name: str, user_id: int
) -> int | None:
    """이 초안 키로 **내가** 최근 하루 안에 만든(지우지 않은) 주문 번호. 없으면 None.

    T18 R7: 초안 키는 브라우저가 보내는 값이다. 만든 사람(``ORDER_CREATED`` 작성자)을 보지 않으면 남의 초안 키 ·
    고객명을 실어 남의 주문 번호를 돌려받을 수 있었다. 같은 초안을 두 번 누른 것은 늘 같은 사람이다.

    Args:
        db: 활성 세션.
        draft_key: 제출된 초안 키.
        customer_name: 고객명(flat 컬럼으로 후보를 먼저 좁힌다).
        user_id: 제출자(이 사람이 만든 주문만 본다).

    Returns:
        이미 만든 주문 번호 또는 None.
    """
    # Order.created_at 기본값이 datetime.now 라 같은 시계로 자른다.
    cutoff = datetime.datetime.now() - _RESUBMIT_LOOKBACK
    created_by_me = exists().where(
        OrderEvent.order_id == Order.id,
        OrderEvent.event_type == CREATED_EVENT,
        OrderEvent.created_by_user_id == user_id,
    )
    rows = (
        db.query(Order.id, Order.structured_data)
        .filter(
            Order.is_erp_order.is_(True),
            Order.deleted_at.is_(None),
            Order.customer_name == customer_name,
            Order.created_at >= cutoff,
            created_by_me,
        )
        .order_by(Order.id.desc())
        .limit(5)
        .all()
    )
    for order_id, sd in rows:
        meta = (sd or {}).get("meta") if isinstance(sd, dict) else None
        if isinstance(meta, dict) and meta.get(WIZARD_DRAFT_KEY_META) == draft_key:
            return int(order_id)
    return None
