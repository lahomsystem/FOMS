"""한 집의 네이버 사실(결제 · 반품 대기 · 승인할 묶음)을 모은다."""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.order_links import snapshots_of_household
from foms.areas.naver.service.claim_aggregate import aggregate_claim
from foms.areas.naver.service.claim_approve import is_cancel_approvable, is_return_approvable
from foms.areas.naver.service.claim_phase import claim_kind, extract_claim
from foms.areas.naver.service.claim_state import is_return_pending
from foms.areas.naver.service.detail import build_address, unwrap_detail
from foms.areas.naver.service.household import links_of_group
from foms.areas.naver.service.link_state import household_key
from foms.services.phone_search import normalize_phone_digits
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.order_candidates")

#: 후보를 찾는 기간(일). 가구는 실측·제작·시공까지 몇 달이 걸려 차액 결제가 늦게 온다.
CANDIDATE_WINDOW_DAYS = 180

#: 화면에 보여줄 후보 수.
CANDIDATE_LIMIT = 5

#: 정리를 기다리는 띠에 실을 집 수. 넘으면 잘랐다고 알린다.
ORIGIN_CLEANUP_LIMIT = 20

#: 직접 찾기의 결과 수. 넘으면 넘쳤다고 알린다.
SEARCH_LIMIT = 10

#: 검색어 최소 길이. 한 글자(성씨 `김`)는 주문 전체를 훑는 것과 같다.
SEARCH_MIN_LEN = 2

#: DB 에서 읽을 줄 수. 잘렸는지 알려면 보여줄 수보다 많이 읽어야 한다.
SEARCH_SCAN_CAP = 60

#: 후보 점수. 값보다 차례가 중요하다.
SCORE_RECIPIENT_PHONE = 100
SCORE_ORDERER_PHONE = 80
SCORE_NAME_ADDRESS = 60

#: 이름만 같은 경우. 동명이인일 수 있지만, 감추면 기존 주문이 없다고 읽고 주문을 또 만든다.
SCORE_NAME_ONLY = 40

#: 집(도로명 · 건물번호 · 동호수)만 같은 경우. 가족이 대신 결제했을 때다.
SCORE_ADDRESS_ONLY = 30

#: 이름이나 주소로 찾을 때 읽을 줄 수.
NAME_SCAN_CAP = 200


def _name_match_key(name: Any) -> str:
    """이름을 견줄 열쇠. 글자와 숫자만 남긴다.

    담당자가 붙인 별표나 띄어쓰기는 떼고, '님' 같은 덧붙임은 남긴다(동명이인이 늘지 않게).
    """
    return "".join(ch for ch in str(name or "") if ch.isalnum())


def _snapshot_keys(raw_snapshot: Any) -> dict[str, str]:
    """네이버 원본에서 후보를 찾을 단서를 뽑는다.

    Returns:
        ``{"recipient_phone", "orderer_phone", "name", "address"}``. 전화는 숫자만 남긴다.
        읽을 수 없으면 모두 빈 글자.
    """
    empty = {"recipient_phone": "", "orderer_phone": "", "name": "", "address": ""}
    if not isinstance(raw_snapshot, dict) or not raw_snapshot:
        return empty
    try:
        order, _product_order, shipping = unwrap_detail(raw_snapshot)
    except (ValueError, TypeError, AttributeError) as exc:  # 보조 정보라 흐름을 막지 않는다
        logger.warning("[NAVER] 후보 매칭 키 추출 실패: %s", exc)
        return empty
    return {
        "recipient_phone": normalize_phone_digits(shipping.get("tel1")) or "",
        "orderer_phone": normalize_phone_digits((order or {}).get("ordererTel")) or "",
        "name": str(shipping.get("name") or "").strip(),
        "address": build_address(shipping or {}),
    }


def _paid(product_order: dict[str, Any]) -> int:
    """상품주문의 결제 금액. 정수가 아니면 0 이다."""
    amount = product_order.get("totalPaymentAmount")
    return amount if isinstance(amount, int) else 0


def household_facts(session: Session, link: ExternalOrderLink) -> dict[str, Any]:
    """이 줄이 속한 집의 결제 금액 합과 클레임 집계를 함께 낸다.

    읽을 수 없는 원본은 클레임이 없는 것으로 센다. 모르는 집에 재결제를 권하면 고객 청구액이
    바뀌기 때문이다.

    Returns:
        ``{"amount_total", "claim_code", "claim_kind", "claim_label"}``.
    """
    if not (link.group_key or link.external_order_no):
        return {"amount_total": 0, **aggregate_claim([])}
    total = 0
    claims: list[dict[str, Any]] = []
    for snapshot in snapshots_of_household(session, channel=link.channel, group_key=link.group_key,
                                           external_order_no=link.external_order_no):
        claim = _claim_facts(snapshot)
        claims.append({"phase": claim["phase"], "type": claim["kind"]})
        product_order = _product_order_of(snapshot)
        if product_order is not None:
            total += _paid(product_order)
    return {"amount_total": total, **aggregate_claim(claims)}


def _product_order_of(snapshot: Any) -> Optional[dict[str, Any]]:
    """원본의 ``productOrder`` 덩이. 덩이가 없으면 ``None``."""
    product_order = snapshot.get("productOrder") if isinstance(snapshot, dict) else None
    return product_order if isinstance(product_order, dict) else None


def _merge_read_at(current: str, incoming: str) -> str:
    """두 조회 시각 가운데 이른 쪽을 남긴다. 빈 글자는 없는 것으로 본다.

    형제 하나만 최근에 읽었는데 집 전체가 최신인 것처럼 보이면 안 된다.
    """
    if not current:
        return incoming
    if not incoming:
        return current
    return min(current, incoming)


def _return_pending(raw_snapshot: Any, triage_state: Any) -> bool:
    """이 상품주문에 반품 접수가 실제로 나가는지.

    보내는 쪽과 같은 판단을 쓴다. 조건이 갈리면 화면이 말한 건수와 나가는 건수가 달라진다.
    """

    return is_return_pending(SimpleNamespace(raw_snapshot=raw_snapshot,
                                             triage_state=triage_state))


def _approve_group_key(link_id: Any, raw_snapshot: Any) -> tuple[str, str, str]:
    """이 상품주문이 속한 집 열쇠. 승인은 집마다 한 번이라 이것으로 묶는다.

    주문번호만으로 묶으면 배송지를 나눈 주문에서 서로 다른 두 집이 합쳐진다.

    Args:
        link_id: 연결 줄 번호. 원본이 깨졌을 때 열쇠 대신 쓰인다.
        raw_snapshot: 네이버 원본.
    """

    return household_key(SimpleNamespace(id=link_id, raw_snapshot=raw_snapshot))


def _add_approve_group(groups: dict[Any, dict[str, Any]], *, key: Any, link_id: int,
                       external_order_no: Any) -> None:
    """상품주문 하나를 집 표에 넣는다. 승인할 건은 :func:`_approve_groups_view` 가 고른다.

    집을 대표하는 줄은 번호가 가장 작은 줄이다. 읽은 차례에 따라 바뀌면 같은 집이 그릴 때마다
    다른 창을 연다.

    Args:
        groups: 집 열쇠마다 모으는 표. 이 자리에서 고친다.
        key: 집 열쇠.
        link_id: 이 상품주문의 연결 줄 번호.
        external_order_no: 네이버 주문번호.
    """
    group = groups.get(key)
    if group is None:
        groups[key] = {"link_id": int(link_id),
                       "external_order_no": str(external_order_no or "").strip()}
        return
    group["link_id"] = min(group["link_id"], int(link_id))


def _approve_amount(raw_snapshot: Any) -> int:
    """승인 창에 적을 결제 금액. 덩이로 온 원본과 평평한 원본을 모두 읽는다."""

    _order, product_order, _shipping = unwrap_detail(raw_snapshot or {})
    amount = (product_order or {}).get("totalPaymentAmount")
    return int(amount) if isinstance(amount, int) else 0


def _approve_groups_view(session: Session, groups: dict[Any, dict[str, Any]],
                         axis: str) -> list[dict[str, Any]]:
    """집 표에서 승인할 것이 있는 집만 화면용 목록으로 편다.

    보내는 쪽과 똑같이 집을 다시 모아 같은 판단으로 고른다. 이 주문에 붙은 줄만 세면 다른
    주문에 붙었거나 아직 안 붙은 형제가 빠져, 화면이 말한 것보다 많은 환불이 나간다.

    Args:
        session: DB 세션.
        groups: :func:`_add_approve_group` 이 모은 집 표.
        axis: ``"cancel"`` 이나 ``"return"``.

    Returns:
        ``[{"link_id", "external_order_no", "product_order_count", "targets"}]``.
        ``product_order_count`` 는 집 전체 수, ``targets`` 는 승인할 건의 목록이다.
    """
    approvable = is_cancel_approvable if axis == "cancel" else is_return_approvable
    rows: list[dict[str, Any]] = []
    for group in sorted(groups.values(), key=lambda item: item["link_id"]):
        household = links_of_group(session, group["link_id"])
        targets = [{"link_id": int(row.id),
                    "external_id": str(row.external_id or "").strip(),
                    "amount": _approve_amount(row.raw_snapshot)}
                   for row in household if approvable(row)]
        if not targets:
            continue
        rows.append({
            "link_id": group["link_id"],
            "external_order_no": group["external_order_no"],
            "product_order_count": len(household),
            "targets": sorted(targets, key=lambda item: item["link_id"]),
        })
    return rows


def _add_alive_row(rows: list[dict[str, Any]], *, link_id: int, external_order_no: Any,
                   external_id: Any, amount: int, dispatched: bool,
                   return_pending: bool, read_at: str) -> None:
    """살아 있는 상품주문 하나를 주문번호로 묶어 넣는다. 이미 있는 집이면 더한다.

    하나라도 발송됐으면 집 전체를 발송으로 본다. 그런 집은 취소가 거절되고 반품만 된다.

    Args:
        rows: 모으는 목록. 이 자리에서 고친다.
        link_id: 연결 줄 번호. 집에서 처음 만난 것이 집을 대표한다.
        external_order_no: 네이버 주문번호. 비었으면 넣지 않는다.
        external_id: 네이버 상품주문번호.
        amount: 결제 금액.
        dispatched: 발송됐는지.
        return_pending: 반품 접수가 실제로 나갈 건인지.
        read_at: 네이버에서 마지막으로 읽은 시각(ISO 글자, UTC).
    """
    order_no = str(external_order_no or "").strip()
    if not order_no:
        return
    row = next((row for row in rows if row["external_order_no"] == order_no), None)
    if row is None:
        row = {"link_id": int(link_id), "external_order_no": order_no, "product_order_ids": [],
               "amount_total": 0, "product_order_count": 0, "dispatched": False,
               "return_pending_count": 0, "read_at": read_at}
        rows.append(row)
    product_order_id = str(external_id or "").strip()
    if product_order_id and product_order_id not in row["product_order_ids"]:
        row["product_order_ids"].append(product_order_id)
    row["amount_total"] += int(amount or 0)
    row["product_order_count"] += 1
    row["dispatched"] = row["dispatched"] or bool(dispatched)
    row["return_pending_count"] += 1 if return_pending else 0
    row["read_at"] = _merge_read_at(row["read_at"], read_at)


def _claim_facts(raw_snapshot: Any) -> dict[str, str]:
    """원본 하나에서 클레임 단계 · 종류 · 사유를 꺼낸다.

    Returns:
        ``{"phase", "kind", "detailed_reason"}``. 읽을 수 없으면 모두 빈 글자.
    """
    empty = {"phase": "", "kind": "", "detailed_reason": ""}
    if not isinstance(raw_snapshot, dict) or not raw_snapshot:
        return empty
    try:
        claim = extract_claim(raw_snapshot)
        return {
            "phase": str(claim.get("phase") or ""),
            "kind": claim_kind(claim),
            "detailed_reason": str(claim.get("detailed_reason") or "").strip(),
        }
    except (ValueError, TypeError, AttributeError) as exc:  # 보조 정보라 흐름을 막지 않는다
        logger.warning("[NAVER] 후보 클레임 추출 실패: %s", exc)
        return empty
