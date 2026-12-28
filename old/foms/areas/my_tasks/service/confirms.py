"""도면이 왔는데 고객 컨펌을 아직 못 받은 주문."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.areas.my_tasks.schemas import Confirm, ConfirmAction
from foms.areas.my_tasks.service.ages import age_of, begun, kst_text
from foms.areas.my_tasks.service.customer_sent import customer_sent
from foms.areas.my_tasks.service.days import by_day, near_day
from foms.areas.my_tasks.service.drawing_files import drawing_files
from foms.areas.my_tasks.service.gather import Gathered
from foms.services.datetime_kst import parse_datetime_utc
from foms.services.drawing.receipt_authz import can_confirm_drawing_receipt
from foms.services.drawing.sales_side_rights import is_sales_side
from foms.services.orders.drawing_customer_send import drawing_round_info, round_text
from foms.services.orders.drawing_customer_sent_state import read_sent_state
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy

__all__ = ["confirms"]

#: 이만큼 지나면 늦은 것이다.
_LATE_DAYS = 2


def confirms(db: Session | scoped_session, got: Gathered) -> list[Confirm]:
    """고객 컨펌을 기다리는 주문. 시공일이 빠른 것부터 서고 미정은 맨 뒤다. 시공일이 지난 주문은 뺀다.

    시공일이 같으면 보낸 지 오래된 것이 먼저다.
    """
    today = got.today.isoformat()
    rows = []
    for one in got.mine:
        due = near_day(got.days[one.id].construction, today)
        if one.awaits_confirm and (not due or due >= today):
            rows.append(_row(db, got, one, due))
    rows.sort(key=lambda row: (by_day(row[1]["due"]), row[0]))
    return [row for _, row in rows]


def _row(
    db: Session | scoped_session, got: Gathered, one: MineOrder, due: str
) -> tuple[float, Confirm]:
    """줄 하나와 세기 시작한 시각."""
    doc = got.orders[one.id].structured_data
    info = drawing_round_info(doc)
    events, links = got.records[one.id]
    sent = customer_sent(
        read_sent_state(doc, info, events, links, whole_history=True),
        parse_datetime_utc(info.round_at),
    )
    since: datetime.datetime | None = sent.since or parse_datetime_utc(one.stage_at)
    age = age_of(since, got.now)
    words = got.words[one.id]
    files = drawing_files(doc.get("drawing_current_files"))
    return begun(since), Confirm(
        id=one.id,
        name=words.name,
        phone=words.phone,
        round=round_text(info.round),
        state=sent.state,
        since=kst_text(since),
        days=age.days,
        just_now=age.just_now,
        late=age.days is not None and age.days >= _LATE_DAYS,
        sub=sent.sub,
        due=due,
        files=files,
        can=_can(db, got, one.id),
    )


def _can(db: Session | scoped_session, got: Gathered, order_id: int) -> list[ConfirmAction]:
    """누를 수 있는 일. 보기만 하는 계정과 담당 칸을 읽을 수 없는 주문은 눌러도 처리되지 않아 비운다."""
    order = got.orders[order_id]
    doc = order.structured_data
    allowed = evaluate_policy(POLICY_REGISTRY["DRAWING_RECEIPT"], got.user).allowed
    if not allowed or not _owner_readable(doc):
        return []
    can: list[ConfirmAction] = []
    if is_sales_side(got.user, order, doc):
        # 저장된 파일을 가리키지 않는 옛 도면은 그림으로 못 보여 주지만 보내기 창에서는 보낼 수 있다.
        can += ["send", "revise"] if any(doc.get("drawing_current_files") or []) else ["revise"]
    if can_confirm_drawing_receipt(
        db, order, got.user, doc, sales_assignee_ids=got.owners[order_id]
    ):
        can.append("confirm")
    return can


def _owner_readable(doc: dict[str, Any]) -> bool:
    """권한 판정이 읽는 담당 칸의 꼴이 맞는지. 어긋난 주문 하나가 목록 전체를 실패하게 두지 않는다."""
    assigned = (doc.get("assignments") or {}).get("sales_assignee_user_ids") or []
    quest = (doc.get("workflow") or {}).get("current_quest") or {}
    return (
        isinstance(assigned, list)
        and isinstance(quest, dict)
        and isinstance(quest.get("owner_person") or "", str)
    )
