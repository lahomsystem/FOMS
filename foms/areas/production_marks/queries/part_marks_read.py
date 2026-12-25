"""part_marks_read.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import and_

from foms.areas.production_base.service.date_groups import date_groups, split_groups
from foms.areas.production_base.service.finish_offer import (
    card_finish,
    is_inspect_account,
)
from foms.areas.production_base.service.part_board_ctx import (
    fetch_part_marks,
    order_marks_of,
)
from foms.areas.production_base.service.production_home_read_model import (
    PRODUCTION_HOME_STAGE_CODES,
)
from foms.areas.production_base.service.sync_blocks import cached_blocks
from models import Order, ProductionPartMark


def fetch_sync(db: Any, order_ids: list[int], since: datetime.datetime, *,
               loaded: Optional[dict[int, Any]] = None, lead: bool = False) -> tuple[list[ProductionPartMark], dict[str, Any]]:
    """그 주문들 표시 줄 중 ``updated_at > since`` 인 줄 + 주문마다 지금 막힘 — 쿼리 한 번(+ 바뀐 주문이 있을 때만 그 주문 JSON 한 번).

    살아 있는 ERP 주문 · 생산 첫 화면 단계(``PRODUCTION_HOME_STAGE_CODES``, 첫 화면 행 쿼리와 같은 범위)만 남긴다. 주문 ⟕ 표시 줄이라 바뀐
    표시 줄이 없는 주문도 한 줄로 와서 막힘을 싣는다(보류는 표시 줄을 안 바꾼다).

    Args:
        loaded: 주면 막힘을 새로 계산하느라 읽은 주문 JSON 을 여기에 담고, 그 한 번에 표시 줄이 바뀐 주문 JSON 도 같이 읽는다
            (:func:`fetch_finish` 가 다시 읽지 않게 — 검수 파트 계정만 넘긴다).
        lead: 받는 사람이 보류를 풀 수 있는지(반장 · 관리자 — 보류 까닭 글만 가른다, 사장님 2026-12-02 답 193).

    Returns:
        (바뀐 표시 줄 — ``updated_at`` · ``id`` 순, ``{주문 id 글: {all, keys}}``).
    """
    rows = (
        db.query(Order.id, Order.mutation_version, Order.status, Order.erp_stage_code, ProductionPartMark)
        .select_from(Order)
        .outerjoin(ProductionPartMark, and_(ProductionPartMark.order_id == Order.id,
                                            ProductionPartMark.order_id.in_(sorted(order_ids)),  # 유일 제약 앞머리를 타게
                                            ProductionPartMark.updated_at > since))
        .filter(
            Order.id.in_(sorted(order_ids)),
            Order.active_filter(),
            Order.is_erp_order.is_(True),
            Order.erp_stage_code.in_(list(PRODUCTION_HOME_STAGE_CODES)),
        )
        .order_by(ProductionPartMark.updated_at.asc(), ProductionPartMark.id.asc())
        .all()
    )
    marks = [mark for *_head, mark in rows if mark is not None]
    heads = {int(oid): (version, status, flat_stage) for oid, version, status, flat_stage, _mark in rows}
    extra = {int(m.order_id) for m in marks} if loaded is not None else set()

    def _load(ids: list[int]) -> dict[int, Any]:  # 캐시에 없는 주문만 — 쿼리 2
        sds = {int(oid): sd for oid, sd in db.query(Order.id, Order.structured_data).filter(Order.id.in_(sorted(set(ids) | extra))).all()}
        if loaded is not None:
            loaded.update(sds)
        return sds

    return marks, cached_blocks(heads, _load, lead=lead)


def fetch_finish(db: Any, user: Any, touched: set[int], blocks: dict[str, Any], loaded: dict[int, Any]) -> dict[str, Any]:
    """검수 파트 계정의 완료 카드 [제작 완료] 재료 — ``touched``(이번 받기에 표시 줄이 바뀌었거나 막힘을 새로 계산한 주문)만.

    판 맥락(:func:`~foms.services.production.part_board_ctx._finish_offers`)과 같은 규칙: 주문 통째 막힘(보류 · 도면 고치는 중 · 생산 단계
    아님 — ``blocks[id].all``)이 있으면 None, 아니면 :func:`~foms.services.production.finish_offer.card_finish` 그대로(공정 넷이 실제로
    다 끝났는지 · 섞인 주문은 내 공장). 화면은 받은 값으로 그 주문 검수 카드의 단추를 넣고 뺀다(짐작하지 않는다).

    Args:
        loaded: :func:`fetch_sync` 가 이미 읽은 주문 JSON(없는 주문만 한 번 더 읽는다).

    Returns:
        ``{주문 id 글: 재료 또는 None}``. 검수 파트 계정이 아니거나 ``touched`` 가 비면 빈 사전(쿼리 0).
    """
    if not touched or not is_inspect_account(user):
        return {}
    out: dict[str, Any] = {str(oid): None for oid in sorted(touched) if str(oid) in blocks}
    open_ids = [oid for oid in sorted(touched) if str(oid) in blocks and (blocks[str(oid)] or {}).get("all") is None]
    if not open_ids:
        return out
    need = [oid for oid in open_ids if oid not in loaded]
    if need:  # 막힘이 캐시에서 나와 주문 JSON 을 안 읽은 주문 — 쿼리 +1
        loaded.update({int(oid): sd for oid, sd in db.query(Order.id, Order.structured_data).filter(Order.id.in_(need)).all()})
    marks = order_marks_of(fetch_part_marks(db, open_ids))  # 그 주문 표시 줄 전부 — 쿼리 +1
    groups = _split_groups_of(db, {oid: loaded.get(oid) or {} for oid in open_ids})
    for oid in open_ids:
        out[str(oid)] = card_finish(loaded.get(oid) or {}, marks.get(oid, []), user, order_id=oid, groups=groups.get(oid))
    return out


def _split_groups_of(db: Any, sds: dict[int, Any]) -> dict[int, list[Any]]:
    """날짜 묶음이 있는 주문만 지방 · 상차일 칸을 읽어 :func:`split_groups`(날짜 완료 API 와 같은 판정) — 나눔 주문이 없으면 쿼리 0."""
    split = [oid for oid, sd in sds.items() if date_groups(sd)]
    if not split:
        return {}
    rows = db.query(Order.id, Order.is_regional, Order.shipping_scheduled_date).filter(Order.id.in_(split)).all()  # 쿼리 +1
    return {int(oid): split_groups(sds[int(oid)], regional=regional, loading_date=loading) for oid, regional, loading in rows}
