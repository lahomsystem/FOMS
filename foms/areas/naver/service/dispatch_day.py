"""하루치 발송 대상을 간추리고 한 건씩 만든다."""

from __future__ import annotations

import logging

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_phase import CLAIM_PHASE_DONE, extract_claim, is_money_back_claim
from foms.areas.naver.service.claim_state import claim_blocked_rows, is_partial_canceled
from foms.areas.naver.service.dispatch_targets import (
    BulkDispatchTarget,
    _blocking_reason,
    _day_links,
    _dispatch_failure,
    _expand_households,
    _is_dispatched,
    _measurement_order_ids,
    _order_display,
    _sent_stamp,
)
from foms.areas.naver.service.link_state import household_key
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.bulk_dispatch")


def build_day_summary(session: Session, *, on_date: str) -> list[BulkDispatchTarget]:
    """그날 실측 스케줄의 네이버 주문을 집 단위로 **전부** 모은다 — **읽기 전용**.

    :func:`select_targets` 와 달리 **이미 발송된 집도 함께** 돌려준다. 그게 이 함수가
    있는 이유다 — "다 나갔다"와 "애초에 대상이 없었다"는 다른 사실인데, 발송 전만 세면
    둘 다 0집이 되어 화면이 그 둘을 구별해 말할 수 없다.

    보낼 수 없는 집도 :attr:`BulkDispatchTarget.eligible` 거짓으로 **함께 돌려준다**.
    조용히 빼면 화면이 "대상 N집"이라고 말하면서 실제로는 다른 수를 보내게 된다.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD``.

    Returns:
        집 목록(발송 완료분 포함). 정렬은 대표 링크 id 오름차순(재현 가능하도록).
    """
    order_ids = _measurement_order_ids(session, on_date=on_date)
    day_links = _day_links(session, order_ids)
    if not day_links:
        return []

    day_ids = {row.id for row in day_links}
    groups: dict[tuple[str, str, str], list[ExternalOrderLink]] = {}
    for row in _expand_households(session, day_links):
        groups.setdefault(household_key(row), []).append(row)

    kept: list[tuple[tuple[str, str, str], list[ExternalOrderLink], list[int]]] = []
    for key, links in groups.items():
        mine = [row.id for row in links if row.id in day_ids]
        if not mine:
            # 그날 모집단 링크가 하나도 없는 집은 애초에 우리 대상이 아니다(1차 축이
            # 넓게 걷어온 형제 집). 여기서 안 거르면 남의 집이 목록에 뜬다.
            continue
        links.sort(key=lambda row: row.id)
        kept.append((key, links, sorted(mine)))

    display = _order_display(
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


def _mark_repay_superseded(targets: list[BulkDispatchTarget]) -> None:
    """취소 확정 뒤 **재결제 집으로 이미 나간** 집을 `superseded` 로 바꾼다 (2026-09-02).

    고객이 취소하고 다시 결제하면 같은 ERP 주문에 집이 둘 붙는다. 발송은 재결제 집으로
    나가는데, 옛 집은 보낼 게 남은 채 취소가 걸려 있어 `보낼 수 없음` 빨간 줄로 **매일**
    남는다(운영 #5087 문영미 — 옛 집 ``2026090197104651`` 취소 확정 5건, 재결제 집
    ``2026090230890571`` 이 2026-09-02 발송 완료). 사람이 매일 같은 줄을 다시 판단한다.

    조건 셋을 **모두** 만족할 때만 내린다:

    * 옛 집의 상품주문이 **전부 취소·반품 확정**이고(확정 전은 아직 살아 있을 수 있다),
    * 아직 보낼 게 남아 있고(이미 나간 집은 그냥 ``sent`` 다),
    * **같은 ERP 주문**에 붙은 **다른 집**이 이미 전부 나갔다.

    목록에서 빼지 않는다 — 조용히 빼면 화면이 "대상 N집"이라 말하면서 다른 수를 센다.
    어느 집으로 나갔는지를 함께 싣는 이유도 같다: 사람이 그 사실을 화면에서 확인할 수
    있어야 한다.

    Args:
        targets: 같은 날의 집 전체(제자리에서 고친다).

    Returns:
        None.
    """
    sent_by_order: dict[int, tuple[str, str]] = {}
    for target in targets:
        if target.state != "sent":
            continue
        for order_id in target.order_ids:
            # 여러 집이 나갔으면 **가장 최근에** 나간 집을 말한다.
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
            # 자기 자신은 짝이 아니다(같은 주문번호면 같은 집이다).
            if not pair or pair[0] == target.external_order_no:
                continue
            target.state = "superseded"
            target.eligible = False
            target.superseded_by, target.superseded_at = pair
            # 사유 칸은 비운다 — 이제 이 줄은 막힌 줄이 아니라 끝난 줄이다.
            target.reason = ""
            target.failure_reason = ""
            break


def all_money_back_settled(snapshots: list[Any]) -> bool:
    """이 집이 **전부 취소·반품 확정**인가 — 집 단위 클레임 판정의 SSOT.

    판정 축은 :func:`extract_claim` 이 뽑은 ``phase`` 가
    :data:`CLAIM_PHASE_DONE` 이고 :func:`is_money_back_claim` 인 것 —
    돈이 되돌아간 클레임이 **확정**된 상태다. 이웃 모듈
    :data:`ghost_orders.GHOST_CLAIM_PHASES` 는 요청·진행 단계까지 담는데, 그쪽은 "유령
    후보로 볼 것인가"라 안전측으로 넓힌 축이다. 여기서 그 축을 쓰면 거부되면 되살아날
    **확정 전** 클레임 집까지 화면에서 지워 버린다 — 그래서 확정만 본다.

    ``all`` 이다: 형제 상품주문 하나라도 살아 있으면 그 집은 아직 살아 있다(부분 취소).

    Args:
        snapshots: 그 집 링크들의 ``raw_snapshot`` 목록.

    Returns:
        bool: 비어 있지 않고 전부 확정 취소·반품이면 True(``all([])`` 은 참이라 빈 집은
        False 로 답한다 — 근거 없이 "취소된 집"이라 말하지 않는다).
    """
    claims = [extract_claim(snapshot or {}) for snapshot in snapshots]
    return bool(claims) and all(
        (claim.get("phase") or "") == CLAIM_PHASE_DONE
        and is_money_back_claim(claim)
        for claim in claims
    )


def _build_target(key: tuple[str, str, str], links: list[ExternalOrderLink],
                  day_link_ids: list[int],
                  display: dict[int, tuple[str, bool]]) -> BulkDispatchTarget:
    """집 1개의 상태를 조립한다.

    Args:
        key: :func:`fulfillment.household_key` 결과.
        links: 집 전체 링크(id 오름차순).
        day_link_ids: 그중 그날 모집단에 속한 링크 id.
        display: :func:`_order_display` 결과.

    Returns:
        조립된 집 1개.
    """
    by_id = {row.id: row for row in links}
    pending = [lid for lid in day_link_ids if not _is_dispatched(by_id[lid])]
    # 클레임 행·우리가 부분 취소한 행은 그날 모집단에 있어도 네이버로 나가지 않는다 —
    # 서버 :func:`fulfillment.dispatch_order` 의 ``todo`` 와 같은 수를 세려고 화면도
    # 같은 자리에서 뺀다(2026-09-14).
    claimed_ids = {row.id for row in claim_blocked_rows(links)}
    skip_ids = claimed_ids | {row.id for row in links if is_partial_canceled(row)}
    sendable = [lid for lid in pending if lid not in skip_ids]
    claim_excluded = [lid for lid in pending if lid in claimed_ids]
    sent = [lid for lid in day_link_ids if lid not in set(pending)]
    order_ids = sorted({row.order_id for row in links if row.order_id})
    seen = [display[oid] for oid in order_ids if oid in display]

    stamps = [_sent_stamp(by_id[lid]) for lid in sent]
    times = sorted(text for text, _naver in stamps if text)
    # 실패는 **아직 보낼 게 남은 집에만** 말한다. 전부 나간 집의 옛 실패 기록을 빨갛게
    # 띄우면 화면이 "발송됐는데 실패했다"고 말한다 — 판매자센터 수동 발송분이 정확히
    # 그 모양으로 실패 표식을 남긴다(워커가 "이미 발송 기록이 있습니다"로 되돌려보낸다).
    failure = ""
    if pending:
        for lid in day_link_ids:
            failure = _dispatch_failure(by_id[lid])
            if failure:
                break
    reason = _blocking_reason(links) if pending else ""
    # 집에는 보낼 행이 남았는데 **그날 모집단 쪽**이 전부 빠진 경우 — 침묵하면 화면이
    # `보낼 수 없음` 을 사유 없이 낸다. 사람이 읽을 사유를 반드시 낸다.
    # 사유는 **왜 빠졌는지로 갈라 낸다.** 이 자리에 오는 흔한 경우는 구매자 클레임이
    # 아니라 **우리가 부분 취소한 행만 남은 집**이다 — 걸리지도 않은 클레임을 사유로
    # 말하면 담당자가 판매자센터를 열어 아무것도 못 찾는다.
    if pending and not sendable and not reason:
        if claim_excluded and sent:
            # 보낼 것을 **다 보낸** 집이다(2026-09-14 운영 #5245: 5건 중 4건 발송,
            # 남은 1건은 구매자가 취소 확정한 건). 여기서 `보낼 수 없음` 이라고 쓰면
            # 화면이 "0건인데 못 보낸다"는 모순을 말하고, 담당자를 판매자센터로
            # 보내 아무 할 일도 없는 화면을 열게 한다. 남은 건이 전부 클레임이면
            # 그 집은 **끝난 집**이다 — 아래에서 state 를 sent 로 둔다.
            reason = ""
        elif claim_excluded:
            reason = "취소·반품·교환이 걸린 주문입니다 — 판매자센터에서 처리하세요."
        else:
            reason = "취소한 상품주문만 남았습니다 — 보낼 상품주문이 없습니다."
    # 순서가 뜻이다: **막힘이 실패를 이긴다.** 둘 다인 집에 "실패"라고 쓰면 화면이 다시
    # 보내기를 권하게 되고, 그 재시도는 서버 가드에 그대로 막힌다(발주확인이 먼저다).
    # 이 순서 덕에 ``state == "failed"`` 인 집은 **항상** 보낼 수 있는 집이고, 그래서
    # 줄마다 붙는 재시도 버튼이 언제나 뜻이 있다.
    # 남은 행이 전부 클레임이고 이미 나간 건이 있으면 **끝난 집**이다 — `pending` 이
    # 비지 않았다는 이유로 `blocked` 로 두면 화면이 "0건인데 보낼 수 없음" 이라고 말한다.
    settled_by_claim = bool(sent) and bool(pending) and not sendable and bool(claim_excluded)
    if not pending or settled_by_claim:
        state = "sent"
    elif reason:
        state = "blocked"
    elif failure:
        state = "failed"
    else:
        state = "pending"
    # 집 전체가 취소·반품 **확정**인가 — 재결제 짝 판정의 재료(2026-09-02).
    # 확정 전 클레임은 아직 살아 있을 수 있어 여기 넣지 않는다.
    all_canceled = all_money_back_settled([row.raw_snapshot for row in links])
    return BulkDispatchTarget(
        link_id=links[0].id,
        household=key,
        external_order_no=(links[0].external_order_no or "").strip(),
        link_ids=[row.id for row in links],
        pending_link_ids=pending,
        sendable_link_ids=sendable,
        claim_excluded_link_ids=claim_excluded,
        order_ids=order_ids,
        customer_names=[name for name, _done in seen if name],
        # 붙은 주문이 하나도 없으면 '완료'라고 말하지 않는다 — all([]) 은 참이다.
        measurement_done=bool(seen) and all(done for _name, done in seen),
        eligible=bool(sendable) and not reason,
        reason=reason,
        sent_link_ids=sent,
        sent_at=times[-1] if times else "",
        sent_by_naver=bool(stamps) and all(is_naver for _text, is_naver in stamps),
        failure_reason=failure,
        state=state,
        all_canceled=all_canceled,
    )


def select_targets(session: Session, *, on_date: str) -> list[BulkDispatchTarget]:
    """그날 **아직 보낼 게 남은** 집만 — :func:`build_day_summary` 위의 얇은 필터.

    술어를 여기서 다시 짜지 않는다. 같은 축의 판정을 두 벌 두면 두 화면이 다른 수를
    말하게 되고, 그게 화면 큐와 워커가 갈렸던 결함의 모양이다.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD``.

    Returns:
        보낼 게 남은 집 목록(막힌 집도 사유와 함께 **포함**).
    """
    return [target for target in build_day_summary(session, on_date=on_date)
            if target.pending_link_ids]
