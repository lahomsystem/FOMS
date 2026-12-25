"""모아 둔 네이버 주문으로 우리 주문을 만든다."""

from __future__ import annotations

import logging

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_phase import extract_claim
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.detail import NaverMappingError
from foms.areas.naver.service.order_fields import group_key, map_group
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.erp_display import _erp_coerce_item_price_krw
from foms.services.orders.order_create import create_order
from models import ExternalOrderLink

logger = logging.getLogger(__name__)


class PromotionError(RuntimeError):
    """주문을 만들 수 없다(사유는 사람이 읽는 문장으로 담는다)."""


#: 주문 승격 대상 상태. 이미 주문이 붙은 형제는 제외한다 — 사람이 부분적으로 먼저
#: 만들었을 수 있고, 다시 묶으면 같은 상품주문이 두 주문에 들어간다.
PROMOTABLE_SYNC_STATUSES = ("COLLECTED", "PENDING_REVIEW")


def is_promotable(link: ExternalOrderLink) -> bool:
    """이 링크가 **주문 승격 대상**인가 — 화면 재진술과 서버 동작의 공통 술어.

    :func:`_group_siblings` 가 실제로 묶는 조건과 같은 술어다. 워크벤치 모달이 집 전체
    건수를 재진술하면(``member_count``) 이미 주문이 붙은 형제까지 세어 "3건을 주문
    1건으로 만듭니다"라고 읽히지만 서버는 2건만 옮긴다 — 남는 형제를 화면이 알리지도
    않는다(2026-08-23 리뷰 M-2). 술어를 여기 한 벌만 두고 양쪽이 나눠 쓴다.

    Args:
        link: 수집 링크.

    Returns:
        아직 주문이 없고 상태가 :data:`PROMOTABLE_SYNC_STATUSES` 면 True.
    """
    return (link.order_id is None
            and str(link.sync_status or "") in PROMOTABLE_SYNC_STATUSES)


#: 승격 시 품목 행에 남기는 **네이버 원본 결제액** 키. 화면 금액식(``price``)이 읽지 않는
#: 자리라 합계에 섞이지 않는다 — 사람이 "네이버에서 얼마 받았나"를 역산할 근거다.
ITEM_PAID_AMOUNT_KEY = "naver_paid_amount"


def apply_paid_amount_as_deposit(structured: dict) -> int:
    """네이버 실결제 총액을 품목 금액이 아니라 **예약금**으로 앉힌다 (승격 전용).

    2026-08-26 사용자 확정: 네이버에서 받은 돈은 계약 총액이 아니라 **선금**이다. 실측 전에는
    품목 금액이 정해지지 않았으므로 항목 금액을 비우고(0) 결제 총액만 예약금에 넣는다.
    실측 뒤 사람이 항목 금액을 채우면 그때부터 잔금이 표기된다(그 전까지 잔금 0).

    상품주문이 여러 건인 집도 같다 — :func:`map_group` 이 이미 묶음 합계를
    품목 행에 나눠 담아 뒀으므로 그 합이 곧 실결제 총액이다. 여기서 합산식을 새로 만들지
    않는다(집 합계 정본은 ``map_group`` 하나다).

    **품목 행은 지우지 않는다** — 품명·옵션·수량은 "무엇을 샀는가"이고, 그게 사라지면
    실측자가 규격을 채울 근거가 없다. 지운 금액도 잃지 않는다: 행마다
    ``items[].naver_paid_amount``, 집 단위는 ``naver.group_payment_total`` 에 남고,
    네이버 원본 결제 상세는 ``naver.payment`` 그대로다.

    다만 **행별 기록은 첫 폼 저장까지만** 산다. 폼 전체저장은 ``items`` 를 클라이언트 배열로
    통째 교체하고 그 배열은 ``data-erp`` 입력만 담으므로, ``naver_paid_amount`` 는
    ``naver_addons`` 와 같이 그때 사라진다. 집 단위(``naver.*``)는 보존 목록에 있어 살아
    남으므로 "얼마 받았나"는 계속 역산할 수 있다 — 잃는 것은 행별 배분이다.

    이 함수는 **갓 매핑한 dict 전용**이다. 이미 옮겨진 structured_data 에 다시 부르면
    품목 행이 이미 0이라 합계도 0이고, 그 0이 예약금을 덮는다. 아래 가드가 그 경우를
    막지만 애초에 두 번 부를 자리가 아니다(그래서 ``__all__`` 에 없다).

    ``totals`` 는 손대지 않는다 — ``create_order`` 안 ``recompute_totals`` 가 서버 권위로
    다시 계산한다(품목합 0 · 예약금 total → ``balance_amount`` 0).

    ``deposit_confirmed`` 는 ``False`` 로 둔다. 입금 확정 토글은 FINANCE 권한 게이트라
    수집이 대신 눌러 줄 수 없다(돈이 들어왔다는 판정은 사람 몫).

    이 정책은 **새 주문을 만들 때만** 돈다. 기존 주문에 붙이는 경로
    (:func:`attach_link_to_order`)는 지난 결정(2026-08-19)대로 금액을 기록만 하고
    예약금·출고가를 자동으로 바꾸지 않는다.

    Args:
        structured: :func:`map_group` 이 만든 structured_data. **in-place** 로 고친다
            (아직 DB 에 없는 dict 라 ``flag_modified`` 대상이 아니다).

    Returns:
        예약금으로 옮긴 실결제 총액(원).
    """
    if not isinstance(structured, dict):
        return 0

    # 품목 행 price → 원화 정수 규칙은 서버 재계산(recompute_totals)과 같은 것을 쓴다.
    # 여기서 읽은 값이 곧 "우리가 비운 items_total" 이라야 예약금과 어긋나지 않는다.
    # (순환 import 방지 위해 함수 지역 import — structured_form_projection 과 같은 이유.)

    rows = [row for row in (structured.get("items") or []) if isinstance(row, dict)]
    # 합계를 **먼저** 센다. 세면서 같이 쓰면 아래 가드가 이미 덮어쓴 값을 보게 된다
    # (행별 원본이 0으로 지워진 뒤라 되돌릴 수 없다).
    total = sum(_erp_coerce_item_price_krw(row) for row in rows)

    payment = structured.get("payment")
    if not isinstance(payment, dict):
        payment = {}
        structured["payment"] = payment
    existing = int(payment.get("deposit") or 0)

    # **두 번 부르면 예약금이 사라진다** — 두 번째 호출은 price 가 이미 0이라 합계도 0이고,
    # 그 0으로 예약금·집 합계·행별 원본을 동시에 덮는다. 갓 매핑한 dict 위에서만 도는
    # 지금은 도달할 수 없지만, 재승격·보정 스크립트가 기존 주문 structured_data 에 한 번
    # 부르면 그 주문의 돈이 조용히 0이 된다. "이미 옮겨진 dict" 는 한 글자도 안 건드린다.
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


def promote_link_to_order(
    session: Session, *, link_id: int, actor_user_id: int, owner_user_id: int,
    now: Optional[datetime] = None,
) -> tuple[int, bool]:
    """수집 링크 1건을 FOMS 주문으로 만든다(이미 있으면 그대로 돌려준다).

    커밋은 호출자가 소유한다.

    Args:
        session: DB 세션.
        link_id: ``ExternalOrderLink.id``.
        actor_user_id: 생성 주체(이벤트 author).
        owner_user_id: 초기 owner(미배정 보류함 계정).
        now: 테스트용 시각 주입.

    Returns:
        ``(order_id, created)`` — ``created`` 는 이번 호출이 만들었는지 여부.
        버튼 두 번 눌러도 주문은 하나다(두 번째는 ``False``).

    Raises:
        PromotionError: 링크 부재 · 원본 없음 · 매핑 실패 · 이미 폐기된 상태.
    """
    link = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == CHANNEL)
        .with_for_update()
        .first()
    )
    if link is None:
        raise PromotionError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")
    if link.order_id:
        # 멱등: 동시 클릭·새로고침 재전송에도 주문은 하나다.
        return (int(link.order_id), False)
    if link.sync_status not in ("COLLECTED", "PENDING_REVIEW"):
        raise PromotionError(
            f"주문을 만들 수 있는 상태가 아닙니다 (현재 {link.sync_status})."
        )
    if not isinstance(link.raw_snapshot, dict) or not link.raw_snapshot:
        raise PromotionError("원본 스냅샷이 없어 주문을 만들 수 없습니다.")

    # 한 네이버 주문(본품 + 구성 옵션)을 한 FOMS 주문으로 묶는다 — T13.
    siblings = _group_siblings(session, link)

    # 취소·반품 건은 주문으로 만들지 않는다. 수집 필터가 productOrderStatus == PAYED
    # 하나뿐이라 **취소 요청 상태도 PAYED 로 수집된다**(2026-08-14 스테이징 실물 1건).
    # 화면 버튼만 잠그면 API 직접 호출로 뚫리므로 서비스에서 막는다.
    blocked = [row for row in siblings if extract_claim(row.raw_snapshot or {})["blocking"]]
    if blocked:
        claim = extract_claim(blocked[0].raw_snapshot or {})
        detail = f"{claim['label']}" + (f" · 사유 {claim['reason']}" if claim["reason"] else "")
        logger.warning("[NAVER] 클레임 건 주문 생성 차단 link=%s status=%s",
                       link_id, claim["status"])
        raise PromotionError(
            f"네이버에서 취소·반품이 진행 중인 주문입니다 ({detail}). "
            "네이버 판매자센터에서 상태를 확인한 뒤 진행하세요."
        )
    today = get_today_kst().strftime("%Y-%m-%d")
    try:
        order_fields, structured = map_group(
            [row.raw_snapshot for row in siblings], today=today)
    except NaverMappingError as exc:
        link.sync_status = "PENDING_REVIEW"
        link.failure_reason = str(exc)[:2000]
        raise PromotionError(f"원본을 주문으로 옮길 수 없습니다: {exc}") from exc

    # 네이버 결제액은 계약 총액이 아니라 **선금**이다 — 승격 경로에서만 자리를 옮긴다.
    apply_paid_amount_as_deposit(structured)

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
    """같은 묶음(주문번호·수취인 전화·주소)의 **주문 미생성** 링크들을 모은다.

    묶음 키에 전화·주소가 들어가는 이유는 분할배송이다 — 같은 주문번호라도 수취인이 다르면
    합치면 안 된다(남의 주소로 시공 나가는 사고).

    이미 주문이 붙은 형제는 제외한다. 사람이 부분적으로 먼저 만들었을 수 있고, 그때 다시
    묶으면 같은 상품주문이 두 주문에 들어간다.

    Args:
        session: DB 세션.
        link: 기준 링크(반드시 결과에 포함된다).

    **순서가 의미를 갖는다**: 추가옵션 귀속(:mod:`attribution`)이 수집 순서를 읽으므로
    기준 링크를 앞으로 끌어내면 안 된다 — 그러면 본품 2개짜리 집이 ``M M a a`` 배치로
    보여 옵션이 한 본품에 몰린다(2026-08-19 스테이징 실사고: 12건이 180cm 본품에 몰림).
    그래서 **기준 링크를 포함한 전체를 id(수집) 순으로** 돌려준다.

    Returns:
        묶을 링크 목록 — **수집 순서(id 오름차순)**.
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
            # 술어 SSOT — 화면 재진술(:func:`is_promotable`)과 같은 목록을 쓴다.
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
