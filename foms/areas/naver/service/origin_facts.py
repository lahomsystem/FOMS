"""주문에 붙은 네이버 원본의 사실과 정리할 것을 모은다."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.engine import Row
from sqlalchemy.orm import Session

from foms.areas.naver.queries.attach_candidates import orders_by_id
from foms.areas.naver.queries.order_links import links_of_orders, repay_link_times
from foms.areas.naver.service.axes import extract_delivery
from foms.areas.naver.service.claim_aggregate import CLAIM_CODE_LABELS, claim_aggregate_code
from foms.areas.naver.service.claim_blocks import MONEY_BACK_CLAIM_KINDS, extract_claim_settlement_facts
from foms.areas.naver.service.claim_phase import CLAIM_PHASE_DONE, CLAIM_PHASE_PROGRESS, CLAIM_PHASE_REQUESTED
from foms.areas.naver.service.household_facts import (
    ORIGIN_CLEANUP_LIMIT,
    _add_alive_row,
    _add_approve_group,
    _approve_group_key,
    _approve_groups_view,
    _claim_facts,
    _paid,
    _product_order_of,
    _return_pending,
)
from foms.areas.naver.service.repay_marks import stage_label
from models import Order

logger = logging.getLogger("foms.services.integrations.naver_commerce.order_candidates")

#: 세는 클레임 단계. 거부 · 철회된 클레임은 살아 있는 결제다.
COUNTED_PHASES = (CLAIM_PHASE_DONE, CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS)


def _iso(moment: Any) -> str:
    """시각을 ISO 글자로 바꾼다. 시각이 아니면 빈 글자."""
    return moment.isoformat() if hasattr(moment, "isoformat") else ""


def _state_text(state: Any, block: str, key: str) -> str:
    """연결 줄 상태에서 ``block`` 덩이의 ``key`` 칸을 글자로 읽는다."""
    values = state.get(block) if isinstance(state, dict) else None
    return str(values.get(key) or "").strip() if isinstance(values, dict) else ""


def _dispatch_facts(raw_snapshot: Any, triage_state: Any, created_at: Any) -> dict[str, Any]:
    """연결 줄 하나의 발송 여부와 네이버에서 마지막으로 읽은 시각.

    발송은 우리가 남긴 표시와 네이버 원본의 발송일을 함께 본다. 판매자센터에서 직접 보낸 건은
    우리 쪽에 표시가 없다. 읽은 시각은 다시 읽은 때와 수집한 때 가운데 늦은 쪽이다.

    Returns:
        ``{"dispatched": bool, "read_at": str}``. 시각은 ISO 글자(UTC)다.
    """
    ours = _state_text(triage_state, "fulfillment", "dispatched_at")
    read_at = max(_state_text(triage_state, "claim_sync", "refreshed_at"), _iso(created_at))
    theirs = ""
    if isinstance(raw_snapshot, dict) and raw_snapshot:
        try:
            theirs = str(extract_delivery(raw_snapshot).get("send_date") or "").strip()
        except (ValueError, TypeError, AttributeError) as exc:  # 보조 정보라 흐름을 막지 않는다
            logger.warning("[NAVER] 후보 발송 추출 실패: %s", exc)
    return {"dispatched": bool(ours or theirs), "read_at": read_at}


def _empty_bucket() -> dict[str, Any]:
    """주문 하나의 사실을 모을 빈 표."""
    return {
        "link_count": 0, "canceled": 0, "pending": 0, "alive": 0, "amount_total": 0,
        "claim_label": "", "claim_code": "", "alive_rows": [], "cancel_reasons": [],
        "naver_cancel_approve_groups": [], "naver_return_approve_groups": [],
        "claim_done_at": "", "refund_total": 0, "refund_known": False,
    }


def _count_settled(bucket: dict[str, Any], snapshot: Any) -> None:
    """확정된 클레임을 센다. 시각은 가장 늦은 것, 환불액은 실제로 돌아간 돈만 더한다."""
    bucket["canceled"] += 1
    settle = extract_claim_settlement_facts(snapshot)
    bucket["claim_done_at"] = max(bucket["claim_done_at"], settle["completed_at"])
    if settle["refunded_amount"] is not None:
        bucket["refund_total"] += settle["refunded_amount"]
        bucket["refund_known"] = True


def _count_link(bucket: dict[str, Any], row: Row) -> None:
    """연결 줄 하나를 취소 · 확정 전 · 살아 있음 가운데 한 칸에 센다.

    교환은 돈이 되돌아가지 않으므로 살아 있는 결제로 센다.
    """
    snapshot = row.raw_snapshot
    product_order = _product_order_of(snapshot)
    if product_order is None:
        return
    amount = _paid(product_order)
    bucket["amount_total"] += amount
    claim = _claim_facts(snapshot)
    if claim["phase"] in COUNTED_PHASES and claim["kind"] in MONEY_BACK_CLAIM_KINDS:
        if claim["phase"] == CLAIM_PHASE_DONE:
            _count_settled(bucket, snapshot)
        else:
            bucket["pending"] += 1
        # 본품과 옵션이 같은 사유를 들고 오므로 겹치면 뺀다.
        reason = claim["detailed_reason"]
        if reason and reason not in bucket["cancel_reasons"]:
            bucket["cancel_reasons"].append(reason)
        return
    bucket["alive"] += 1
    dispatch = _dispatch_facts(snapshot, row.triage_state, row.created_at)
    _add_alive_row(bucket["alive_rows"], link_id=int(row.id),
                   external_order_no=row.external_order_no, external_id=row.external_id,
                   amount=amount, dispatched=dispatch["dispatched"],
                   return_pending=_return_pending(snapshot, row.triage_state),
                   read_at=dispatch["read_at"])


def _naver_facts(session: Session, order_ids: list[int], *,
                 exclude_link_ids: Optional[set[int]] = None,
                 relations: Optional[tuple[str, ...]] = None,
                 with_approve: bool = False) -> dict[int, dict[str, Any]]:
    """주문마다 붙어 있는 네이버 결제의 사실을 모은다.

    Args:
        session: DB 세션.
        order_ids: 우리 주문 번호 목록.
        exclude_link_ids: 세지 않을 연결 줄. 지금 보고 있는 집을 빼고 옛 집만 볼 때 쓴다.
        relations: 이 관계의 줄만 센다. ``None`` 이면 가리지 않는다.
        with_approve: 승인할 집 목록도 만들지. 집마다 조회가 더 나가므로 승인 단추를 그리는
            화면에서만 켠다. 끄면 두 목록이 빈 채로 나간다.

    Returns:
        주문 번호마다 :func:`_empty_bucket` 의 칸을 채운 표. 붙은 줄이 없는 주문은 없다.
    """
    facts: dict[int, dict[str, Any]] = {}
    if not order_ids:
        return facts
    approve_groups: dict[int, dict[Any, dict[str, Any]]] = {}
    skip = exclude_link_ids or set()
    for row in links_of_orders(session, order_ids, relations=relations):
        if int(row.id) in skip:
            continue
        bucket = facts.setdefault(int(row.order_id), _empty_bucket())
        bucket["link_count"] += 1
        # 평평하게 온 원본도 승인 대상이라, 원본의 꼴을 가리기 전에 집을 적어 둔다.
        if with_approve:
            _add_approve_group(
                approve_groups.setdefault(int(row.order_id), {}),
                key=_approve_group_key(row.id, row.raw_snapshot),
                link_id=int(row.id), external_order_no=row.external_order_no)
        _count_link(bucket, row)
    for order_id, bucket in facts.items():
        groups = approve_groups.get(order_id) or {}
        bucket["naver_cancel_approve_groups"] = _approve_groups_view(session, groups, "cancel")
        bucket["naver_return_approve_groups"] = _approve_groups_view(session, groups, "return")
        code = claim_aggregate_code(done=bucket["canceled"], pending=bucket["pending"],
                                    alive=bucket["alive"])
        bucket["claim_code"] = code
        bucket["claim_label"] = CLAIM_CODE_LABELS[code]
    return facts


def _is_stale(row: dict[str, Any], since: str) -> bool:
    """새 결제를 받은(``since``) 뒤로 이 옛 주문을 한 번도 안 읽었는지."""
    return bool(since and row.get("read_at") and row["read_at"] < since)


def origin_facts(session: Session, order_id: Any, *, exclude_link_ids: set[int],
                 since_at: Optional[datetime] = None) -> dict[str, Any]:
    """재결제를 붙인 주문에 남아 있는 옛 네이버 주문의 사실.

    ``NEW`` 관계만 본다. 추가결제는 차액만 더 받은 살아 있는 결제라 옛 주문이 아니다.

    Args:
        session: DB 세션.
        order_id: 우리 주문 번호.
        exclude_link_ids: 지금 보고 있는 집의 연결 줄 번호 전부. 빼지 않으면 방금 붙인 새 결제를
            옛 주문이라고 말하게 된다.
        since_at: 새 결제를 수집한 시각. 주면 줄마다 ``stale`` 을 채운다.

    Returns:
        ``{"link_count", "claim_code", "claim_label", "alive_rows", "stale_any",
        "claim_done_at", "refund_total", "refund_known"}``. 옛 주문이 없으면 ``link_count`` 가 0 이다.
    """
    empty = {"link_count": 0, "claim_code": "", "claim_label": "",
             "alive_rows": [], "stale_any": False,
             "claim_done_at": "", "refund_total": 0, "refund_known": False}
    try:
        oid = int(order_id)
    except (TypeError, ValueError):
        return empty
    bucket = _naver_facts(session, [oid], exclude_link_ids=set(exclude_link_ids or set()),
                          relations=("NEW",)).get(oid)
    if not bucket:
        return empty
    since = _iso(since_at)
    rows = bucket["alive_rows"]
    for row in rows:
        row["stale"] = _is_stale(row, since)
    return {**{key: bucket[key] for key in ("link_count", "claim_code", "claim_label", "alive_rows")},
            "stale_any": any(row["stale"] for row in rows),
            **{key: bucket[key] for key in ("claim_done_at", "refund_total", "refund_known")}}


def _last_repay_times(session: Session) -> dict[int, str]:
    """재결제가 붙은 주문마다 가장 늦게 수집한 재결제의 시각."""
    latest: dict[int, str] = {}
    for order_id, created_at in repay_link_times(session):
        key = int(order_id)
        latest[key] = max(latest.get(key, ""), _iso(created_at))
    # 시각을 모르는 주문은 정리할 목록에 넣지 않는다.
    return {order_id: stamp for order_id, stamp in latest.items() if stamp}


def _cleanup_row(order_id: int, row: dict[str, Any], order: Optional[Order]) -> dict[str, Any]:
    """정리할 옛 주문 한 줄. 반품은 집 전체 수가 아니라 실제로 나갈 수를 싣는다."""
    return {
        "order_id": order_id,
        "customer_name": getattr(order, "customer_name", "") or "",
        "status": getattr(order, "status", "") or "",
        "status_label": stage_label(getattr(order, "status", "")),
        "link_id": row["link_id"],
        "external_order_no": row["external_order_no"],
        "amount_total": row["amount_total"],
        "product_order_count": row["product_order_count"],
        "return_pending_count": row["return_pending_count"],
        "dispatched": row["dispatched"],
        "read_at": row["read_at"],
        "stale": row["stale"],
    }


def pending_origin_cleanup(session: Session, *, limit: int = ORIGIN_CLEANUP_LIMIT) -> dict[str, Any]:
    """재결제를 붙인 뒤 네이버에서 아직 정리하지 않은 옛 주문을 모두 모은다.

    옛 주문을 취소 · 반품하지 않으면 고객이 두 번 결제한 채로 남는다. 판단은 주문 창
    (:func:`origin_facts`)과 같다. 새 결제 뒤로 안 읽은 집이 먼저, 그다음은 최근 주문이다.

    Args:
        session: DB 세션.
        limit: 돌려줄 집 수.

    Returns:
        ``{"count", "rows", "truncated"}``. ``count`` 는 자르기 전 전체 수다.
    """
    since_by_order = _last_repay_times(session)
    order_ids = sorted(since_by_order)
    facts = _naver_facts(session, order_ids, relations=("NEW",))
    pending: list[tuple[int, dict[str, Any]]] = []
    for order_id in order_ids:
        for row in facts.get(order_id, {}).get("alive_rows") or []:
            row["stale"] = _is_stale(row, since_by_order[order_id])
            pending.append((order_id, row))
    if not pending:
        return {"count": 0, "rows": [], "truncated": False}
    orders = orders_by_id(session, {order_id for order_id, _row in pending})
    pending.sort(key=lambda item: (not item[1]["stale"], -item[0]))
    rows = [_cleanup_row(order_id, row, orders.get(order_id)) for order_id, row in pending]
    return {"count": len(rows), "rows": rows[:limit], "truncated": len(rows) > limit}
