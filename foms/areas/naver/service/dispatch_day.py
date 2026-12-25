"""하루치 발송 대상을 간추리고 한 건씩 만든다."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_phase import CLAIM_PHASE_DONE, extract_claim, is_money_back_claim
from foms.areas.naver.service.claim_state import claim_blocked_rows, is_partial_canceled
from foms.areas.naver.service.dispatch_targets import (
    BulkDispatchTarget,
    blocking_reason,
    links_of_day,
    dispatch_failure,
    expand_households,
    is_dispatched,
    measurement_order_ids,
    order_display,
    sent_stamp,
)
from foms.areas.naver.service.link_state import household_key
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.bulk_dispatch")

HouseholdKey = tuple[str, str, str]


@dataclass(frozen=True)
class _DaySplit:
    """그날 보낼 대상에 든 상품주문을 보낼 것과 보낸 것으로 나눈 연결 줄 id.

    Attributes:
        pending: 아직 발송 전인 것.
        sendable: ``pending`` 가운데 실제로 네이버로 나갈 것.
        claim_excluded: ``pending`` 가운데 클레임이 걸려 빠진 것.
        sent: 이미 나간 것.
    """

    pending: list[int]
    sendable: list[int]
    claim_excluded: list[int]
    sent: list[int]

    @property
    def rest_is_claimed(self) -> bool:
        """나간 것이 있고, 남은 것은 클레임 때문에 하나도 보낼 수 없는가."""
        return bool(self.sent) and bool(self.pending) and not self.sendable and bool(self.claim_excluded)


def build_day_summary(session: Session, *, on_date: str) -> list[BulkDispatchTarget]:
    """그날 실측 일정이 잡힌 네이버 주문을 집마다 하나씩 모두 모은다. 읽기만 한다.

    :func:`select_targets` 와 달리 이미 발송된 집도 돌려준다. 발송 전인 집만 세면 다 나간 날도,
    처음부터 대상이 없던 날도 0집이 되어 화면이 둘을 갈라 말할 수 없다.

    보낼 수 없는 집도 :attr:`BulkDispatchTarget.eligible` 을 거짓으로 두고 함께 돌려준다.
    말없이 빼면 화면이 "대상 N집"이라고 말한 수와 실제로 보내는 수가 달라진다.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD``.

    Returns:
        집 목록(이미 발송한 집 포함). 볼 때마다 같도록 대표 연결 줄 id 가 작은 것부터 놓는다.
    """
    order_ids = measurement_order_ids(session, on_date=on_date)
    day_links = links_of_day(session, order_ids)
    if not day_links:
        return []

    kept = _day_households(session, day_links)
    display = order_display(
        session,
        {row.order_id for _, links, _ in kept for row in links if row.order_id},
    )
    targets = [_build_target(key, links, mine, display) for key, links, mine in kept]
    _mark_repay_superseded(targets)
    targets.sort(key=lambda target: target.link_id)
    logger.info(
        "[NAVER] 일괄 발송처리 %s: 오늘 네이버 집 %d(보낼 수 있음 %d · 이미 나감 %d "
        "· 재결제로 나감 %d)",
        on_date, len(targets),
        sum(1 for t in targets if t.eligible),
        sum(1 for t in targets if t.state == "sent"),
        sum(1 for t in targets if t.state == "superseded"),
    )
    return targets


def _day_households(
    session: Session, day_links: list[ExternalOrderLink],
) -> list[tuple[HouseholdKey, list[ExternalOrderLink], list[int]]]:
    """그날 연결 줄이 속한 집마다 집 열쇠 · 집 전체 연결 줄 · 그날 대상인 연결 줄 id 를 모은다.

    주문번호로 넓게 읽으면 그날 연결 줄이 하나도 없는 남의 집도 딸려 온다. 그런 집은 뺀다.
    연결 줄과 id 는 모두 id 가 작은 것부터 놓는다.
    """
    day_ids = {row.id for row in day_links}
    groups: dict[HouseholdKey, list[ExternalOrderLink]] = {}
    for row in expand_households(session, day_links):
        groups.setdefault(household_key(row), []).append(row)

    kept: list[tuple[HouseholdKey, list[ExternalOrderLink], list[int]]] = []
    for key, links in groups.items():
        mine = [row.id for row in links if row.id in day_ids]
        if not mine:
            continue
        links.sort(key=lambda row: row.id)
        kept.append((key, links, sorted(mine)))
    return kept


def _mark_repay_superseded(targets: list[BulkDispatchTarget]) -> None:
    """취소가 확정된 뒤 재결제한 집으로 이미 나간 집을 ``superseded`` 로 바꾼다.

    고객이 취소하고 다시 결제하면 같은 ERP 주문에 집이 둘 붙는다. 발송은 재결제한 집으로
    나가는데, 옛 집은 보낼 것이 남은 채 취소가 걸려 있어 ``보낼 수 없음`` 빨간 줄로 매일
    남는다. 그러면 사람이 매일 같은 줄을 다시 판단해야 한다.

    아래 세 조건을 모두 만족할 때만 바꾼다.

    * 옛 집의 상품주문이 모두 취소 · 반품으로 확정됐다. 확정 전이면 아직 살아 있을 수 있다.
    * 아직 보낼 것이 남아 있다. 이미 나간 집은 그냥 ``sent`` 다.
    * 같은 ERP 주문에 붙은 다른 집이 이미 모두 나갔다.

    목록에서는 빼지 않는다. 말없이 빼면 화면이 말하는 "대상 N집"과 세는 수가 달라진다.
    어느 집으로 나갔는지도 함께 실어 사람이 화면에서 확인할 수 있게 한다.

    Args:
        targets: 같은 날의 집 전체. 받은 목록을 그대로 고친다.

    Returns:
        None.
    """
    sent_by_order: dict[int, tuple[str, str]] = {}
    for target in targets:
        if target.state != "sent":
            continue
        for order_id in target.order_ids:
            # 여러 집이 나갔으면 가장 최근에 나간 집을 말한다.
            prev = sent_by_order.get(order_id)
            if prev is None or (target.sent_at or "") >= prev[1]:
                sent_by_order[order_id] = (target.external_order_no, target.sent_at or "")
    if not sent_by_order:
        return
    for target in targets:
        if target.state == "sent" or not target.all_canceled or not target.pending_link_ids:
            continue
        for order_id in target.order_ids:
            pair = sent_by_order.get(order_id)
            # 자기 자신은 재결제한 집이 아니다(주문번호가 같으면 같은 집이다).
            if not pair or pair[0] == target.external_order_no:
                continue
            target.state = "superseded"
            target.eligible = False
            target.superseded_by, target.superseded_at = pair
            # 이 줄은 막힌 줄이 아니라 끝난 줄이 됐으므로 사유 칸을 비운다.
            target.reason = ""
            target.failure_reason = ""
            break


def all_money_back_settled(snapshots: list[Any]) -> bool:
    """이 집의 상품주문이 모두 취소 · 반품으로 확정됐는가. 집 단위 판정은 모두 이 함수를 쓴다.

    :func:`extract_claim` 이 뽑은 ``phase`` 가 :data:`CLAIM_PHASE_DONE` 이고
    :func:`is_money_back_claim` 이 참인 것, 곧 돈이 되돌아가기로 확정된 클레임만 센다.
    :data:`ghost_orders.GHOST_CLAIM_PHASES` 는 요청 · 진행 단계까지 담는다. 그 기준을 여기서 쓰면
    거부되어 되살아날 수 있는 확정 전 집까지 끝난 집으로 보게 된다.

    상품주문이 하나라도 살아 있으면(일부만 취소) 그 집은 아직 살아 있다.

    Args:
        snapshots: 그 집 연결 줄들의 ``raw_snapshot`` 목록.

    Returns:
        목록이 비어 있지 않고 모두 취소 · 반품으로 확정됐으면 True. ``all([])`` 은 참이므로 빈 집은
        따로 False 로 답한다. 근거 없이 취소된 집이라고 말하지 않으려는 것이다.
    """
    claims = [extract_claim(snapshot or {}) for snapshot in snapshots]
    return bool(claims) and all(
        (claim.get("phase") or "") == CLAIM_PHASE_DONE
        and is_money_back_claim(claim)
        for claim in claims
    )


def _split_day_links(links: list[ExternalOrderLink], day_link_ids: list[int]) -> _DaySplit:
    """그날 연결 줄을 보낼 것 · 클레임으로 빠진 것 · 나간 것으로 나눈다.

    클레임이 걸린 줄과 우리가 부분 취소한 줄은 그날 대상에 들어 있어도 네이버로 나가지 않는다.
    :func:`fulfillment.dispatch_order` 가 실제로 보내는 수와 화면의 수가 같도록 여기서도 뺀다.
    """
    by_id = {row.id: row for row in links}
    pending = [lid for lid in day_link_ids if not is_dispatched(by_id[lid])]
    claimed_ids = {row.id for row in claim_blocked_rows(links)}
    skip_ids = claimed_ids | {row.id for row in links if is_partial_canceled(row)}
    return _DaySplit(
        pending=pending,
        sendable=[lid for lid in pending if lid not in skip_ids],
        claim_excluded=[lid for lid in pending if lid in claimed_ids],
        sent=[lid for lid in day_link_ids if lid not in set(pending)],
    )


def _first_failure(day_links: list[ExternalOrderLink]) -> str:
    """그날 연결 줄에 남은 첫 발송 실패 사유. 없으면 빈 글자."""
    for link in day_links:
        failure = dispatch_failure(link)
        if failure:
            return failure
    return ""


def _unsendable_reason(links: list[ExternalOrderLink], split: _DaySplit) -> str:
    """이 집을 지금 보낼 수 없는 까닭. 보낼 수 있거나 더 보낼 것이 없으면 빈 글자.

    집을 막는 까닭이 없는데 그날 보낼 것이 모두 빠졌으면 왜 빠졌는지를 말한다. 우리가 부분
    취소한 것만 남은 집에 클레임이 걸렸다고 말하면, 담당자가 판매자센터에서 있지도 않은
    클레임을 찾게 된다. 나간 것이 있고 남은 것이 클레임뿐이면 끝난 집이라 까닭을 비운다.
    """
    if not split.pending:
        return ""
    reason = blocking_reason(links)
    if reason or split.sendable or split.rest_is_claimed:
        return reason
    if split.claim_excluded:
        return "취소·반품·교환이 걸린 주문입니다 — 판매자센터에서 처리하세요."
    return "취소한 상품주문만 남았습니다 — 보낼 상품주문이 없습니다."


def _household_state(split: _DaySplit, *, reason: str, failure: str) -> str:
    """집의 상태 하나를 고른다. 차례가 곧 규칙이라 먼저 걸린 것이 답이다.

    막힌 집은 실패 기록이 있어도 ``blocked`` 다. 다시 보내도 서버가 막는다. 그래서
    ``failed`` 인 집은 늘 다시 보낼 수 있는 집이다.
    """
    if not split.pending or split.rest_is_claimed:
        return "sent"
    if reason:
        return "blocked"
    return "failed" if failure else "pending"


def _build_target(key: HouseholdKey, links: list[ExternalOrderLink],
                  day_link_ids: list[int],
                  display: dict[int, tuple[str, bool]]) -> BulkDispatchTarget:
    """집 한 곳의 상태를 만든다.

    Args:
        key: :func:`fulfillment.household_key` 결과.
        links: 집 전체 연결 줄(id 가 작은 것부터).
        day_link_ids: 그 가운데 그날 대상인 연결 줄 id.
        display: :func:`order_display` 결과.
    """
    by_id = {row.id: row for row in links}
    split = _split_day_links(links, day_link_ids)
    order_ids = sorted({row.order_id for row in links if row.order_id})
    seen = [display[oid] for oid in order_ids if oid in display]
    stamps = [sent_stamp(by_id[lid]) for lid in split.sent]
    times = sorted(text for text, _naver in stamps if text)
    # 전부 나간 집의 옛 실패 기록은 지금 사실이 아니다. 판매자센터에서 손으로 보낸 집에 남는다.
    failure = _first_failure([by_id[lid] for lid in day_link_ids]) if split.pending else ""
    reason = _unsendable_reason(links, split)
    return BulkDispatchTarget(
        link_id=links[0].id,
        household=key,
        external_order_no=(links[0].external_order_no or "").strip(),
        link_ids=[row.id for row in links],
        pending_link_ids=split.pending,
        sendable_link_ids=split.sendable,
        claim_excluded_link_ids=split.claim_excluded,
        order_ids=order_ids,
        customer_names=[name for name, _done in seen if name],
        # all([]) 은 참이라, 붙은 주문이 하나도 없는 집을 '완료'라고 말하지 않게 따로 본다.
        measurement_done=bool(seen) and all(done for _name, done in seen),
        eligible=bool(split.sendable) and not reason,
        reason=reason,
        sent_link_ids=split.sent,
        sent_at=times[-1] if times else "",
        sent_by_naver=bool(stamps) and all(is_naver for _text, is_naver in stamps),
        failure_reason=failure,
        state=_household_state(split, reason=reason, failure=failure),
        all_canceled=all_money_back_settled([row.raw_snapshot for row in links]),
    )


def select_targets(session: Session, *, on_date: str) -> list[BulkDispatchTarget]:
    """:func:`build_day_summary` 의 집 가운데 그날 아직 보낼 것이 남은 집만 고른다.

    조건을 여기서 따로 짜지 않는다. 같은 판정을 두 곳에 두면 화면마다 다른 수를 말하게 된다.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD``.

    Returns:
        보낼 것이 남은 집 목록. 막힌 집도 사유와 함께 넣는다.
    """
    return [target for target in build_day_summary(session, on_date=on_date)
            if target.pending_link_ids]
