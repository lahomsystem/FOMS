"""붙인 네이버 주문의 결제를 추가 결제로 적고 지운다."""

from __future__ import annotations

import logging

import copy
import hashlib
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.service.constants import LINKED_MARKER_KEY
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver.service.order_fields import build_payment_info
from foms.services.erp_display import erp_deposit_amount_from_structured
from foms.services.orders.revision import execute_order_mutation
from models import ExternalOrderLink, Order

logger = logging.getLogger(__name__)

#: 기존 주문에 붙일 수 있는 관계. ``NEW`` 는 붙이기가 아니라 주문 생성 경로다.
ATTACHABLE_RELATIONS = ("ADDON", "REPAY")

#: 추가결제 기록이 사는 자리. 출고가·잔금 계산식은 건드리지 않는다(2026-08-19 사용자 확정).
EXTRA_PAYMENTS_KEY = "extra_payments"

#: 붙이기 **전에** 이 주문에 있던 예약금 — 네이버가 아닌 돈의 자리 (2026-09-03).
#: ERP 에 직접 등록한 주문에 추가결제를 붙이면 예약금은 `이 값 + 네이버 결제액` 이다.
#: 이 값이 없으면 도크가 네이버 결제액만 정답이라 말해, 원래 받았던 돈이 안내에서 증발한다.
NAVER_DEPOSIT_BASE_KEY = "naver_deposit_base"


def _extra_payment_entry(link: ExternalOrderLink, *, relation: str,
                         actor_user_id: Optional[int], now: datetime) -> dict[str, Any]:
    """링크 1건을 추가결제 기록 항목으로 만든다.

    Args:
        link: 붙이는 수집 링크.
        relation: ``ADDON`` 또는 ``REPAY``.
        actor_user_id: 누른 사람.
        now: 기록 시각(UTC naive).

    Returns:
        ``pricing.extra_payments`` 에 append 할 dict.
    """
    summary = summarize_snapshot(link.raw_snapshot)
    payment = build_payment_info(link.raw_snapshot or {})
    return {
        "external_id": link.external_id,
        "external_order_no": link.external_order_no,
        "relation": relation,
        "amount": summary["amount"] or 0,
        "product": summary["product"],
        "paid_at": payment["paid_at"][:16],
        "recorded_by": actor_user_id,
        "recorded_at": now.isoformat(),
    }


def _apply_extra_payments(order: Order, links: list[ExternalOrderLink], *, relation: str,
                          actor_user_id: Optional[int], now: datetime,
                          stamp_base: bool = False) -> int:
    """붙인 상품주문들의 결제 금액을 주문에 **기록**한다 (T16-F).

    **출고가·잔금·계약금을 자동으로 바꾸지 않는다.** 출고가는 규격 W·시공비와 얽혀 있어
    자동 가산이 다른 숫자까지 틀어놓는다(2026-08-19 사용자 확정: 기록만, 반영은 사람이).

    같은 ``external_id`` 가 이미 기록돼 있으면 건너뛴다(멱등 — 붙이기 두 번 눌러도 금액이
    두 번 쌓이면 안 된다).

    Args:
        order: 붙일 대상 주문.
        links: 붙는 링크들.
        relation: 관계값.
        actor_user_id: 누른 사람.
        now: 기록 시각.
        stamp_base: 네이버 돈이 이 주문에 **처음** 붙는가. 그러면 지금 예약금은 전부
            네이버 아닌 돈이므로 :data:`NAVER_DEPOSIT_BASE_KEY` 에 그 값을 새긴다 —
            도크가 "네이버 결제액 = 예약금 정답" 이라 말해 원래 받아 둔 돈을 안내에서
            지우던 자리다(2026-09-03 주문 #5112: 100,000원 증발). **처음 한 번만** 쓴다:
            두 번째 붙이기에서 다시 쓰면 사람이 이미 반영해 올려 둔 값이 바닥값으로
            둔갑해 안내가 그만큼 부풀어 오른다.

    Returns:
        새로 기록한 항목 수.
    """

    data = copy.deepcopy(order.structured_data or {})
    pricing = data.get("pricing")
    if not isinstance(pricing, dict):
        pricing = {}
    existing = pricing.get(EXTRA_PAYMENTS_KEY)
    if not isinstance(existing, list):
        existing = []
    known = {str(row.get("external_id")) for row in existing if isinstance(row, dict)}

    based = False
    if stamp_base and not isinstance(pricing.get(NAVER_DEPOSIT_BASE_KEY), int):
        pricing[NAVER_DEPOSIT_BASE_KEY] = int(
            erp_deposit_amount_from_structured(order.structured_data or {}) or 0)
        based = True

    added = 0
    for link in links:
        if str(link.external_id) in known:
            continue
        existing.append(_extra_payment_entry(link, relation=relation,
                                             actor_user_id=actor_user_id, now=now))
        known.add(str(link.external_id))
        added += 1
    if not (added or based):
        return 0

    pricing[EXTRA_PAYMENTS_KEY] = existing
    data["pricing"] = pricing
    order.structured_data = data
    flag_modified(order, "structured_data")
    return added


def _stamp_link_marker(order: Optional[Order]) -> bool:
    """붙인 주문의 **도크 렌더 게이트**(``structured_data['naver_linked']``)를 켠다.

    **이 한 줄이 없으면 붙이기 결과가 화면에 아예 나타나지 않는다.** 주문 편집 화면은
    게이트가 참일 때만 네이버 원본 도크를 렌더하고(``foms/web/orders/edit.py``), 방금
    기록한 추가결제(:data:`EXTRA_PAYMENTS_KEY`)를 읽는 코드는 그 도크 하나뿐이다
    (``dock.py._extra_payment_summary``). 게이트가 없으면 붙이기는 성공했는데 사람이 볼
    자리가 없다 — 2026-08-24 스테이징 실사례(주문 4485: 링크 264~269 가 REPAY 로 붙고
    1,610,780원이 기록됐는데 화면은 빈손).

    **2026-08-28 이전에는 이 자리가 출처 키를 찍었다.** 원래 도크 게이트가
    ``structured_data['source'] == SOURCE_MARKER`` 하나였기 때문에, 게이트를 켜려면 출처를
    덮어쓰는 수밖에 없었다. 그런데 그 키는 뜻이 둘이었다 — ① 주문 **출처**(누가 만들었나)
    ② 도크 **렌더 게이트**(보여 줄 원본이 있나). 그래서 예약금 건처럼 **ERP 에 직접 등록한
    주문**에 재결제를 붙이는 순간 그 주문이 네이버 출신으로 뒤집혔고, 주문 상세 뱃지가
    "네이버 스마트스토어에서 자동 수집된 주문입니다"라고 **거짓을 말했다**.

    **그렇다고 "그냥 안 찍기"는 오답이다** — 위 실사례가 정확히 그 상태였다. 그래서 뜻
    둘을 키 둘로 갈랐다(설계서 ``docs/specs/2026-08-28-naver-repay-origin-cancel_SPEC.md`` §7):

    * ``source`` = **출처 전용**. 작성자는 ``mapping.build_structured_data`` 하나뿐이고
      붙이기는 더 이상 이 키를 쓰지 않는다. 주문 상세 뱃지와 대시보드 ‘담당 미지정’
      모집단이 이 키를 계속 본다 — 둘 다 "자동 수집된 주문"을 뜻하므로 그게 맞다.
    * :data:`~foms.services.integrations.naver_commerce.constants.LINKED_MARKER_KEY`
      = **게이트 전용**. 여기서 찍는다. 출처를 주장하지 않는다.

    이미 옛 코드가 출처를 덮어써 버린 주문은 **소급 구별이 불가능하다**. 추정으로 되돌리면
    (‘링크가 붙어 있는데 NEW 관계가 없으면 ERP 출신’ 류) 추정이 데이터로 굳어 나중에 진짜와
    구별할 수 없으므로, 백필하지 않고 신규분부터 정확해지는 쪽을 택했다(설계서 §7.3).

    폼 저장이 이 키를 지우면 도크가 다시 닫힌다. 그래서 ``naver_linked`` 는 ERP 폼 저장
    보존 목록에 함께 올려 뒀다(``foms/api/erp_orders_structured.py`` 의
    ``_OPERATIONAL_TOP_LEVEL_KEYS``) — 2026-08-24 사고의 재발 경로가 정확히 그것이었다.

    Args:
        order: 대상 주문(None 이면 아무것도 하지 않는다).

    Returns:
        bool: 이번에 새로 켰으면 True(이미 켜져 있었으면 False — 멱등).
    """

    if order is None:
        return False
    data = order.structured_data
    if isinstance(data, dict) and data.get(LINKED_MARKER_KEY):
        return False
    updated = copy.deepcopy(data) if isinstance(data, dict) else {}
    updated[LINKED_MARKER_KEY] = True
    order.structured_data = updated
    flag_modified(order, "structured_data")
    logger.info("[NAVER] 네이버 도크 게이트 각인 order=%s", getattr(order, "id", None))
    return True


def _drop_extra_payments(order: Optional[Order], links: list[ExternalOrderLink]) -> int:
    """되돌리기 때 기록도 같이 걷어낸다 (T16-F).

    Args:
        order: 붙어 있던 주문(없으면 아무것도 하지 않는다).
        links: 되돌리는 링크들.

    Returns:
        지운 항목 수.
    """

    if order is None:
        return 0
    data = copy.deepcopy(order.structured_data or {})
    pricing = data.get("pricing")
    if not isinstance(pricing, dict):
        return 0
    rows = pricing.get(EXTRA_PAYMENTS_KEY)
    if not isinstance(rows, list) or not rows:
        return 0

    drop = {str(link.external_id) for link in links}
    kept = [row for row in rows
            if not (isinstance(row, dict) and str(row.get("external_id")) in drop)]
    removed = len(rows) - len(kept)
    if not removed:
        return 0

    pricing[EXTRA_PAYMENTS_KEY] = kept
    data["pricing"] = pricing
    order.structured_data = data
    flag_modified(order, "structured_data")
    return removed


def _mutation_hashes(*parts: Any) -> str:
    """scope/request hash — REV-00 receipt 용 sha256 hex."""

    raw = "|".join(str(part) for part in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _record_extra_payments(session: Session, *, order_id: int,
                           links: list[ExternalOrderLink], relation: str,
                           actor_user_id: Optional[int], now: datetime,
                           stamp_base: bool = False) -> int:
    """추가결제 기록을 REV-00 mutation 계약(row lock·version bump·receipt)으로 남긴다.

    주문 JSONB 를 직접 쓰면 REV-99 writer 게이트에 걸린다 — 동시 편집과 부딪히면 남의 저장을
    덮어쓰기 때문이다. 기록도 같은 계약을 탄다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        order_id: 붙인 주문 id.
        links: 붙은 링크들.
        relation: ``ADDON``/``REPAY``.
        actor_user_id: 누른 사람(없으면 기록만 남기고 actor 는 0).
        now: 기록 시각.
        stamp_base: 네이버 돈이 이 주문에 **처음** 붙는가 — 그때의 예약금을 바닥값으로
            함께 새긴다(:data:`NAVER_DEPOSIT_BASE_KEY`).

    Returns:
        새로 기록한 항목 수.
    """

    recorded = 0

    def _mutate(sess: Session, orders: list[Order]) -> dict[int, list[str]]:
        nonlocal recorded
        target = orders[0]
        recorded = _apply_extra_payments(target, links, relation=relation,
                                         actor_user_id=actor_user_id, now=now,
                                         stamp_base=stamp_base)
        sess.flush()
        return {target.id: [f"ORDER_DETAIL:{target.id}", "ORDERS_INDEX"]}

    external_ids = ",".join(sorted(str(row.external_id) for row in links))
    execute_order_mutation(
        session,
        actor_user_id=int(actor_user_id or 0),
        policy_id="NAVER_EXTRA_PAYMENT_RECORD",
        order_ids=[int(order_id)],
        scope_hash=_mutation_hashes("naver-attach", order_id),
        request_hash=_mutation_hashes(order_id, relation, external_ids),
        mutation=_mutate,
    )
    return recorded


def _erase_extra_payments(session: Session, *, order_id: Optional[int],
                          links: list[ExternalOrderLink],
                          actor_user_id: Optional[int]) -> int:
    """되돌리기 때 기록 제거도 같은 계약으로 한다.

    Args:
        session: DB 세션.
        order_id: 붙어 있던 주문 id(없으면 아무것도 하지 않는다).
        links: 되돌리는 링크들.
        actor_user_id: 누른 사람.

    Returns:
        지운 항목 수.
    """
    if not order_id:
        return 0

    removed = 0

    def _mutate(sess: Session, orders: list[Order]) -> dict[int, list[str]]:
        nonlocal removed
        target = orders[0]
        removed = _drop_extra_payments(target, links)
        sess.flush()
        return {target.id: [f"ORDER_DETAIL:{target.id}", "ORDERS_INDEX"]}

    external_ids = ",".join(sorted(str(row.external_id) for row in links))
    execute_order_mutation(
        session,
        actor_user_id=int(actor_user_id or 0),
        policy_id="NAVER_EXTRA_PAYMENT_ERASE",
        order_ids=[int(order_id)],
        scope_hash=_mutation_hashes("naver-detach", order_id),
        request_hash=_mutation_hashes(order_id, external_ids),
        mutation=_mutate,
    )
    return removed
