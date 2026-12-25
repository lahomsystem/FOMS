"""우리 주문에 안 붙은 네이버 주문 가운데 그날 실측과 맞는 것을 찾는다."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, NamedTuple, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.dispatch_candidates import linked_order_ids
from foms.areas.naver.queries.unlinked_matches import (
    order_contacts,
    snapshots_by_order_no,
    unlinked_with,
    unlinked_without_keys,
)
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.dispatch_day import all_money_back_settled
from foms.areas.naver.service.dispatch_targets import _measurement_order_ids
from foms.areas.naver.service.household_facts import _snapshot_keys
from foms.areas.naver.service.refresh_all import TERMINAL_ORDER_STATUSES
from foms.services.datetime_kst import now_utc_naive
from foms.services.phone_search import normalize_phone_digits
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.bulk_dispatch")

#: 붙지 않은 네이버 주문을 며칠 전 것까지 볼지. 더 오래된 것은 오늘 실측의 짝일 일이 드물고, 볼수록 화면이 느려진다.
UNLINKED_WINDOW_DAYS = 60

#: 전화와 이름을 옮겨 적지 않은 옛 줄을 한 번에 몇 개까지 볼지. 여기에 닿으면 로그로 알린다.
UNLINKED_SCAN_CAP = 300

_BY_PHONE = "전화 일치"
_BY_NAME = "수령인명 일치"


class UnlinkedMatchList(list):
    """찾은 집 목록. 찾았지만 뺀 집이 몇인지도 함께 담는다.

    뺀 수를 말하지 않으면 화면에서 '찾은 집이 없다'와 '찾았지만 뺐다'를 가를 수 없다.
    잘라 내거나 베낀 목록에는 이 값들이 따라가지 않는다.
    """

    #: 취소 · 반품이 확정돼 뺀 집 수.
    excluded_claims: int = 0

    #: 구매확정처럼 네이버에서 이미 끝나 뺀 집 수. 화면에 적는 까닭이 달라 취소 · 반품과 따로 센다.
    excluded_closed: int = 0

    #: 이미 끝나 뺀 집과 전화나 이름이 맞은 우리 주문 id. 이 주문들을 '네이버 주문이 아니다'라고 하면 틀린 말이 된다.
    closed_order_ids: frozenset = frozenset()


class _Match(NamedTuple):
    order_id: int
    customer: str
    reason: str


class _WaitingOrders:
    """네이버 주문이 붙기를 기다리는 우리 주문을 전화와 이름으로 찾는다. 겹치면 먼저 넣은 주문이다."""

    def __init__(self) -> None:
        self.by_digits: dict[str, _Match] = {}
        self.by_name: dict[str, _Match] = {}

    def add(self, order_id: int, name: Optional[str], phones: list[Optional[str]]) -> None:
        """주문 하나를 넣는다. 빈 전화와 빈 이름으로는 찾지 않는다."""
        for digits in phones:
            if digits:
                self.by_digits.setdefault(str(digits), _Match(int(order_id), str(name or ""), _BY_PHONE))
        label = str(name or "").strip()
        if label:
            self.by_name.setdefault(label, _Match(int(order_id), label, _BY_NAME))

    def find(self, keys: dict[str, str]) -> Optional[_Match]:
        """받는 사람 전화 · 주문한 사람 전화 · 받는 사람 이름 차례로 맞춰 본다.

        우리 주문의 고객명에는 받는 사람 이름을 적는다. 주문한 사람 이름은 다를 수 있어 보지 않는다.
        """
        return (self.by_digits.get(keys["recipient_phone"])
                or self.by_digits.get(keys["orderer_phone"])
                or self.by_name.get(keys["name"]))


def _is_closed_snapshot(snapshot: Any) -> bool:
    """이 상품주문이 네이버에서 이미 끝났는가(구매확정 · 취소 · 반품).

    상태가 없거나 처음 보는 값이면 끝나지 않은 것으로 본다. 잘못 빼면 그 집이 화면에서 아예 사라진다.

    Args:
        snapshot: 네이버 원본. 상태가 ``productOrder`` 안에 있는 것과 맨 바깥에 있는 옛것을 모두 받는다.
    """
    if not isinstance(snapshot, dict):
        return False
    product_order = snapshot.get("productOrder")
    status = ""
    if isinstance(product_order, dict):
        status = str(product_order.get("productOrderStatus") or "")
    if not status:
        status = str(snapshot.get("productOrderStatus") or "")
    return status.strip().upper() in TERMINAL_ORDER_STATUSES


def _finished_order_nos(session: Session,
                        order_nos: set[str]) -> tuple[set[str], set[str]]:
    """받은 네이버 주문번호 가운데 집 전체가 끝난 것을 고른다.

    일부만 취소한 집을 다 취소한 집으로 잘못 보지 않도록 그 집의 연결 줄을 모두 본다.

    Returns:
        ``(취소 · 반품이 확정된 집, 그 밖에 이미 끝난 집)``. 한 집이 양쪽에 들지 않는다.
    """
    if not order_nos:
        return (set(), set())
    by_no: dict[str, list[Any]] = {}
    for order_no, snapshot in snapshots_by_order_no(session, order_nos, channel=CHANNEL):
        by_no.setdefault(str(order_no or "").strip(), []).append(snapshot)
    settled = {order_no for order_no, snapshots in by_no.items()
               if all_money_back_settled(snapshots)}
    closed = {order_no for order_no, snapshots in by_no.items()
              if order_no not in settled
              and all(_is_closed_snapshot(snapshot) for snapshot in snapshots)}
    return (settled, closed)


def _unlinked_links(session: Session, waiting: _WaitingOrders, *,
                    on_date: str) -> list[ExternalOrderLink]:
    """짝일 수 있는, 아직 붙지 않은 연결 줄."""
    since = now_utc_naive() - timedelta(days=UNLINKED_WINDOW_DAYS)
    narrowed = unlinked_with(session, digits=list(waiting.by_digits), names=list(waiting.by_name),
                             since=since, channel=CHANNEL)
    old = unlinked_without_keys(session, since=since, channel=CHANNEL, limit=UNLINKED_SCAN_CAP)
    if len(old) >= UNLINKED_SCAN_CAP:
        logger.warning("[NAVER] 사본 없는 옛 수집분이 상한 %d행에 닿았다 — 채움 스크립트를 "
                       "돌려야 한다 (%s)", UNLINKED_SCAN_CAP, on_date)
    return narrowed + old


def _add_to_house(found: dict[str, dict[str, Any]], link: ExternalOrderLink, match: _Match) -> None:
    """맞은 연결 줄을 그 집에 더한다. 한 집에서 전화로도 이름으로도 맞았으면 전화로 맞은 주문을 남긴다."""
    order_no = (link.external_order_no or "").strip()
    row = found.setdefault(order_no, {"order_no": order_no, "link_id": link.id,
                                      "links": 0, "order_id": match.order_id,
                                      "customer": match.customer, "reason": match.reason})
    row["links"] += 1
    row["link_id"] = min(row["link_id"], link.id)
    if match.reason == _BY_PHONE:
        row.update(reason=match.reason, order_id=match.order_id, customer=match.customer)


def _without_finished(session: Session, found: dict[str, dict[str, Any]], *,
                      on_date: str) -> UnlinkedMatchList:
    """이미 끝난 집을 빼고, 뺀 수를 담아 돌려준다.

    취소가 확정된 집을 살아 있는 주문에 붙이면 그 주문이 취소된 주문으로 보여 버리기 단추가 열린다.
    """
    settled, closed = _finished_order_nos(session, set(found))
    out = UnlinkedMatchList(sorted((row for order_no, row in found.items()
                                    if order_no not in settled | closed),
                                   key=lambda row: row["link_id"]))
    out.excluded_claims = len(settled)
    out.excluded_closed = len(closed)
    out.closed_order_ids = frozenset(row["order_id"] for order_no, row in found.items()
                                     if order_no in closed)
    if settled:
        logger.info("[NAVER] %s 안 붙은 수집분 중 취소·반품 확정 %d집은 후보에서 뺐다 (%s)",
                    on_date, len(settled), ", ".join(sorted(settled)))
    if closed:
        logger.info("[NAVER] %s 안 붙은 수집분 중 이미 끝난 집 %d집은 후보에서 뺐다 (%s)",
                    on_date, len(closed), ", ".join(sorted(closed)))
    if out:
        logger.info("[NAVER] %s 실측분 중 안 붙은 수집분 %d집 — 붙이면 발송 대상이 된다",
                    on_date, len(out))
    return out


def find_unlinked_matches(session: Session, *, on_date: str) -> UnlinkedMatchList:
    """그날 실측하는 주문의 짝으로 보이는데 아직 붙지 않은 네이버 주문을 찾는다. 읽기만 한다.

    붙지 않은 주문은 발송할 집에 나오지 않아 빠뜨리기 쉽다. 이름이 같은 다른 사람일 수 있으니 저절로 붙이지 않고,
    무엇이 맞았는지 ``reason`` 에 적어 사람이 보고 고르게 한다.

    Args:
        on_date: ``YYYY-MM-DD``.

    Returns:
        집마다 ``{"order_no", "link_id", "links", "order_id", "customer", "reason"}``.
        이미 끝난 집은 빼고 그 수를 목록에 함께 담는다.
    """
    order_ids = _measurement_order_ids(session, on_date=on_date)
    if not order_ids:
        return UnlinkedMatchList()
    linked = linked_order_ids(session, order_ids, channel=CHANNEL)
    unlinked = [order_id for order_id in order_ids if order_id not in linked]
    if not unlinked:
        return UnlinkedMatchList()
    waiting = _WaitingOrders()
    for order_id, name, digits, phone in order_contacts(session, unlinked):
        waiting.add(order_id, name, [digits, normalize_phone_digits(phone)])
    if not waiting.by_digits and not waiting.by_name:
        return UnlinkedMatchList()

    found: dict[str, dict[str, Any]] = {}
    for link in _unlinked_links(session, waiting, on_date=on_date):
        match = waiting.find(_snapshot_keys(link.raw_snapshot))
        if match:
            _add_to_house(found, link, match)
    return _without_finished(session, found, on_date=on_date)
