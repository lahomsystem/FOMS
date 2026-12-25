"""도면이 다 왔는지 생산 화면에 보일 글."""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from foms.areas.production_base.service.part_mark_gates import REVISING_MESSAGE
from foms.services.erp_display import _ensure_dict
from foms.services.orders.confirm_drawing_gate import (
    effective_drawing_status,
    production_block_reason,
    production_drawing_badge,
    production_start_block,
)
from foms.services.orders.drawing_fix import fixing_label, per_drawing_numbers
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from models import OrderAssignment, User

__all__ = ["attach_production_drawing_gate"]
_WAITING_LABEL = "제작대기"


def attach_production_drawing_gate(db: Any, rows: Iterable[dict[str, Any]], orders_by_id: Mapping[int, Any]) -> None:
    """행 dict 에 ``drawing_badge``·``production_start_blocked``·``production_start_block_reason`` 를 붙인다.

    ``rows`` 는 ``stage``(버킷 라벨)·``is_sales_approved``·``id`` 를 가진 생산 행이고,
    ``orders_by_id`` 는 그 행의 Order(단계 원문 ``erp_stage_code``·``structured_data`` 출처)다.
    배지는 대기·진행 중 모두, 막힘은 [제작 시작] 이 보이는 제작 대기(승인 끝) 행에만 단다.
    """
    pending: list[tuple[dict[str, Any], Any, list[int]]] = []
    for row in rows:
        order = orders_by_id.get(row.get("id"))
        sd = _ensure_dict(getattr(order, "structured_data", None)) if order is not None else {}
        row["drawing_badge"] = production_drawing_badge(sd) or _per_drawing_badge(sd)
        row["production_start_blocked"] = False
        row["production_start_block_reason"] = ""
        if order is None or row.get("stage") != _WAITING_LABEL or not row.get("is_sales_approved"):
            continue
        block = production_start_block(getattr(order, "erp_stage_code", None), sd)
        if block is not None:
            pending.append((row, block, get_assignee_ids(order, "SALES_DOMAIN")))
    if not pending:
        return
    assigned = _assigned_sales_names(db, [row.get("id") for row, _block, _ids in pending])
    legacy_ids = {uid for row, _block, ids in pending if not assigned.get(row.get("id")) for uid in ids}
    names = _user_names(db, legacy_ids)
    for row, block, ids in pending:
        sales_names = assigned.get(row.get("id")) or [names.get(i, "") for i in ids]
        row["production_start_blocked"] = True
        row["production_start_block_reason"] = production_block_reason(block, sales_names)


def _per_drawing_badge(sd: dict[str, Any]) -> dict[str, str] | None:
    """도면별 막힘 배지(2026-11-25 설계서 §2-4 "통째 막힘은 지금 글, 도면별 막힘은 '도면 2 고치는 중'") — 없으면 None.

    통째 배지(:func:`production_drawing_badge`)가 없을 때만 부른다. 말풍선은 도면 판 막힌 칸 까닭 글 그대로(새 글 없음). 쿼리 0.
    """
    numbers = per_drawing_numbers(sd)
    if not numbers:
        return None
    return {"label": fixing_label(numbers), "title": REVISING_MESSAGE, "drawing_status": effective_drawing_status(sd)}


def _assigned_sales_names(db: Any, order_ids: list[Any]) -> dict[int, list[str]]:
    """주문 id → 현재 영업(SALES) 배정 이름(배정 표, 한 번에 조회). 주문 5625 처럼 배정이 표에만
    있으면 ``structured_data`` 담당 id 는 비어 있어 안내 문구가 "영업 담당" 만 남았다."""
    ids = sorted({int(i) for i in order_ids if i is not None})
    if not ids:
        return {}

    rows = (
        db.query(OrderAssignment.order_id, User.name)
        .join(User, User.id == OrderAssignment.user_id)
        .filter(
            OrderAssignment.order_id.in_(ids),
            OrderAssignment.domain == "SALES",
            OrderAssignment.active.is_(True),
        )
        .order_by(OrderAssignment.order_id, OrderAssignment.user_id)
        .all()
    )
    out: dict[int, list[str]] = {}
    for oid, name in rows:
        out.setdefault(int(oid), []).append(str(name or ""))
    return out


def _user_names(db: Any, user_ids: set[int]) -> dict[int, str]:
    """영업 담당 id → 이름(한 번에 조회). 없으면 빈 dict."""
    if not user_ids:
        return {}

    rows = db.query(User.id, User.name).filter(User.id.in_(sorted(user_ids))).limit(len(user_ids)).all()
    return {int(uid): str(name or "") for uid, name in rows}
