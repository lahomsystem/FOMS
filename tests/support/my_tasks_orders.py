"""영업 '내 할 일' 시험이 함께 쓰는 주문 만들기. 이름 · 전화 · 주소는 모두 지어낸 것이다.

지금은 :data:`NOW`(2026-12-24 목요일 16:00 한국 시각)로 고정한다::

    seller = make_seller()
    number = put_order(seller, "DRAWING", built="2026-12-29", **arrived("2026-12-21T10:00"))
    assert board(seller)["confirms"][0]["id"] == number
"""

from __future__ import annotations

import datetime
from typing import Any
from zoneinfo import ZoneInfo

from db import db_session
from foms.areas.my_tasks.schemas import MyTasks
from foms.areas.my_tasks.service.board import my_tasks
from foms.services.erp_sync_columns import sync_erp_flat_columns
from models import Order, OrderAssignment, OrderEvent, OrderShareToken, User
from tests.support.users import create_user

KST = ZoneInfo("Asia/Seoul")
NOW = datetime.datetime(2026, 12, 24, 16, 0, tzinfo=KST)


def utc(moment: str) -> datetime.datetime:
    """한국 시각 글('2026-12-18T14:10')을 DB 에 적는 시각(UTC, 시간대 표시 없음)으로 바꾼다."""
    return datetime.datetime.fromisoformat(moment) - datetime.timedelta(hours=9)


def utc_text(moment: str) -> str:
    """한국 시각 글을 문서에 적는 시각 글로 바꾼다. 도면 이력은 시간대 표시 없는 UTC 글이다."""
    return utc(moment).strftime("%Y-%m-%d %H:%M:%S")


def recent(days: int = 5) -> str:
    """실제 지금에서 며칠 앞선 때. 끝난 주문을 60일까지 보는 판정은 고정한 날이 아니라 실제 지금을 본다."""
    return (datetime.datetime.now(KST) - datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M")


def make_seller(username: str = "seller", name: str = "시험영업", **more: Any) -> User:
    """영업팀 직원 한 사람."""
    return create_user(username, name, **{"role": "STAFF", "team": "SALES", **more})


def put_order(
    owner: User | None,
    stage: str,
    *,
    name: str = "가상손님",
    measured: str | None = None,
    built: str | None = None,
    stage_at: str = "2026-12-20T09:00",
    columns: dict[str, Any] | None = None,
    assigned: bool = True,
    **doc: Any,
) -> int:
    """`owner` 가 영업 담당인 주문 하나를 넣고 번호를 돌려준다.

    Args:
        measured: 실측일. 쉼표로 여러 날을 적을 수 있다.
        built: 시공일. 쉼표로 여러 날을 적을 수 있다.
        stage_at: 지금 단계가 된 때(한국 시각).
        columns: 표의 칸을 바꿀 때.
        assigned: 거짓이면 담당 이름만 적고 지정된 담당은 남기지 않는다.
        doc: 문서 맨 위 칸을 통째로 바꾼다.
    """
    manager = owner.name if owner is not None else "다른사람"
    data: dict[str, Any] = {
        "workflow": {"stage": stage},
        "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": manager}},
        "site": {"address_full": "서울시 가상구 시험로 1"},
        "schedule": {"measurement": {"date": measured}, "construction": {"date": built}},
        "shipment": {},
        "items": [{"product_name": "붙박이장"}],
        **doc,
    }
    order = Order(**{
        "received_date": "2026-11-01", "customer_name": name, "phone": "010-0000-0000",
        "address": "서울시 가상구 시험로 1", "product": "붙박이장", "status": stage,
        "manager_name": manager, "is_erp_order": True, "measurement_date": measured,
        "structured_data": data, **(columns or {}),
    })
    db_session.add(order)
    db_session.flush()
    sync_erp_flat_columns(order, data)
    order.erp_stage_updated_at = utc(stage_at)
    if owner is not None and assigned:
        db_session.add(OrderAssignment(
            order_id=order.id, user_id=owner.id, domain="SALES", source="INITIAL_OWNER",
            active=True, assigned_by_user_id=owner.id,
        ))
    db_session.commit()
    return order.id


def arrived(*moments: str, status: str = "TRANSFERRED", key: str = "orders/1/drawing.png") -> dict[str, Any]:
    """도면이 온 주문의 문서 칸. 때를 여럿 주면 사이마다 고쳐 달라고 한 것으로 본다(2차 · 3차)."""
    file = {"key": key, "filename": "도면.png"}
    history: list[dict[str, Any]] = []
    for number, moment in enumerate(moments):
        if number:
            history.append({"action": "REQUEST_REVISION", "at": utc_text(moments[number - 1]), "note": "고쳐 주세요"})
        history.append({"action": "TRANSFER", "transferred_at": utc_text(moment), "files": [file]})
    return {"drawing_status": status, "drawing_transfer_history": history, "drawing_current_files": [file]}


def opened_as(
    *rounds: dict[str, Any], cycle: str = "cycle-1", state: str = "RECEIVED", content: str = "문짝 수정",
) -> dict[str, Any]:
    """AS 를 접수한 주문의 문서 칸. `rounds` 는 :func:`as_round` 가 만든 AS 도면 차수다."""
    made = [{"round_id": f"round-{no}", "no": no, "cycle_id": cycle, **one} for no, one in enumerate(rounds, 1)]
    doc: dict[str, Any] = {
        "as_lifecycle": {"current_cycle_id": cycle, "cycles": [
            {"cycle_id": cycle, "opened_at": utc_text("2026-12-20T09:00"), "transitions": [{"to": state}]}]},
        "shipment": {"as_content": content},
    }
    if made:
        doc["as_drawing"] = {"rounds": made, "current_round_id": made[-1]["round_id"]}
        doc["as_drawing_status"] = made[-1]["status"]
    return doc


def as_round(status: str, *history: tuple[str, str, str], memo: str = "문짝 높이 15 줄임", **more: Any) -> dict[str, Any]:
    """AS 도면 차수 하나. `history` 는 (한 일, 한국 시각, 적은 글)의 차례다."""
    files = [{"key": "orders/1/as.png", "filename": "AS.png"}]
    entries = [
        {"action": action, "at": utc_text(moment), "note": note, "by_name": "시험도면",
         **({"files": files} if action == "TRANSFER" else {})}
        for action, moment, note in history
    ]
    return {"status": status, "memo": memo, "opened_at": utc_text("2026-12-20T10:00"), "files": files,
            "history": entries, **more}


def put_link(
    number: int, moment: str, *, by: User | None, views: int = 0, viewed: str | None = None, revoked: bool = False,
) -> int:
    """고객에게 보여 줄 도면 링크 하나. `by` 가 없으면 직원이 만든 것이 아니다."""
    link = OrderShareToken(
        order_id=number, kind="drawing", token_hash=f"{number:08}{moment}".ljust(64, "0"),
        created_by_user_id=by.id if by is not None else None, created_at=utc(moment),
        expires_at=utc(moment) + datetime.timedelta(days=30), view_count=views,
        last_viewed_at=utc(viewed) if viewed else None, revoked_at=utc(moment) if revoked else None,
    )
    db_session.add(link)
    db_session.commit()
    return link.id


def put_send(number: int, moment: str, *, by: User, event: str = "SHARE_ALIMTALK", **payload: Any) -> None:
    """고객에게 보낸 기록 하나. 회차 표지(`round` · `round_at`)를 안 주면 시각으로 회차를 가린다."""
    db_session.add(OrderEvent(
        order_id=number, event_type=event, created_by_user_id=by.id, created_at=utc(moment),
        payload={"kind": "drawing", "status": "sent", "sent_by": by.id, **payload},
    ))
    db_session.commit()


def board(user: User, now: datetime.datetime = NOW) -> MyTasks:
    """`user` 가 보는 목록. 앞에서 만든 것을 새로 읽게 한다."""
    db_session.expire_all()
    return my_tasks(db_session, user, now)
