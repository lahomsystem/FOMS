"""네이버에서는 취소됐는데 우리 쪽에 남은 주문을 찾는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, selectinload

from foms.areas.naver.service.axes import CLAIM_KIND_LABELS
from foms.areas.naver.service.claim_phase import CLAIM_PHASE_DONE
from foms.areas.naver.service.link_mirror import snapshot_from_mirror
from foms.areas.naver.service.repay_marks import (
    DISCARDABLE_STATUSES,
    GHOST_CLAIM_KINDS,
    GHOST_CLAIM_PHASES,
    GHOST_LIST_LIMIT,
    PARTIAL_LIST_LIMIT,
    PARTIAL_PENDING_PHASES,
    REPAY_EXPECTED_BLOCK_TEXT,
    _claim_of,
    _ghost_snapshot_projection,
    read_repay_expected,
    read_repay_settled,
    stage_label,
)
from foms.services.erp_display import manager_display_name
from foms.services.orders.measure_progress import judge_measure_progress
from models import ExternalOrderLink, Order


def _new_bucket() -> dict[str, Any]:
    """연결 줄을 접어 담을 빈 그릇."""
    return {
        "link_count": 0, "canceled": 0, "amount_total": 0,
        # 클레임이 걸린 줄만 더한 금액. 일부만 취소된 주문의 환불 예정액을 말할 때 쓴다.
        "canceled_amount": 0,
        "order_nos": [], "claim_labels": set(), "phases": set(), "kinds": set(),
        # 화면이 열어 줄 대표 줄. 목록에는 되돌릴 수 없는 버튼을 두지 않고, 판단할 재료가 있는 자리로 보낸다.
        "lead_link_id": None,
    }


def _fold_link(bucket: dict[str, Any], *, snapshot: Any, order_no: Any,
               link_id: Any) -> tuple[str, str, str]:
    """연결 줄 하나를 그릇에 더한다. 무엇을 취소로 세는지는 여기서만 정한다.

    목록과 상세 화면이 셈법을 따로 가지면 같은 주문을 다르게 판정한다.

    Args:
        bucket: :func:`_new_bucket` 이 만든 그릇. 그 자리에서 고친다.
        snapshot: 네이버 원본.
        order_no: 네이버 주문번호.
        link_id: 연결 줄 번호.

    Returns:
        그 줄의 ``(클레임 상태 원문, 단계, 종류)``.
    """
    bucket["link_count"] += 1
    if bucket["lead_link_id"] is None:
        bucket["lead_link_id"] = int(link_id)
    claim, phase, kind = _claim_of(snapshot)
    if phase in GHOST_CLAIM_PHASES and kind in GHOST_CLAIM_KINDS:
        bucket["canceled"] += 1
        bucket["claim_labels"].add(claim)
        bucket["phases"].add(phase)
        bucket["kinds"].add(kind)
    product_order = snapshot.get("productOrder") if isinstance(snapshot, dict) else None
    if isinstance(product_order, dict):
        amount = product_order.get("totalPaymentAmount")
        if isinstance(amount, int):
            bucket["amount_total"] += amount
            if phase in GHOST_CLAIM_PHASES and kind in GHOST_CLAIM_KINDS:
                bucket["canceled_amount"] += amount
    text = str(order_no or "").strip()
    if text and text not in bucket["order_nos"]:
        bucket["order_nos"].append(text)
    return claim, phase, kind


def _claim_words(phases: set[str], kind: str) -> tuple[str, str]:
    """클레임 단계들을 ``(단계 코드, 화면 문구)`` 로 줄인다.

    문구까지 여기서 완성한다. 화면이 '완료'를 덧붙이면 확정 전 취소도 끝난 것처럼 읽힌다.
    """
    if phases == {CLAIM_PHASE_DONE}:
        return "done", f"{kind} 완료"
    if CLAIM_PHASE_DONE in phases:
        return "mixed", f"{kind} — 확정 전 포함"
    if phases:
        return "pending", f"{kind} 요청 — 확정 전"
    return "", ""


def _discard_block(*, whole: bool, claim_phase: str, repay_expected: bool) -> str:
    """휴지통이 잠긴 까닭. 열려 있으면 빈 글자.

    살아 있는 결제, 확정 전, 재결제 예정 차례로 고른다. 사람이 먼저 알아야 할 것이 앞이다.
    마침표는 화면이 붙인다.
    """
    if not whole:
        return "이 주문에는 아직 살아 있는 결제가 있습니다"
    if claim_phase != "done":
        return "네이버가 아직 취소를 확정하지 않았습니다"
    return REPAY_EXPECTED_BLOCK_TEXT if repay_expected else ""


def _discard_verdict(bucket: dict[str, Any], status: str, *,
                     repay_expected: bool = False) -> dict[str, Any]:
    """접은 연결 줄과 진행 단계로 휴지통에 보내도 되는지 가린다.

    열리는 조건과 사유를 적는 조건은 따로다. 붙은 줄이 모두 확정된 취소 · 반품일 때만 열고(돈),
    접수를 지난 주문은 관리자가 왜 접는지 적어야 한다(실측 방문 같은 이력).

    Args:
        bucket: :func:`_fold_link` 로 접은 그릇.
        status: 주문의 진행 단계.
        repay_expected: 사람이 '재결제 예정'을 켰는가. 켰으면 잠근다.
    """
    kind = CLAIM_KIND_LABELS.get(
        "RETURN" if "RETURN" in bucket["kinds"] else "CANCEL", "취소")
    claim_phase, claim_text = _claim_words(bucket["phases"], kind)
    # 일부만 취소됐거나 살아 있는 추가결제가 붙은 주문은 여기서 걸러진다.
    whole = bool(bucket["link_count"]) and bucket["canceled"] == bucket["link_count"]
    return {
        "claim_kind": kind,
        "claim_phase": claim_phase,
        "claim_text": claim_text,
        # 확정 전에 접으면 취소가 거부됐을 때 살아 있어야 할 주문이 휴지통에 있다.
        "can_discard": whole and claim_phase == "done" and not repay_expected,
        "discard_needs_reason": status not in DISCARDABLE_STATUSES,
        "discard_block": _discard_block(whole=whole, claim_phase=claim_phase, repay_expected=repay_expected),
        "status_label": stage_label(status),
    }


def _live_orders(session: Session, order_ids: list[int]) -> list[Order]:
    """휴지통에 없는 주문을 실측 일정과 함께 읽는다."""
    if not order_ids:
        return []
    return (
        session.query(Order)
        .filter(Order.id.in_(order_ids), Order.not_deleted_filter())  # perf-ok: 번호로 한 번에
        # 실측 판정이 일정을 읽으므로 함께 가져온다. 빼면 주문마다 한 번씩 더 묻는다.
        .options(selectinload(Order.schedule_dates))
        .all()
    )


def _biggest_first(views: list[dict[str, Any]], limit: int) -> dict[str, Any]:
    """금액이 큰 것부터 줄 세워 ``limit`` 건만 담는다. 건수는 모두 센다."""
    views.sort(key=lambda row: (-int(row["naver_amount_total"] or 0), -row["order_id"]))
    return {"count": len(views), "rows": views[:limit]}


def _sales_name(order: Order) -> str:
    """영업 담당 이름. 주문 문서에 없으면 옛 담당 칸을 쓴다."""
    data = order.structured_data
    parties = (data or {}).get("parties") if isinstance(data, dict) else None
    return manager_display_name(parties) or str(order.manager_name or "").strip()


def _ghost_row(order: Order, bucket: dict[str, Any], repay: dict[str, Any] | None) -> dict[str, Any]:
    """전부 취소된 주문 한 줄."""
    status = str(order.status or "")
    return {
        "order_id": int(order.id),
        "customer_name": order.customer_name or "",
        "sales_assignee_name": _sales_name(order),
        "phone": order.phone or "",
        "status": status,
        "received_date": order.received_date or "",
        "payment_amount": order.payment_amount or 0,
        "naver_order_nos": bucket["order_nos"],
        "naver_link_count": bucket["link_count"],
        "lead_link_id": bucket["lead_link_id"],
        "naver_amount_total": bucket["amount_total"],
        # 보여 주기만 한다. 휴지통 판정은 이 값을 보지 않는다.
        "measure": judge_measure_progress(order),
        "repay_expected": repay,
        **_discard_verdict(bucket, status, repay_expected=bool(repay)),
    }


def find_ghost_orders(session, *, limit: int = GHOST_LIST_LIMIT) -> dict[str, Any]:
    """네이버 결제가 모두 취소됐는데 살아 있는 주문 목록.

    Args:
        session: DB 세션.
        limit: 목록에 담을 최대 건수.

    Returns:
        ``{"count": 전체 건수, "rows": [...]}``.
    """
    buckets: dict[int, dict[str, Any]] = {}
    for order_id, snapshot, order_no, link_id in _mirror_link_rows(session):
        bucket = buckets.setdefault(order_id, _new_bucket())
        _fold_link(bucket, snapshot=snapshot, order_no=order_no, link_id=link_id)
    ghost_ids = [order_id for order_id, bucket in buckets.items()
                 if bucket["link_count"] and bucket["canceled"] == bucket["link_count"]]

    views: list[dict[str, Any]] = []
    for order in _live_orders(session, ghost_ids):
        # 재결제 예정인 주문은 목록에 남기고 휴지통만 잠근다. 사람이 끝냈다고 적은 주문은 뺀다.
        # 예정 표시를 푼 주문은 끝낸 기록이 남아 있어도 숨기지 않는다.
        repay = read_repay_expected(order)
        if repay and read_repay_settled(order):
            continue
        views.append(_ghost_row(order, buckets[int(order.id)], repay))
    return _biggest_first(views, limit)


def _mirror_link_rows(session) -> list[tuple]:
    """주문에 붙은 연결 줄을 모두 읽는다. 두 목록이 함께 쓴다.

    원본(``raw_snapshot``)은 커서 줄마다 따로 읽혀 느리다. 옮겨 적어 둔 칸으로 판정하고, 아직
    옮겨 적지 않은 줄(``claim_status`` 가 빈 줄)만 원본에서 필요한 칸을 읽는다.

    Returns:
        ``(order_id, snapshot, external_order_no, link_id)`` 목록. ``snapshot`` 은 옮겨 적은 칸을
        원본과 같은 모양으로 되돌린 것이라 판정 함수를 하나만 쓴다.
    """
    rows = (
        session.query(ExternalOrderLink.order_id, ExternalOrderLink.claim_status,
                      ExternalOrderLink.claim_type, ExternalOrderLink.payment_amount,
                      ExternalOrderLink.external_order_no, ExternalOrderLink.id)
        .filter(ExternalOrderLink.order_id.isnot(None))
        .all()
    )
    stale_ids = [int(link_id) for _oid, claim_status, _t, _a, _no, link_id in rows
                 if claim_status is None]
    stale_snapshots: dict[int, Any] = {}
    if stale_ids:
        stale_snapshots = {
            int(link_id): snapshot
            for link_id, snapshot in session.query(
                ExternalOrderLink.id,
                _ghost_snapshot_projection(session).label("raw_snapshot"))
            .filter(ExternalOrderLink.id.in_(stale_ids))  # perf-ok: 아직 옮겨 적지 않은 줄만
            .all()
        }
    out: list[tuple] = []
    for order_id, claim_status, claim_type, amount, order_no, link_id in rows:
        snapshot = (stale_snapshots.get(int(link_id)) if claim_status is None
                    else snapshot_from_mirror(claim_status=claim_status,
                                              claim_type=claim_type,
                                              payment_amount=amount))
        out.append((int(order_id), snapshot, order_no, link_id))
    return out


def _partial_of(households: list[dict[str, Any]]) -> dict[str, Any] | None:
    """한 주문의 집들에서 확정 전 클레임을 찾는다. 살아 있는 상품주문이 없으면 ``None``."""
    # 집이 통째로 취소되지 않았어도 센다. 한 집 안에서 일부만 취소를 요청하는 일이 있다.
    dead = [bucket for bucket in households if bucket["canceled"]]
    alive_links = sum(bucket["link_count"] - bucket["canceled"] for bucket in households)
    pending = [bucket for bucket in dead if bucket["phases"] & set(PARTIAL_PENDING_PHASES)]
    if not pending or not alive_links:
        return None
    # 여러 집이 걸리면 연결 줄 번호가 가장 작은 집을 대표로 삼아, 볼 때마다 바뀌지 않게 한다.
    lead = min(pending, key=lambda bucket: int(bucket["lead_link_id"] or 0))
    return {"lead": lead, "dead": dead, "alive_links": int(alive_links)}


def _partial_row(order: Order, found: dict[str, Any]) -> dict[str, Any]:
    """일부만 취소된 주문 한 줄."""
    lead = found["lead"]
    verdict = _discard_verdict(lead, str(order.status or ""))
    return {
        "order_id": int(order.id),
        "customer_name": order.customer_name or "",
        "phone": order.phone or "",
        "status": str(order.status or ""),
        "status_label": verdict["status_label"],
        "payment_amount": order.payment_amount or 0,
        # 살아 있는 상품주문까지 더하면 환불 예정액이 틀린다.
        "naver_amount_total": int(lead["canceled_amount"] or 0),
        "dead_order_nos": list(dict.fromkeys(text for bucket in found["dead"] for text in bucket["order_nos"])),
        "dead_link_count": int(lead["canceled"]),
        "dead_whole_household": lead["canceled"] == lead["link_count"],
        "lead_household_link_count": int(lead["link_count"]),
        "alive_link_count": found["alive_links"],
        "lead_link_id": lead["lead_link_id"],
        "claim_kind": verdict["claim_kind"],
        "claim_phase": verdict["claim_phase"],
        "claim_text": verdict["claim_text"],
        "measure": judge_measure_progress(order),
    }


def find_partial_claim_orders(session, *,
                              limit: int = PARTIAL_LIST_LIMIT) -> dict[str, Any]:
    """일부만 취소 · 반품이 요청됐고 네이버가 아직 확정하지 않은 주문 목록.

    :func:`find_ghost_orders` 는 모두 취소된 주문만 센다. 추가결제가 살아 있는 주문의 본품 반품은
    거기에 나오지 않으므로 따로 보여 준다. 승인과 거부는 그 집의 상세 화면에서 한다.

    Args:
        session: DB 세션.
        limit: 목록에 담을 최대 건수.

    Returns:
        ``{"count": 전체 건수, "rows": [...]}``.
    """
    households: dict[int, dict[str, dict[str, Any]]] = {}
    for order_id, snapshot, order_no, link_id in _mirror_link_rows(session):
        by_no = households.setdefault(order_id, {})
        key = str(order_no or "").strip() or f"link:{int(link_id)}"
        bucket = by_no.setdefault(key, _new_bucket())
        _fold_link(bucket, snapshot=snapshot, order_no=order_no, link_id=link_id)

    picked = {order_id: found for order_id, by_no in households.items()
              if (found := _partial_of(list(by_no.values())))}
    views = [_partial_row(order, picked[int(order.id)]) for order in _live_orders(session, list(picked))]
    return _biggest_first(views, limit)
