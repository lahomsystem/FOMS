"""한 집의 네이버 상태를 다시 읽어 온다."""

from __future__ import annotations

import logging

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.service.claim_notify import (
    STATE_KEY,
    _notify,
    _pending_groups,
    _refresh_link,
    changed_external_ids,
)
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.detail import extract_external_id
from foms.areas.naver.service.household import links_of_group
from foms.services.datetime_kst import now_utc_naive, to_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.claim_watch")


def refresh_claims(
    session: Session, *, client: Any, changed: list[dict],
    now: Optional[datetime] = None, notify: bool = True,
) -> dict[str, int]:
    """변경 이벤트가 온 **기존 링크**의 상세를 다시 받아 취소·반품을 반영한다.

    반영은 링크(상품주문번호) 단위지만 **알림은 집 단위**다 — 네이버는 주문 1건을
    세부옵션마다 다른 상품주문번호로 쪼개 주므로, 링크마다 보내면 취소 1건이 알림
    여러 건이 된다(:func:`_pending_groups`).

    Args:
        session: DB 세션(커밋은 호출자).
        client: 네이버 클라이언트(상세 조회만 쓴다).
        changed: 이번 스윕의 변경 이벤트 목록(이미 받아 온 것을 재사용한다).
        now: 알림 생성 시각(테스트 주입).
        notify: False 면 상태만 반영하고 **알림을 만들지 않는다**. 과거 구간 소급 수집
            (백필)이 쓰는 자리다 — 이미 지난 취소·반품으로 알림을 대량 발송하면 사람이
            읽을 수 없는 소음이 되고, 그 소음이 진짜 알림을 덮는다.

    Returns:
        ``{"refreshed", "claimed", "notified", "self_claimed"}`` 집계.
        ``self_claimed`` 는 **우리가 낸 취소·반품이라 알림을 막은 건수**다 — 억제도
        세어야 "알림이 왜 안 왔지"를 나중에 확인할 수 있다.
    """
    stamp = now or now_utc_naive()
    result = {"refreshed": 0, "claimed": 0, "notified": 0, "self_claimed": 0}
    ids = changed_external_ids(changed)
    if not ids:
        return result

    links = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.external_id.in_(ids))
        .all()
    )
    if not links:
        # 이미 수집한 건이 하나도 안 바뀌었다 — 추가 호출 없이 끝낸다.
        return result

    by_id = {str(link.external_id): link for link in links}
    details = client.get_product_orders(list(by_id.keys()))
    syncs: list[tuple[ExternalOrderLink, dict, dict]] = []
    pending: list[tuple[ExternalOrderLink, dict]] = []
    for detail in details or []:
        link = by_id.get(extract_external_id(detail))
        if link is None:
            continue
        state, sync, claim = _refresh_link(link, detail, stamp=stamp, result=result)
        if claim is not None:
            pending.append((link, claim))
        syncs.append((link, state, sync))

    # 알림은 **집 단위**다 — 루프 안에서 링크마다 보내면 세부옵션 수만큼 알림이 간다.
    notified_status: dict[int, str] = {}
    if not notify and pending:
        # 상태는 위에서 이미 링크에 반영됐다. 여기서 막는 것은 **알림뿐**이다.
        logger.info("[NAVER] 클레임 알림 억제(백필) — 대상 링크 %d건", len(pending))
        pending = []
    for group_links, claim, holders, admins in _pending_groups(session, pending):
        sent = _notify(session, group_links, claim, holders, admins, now=stamp)
        if not sent:
            continue
        result["notified"] += sent
        for link in group_links:
            notified_status[int(link.id)] = claim["status"]
        logger.warning("[NAVER] 수집 후 클레임 감지 집=링크 %d건 status=%s 알림 %d명",
                       len(group_links), claim["status"], sent)

    for link, state, sync in syncs:
        status = notified_status.get(int(link.id))
        if status is not None:
            sync["notified_status"] = status
        state[STATE_KEY] = sync
        link.triage_state = state
        flag_modified(link, "triage_state")
    return result


def _is_recent_refresh(refreshed_at: Optional[str], cutoff: datetime) -> bool:
    """이 상품주문을 쿨다운 안에 이미 읽었는가.

    값이 없으면(한 번도 안 읽음) **최근이 아니다** — 안 읽은 건 반드시 읽는다.
    깨진 값도 같다: 파싱 못 하면 읽는 쪽으로 기운다.

    Args:
        refreshed_at: ``claim_sync.refreshed_at`` 문자열(ISO) 또는 ``None``.
        cutoff: 이 시각보다 뒤면 "최근".

    Returns:
        쿨다운 안에 이미 읽었으면 True.
    """
    if not refreshed_at:
        return False
    try:
        stamp = datetime.fromisoformat(str(refreshed_at))
    except (TypeError, ValueError):
        return False
    stamp = to_utc_naive(stamp)
    return stamp >= cutoff


def refresh_household(
    session: Session, *, client: Any, link_id: int,
    now: Optional[datetime] = None,
) -> dict[str, int]:
    """**집 1건을 지목해** 네이버에서 최신 상태를 다시 읽는다 — T4(읽기 전용).

    5분 스윕(:func:`refresh_claims`)은 네이버가 **변경 이벤트를 줄 때만** 그 건을 다시
    읽는다. 이벤트가 안 오는 건은 자동 경로로 **영영** 못 잡는다 — 이 모듈 머리말이
    스스로 "취소가 변경 목록에 어떤 이름으로 실리는지 실물로 확인되지 않았다"고 적어
    뒀다. 그 구멍을 사람이 손으로 메우는 자리다.

    **`refresh_claims` 를 한 줄도 고치지 않는다.** 변경 이벤트 모양(``productOrderId``
    만 있는 dict)으로 감싸서 넘기면 알림 묶기(집 단위)·자기취소 억제·같은 상태 중복
    억제·스냅샷/발주상태/묶음키 갱신이 **전부 그대로** 따라온다. 새로 만드는 규칙이
    없으니 자동 경로와 수동 경로가 갈릴 자리도 없다.

    **네이버에 쓰는 것은 없다** — 나가는 호출은 상세 조회 하나뿐이다. 다만 "되돌릴 게
    전혀 없다"는 아니다: 스냅샷·발주상태·묶음키를 최신으로 갈아 끼우고, **새로 발견된
    취소·반품은 담당자·관리자 알림으로 나간다**(:func:`refresh_claims` 가 그렇게 만들어져
    있다). 그게 이 버튼의 **목적**이다 — 변경 이벤트가 안 와서 자동 경로가 놓친 클레임을
    사람이 끌어내는 자리다. 부작용이 아니라 기능이라는 뜻이지, 없다는 뜻이 아니다.

    호출은 **WORKER 에서만** 한다 — 커머스API 에 등록된 호출 IP 가 WORKER 것뿐이다
    (web 에서 부르면 차단된다). web 은 큐에 넣기만 한다.

    Args:
        session: DB 세션(커밋은 호출자).
        client: 네이버 클라이언트(상세 조회만 쓴다).
        link_id: 기준 수집 링크 id — **그 링크가 속한 집 전체**가 대상이다.
        now: 반영 시각(테스트 주입).

    Returns:
        :func:`refresh_claims` 집계에 ``targets``(다시 읽기를 요청한 상품주문 수)를
        더한 dict.

    Raises:
        FulfillmentError: 링크를 찾을 수 없을 때(네이버를 부르기 전에 멈춘다).
    """
    # 집 판정은 발송처리와 **같은 SSOT** 를 쓴다 — 여기서 다시 짜면 화면이 가른 집과
    # 다시 읽는 대상이 어긋난다(분할배송: 같은 주문번호 다른 수취인).

    links = links_of_group(session, int(link_id))
    ids = [str(link.external_id).strip() for link in links
           if str(link.external_id or "").strip()]
    if not ids:
        return {"refreshed": 0, "claimed": 0, "notified": 0, "self_claimed": 0,
                "targets": 0}
    result = refresh_claims(
        session, client=client,
        changed=[{"productOrderId": external_id} for external_id in ids],
        now=now,
    )
    result["targets"] = len(ids)
    return result
