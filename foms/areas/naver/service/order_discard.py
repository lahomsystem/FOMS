"""남은 주문을 버려도 되는지 가린다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.engine import Row
from sqlalchemy.orm import Session

from foms.areas.naver.service.axes import RELATION_LABELS
from foms.areas.naver.service.ghost_orders import _discard_verdict, _fold_link, _new_bucket
from foms.areas.naver.service.grouping import resolve_group_key
from foms.areas.naver.service.repay_marks import (
    GHOST_CLAIM_KINDS,
    GHOST_CLAIM_PHASES,
    _claim_of,
    read_repay_expected,
    read_repay_settled,
)
from foms.services.orders.measure_progress import judge_measure_progress
from foms.services.orders.soft_delete import read_order_trash
from foms.services.phone_search import normalize_phone_digits
from models import ExternalOrderLink, Order


def _delivery_phone(snapshot: dict[str, Any]) -> str:
    """배송지에 적힌 전화의 숫자. 없으면 빈 글자."""
    product_order = snapshot.get("productOrder")
    shipping = product_order.get("shippingAddress") if isinstance(product_order, dict) else None
    return normalize_phone_digits(shipping.get("tel1")) or "" if isinstance(shipping, dict) else ""


def find_repay_candidate_links(session, phones: list[str]) -> dict[str, list[dict[str, Any]]]:
    """같은 전화번호로 새로 들어와 아직 주문에 붙지 않은 집을 찾는다. 재결제일 수 있는 집이다.

    Args:
        session: DB 세션.
        phones: 결제가 취소된 주문의 전화번호 목록.

    Returns:
        ``{전화번호: [{external_order_no, link_id, created_at}]}``.
    """
    wanted = {normalize_phone_digits(phone) for phone in phones if phone}
    wanted.discard("")
    if not wanted:
        return {}
    pairs: dict[str, list[dict[str, Any]]] = {}
    rows = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.order_id.is_(None),
                ExternalOrderLink.sync_status == "COLLECTED")
        .order_by(ExternalOrderLink.id.desc())
        .limit(500)  # perf-ok: 아직 붙지 않은 집만, 새것부터
        .all()
    )
    for link in rows:
        snapshot = link.raw_snapshot if isinstance(link.raw_snapshot, dict) else {}
        tel = _delivery_phone(snapshot)
        # 이미 취소된 집은 재결제가 아니다. 취소가 거부 · 철회된 집은 살아 있으므로 남긴다.
        if not tel or tel not in wanted or _claim_of(snapshot)[1] in GHOST_CLAIM_PHASES:
            continue
        seen = pairs.setdefault(tel, [])
        order_no = str(link.external_order_no or "")
        if any(row["external_order_no"] == order_no for row in seen):
            continue
        seen.append({
            "external_order_no": order_no,
            "link_id": int(link.id),
            "created_at": link.created_at,
        })
    return pairs


def attach_repay_candidates(session, ghosts: dict[str, Any]) -> None:
    """취소된 주문 목록의 줄마다 재결제일 수 있는 집을 붙인다. 받은 목록을 그 자리에서 고친다."""
    rows = ghosts.get("rows") or []
    if not rows:
        return
    pairs = find_repay_candidate_links(session, [row["phone"] for row in rows])
    for row in rows:
        digits = normalize_phone_digits(row["phone"]) or ""
        row["repay_candidates"] = pairs.get(digits, [])


def _alive_house_text(houses: list[dict[str, Any]]) -> str:
    """살아 있는 집을 두 집까지 적고 나머지는 몇 집인지만 적는다. 목록이 비면 빈 글자."""
    if not houses:
        return ""
    shown = [
        f"{RELATION_LABELS.get(house['relation'], '결제')} {house['external_order_no']}"
        f"({house['amount']:,}원)"
        for house in houses[:2]
    ]
    text = ", ".join(shown)
    if len(houses) > 2:
        text = f"{text} 외 {len(houses) - 2}집"
    return text


def _pair_amounts(session, order_nos: list[str]) -> dict[str, int]:
    """네이버 주문번호마다 결제 금액을 더한다.

    :func:`find_repay_candidate_links` 는 새 줄 500개까지만 읽어 집이 잘릴 수 있다. 거기서 금액을
    더하면 화면이 틀린 돈을 말하므로, 찾은 주문번호만 다시 읽는다.
    """
    if not order_nos:
        return {}
    rows = (
        session.query(ExternalOrderLink.external_order_no, ExternalOrderLink.raw_snapshot)
        .filter(ExternalOrderLink.external_order_no.in_(order_nos),  # perf-ok: 찾은 몇 건만
                ExternalOrderLink.order_id.is_(None))
        .all()
    )
    totals: dict[str, int] = {}
    for order_no, snapshot in rows:
        product_order = snapshot.get("productOrder") if isinstance(snapshot, dict) else None
        amount = product_order.get("totalPaymentAmount") if isinstance(product_order, dict) else None
        totals[str(order_no or "")] = totals.get(str(order_no or ""), 0) + (
            amount if isinstance(amount, int) else 0)
    return totals


def _partial_discard_text(*, alive: dict[str, dict[str, Any]], house_keys: set[str],
                          group_key: str, bucket: dict[str, Any]) -> str:
    """일부만 취소된 주문의 휴지통이 왜 잠겼는지 적는다. 판정은 하지 않는다.

    한 주문에 취소된 옛 결제와 살아 있는 재결제가 함께 붙는다. 상품주문 수와 집 수를 한 문장에
    섞지 않고, 집 수로 말할 것이 있을 때만 집 수로 말한다.

    Args:
        alive: 살아 있는 줄이 있는 집(집 열쇠 → 집 요약).
        house_keys: 이 주문에 붙은 모든 집의 열쇠.
        group_key: 지금 열어 둔 집의 열쇠. 없을 수 있다.
        bucket: 연결 줄을 접은 그릇.
    """
    house_total = len(house_keys)
    alive_house_count = len(alive)
    dead_house_count = house_total - alive_house_count
    link_axis = ("부분 취소 건 — 상품주문 "
                 f"{bucket['link_count']}건 중 {bucket['canceled']}건만 취소됐습니다")
    if not group_key or group_key not in house_keys:
        return link_axis
    if group_key not in alive:
        # 담당자는 이 집을 '옛 주문'으로 안다.
        return ("이전 주문 취소 됐습니다 — "
                f"{_alive_house_text(list(alive.values()))}은 살아 있습니다")
    if dead_house_count >= 1:
        return ("이 주문에 붙은 "
                f"{house_total}집 중 {dead_house_count}집만 취소됐습니다 — 이 집을 포함한 "
                f"{alive_house_count}집은 살아 있습니다")
    return link_axis


def _not_shown() -> dict[str, Any]:
    """네이버 클레임이 없어 휴지통 칸을 그리지 않는 주문의 답."""
    return {"applicable": False, "can_discard": False, "discard_needs_reason": False,
            "discard_block": "", "repay_candidates": [], "repay_expected": None,
            "repay_settled": None, "in_ghost_band": False,
            "trashed": False, "trashed_at_text": "", "trashed_note": ""}


def _links_to_judge(session: Session, order_id: int) -> list[Row]:
    """한 주문에 붙은 연결 줄에서 판정에 쓰는 칸만 읽는다."""
    return (
        session.query(ExternalOrderLink.id, ExternalOrderLink.raw_snapshot,
                      ExternalOrderLink.external_order_no, ExternalOrderLink.group_key,
                      ExternalOrderLink.relation)
        .filter(ExternalOrderLink.order_id == int(order_id))  # perf-ok: 주문 1건
        .all()
    )


def _fold_households(rows: list[Row]) -> tuple[dict[str, Any], dict[str, dict[str, Any]], set[str]]:
    """연결 줄을 접어 ``(그릇, 살아 있는 집들, 모든 집의 열쇠)`` 를 돌려준다."""
    bucket = _new_bucket()
    alive: dict[str, dict[str, Any]] = {}
    house_keys: set[str] = set()
    for link in rows:
        _, phase, kind = _fold_link(bucket, snapshot=link.raw_snapshot,
                                    order_no=link.external_order_no, link_id=link.id)
        house_key = resolve_group_key(link)
        house_keys.add(house_key)
        if phase in GHOST_CLAIM_PHASES and kind in GHOST_CLAIM_KINDS:
            continue
        house = alive.setdefault(house_key, {
            "external_order_no": str(link.external_order_no or ""),
            "relation": str(link.relation or "NEW"),
            "amount": 0,
        })
        product_order = (link.raw_snapshot.get("productOrder")
                         if isinstance(link.raw_snapshot, dict) else None)
        amount = product_order.get("totalPaymentAmount") if isinstance(product_order, dict) else None
        if isinstance(amount, int):
            house["amount"] += amount
    return bucket, alive, house_keys


def _repay_candidates(session: Session, phone: str) -> list[dict[str, Any]]:
    """같은 전화번호로 새로 들어온 집과 그 금액."""
    pairs = find_repay_candidate_links(session, [phone])
    candidates = pairs.get(normalize_phone_digits(phone) or "", [])
    totals = _pair_amounts(session, [row["external_order_no"] for row in candidates])
    for row in candidates:
        row["amount"] = totals.get(row["external_order_no"], 0)
    return candidates


def judge_order_discard(session, order_id: int, *, group_key: str = "") -> dict[str, Any]:
    """주문 하나를 휴지통에 보내도 되는지 가린다. 상세 화면의 휴지통 버튼이 쓴다.

    셈법과 판정은 목록(:func:`~foms.areas.naver.service.ghost_orders.find_ghost_orders`)과 같은
    함수를 쓴다. 다르면 살아 있는 추가결제가 붙은 주문을 버리게 된다.

    Args:
        session: DB 세션.
        order_id: 우리 주문 번호.
        group_key: 지금 열어 둔 집의 열쇠. 잠긴 까닭을 적을 때만 쓴다.
    """
    rows = _links_to_judge(session, order_id)
    if not rows:
        return _not_shown()
    bucket, alive, house_keys = _fold_households(rows)
    order = session.get(Order, int(order_id))
    if order is None or not bucket["canceled"]:
        return _not_shown()

    status = str(order.status or "")
    repay = read_repay_expected(order)
    settled = read_repay_settled(order) if repay else None
    verdict = _discard_verdict(bucket, status, repay_expected=bool(repay))
    trash = read_order_trash(order)
    whole = bucket["canceled"] == bucket["link_count"]
    # 잠긴 까닭은 뒤로 갈수록 먼저 알려야 할 사실이라 덮어쓴다.
    if not whole:
        verdict["discard_block"] = _partial_discard_text(
            alive=alive, house_keys=house_keys, group_key=group_key, bucket=bucket)
    if settled:
        verdict["discard_block"] = "재결제를 받음 처리했습니다 — 되돌리면 다시 재결제 기다림이 됩니다"
    if trash["trashed"]:
        verdict["can_discard"] = False
        verdict["discard_block"] = "이미 휴지통에 있습니다 — 주문 목록 휴지통에서 되돌립니다"
    return {
        "applicable": True,
        "order_id": int(order.id),
        "customer_name": order.customer_name or "",
        "status": status,
        "link_count": bucket["link_count"],
        "canceled_count": bucket["canceled"],
        "repay_candidates": _repay_candidates(session, order.phone or "") if verdict["can_discard"] else [],
        "measure": judge_measure_progress(order),
        "repay_expected": repay,
        "repay_settled": settled,
        # 목록에 지금 나오는 주문인가. 화면이 따로 세면 목록과 다른 말을 하게 된다.
        "in_ghost_band": whole and not trash["trashed"] and not settled,
        **trash,
        **verdict,
    }
