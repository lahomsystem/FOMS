"""한 집에 묶인 상품주문과 부를 차례를 정한다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from foms.areas.naver.queries.household_links import link_by_id, links_with_order_no
from foms.areas.naver.service.axes import CONFIRMED_PLACE_STATUSES
from foms.areas.naver.service.claim_phase import CLAIM_PHASE_PROGRESS, CLAIM_PHASE_REQUESTED, claim_kind, extract_claim
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.detail import unwrap_detail
from foms.areas.naver.service.link_state import (
    FulfillmentError,
    _is_addon_link,
    _naver_dispatched_at,
    _state,
    household_key,
)
from models import ExternalOrderLink


def is_place_pending(link: ExternalOrderLink) -> bool:
    """이 상품주문에 발주확인이 아직 남았는지. 화면이 말하는 건수와 서버가 보내는 건수가 이 함수 하나로 맞는다.

    판매자센터에서 직접 확인한 건은 우리 기록이 없고 네이버 상태만 ``OK`` 라 둘을 함께 본다.

    Args:
        link: 연결 줄.

    Returns:
        발주확인이 남았으면 True.
    """
    return not (_state(link).get("place_confirmed_at")
                or (link.place_order_status or "").strip().upper()
                in CONFIRMED_PLACE_STATUSES)


def is_dispatch_pending(link: ExternalOrderLink) -> bool:
    """이 상품주문에 발송처리가 아직 남았는지. 화면이 말하는 건수와 서버가 보내는 건수가 이 함수 하나로 맞는다.

    우리가 보낸 기록과 네이버 원본의 발송 시각을 함께 본다. 같은 조건의 SQL 은
    :func:`bulk_dispatch.dispatch_pending_clause` 에 있다.

    Args:
        link: 연결 줄(상품주문 1건).

    Returns:
        아직 보내지 않았으면 True.
    """
    return not (_state(link).get("dispatched_at") or _naver_dispatched_at(link))


def links_of_house(session: Session, link: ExternalOrderLink) -> list[ExternalOrderLink]:
    """이 줄과 같은 집의 연결 줄 전부. 주문번호만 보면 주소가 다른 집까지 묶이므로 집 열쇠로 한 번 더 거른다."""
    order_no = (link.external_order_no or "").strip()
    if not order_no:
        return [link]
    rows = links_with_order_no(session, order_no, channel=CHANNEL)
    base_key = household_key(link)
    same_house = [row for row in rows if household_key(row) == base_key]
    return same_house or [link]


def _links_of_group(session: Session, link_id: int) -> list[ExternalOrderLink]:
    """같은 집의 연결 줄 전부. 주문번호가 같은 줄 가운데 :func:`household_key` 가 같은 것만 남긴다.

    Raises:
        FulfillmentError: 기준 줄이 없을 때.
    """
    link = link_by_id(session, link_id, channel=CHANNEL)
    if link is None:
        raise FulfillmentError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")
    return links_of_house(session, link)


def links_of_group(session: Session, link_id: int) -> list[ExternalOrderLink]:
    """같은 집의 연결 줄 전부. 이 파일 밖에서 부르는 이름이다.

    Args:
        session: DB 세션(읽기만 한다).
        link_id: 기준 연결 줄 번호.

    Returns:
        수집한 차례의 연결 줄.

    Raises:
        FulfillmentError: 기준 줄이 없을 때.
    """
    return _links_of_group(session, link_id)


def product_class_known(link: ExternalOrderLink) -> bool:
    """본품인지 추가구성상품인지 원본에 적혀 있는지.

    적혀 있지 않은 옛 원본은 본품으로 다룬다. 화면이 이를 본품이라고 잘라 말하지 않게 모른다는 것을 알려 준다.

    Args:
        link: 연결 줄(상품주문 1건).

    Returns:
        ``productClass`` 값이 있으면 True.
    """
    _order, product_order, _shipping = unwrap_detail(link.raw_snapshot or {})
    return bool(str(product_order.get("productClass") or "").strip())


def claim_call_order(links: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """취소 · 반품을 요청하거나 승인할 때 부를 차례. 추가구성상품이 먼저, 본품이 나중이다.

    네이버가 정한 차례다(https://github.com/commerce-api-naver/commerce-api/discussions/1321). 본품을 먼저
    보내면 본품만 거절되고 추가구성상품은 환불되어 되돌릴 수 없다.

    본품마다 제 추가구성상품을 끼워 넣는 식으로 바꾸지 않는다. 어느 본품의 것인지는 짐작한 값이라, 틀리면
    본품이 먼저 나간다. 추가구성상품을 모두 앞에 두면 짐작이 틀려도 차례가 맞는다.

    Args:
        links: 한 집의 연결 줄 전부나 일부.

    Returns:
        차례를 맞춘 새 목록. 같은 종류끼리는 받은 차례 그대로다.
    """
    return sorted(links, key=lambda row: 0 if _is_addon_link(row) else 1)


def dispatch_call_order(links: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """발주확인 · 발송처리를 할 때 부를 차례. 본품이 먼저, 추가구성상품이 나중이다.

    :func:`claim_call_order` 와 반대이고 근거는 같은 글이다. 다시 수집하면 추가구성상품의 번호가 본품보다
    앞설 수 있어 수집한 차례에 기대지 않는다.

    Args:
        links: 한 집의 연결 줄 전부나 일부.

    Returns:
        차례를 맞춘 새 목록. 같은 종류끼리는 받은 차례 그대로다.
    """
    return sorted(links, key=lambda row: 1 if _is_addon_link(row) else 0)


def household_exchange_in_flight(links: list[ExternalOrderLink]) -> bool:
    """집 안에 진행 중인 교환이 있는지.

    교환은 본품과 추가구성상품을 한꺼번에 다시 보내는 일이라, 한 줄만 교환 중이어도 그 집의 다른 줄에
    반품을 걸 수 없다.

    Args:
        links: 한 집의 연결 줄 전부.

    Returns:
        요청되었거나 처리 중인 교환이 하나라도 있으면 True. 끝났거나 거부된 교환은 세지 않는다.
    """
    for row in links:
        claim = extract_claim(row.raw_snapshot or {})
        if claim_kind(claim) != "EXCHANGE":
            continue
        if (claim.get("phase") or "") in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS):
            return True
    return False
