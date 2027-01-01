"""모아 둔 네이버 주문으로 우리 주문을 만든다."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.link_marks import locked_marks
from foms.areas.naver.service.claim_phase import extract_claim
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.detail import NaverMappingError
from foms.areas.naver.service.order_fields import group_key, map_group
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.erp_display import _erp_coerce_item_price_krw
from foms.services.orders.order_create import create_order
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.promotion")


class PromotionError(RuntimeError):
    """주문을 만들 수 없다(사유는 사람이 읽는 문장으로 담는다)."""


#: 주문으로 만들 수 있는 연결 줄 상태. 이미 주문이 붙은 줄까지 묶으면 같은 상품주문이 두 주문에 들어간다.
PROMOTABLE_SYNC_STATUSES = ("COLLECTED", "PENDING_REVIEW")


def is_promotable(link: ExternalOrderLink) -> bool:
    """아직 주문으로 만들지 않은 연결 줄인가.

    화면이 "3건을 주문 1건으로 만듭니다"라고 말할 때도 이 함수로 센다. 따로 세면 서버가 옮기는 건수와
    달라진다.
    """
    return (link.order_id is None
            and str(link.sync_status or "") in PROMOTABLE_SYNC_STATUSES)


#: 품목 줄에 남기는 네이버 결제액. 화면의 금액 셈이 읽지 않는 칸이라 합계에 섞이지 않는다.
ITEM_PAID_AMOUNT_KEY = "naver_paid_amount"


def apply_paid_amount_as_deposit(structured: dict) -> int:
    """네이버 결제액을 품목 금액이 아니라 예약금에 넣는다. 받은 ``structured`` 를 그 자리에서 고친다.

    네이버에서 받은 돈은 계약 총액이 아니라 선금이다. 실측 전에는 품목 금액을 모르므로 0 으로 비우고,
    비운 금액은 품목 줄과 ``naver.group_payment_total`` 에 남긴다. 입금 확정은 사람이 누른다.

    Args:
        structured: :func:`map_group` 이 갓 만든 주문 문서.

    Returns:
        예약금으로 옮긴 금액(원).
    """
    if not isinstance(structured, dict):
        return 0
    rows = [row for row in (structured.get("items") or []) if isinstance(row, dict)]
    total = sum(_erp_coerce_item_price_krw(row) for row in rows)

    payment = structured.get("payment")
    if not isinstance(payment, dict):
        payment = {}
        structured["payment"] = payment
    existing = int(payment.get("deposit") or 0)

    # 이미 옮긴 문서를 다시 받으면 합계가 0 이라 예약금을 0 으로 덮는다. 그때는 건드리지 않는다.
    if total == 0 and existing > 0:
        return existing

    for row in rows:
        row[ITEM_PAID_AMOUNT_KEY] = _erp_coerce_item_price_krw(row)
        row["price"] = 0

    payment["deposit"] = int(total)
    payment["deposit_confirmed"] = False

    naver = structured.get("naver")
    if isinstance(naver, dict):
        naver["group_payment_total"] = int(total)
    return int(total)


def _link_to_promote(session: Session, link_id: int) -> ExternalOrderLink:
    """주문으로 만들 연결 줄을, 같은 네이버 주문의 줄과 함께 잠그고 읽는다.

    Raises:
        PromotionError: 연결 줄이 없을 때.
    """
    link = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == CHANNEL)
        .first()
    )
    if link is None:
        raise PromotionError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")
    # 누른 줄만 먼저 잠그면, 번호 차례로 잠그는 취소 · 수집과 서로 기다리다 한쪽이 실패한다.
    locked_marks(session, link)
    session.refresh(link)
    return link


def _refuse_unready(link: ExternalOrderLink) -> None:
    """상태나 원본 때문에 주문으로 만들 수 없는 연결 줄을 막는다."""
    if link.sync_status not in PROMOTABLE_SYNC_STATUSES:
        raise PromotionError(
            f"주문을 만들 수 있는 상태가 아닙니다 (현재 {link.sync_status})."
        )
    if not isinstance(link.raw_snapshot, dict) or not link.raw_snapshot:
        raise PromotionError("원본 스냅샷이 없어 주문을 만들 수 없습니다.")


def _refuse_claimed(siblings: list[ExternalOrderLink], link_id: int) -> None:
    """취소 · 반품이 진행 중인 집을 막는다. 네이버는 취소를 요청한 주문도 결제 완료로 보내 준다."""
    blocked = [row for row in siblings if extract_claim(row.raw_snapshot or {})["blocking"]]
    if not blocked:
        return
    claim = extract_claim(blocked[0].raw_snapshot or {})
    detail = f"{claim['label']}" + (f" · 사유 {claim['reason']}" if claim["reason"] else "")
    logger.warning("[NAVER] 클레임 건 주문 생성 차단 link=%s status=%s",
                   link_id, claim["status"])
    raise PromotionError(
        f"네이버에서 취소·반품이 진행 중인 주문입니다 ({detail}). "
        "네이버 판매자센터에서 상태를 확인한 뒤 진행하세요."
    )


def _order_values(link: ExternalOrderLink, siblings: list[ExternalOrderLink]) -> tuple[dict[str, Any], dict[str, Any]]:
    """묶은 원본에서 주문 칸과 주문 문서를 만든다. 옮길 수 없으면 연결 줄에 까닭을 적고 막는다."""
    today = get_today_kst().strftime("%Y-%m-%d")
    try:
        order_fields, structured = map_group(
            [row.raw_snapshot for row in siblings], today=today)
    except NaverMappingError as exc:
        link.sync_status = "PENDING_REVIEW"
        link.failure_reason = str(exc)[:2000]
        raise PromotionError(f"원본을 주문으로 옮길 수 없습니다: {exc}") from exc
    apply_paid_amount_as_deposit(structured)
    return order_fields, structured


def promote_link_to_order(
    session: Session, *, link_id: int, actor_user_id: int, owner_user_id: int,
    now: Optional[datetime] = None,
) -> tuple[int, bool]:
    """모아 둔 네이버 주문 한 집으로 우리 주문을 만든다. commit 은 부른 쪽이 한다.

    Args:
        session: DB 세션.
        link_id: 연결 줄 번호.
        actor_user_id: 만든 사람.
        owner_user_id: 처음 담당할 계정.
        now: 만든 시각. 비우면 지금.

    Returns:
        ``(주문 번호, 이번에 만들었는가)``. 버튼을 두 번 눌러도 주문은 하나다.

    Raises:
        PromotionError: 주문을 만들 수 없을 때.
    """
    link = _link_to_promote(session, link_id)
    if link.order_id:
        return (int(link.order_id), False)
    _refuse_unready(link)
    siblings = _group_siblings(session, link)
    _refuse_claimed(siblings, link_id)
    order_fields, structured = _order_values(link, siblings)
    order = create_order(
        session,
        actor_user_id=actor_user_id,
        owner_user_id=owner_user_id,
        order_fields=order_fields,
        structured_data=structured,
        is_erp_order=True,
        now=now or now_utc_naive(),
    )
    for row in siblings:
        row.order_id = order.id
        row.sync_status = "LINKED"
        row.failure_reason = None
    session.flush()
    logger.info("[NAVER] 수집분 주문 생성 link=%s(+%d) order=%s",
                link_id, len(siblings) - 1, order.id)
    return (int(order.id), True)


def _group_siblings(session: Session, link: ExternalOrderLink) -> list[ExternalOrderLink]:
    """같은 네이버 주문번호 · 받는 사람 전화 · 주소로 묶이는, 아직 주문이 없는 연결 줄을 모은다.

    주문번호가 같아도 받는 사람이 다르면 묶지 않는다. 묶으면 남의 주소로 시공을 간다.
    추가옵션이 어느 본품 것인지 줄 차례로 가리므로 ``link`` 도 제 차례에 둔다.

    Returns:
        ``link`` 를 포함한 연결 줄. 번호 차례.
    """
    key = group_key(link.raw_snapshot or {})
    order_no = key[0]
    if not order_no:
        return [link]

    candidates = (
        session.query(ExternalOrderLink)
        .filter(
            ExternalOrderLink.channel == CHANNEL,
            ExternalOrderLink.external_order_no == order_no,
            ExternalOrderLink.order_id.is_(None),
            ExternalOrderLink.sync_status.in_(PROMOTABLE_SYNC_STATUSES),
            ExternalOrderLink.id != link.id,
        )
        .with_for_update()
        .order_by(ExternalOrderLink.id)
        .all()
    )
    siblings = [link]
    for row in candidates:
        if isinstance(row.raw_snapshot, dict) and group_key(row.raw_snapshot) == key:
            siblings.append(row)
    return sorted(siblings, key=lambda row: row.id)
