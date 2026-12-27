"""공장 화면이 되풀이해서 묻는 '그 뒤에 바뀐 부품 표시'를 읽는다."""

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
    """주문들에서 ``since`` 뒤에 바뀐 표시 줄과, 주문마다 지금 무엇이 막혔는지를 쿼리 한 번으로 읽는다.

    생산 첫 화면에 나오는 단계의 살아 있는 ERP 주문만 본다. 바뀐 표시 줄이 없는 주문도 막힘은 함께 준다.
    보류를 걸거나 풀어도 표시 줄은 바뀌지 않기 때문이다. 바뀐 주문이 있을 때만 그 주문들의 문서를 한 번 더 읽는다.

    Args:
        loaded: 주면 이번에 읽은 주문 문서를 여기에 담는다. ``fetch_finish`` 가 다시 읽지 않게 하려고 검수 파트 계정만 넘긴다.
        lead: 보는 사람이 보류를 풀 수 있는지. 보류 까닭 글만 달라진다.

    Returns:
        바뀐 표시 줄을 고친 시각과 id 순으로 늘어놓은 목록과 ``{주문 id 글: {all, keys}}``.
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
    """검수 파트 계정의 완료 카드에 [제작 완료] 단추를 보일지 정하는 값. ``touched`` 에 든 주문만 본다.

    규칙은 화면을 처음 그릴 때와 같다. 주문 전체가 막혔으면(보류 · 도면 고치는 중 · 생산 단계 아님) None 이고,
    아니면 ``finish_offer.card_finish`` 의 답 그대로다. 화면은 이 값만 보고 단추를 넣거나 뺀다.

    Args:
        touched: 이번에 표시 줄이 바뀌었거나 막힘을 새로 계산한 주문.
        loaded: ``fetch_sync`` 가 이미 읽은 주문 문서. 여기에 없는 주문만 더 읽는다.

    Returns:
        ``{주문 id 글: 값 또는 None}``. 검수 파트 계정이 아니거나 ``touched`` 가 비면 쿼리 없이 빈 사전이다.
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
