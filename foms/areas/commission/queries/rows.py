"""수수료 줄에 붙일 마감 여부 · 네이버 주문 · 입력값 · 본인 수정 기록을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy import select

from foms.areas.commission.schemas.numbers import as_int
from foms.areas.commission.schemas.rows import SELF_EDIT_PATHS, _NAVER_CHANNEL
from foms.services.datetime_kst import format_datetime_kst
from models import ExternalOrderLink, Order, OrderFieldChange, SalesCommissionClosing, SalesCommissionInput


# --------------------------------------------------------------------------
# 작은 도우미
# --------------------------------------------------------------------------
def closed_order_ids(db, user_id: Optional[int] = None) -> set[int]:
    """마감에 이미 들어간 주문 번호(줄 스냅샷 ``lines[].order_id``).

    ``user_id`` 가 없으면 **모든 프리랜서**의 마감을 본다 — 시공 완료 기준 줄은 이것으로 거른다(J9: 한 번 F 의
    마감에 들어간 주문은 뒤에 대표 담당 · 발주사가 바뀌어도 누구의 일반 줄에도 다시 나오지 않는다. 그 뒤 차액은
    굳힌 주인의 조정 줄 몫이다 — T12). ``user_id`` 를 주면 그 프리랜서의 마감만 본다(조정 줄 다시 계산용).
    마감 표는 프리랜서 수 × 달 수 줄이라 작다 — ``lines`` 칸만 읽는다.
    """
    query = db.query(SalesCommissionClosing.lines)
    if user_id is not None:
        query = query.filter(SalesCommissionClosing.user_id == int(user_id))
    out: set[int] = set()
    for (lines,) in query.all():
        for line in lines if isinstance(lines, list) else []:
            order_id = as_int(line.get("order_id")) if isinstance(line, dict) else None
            if order_id is not None:
                out.add(order_id)
    return out


# --------------------------------------------------------------------------
# 묶음 조회(요청당 한 번씩)
# --------------------------------------------------------------------------
def _naver_ids(db, criteria: tuple) -> set[int]:
    """후보 주문 중 네이버 주문 번호 — 정산 대시보드 ``_channel_map`` 과 같은 규칙.

    한 주문에 링크가 여럿이면 가장 먼저 만들어진 링크의 채널을 쓴다. 후보 술어를 하위 조회로 넘겨 번호
    목록을 IN 으로 길게 싣지 않는다.
    """
    rows = (
        db.query(ExternalOrderLink.order_id, ExternalOrderLink.channel)
        .filter(ExternalOrderLink.order_id.in_(select(Order.id).where(*criteria)))
        .order_by(ExternalOrderLink.id.asc())
        .all()
    )
    first: dict[int, str] = {}
    for order_id, channel in rows:
        if order_id is not None:
            first.setdefault(int(order_id), str(channel or "").strip().upper())
    return {oid for oid, channel in first.items() if channel == _NAVER_CHANNEL}


def _inputs(db, order_ids: Iterable[int]) -> dict[int, SalesCommissionInput]:
    ids = list(order_ids)
    if not ids:
        return {}
    rows = db.query(SalesCommissionInput).filter(SalesCommissionInput.order_id.in_(ids)).all()
    return {int(r.order_id): r for r in rows}


def _self_edits(db, order_ids: Iterable[int], user_id: int) -> dict[int, list[dict[str, Any]]]:
    """프리랜서 본인이 수수료에 닿는 칸을 바꾼 기록(``order_field_changes``) — 주문별 ``[{field, at}]``."""
    ids = list(order_ids)
    if not ids:
        return {}
    rows = (
        db.query(OrderFieldChange.order_id, OrderFieldChange.path_template, OrderFieldChange.created_at)
        .filter(
            OrderFieldChange.order_id.in_(ids),
            OrderFieldChange.actor_user_id == user_id,
            OrderFieldChange.path_template.in_(SELF_EDIT_PATHS),
        )
        .order_by(OrderFieldChange.created_at.asc(), OrderFieldChange.id.asc())
        .all()
    )
    out: dict[int, list[dict[str, Any]]] = {}
    for order_id, field, created_at in rows:
        out.setdefault(int(order_id), []).append(
            {"field": field, "at": format_datetime_kst(created_at, "%Y-%m-%d %H:%M")})
    return out
