"""반품 · 취소를 보낼 수 있는 상태인지 가린다."""

from __future__ import annotations

import copy
from datetime import datetime
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.service.claim_blocks import MONEY_BACK_CLAIM_KINDS
from foms.areas.naver.service.claim_phase import (
    CLAIM_PHASE_DONE,
    CLAIM_PHASE_PROGRESS,
    CLAIM_PHASE_REQUESTED,
    blocks_irreversible,
    claim_kind,
    extract_claim,
)
from foms.areas.naver.service.claim_reasons import CANCEL_SCOPE_PARTIAL
from foms.areas.naver.service.link_state import is_addon_link, naver_dispatched_at, triage_of
from models import ExternalOrderLink


def return_state(link: ExternalOrderLink) -> dict[str, Any]:
    """반품 접수 상태(``triage_state["return"]``)를 준다. 없으면 빈 dict.

    발송처리 상태(``fulfillment``)와 따로 둔다. 한데 섞으면 실패 표시를 지울 때 반품 기록까지 지워진다.

    Args:
        link: 연결 줄.

    Returns:
        적힌 값 그대로다. 베낀 것이 아니므로 읽기만 한다.
    """
    state = link.triage_state or {}
    value = state.get("return")
    return value if isinstance(value, dict) else {}


def write_return_state(link: ExternalOrderLink, patch: dict[str, Any]) -> None:
    """``triage_state["return"]`` 에 ``patch`` 를 더해 적는다.

    Args:
        link: 연결 줄.
        patch: 더할 칸과 값.
    """
    state = copy.deepcopy(link.triage_state or {})
    bucket = state.get("return")
    if not isinstance(bucket, dict):
        bucket = {}
    bucket.update(patch)
    state["return"] = bucket
    link.triage_state = state
    flag_modified(link, "triage_state")


def mark_return_failures(rows: dict[str, ExternalOrderLink], failures: dict[str, str],
                          *, stamp: datetime) -> None:
    """반품 접수에 실패한 상품주문의 반품 칸에 실패를 적는다.

    ``fulfillment.last_error`` 는 사람이 확인하면 지워지지만 이 기록은 남는다. 없으면 실패한 줄과 아직 보내지
    않은 줄을 가를 수 없다. 실패한 줄은 다시 보내야 하므로 ``requested_at`` 은 건드리지 않는다.

    Args:
        rows: 상품주문번호마다의 연결 줄.
        failures: 상품주문번호마다의 실패 까닭.
        stamp: 적을 시각.
    """
    for pid, reason in failures.items():
        row = rows.get(pid)
        if row is None:
            continue
        write_return_state(row, {"failed_at": stamp.isoformat(),
                                  "failed_reason": str(reason)[:500]})


def return_failure(link: ExternalOrderLink) -> dict[str, str]:
    """이 상품주문의 반품 접수가 실패한 기록. 화면과 서버가 함께 쓴다.

    Args:
        link: 연결 줄(상품주문 1건).

    Returns:
        ``{"failed_at", "failed_reason"}``. 실패한 기록이 없으면 둘 다 빈 문자열이다.
    """
    state = return_state(link)
    return {"failed_at": str(state.get("failed_at") or ""),
            "failed_reason": str(state.get("failed_reason") or "")}


#: 구매확정을 뜻하는 상품주문 상태(``productOrderStatus``). 이 뒤에는 네이버가 반품 · 취소 요청을 받지 않아
#: 구매자와 이야기한 뒤 판매자센터에서 처리해야 한다(공개 토론 #1618).
PURCHASE_DECIDED_STATUS = "PURCHASE_DECIDED"

#: 구매확정된 주문에서 다음에 할 일. 버튼 안내와 서버의 거절 글이 함께 쓴다.
PURCHASE_DECIDED_BLOCK_TEXT = (
    "구매확정된 주문이라 네이버가 반품 접수를 받지 않습니다 — 판매자센터 "
    "[판매관리 > 구매확정 내역]에서 구매자와 협의 후 취소 처리해야 합니다."
)


def is_purchase_decided(link: ExternalOrderLink) -> bool:
    """구매확정되어 반품 · 취소를 보낼 수 없는 상품주문인지.

    옮겨 적은 칸(``product_order_status``)을 먼저 보고, 비어 있는 옛 줄은 원본에서 읽는다.

    Args:
        link: 연결 줄(상품주문 1건).

    Returns:
        구매확정이면 True.
    """
    mirror = str(getattr(link, "product_order_status", "") or "").strip().upper()
    if mirror:
        return mirror == PURCHASE_DECIDED_STATUS
    snapshot = link.raw_snapshot if isinstance(link.raw_snapshot, dict) else {}
    product = snapshot.get("productOrder")
    nested = product.get("productOrderStatus") if isinstance(product, dict) else None
    flat = snapshot.get("productOrderStatus")
    return str(nested or flat or "").strip().upper() == PURCHASE_DECIDED_STATUS


def is_return_pending(link: ExternalOrderLink) -> bool:
    """이 상품주문에 반품 접수를 보내야 하는지. 화면이 말하는 건수와 서버가 고르는 대상이 이 함수로 맞는다.

    이미 발송했고, 우리가 아직 접수하지 않았고, 구매확정 전이어야 한다. 발송하지 않은 것은 반품이 아니라 취소다.
    판매자센터에서 직접 보낸 건은 우리 기록이 없어 네이버 원본의 발송 시각도 함께 본다. 이미 접수했는지는 우리
    기록으로만 가린다. 네이버의 ``requestChannel`` 로는 우리가 낸 것과 판매자센터에서 낸 것을 가를 수 없다.

    Args:
        link: 연결 줄.

    Returns:
        반품 접수를 보낼 건이면 True.
    """
    if is_purchase_decided(link):
        return False
    dispatched = bool(triage_of(link).get("dispatched_at") or naver_dispatched_at(link))
    return dispatched and not return_state(link).get("requested_at")


def return_sendable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 반품 접수를 실제로 보낼 수 있는지. :func:`is_return_pending` 에 더해 막는 클레임이 없어야 한다.

    :func:`_claim_guard` 와 같은 판정을 쓴다. 다르면 화면이 열어 준 버튼을 서버가 거절한다.
    :func:`request_return` 은 여기서 걸린 줄만 빼고 나머지를 보내며, 뺀 줄에는 까닭을 적고 실패로 센다.

    Args:
        link: 연결 줄(상품주문 1건).

    Returns:
        보낼 수 있으면 True.
    """
    return (is_return_pending(link)
            and not blocks_irreversible(extract_claim(link.raw_snapshot or {})))


def cancel_sendable(link: ExternalOrderLink) -> bool:
    """이 상품주문을 판매자가 직접 취소할 수 있는지. 화면의 선택 칸 · 건수와 서버가 고르는 대상이 이 함수로 맞는다.

    우리가 아직 취소하지 않았고, 발송하지 않았고(우리 기록과 네이버 원본을 함께 본다), 막는 클레임이 없어야 한다.
    이미 나간 물건은 취소가 아니라 반품이다.

    Args:
        link: 연결 줄(상품주문 1건).

    Returns:
        취소를 보낼 수 있으면 True.
    """
    state = triage_of(link)
    if state.get("canceled_at"):
        return False
    if state.get("dispatched_at") or naver_dispatched_at(link):
        return False
    return not blocks_irreversible(extract_claim(link.raw_snapshot or {}))


def is_partial_canceled(link: ExternalOrderLink) -> bool:
    """우리가 일부만 골라 취소한 상품주문인지. 이 줄은 발주확인 · 발송처리에서 빠지지만 집을 막지는 않는다.

    Args:
        link: 연결 줄(상품주문 1건).

    Returns:
        ``canceled_at`` 이 있고 ``cancel_scope`` 가 ``partial`` 이면 True.
    """
    state = triage_of(link)
    return bool(state.get("canceled_at")) and state.get("cancel_scope") == CANCEL_SCOPE_PARTIAL


def claim_blocked_rows(links: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """클레임이 걸려 되돌릴 수 없는 일을 보내면 안 되는 줄. :func:`_claim_guard` 와 같은 판정이다.

    우리가 일부 취소한 줄도 여기서 빼지 않는다. 부르는 쪽이 두 목록을 저마다 뺀다.

    Args:
        links: 한 집의 연결 줄 전부나 일부.

    Returns:
        보낼 대상에서 빼야 할 줄. 받은 차례 그대로다.
    """
    return [row for row in links
            if blocks_irreversible(extract_claim(row.raw_snapshot or {}))]


def cancel_locks_household_state(state: dict[str, Any]) -> bool:
    """집 전체를 막는 취소 기록인지.

    ``cancel_scope`` 가 ``partial`` 이 아닌 취소는 모두 집 전체를 막는다. 이 칸이 없는 옛 기록은 집 전체를 취소한
    것이고, 모르는 값을 일부 취소로 읽으면 취소한 상품주문이 발송될 수 있다.

    Args:
        state: :func:`triage_of` 가 준 값.

    Returns:
        집을 막아야 하면 True.
    """
    return bool(state.get("canceled_at")) and state.get("cancel_scope") != CANCEL_SCOPE_PARTIAL


def cancel_lock(links: list[ExternalOrderLink]) -> bool:
    """취소 때문에 집이 통째로 막혔는지. 화면의 취소 표시가 이 값을 쓴다.

    Args:
        links: 한 집의 연결 줄 전부.

    Returns:
        집 전체를 막는 취소가 하나라도 있거나 모든 줄이 취소되었으면 True. 빈 목록은 False.
    """
    if any(cancel_locks_household_state(triage_of(row)) for row in links):
        return True
    return bool(links) and all(triage_of(row).get("canceled_at") for row in links)


def addon_return_covered(link: ExternalOrderLink,
                         scope_ids: frozenset[str]) -> bool:
    """본품을 반품하기 전에 이 추가구성상품이 먼저 처리되었는지.

    네이버는 추가구성상품을 모두 접수한 뒤에야 본품 반품을 받는다(판매자센터 FAQ 3880). 다음 가운데 하나면 된다.

    * 이번에 함께 보낸다.
    * 우리가 이미 반품이나 취소를 보냈다. 다음 수집 전에는 네이버 원본에 아직 없어 우리 기록을 본다.
    * 네이버에 취소나 반품이 요청 · 처리 중 · 완료로 올라 있다. 교환은 물건이 다시 나가므로 치지 않고, 거부되었거나
      모르는 상태도 치지 않는다.

    Args:
        link: 추가구성상품의 연결 줄.
        scope_ids: 이번에 반품을 접수할 상품주문번호.

    Returns:
        먼저 처리되었으면 True.
    """
    if str(link.external_id) in scope_ids:
        return True
    if return_state(link).get("requested_at") or triage_of(link).get("canceled_at"):
        return True
    claim = extract_claim(link.raw_snapshot or {})
    if (claim.get("phase") or "") not in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS,
                                          CLAIM_PHASE_DONE):
        return False
    return claim_kind(claim) in MONEY_BACK_CLAIM_KINDS


def addon_return_gap(links: list[ExternalOrderLink],
                     scope: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """본품을 반품하거나 취소할 때 함께 처리해야 하는데 빠진 추가구성상품.

    하나라도 있으면 부르는 쪽은 한 건도 보내지 않는다. 그대로 보내면 네이버가 본품만 거절하고, 함께 보낸
    추가구성상품만 환불되어 되돌릴 수 없다. 이미 처리된 추가구성상품은 빠진 것으로 세지 않는다.

    어느 본품의 추가구성상품인지는 짐작한 값이라 가르지 않고 집 전체를 본다. 다른 본품의 것 때문에 막힐 수도 있지만
    그런 집은 판매자센터에서 처리한다.

    Args:
        links: 한 집의 연결 줄 전부.
        scope: 이번에 보낼 줄.

    Returns:
        빠진 추가구성상품. 받은 차례 그대로다. 보낼 줄에 본품이 없으면 빈 목록이다.
    """
    if not any(not is_addon_link(row) for row in scope):
        return []
    scope_ids = frozenset(str(row.external_id) for row in scope)
    return [row for row in links
            if is_addon_link(row) and not addon_return_covered(row, scope_ids)]
